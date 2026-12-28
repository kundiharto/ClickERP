import re

from odoo.tests import tagged

from .test_attendance import TimeCase


def _luminance(color):
    color = color.lstrip('#')
    color = ''.join(c * 2 for c in color) if len(color) == 3 else color[:6]
    parts = [int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    red, green, blue = (p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4 for p in parts)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one, two):
    high, low = sorted((_luminance(one), _luminance(two)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@tagged('post_install', '-at_install')
class TestKiosk(TimeCase):
    """Nama di kios harus terbaca dari jarak satu meter, dan pemilihan manual tanpa PIN harus ketahuan."""

    def _settings(self, **values):
        self.company.write(values)
        return self.env['res.config.settings'].create({})

    def test_warns_when_names_can_be_picked_without_a_pin(self):
        self.assertIn('PIN', self._settings(attendance_kiosk_mode='manual', attendance_kiosk_use_pin=False).hcm_kiosk_warning)
        self.assertTrue(self._settings(attendance_kiosk_mode='barcode_manual', attendance_kiosk_use_pin=False).hcm_kiosk_warning)
        self.assertFalse(self._settings(attendance_kiosk_mode='barcode', attendance_kiosk_use_pin=False).hcm_kiosk_warning)

    def test_counts_people_without_a_pin(self):
        people = self.env['hr.employee'].search([('company_id', '=', self.company.id)])
        people.pin = '4321'
        self.assertFalse(self._settings(attendance_kiosk_mode='manual', attendance_kiosk_use_pin=True).hcm_kiosk_warning)
        self.staff.pin = False
        self.assertIn('1 karyawan', self._settings(attendance_kiosk_mode='manual', attendance_kiosk_use_pin=True).hcm_kiosk_warning)

    def test_every_kiosk_text_is_readable(self):
        """Palet warna situs web ikut masuk ke halaman kios, jadi warna kartu dan tulisannya harus ditetapkan sendiri."""
        css = self.env['ir.qweb']._get_asset_bundle('hr_attendance.assets_public_attendance', js=False).css().raw.decode()
        rules = {}
        for selectors, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css):
            for selector in selectors.split('*/')[-1].split(','):
                rules.setdefault(selector.strip(), {}).update(re.findall(r'([\w-]+):\s*(#[0-9a-fA-F]{6})', body))
        body = '.o_hr_attendance_kiosk_body:not(#kios) '        # :not(#…) membuatnya menang atas aturan warna situs web
        for place in ('.card', '.card-body', '.o_hr_kiosk_sidebar .list-group-item', '.o_hr_kiosk_sidebar .badge'):
            with self.subTest(place=place):
                rule = rules.get(body + place, {})
                self.assertGreaterEqual(contrast(rule['background-color'], rule['color']), 7)
        for text in ('.card h6', '.card h2', '.text-muted'):
            with self.subTest(text=text):
                self.assertGreaterEqual(contrast(rules[body + '.card']['background-color'], rules[body + text]['color']), 7)
