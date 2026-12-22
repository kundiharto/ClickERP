from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestProductDuplicate(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = new_test_user(cls.env, login='pi_dup', groups='base.group_user,product.group_product_manager,'
                                 'clickerp_pi_core.group_pi_product_admin,clickerp_pi_core.group_pi_create_product')
        cls.first = cls.env['product.template'].create(
            {'name': 'Anemometer Testo 405', 'pi_brand': 'Testo', 'pi_model': '405-i', 'pi_part_number': '0560 4053'})
        cls.Product = cls.env['product.template'].with_user(cls.user)

    def test_identitas_sama_ditolak(self):
        for vals in ({'pi_part_number': '05604053'}, {'pi_brand': 'TESTO', 'pi_model': '405 i'}):
            with self.assertRaises(ValidationError):
                self.Product.create({'name': 'Produk Baru', **vals})

    def test_alasan_membuka_gerbang(self):
        product = self.Product.create({'name': 'Varian', 'pi_part_number': '0560 4053', 'pi_duplicate_reason': 'Kemasan berbeda'})
        self.assertTrue(product)

    def test_part_sama_merek_lain_boleh(self):
        self.assertTrue(self.Product.create({'name': 'Lain', 'pi_brand': 'Fluke', 'pi_part_number': '05604053'}))

    def test_ubah_identitas_jadi_ganda_ditolak(self):
        other = self.Product.create({'name': 'Lain Lagi'})
        with self.assertRaises(ValidationError):
            other.write({'pi_part_number': '0560-4053'})

    def test_quick_create(self):
        for name in ('anemometer testo 405', 'Sensor 05604053'):
            with self.assertRaises(ValidationError):
                self.Product.name_create(name)
        self.assertTrue(self.Product.name_create('Termometer Benar-Benar Baru'))

    def test_duplikasi_produk_tetap_bisa(self):
        self.assertTrue(self.first.with_user(self.user).copy())

    def test_penawaran_dan_versi_pertama_sekali_simpan(self):
        offer = self.env['pi.offer'].create({'product_tmpl_id': self.first.id,
                                             'version_ids': [(0, 0, {'selling_price': 100.0})]})
        self.assertEqual(offer.version_ids.version_no, 1)
