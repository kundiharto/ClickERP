from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_quality', 'zf2')
class TestQualityPreset(TransactionCase):
    def test_preset_fills_only_untouched_fields(self):
        Point = self.env['clickerp.quality.point']
        team = self.env['clickerp.quality.team'].create({'name': 'Tim ZF'})
        Point.create({'title': 'Asal', 'team_id': team.id, 'user_id': self.env.uid, 'unit': 'mm', 'test_type': 'measure'}).action_zf_save_preset()
        new = Point.create({'title': 'Baru', 'unit': 'cm'})
        new.action_zf_apply_preset()
        self.assertEqual((new.team_id, new.test_type, new.unit), (team, 'measure', 'cm'))
