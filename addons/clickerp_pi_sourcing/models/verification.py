"""Verifikasi pemasok dan evaluasi komersial: memperluas `pi.verification` milik pi_core (jenis baru, daftar periksa, templat)."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.clickerp_pi_core.models.util import is_internal

PURCHASING = 'clickerp_pi_core.group_pi_purchasing'
FINANCE = 'clickerp_pi_core.group_pi_finance'
ITEM_RESULTS = [('pending', 'Belum diperiksa'), ('passed', 'Sesuai'), ('failed', 'Tidak sesuai'), ('na', 'Tidak berlaku')]


class Verification(models.Model):
    _inherit = 'pi.verification'

    kind = fields.Selection(selection_add=[('supplier', 'Pemasok'), ('commercial', 'Evaluasi Komersial')], ondelete={'supplier': 'cascade', 'commercial': 'cascade'})
    supplier_profile_id = fields.Many2one('pi.supplier.profile', 'Profil Pemasok', ondelete='cascade', index=True)
    partner_id = fields.Many2one(related='supplier_profile_id.partner_id', string='Pemasok', store=True)
    quotation_id = fields.Many2one('pi.supplier.quotation', 'Kutipan Dievaluasi', ondelete='set null')
    template_id = fields.Many2one('pi.verification.template', 'Daftar Periksa', domain="[('kind', '=', kind)]", ondelete='set null')
    item_ids = fields.One2many('pi.verification.item', 'verification_id', 'Butir Pemeriksaan', copy=True)
    item_summary = fields.Char('Ringkasan Butir', compute='_compute_item_summary')

    @api.depends('kind', 'product_tmpl_id', 'supplier_profile_id', 'create_date')
    def _compute_name(self):
        super()._compute_name()
        for rec in self:
            if rec.kind == 'supplier':
                rec.name = 'Verifikasi pemasok: %s' % (rec.supplier_profile_id.display_name or '')
            elif rec.kind == 'commercial':
                rec.name = 'Evaluasi komersial: %s' % (rec.product_tmpl_id.name or '')

    @api.depends('item_ids.result', 'item_ids.mandatory')
    def _compute_item_summary(self):
        for rec in self:
            items = rec.item_ids
            if not items:
                rec.item_summary = False
                continue
            rec.item_summary = self.env._('%(ok)s sesuai · %(bad)s tidak sesuai · %(todo)s belum diperiksa',
                                          ok=len(items.filtered(lambda i: i.result in ('passed', 'na'))),
                                          bad=len(items.filtered(lambda i: i.result == 'failed')),
                                          todo=len(items.filtered(lambda i: i.result == 'pending')))

    @api.constrains('kind', 'supplier_profile_id', 'product_tmpl_id')
    def _check_subject(self):
        for rec in self:
            if rec.kind == 'supplier' and not rec.supplier_profile_id:
                raise ValidationError(self.env._('Pilih profil pemasok yang diverifikasi.'))
            if rec.kind == 'commercial' and not rec.product_tmpl_id:
                raise ValidationError(self.env._('Pilih produk yang dievaluasi secara komersial.'))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for rec in records:
            if rec.kind in ('supplier', 'commercial') and not rec.item_ids:
                template = rec.template_id or self.env['pi.verification.template'].sudo().search([('kind', '=', rec.kind)], limit=1)
                if template:
                    rec.sudo().template_id = template
                    for item in template.item_ids:
                        self.env['pi.verification.item'].sudo().create({
                            'verification_id': rec.id, 'sequence': item.sequence, 'criterion': item.criterion, 'mandatory': item.mandatory})
        return records

    def _decide_group(self):
        return {'supplier': PURCHASING, 'commercial': FINANCE}.get(self.kind) or super()._decide_group()

    def _decide(self, result):
        for rec in self.filtered(lambda r: r.kind in ('supplier', 'commercial')):
            if not self.env.user.has_group(rec._decide_group()):
                raise AccessError(self.env._('Peran Anda tidak boleh memutuskan verifikasi jenis ini (diperlukan: %s).',
                                             self.env.ref(rec._decide_group()).name))
            items = rec.item_ids
            if result == 'passed':
                pending = items.filtered(lambda i: i.mandatory and i.result == 'pending')
                failed = items.filtered(lambda i: i.mandatory and i.result == 'failed')
                if pending:
                    raise UserError(self.env._('Masih ada %s butir wajib yang belum diperiksa. Isi hasilnya, lalu nyatakan lulus.', len(pending)))
                if failed:
                    raise UserError(self.env._('Ada butir wajib yang tidak sesuai (%s). Gunakan "Lulus Bersyarat" dengan catatan, atau "Nyatakan Gagal".',
                                               ', '.join(failed.mapped('criterion'))))
            if result == 'passed_with_conditions' and not (rec.notes or '').strip():
                raise UserError(self.env._('Lulus bersyarat perlu catatan syaratnya. Isi "Catatan / Bukti", lalu klik "Lulus Bersyarat".'))
        return super()._decide(result)



class VerificationItem(models.Model):
    _name = 'pi.verification.item'
    _description = 'Butir Pemeriksaan Verifikasi'
    _order = 'verification_id, sequence, id'

    verification_id = fields.Many2one('pi.verification', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='verification_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    criterion = fields.Char('Kriteria', required=True)
    mandatory = fields.Boolean('Wajib', default=True)
    result = fields.Selection(ITEM_RESULTS, 'Hasil', default='pending', required=True)
    evidence = fields.Char('Bukti / Catatan', help='Mis. nomor surat otorisasi, tautan referensi, nama pihak yang dihubungi.')
    document_id = fields.Many2one('clickerp.documents.document', 'Dokumen Bukti', ondelete='set null')

    def _check_pending(self, verifications):
        if not is_internal(self.env) and verifications.filtered(lambda v: v.result != 'pending'):
            raise UserError(self.env._('Verifikasi yang sudah diputuskan tidak dapat diubah. Buat verifikasi baru.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_pending(self.env['pi.verification'].browse([v['verification_id'] for v in vals_list if v.get('verification_id')]))
        return super().create(vals_list)

    def write(self, vals):
        self._check_pending(self.verification_id)
        return super().write(vals)

    def unlink(self):
        self._check_pending(self.verification_id)
        return super().unlink()


class VerificationTemplate(models.Model):
    _name = 'pi.verification.template'
    _description = 'Templat Daftar Periksa Verifikasi'
    _order = 'kind, sequence, id'

    name = fields.Char('Nama Daftar Periksa', required=True)
    kind = fields.Selection([('supplier', 'Pemasok'), ('commercial', 'Evaluasi Komersial')], 'Jenis', required=True)
    sequence = fields.Integer(default=10, help='Daftar periksa dengan urutan terkecil dipakai otomatis.')
    active = fields.Boolean(default=True)
    item_ids = fields.One2many('pi.verification.template.item', 'template_id', 'Butir', copy=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company)


class VerificationTemplateItem(models.Model):
    _name = 'pi.verification.template.item'
    _description = 'Butir Templat Verifikasi'
    _order = 'template_id, sequence, id'

    template_id = fields.Many2one('pi.verification.template', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='template_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    criterion = fields.Char('Kriteria', required=True)
    mandatory = fields.Boolean('Wajib', default=True)


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    pi_quotation_count = fields.Integer('Kutipan Pemasok', compute='_compute_pi_quotation_count')

    def _compute_pi_quotation_count(self):
        allowed = self.env['pi.supplier.quotation.line'].has_access('read')
        data = self.env['pi.supplier.quotation.line']._read_group([('product_tmpl_id', 'in', self.ids)], ['product_tmpl_id'], ['__count']) if allowed else []
        counts = {product.id: count for product, count in data}
        for rec in self:
            rec.pi_quotation_count = counts.get(rec.id, 0)

    def action_pi_open_quotations(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kutipan Pemasok'), 'res_model': 'pi.supplier.quotation.line',
                'view_mode': 'list,form', 'domain': [('product_tmpl_id', '=', self.id)]}

    def action_pi_request_commercial_evaluation(self):
        self.ensure_one()
        record = self.env['pi.verification'].search([('product_tmpl_id', '=', self.id), ('kind', '=', 'commercial'), ('result', '=', 'pending')], limit=1) \
            or self.env['pi.verification'].create({'kind': 'commercial', 'product_tmpl_id': self.id})
        return {'type': 'ir.actions.act_window', 'res_model': 'pi.verification', 'res_id': record.id, 'view_mode': 'form'}

    def action_pi_approve(self):
        """Evaluasi komersial yang gagal menghalangi persetujuan produk (selain verifikasi teknis di pi_core)."""
        for rec in self:
            latest = self.env['pi.verification'].sudo().search([('product_tmpl_id', '=', rec.id), ('kind', '=', 'commercial'),
                                                                ('result', '!=', 'pending')], order='verified_at desc, id desc', limit=1)
            if latest and latest.result == 'failed':
                raise UserError(self.env._('Evaluasi komersial %s gagal. Perbaiki biaya/pemasok lalu minta evaluasi komersial baru sebelum menyetujui produk.', rec.name))
        return super().action_pi_approve()
