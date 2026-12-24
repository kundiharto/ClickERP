from odoo import api, models


class Inquiry(models.Model):
    _inherit = 'pi.inquiry'

    @api.depends('partner_id', 'company_id')
    def _compute_payment_term_id(self):
        """Tanpa termin pelanggan, harga dihitung dengan termin standar perusahaan: sama dengan yang nanti dipakai penawarannya."""
        super()._compute_payment_term_id()
        for rec in self.filtered(lambda r: r.partner_id and not r.payment_term_id):
            rec.payment_term_id = self.env['clickerp.sale.control']._for(rec.company_id or self.env.company).payment_term_id
