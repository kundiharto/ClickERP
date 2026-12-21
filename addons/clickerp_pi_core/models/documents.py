"""Jenis dokumen produk (minimal, untuk persyaratan R10) dan verifikasi teknis (minimal, untuk R03)."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .util import internal, is_internal, local_end_of_day_inclusive, pi_timezone


class ProductDocumentType(models.Model):
    _name = 'pi.product.document.type'
    _description = 'Jenis Dokumen Produk'
    _order = 'name'

    name = fields.Char('Nama Jenis', required=True)
    required = fields.Boolean('Wajib untuk ditawarkan', help='Produk tanpa dokumen jenis ini yang berlaku dinilai tidak memenuhi syarat (R10).')
    has_validity = fields.Boolean('Punya Masa Berlaku', default=True, help='Mis. sertifikat kalibrasi. Matikan untuk datasheet.')
    category_ids = fields.Many2many('product.category', string='Kategori Produk', help='Kosong = semua kategori.')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)


class Document(models.Model):
    _inherit = 'clickerp.documents.document'

    pi_document_type_id = fields.Many2one('pi.product.document.type', 'Jenis Dokumen Produk', ondelete='restrict',
                                          help='Diisi untuk datasheet/sertifikat produk. Tautkan dokumen ke produknya.')


class Verification(models.Model):
    _name = 'pi.verification'
    _description = 'Verifikasi Teknis Produk'
    _order = 'id desc'

    name = fields.Char(compute='_compute_name', store=True)
    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, ondelete='cascade', index=True)
    result = fields.Selection([('pending', 'Menunggu'), ('passed', 'Lulus'), ('passed_with_conditions', 'Lulus Bersyarat'),
                               ('failed', 'Gagal')], 'Hasil', default='pending', required=True, readonly=True)
    notes = fields.Text('Catatan / Bukti', help='Ringkas apa yang diperiksa (spesifikasi, datasheet, uji sampel).')
    verifier_id = fields.Many2one('res.users', 'Diverifikasi Oleh', readonly=True)
    verified_at = fields.Datetime('Waktu Verifikasi', readonly=True)
    valid_until_date = fields.Date('Verifikasi Berlaku Sampai', help='Kosong = tidak kedaluwarsa.')
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)

    @api.depends('product_tmpl_id', 'create_date')
    def _compute_name(self):
        for rec in self:
            rec.name = 'Verifikasi: %s' % (rec.product_tmpl_id.name or '')

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            for vals in vals_list:
                vals.update(result='pending', verifier_id=False, verified_at=False)
        return super().create(vals_list)

    def write(self, vals):
        if not is_internal(self.env):
            if {'result', 'verifier_id', 'verified_at'} & set(vals):
                raise AccessError(self.env._('Hasil verifikasi ditetapkan lewat tombol "Nyatakan Lulus/Gagal".'))
            if any(r.result != 'pending' for r in self):
                raise UserError(self.env._('Verifikasi yang sudah diputuskan tidak dapat diubah. Buat verifikasi baru.'))
        return super().write(vals)

    def unlink(self):
        if any(r.result != 'pending' for r in self):
            raise UserError(self.env._('Verifikasi yang sudah diputuskan tidak dapat dihapus.'))
        return super().unlink()

    def _is_valid_at(self, at):
        self.ensure_one()
        if self.result not in ('passed', 'passed_with_conditions'):
            return False
        if not self.valid_until_date:
            return True
        return at < local_end_of_day_inclusive(self.valid_until_date, pi_timezone(self.env, self.company_id))

    def _decide(self, result):
        if not self.env.user.has_group('clickerp_pi_core.group_pi_technical'):
            raise AccessError(self.env._('Hanya peran Verifikator Teknis yang dapat memutuskan verifikasi.'))
        self.check_access('write')
        for rec in self:
            if rec.result != 'pending':
                raise UserError(self.env._('Verifikasi ini sudah diputuskan.'))
            internal(rec).write({'result': result, 'verifier_id': self.env.uid, 'verified_at': self.env.cr.now()})
            self.env['pi.decision']._log('verification', rec, result, self.env._('%(p)s: %(r)s', p=rec.product_tmpl_id.name,
                                         r=dict(self._fields['result'].selection)[result]), reason=rec.notes)
            self.env['clickerp.domain.event']._emit(
                'pi.verification.failed' if result == 'failed' else 'pi.verification.passed', rec,
                {'product_tmpl_id': rec.product_tmpl_id.id}, key=f'pi.verification:{rec.id}')
        self.product_tmpl_id._pi_refresh_eligibility()
        return True

    def action_pass(self):
        return self._decide('passed')

    def action_pass_conditional(self):
        return self._decide('passed_with_conditions')

    def action_fail(self):
        return self._decide('failed')
