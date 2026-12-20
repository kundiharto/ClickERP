import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)
CURSOR_KEY = 'clickerp_dedupe.scan_cursor'


class PartnerDuplicateCandidate(models.Model):
    _name = 'partner.duplicate.candidate'
    _description = 'Pasangan kandidat duplikat kontak (hasil pemindaian harian)'
    _order = 'score desc, id'
    _inherit = ['mail.thread']

    partner_a_id = fields.Many2one('res.partner', required=True, index=True, ondelete='cascade', string='Kontak A')
    partner_b_id = fields.Many2one('res.partner', required=True, index=True, ondelete='cascade', string='Kontak B')
    score = fields.Float(digits=(4, 3))
    matched_reasons = fields.Char('Alasan kecocokan')
    status = fields.Selection([('pending', 'Menunggu tinjauan'), ('merged', 'Sudah digabung'),
                               ('ignored_not_duplicate', 'Bukan duplikat')], default='pending', required=True, index=True, tracking=True)
    reviewed_by = fields.Many2one('res.users', string='Ditinjau oleh', readonly=True)
    reviewed_at = fields.Datetime('Ditinjau pada', readonly=True)
    company_id = fields.Many2one('res.company', index=True, compute='_compute_company', store=True)

    _pair_unique = models.Constraint('unique(partner_a_id, partner_b_id)', 'Pasangan kandidat ini sudah tercatat.')
    _pair_order = models.Constraint('CHECK(partner_a_id < partner_b_id)', 'Pasangan harus berurutan (A < B).')

    @api.depends('partner_a_id.company_id', 'partner_b_id.company_id')
    def _compute_company(self):
        for r in self:
            r.company_id = r.partner_a_id.company_id or r.partner_b_id.company_id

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
        wiz = self.env['partner.safe.merge.wizard'].create({'candidate_id': self.id, 'partner_a_id': self.partner_a_id.id,
                                                            'partner_b_id': self.partner_b_id.id})
        return wiz._reopen()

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
                if existing.status == 'pending' and (abs(existing.score - c['score']) > 0.001 or existing.matched_reasons != reasons):
                    existing.write({'score': c['score'], 'matched_reasons': reasons})
                    updated += 1
                continue  # ignored/merged dilewati
            self.sudo().with_context(tracking_disable=True).create({'partner_a_id': a, 'partner_b_id': b, 'score': c['score'],
                                                                    'matched_reasons': reasons})
            created += 1
        return created, updated
