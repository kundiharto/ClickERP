"""Jembatan analisis biaya → versi penawaran (draf): biaya mendarat, dasar kutipan, dan masa berlakunya terbawa."""
from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_pi_core.models.util import internal


class CostToVersion(models.TransientModel):
    _name = 'pi.cost.to.version'
    _description = 'Pakai Analisis Biaya di Versi Penawaran'

    analysis_id = fields.Many2one('pi.cost.analysis', 'Analisis Biaya', required=True, readonly=True)
    currency_id = fields.Many2one('res.currency', 'Mata Uang Jual', required=True, default=lambda s: s.env.company.currency_id)
    selling_price = fields.Monetary('Harga Jual', currency_field='currency_id', required=True)
    valid_until_date = fields.Date('Harga & Penawaran Berlaku Sampai', required=True,
                                   help='Tidak boleh melewati masa berlaku kutipan/biaya bila Anda ingin versi ini tetap layak sampai akhir.')
    warranty_months = fields.Integer('Garansi (bulan)')

    @api.model
    def default_get(self, fields_list):
        """Yang sudah ada di kutipan/biaya tidak ditanyakan lagi: masa berlaku (batas tersempit), garansi, mata uang jual terakhir.
        Harga jual sengaja TIDAK diisi: itu keputusan harga yang disetujui Penyetuju Harga."""
        values = super().default_get(fields_list)
        analysis = self.env['pi.cost.analysis'].browse(values.get('analysis_id') or self.env.context.get('default_analysis_id')).exists()
        if not analysis:
            return values
        limits = [d for d in (analysis.valid_until_date, analysis.quotation_id.valid_until_date) if d]
        previous = self.env['pi.offer.version'].search([('product_tmpl_id', '=', analysis.product_tmpl_id.id),
                                                        ('company_id', '=', analysis.company_id.id)], order='id desc', limit=1)
        found = {'valid_until_date': min(limits) if limits else False,
                 'warranty_months': analysis.quotation_line_id.warranty_months,
                 'currency_id': previous.currency_id.id}
        values.update({k: v for k, v in found.items() if v and k in fields_list})
        return values

    def action_create(self):
        self.ensure_one()
        analysis = self.analysis_id
        self.env['pi.offer.version'].check_access('create')
        if analysis.state != 'approved':
            raise UserError(self.env._('Analisis biaya "%s" belum disetujui Finance. Ajukan dan setujui dulu; setelah itu harga jual dapat disusun.', analysis.display_name))
        if analysis.basis_changed:
            raise UserError(self.env._('Dasar biaya analisis ini sudah berubah. Buat analisis baru lebih dulu.'))
        quote, line = analysis.quotation_id, analysis.quotation_line_id
        product = analysis.product_tmpl_id
        offer = self.env['pi.offer'].search([('product_tmpl_id', '=', product.id), ('scope', '=', 'default'), ('company_id', '=', analysis.company_id.id)], limit=1) \
            or self.env['pi.offer'].create({'product_tmpl_id': product.id, 'company_id': analysis.company_id.id})
        company_currency = analysis.currency_id
        rate = 1.0 if self.currency_id == company_currency else company_currency._get_conversion_rate(company_currency, self.currency_id, analysis.company_id, fields.Date.context_today(self))
        version = self.env['pi.offer.version'].create({
            'offer_id': offer.id, 'selling_price': self.selling_price, 'currency_id': self.currency_id.id,
            'supplier_id': quote.partner_id.id, 'purchase_cost': analysis.landed_per_unit, 'cost_currency_id': company_currency.id, 'fx_rate': rate,
            'warranty_months': self.warranty_months or line.warranty_months, 'warranty_terms': line.warranty_text or False,
            'lead_time_days': line.lead_time_days, 'valid_until_date': self.valid_until_date,
            'offer_kind': 'service' if product.type == 'service' else 'goods'})
        internal(version.sudo()).write({'quotation_line_id': line.id, 'cost_analysis_id': analysis.id})
        Validity = self.env['pi.validity']
        for kind, until in (('supplier_quotation', quote.valid_until_date), ('purchase_cost', analysis.valid_until_date or quote.valid_until_date),
                            ('lead_time', quote.valid_until_date)):
            Validity.create({'kind': kind, 'target_model': 'pi.offer.version', 'target_id': version.id, 'end_date': until,
                             'source': analysis.display_name, 'company_id': analysis.company_id.id})
        version.message_post(body=self.env._('Dibuat dari analisis biaya %(a)s (kutipan %(q)s). Tambahkan konfirmasi ketersediaan lalu ajukan persetujuan harga.',
                                             a=analysis.display_name, q=quote.display_name))
        return {'type': 'ir.actions.act_window', 'res_model': 'pi.offer.version', 'res_id': version.id, 'view_mode': 'form'}
