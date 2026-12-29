from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase

from ..services import normalizer as nz


@tagged('post_install', '-at_install', 'clickerp_partner_dedupe')
class TestContactPoints(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'skip_dedupe_check': True})
        cls.Partner = cls.env['res.partner']
        cls.office = cls.Partner.create({'name': 'PT Banyak Nomor Uji', 'is_company': True, 'phone': '021 555 7001', 'email': 'info@banyaknomor.test'})

    def add(self, kind, value, use='other', partner=None):
        return self.env['partner.alias'].create({'partner_id': (partner or self.office).id, 'kind': kind, 'value': value, 'use': use})

    def test_01_several_addresses_in_one_field(self):
        self.assertEqual(nz.normalize_email('A@Satu.test, b@dua.test').email, 'a@satu.test', 'alamat pertama, sama seperti bawaannya')
        self.assertEqual(nz.normalize_email('"Budi" <budi@satu.test>; b@dua.test').email, 'budi@satu.test')
        self.assertEqual(nz.split_emails('a@satu.test; B@dua.test, salah, a@satu.test'), ['a@satu.test', 'b@dua.test'])
        partner = self.Partner.create({'name': 'Dua Email Uji', 'email': 'satu@duaemail.test, dua@duaemail.test'})
        self.assertEqual(partner.email_normalized, 'satu@duaemail.test')

    def test_02_whatsapp_number(self):
        self.assertEqual(self.office._wa_phone(), '021 555 7001')
        self.add('phone', '0813 1000 2000', 'personal')
        self.assertEqual(self.office._wa_phone(), '0813 1000 2000', 'telepon kantor tidak bisa WhatsApp')
        self.office.whatsapp_number = '0812 9000 1000'
        self.assertEqual(self.office._wa_phone(), '0812 9000 1000')
        self.assertEqual(self.Partner.search([('whatsapp_number', 'ilike', '9000 1000')]), self.office)
        self.office.whatsapp_number = '0813 1000 2000'
        rows = self.office.reach_ids.filtered(lambda a: a.kind == 'phone')
        self.assertEqual(sorted(rows.mapped('use')), ['other', 'whatsapp'], 'nomor lama disimpan, bukan dihapus')
        self.office.whatsapp_number = False
        self.assertEqual(self.office._wa_phone(), '0812 9000 1000')

    def test_08_a_number_nobody_chose_is_not_used(self):
        self.add('phone', '0813 1000 3000', 'finance')
        self.env['partner.alias'].create({'partner_id': self.office.id, 'kind': 'phone', 'value': '0813 1000 4000', 'source': 'merge'})
        self.assertEqual(self.office._wa_phone(), '021 555 7001', 'nomor Tagihan dan sisa penggabungan tidak dipilih sendiri')
        abroad = self.Partner.create({'name': 'Singapore Uji', 'phone': '+65 9123 4567'})
        self.add('phone', '0813 1000 5000', 'other', partner=abroad)
        self.assertEqual(abroad._wa_phone(), '+65 9123 4567')

    def test_09_edited_values_are_checked_too(self):
        row = self.add('phone', '0813 1000 6000')
        with self.assertRaises(ValidationError), self.cr.savepoint():
            row.value = 'abc'
        row.value = '0813 1000 7000'
        self.assertIn('81310007000', row.value_normalized)

    def test_10_colleague_with_the_second_office_number(self):
        self.add('phone', '021 555 7002', 'office')
        found = self.env['partner.dedupe.service'].find_candidates({'name': 'Budi Rekan Uji', 'phone': '021 555 7002', 'parent_id': self.office.id, 'is_company': False})
        self.assertNotIn(self.office.id, [row['partner_id'] for row in found])

    def test_11_merge_keeps_the_code_and_the_whatsapp_number(self):
        a = self.Partner.create({'name': 'PT Gabung Kode', 'is_company': True, 'phone': '0812 1111 0001'})
        b = self.Partner.create({'name': 'PT Gabung Kode Lama', 'is_company': True, 'phone': '021 555 9001', 'ref': 'GBG-00012', 'whatsapp_number': '0812 1111 0009'})
        wizard = self.env['partner.safe.merge.wizard'].create({'partner_a_id': a.id, 'partner_b_id': b.id, 'survivor_id': a.id})
        wizard._do_merge(a.sudo(), b.sudo())
        self.assertEqual((a.ref, a._wa_phone()), ('GBG-00012', '0812 1111 0001'))

    def test_12_company_addresses_are_never_a_contact(self):
        self.add('email', 'alias@perusahaan.test')
        found = self.Partner._find_or_create_from_emails(['alias@perusahaan.test'], ban_emails=['alias@perusahaan.test'], no_create=True)
        self.assertFalse(found[0])

    def test_13_portal_can_still_search(self):
        portal = new_test_user(self.env, 'nomor_portal', 'base.group_portal')
        self.Partner.with_user(portal).name_search('Banyak Nomor')

    def test_03_wrong_values_are_refused(self):
        for kind, value in (('phone', 'abc'), ('email', 'bukan email')):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self.add(kind, value)

    def test_04_found_by_the_other_number_and_email(self):
        self.add('phone', '0813-7777-1234', 'finance')
        self.add('email', 'tagihan@lainnya.test', 'finance')
        for text in ('0813-7777', 'tagihan@lainnya'):
            self.assertIn(self.office.id, [i for i, _name in self.Partner.name_search(text)])
        found = self.env['partner.dedupe.service'].find_candidates({'name': 'Tidak Mirip Sama Sekali', 'phone': '+62 813 7777 1234', 'is_company': True})
        self.assertEqual(found[0]['partner_id'], self.office.id)
        self.assertIn('phone', found[0]['matched_reasons'])

    def test_05_incoming_mail_is_recognised(self):
        self.add('email', 'direktur@banyaknomor.test')
        many = self.Partner.create({'name': 'Dua Email Uji', 'email': 'utama@pecah.test, kedua@pecah.test'})
        before = self.Partner.search_count([])
        found = self.Partner._find_or_create_from_emails(['"Pak Dir" <direktur@banyaknomor.test>', 'kedua@pecah.test', 'info@banyaknomor.test', 'baru@orang.test'])
        self.assertEqual([p.id for p in found[:3]], [self.office.id, many.id, self.office.id])
        self.assertEqual((found[3].email, self.Partner.search_count([])), ('baru@orang.test', before + 1), 'yang memang baru tetap dibuat')

    def test_06_main_address_wins(self):
        other = self.Partner.create({'name': 'Pemilik Asli Uji', 'email': 'milik@sendiri.test'})
        self.add('email', 'milik@sendiri.test')
        self.assertEqual(self.Partner._find_or_create_from_emails(['milik@sendiri.test'])[0], other)

    def test_07_form_for_sales(self):
        seller = new_test_user(self.env, 'nomor_sales', 'base.group_user,base.group_partner_manager,sales_team.group_sale_salesman')
        with Form(self.office.with_user(seller)) as form:
            form.whatsapp_number = '0812 3333 4444'
            with form.reach_ids.new() as row:
                row.kind, row.value, row.use = 'email', 'gudang@banyaknomor.test', 'other'
        self.assertEqual(self.office._wa_phone(), '0812 3333 4444')
        self.assertEqual(len(self.office.reach_ids), 2)
