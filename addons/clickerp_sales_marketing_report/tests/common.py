from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from odoo import Command
from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.addons.clickerp_pi_core.models.util import internal
from odoo.tests import new_test_user

from ..lib.numbers import D
from ..lib.periods import Period

GROUP = 'clickerp_sales_marketing_report.group_'
COST = 'clickerp_pi_core.group_pi_cost'
JUNE = Period('month', 2026, 6)


class SalesReportCommon(AccountTestInvoicingCommon):
    """Perusahaan fiktif dengan dua tim. Hari ini dianggap 20 Juli 2026, dan periode yang diuji Juni 2026."""

    @classmethod
    def get_default_groups(cls):
        groups = super().get_default_groups()
        for name in ('clickerp_pi_core.group_pi_product_admin', 'sales_team.group_sale_manager', 'stock.group_stock_manager', 'purchase.group_purchase_manager', GROUP + 'admin', COST):
            groups |= cls.env.ref(name)
        return groups

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'mail_notrack': True, 'no_reset_password': True})
        cls.company = cls.env.company
        cls.today = date(2026, 7, 20)
        clock = patch.object(type(cls.env['clickerp.sales.report.facts']), '_today', lambda self: cls.today)
        clock.start()
        cls.addClassCleanup(clock.stop)
        cls.leader = cls.person('ketua_uji', 'sales_team.group_sale_salesman')
        cls.ani = cls.person('ani_uji', 'sales_team.group_sale_salesman')
        cls.budi = cls.person('budi_uji', 'sales_team.group_sale_salesman')
        cls.boss = cls.person('direktur_uji', 'base.group_user', GROUP + 'org')
        Team = cls.env['crm.team']
        cls.north = Team.create({'name': 'Tim Utara Uji', 'company_id': cls.company.id, 'user_id': cls.leader.id, 'member_ids': [Command.set(cls.ani.ids)]})
        cls.south = Team.create({'name': 'Tim Selatan Uji', 'company_id': cls.company.id, 'member_ids': [Command.set(cls.budi.ids)]})
        cls.categ = cls.env['product.category'].create({'name': 'Zirkon Laporan'})
        cls.categ_acc = cls.env['product.category'].create({'name': 'Pelengkap Laporan'})
        cls.categ_cal = cls.env['product.category'].create({'name': 'Penyetelan Laporan'})
        cls.tool = cls.make_item('Alat Ukur Uji', 1000, cost=600)
        cls.cable = cls.make_item('Kabel Uji', 100, cost=40, categ_id=cls.categ_acc.id)
        cls.calibration = cls.make_item('Kalibrasi Uji', 200, cost=0, categ_id=cls.categ_cal.id, type='service')
        cls.toko = cls.env['res.partner'].create({'name': 'PT Pelanggan Satu Uji', 'is_company': True})
        cls.pabrik = cls.env['res.partner'].create({'name': 'PT Pelanggan Dua Uji', 'is_company': True})
        cls.policy = cls.env['clickerp.sales.report.policy']._for(cls.company)

    @classmethod
    def person(cls, login, *groups):
        return new_test_user(cls.env, login, ','.join(groups), email=f'{login}@example.com', company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])

    @classmethod
    def make_item(cls, name, price, cost=0, **vals):
        return cls.env['product.product'].create({'name': name, 'type': 'consu', 'list_price': price, 'standard_price': cost, 'categ_id': cls.categ.id, 'taxes_id': False, 'supplier_taxes_id': False, 'invoice_policy': 'order', **vals})

    # ------------------------------------------------------------------ membuat dokumen pada tanggal tertentu
    @classmethod
    def stamp(cls, record, **values):
        """Tanggal sistem (kirim, konfirmasi, selesai) tidak bisa ditulis lewat layar, jadi tes menulisnya langsung."""
        cls.env.flush_all()
        cls.env.cr.execute(f"UPDATE {record._table} SET {', '.join(f'{k} = %s' for k in values)} WHERE id = ANY(%s)", [*values.values(), record.ids])  # noqa: S608
        cls.env.invalidate_all()

    @classmethod
    def quote(cls, day=date(2026, 6, 5), user=None, lines=None, partner=None, team=None, sent=True, **vals):
        user = user or cls.ani
        order = cls.env['sale.order'].create({
            'partner_id': (partner or cls.toko).id, 'user_id': user.id, 'team_id': (team or (cls.south if user == cls.budi else cls.north)).id, 'company_id': cls.company.id, **vals,
            'order_line': [Command.create({'product_id': p.id, 'product_uom_qty': qty, 'price_unit': price, 'discount': rest[0] if rest else 0, 'tax_ids': False}) for p, qty, price, *rest in lines or [(cls.tool, 1, 1000)]]})
        moment = datetime(day.year, day.month, day.day, 3)
        cls.stamp(order, create_date=moment, date_order=moment)
        if sent:
            order.sudo().action_quotation_sent()
            cls.stamp(order.version_ids, sent_at=moment)
        return order

    @classmethod
    def sell(cls, day=date(2026, 6, 10), quoted=None, **vals):
        order = cls.quote(quoted or day - timedelta(days=3), **vals)
        order.sudo().action_confirm()
        moment = datetime(day.year, day.month, day.day, 3)
        cls.stamp(order, date_order=moment, first_confirmed_at=moment)
        return order

    @classmethod
    def bill(cls, order, day=date(2026, 6, 15), due=None):
        invoice = order.sudo()._create_invoices()
        invoice.write({'invoice_date': day, 'date': day, 'invoice_payment_term_id': False, 'invoice_date_due': due or day})
        invoice.action_post()
        return invoice

    @classmethod
    def pay(cls, invoice, day=date(2026, 6, 20), amount=None, **vals):
        values = {'payment_date': day, 'journal_id': cls.company_data['default_journal_bank'].id, **vals}
        if amount is not None:
            values['amount'] = amount
        return cls.env['account.payment.register'].with_context(active_model='account.move', active_ids=invoice.ids).create(values)._create_payments()

    @classmethod
    def deliver(cls, order, day=date(2026, 6, 12), qty=None):
        picking = order.sudo().picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))[:1]
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty if qty is None else qty
            move.picked = True
        result = picking.button_validate()
        if isinstance(result, dict) and result.get('res_model') == 'stock.backorder.confirmation':
            cls.env[result['res_model']].with_context(**result['context']).create({}).process()
        cls.stamp(picking, date_done=datetime(day.year, day.month, day.day, 3))
        return picking

    @classmethod
    def full(cls, day=date(2026, 6, 10), **vals):
        """Pesanan sampai lunas."""
        order = cls.sell(day, **vals)
        invoice = cls.bill(order, day + timedelta(days=2))
        cls.pay(invoice, day + timedelta(days=5))
        return order

    def price_request(self, order, **vals):
        return internal(self.env['clickerp.quotation.discount'].sudo()).create({'order_id': order.id, 'company_id': order.company_id.id, 'currency_id': order.currency_id.id, 'partner_id': order.partner_id.id, 'submitter_id': self.env.uid, **vals})

    # ------------------------------------------------------------------ membaca hasil
    def build(self, scope='org', key=False, period=JUNE):
        return self.env['clickerp.sales.report.builder']._build(self.company, period, scope, key)[0]

    def metrics(self, *args, **kwargs):
        return self.build(*args, **kwargs)['metrics']

    def value(self, metrics, key):
        value = metrics[key]['value']
        return None if value is None else D(value)

    def check(self, metrics, **expected):
        for key, value in expected.items():
            actual = self.value(metrics, key)
            self.assertEqual(actual if value is None or actual is None else round(actual, 4), None if value is None else round(Decimal(str(value)), 4), f"{key}: {metrics[key]}")
