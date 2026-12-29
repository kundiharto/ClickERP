"""Kesiapan produk: apa yang kurang, menurut siapa, dan seberapa ringan menghitungnya."""
import logging
import time
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import PublishCommon

TAGS = ('post_install', '-at_install', 'clickerp_publish')


@tagged(*TAGS)
class TestReadiness(PublishCommon):

    def row(self, product):
        return self.env['clickerp.product.readiness']._for(product)

    def lacks(self, product):
        row = self.row(product)
        return {name[5:] for name in row._fields if name.startswith('lack_') and row[name]}

    def test_each_requirement_is_named_until_all_are_met(self):
        product = self.make_air_product('Anemometer Siap', description_sale=False)
        self.assertEqual(self.lacks(product), {'photo', 'spec', 'description'})
        rows = self.spec_full(product, verify=False)
        self.assertEqual(self.lacks(product), {'photo', 'verify', 'description'})
        self.assertIn(self.attr_speed.name, self.row(product).verify_note)
        rows.with_user(self.tech).action_verify()
        product.description_sale = 'Untuk ruang bersih'
        self.assertEqual(self.lacks(product), {'photo'})
        self.assertFalse(product.web_publishable)
        self.photo(product)
        row = self.row(product)
        self.assertEqual((self.lacks(product), row.ready, row.missing_count, row.missing), (set(), True, 0, False))
        product.invalidate_recordset(['web_publishable'])
        self.assertTrue(product.web_publishable)
        self.assertIn(product, self.env['product.template'].search([('web_publishable', '=', True)]))
        self.assertNotIn(product, self.env['product.template'].search([('web_publishable', '=', False)]))
        self.assertNotIn(product, self.env['product.template'].search([('web_publishable', '!=', True)]))

    def test_block_and_status_always_count(self):
        product = self.make_product()
        product.write({'pi_blocked': True, 'pi_block_reason': 'Penarikan'})
        self.assertIn('status', self.lacks(product))
        self.assertEqual(self.row(product).status_note, 'Diblokir')
        self.assertIn('Kandidat', self.row(self.candidate()).status_note)

    def test_approved_photo_asset_is_enough(self):
        product = self.make_product()
        asset = self.make_photo(product, approve=False)
        self.assertIn('photo', self.lacks(product))
        asset.with_user(self.designer).action_pi_submit_asset()
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        self.assertNotIn('photo', self.lacks(product))
        asset.with_user(self.manager).action_pi_retire()
        self.assertIn('photo', self.lacks(product))

    def test_photo_counts_only_while_it_can_be_published(self):
        product = self.make_product()
        asset = self.make_photo(product)
        self.assertTrue(product.image_1920)
        self.assertNotIn('photo', self.lacks(product))
        asset.with_user(self.designer).write({'pi_usage_rights': 'stock', 'pi_usage_until': fields.Date.today() - timedelta(days=1)})
        self.assertTrue(self.env['clickerp.product.readiness.mark'].search([('product_tmpl_id', '=', product.id)]))
        self.assertIn('photo', self.lacks(product), 'hak gunanya habis')
        asset.with_user(self.designer).pi_usage_until = False
        self.assertNotIn('photo', self.lacks(product))
        asset.with_user(self.manager).action_pi_retire()
        self.assertTrue(product.image_1920, 'fotonya tetap ada')
        self.assertIn('photo', self.lacks(product), 'tetapi tidak bisa terbit')
        self.photo(product)
        self.assertNotIn('photo', self.lacks(product), 'foto yang dipasang orang tetap dihitung')
        paper = self.make_product('Bukan Gambar')
        self.make_photo(paper, content=b'%PDF-1.4', name='x.pdf')
        self.assertIn('photo', self.lacks(paper))

    def test_datasheet_only_when_asked_and_only_while_valid(self):
        product = self.make_product()
        self.assertNotIn('datasheet', self.lacks(product))
        self.policy.need_datasheet = True
        self.assertIn('datasheet', self.lacks(product))
        self.make_doc(product, self.env.ref('clickerp_pi_dossier.doctype_manual'))
        self.assertIn('datasheet', self.lacks(product))
        self.make_doc(product, self.env.ref('clickerp_pi_dossier.doctype_datasheet'))
        self.assertNotIn('datasheet', self.lacks(product))

    def test_category_rule_reaches_children_and_the_nearest_wins(self):
        parent = self.env['product.category'].create({'name': 'Aksesori'})
        child = self.env['product.category'].create({'name': 'Kabel', 'parent_id': parent.id})
        product = self.make_product('Kabel Uji', categ_id=child.id, description_sale=False)
        self.assertEqual(self.lacks(product), {'photo', 'spec', 'description'})
        rule = self.env['clickerp.publish.readiness.rule'].with_user(self.manager)
        rule.create({'policy_id': self.policy.id, 'categ_id': parent.id, 'need_photo': True, 'need_spec': False, 'need_description': False})
        self.assertEqual(self.lacks(product), {'photo'})
        rule.create({'policy_id': self.policy.id, 'categ_id': child.id, 'need_photo': False, 'need_spec': False, 'need_description': True})
        self.assertEqual(self.lacks(product), {'description'})

    def test_category_without_core_specs_needs_one_verified_number(self):
        category = self.env['product.category'].create({'name': 'Tanpa Inti'})
        self.env['pi.spec.attribute'].search([('category_ids', '=', False)]).required = False
        product = self.make_product(categ_id=category.id)
        self.assertIn('spec', self.lacks(product))
        spec = self.spec(product, self.attr_ip, value_enum=self.attr_ip._options()[0])
        self.assertEqual({'spec', 'verify'} & self.lacks(product), {'verify'})
        spec.with_user(self.tech).action_verify()
        self.assertFalse({'spec', 'verify'} & self.lacks(product))

    # ------------------------------------------------------------------ bertahap
    def test_changes_only_mark_and_the_job_counts(self):
        product = self.make_product()
        row = self.row(product)
        self.env['clickerp.product.readiness']._cron_refresh()
        product.name = 'Nama baru'
        self.assertFalse(self.env['clickerp.product.readiness.mark'].search([('product_tmpl_id', '=', product.id)]), 'nama tidak mengubah kesiapan')
        self.env.cr.precommit.run()
        triggers = [('cron_id', '=', self.env.ref('clickerp_publish.cron_readiness').id)]
        before = self.env['ir.cron.trigger'].search_count(triggers)
        self.photo(product)
        self.assertTrue(self.env['clickerp.product.readiness.mark'].search([('product_tmpl_id', '=', product.id)]))
        self.assertTrue(row.lack_photo, 'belum dihitung ulang')
        product.description_sale = False
        self.env.cr.precommit.run()
        self.assertEqual(self.env['ir.cron.trigger'].search_count(triggers), before + 1, 'sekali saja per penyimpanan')
        self.env['clickerp.product.readiness']._cron_refresh()
        self.assertEqual((row.lack_photo, row.lack_description), (False, True))
        self.assertFalse(self.env['clickerp.product.readiness.mark'].search([('product_tmpl_id', '=', product.id)]))

    def test_job_adds_new_products_and_drops_those_no_longer_sold(self):
        Row = self.env['clickerp.product.readiness']
        product, service = self.make_product(), self.make_product('Jasa Pasang', type='service', pi_model='J1')
        Row._cron_refresh()
        self.assertTrue(Row.search([('product_tmpl_id', '=', product.id), ('company_id', '=', self.company.id), ('checked_at', '!=', False)]))
        self.assertFalse(Row.search([('product_tmpl_id', '=', service.id)]))
        product.active = False
        Row._cron_refresh()
        self.assertFalse(Row.search([('product_tmpl_id', '=', product.id)]))
        self.policy.track_readiness = False
        Row._cron_refresh()
        self.assertFalse(Row.search([('company_id', '=', self.company.id)]))

    def test_one_broken_product_does_not_hold_the_rest(self):
        Row = self.env['clickerp.product.readiness']
        bad, good = self.make_product('Rusak'), self.make_product('Baik', pi_model='G1')
        original = Row.__class__._evaluate

        def evaluate(this, products, company):
            if bad in products:
                raise ValueError('sengaja')
            return original(this, products, company)
        with patch.object(self.registry['clickerp.product.readiness'], '_evaluate', evaluate), mute_logger('odoo.addons.clickerp_publish.models.readiness'):
            Row._cron_refresh()
        rows = {r.product_tmpl_id: r for r in Row.search([('product_tmpl_id', 'in', (bad | good).ids), ('company_id', '=', self.company.id)])}
        self.assertTrue(rows[good].missing_count)
        self.assertFalse(rows[bad].missing_count)
        self.assertTrue(rows[bad].checked_at, 'dicoba lagi besok, bukan berputar terus')

    def test_expiry_is_noticed_the_next_day(self):
        row = self.row(self.make_product())
        row.sudo().write({'checked_at': self.env.cr.now() - timedelta(days=2)})
        with patch.object(self.registry['clickerp.product.readiness'], '_recompute', autospec=True) as counted:
            counted.side_effect = lambda rows: rows.sudo().write({'checked_at': self.env.cr.now()})
            self.env['clickerp.product.readiness']._refresh_company(self.company)
        self.assertTrue(any(row in call.args[0] for call in counted.call_args_list))

    def test_thousands_of_products(self):
        """2.600 produk: penyimpanan tidak menghitung apa pun, dan pekerjaan terjadwalnya selesai dalam hitungan detik."""
        products = self.env['product.template'].with_context(pi_no_dedupe=True, tracking_disable=True).create(
            [{'name': f'Massal {i}', 'type': 'consu', 'sale_ok': True, 'categ_id': self.categ_air.id, 'description_sale': 'x' if i % 2 else False} for i in range(2600)])
        Row = self.env['clickerp.product.readiness']
        start = time.monotonic()
        Row._refresh_company(self.company)
        first = time.monotonic() - start
        self.assertEqual(Row.search_count([('product_tmpl_id', 'in', products.ids), ('checked_at', '!=', False)]), 2600)
        self.env.flush_all()
        self.env.invalidate_all()
        with self.assertQueryCount(12):     # tambahan beban saat menyimpan, untuk 200 produk sekaligus
            Row._mark(products[:200])
            self.env.flush_all()
        start = time.monotonic()
        found = self.env['product.template'].search_count([('web_publishable', '=', False), ('id', 'in', products.ids)])
        self.assertEqual(found, 2600)
        logging.getLogger(__name__).info('KESIAPAN 2600 produk: pertama %.1f dtk, saring %.3f dtk', first, time.monotonic() - start)
        self.assertLess(first, 120)

    # ------------------------------------------------------------------ meminta dilengkapi dan hak
    def test_ask_the_right_person_once(self):
        product = self.make_air_product()
        self.spec_full(product, verify=False)
        product.pi_owner_id = self.tech
        row = self.row(product).with_user(self.sales)
        row.with_context(lack='verify').action_ask()
        row.with_context(lack='verify').action_ask()
        activity = product.activity_ids.filtered(lambda a: 'Verifikasi angka' in a.summary)
        self.assertEqual((len(activity), activity.user_id), (1, self.tech))
        row.with_context(lack='description').action_ask()
        person = product.activity_ids.filtered(lambda a: 'Deskripsi' in a.summary).user_id
        self.assertTrue(person.has_group('clickerp_pi_core.group_pi_product_admin'), 'pemilik produk yang tidak berwenang dilewati')

    def test_nobody_types_the_result(self):
        row = self.row(self.make_product())
        for user in (self.sales, self.manager, self.editor, self.admin_product):
            for call in (lambda u=user: row.with_user(u).write({'ready': True}), lambda u=user: row.with_user(u).unlink(),
                         lambda u=user: self.env['clickerp.product.readiness'].with_user(u).create({'product_tmpl_id': row.product_tmpl_id.id, 'company_id': self.company.id})):
                with self.assertRaises(AccessError):
                    call()
        with self.assertRaises(AccessError):
            row.with_user(self.gudang).read(['ready'])
        self.assertIn(row.product_tmpl_id.with_user(self.gudang).web_publishable, (True, False), 'halaman produk tetap terbuka bagi semua')

    def test_companies_have_their_own_requirements(self):
        other = self.env['res.company'].create({'name': 'PT Kedua Kesiapan'})
        product = self.make_product(description_sale=False)
        self.env['clickerp.publish.policy']._for(other).write({'need_photo': False, 'need_spec': False, 'need_description': False})
        Row = self.env['clickerp.product.readiness']
        self.assertTrue(Row._for(product, other).ready)
        self.assertFalse(Row._for(product, self.company).ready)
        self.assertTrue(product.with_company(other).web_publishable)
        self.assertFalse(product.with_company(self.company).web_publishable)
        self.assertEqual(Row.with_user(self.sales).search([('product_tmpl_id', '=', product.id)]).company_id, self.company)
