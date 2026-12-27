from odoo.tests import tagged

from odoo.addons.clickerp_dashboard.models.registry import WIDGETS, usable

from .common import PerformanceCase


@tagged('post_install', '-at_install', 'clickerp_performance')
class TestWidget(PerformanceCase):

    def card_of(self, user):
        env = self.env(user=user, su=False, context={**self.env.context, 'allowed_company_ids': self.company.ids})
        return env, WIDGETS['team_scores']['fn'](env, None)

    def test_01_scores_follow_the_viewer(self):
        for day in range(1, 5):
            self.finished(day)
            self.finished(day, owner=self.stranger)
        self.aggregate(self.period())
        env, company = self.card_of(self.director)
        self.assertTrue(usable(env, 'team_scores'))
        self.assertEqual(company['name'], 'Seluruh perusahaan')
        self.assertEqual(len(company['axes']), len(company['current']))
        self.assertGreaterEqual(len(company['axes']), 3)
        self.assertTrue(all(0 <= v <= 100 for v in company['current']))
        self.assertEqual(company['previous'], [], 'belum ada periode sebelumnya')
        self.assertFalse(usable(self.env(user=self.staff, su=False), 'team_scores'), 'staf tidak melihat nilai tim')

    def test_02_no_result_yet(self):
        self.assertIsNone(self.card_of(self.director)[1])
