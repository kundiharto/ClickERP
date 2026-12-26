from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged

from .test_attendance import TimeCase


@tagged('post_install', '-at_install')
class TestMySpace(TimeCase):

    def space(self, user=None):
        data = self.env['hcm.my.space'].with_user(user or self.staff_user).get_data()
        return data, {s['key']: s for s in data['sections']}

    def test_only_own_data(self):
        gear = self.env['maintenance.equipment'].create({'name': 'Laptop Uji'})
        self.env['hcm.asset.handover'].create({'equipment_id': gear.id, 'employee_id': self.staff.id})
        data, sections = self.space()
        self.assertEqual(data['employee']['name'], 'Karyawan Uji')
        self.assertEqual(sections['asset']['rows'][0]['name'], 'Laptop Uji')
        self.assertNotIn('error', [s['status'] for s in data['sections']])
        self.assertNotIn('asset', self.space(self.other_user)[1])
        self.assertNotIn('081200001234', str(data))

    def test_missing_data_is_said_not_zero(self):
        _data, sections = self.space()
        self.assertEqual((sections['leave']['status'], sections['leave']['facts']), ('unavailable', []))
        self.assertEqual(sections['profile']['status'], 'incomplete')
        data, _sections = self.space(self.officer)
        self.assertFalse(data['employee'])
        self.assertIn('belum dihubungkan', data['message'])

    def test_a_broken_section_does_not_close_the_screen(self):
        def broken(*_args):
            raise UserError('rusak')
        self.patch(type(self.env['hcm.my.space']), '_section_leave', broken)
        with self.assertLogs('odoo.addons.clickerp_hcm.models.my_space', 'ERROR'):
            _data, sections = self.space()
        self.assertEqual(sections['leave']['status'], 'error')
        self.assertIn('attendance', sections)

    def test_boss_sees_what_waits(self):
        rec = self.env['hcm.attendance.correction'].with_user(self.staff_user).create({'employee_id': self.staff.id, 'date': '2026-06-08', 'hour_in': 8, 'hour_out': 17, 'reason': 'Uji'})
        rec.action_submit()
        self.assertEqual(self.space(self.boss_user)[1]['team']['rows'][0]['badge'], '1')
        self.assertNotIn('team', self.space()[1])

    def test_location_consent_button(self):
        self.policy.location_mode = 'record'
        button = self.space()[1]['attendance']['buttons'][-1]
        self.env['hcm.my.space'].with_user(self.staff_user).set_location_consent(*button['args'])
        self.assertTrue(self.staff.hcm_location_consent)
        self.assertFalse(self.other.hcm_location_consent)

    def test_every_button_opens_for_the_employee(self):
        """Tombol tidak boleh berujung pada penolakan hak."""
        for section in self.space()[0]['sections']:
            for item in section['buttons'] + section['rows']:
                action = item.get('action')
                if isinstance(action, dict) and action.get('type') == 'ir.actions.act_window':
                    try:
                        self.env[action['res_model']].with_user(self.staff_user).search(action.get('domain') if isinstance(action.get('domain'), list) else [], limit=1)
                    except AccessError as error:
                        self.fail(f"{section['key']}: {error}")


@tagged('post_install', '-at_install')
class TestMySpaceScreen(HttpCase):

    def test_bundle(self):
        nodes = self.env['ir.qweb']._get_asset_nodes('web.assets_backend', js=True, css=False)
        text = ''.join(self.url_open(attrs['src']).text for _tag, attrs in nodes if attrs.get('src'))
        self.assertIn('clickerp_hcm_my_space', text)
        self.assertIn('clickerp_hcm.MySpace', text)
