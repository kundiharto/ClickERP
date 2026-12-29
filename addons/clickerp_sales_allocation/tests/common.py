from datetime import timedelta

from odoo import Command, fields
from odoo.tests import TransactionCase, new_test_user


class SalesCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'skip_dedupe_check': True, 'skip_duplicate_check': True, 'no_reset_password': True, 'market_later': True})
        cls.company = cls.env['res.company'].create({'name': 'PT Uji Beban', 'currency_id': cls.env.company.currency_id.id, 'country_id': cls.env.ref('base.id').id})
        cls.env.user.company_ids |= cls.company
        cls.env = cls.env(context={**cls.env.context, 'allowed_company_ids': cls.company.ids})
        cls.company = cls.company.with_env(cls.env)
        cls.today = cls.company._clickerp_local_day()
        names = {'name': None, 'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        cls.ani, cls.budi, cls.citra = [new_test_user(cls.env, f'beban_{n.lower()}', 'sales_team.group_sale_salesman_all_leads,base.group_partner_manager', **{**names, 'name': n}) for n in ('Ani', 'Budi', 'Citra')]
        cls.lead_user = new_test_user(cls.env, 'beban_ketua', 'sales_team.group_sale_salesman', **{**names, 'name': 'Ketua'})
        cls.boss = new_test_user(cls.env, 'beban_bos', 'sales_team.group_sale_manager,clickerp_sales_marketing_report.group_org', **{**names, 'name': 'Bos'})
        cls.team = cls.env['crm.team'].create({'name': 'Tim Beban', 'company_id': cls.company.id, 'user_id': cls.lead_user.id, 'crm_team_member_ids': [Command.create({'user_id': u.id}) for u in (cls.ani, cls.budi)]})
        cls.other_team = cls.env['crm.team'].create({'name': 'Tim Lain', 'company_id': cls.company.id, 'crm_team_member_ids': [Command.create({'user_id': cls.citra.id})]})
        cls.customer = cls.env['res.partner'].create({'name': 'PT Pelanggan Beban', 'is_company': True})
        cls.policy = cls.env['clickerp.allocation.policy']._for(cls.company)
        cls.Capacity, cls.Index = cls.env['clickerp.sales.capacity'], cls.env['clickerp.sales.index']
        cls.Capacity._ensure(cls.company)

    def leads(self, user, count, won=0, age=45, ordered=True, **vals):
        """`won` peluang pertama menang sehari setelah dibuat, beserta pesanannya; sisanya kalah."""
        rows = self.env['crm.lead'].create([{'name': f'Peluang {n}', 'type': 'opportunity', 'user_id': user.id, 'company_id': self.company.id, 'partner_id': self.customer.id, **vals} for n in range(count)])
        orders = self.env['sale.order'].create([{'partner_id': self.customer.id, 'user_id': user.id, 'company_id': self.company.id, 'opportunity_id': lead.id} for lead in rows[:won]]) if ordered else self.env['sale.order']
        self.env.flush_all()
        self.env.cr.execute("UPDATE sale_order SET state = 'sale', date_order = %s WHERE id = ANY(%s)", [fields.Datetime.now() - timedelta(days=age - 1), orders.ids])
        born = fields.Datetime.now() - timedelta(days=age)
        for state, part in (('won', rows[:won]), ('lost', rows[won:])):
            if part:
                self.env.cr.execute("UPDATE crm_lead SET create_date = %s, date_closed = %s, won_status = %s, active = %s, probability = %s WHERE id = ANY(%s)", [born, born + timedelta(days=1), state, state == 'won', 100 if state == 'won' else 0, part.ids])
        self.env.invalidate_all()
        return rows

    def profile(self, user):
        self.env.invalidate_all()
        return self.Capacity.search([('user_id', '=', user.id), ('company_id', '=', self.company.id)])

    def index(self, user):
        self.Index._refresh(self.company)
        self.env.invalidate_all()
        return self.Index.search([('user_id', '=', user.id), ('company_id', '=', self.company.id)], limit=1)

    def part(self, index, key):
        return index.line_ids.filtered(lambda l: l.part == key)

    def quote(self, user, sent=True, lead=None, price=100, **vals):
        order = self.env['sale.order'].create({'partner_id': self.customer.id, 'user_id': user.id, 'company_id': self.company.id, 'opportunity_id': lead.id if lead else False,
                                               'validity_date': self.today + timedelta(days=20), 'order_line': [Command.create({'name': 'Alat', 'product_id': self.product().id, 'price_unit': price, 'tax_ids': False})], **vals})
        if sent:
            order.action_quotation_sent()
        return order

    def product(self):
        return self.env['product.product'].search([('default_code', '=', 'UJI-BEBAN')], limit=1) or self.env['product.product'].create({'name': 'Alat Beban', 'default_code': 'UJI-BEBAN', 'type': 'service', 'invoice_policy': 'order', 'taxes_id': False})
