from datetime import timedelta

from odoo import Command
from odoo.tests import Form, tagged

from .common import SalesCase


@tagged('post_install', '-at_install', 'clickerp_sales_allocation')
class TestShortcuts(SalesCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.boss.group_ids |= cls.env.ref('clickerp_sales_marketing_report.group_targets')

    def lead(self, user, count=1):
        return self.env['crm.lead'].create([{'name': 'Urusan', 'type': 'opportunity', 'user_id': user.id, 'company_id': self.company.id, 'partner_id': self.customer.id} for _n in range(count)])

    def listed(self):
        """Urutan yang dilihat manajer saat menunya dibuka."""
        action = self.Capacity.with_user(self.boss)._open()
        self.env.invalidate_all()
        order = self.env['ir.ui.view'].browse(self.env.ref('clickerp_sales_allocation.view_capacity_list').id)._get_combined_arch().get('default_order')
        return self.Capacity.with_user(self.boss).search(action['domain'], order=order).sudo().mapped('user_id.name')

    # ------------------------------------------------------------------ urutan daftar
    def test_the_most_free_comes_first(self):
        self.lead(self.ani, 5)
        self.lead(self.budi, 2)
        self.lead(self.citra, 3)
        self.assertEqual(self.listed(), ['Budi', 'Citra', 'Ani'])
        self.lead(self.budi, 6)
        self.assertEqual(self.listed(), ['Citra', 'Ani', 'Budi'], 'mengikuti beban saat dibuka')

    def test_those_who_are_away_come_last(self):
        self.lead(self.ani, 5)
        self.profile(self.budi).write({'paused_until': self.today + timedelta(days=3), 'pause_reason': 'Pelatihan'})
        self.assertEqual(self.listed(), ['Citra', 'Ani', 'Budi'], 'bebannya kosong, tetapi tidak menerima')

    def test_those_who_do_not_receive_come_last(self):
        self.lead(self.ani, 5)
        self.profile(self.budi).receives = False
        self.assertEqual(self.listed(), ['Citra', 'Ani', 'Budi'])

    # ------------------------------------------------------------------ target yang kosong
    def new_target(self, user, **vals):
        return self.env['clickerp.sales.target'].create({'company_id': self.company.id, 'scope_type': 'user', 'user_id': user.id, 'year': self.today.year, 'month': str(self.today.month),
                                                         'line_ids': [Command.create({'metric_key': 'net_sales', 'target_value': 1000, 'weight_pct': 100})], **vals})

    def test_empty_target_is_filled_from_here(self):
        profile = self.profile(self.ani).with_user(self.boss)
        self.assertTrue(profile.target_missing)
        action = profile.action_fill_target()
        form = Form(self.env[action['res_model']].with_user(self.boss).with_context(action['context']))
        self.assertEqual((form.user_id, form.year, form.month), (self.ani, self.today.year, str(self.today.month)))
        target = form.save()
        self.assertIn('net_sales', target.line_ids.mapped('metric_key'))
        self.env.invalidate_all()
        self.assertTrue(profile.target_missing, 'lembarnya ada, tetapi angkanya masih kosong')
        self.assertEqual(profile.action_fill_target()['res_id'], target.id, 'membuka lembar yang sama, bukan membuat dua')
        target.line_ids.filtered(lambda l: l.metric_key == 'net_sales').target_value = 500
        self.env.invalidate_all()
        self.assertFalse(profile.target_missing)

    def test_a_yearly_target_is_enough(self):
        self.assertTrue(self.profile(self.ani).with_user(self.boss).target_missing)
        self.new_target(self.ani, month=False)
        self.assertFalse(self.profile(self.ani).with_user(self.boss).target_missing)

    def test_only_those_who_set_targets_see_it(self):
        for viewer in (self.ani, self.lead_user):
            self.assertFalse(self.profile(self.ani).with_user(viewer).target_missing, viewer.name)
