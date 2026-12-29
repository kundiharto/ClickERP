"""Penerimaan barang titipan: penerimaan biasa yang pemiliknya diisi pemasoknya."""
from odoo import api, fields, models
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    consign_in = fields.Boolean('Barang Titipan', help='Barangnya tetap milik pemasok sampai terjual, jadi tidak masuk nilai persediaan kita.')
    consign_offer = fields.Boolean(compute='_compute_consign_offer', compute_sudo=True)

    def _consign_agreement(self):
        self.ensure_one()
        partner = self.partner_id.commercial_partner_id
        return partner and self.picking_type_code == 'incoming' and self.env['clickerp.consign.vendor'].sudo().search([('partner_id', '=', partner._origin.id or partner.id), ('company_id', '=', (self.company_id or self.env.company).id)], limit=1)

    @api.depends('partner_id', 'picking_type_id', 'consign_in')
    def _compute_consign_offer(self):
        """Hanya pada penerimaan tanpa PO dari pemasok yang memang menitip."""
        for picking in self:
            company = picking.company_id or self.env.company
            picking.consign_offer = company.consign_in and not picking.move_ids.purchase_line_id and bool(picking.consign_in or picking._consign_agreement())

    @api.onchange('partner_id', 'picking_type_id')
    def _onchange_consign_partner(self):
        if not self._origin.id and not self.move_ids.purchase_line_id and (self.company_id or self.env.company).consign_in:
            self.consign_in = bool(self._consign_agreement())

    @api.onchange('consign_in')
    def _onchange_consign_in(self):
        self.owner_id = self.partner_id.commercial_partner_id if self.consign_in else False

    @api.model_create_multi
    def create(self, vals_list):
        pickings = super().create(vals_list)
        pickings.filtered('consign_in')._consign_own()
        return pickings

    def write(self, vals):
        res = super().write(vals)
        if vals.get('consign_in') or 'partner_id' in vals:
            self.filtered(lambda p: p.consign_in and p.state not in ('done', 'cancel'))._consign_own()
        elif 'consign_in' in vals:
            self.filtered(lambda p: p.owner_id and p.state not in ('done', 'cancel')).owner_id = False
        return res

    def _consign_own(self):
        for picking in self:
            owner = picking.partner_id.commercial_partner_id
            if picking.owner_id != owner:
                picking.owner_id = owner

    def _action_done(self):
        for picking in self:
            if picking.consign_in and not picking.partner_id:
                raise UserError(self.env._('Isi pemasoknya dulu, supaya barang titipannya jelas milik siapa.'))
            bought = picking.move_ids.filtered(lambda m: m.purchase_line_id and m.location_id.usage == 'supplier')
            owners = picking.owner_id | bought.move_line_ids.owner_id
            if bought and (picking.consign_in or picking._consign_owners(owners)):
                raise UserError(self.env._('%s dari order pembelian, jadi barangnya dibeli, bukan dititipkan. Matikan “Barang Titipan” dan kosongkan pemiliknya.', picking.name))
            if picking.consign_in:
                picking._consign_own()      # pemiliknya selalu pemasoknya, walau sempat diganti
            elif picking.location_id.usage == 'supplier' and not bought and picking._consign_owners(picking.owner_id):
                picking.consign_in = True
        return super()._action_done()

    def _consign_owners(self, owners):
        """Di antara pemilik ini, yang memang pemasok penitip."""
        found = self.env['clickerp.consign.vendor'].sudo().with_context(active_test=False).search([('partner_id', 'in', owners.commercial_partner_id.ids), ('company_id', '=', self.company_id.id)]).partner_id if owners else owners
        return owners.filtered(lambda o: o.commercial_partner_id in found)
