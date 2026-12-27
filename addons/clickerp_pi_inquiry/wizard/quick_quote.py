from odoo import api, fields, models
from odoo.exceptions import UserError


class QuickQuote(models.TransientModel):
    _name = 'pi.quick.quote'
    _description = 'Penawaran Cepat'

    lead_id = fields.Many2one('crm.lead', 'Lead', required=True, readonly=True)
    partner_id = fields.Many2one('res.partner', 'Pelanggan', compute='_compute_partner', store=True, readonly=False)
    lead_partner_name = fields.Char(related='lead_id.partner_name')
    lead_email = fields.Char(related='lead_id.email_from')
    lead_phone = fields.Char(related='lead_id.phone')
    line_ids = fields.One2many('pi.quick.quote.line', 'wizard_id', 'Produk')

    @api.depends('lead_id')
    def _compute_partner(self):
        for rec in self:
            rec.partner_id = rec.lead_id.partner_id

    def action_create(self):
        self.ensure_one()
        self.lead_id.check_access('write')
        items = [{'product': l.product_tmpl_id, 'variant': l.product_id, 'qty': l.qty, 'inquiry_line': l.inquiry_line_id} for l in self.line_ids]
        if not items:
            raise UserError(self.env._('Tambahkan minimal satu produk yang layak.'))
        order = self.env['pi.quote.builder']._create_order(self.lead_id, self.partner_id, items,
                                                           self.lead_id.company_id or self.env.company)
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': order.id, 'view_mode': 'form'}


class QuickQuoteLine(models.TransientModel):
    _name = 'pi.quick.quote.line'
    _description = 'Baris Penawaran Cepat'

    wizard_id = fields.Many2one('pi.quick.quote', required=True, ondelete='cascade')
    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, domain=[('sale_ok', '=', True)])
    product_id = fields.Many2one('product.product', 'Varian', domain="[('product_tmpl_id', '=', product_tmpl_id)]")
    needs_variant = fields.Boolean(compute='_compute_eligibility')
    qty = fields.Float('Jumlah', default=1.0, required=True)
    inquiry_line_id = fields.Many2one('pi.inquiry.line', readonly=True)
    eligibility_status = fields.Selection(lambda s: s.env['product.template']._fields['pi_eligibility_status'].selection,
                                          'Kelayakan', compute='_compute_eligibility')

    @api.depends('product_tmpl_id', 'qty')
    def _compute_eligibility(self):
        for rec in self:
            product = rec.product_tmpl_id
            rec.needs_variant = len(product.product_variant_ids) > 1
            rec.eligibility_status = self.env['pi.commercial.service'].check_offer_eligibility(
                product, context='quotation', qty=rec.qty)[product.id]['status'] if product else False

    @api.onchange('product_tmpl_id')
    def _onchange_product_tmpl_id(self):
        for rec in self:
            if rec.product_id.product_tmpl_id != rec.product_tmpl_id:
                rec.product_id = False
