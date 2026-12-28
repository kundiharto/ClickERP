"""Bahan bersama tes sewa alat: dua alat, tarifnya, dan orang yang mengerjakannya."""
import base64
from datetime import timedelta

from odoo.tests import TransactionCase, new_test_user

PIXEL = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')


class RentalCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.today = cls.company._clickerp_local_day()
        cls.rule = cls.env['clickerp.rental.rule'].browse(cls.env['clickerp.rental.rule'].action_open_current()['res_id'])
        cls.rule.write({'count_mode': 'inclusive', 'late_percent': 100, 'late_grace': 0, 'gap_days': 0, 'photo_required': True, 'deposit_hold': False, 'handler_id': False})
        cls.gauge, cls.meter = cls.env['maintenance.equipment'].create([
            {'name': 'Alat Ukur Ketebalan Uji', 'serial_no': 'UJI-TB-01', 'rental_ok': True, 'rental_day_price': 100000, 'rental_week_price': 600000, 'rental_deposit': 500000},
            {'name': 'Lux Meter Uji', 'serial_no': 'UJI-LX-01', 'rental_ok': True, 'rental_day_price': 50000}])
        cls.partner, cls.other = cls.env['res.partner'].create([{'name': 'PT Penyewa Uji'}, {'name': 'CV Penyewa Lain Uji'}])
        cls.sales = new_test_user(cls.env, 'sewa_sales', 'base.group_user,sales_team.group_sale_salesman')
        cls.keeper = new_test_user(cls.env, 'sewa_gudang', 'base.group_user,stock.group_stock_user')
        cls.finance = new_test_user(cls.env, 'sewa_keuangan', 'base.group_user,account.group_account_invoice,account.group_account_user')

    def day(self, offset):
        return self.today + timedelta(days=offset)

    def order(self, partner=None, user=None):
        return self.env['sale.order'].with_user(user or self.sales).create({'partner_id': (partner or self.partner).id, 'user_id': (user or self.sales).id})

    def plan(self, order, start, end, tool=None, **vals):
        return order.env['clickerp.rental.plan'].create({'order_id': order.id, 'equipment_id': (tool or self.gauge).id, 'date_out': self.day(start), 'date_back': self.day(end), **vals})

    def book(self, start, end, tool=None, partner=None, **vals):
        """Pesanan sewa yang sudah dikonfirmasi, lalu jadwalnya."""
        order = self.order(partner)
        self.plan(order, start, end, tool, **vals).action_confirm()
        order.sudo().action_confirm()
        return order.sudo().rental_ids

    def step(self, rental, kind, user=None, photo=True, **vals):
        rental = rental.with_user(user or self.keeper)
        wizard = rental.env['clickerp.rental.step'].browse(getattr(rental, {'out': 'action_hand_over', 'back': 'action_take_back'}[kind])()['res_id'])
        if photo:
            wizard.photo_ids = wizard.env['ir.attachment'].create({'name': 'foto.png', 'raw': PIXEL, 'res_model': wizard._name, 'res_id': wizard.id})
        wizard.write({'note': 'Lengkap dengan tasnya', **vals})
        return wizard.action_confirm()

    def move_dates(self, rental, start, end):
        """Memundurkan jadwal yang sudah berjalan, seolah waktunya sudah lewat."""
        rental.sudo().write({'date_out': self.day(start), 'date_back': self.day(end)})
