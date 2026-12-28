from datetime import date

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .test_commission import CommissionCase


@tagged('post_install', '-at_install')
class TestTotal(CommissionCase):
    """Direksi membaca jumlah sebulan, tidak pernah siapa mendapat berapa."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        role = cls.env.ref('clickerp_roles.role_director', raise_if_not_found=False)
        if not role:
            role = cls.env['res.groups'].create({'name': 'Direksi Uji', 'implied_ids': [Command.link(cls.env.ref('base.group_user').id)]})
            cls.env.ref('clickerp_payroll.menu_payroll_root').group_ids += role
        cls.role = role
        cls.director = cls.person('direksi_uji', 'base.group_user')
        cls.director.group_ids += role
        cls.Total = cls.env['hcm.commission.total']

    def menus(self, user):
        self.env.invalidate_all()
        found = self.env['ir.ui.menu'].with_user(user).load_menus(False)
        ref = lambda name: self.env.ref(f'clickerp_hcm_commission.{name}').id
        return {name for name in ('menu_commission', 'menu_period', 'menu_statement', 'menu_total') if ref(name) in found}

    def test_closed_until_chosen(self):
        self.full()
        self.lock(self.period())
        self.assertFalse(self.Total.with_user(self.director).search([]))
        self.assertFalse(self.menus(self.director), 'menu yang isinya pasti kosong tidak ditampilkan')

    def test_total_only(self):
        self.full()
        self.full(date(2026, 6, 11), user=self.budi)
        period = self.lock(self.period())
        self.rules.commission_total_group_ids = self.role
        self.assertEqual(self.menus(self.director), {'menu_commission', 'menu_total'})
        row = self.Total.with_user(self.director).search([('company_id', '=', self.company.id)])
        self.assertEqual((row.total, row.date_from, row.period_state), (40, period.date_from, 'locked'))
        for name in ('hcm.commission.period', 'hcm.commission.statement', 'hcm.commission.entry', 'hcm.commission.gap'):
            self.assertFalse(self.env[name].with_user(self.director).search_count([]), name)
        for record in (period, period.statement_ids[0], period.entry_ids[0]):
            with self.assertRaises(AccessError):
                record.with_user(self.director).read(['display_name'])
        self.assertFalse({f.name for f in self.Total._fields.values() if f.type in ('one2many', 'many2many') or getattr(f, 'comodel_name', '') in ('hr.employee', 'hcm.commission.period')})
        with self.assertRaises(AccessError):
            row.with_user(self.director).write({'total': 1})

    def test_taken_back_at_once(self):
        self.full()
        self.period()
        self.rules.commission_total_user_ids = self.director
        self.assertIn('menu_total', self.menus(self.director))
        self.rules.commission_total_user_ids = [Command.clear()]
        self.assertFalse(self.menus(self.director))
        self.assertFalse(self.Total.with_user(self.director).search([]))

    def test_others_keep_their_menus(self):
        self.full()
        self.period()
        self.assertIn('menu_period', self.menus(self.clerk))
        self.assertNotIn('menu_total', self.menus(self.clerk))
