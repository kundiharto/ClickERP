from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from ..models.equipment import day_text


class RentalPlan(models.TransientModel):
    """Tambah Sewa: tiga isian, sisanya terhitung."""
    _name = 'clickerp.rental.plan'
    _description = 'Tambah Sewa'

    order_id = fields.Many2one('sale.order', required=True, readonly=True, ondelete='cascade')
    line_id = fields.Many2one('sale.order.line', readonly=True, ondelete='cascade')
    company_id = fields.Many2one(related='order_id.company_id')
    currency_id = fields.Many2one(related='order_id.currency_id')
    equipment_id = fields.Many2one('maintenance.equipment', 'Alat', domain="[('rental_ok', '=', True), ('scrap_date', '=', False), ('company_id', 'in', (False, company_id))]")
    date_out = fields.Date('Tanggal Keluar')
    date_back = fields.Date('Tanggal Kembali')
    days = fields.Integer('Lama Sewa (hari)', compute='_compute_days')
    price = fields.Monetary('Harga Sewa', compute='_compute_price', store=True, readonly=False, help='Dari tarif alatnya. Boleh diubah.')
    deposit = fields.Monetary('Deposit', compute='_compute_deposit', store=True, readonly=False, help='Titipan yang dikembalikan. Tidak masuk total pesanan.')
    clash_text = fields.Char(compute='_compute_clash')
    free_date = fields.Date('Kosong Mulai', compute='_compute_clash')
    calibration_text = fields.Char(compute='_compute_clash')

    def _ready(self):
        return self.equipment_id and self.date_out and self.date_back and self.date_back >= self.date_out

    def _convert(self, amount):
        company = self.order_id.company_id
        return self.equipment_id.rental_currency_id._convert(amount, self.currency_id, company, self.date_out or fields.Date.today())

    @api.depends('equipment_id', 'date_out', 'date_back')
    def _compute_days(self):
        for plan in self:
            plan.days = self.env['clickerp.rental.rule']._for(plan.company_id)._days(plan.date_out, plan.date_back) if plan._ready() else 0

    @api.depends('equipment_id', 'date_out', 'date_back')
    def _compute_price(self):
        for plan in self:
            plan.price = plan._convert(plan.equipment_id._rental_price(plan.date_out, plan.date_back, plan.company_id)) if plan._ready() else 0

    @api.depends('equipment_id')
    def _compute_deposit(self):
        for plan in self:
            plan.deposit = plan._convert(plan.equipment_id.rental_deposit) if plan.equipment_id else 0

    @api.depends('equipment_id', 'date_out', 'date_back')
    def _compute_clash(self):
        for plan in self:
            tool, clash = plan.equipment_id, None
            if plan._ready():
                clash = tool._rental_clash(plan.date_out, plan.date_back, plan.company_id)
            plan.free_date = tool._rental_free(plan.date_out, plan.date_back, plan.company_id) if clash else False
            plan.clash_text = self.env._('%(text)s Kosong lagi mulai %(free)s.', text=tool._rental_clash_text(clash), free=day_text(self.env, plan.free_date)) if clash else False
            plan.calibration_text = tool._rental_calibration_text(plan.date_out, plan.date_back) if plan._ready() else False

    def action_use_free(self):
        """Geser ke tanggal kosong terdekat dengan lama sewa yang sama."""
        self.ensure_one()
        if self.free_date:
            self.write({'date_out': self.free_date, 'date_back': self.free_date + (self.date_back - self.date_out)})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Tambah Sewa'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new'}

    def action_confirm(self):
        self.ensure_one()
        _, order, tool = self.env._, self.order_id, self.equipment_id
        if not tool or not self.date_out or not self.date_back:
            raise UserError(_('Pilih alatnya, lalu isi tanggal keluar dan tanggal kembali.'))
        if self.date_back < self.date_out:
            raise ValidationError(_('Tanggal kembali tidak boleh sebelum tanggal keluar.'))
        product = self.env.ref('clickerp_rental.product_rental', raise_if_not_found=False)
        if not product:
            raise UserError(_('Jasa “Sewa Alat” sudah dihapus. Minta Administrator memperbarui modul Sewa Alat.'))
        vals = {'rental_equipment_id': tool.id, 'rental_date_out': self.date_out, 'rental_date_back': self.date_back, 'rental_deposit': self.deposit, 'price_unit': self.price,
                'name': tool._rental_text(self.date_out, self.date_back, self.deposit, order.company_id, order.currency_id)}
        # Lewat pesanannya, supaya kunci penawaran terkirim dan pesanan terkunci tetap berlaku.
        order.write({'order_line': [(1, self.line_id.id, vals) if self.line_id else (0, 0, {'product_id': product.id, 'product_uom_qty': 1, **vals})]})
        return {'type': 'ir.actions.act_window_close'}


class RentalExtend(models.TransientModel):
    _name = 'clickerp.rental.extend'
    _description = 'Perpanjang Sewa'

    rental_id = fields.Many2one('clickerp.rental', required=True, readonly=True, ondelete='cascade')
    currency_id = fields.Many2one(related='rental_id.currency_id')
    date_back = fields.Date('Kembali Menjadi')
    price = fields.Monetary('Biaya Perpanjangan', compute='_compute_price', store=True, readonly=False, help='Selisih harga sewa lama dan baru. Ditambahkan sebagai baris di pesanan.')
    clash_text = fields.Char(compute='_compute_clash_text')

    @api.depends('date_back')
    def _compute_price(self):
        for wizard in self:
            rental = wizard.rental_id.sudo()
            tool, company, amount = rental.equipment_id, rental.company_id, 0
            if wizard.date_back and wizard.date_back > rental.date_back:
                amount = tool._rental_price(rental.date_out, wizard.date_back, company) - tool._rental_price(rental.date_out, rental.date_back, company)
            wizard.price = tool.rental_currency_id._convert(max(amount, 0), rental.currency_id, company, rental.date_out)

    @api.depends('date_back')
    def _compute_clash_text(self):
        for wizard in self:
            rental = wizard.rental_id.sudo()
            clash = wizard.date_back and wizard.date_back > rental.date_back and rental.equipment_id._rental_clash(rental.date_out, wizard.date_back, rental.company_id, but=rental)
            wizard.clash_text = rental.equipment_id._rental_clash_text(clash) if clash else False

    def action_confirm(self):
        self.ensure_one()
        if not self.date_back:
            raise UserError(self.env._('Isi tanggal kembalinya yang baru.'))
        self.rental_id._extend(self.date_back, self.price)
        return {'type': 'ir.actions.act_window_close'}
