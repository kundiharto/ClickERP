from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_appraisals', 'zf2')
class TestFeedbackRecipients(TransactionCase):
    def test_peers_and_reports_are_proposed(self):
        def emp(name, parent=False):
            user = self.env['res.users'].create({'name': name, 'login': name.lower() + '.zf2', 'email': name.lower() + '@contoh.id'})
            return self.env['hr.employee'].create({'name': name, 'user_id': user.id, 'parent_id': parent and parent.id})
        boss = emp('Bosz')
        me, peer = emp('Sayaz', boss), emp('Rekanz', boss)
        report = emp('Bawahz', me)
        stranger = emp('Asingz')
        app = self.env['hr.appraisal'].create({'employee_id': me.id, 'date_close': '2035-01-31', 'manager_ids': [(6, 0, boss.ids)]})
        got = self.env['hr.appraisal.feedback.wizard'].with_context(default_appraisal_id=app.id).default_get(['appraisal_id', 'partner_ids'])
        ids = set(got['partner_ids'][0][2])
        self.assertEqual(ids, set((peer | report).user_id.partner_id.ids))
        self.assertNotIn(stranger.user_id.partner_id.id, ids)
