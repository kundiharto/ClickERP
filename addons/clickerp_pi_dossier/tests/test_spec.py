from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import DossierCommon


@tagged('post_install', '-at_install', 'clickerp_pi_dossier')
class TestSpec(DossierCommon):

    def test_attributes_apply_by_category_chain(self):
        air = self.make_air_product()
        other = self.make_product('Barang Biasa')
        Attr = self.env['pi.spec.attribute']
        self.assertIn(self.attr_speed, Attr._applicable(air))
        self.assertNotIn(self.attr_speed, Attr._applicable(other))
        self.assertIn(self.attr_ip, Attr._applicable(other), 'atribut tanpa kategori berlaku untuk semua')
        child = self.env['product.category'].create({'name': 'Anak Aliran Udara', 'parent_id': self.categ_air.id})
        self.assertIn(self.attr_speed, Attr._applicable(self.make_product('Turunan', categ_id=child.id)), 'kategori induk berlaku untuk turunannya')

    def test_value_validation(self):
        product = self.make_air_product()
        with self.assertRaises(ValidationError, msg='min > maks'):
            self.spec(product, self.attr_speed, value_min=20, value_max=5)
        with self.assertRaises(ValidationError, msg='di luar batas wajar'):
            self.spec(product, self.attr_speed, value_min=0, value_max=1000)
        with self.assertRaises(ValidationError, msg='pilihan tidak dikenal'):
            self.spec(product, self.attr_probe, value_enum='Tidak ada')
        ok = self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        self.assertTrue(ok.filled)
        self.assertEqual(ok.display_value, '0.4 – 30 m/s')

    def test_one_spec_per_attribute(self):
        product = self.make_air_product()
        self.spec(product, self.attr_ip, value_enum='IP65')
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            self.spec(product, self.attr_ip, value_enum='IP54')

    def test_revision_rises_and_verification_resets(self):
        product = self.make_air_product()
        rev = product.pi_spec_revision
        spec = self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        self.assertEqual(product.pi_spec_revision, rev + 1, 'menambah spesifikasi menaikkan revisi')
        spec.with_user(self.tech).action_verify()
        self.assertTrue(spec.verified)
        self.assertEqual(product.pi_spec_revision, rev + 1, 'verifikasi tidak mengubah isi spesifikasi')
        spec.with_user(self.buyer).write({'value_max': 35})
        self.assertEqual(product.pi_spec_revision, rev + 2)
        self.assertFalse(spec.verified, 'mengubah nilai membatalkan verifikasi')
        spec.with_user(self.buyer).write({'source_note': 'hal. 3'})
        self.assertEqual(product.pi_spec_revision, rev + 2, 'catatan sumber bukan perubahan spesifikasi')
        spec.with_user(self.buyer).unlink()
        self.assertEqual(product.pi_spec_revision, rev + 3)
        decisions = self.env['pi.decision'].search([('subject_model', '=', 'product.template'), ('subject_id', '=', product.id), ('decision_type', '=', 'spec_change')])
        self.assertEqual(len(decisions), 3, 'setiap revisi tercatat sebagai keputusan (linimasa)')

    def test_identity_change_also_flags_revision_event(self):
        product = self.make_air_product()
        rev = product.pi_spec_revision
        product.write({'pi_model': '999'})
        self.assertEqual(product.pi_spec_revision, rev + 1)
        self.assertTrue(self.env['clickerp.domain.event'].search([('code', '=', 'pi.spec.changed'), ('res_id', '=', product.id)]))

    def test_only_technical_verifies_and_values_are_required(self):
        product = self.make_air_product()
        spec = self.spec(product, self.attr_speed, value_min=1, value_max=10)
        with self.assertRaises(AccessError):
            spec.with_user(self.buyer).action_verify()
        with self.assertRaises(AccessError):
            spec.with_user(self.buyer).write({'verified': True})
        empty = self.spec(product, self.attr_ip)
        with self.assertRaises(UserError):
            empty.with_user(self.tech).action_verify()
        forged = self.spec(self.make_air_product('Lain'), self.attr_ip, value_enum='IP65', verified=True)
        self.assertFalse(forged.verified, 'verified pada create dari pengguna biasa diabaikan')

    def test_sales_reads_but_cannot_write(self):
        product = self.make_air_product()
        spec = self.spec(product, self.attr_ip, value_enum='IP65')
        self.assertEqual(spec.with_user(self.sales).display_value, 'IP65')
        with self.assertRaises(AccessError):
            spec.with_user(self.sales).write({'value_enum': 'IP54'})
        with self.assertRaises(AccessError):
            self.env['pi.spec.attribute'].with_user(self.sales).create({'name': 'Atribut Sales'})

    def test_attribute_in_use_cannot_change_type_or_be_deleted(self):
        product = self.make_air_product()
        self.spec(product, self.attr_ip, value_enum='IP65')
        with self.assertRaises(UserError):
            self.attr_ip.write({'value_type': 'text'})
        with self.assertRaises(UserError):
            self.attr_ip.unlink()
