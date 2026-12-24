import re
from datetime import date, datetime

from freezegun import freeze_time

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'clickerp_brand')
class TestTimezone(TransactionCase):

    def _company(self, code, **vals):
        country = self.env['res.country'].search([('code', '=', code)]) if code else self.env['res.country']
        self.env.user.tz = False
        return self.env['res.company'].with_context(tz=False).create({'name': 'Uji %s' % code, 'country_id': country.id, **vals})

    def test_indonesia_is_not_utc(self):
        self.assertEqual(self._company('ID').tz, 'Asia/Jakarta')
        self.assertEqual(self._company(False).tz, 'Asia/Jakarta')
        self.assertEqual(self._company('US').tz, 'UTC', 'negara lain tidak ditebak')

    def test_manual_zone_is_kept(self):
        company = self._company('ID')
        company.tz = 'Asia/Makassar'
        self.env['res.company']._clickerp_fix_timezone()
        self.assertEqual(company.tz, 'Asia/Makassar')

    def test_fix_reaches_inherited_schedules_only(self):
        company = self._company('ID')
        company.tz = 'UTC'
        Resource = self.env['resource.resource']
        inherited = Resource.create({'name': 'Warisan', 'company_id': company.id, 'tz': 'UTC'})
        chosen = Resource.create({'name': 'Pilihan', 'company_id': company.id, 'tz': 'Asia/Jayapura'})
        self.env['res.company']._clickerp_fix_timezone()
        self.assertEqual((company.tz, inherited.tz, chosen.tz), ('Asia/Jakarta', 'Asia/Jakarta', 'Asia/Jayapura'))

    def test_new_resource_follows_company(self):
        company = self._company('ID')
        company.tz = 'Asia/Makassar'
        self.env.user.company_ids += company
        Resource = self.env['resource.resource'].with_company(company).with_context(tz=False)
        self.assertEqual(Resource.create({'name': 'Tanpa zona'}).tz, 'Asia/Makassar')
        self.assertEqual(Resource.create({'name': 'Dipilih', 'tz': 'Asia/Jayapura'}).tz, 'Asia/Jayapura')

    def test_local_day(self):
        """Tanggal berganti menurut jam perusahaan, siapa pun yang menjalankannya."""
        jakarta, jayapura = self._company('ID'), self._company('ID', name='Uji WIT')
        jayapura.tz = 'Asia/Jayapura'
        with freeze_time('2035-03-05 16:30:00'):       # 23.30 WIB, 01.30 WIT
            self.assertEqual((jakarta._clickerp_local_day(), jayapura._clickerp_local_day()), (date(2035, 3, 5), date(2035, 3, 6)))
        self.assertEqual(jakarta._clickerp_local_day(datetime(2035, 3, 5, 17)), date(2035, 3, 6), 'tengah malam WIB')
        self.assertEqual(jakarta._clickerp_local_day(date(2035, 3, 5)), date(2035, 3, 5), 'tanggal tanpa jam tidak digeser')
        self.assertFalse(jakarta._clickerp_local_day(False))
        self.assertEqual(self.env['res.company']._clickerp_local_day(), self.env.company._clickerp_local_day(), 'kosong berarti perusahaan aktif')

    def test_period_text(self):
        text = self.env['res.company']._clickerp_period_text
        start, stop = datetime(2035, 3, 5, 6, 30), datetime(2035, 3, 5, 7, 30)
        self.assertEqual(text(start, stop, 'Asia/Jakarta'), 'Senin, 5 Maret 2035, 13.30–14.30 WIB')
        self.assertEqual(text(start, None, 'Asia/Jayapura'), 'Senin, 5 Maret 2035, 15.30 WIT')
        self.assertEqual(text(datetime(2035, 3, 5, 15), datetime(2035, 3, 5, 23), 'Asia/Jakarta'),
                         'Senin, 5 Maret 2035, 22.00 – Selasa, 6 Maret 2035, 06.00 WIB')
        self.assertEqual(text(False), '')

    def test_replace_in_body_keeps_edits(self):
        template = self.env['mail.template'].create({
            'name': 'Uji', 'model_id': self.env.ref('base.model_res_partner').id, 'body_html': '<p>Suntingan saya</p><p>LAMA</p>'})
        template._clickerp_replace_in_body(re.compile('LAMA'), 'BARU')
        self.assertIn('Suntingan saya', template.body_html)
        self.assertIn('BARU', template.body_html)
