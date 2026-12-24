"""Asal-usul dan verifikasi data teknis (Smart Four-Eyes, DK-27).

- Data dari sistem (aturan, AI, impor berkas): pembuatnya sistem, jadi satu pemeriksa manusia sudah cukup.
- Data yang diketik manusia: pengisinya tidak boleh memverifikasi sendiri, kecuali Admin Produk atau Direktur/Pemilik dengan alasan."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

TECHNICAL = 'clickerp_pi_core.group_pi_technical'
SELF_VERIFY = 'clickerp_pi_measure.group_pi_self_verify'
SYSTEM_SOURCES = ('rule_regex', 'ai_extracted', 'file_import')
REASONS = [('datasheet', 'Sesuai datasheet resmi'), ('single_team', 'Tim tunggal'), ('urgent_inquiry', 'Urgent Inquiry')]
PROTECTED = {'data_source', 'maker_ids', 'tech_status', 'verified_by', 'verified_at', 'self_verified_override', 'self_verify_reason', 'self_verify_note'}
RESET = {'tech_status': 'draft', 'verified_by': False, 'verified_at': False, 'self_verified_override': False,
         'self_verify_reason': False, 'self_verify_note': False}


class ProvenanceMixin(models.AbstractModel):
    _name = 'pi.provenance.mixin'
    _description = 'Asal-usul & Verifikasi Data Teknis'
    _pi_value_fields = frozenset()   # mengubah salah satunya membatalkan verifikasi

    data_source = fields.Selection([('manual', 'Diisi manual'), ('rule_regex', 'Dibaca aturan dari teks'), ('ai_extracted', 'Dibaca AI'),
                                    ('file_import', 'Impor berkas sumber')], 'Asal Data', default='manual', required=True, readonly=True, copy=False)
    maker_ids = fields.Many2many('res.users', string='Pengisi', readonly=True, copy=False,
                                 help='Yang mengetik atau mengubah nilainya sejak verifikasi terakhir. Kosong bila diisi sistem.')
    tech_status = fields.Selection([('draft', 'Draft — Cek Datasheet'), ('verified', 'Terverifikasi'), ('manufacturer_confirmed', 'Dikonfirmasi Pabrikan')],
                                   'Status Data', default='draft', required=True, readonly=True, copy=False, index=True)
    source_document_id = fields.Many2one('clickerp.documents.document', 'Dokumen Sumber', ondelete='restrict', copy=False,
                                         help='Datasheet atau surat pabrikan di Dokumen.')
    source_document_ref = fields.Char('Rujukan Dokumen Sumber', copy=False,
                                      help='Nama, nomor, dan halaman dokumen sumbernya. Wajib sebelum diverifikasi. Mis. "Datasheet rev. 3, hal. 2".')
    verified_by = fields.Many2one('res.users', 'Diverifikasi Oleh', readonly=True, copy=False)
    verified_at = fields.Datetime('Waktu Verifikasi', readonly=True, copy=False)
    self_verified_override = fields.Boolean('Diverifikasi Pengisinya Sendiri', readonly=True, copy=False)
    self_verify_reason = fields.Selection(REASONS, 'Alasan Verifikasi Sendiri', readonly=True, copy=False)
    self_verify_note = fields.Char('Catatan Verifikasi Sendiri', readonly=True, copy=False)

    def _pi_check_verifiable(self):
        """Modul pemakai menolak data yang belum lengkap di sini."""

    def _pi_after_verify(self, status):
        """Dipanggil setelah status berubah."""

    @api.onchange('source_document_id')
    def _onchange_source_document(self):
        for rec in self:
            if rec.source_document_id and not rec.source_document_ref:
                rec.source_document_ref = rec.source_document_id.name

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not is_internal(self.env):
                for name in PROTECTED:
                    vals.pop(name, None)
                vals.update(data_source='manual', maker_ids=[(6, 0, self.env.user.ids)])
            if vals.get('source_document_id') and not vals.get('source_document_ref'):
                vals['source_document_ref'] = self.env['clickerp.documents.document'].browse(vals['source_document_id']).name
        return super().create(vals_list)

    def write(self, vals):
        if is_internal(self.env):
            return super().write(vals)
        if PROTECTED & set(vals):
            raise AccessError(self.env._('Status dan asal data ditetapkan sistem. Pakai tombol "Verifikasi".'))
        if vals.get('source_document_id') and not vals.get('source_document_ref') and any(not r.source_document_ref for r in self):
            vals = dict(vals, source_document_ref=self.env['clickerp.documents.document'].browse(vals['source_document_id']).name)
        if self._pi_value_fields & set(vals):
            for fresh, records in ((True, self.filtered(lambda r: r.tech_status != 'draft')), (False, self.filtered(lambda r: r.tech_status == 'draft'))):
                if records:   # setelah terverifikasi, hitungan pengisinya mulai dari awal lagi
                    makers = [(6, 0, self.env.user.ids)] if fresh else [(4, self.env.uid)]
                    super(ProvenanceMixin, records).write(dict(vals, **RESET, data_source='manual', maker_ids=makers))
            return True
        if {'source_document_id', 'source_document_ref'} & set(vals):
            vals = dict(vals, **RESET)
        return super().write(vals)

    # ------------------------------------------------------------------ verifikasi
    def _pi_check_verifier(self):
        if not (self.env.user.has_group(TECHNICAL) or self.env.user.has_group(SELF_VERIFY)):
            raise AccessError(self.env._('Verifikasi hanya untuk Verifikator Teknis, Admin Produk, atau Direktur/Pemilik.'))
        self.check_access('write')

    def _pi_needs_reason(self):
        return self.filtered(lambda r: r.data_source not in SYSTEM_SOURCES and self.env.user in r.sudo().maker_ids)

    def action_verify(self):
        self._pi_check_verifier()
        pending = self.filtered(lambda r: r.tech_status == 'draft')
        pending._pi_check_ready()
        own = pending._pi_needs_reason()
        if own and not self.env.user.has_group(SELF_VERIFY):
            raise UserError(self.env._('Anda sendiri yang mengisi "%s". Minta rekan lain memverifikasinya, atau hubungi Admin Produk.', own[0].display_name))
        if own:
            return {'type': 'ir.actions.act_window', 'name': self.env._('Verifikasi data yang Anda isi sendiri'), 'res_model': 'pi.self.verify.wizard',
                    'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
                    'context': {'default_res_model': self._name, 'default_res_ids': ','.join(map(str, pending.ids))}}
        pending._pi_set_verified()
        return True

    def _pi_check_ready(self):
        for rec in self:
            if not (rec.source_document_ref or '').strip():
                raise UserError(self.env._('Isi "Rujukan Dokumen Sumber" untuk "%s" dulu, lalu klik "Verifikasi".', rec.display_name))
        self._pi_check_verifiable()

    def _pi_self_verify(self, reason, note=None):
        """Dipanggil jendela alasan. Semua syarat diperiksa ulang di sini."""
        self._pi_check_verifier()
        if not self.env.user.has_group(SELF_VERIFY):
            raise AccessError(self.env._('Hanya Admin Produk atau Direktur/Pemilik yang boleh memverifikasi datanya sendiri.'))
        if reason not in dict(REASONS):
            raise UserError(self.env._('Pilih alasannya dulu.'))
        pending = self.filtered(lambda r: r.tech_status == 'draft')
        pending._pi_check_ready()
        own = pending._pi_needs_reason()
        own._pi_set_verified(reason, note)
        (pending - own)._pi_set_verified()
        return True

    def _pi_set_verified(self, reason=None, note=None):
        for rec in self:
            internal(rec.sudo()).write({'tech_status': 'verified', 'verified_by': self.env.uid, 'verified_at': self.env.cr.now(),
                                        'self_verified_override': bool(reason), 'self_verify_reason': reason or False, 'self_verify_note': note or False})
            rec._pi_log('verified', dict(REASONS).get(reason), note)
        self._pi_after_verify('verified')

    def _pi_log(self, outcome, reason=None, note=None):
        self.ensure_one()
        override = bool(reason) and outcome == 'verified'
        label = dict(self._fields['tech_status'].selection)[outcome]
        self.env['pi.decision']._log(
            'tech_verify', self, 'self_verified_override' if override else outcome,
            self.env._('%(r)s: %(s)s', r=self.display_name, s=label), reason=' — '.join(filter(None, [reason, note])) or None,
            evidence={'self_verified_override': override, 'data_source': self.data_source, 'source_document_ref': self.source_document_ref})

    def action_confirm_manufacturer(self):
        self._pi_check_verifier()
        for rec in self:
            if rec.tech_status != 'verified':
                raise UserError(self.env._('Verifikasi "%s" dulu, baru tandai sebagai dikonfirmasi pabrikan.', rec.display_name))
            internal(rec.sudo()).write({'tech_status': 'manufacturer_confirmed'})
            rec._pi_log('manufacturer_confirmed')
        self._pi_after_verify('manufacturer_confirmed')
        return True

    def action_reset_draft(self):
        self._pi_check_verifier()
        done = self.filtered(lambda r: r.tech_status != 'draft')
        internal(done.sudo()).write(dict(RESET))
        for rec in done:
            rec._pi_log('draft')
        self._pi_after_verify('draft')
        return True


class Decision(models.Model):
    _inherit = 'pi.decision'

    decision_type = fields.Selection(selection_add=[('tech_verify', 'Verifikasi Data Teknis')], ondelete={'tech_verify': 'cascade'})
