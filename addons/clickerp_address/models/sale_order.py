from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # Pelanggan dengan beberapa proyek: tujuannya terlihat walau pengaturan Alamat Pelanggan mati
    shipping_customer_id = fields.Many2one(related='partner_id.commercial_partner_id', string='Induk pelanggan')
    shipping_choice_count = fields.Integer('Jumlah alamat pengiriman', compute='_compute_shipping_choice')
    shipping_auto_picked = fields.Boolean('Alamat tujuan terpilih otomatis', compute='_compute_shipping_choice',
                                          help='Pelanggan punya beberapa alamat pengiriman dan yang terpakai masih pilihan otomatis.')

    @api.depends('partner_id', 'partner_shipping_id')
    def _compute_shipping_choice(self):
        counts = dict(self.env['res.partner']._read_group(
            [('type', '=', 'delivery'), ('commercial_partner_id', 'in', self.partner_id.commercial_partner_id.ids)],
            ['commercial_partner_id'], ['__count']))
        for order in self:
            partner = order.partner_id
            count = order.shipping_choice_count = counts.get(partner.commercial_partner_id._origin, 0)
            # Proyek yang dipilih langsung sebagai pelanggan sudah merupakan pilihan sendiri
            order.shipping_auto_picked = count > 1 and partner.type != 'delivery' and (
                order.partner_shipping_id._origin.id == partner.address_get(['delivery'])['delivery'])
