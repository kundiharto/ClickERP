"""Pembaca baris datasheet: fungsi murni."""
from odoo.addons.clickerp_pi_capability.lib.datasheet import parse_line
from odoo.tests import tagged
from odoo.tests.common import BaseCase


@tagged('post_install', '-at_install')
class TestDatasheet(BaseCase):

    def check(self, line, **expected):
        got = parse_line(line)
        self.assertIsNotNone(got, line)
        self.assertEqual({k: got.get(k) for k in expected}, expected, line)

    def test_ranges(self):
        self.check('Suhu: -50 sampai 1300 °C', label='Suhu', low=-50.0, high=1300.0, unit='°C')
        self.check('Temperature range: -20...60°C', label='Temperature', low=-20.0, high=60.0, unit='°C')
        self.check('Kelembapan relatif\t0–100 %RH', label='Kelembapan relatif', low=0.0, high=100.0, unit='%RH')
        self.check('Tekanan: 0,5 - 2,5 bar', low=0.5, high=2.5, unit='bar')
        self.check('Tekanan: 0 bar to 10 bar', low=0.0, high=10.0, unit='bar')
        self.check('Rentang ukur kecepatan putaran: 2 ~ 99.999 rpm', label='kecepatan putaran', low=2.0, high=99999.0, unit='rpm')
        self.check('Suhu: ±50 °C', low=-50.0, high=50.0, unit='°C')
        self.check('Suhu: -10 - -2 °C', low=-10.0, high=-2.0, unit='°C')

    def test_open_ranges(self):
        self.check('Berat: maks 220 g', label='Berat', high=220.0, unit='g', open_low=True, open_high=False)
        self.check('Kekerasan Vickers: > 5 HV', low=5.0, unit='HV', open_low=False, open_high=True)
        self.check('Suhu: hingga 300 °C', high=300.0, open_low=True)

    def test_accuracy_and_resolution(self):
        self.check('Suhu: -20 s/d 60 °C; akurasi ±0,5 °C; resolusi 0,1 °C', low=-20.0, high=60.0, accuracy_abs=0.5, accuracy_unit='°C', resolution=0.1)
        self.check('Tekanan: 0-10 bar, akurasi ±1,6% FS', accuracy_rel_pct=1.6, accuracy_rel_basis='full_scale', accuracy_abs=None)
        self.check('Voltage: 0-600 V, accuracy ±(0.5% rdg + 2 digits), resolution 0.1 V', accuracy_rel_pct=0.5, accuracy_rel_basis='reading', accuracy_digits=2, resolution=0.1)
        self.check('Suhu: 0-50 °C, accuracy: ±0.3', accuracy_abs=0.3, accuracy_unit='')
        self.check('Tekanan: 0-16 bar, kelas 1,6', accuracy_class='1,6', accuracy_abs=None)

    def test_noise_is_not_guessed(self):
        for line in ('', 'Fitur unggulan', 'Garansi: 12 bulan resmi', 'Suhu: bagus sekali', 'Suhu: 10 °C', 'Suhu: 60 - 20 °C'):
            self.assertIsNone(parse_line(line), line)
