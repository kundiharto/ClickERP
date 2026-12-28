"""Baris sewa di penawaran. Jadwalnya baru dipesan saat pesanannya dikonfirmasi."""
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

RENTAL = {'rental_equipment_id', 'rental_date_out', 'rental_date_back', 'rental_deposit'}


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    rental_ids = fields.One2many('clickerp.rental', 'order_id', 'Sewa')
    rental_count = fields.Integer('Jumlah Sewa', compute='_compute_rental_count', compute_sudo=True)
    rental_deposit_total = fields.Monetary('Deposit Sewa', compute='_compute_rental_deposit_total', help='Titipan yang dibayar terpisah dan dikembalikan. Tidak termasuk total pesanan.')
    rental_used = fields.Boolean(compute='_compute_rental_deposit_total')
    rental_offered = fields.Boolean(compute='_compute_rental_offered', compute_sudo=True)

    @api.depends('rental_ids')
    def _compute_rental_count(self):
        for order in self:
            order.rental_count = len(order.rental_ids)

    @api.depends('order_line.rental_deposit', 'order_line.rental_equipment_id')
    def _compute_rental_deposit_total(self):
        for order in self:
            order.rental_deposit_total = sum(order.order_line.mapped('rental_deposit'))
            order.rental_used = bool(order.order_line.rental_equipment_id)

    @api.depends('company_id')
    def _compute_rental_offered(self):
        """Tombol sewa hanya ada bagi perusahaan yang memang punya alat sewa."""
        for order in self:
            order.rental_offered = bool(self.env['maintenance.equipment'].search_count([('rental_ok', '=', True), ('company_id', 'in', (False, order.company_id.id))], limit=1))

    def action_rental_add(self):
        self.ensure_one()
        self.check_access('write')
        return self._rental_plan()

    def _rental_plan(self, line=None):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ubah Sewa') if line else self.env._('Tambah Sewa'), 'res_model': 'clickerp.rental.plan', 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
                'res_id': line._rental_plan_record().id if line else False, 'context': {'default_order_id': self.id}}

    def action_open_rentals(self):
        self.ensure_one()
        action = {**self.env['ir.actions.act_window']._for_xml_id('clickerp_rental.action_rental'), 'domain': [('order_id', '=', self.id)], 'context': {}}
        if len(self.rental_ids) == 1:
            action.update(res_id=self.rental_ids.id, views=[(False, 'form')])
        return action

    def _action_confirm(self):
        result = super()._action_confirm()
        self.env['clickerp.rental']._reserve(self.order_line._rental_waiting())
        return result

    def _action_cancel(self):
        rentals = self.sudo().rental_ids
        if away := rentals.filtered(lambda rental: rental.state == 'out'):
            raise UserError(self.env._('%s masih di pelanggan. Terima dulu alatnya, lalu batalkan pesanannya.', ', '.join(away.equipment_id.mapped('name'))))
        rentals.filtered(lambda rental: rental.state == 'reserved')._cancel()
        return super()._action_cancel()


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    rental_equipment_id = fields.Many2one('maintenance.equipment', 'Alat Sewa', readonly=True, index='btree_not_null', ondelete='restrict')
    rental_date_out = fields.Date('Tanggal Keluar', readonly=True)
    rental_date_back = fields.Date('Tanggal Kembali', readonly=True)
    rental_deposit = fields.Monetary('Deposit Sewa', readonly=True)
    rental_ids = fields.One2many('clickerp.rental', 'order_line_id', 'Jadwal Sewa')

    @api.constrains('rental_equipment_id', 'rental_date_out', 'rental_date_back', 'product_uom_qty')
    def _check_rental(self):
        for line in self.filtered('rental_equipment_id'):
            if not line.rental_date_out or not line.rental_date_back or line.rental_date_back < line.rental_date_out:
                raise ValidationError(self.env._('Tanggal kembali tidak boleh sebelum tanggal keluar.'))
            if line.product_uom_qty not in (0, 1):
                raise ValidationError(self.env._('Satu baris sewa untuk satu alat. Klik “Tambah Sewa” untuk alat berikutnya, atau ikon kalender untuk mengubah tanggalnya.'))

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        self.env['clickerp.rental']._reserve(lines.filtered(lambda line: line.order_id.state == 'sale')._rental_waiting())
        return lines

    def write(self, vals):
        if RENTAL & set(vals) and not self.env.su and any(line.state == 'sale' and line.rental_equipment_id for line in self):
            raise UserError(self.env._('Jadwalnya sudah dipesan. Buka sewanya, lalu klik “Perpanjang” atau “Batalkan Sewa”.'))
        if vals.get('product_id') and not RENTAL & set(vals):      # diganti menjadi barang lain
            changed = self.filtered(lambda line: line.rental_equipment_id and line.product_id.id != vals['product_id'])
            super(SaleOrderLine, changed).write({name: False for name in RENTAL})
        return super().write(vals)

    def _rental_waiting(self):
        return self.sudo().filtered(lambda line: line.rental_equipment_id and line.product_uom_qty and not line.rental_ids.filtered(lambda rental: rental.state in ('reserved', 'out')))

    def _rental_amount(self):
        """Harga sewanya dalam mata uang pesanan."""
        self.ensure_one()
        tool, company = self.rental_equipment_id, self.company_id or self.env.company
        price = tool._rental_price(self.rental_date_out, self.rental_date_back, company)
        return tool.sudo().rental_currency_id._convert(price, self.currency_id or company.currency_id, company, self.rental_date_out)

    def _get_display_price(self):
        return self._rental_amount() if self.rental_equipment_id and self.rental_date_out and self.rental_date_back else super()._get_display_price()

    def _pi_guard(self):
        """Sewa memakai jasa umum tanpa versi penawaran; harganya dari tarif alat, bukan dari produk."""
        return super(SaleOrderLine, self.filtered(lambda line: not line.sudo().rental_equipment_id and line.product_id != self.env.ref('clickerp_rental.product_rental', raise_if_not_found=False)))._pi_guard()

    def action_rental_edit(self):
        self.ensure_one()
        self.order_id.check_access('write')
        if self.state == 'sale':
            return self.order_id.action_open_rentals()
        return self.order_id._rental_plan(self)

    def _rental_plan_record(self):
        return self.env['clickerp.rental.plan'].create({
            'order_id': self.order_id.id, 'line_id': self.id, 'equipment_id': self.rental_equipment_id.id, 'date_out': self.rental_date_out, 'date_back': self.rental_date_back,
            'price': self.price_unit, 'deposit': self.rental_deposit})

    def action_rental_add(self):
        """Tombol di bawah daftar baris, di sebelah Katalog. Dipanggil tanpa baris; pesanannya ada di konteks."""
        return self.env['sale.order'].browse(self.env.context.get('order_id')).action_rental_add()
