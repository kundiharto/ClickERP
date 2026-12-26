from datetime import timedelta

from odoo import fields
from odoo.tests import tagged

from odoo.addons.clickerp_hcm.tests.common import HcmCase


@tagged('post_install', '-at_install')
class TestBrief(HcmCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.org = cls.env['res.company'].create({'name': 'Perusahaan Ringkasan Uji'})
        cls.today = fields.Date.today()
        cls.person = cls.env['hr.employee'].with_context(hcm_no_onboarding=True).create({'name': 'Kontrak Uji', 'company_id': cls.org.id, 'contract_date_start': cls.today - timedelta(days=300), 'contract_date_end': cls.today + timedelta(days=5)})
        cls.Brief = cls.env['hcm.brief.item']

    def test_nothing_is_not_zero(self):
        empty = self.env['res.company'].create({'name': 'Kosong Uji'})
        self.assertFalse(self.Brief._prepare(empty))

    def test_every_part_is_filled(self):
        item = self.Brief._prepare(self.org)
        self.assertEqual((item.code, item.priority, item.state), ('ending', 'high', 'new'))
        for name in ('what', 'why', 'evidence', 'impact', 'advice', 'target_model', 'target_ids'):
            self.assertTrue(item[name], name)
        action = item.with_user(self.hr_user).sudo(False)
        self.assertEqual(item.action_open()['domain'], [('id', 'in', self.person.ids)])
        self.assertTrue(action.env.user)

    def test_taken_work_is_kept(self):
        item = self.Brief._prepare(self.org)
        item.action_take()
        self.assertEqual(self.Brief._prepare(self.org), item)
        self.assertEqual((item.state, item.owner_id), ('doing', self.env.user))
        later = self.Brief._prepare(self.org, self.today + timedelta(days=5))
        if later.week != item.week:
            self.assertEqual((later.state, later.owner_id), ('doing', self.env.user))
        next_week = self.Brief._prepare(self.org, self.today + timedelta(days=5)) if later.week != item.week else None
        self.assertTrue(next_week is None or next_week == later)

    def test_at_most_five(self):
        many = {'score': 50, 'records': self.person, 'what': 'x'}
        names = [f'uji{n}' for n in range(8)]
        cls = type(self.Brief)
        for name in names:
            setattr(cls, f'_find_{name}', lambda s, company, day, name=name: {**many, 'code': name})
            self.addCleanup(delattr, cls, f'_find_{name}')
        self.patch(cls, '_sources', lambda s: names)
        self.assertEqual(self.Brief._prepare(self.org).mapped('rank'), [1, 2, 3, 4, 5])
