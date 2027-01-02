from odoo import api, fields, models
from odoo.tools import format_date

from odoo.addons.clickerp_pi_pricing.models.inquiry import FIXED_SOURCES, D


class Inquiry(models.Model):
    _inherit = 'pi.inquiry'

    @api.depends('partner_id', 'company_id')
    def _compute_payment_term_id(self):
        """Tanpa termin pelanggan, harga dihitung dengan termin standar perusahaan: sama dengan yang nanti dipakai penawarannya."""
        super()._compute_payment_term_id()
        for rec in self.filtered(lambda r: r.partner_id and not r.payment_term_id):
            rec.payment_term_id = self.env['clickerp.sale.control']._for(rec.company_id or self.env.company).payment_term_id


class InquiryLine(models.Model):
    _inherit = 'pi.inquiry.line'

    price_source = fields.Selection(selection_add=[('catalog', 'Harga katalog')], ondelete={'catalog': 'set null'})

    def _classify(self):
        """Produk tanpa versi penawaran dinilai dari harga katalognya: siap selama masa berlakunya belum lewat."""
        res = super()._classify()
        touched = self.browse()
        for line in self.filtered(lambda line: line.product_tmpl_id and line.eligibility_status == 'no_offer' and line.match_status == 'incomplete'):
            product = line.product_tmpl_id
            until = product.price_valid_until and format_date(self.env, product.price_valid_until)
            if product._catalog_price_ready():
                values = {'match_status': 'ready' if line._chosen_variant() else 'pending', 'eligibility_note': self.env._('Harga katalog, berlaku sampai %s.', until),
                          'next_action': False if line._chosen_variant() else self.env._('Pilih varian.')}
            elif product.price_expired:
                values = {'match_status': 'expired', 'eligibility_note': self.env._('Harganya lewat masa berlaku sejak %s.', until), 'next_action': self.env._('Klik “Cek Harga”.')}
            else:
                continue
            super(InquiryLine, line.sudo()).write(values)
            touched |= line
        touched.inquiry_id._update_state()
        return res

    def _pricing_run(self):
        """Harga katalog yang masa berlakunya baru dipastikan didahulukan dari usulan hitungan. Harga yang diketik atau disetujui orang tidak disentuh."""
        super()._pricing_run()
        Service = self.env['pi.pricing.service']
        for line in self.filtered(lambda line: not line.sale_line_id):
            rec = line.sudo()
            product = rec.product_tmpl_id
            if rec.price_source in FIXED_SOURCES or rec.eligibility_status != 'no_offer' or not product or not product._catalog_price_ready():
                continue
            ctx, company = line._pricing_context(), rec.company_id or self.env.company
            price = product.currency_id._convert(product.uom_id._compute_price(product.list_price, rec.uom_id or product.uom_id), rec.pricing_currency_id, company, fields.Date.context_today(self))
            line._pricing_store({'selected_unit_price': price, 'price_source': 'catalog', 'pricing_status': Service._status_for(Service._calculate(ctx), D(price), False)})

    def _pricing_blockers(self, quantities=None):
        """Harga katalog tidak menunggu biaya; yang di bawah batas tetap menunggu persetujuan."""
        problems = super()._pricing_blockers(quantities)
        catalog = {line.id for line in self if line.sudo().price_source == 'catalog'}
        return [problem for problem in problems if problem['line_id'] not in catalog or problem['status'] == 'below_floor_pending_approval']
