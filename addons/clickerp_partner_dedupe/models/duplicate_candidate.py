import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .dedupe_service import REASON_LABELS

_logger = logging.getLogger(__name__)
CURSOR_KEY = 'clickerp_dedupe.scan_cursor'
SCAN_NOW_LIMIT = 1000   # sampai sebanyak ini "Pindai Sekarang" langsung selesai di layar; lebih dari itu dikerjakan di latar belakang
# alasan → bidang kontak yang nilainya ditampilkan, supaya terlihat apa yang sama
REASON_VALUES = {'phone': 'phone', 'email': 'email', 'npwp': 'vat', 'domain': 'email_domain'}


class PartnerDuplicateCandidate(models.Model):
    _name = 'partner.duplicate.candidate'
    _description = 'Pasangan kandidat duplikat kontak (hasil pemindaian harian)'
    _order = 'score desc, id'
    _inherit = ['mail.thread']

    partner_a_id = fields.Many2one('res.partner', required=True, index=True, ondelete='cascade', string='Kontak A')
    partner_b_id = fields.Many2one('res.partner', required=True, index=True, ondelete='cascade', string='Kontak B')
    score = fields.Float('Kemiripan', digits=(4, 3))
    matched_reasons = fields.Char('Alasan kecocokan')
    status = fields.Selection([('pending', 'Menunggu tinjauan'), ('merged', 'Sudah digabung'),
                               ('ignored_not_duplicate', 'Bukan duplikat'), ('resolved', 'Sudah tidak sama')], default='pending', required=True, index=True, tracking=True)
    reviewed_by = fields.Many2one('res.users', string='Ditinjau oleh', readonly=True)
    reviewed_at = fields.Datetime('Ditinjau pada', readonly=True)
    company_id = fields.Many2one('res.company', index=True, compute='_compute_company', store=True)

    match_label = fields.Char('Yang sama', compute='_compute_match_label')
    merge_blocker = fields.Char('Kenapa tidak digabung', compute='_compute_merge_blocker')

    _pair_unique = models.Constraint('unique(partner_a_id, partner_b_id)', 'Pasangan kandidat ini sudah tercatat.')
    _pair_order = models.Constraint('CHECK(partner_a_id < partner_b_id)', 'Pasangan harus berurutan (A < B).')

    @api.depends('partner_a_id.company_id', 'partner_b_id.company_id')
    def _compute_company(self):
        for r in self:
            r.company_id = r.partner_a_id.company_id or r.partner_b_id.company_id

    @api.depends('matched_reasons', 'partner_a_id', 'partner_b_id')
    def _compute_match_label(self):
        for r in self:
            parts = []
            for reason in filter(None, (r.matched_reasons or '').split(',')):
                label = REASON_LABELS.get(reason, reason)
                fname = REASON_VALUES.get(reason)
                value = fname and (r.partner_a_id.sudo()[fname] or r.partner_b_id.sudo()[fname])
                parts.append(f'{label}: {value}' if value else label)
            r.match_label = ' · '.join(parts)

    @api.depends('partner_a_id', 'partner_b_id', 'status')
    def _compute_merge_blocker(self):
        for r in self:
            r.merge_blocker = r.status == 'pending' and self._blocker(r.partner_a_id, r.partner_b_id)

    @api.model
    def _system_role(self, partner):
        """Kontak yang dipakai akun pengguna atau perusahaan sistem tidak boleh diarsipkan. Teksnya menjelaskan pemakaiannya."""
        partner = partner.sudo().with_context(active_test=False)
        if partner.user_ids:
            return self.env._('akun pengguna %s', partner.user_ids[0].login)
        company = self.env['res.company'].sudo().search([('partner_id', '=', partner.id)], limit=1)
        return self.env._('perusahaan %s', company.name) if company else ''

    @api.model
    def _blocker(self, a, b):
        """Alasan pasangan ini tidak bisa digabung, atau False."""
        role_a, role_b = self._system_role(a), self._system_role(b)
        if role_a and role_b:
            return self.env._('"%(a)s" dipakai %(role_a)s dan "%(b)s" dipakai %(role_b)s, jadi keduanya harus tetap ada. Buka kontak yang isinya salah '
                              'lalu perbaiki telepon atau emailnya; pasangan ini hilang sendiri setelah itu.',
                              a=a.sudo().name, role_a=role_a, b=b.sudo().name, role_b=role_b)
        if a in b.sudo().parent_id | b.sudo().child_ids or b in a.sudo().child_ids:
            return self.env._('Yang satu adalah kontak anak dari yang lain. Perbaiki datanya, atau tandai bukan duplikat.')
        return False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:  # kanonik: A < B
            a, b = vals.get('partner_a_id'), vals.get('partner_b_id')
            if a and b and a > b:
                vals['partner_a_id'], vals['partner_b_id'] = b, a
        return super().create(vals_list)

    @api.model
    def _canonical(self, a, b):
        return (a, b) if a < b else (b, a)

    # ------------------------------------------------------------- aksi
    def _check_manager(self):
        if not self.env.user.has_group('clickerp_partner_dedupe.group_partner_dedupe_manager'):
            raise AccessError(self.env._('Hanya Manajer Duplikat Kontak yang boleh meninjau kandidat.'))

    def action_mark_not_duplicate(self):
        self._check_manager()
        self.write({'status': 'ignored_not_duplicate', 'reviewed_by': self.env.user.id, 'reviewed_at': fields.Datetime.now()})
        return True

    def action_reopen(self):
        self._check_manager()
        self.write({'status': 'pending', 'reviewed_by': False, 'reviewed_at': False})
        return True

    def action_compare_merge(self):
        self.ensure_one()
        self._check_manager()
        if self.status != 'pending':
            raise UserError(self.env._('Hanya kandidat berstatus "Menunggu tinjauan" yang bisa digabung.'))
        if self.merge_blocker:
            raise UserError(self.merge_blocker)
        wiz = self.env['partner.safe.merge.wizard'].create({'candidate_id': self.id, 'partner_a_id': self.partner_a_id.id,
                                                            'partner_b_id': self.partner_b_id.id})
        return wiz._reopen()

    def action_scan_now(self):
        """Tombol "Pindai Sekarang": tidak perlu menunggu pemindaian malam."""
        self._check_manager()
        self.env['ir.config_parameter'].sudo().set_str(CURSOR_KEY, '0')
        if self.env['res.partner'].sudo().search_count([('merged_into_id', '=', False)], limit=SCAN_NOW_LIMIT + 1) > SCAN_NOW_LIMIT:
            self.env.ref('clickerp_partner_dedupe.cron_partner_duplicate_scan').sudo()._trigger()
            message = self.env._('Kontak Anda banyak, jadi pemindaian berjalan di latar belakang. Buka lagi halaman ini beberapa menit lagi.')
        else:
            self.sudo()._cron_scan(batch_size=200, max_batches=SCAN_NOW_LIMIT // 200 + 2)
            waiting = self.search_count([('status', '=', 'pending')])
            message = self.env._('%s pasang kontak perlu ditinjau.', waiting) if waiting else self.env._('Tidak ada kontak yang diduga ganda.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': self.env._('Pemindaian duplikat'), 'message': message, 'type': 'success',
                           'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def _recheck(self):
        """Pasangan yang datanya sudah diperbaiki keluar dari antrean."""
        svc = self.env['partner.dedupe.service'].sudo()
        gone = self.browse()
        for r in self.sudo().filtered(lambda c: c.status == 'pending'):
            a, b = r.partner_a_id, r.partner_b_id
            if not (a.active and b.active) or not (self._matches(svc, a, b) or self._matches(svc, b, a)):
                gone |= r
        gone.write({'status': 'resolved'})
        return gone

    @api.model
    def _matches(self, svc, partner, other):
        return any(c['partner_id'] == other.id and c['match_level'] not in ('low', 'hierarchy')
                   for c in svc.find_candidates(partner._dedupe_payload(), exclude_id=partner.id, company_id=partner.company_id.id or None, limit=50))

    # ------------------------------------------------------------- cron
    @api.model
    def _cron_scan(self, batch_size=None, max_batches=None):
        """Pindai bertahap (kursor id): tiap partner dicari lewat kunci terindeks (npwp/telepon/email/alamat/trigram GIN) — bukan O(n²)."""
        P = self.env['ir.config_parameter'].sudo()
        batch_size = batch_size or P.get_int('clickerp_dedupe.scan_batch_size', 200)
        max_batches = max_batches or P.get_int('clickerp_dedupe.scan_max_batches', 25)
        svc = self.env['partner.dedupe.service']
        Partner = self.env['res.partner'].sudo()
        cursor = P.get_int(CURSOR_KEY, 0)
        created = updated = 0
        for _ in range(max_batches):
            batch = Partner.search([('id', '>', cursor), ('merged_into_id', '=', False)], order='id', limit=batch_size)
            if not batch:
                cursor = 0  # putaran selesai → mulai lagi besok dari awal
                break
            for p in batch:
                cursor = p.id
                if not p.name_normalized and not p.phone_e164 and not p.email_normalized:
                    continue
                c, u = self._scan_partner(p, svc)
                created += c
                updated += u
            self.sudo().search([('status', '=', 'pending'), ('partner_a_id', 'in', batch.ids)])._recheck()
            if self.env.context.get('ir_cron_progress_id'):  # hanya saat dijalankan cron: simpan kursor lalu lanjut
                P.set_str(CURSOR_KEY, str(cursor))
                if self.env['ir.cron']._commit_progress(len(batch)) <= 0:
                    break
        P.set_str(CURSOR_KEY, str(cursor))
        _logger.info('Duplicate scan: %s kandidat baru, %s diperbarui; kursor=%s', created, updated, cursor)
        return {'created': created, 'updated': updated, 'cursor': cursor}

    @api.model
    def _scan_partner(self, p, svc):
        cands = svc.find_candidates(p._dedupe_payload(), exclude_id=p.id, company_id=p.company_id.id or None, limit=15)
        created = updated = 0
        for c in cands:
            if c['match_level'] in ('low', 'hierarchy'):
                continue  # peringatan ringan tidak masuk antrian
            a, b = self._canonical(p.id, c['partner_id'])
            existing = self.sudo().search([('partner_a_id', '=', a), ('partner_b_id', '=', b)], limit=1)
            reasons = ','.join(c['matched_reasons'])
            if existing:
                if existing.status == 'resolved':
                    existing.write({'status': 'pending', 'score': c['score'], 'matched_reasons': reasons})
                    updated += 1
                elif existing.status == 'pending' and (abs(existing.score - c['score']) > 0.001 or existing.matched_reasons != reasons):
                    existing.write({'score': c['score'], 'matched_reasons': reasons})
                    updated += 1
                continue  # ignored/merged dilewati
            self.sudo().with_context(tracking_disable=True).create({'partner_a_id': a, 'partner_b_id': b, 'score': c['score'],
                                                                    'matched_reasons': reasons})
            created += 1
        return created, updated
