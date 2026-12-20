from odoo.tests import tagged
from odoo.tests.common import BaseCase

from ..services import normalizer as nz


@tagged('post_install', '-at_install', 'clickerp_partner_dedupe', 'standard')
class TestNormalizer(BaseCase):

    def test_company_name_and_entity(self):
        a = nz.normalize_company_name('PT. Java Multi, Tbk')
        b = nz.normalize_company_name('Java Multi PT')
        self.assertEqual(a.name, 'java multi')
        self.assertEqual(a.name, b.name)
        self.assertEqual(a.entity_type, 'pt')
        cv = nz.normalize_company_name('CV Java Multi')
        self.assertEqual(cv.name, 'java multi')
        self.assertEqual((cv.entity_type, a.entity_type), ('cv', 'pt'))  # tipe beda tapi nama sama → "mirip"
        self.assertEqual(nz.normalize_company_name('Maju Jaya Sdn Bhd').entity_type, 'sdn_bhd')
        self.assertEqual(nz.normalize_company_name('Acme Inc.').name, 'acme')
        self.assertEqual(nz.normalize_company_name('Koperasi Sejahtera').name, 'sejahtera')

    def test_company_word_boundary(self):
        # "pt"/"inc" di dalam kata atau di tengah nama tidak boleh terlepas
        self.assertEqual(nz.normalize_company_name('Optima Prima').name, 'optima prima')
        self.assertEqual(nz.normalize_company_name('Toko TB Jaya').name, 'toko tb jaya')
        self.assertEqual(nz.normalize_company_name('PT').name, 'pt')  # nama hanya badan hukum tidak dikosongkan

    def test_person_name(self):
        self.assertEqual(nz.normalize_person_name('Bpk. Budi Santoso, S.T.'), nz.normalize_person_name('Budi Santoso'))
        self.assertEqual(nz.normalize_person_name('Dr. Ir. H. Heri Putri, M.M.'), 'heri putri')
        for safe in ('Heri', 'Siti', 'Putri', 'Siti Putri', 'Hendra Sitinjak', 'Stephanie'):
            self.assertEqual(nz.normalize_person_name(safe), safe.lower(), safe)
        self.assertEqual(nz.normalize_person_name('Ibu Siti'), 'siti')

    def test_phone(self):
        for raw in ('0812-3456-7890', '+62 812 3456 7890', '6281234567890', '(0812) 3456 7890'):
            self.assertEqual(nz.normalize_phone_e164(raw), '+6281234567890', raw)
        for bad in ('', None, 'abc', '12', '0000000000', '08'):
            self.assertEqual(nz.normalize_phone_e164(bad), '', bad)
        self.assertEqual(nz.normalize_phone_e164('021-5551234'), '+62215551234')
        self.assertTrue(nz.phone_is_mobile_id('+6281234567890'))
        self.assertFalse(nz.phone_is_mobile_id('+62215551234'))

    def test_email(self):
        corp = nz.normalize_email('Budi@PT-Maju.co.id')
        self.assertEqual((corp.email, corp.domain, corp.is_public), ('budi@pt-maju.co.id', 'pt-maju.co.id', False))
        self.assertTrue(nz.normalize_email('a@gmail.com').is_public)
        self.assertTrue(nz.normalize_email('a@yahoo.co.id').is_public)
        self.assertEqual(nz.normalize_email('bukan-email').email, '')
        self.assertTrue(nz.normalize_email('x@mail.example', nz.parse_public_domains('mail.example')).is_public)

    def test_tax_ids(self):
        self.assertEqual(nz.normalize_tax_id('01.234.567.8-901.000'), '012345678901000')
        self.assertEqual(nz.normalize_tax_id('0012345678901000'), '012345678901000')  # 0 + 15 digit → 15 digit
        self.assertEqual(nz.normalize_tax_id('3201234567890001'), '3201234567890001')
        for bad in ('123', '', '000000000000000', None):
            self.assertEqual(nz.normalize_tax_id(bad), '')
        self.assertEqual(nz.normalize_nik('3201 2345 6789 0001'), '3201234567890001')
        self.assertEqual(nz.normalize_nik('123'), '')
        self.assertEqual(nz.normalize_nik('0001234567890001'), '')  # kode provinsi tidak valid

    def test_address_fingerprint(self):
        a = nz.normalize_address_fingerprint('Jalan Sudirman Nomor 5 Blok A RT 03/RW 05', '', '12190')
        b = nz.normalize_address_fingerprint('Jl. Sudirman No. 05 Blk A RT03 RW05', '', '12190')
        self.assertEqual(a, b)
        self.assertIn('jl sudirman no 5', a)
        self.assertEqual(nz.normalize_street('Gang Mawar Kavling 7'), 'gg mawar kav 7')
        self.assertEqual(nz.normalize_address_fingerprint('Jalan Sudirman', '', '12190'), '')  # tanpa nomor → terlalu umum

    def test_hierarchy_hint(self):
        h = nz.parse_hierarchy_hint('PT Maju - Gudang')
        self.assertEqual((h.base, h.kind), ('PT Maju', 'branch'))
        self.assertEqual(nz.parse_hierarchy_hint('PT Maju Cabang Surabaya').kind, 'branch')
        self.assertEqual(nz.parse_hierarchy_hint('Budi (PT Maju)').kind, 'contact')
        self.assertIsNone(nz.parse_hierarchy_hint('Toko Budi'))
