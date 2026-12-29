from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.sql import escape_like_value

from ..models.ticket import WARRANTY
from ..models.warranty import warranty_end

LIMIT = 100


class Delivered(models.TransientModel):
    """Barang yang pernah dikirim ke pelanggan tiket. Ringkasan tanpa harga, jadi agen tidak perlu hak buka pesanan."""
    _name = 'clickerp.helpdesk.delivered'
    _description = 'Barang yang Pernah Dikirim'

    ticket_id = fields.Many2one('clickerp.helpdesk.ticket', required=True, readonly=True, ondelete='cascade')
    partner_id = fields.Many2one(related='ticket_id.partner_id', string='Pelanggan')
    keyword = fields.Char('Cari', help='Nama atau kode produk, nomor seri, atau nomor pesanan.')
    line_ids = fields.One2many('clickerp.helpdesk.delivered.line', 'wizard_id', readonly=True)
    note = fields.Char(readonly=True)

    @api.model
    def _open(self, ticket):
        if not ticket.partner_id:
            raise UserError(self.env._('Pilih pelanggannya dulu, atau langsung ketik nomor serinya.'))
        ticket.check_access('write')
        wizard = self.create({'ticket_id': ticket.id})
        wizard._load()
        return wizard._action()

    def _action(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Barang yang Pernah Dikirim'), 'res_model': self._name, 'res_id': self.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def action_search(self):
        self.ensure_one()
        self._load()
        return self._action()

    def _load(self):
        ticket = self.ticket_id
        Line = self.env['stock.move.line'].sudo()
        domain = Line._delivered_domain(ticket.company_id or self.env.company, ticket.partner_id.sudo())
        word = escape_like_value((self.keyword or '').strip())
        if word:
            domain += ['|', '|', '|', ('product_id.name', 'ilike', word), ('product_id.default_code', 'ilike', word), ('lot_id.name', 'ilike', word),
                       ('move_id.sale_line_id.order_id.name', 'ilike', word)]
        found = Line.search(domain, order='date desc, id desc', limit=LIMIT + 1)
        today, rows = fields.Date.context_today(self), []
        for line in found[:LIMIT]:
            day, months = line._delivery_date(), line._delivery_warranty()[0]
            end = warranty_end(line._warranty_start()[0], months)
            rows.append((0, 0, {
                'move_line_ref': line.id, 'product_id': line.product_id.id, 'serial': line.lot_id.name, 'qty': line.quantity,
                'order_name': line.move_id.sale_line_id.order_id.name, 'delivery_name': line.picking_id.name, 'delivered_on': day,
                'warranty_end': end, 'warranty_state': 'unknown' if not end else 'valid' if today <= end else 'expired'}))
        self.line_ids = [(5, 0, 0)] + rows
        self.note = self.env._('Hanya %s pengiriman terbaru yang tampil. Persempit dengan kata kunci.', LIMIT) if len(found) > LIMIT else \
            False if rows else self.env._('Tidak ada pengiriman yang cocok untuk pelanggan ini.')


class DeliveredLine(models.TransientModel):
    _name = 'clickerp.helpdesk.delivered.line'
    _description = 'Baris Barang yang Pernah Dikirim'

    wizard_id = fields.Many2one('clickerp.helpdesk.delivered', required=True, ondelete='cascade')
    move_line_ref = fields.Integer(readonly=True)
    product_id = fields.Many2one('product.product', 'Produk', readonly=True)
    serial = fields.Char('Nomor Seri', readonly=True)
    qty = fields.Float('Jumlah', readonly=True, digits='Product Unit')
    order_name = fields.Char('Pesanan', readonly=True)
    delivery_name = fields.Char('Pengiriman', readonly=True)
    delivered_on = fields.Date('Tanggal Kirim', readonly=True)
    warranty_end = fields.Date('Garansi Sampai', readonly=True)
    warranty_state = fields.Selection(WARRANTY, 'Garansi', readonly=True)

    def action_choose(self):
        self.ensure_one()
        ticket = self.wizard_id.ticket_id
        Line = self.env['stock.move.line'].sudo()
        line = Line.search(Line._delivered_domain(ticket.company_id or self.env.company, ticket.partner_id.sudo()) + [('id', '=', self.move_line_ref)])
        if not line:
            raise UserError(self.env._('Pengiriman ini tidak lagi tersedia. Tutup lalu buka daftarnya kembali.'))
        ticket.write({'delivery_line_id': line.id, 'serial': line.lot_id.name})
        return {'type': 'ir.actions.act_window_close'}
