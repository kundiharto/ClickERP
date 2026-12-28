import json

from lxml import etree

from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools.translate import code_translations

from .test_attendance import TimeCase


@tagged('post_install', '-at_install')
class TestPunchCard(TimeCase):

    def button(self, user=None):
        data = self.env['hcm.my.space'].with_user(user or self.staff_user).get_data()
        card = next(s for s in data['sections'] if s['key'] == 'attendance')
        return next((b for b in card['buttons'] if b.get('event')), None)

    def punch(self):
        self.staff.with_user(self.staff_user)._attendance_action_change({'mode': 'systray'})
        self.env.invalidate_all()

    def test_button_follows_the_attendance(self):
        self.assertEqual((self.button()['label'], self.button()['detail']), ('Absen Masuk', {'checkedIn': False}))
        self.assertTrue(self.button()['primary'])
        self.punch()
        self.assertEqual((self.button()['label'], self.button()['detail']), ('Absen Keluar', {'checkedIn': True}))
        self.punch()
        self.assertEqual(self.button()['label'], 'Absen Masuk')

    def test_button_follows_the_company_setting(self):
        self.company.attendance_from_systray = False
        self.assertFalse(self.button())
        self.company.attendance_from_systray = True
        self.assertTrue(self.button())

    def test_single_check_in_has_nothing_to_close(self):
        """Perusahaan yang cukup absen sekali: tombol keluar hanya berujung penolakan, jadi tidak ditampilkan."""
        self.company.single_check_in = True
        self.assertEqual(self.button()['label'], 'Absen Masuk')
        self.punch()
        self.assertFalse(self.button())

    def test_location_permission_comes_first(self):
        """Hanya satu tombol utama: izin lokasi dulu bila tanpa izin absennya pasti ditolak."""
        self.env['hcm.work.area'].create({'policy_id': self.policy.id, 'name': 'Kantor Uji', 'latitude': -6.2, 'longitude': 106.8})
        self.policy.write({'location_mode': 'area', 'area_rule': 'block'})
        self.assertFalse(self.button()['primary'])
        self.staff.with_user(self.staff_user)._hcm_set_location_consent(True)
        self.assertTrue(self.button()['primary'])


@tagged('post_install', '-at_install')
class TestPunchPanel(HttpCase):

    def test_card_changes_after_the_core_route(self):
        """Tombolnya memakai jalur absen yang sama dengan bilah atas; kartunya membaca keadaan terbaru."""
        user = new_test_user(self.env, 'absen_kartu', groups='base.group_user,hr_attendance.group_hr_attendance_own', password='absen_kartu')
        self.env['hr.employee'].create({'name': 'Karyawan Kartu', 'user_id': user.id})
        self.authenticate('absen_kartu', 'absen_kartu')
        labels = []
        for _time in range(2):
            self.url_open('/hr_attendance/systray_check_in_out', data=json.dumps({'params': {}}), headers={'Content-Type': 'application/json'})
            self.env.invalidate_all()
            data = self.env['hcm.my.space'].with_user(user).get_data()
            labels += [b['label'] for s in data['sections'] if s['key'] == 'attendance' for b in s['buttons'] if b.get('event')]
        self.assertEqual(labels, ['Absen Keluar', 'Absen Masuk'])

    def test_panel_speaks_indonesian(self):
        bundle = self.env['ir.qweb']._get_asset_bundle('web.assets_backend', js=True, css=False)
        blocks, errors = bundle.generate_xml_bundle(), []
        text = str(blocks)
        for word in ('Absen Masuk', 'Absen Keluar', 'Selamat datang kembali', 'Jam kerja'):
            if word not in text:
                errors.append(word)
        self.assertFalse(errors)
        nodes = self.env['ir.qweb']._get_asset_nodes('web.assets_backend', js=True, css=False)
        script = ''.join(self.url_open(attrs['src']).text for _tag, attrs in nodes if attrs.get('src'))
        self.assertIn('HCM:PUNCH', script)
        self.assertIn('HCM:RELOAD', script)

    def test_panel_messages_are_translated(self):
        words = {m['id']: m['string'] for m in code_translations.get_web_translations('clickerp_hcm_time', 'id_ID')['messages']}
        self.assertIn('Lokasi', words['Unable to get a valid location. Do you want to proceed with your check-in/out anyway?'])

    def test_extension_matches_the_core_template(self):
        """Semua xpath harus menemukan sasarannya di templat inti versi ini."""
        from odoo.tools import file_open
        from odoo.tools.template_inheritance import apply_inheritance_specs
        with file_open('hr_attendance/static/src/components/attendance_menu/attendance_menu.xml', 'rb') as stream:
            core = etree.parse(stream).getroot()
        with file_open('clickerp_hcm_time/static/src/attendance_menu/attendance_menu.xml', 'rb') as stream:
            mine = etree.parse(stream).getroot()
        source = core.find("t[@t-name='hr_attendance.attendance_menu']")
        for spec in mine.findall("t[@t-inherit='hr_attendance.attendance_menu']"):
            for change in spec.iterchildren(etree.Element):
                source = apply_inheritance_specs(source, change)
        text = ' '.join(' '.join(source.itertext()).split())
        for word in ('Check in', 'Check out', 'Welcome', 'Now', 'Pending', 'Worked', 'No break'):
            self.assertNotIn(word, text)
