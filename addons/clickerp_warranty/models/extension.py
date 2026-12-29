from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

STATES = [('quoted', 'Ditawarkan'), ('active', 'Berlaku'), ('cancel', 'Batal')]


class WarrantyExtension(models.Model):
    """Satu perpanjangan untuk satu alat: dijual lewat pesanan, atau diberikan manajer dengan alasan."""
    _name = 'clickerp.warranty.extension'
    _description = 'Perpanjangan Garansi'
    _order = 'id'

    unit_id = fields.Many2one('clickerp.customer.unit', 'Alat', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='unit_id.company_id', store=True)
    months = fields.Integer('Lama (bulan)', required=True, readonly=True)
    order_line_id = fields.Many2one('sale.order.line', readonly=True, ondelete='set null', index='btree_not_null', groups='sales_team.group_sale_salesman')
    order_name = fields.Char('Pesanan', related='order_line_id.order_id.name', related_sudo=True)
    granted_by = fields.Many2one('res.users', 'Diberikan Oleh', readonly=True)
    reason = fields.Char('Alasan', readonly=True)
    valid_until = fields.Date(related='order_line_id.order_id.validity_date', related_sudo=True, store=True)
    given_on = fields.Date('Mulai Disetujui', compute='_compute_state', store=True, compute_sudo=True)
    state = fields.Selection(STATES, 'Status', compute='_compute_state', store=True, compute_sudo=True)

    @api.depends('order_line_id.order_id.state', 'order_line_id.order_id.date_order', 'order_line_id.product_uom_qty', 'granted_by')
    def _compute_state(self):
        for rec in self:
            order = rec.order_line_id.order_id
            if rec.granted_by:
                rec.state, rec.given_on = 'active', rec.given_on or rec.unit_id.company_id._clickerp_local_day()
            elif not order or order.state == 'cancel' or order.state == 'sale' and not rec.order_line_id.product_uom_qty:
                rec.state, rec.given_on = 'cancel', False
            else:
                rec.state = 'active' if order.state == 'sale' else 'quoted'
                rec.given_on = rec.unit_id.company_id._clickerp_local_day(order.date_order) if order.state == 'sale' else False

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('Perpanjangan dibuat dari tombol di kartu alatnya.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            raise AccessError(self.env._('Perpanjangan mengikuti pesanannya dan tidak dapat diubah di sini.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        if not self.env.su:
            raise UserError(self.env._('Riwayat perpanjangan tidak dapat dihapus.'))
