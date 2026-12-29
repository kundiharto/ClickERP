import json
import logging

from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

_logger = logging.getLogger(__name__)
MANAGER_GROUP = 'clickerp_partner_dedupe.group_partner_dedupe_manager'
# field yang boleh dipilih pemenangnya per baris (tampilan; field terbatas RBAC tidak ikut)
MERGE_FIELDS = ['name', 'email', 'phone', 'vat', 'nitku_code', 'street', 'street2', 'zip', 'city', 'state_id', 'country_id',
                'website', 'function', 'external_place_id']


class PartnerSafeMergeWizard(models.TransientModel):
    _name = 'partner.safe.merge.wizard'
    _description = 'Penggabungan kontak aman (arsip, bukan hapus)'

    candidate_id = fields.Many2one('partner.duplicate.candidate', ondelete='set null')
    partner_a_id = fields.Many2one('res.partner', required=True, string='Kontak A', context={'active_test': False})
    partner_b_id = fields.Many2one('res.partner', required=True, string='Kontak B', context={'active_test': False})
    survivor_id = fields.Many2one('res.partner', string='Pemenang (dipertahankan)', required=True, context={'active_test': False})
    state = fields.Selection([('preview', 'Pratinjau'), ('done', 'Selesai')], default='preview')
    line_ids = fields.One2many('partner.safe.merge.wizard.line', 'wizard_id', string='Field')
    count_ids = fields.One2many('partner.safe.merge.wizard.count', 'wizard_id', string='Relasi dipindah')
    confirm = fields.Boolean('Saya sudah memeriksa pratinjau')
    log_id = fields.Many2one('partner.merge.log', readonly=True)

    # ------------------------------------------------------------------ pembuatan
    @api.model_create_multi
    def create(self, vals_list):
        Partner = self.env['res.partner']
        for vals in vals_list:
            if not vals.get('survivor_id') and vals.get('partner_a_id') and vals.get('partner_b_id'):
                vals['survivor_id'] = self._suggest(Partner.browse(vals['partner_a_id']), Partner.browse(vals['partner_b_id'])).id
        wizards = super().create(vals_list)
        for w in wizards:
            if not w.line_ids:
                w._build_preview()
        return wizards

    def _check_manager(self):
        if not self.env.user.has_group(MANAGER_GROUP):
            raise AccessError(self.env._('Hanya Manajer Duplikat Kontak yang boleh menggabungkan kontak.'))

    def _fmt(self, partner, fname):
        v = partner[fname]
        if self._fields_get_type(fname) == 'many2one':
            return v.display_name or ''
        return '' if v in (False, None) else str(v)

    @api.model
    def _fields_get_type(self, fname):
        return self.env['res.partner']._fields[fname].type

    @api.model
    def _suggest(self, a, b):
        """Pemenang awal: yang dipakai akun/perusahaan sistem, lalu yang lebih banyak transaksi, lalu yang lebih tua."""
        role, counts = self.env['partner.duplicate.candidate']._system_role, self.env['partner.merge.log']._relation_counts

        def rank(partner):
            used = counts(partner)
            return (bool(role(partner)), sum(used.get(k, 0) for k in ('sale', 'purchase', 'invoice', 'payment', 'picking')), -partner.id)
        return max(a | b, key=rank)

    def _build_preview(self):
        self.ensure_one()
        a, b = self.partner_a_id.with_context(active_test=False), self.partner_b_id.with_context(active_test=False)
        Log = self.env['partner.merge.log']
        ca, cb = Log._relation_counts(a), Log._relation_counts(b)
        lines = []
        for f in MERGE_FIELDS:
            va, vb = self._fmt(a, f), self._fmt(b, f)
            if not va and not vb:
                continue
            winner = 'a' if (va and (self.survivor_id == a or not vb)) else ('b' if vb else 'a')
            if self.survivor_id == b and vb:
                winner = 'b'
            lines.append({'wizard_id': self.id, 'field_name': f, 'label': a._fields[f].string, 'value_a': va, 'value_b': vb,
                          'winner': winner})
        self.env['partner.safe.merge.wizard.line'].create(lines)
        labels = Log._relation_labels()
        self.env['partner.safe.merge.wizard.count'].create([
            {'wizard_id': self.id, 'label': labels[k], 'count_a': ca.get(k, 0), 'count_b': cb.get(k, 0)}
            for k in labels if ca.get(k, 0) or cb.get(k, 0)])

    def _reopen(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Gabungkan Kontak'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    # ------------------------------------------------------------------ validasi
    def _validate(self, survivor, loser):
        env = self.env
        if survivor == loser or not survivor or not loser:
            raise UserError(env._('Pilih dua kontak yang berbeda.'))
        if survivor.merged_into_id or loser.merged_into_id:
            raise UserError(env._('Salah satu kontak sudah pernah digabung.'))
        if survivor in loser.parent_id | loser.child_ids or loser in survivor.parent_id | survivor.child_ids:
            raise UserError(env._('Tidak dapat menggabungkan kontak dengan induk/anaknya sendiri.'))
        if loser.sudo().with_context(active_test=False).user_ids:
            raise UserError(env._('Kontak "%s" terkait pengguna sistem dan tidak boleh digabung sebagai kontak yang diarsipkan.', loser.display_name))
        if env['res.company'].sudo().search_count([('partner_id', '=', loser.id)]):
            raise UserError(env._('Kontak "%s" adalah kontak perusahaan sistem.', loser.display_name))

    # ------------------------------------------------------------------ eksekusi
    def action_merge(self):
        self.ensure_one()
        self._check_manager()
        if not self.confirm:
            raise UserError(self.env._('Centang konfirmasi pratinjau terlebih dahulu.'))
        a, b = self.partner_a_id.sudo(), self.partner_b_id.sudo()
        survivor = self.survivor_id.sudo()
        if survivor not in (a | b):
            raise UserError(self.env._('Pemenang harus salah satu dari dua kontak.'))
        loser = (a | b) - survivor
        self._validate(survivor, loser)
        try:
            with self.env.cr.savepoint():
                log = self._do_merge(survivor, loser)
        except (UserError, AccessError, ValidationError):
            self.env.invalidate_all()
            raise
        except Exception as e:
            self.env.invalidate_all()
            _logger.exception('Safe merge gagal dan dibatalkan (savepoint rollback)')
            raise UserError(self.env._('Penggabungan dibatalkan dan semua perubahan dikembalikan: %s', e)) from e
        self.write({'state': 'done', 'log_id': log.id})
        return {'type': 'ir.actions.act_window', 'res_model': 'res.partner', 'res_id': survivor.id, 'view_mode': 'form'}

    def _do_merge(self, survivor, loser):
        env = self.env
        Log = env['partner.merge.log'].sudo()
        Alias = env['partner.alias'].sudo()
        Candidate = env['partner.duplicate.candidate'].sudo()
        counts = Log._relation_counts(loser)
        log = Log.create({'survivor_id': survivor.id, 'loser_ref': loser.id, 'loser_name': loser.display_name,
                          'company_id': (survivor.company_id or loser.company_id).id or False,
                          'counts_json': json.dumps(counts), 'loser_snapshot': json.dumps(Log._partner_snapshot(loser), default=str)})
        log._record_final_documents(loser)

        # 1) nilai yang diambil dari loser (sebelum apa pun berubah)
        take = {}
        for line in self.line_ids:
            winner_partner = self.partner_a_id if line.winner == 'a' else self.partner_b_id
            if winner_partner == loser:
                f = survivor._fields[line.field_name]
                val = loser[line.field_name]
                take[line.field_name] = val.id if f.type == 'many2one' else val
        # 2) alias: nama/telepon/email/ID tempat milik loser (+ alias lamanya) pindah ke pemenang
        added = []

        def add_alias(kind, value):
            if not value:
                return
            norm = Alias._normalize_value(kind, value, loser.is_company)
            if not norm or Alias.search_count([('partner_id', '=', survivor.id), ('kind', '=', kind), ('value_normalized', '=', norm)]):
                return
            Alias.create({'partner_id': survivor.id, 'kind': kind, 'value': value, 'value_normalized': norm, 'source': 'merge',
                          'note': env._('Dari kontak digabung #%s', loser.id)})
            added.append(f'{kind}: {value}')

        # Tanda WhatsApp pemenang tidak boleh digeser nomor kontak yang digabung
        if survivor.whatsapp_number or survivor.mobile_e164:
            loser.partner_alias_ids.filtered(lambda a: a.use == 'whatsapp').write({'use': 'other'})
        code = (loser.ref or '').strip()
        if code and (survivor.ref or '').strip():      # kedua kodenya tetap bisa dicari
            add_alias('name', code)
        elif code:
            take['ref'] = code
        add_alias('name', loser.name if loser.name_normalized != survivor.name_normalized else '')
        add_alias('phone', loser.phone if loser.phone_e164 and loser.phone_e164 != survivor.phone_e164 else '')
        add_alias('email', loser.email if loser.email_normalized and loser.email_normalized != survivor.email_normalized else '')
        add_alias('place', loser.external_place_id if loser.external_place_id != survivor.external_place_id else '')
        for old in loser.partner_alias_ids:
            if Alias.search_count([('partner_id', '=', survivor.id), ('kind', '=', old.kind), ('value_normalized', '=', old.value_normalized)]):
                old.unlink()
            else:
                old.write({'partner_id': survivor.id})
        # 3) baris kandidat yang menyentuh loser dilepas dulu agar pemindah FK tidak bentrok dengan CHECK/UNIQUE
        pair = self.candidate_id.sudo().exists()
        score, reasons = pair.score or 1.0, pair.matched_reasons or 'manual'    # dibaca sekarang: barisnya ikut dilepas
        Candidate.search(['|', ('partner_a_id', '=', loser.id), ('partner_b_id', '=', loser.id)]).unlink()
        # 4) pemindah FK generik bawaan Odoo (ORM-aware, aman unik) — TANPA langkah hapusnya
        W = env['base.partner.merge.automatic.wizard'].sudo()
        W._merge_bank_accounts(loser, survivor)
        W._update_foreign_keys(loser, survivor)
        W._update_reference_fields(loser, survivor)
        env.invalidate_all()
        env.add_to_compute(survivor._fields['partner_share'], survivor)
        # 5) arsipkan loser LEBIH DULU supaya pemblokiran keras tidak menghitungnya, lalu terapkan nilai pilihan
        loser = loser.browse(loser.id)
        loser.with_context(skip_dedupe_check=True, tracking_disable=True).write({
            'active': False, 'merged_into_id': survivor.id,
            'duplicate_override_note': env._('Digabung ke "%s" (jejak #%s).', survivor.display_name, log.id)})
        if take:
            survivor.with_context(skip_dedupe_check=True).write(take)
        env['partner.dedupe.service']._check_hard_block(survivor)
        # 6) status kandidat + jejak + chatter
        a, b = Candidate._canonical(survivor.id, loser.id)
        Candidate.create({'partner_a_id': a, 'partner_b_id': b, 'status': 'merged', 'reviewed_by': env.user.id,
                          'reviewed_at': fields.Datetime.now(), 'score': score,
                          'matched_reasons': reasons})
        log.write({'fields_json': json.dumps(sorted(take)), 'counts_json': json.dumps(counts)})
        labels = Log._relation_labels()
        rows = Markup('').join(Markup('<li>%s: %s</li>') % (labels.get(k, k), v) for k, v in counts.items() if v)
        body = Markup('<p><b>%s</b> "%s" → "%s"</p><ul>%s</ul><p>%s %s<br/>%s %s</p>') % (
            env._('Penggabungan aman:'), loser.display_name, survivor.display_name, rows,
            env._('Field diambil dari kontak digabung:'), ', '.join(sorted(take)) or '-',
            env._('Alias ditambahkan:'), '; '.join(added) or '-')
        survivor.message_post(body=body, subtype_xmlid='mail.mt_note')
        loser.message_post(body=Markup('<p>%s <b>%s</b>. %s</p>') % (
            env._('Kontak ini diarsipkan dan digabung ke'), escape(survivor.display_name),
            env._('Seluruh transaksi kini memakai kontak tujuan.')), subtype_xmlid='mail.mt_note')
        return log


class PartnerSafeMergeWizardLine(models.TransientModel):
    _name = 'partner.safe.merge.wizard.line'
    _description = 'Baris pemenang per field (merge aman)'

    wizard_id = fields.Many2one('partner.safe.merge.wizard', required=True, ondelete='cascade')
    field_name = fields.Char(required=True)
    label = fields.Char('Field')
    value_a = fields.Char('Kontak A')
    value_b = fields.Char('Kontak B')
    winner = fields.Selection([('a', 'Pakai A'), ('b', 'Pakai B')], default='a', required=True, string='Pemenang')
    differs = fields.Boolean(compute='_compute_differs')

    @api.depends('value_a', 'value_b')
    def _compute_differs(self):
        for r in self:
            r.differs = (r.value_a or '') != (r.value_b or '')


class PartnerSafeMergeWizardCount(models.TransientModel):
    _name = 'partner.safe.merge.wizard.count'
    _description = 'Hitungan relasi (merge aman)'

    wizard_id = fields.Many2one('partner.safe.merge.wizard', required=True, ondelete='cascade')
    label = fields.Char('Relasi')
    count_a = fields.Integer('Kontak A')
    count_b = fields.Integer('Kontak B')
