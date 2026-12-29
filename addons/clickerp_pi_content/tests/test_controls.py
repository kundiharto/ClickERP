"""Kendali sebelum tayang: rencana tampil, angka yang belum terverifikasi, dan apa saja yang diikat sebuah persetujuan."""
import base64
import json

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.clickerp_pi_core.models.util import internal

from ..models.insight_rules import pi_unpublish_pending
from .common import ContentCommon


class ControlCommon(ContentCommon):

    def plan(self, product, site=None, intent='do_not_publish', **vals):
        return self.env['pi.product.website'].with_user(self.writer).create(
            {'product_tmpl_id': product.id, 'website_id': (site or self.site).id, 'intent': intent, **vals})

    def scheduled(self, content):
        content.with_user(self.writer).action_schedule()
        return content.publication_ids.filtered(lambda p: p.state == 'scheduled').with_user(self.writer)

    def approved_asset(self, product, **vals):
        asset = self.make_asset(product, **vals)
        asset.with_user(self.designer).action_pi_submit_asset()
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        return asset


@tagged('post_install', '-at_install', 'clickerp_pi_content')
class TestExcludedProduct(ControlCommon):
    """Rencana "Jangan ditampilkan di sini" menahan di semua jalan."""

    def test_schedule_is_refused_and_names_product_and_site(self):
        product = self.make_product('Alat Terlarang')
        self.plan(product)
        content = self.content(product)
        self.approve(content)
        with self.assertRaisesRegex(UserError, 'Alat Terlarang.*Situs Uji'):
            content.with_user(self.writer).action_schedule()
        self.assertFalse(content.publication_ids)
        self.assertEqual(content.state, 'approved')

    def test_direct_publication_is_refused(self):
        product = self.make_product('Alat Terlarang')
        self.plan(product)
        version = self.approve(self.content(product))
        with self.assertRaisesRegex(UserError, 'Alat Terlarang.*Situs Uji'):
            self.env['pi.publication'].with_user(self.writer).create({'content_version_id': version.id, 'website_id': self.site.id})

    def test_reschedule_and_moving_to_the_excluded_site_are_refused(self):
        product = self.make_product('Alat Terlarang')
        content = self.content(product, website_ids=[(6, 0, (self.site | self.site2).ids)])
        self.approve(content)
        publications = self.scheduled(content)
        first = publications.filtered(lambda p: p.website_id == self.site)
        self.plan(product)
        with self.assertRaisesRegex(UserError, 'Alat Terlarang.*Situs Uji'):
            first.planned_date = '2030-01-01'
        (publications - first).unlink()
        self.assertIn('Alat Terlarang', first.block_reason, 'yang sudah terjadwal langsung diberi tahu')
        self.plan(product, self.site2)
        self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id), ('website_id', '=', self.site.id)]).with_user(self.writer).intent = 'publish'
        self.assertFalse(first.block_reason)
        with self.assertRaisesRegex(UserError, 'Alat Terlarang.*Toko Uji'):
            first.write({'website_id': self.site2.id, 'url': 'https://toko-uji.co.id/a'})

    def test_new_version_cannot_follow_an_old_schedule(self):
        product = self.make_product('Alat Terlarang')
        content = self.content(product)
        self.approve(content)
        publication = self.scheduled(content)
        content.with_user(self.writer).action_new_version()
        version = self.approve(content, body='<p>Versi dua.</p>')
        self.plan(product)
        with self.assertRaisesRegex(UserError, 'Alat Terlarang.*Situs Uji'):
            content.with_user(self.writer).action_schedule()
        self.assertNotEqual(publication.content_version_id, version)

    def test_recording_and_copying_are_refused_and_no_reminder_is_sent(self):
        product = self.make_product('Alat Terlarang')
        content = self.content(product, planned_date='2020-01-01')
        self.approve(content)
        publication = self.scheduled(content)
        self.plan(product)
        for method in ('action_publish', 'action_copy_package'):
            with self.assertRaisesRegex(UserError, 'Alat Terlarang.*Situs Uji'):
                getattr(publication, method)()
        with self.assertRaisesRegex(UserError, 'Alat Terlarang.*Situs Uji'):
            content.with_user(self.writer).action_copy_package()
        with self.assertRaisesRegex(UserError, 'Alat Terlarang'):
            publication._publish(accepted={publication.id: 'sudah dibaca'})
        self.assertEqual(publication.state, 'scheduled')
        self.env['pi.content']._cron_check_sources()
        self.assertFalse(self.tasks(publication, 'content.publication.due'), 'tidak menyuruh menayangkan yang dilarang')
        self.assertEqual(content.state, 'scheduled', 'isinya tidak salah, jadi tidak ditandai Perlu Diperbarui')

    def test_plan_changed_while_live_asks_to_take_the_page_down(self):
        product = self.make_product('Alat Terlarang')
        _version, publication = self.publish(self.content(product))
        mapping = self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id), ('website_id', '=', self.site.id)]).with_user(self.writer)
        mapping.write({'intent': 'do_not_publish', 'intent_reason': 'Hak distribusi berakhir'})
        self.assertEqual(publication.state, 'unpublish_requested')
        self.assertIn('Hak distribusi berakhir', publication.block_reason)
        self.assertEqual(len(self.tasks(publication, 'content.publication.unpublish')), 1)
        mapping.intent = 'publish'
        self.assertEqual((publication.state, publication.block_reason), ('published', False), 'salah klik bisa dibatalkan')
        self.assertEqual(self.tasks(publication, 'content.publication.unpublish').state, '1_canceled')
        mapping.intent = 'do_not_publish'
        publication.with_user(self.writer).action_confirm_unpublished()
        mapping.intent = 'publish'
        self.assertEqual(publication.state, 'unpublished', 'yang sudah ditarik tidak dianggap tayang lagi')

    def test_other_reason_to_take_down_survives_the_plan(self):
        product = self.make_product()
        _version, publication = self.publish(self.content(product))
        publication.with_user(self.writer).action_request_unpublish()
        mapping = self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id)]).with_user(self.writer)
        mapping.intent = 'do_not_publish'
        mapping.intent = 'publish'
        self.assertEqual(publication.state, 'unpublish_requested')

    def test_plan_created_later_and_other_sites_untouched(self):
        product = self.make_product()
        content = self.content(product, website_ids=[(6, 0, (self.site | self.site2).ids)])
        self.approve(content)
        for publication in self.scheduled(content):
            publication.action_publish()
        self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id)]).unlink()
        self.plan(product, self.site2)
        states = {p.website_id: p.state for p in content.publication_ids}
        self.assertEqual(states, {self.site: 'published', self.site2: 'unpublish_requested'})

    def test_plan_broken_before_this_rule_is_reported_not_changed(self):
        product = self.make_product()
        _version, publication = self.publish(self.content(product))
        before = (pi_unpublish_pending(self.env(user=self.writer)) or {}).get('count', 0)
        mapping = self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id)])
        internal(mapping).write({'intent': 'do_not_publish'})     # keadaan lama: rencana ditulis sebelum penahannya ada
        self.env.flush_all()
        found = pi_unpublish_pending(self.env(user=self.writer))
        self.assertEqual(found['count'], before + 1)
        self.assertIn('Minta Ditarik', found['body'])
        self.assertEqual(publication.state, 'published')

    def _live_excluded(self):
        product = self.make_product('Alat Lama')
        _version, publication = self.publish(self.content(product))
        mapping = self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id)]).with_user(self.writer)
        mapping.write({'intent': 'do_not_publish', 'intent_reason': 'Alasan satu'})
        self.assertEqual(publication.state, 'unpublish_requested')
        return product, publication, mapping

    def test_release_does_not_depend_on_the_wording(self):
        product, publication, mapping = self._live_excluded()
        product.sudo().name = 'Alat Berganti Nama'
        self.site.sudo().name = 'Situs Berganti Nama'
        mapping.intent_reason = 'Alasan dua'
        self.env.invalidate_all()
        mapping.intent = 'publish'
        self.assertEqual((publication.state, publication.block_reason), ('published', False))

    def test_release_keeps_a_stronger_reason(self):
        product = self.make_product('Alat Harga')
        offer = self.priced(product)
        _version, publication = self.publish(self.content(product), body='<p>Harga Rp 1.000</p>', offers=offer)
        mapping = self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id)]).with_user(self.writer)
        mapping.intent = 'do_not_publish'
        offer.with_user(self.pricer).action_withdraw()
        self.process_events()
        mapping.intent = 'publish'
        self.assertEqual(publication.state, 'unpublish_requested', 'harganya sudah ditarik, jadi halamannya tetap harus turun')

    def test_archived_product_and_trashed_asset_are_still_checked(self):
        product = self.make_product('Alat Arsip')
        asset = self.approved_asset(product)
        content = self.content(product, asset_ids=[(6, 0, asset.ids)])
        version = self.approve(content)
        sources = self.env['pi.content.sources']
        self.assertFalse(sources.problems(version))
        asset.sudo().active = False
        self.env.invalidate_all()
        self.assertIn(asset.name, ' '.join(sources.problems(version)))
        asset.sudo().active = True
        self.plan(product)
        product.sudo().active = False
        self.env.invalidate_all()
        self.assertIn('Alat Arsip', ' '.join(sources.problems(version)))
        with self.assertRaisesRegex(UserError, 'Alat Arsip.*Situs Uji'):
            content.with_user(self.writer).action_schedule()

    def test_deleted_asset_is_noticed(self):
        product = self.make_product()
        asset = self.approved_asset(product)
        version = self.approve(self.content(product, asset_ids=[(6, 0, asset.ids)]))
        internal(asset.sudo()).unlink()
        self.env.invalidate_all()
        self.assertIn('sudah dihapus', ' '.join(self.env['pi.content.sources'].problems(version)))

    def test_copying_from_the_version_follows_the_sites(self):
        product = self.make_product('Alat Terlarang')
        content = self.content(product, website_ids=[(6, 0, (self.site | self.site2).ids)])
        version = self.approve(content).with_user(self.writer)
        self.assertNotIn('Toko Uji', version.action_copy_package()['params']['message'])
        ban = self.plan(product, self.site2)
        self.assertIn('Toko Uji', version.action_copy_package()['params']['message'], 'sebagian: disebutkan')
        ban.intent = 'publish'
        self.scheduled(content)
        ban.intent = 'do_not_publish'
        self.assertIn('Toko Uji', content.with_user(self.writer).action_copy_package()['params']['message'])
        self.plan(product, self.site)
        with self.assertRaisesRegex(UserError, 'Alat Terlarang.*Situs Uji'):
            version.action_copy_package()

    def test_overdue_and_held_reaches_the_writer_once(self):
        product = self.make_product('Alat Terlarang')
        content = self.content(product, planned_date='2020-01-01')
        self.approve(content)
        publication = self.scheduled(content)
        mapping = self.plan(product)
        Content = self.env['pi.content']
        Content._cron_check_sources()
        task = self.tasks(publication, 'content.publication.held')
        self.assertEqual((len(task), task.user_ids), (1, self.writer))
        self.assertIn('Alat Terlarang', publication.block_reason)
        task.sudo().state = '1_done'
        Content._cron_check_sources()
        self.assertEqual(self.tasks(publication, 'content.publication.held'), task, 'sebab yang sama tidak diulang')
        mapping.intent_reason = 'Sebab lain'
        Content._cron_check_sources()
        self.assertEqual(len(self.tasks(publication, 'content.publication.held')), 2)
        mapping.intent = 'publish'
        Content._cron_check_sources()
        self.assertTrue(self.tasks(publication, 'content.publication.due'))

    def test_withdrawn_version_can_return_to_the_same_address(self):
        content = self.content(self.make_product())
        _version, publication = self.publish(content)
        publication.with_user(self.writer).action_request_unpublish()
        publication.with_user(self.writer).action_confirm_unpublished()
        again = self.scheduled(content)
        again.url = publication.url
        self.assertIs(again.action_publish(), True)
        self.assertEqual((again.state, publication.state), ('published', 'unpublished'))

    def test_restored_content_continues_where_it_was(self):
        content = self.content(self.make_product())
        writer = content.with_user(self.writer)
        self.approve(content)
        writer.action_archive_content()
        writer.action_restore()
        self.assertEqual(content.state, 'approved')
        publication = self.scheduled(content)
        publication.url = 'https://www.contoh-uji.co.id/pulih'
        publication.action_publish()
        publication.action_request_unpublish()
        publication.action_confirm_unpublished()
        writer.action_archive_content()
        writer.action_restore()
        self.assertEqual(content.state, 'unpublished')
        writer.action_new_version()
        writer.action_archive_content()
        writer.action_restore()
        self.assertEqual(content.state, 'drafting')

    def test_everything_scheduled_points_to_a_new_version(self):
        content = self.content(self.make_product())
        self.publish(content)
        with self.assertRaisesRegex(UserError, 'Buat Versi Baru'):
            content.with_user(self.writer).action_schedule()


@tagged('post_install', '-at_install', 'clickerp_pi_content')
class TestUnverifiedNumbers(ControlCommon):
    """Angka teknis yang belum terverifikasi: diperingatkan, atau ditahan bila situsnya diatur begitu."""

    def setUp(self):
        super().setUp()
        self.product = self.make_air_product('Anemometer Angka')
        self.speed = self.spec(self.product, self.attr_speed, value_min=0.4, value_max=30, accuracy='±0,03 m/s')

    def ready(self, body='<p>Mengukur 0,4 sampai 30 m/s.</p>', **vals):
        content = self.content(self.product, **vals)
        self.approve(content, body=body)
        return content, self.scheduled(content)

    def test_warning_is_visible_but_never_blocks_by_default(self):
        self.assertEqual(self.site.unverified_policy, 'warn')
        content, publication = self.ready()
        for record in (content, content.current_version_id, publication):
            for part in ('Anemometer Angka', self.attr_speed.name, '30'):
                self.assertIn(part, record.publish_warning)
        self.assertIs(publication.action_publish(), True, 'tidak ada klik tambahan')
        self.assertEqual(publication.state, 'published')
        self.assertIn('Anemometer Angka', str(publication.message_ids.mapped('body')), 'peringatannya ikut tercatat')

    def test_only_numbers_that_appear_are_mentioned(self):
        content, publication = self.ready(body='<p>Dipakai di saluran udara.</p>')
        self.assertFalse(content.publish_warning)
        self.assertFalse(publication.publish_warning)
        sources = self.env['pi.content.sources']
        for body, hit in (('Rentang 0.4 m/s', True), ('akurasi ±0,03', True), ('hingga 30,0 m/s', True), ('model 300', False), ('tahun 2030', False)):
            version = self.env['pi.content.version'].new({'body': f'<p>{body}</p>', 'content_id': content.id})
            self.assertEqual(bool(sources.unverified(version)), hit, body)

    def test_verified_number_is_silent(self):
        self.speed.with_user(self.tech).action_verify()
        content, _publication = self.ready()
        self.assertFalse(content.publish_warning)

    def test_text_fact_counts_too(self):
        self.spec(self.product, self.attr_ip, value_enum='IP65')
        content, _publication = self.ready(body='<p>Tahan air IP65.</p>')
        self.assertIn('IP65', content.publish_warning)

    def test_site_that_holds_refuses_until_verified(self):
        self.site.with_user(self.editor).unverified_policy = 'block'
        content, publication = self.ready()
        self.assertIn('menahan', publication.publish_warning)
        for method in ('action_publish', 'action_copy_package'):
            with self.assertRaisesRegex(UserError, 'Anemometer Angka.*30'):
                getattr(publication, method)()
        with self.assertRaisesRegex(UserError, 'Anemometer Angka'):
            content.with_user(self.writer).action_copy_package()
        self.speed.with_user(self.tech).action_verify()
        self.assertIs(publication.action_publish(), True)

    def test_each_site_has_its_own_policy(self):
        self.site2.with_user(self.editor).unverified_policy = 'block'
        content, publications = self.ready(website_ids=[(6, 0, (self.site | self.site2).ids)])
        free = publications.filtered(lambda p: p.website_id == self.site)
        self.assertTrue(content.with_user(self.writer).action_copy_package(), 'masih ada situs yang boleh')
        self.assertIs(free.action_publish(), True)
        with self.assertRaises(UserError):
            (publications - free).action_publish()

    def test_live_page_is_never_held(self):
        content, publication = self.ready()
        publication.action_publish()
        self.site.with_user(self.editor).unverified_policy = 'block'
        self.env['pi.content']._cron_check_sources()
        self.process_events()
        self.assertEqual((content.state, publication.state), ('published', 'published'))
        self.assertTrue(publication.publish_warning)


@tagged('post_install', '-at_install', 'clickerp_pi_content')
class TestApprovalScope(ControlCommon):
    """Persetujuan mengikat website tujuan, kata kunci, dan versi berkas asetnya."""

    def test_new_site_or_keywords_need_a_new_version(self):
        content = self.content(self.make_product(), keywords='anemometer')
        self.approve(content)
        writer = content.with_user(self.writer)
        with self.assertRaisesRegex(UserError, 'Toko Uji'):
            writer.website_ids = [(4, self.site2.id)]
        with self.assertRaisesRegex(UserError, 'Buat Versi Baru'):
            writer.keywords = 'kata lain'
        writer.write({'keywords': 'anemometer', 'website_ids': [(6, 0, self.site.ids)]})
        writer.action_new_version()
        writer.write({'keywords': 'kata lain', 'website_ids': [(4, self.site2.id)]})
        self.approve(content, body='<p>Isi baru.</p>')
        self.assertEqual(len(self.scheduled(content)), 2)

    def test_also_locked_while_in_review(self):
        content = self.content(self.make_product())
        writer = content.with_user(self.writer)
        writer.action_start()
        content.current_version_id.with_user(self.writer).write({'body': '<p>x</p>'})
        writer.action_submit()
        with self.assertRaises(UserError):
            writer.website_ids = [(4, self.site2.id)]
        with self.assertRaises(UserError):
            writer.keywords = 'lain'

    def test_removing_a_site_is_free_and_can_be_undone(self):
        content = self.content(self.make_product(), website_ids=[(6, 0, (self.site | self.site2).ids)])
        self.approve(content)
        publications = self.scheduled(content)
        writer = content.with_user(self.writer)
        writer.website_ids = [(3, self.site2.id)]
        removed = publications.filtered(lambda p: p.website_id == self.site2)
        with self.assertRaisesRegex(UserError, 'Toko Uji'):
            removed.action_publish()
        self.assertIs((publications - removed).action_publish(), True)
        writer.website_ids = [(4, self.site2.id)]
        self.assertIs(removed.action_publish(), True, 'situs itu memang sudah disetujui')

    def test_publication_cannot_go_to_an_unapproved_site(self):
        version = self.approve(self.content(self.make_product()))
        with self.assertRaisesRegex(UserError, 'Toko Uji'):
            self.env['pi.publication'].with_user(self.writer).create({'content_version_id': version.id, 'website_id': self.site2.id})

    def test_version_approved_before_this_rule_stays_valid(self):
        content = self.content(self.make_product())
        version = self.approve(content)
        old = version._fingerprint()
        internal(version.sudo()).write({'content_hash': old, 'approved_scope_json': False})
        publication = self.scheduled(content)
        self.assertTrue(publication.action_copy_package())
        self.assertIs(publication.action_publish(), True)
        self.assertEqual(publication.content_hash, old)
        self.env['pi.content']._cron_check_sources()
        self.assertEqual(content.state, 'published')
        self.env.cr.execute("UPDATE pi_content_version SET title = 'diganti diam-diam' WHERE id = %s", [version.id])
        version.invalidate_recordset(['title'])
        with self.assertRaisesRegex(UserError, 'berbeda dari yang disetujui'):
            version.with_user(self.writer).action_copy_package()

    def test_old_approval_without_a_site_may_choose_once(self):
        content = self.content(self.make_product(), website_ids=False)
        version = self.approve(content)
        writer = content.with_user(self.writer)
        with self.assertRaises(UserError):
            writer.website_ids = [(4, self.site.id)]
        internal(version.sudo()).write({'content_hash': version._fingerprint(), 'approved_scope_json': json.dumps(
            {**json.loads(version.approved_scope_json), 'baseline': True})})
        with self.assertRaisesRegex(UserError, 'Pilih'):
            writer.action_schedule()
        writer.website_ids = [(4, self.site.id)]
        with self.assertRaises(UserError):
            writer.website_ids = [(4, self.site2.id)]
        self.assertIs(self.scheduled(content).action_publish(), True)

    def _replace(self, asset, content=b'%PDF-ganti'):
        asset.with_user(self.designer).write({'datas': base64.b64encode(content).decode()})
        asset.with_user(self.designer).action_pi_submit_asset()
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        self.assertEqual(asset.pi_creative_state, 'approved')

    def test_replaced_asset_cannot_go_live_with_an_old_approval(self):
        product = self.make_product()
        asset = self.approved_asset(product)
        content = self.content(product, asset_ids=[(6, 0, asset.ids)])
        self.approve(content)
        publication = self.scheduled(content)
        self._replace(asset)
        action = publication.action_publish()
        self.assertEqual(action['params']['type'], 'danger')
        self.assertIn(asset.name, action['params']['message'])
        self.assertEqual((publication.state, content.state), ('scheduled', 'update_needed'))

    def test_replaced_asset_marks_the_live_page(self):
        product = self.make_product()
        asset = self.approved_asset(product)
        content = self.content(product, asset_ids=[(6, 0, asset.ids)])
        _version, publication = self.publish(content)
        self.process_events()
        self.assertEqual(content.state, 'published', 'persetujuan asetnya sendiri tidak dianggap penggantian')
        self._replace(asset)
        self.process_events()
        self.assertEqual((content.state, publication.state), ('update_needed', 'stale'))
        content.with_user(self.writer).action_new_version()
        self.approve(content, body='<p>Isi baru.</p>')
        self.assertIs(self.scheduled(content).action_publish(), True)

    def test_asset_replaced_during_review_is_noticed_by_the_approver(self):
        product = self.make_product()
        asset = self.approved_asset(product)
        content = self.content(product, asset_ids=[(6, 0, asset.ids)])
        content.with_user(self.writer).action_start()
        version = content.current_version_id
        version.with_user(self.writer).write({'body': '<p>x</p>'})
        version.with_user(self.writer).action_submit()
        self._replace(asset)
        with self.assertRaisesRegex(UserError, 'sudah diganti'):
            version.approval_request_id.with_user(self.editor).action_approve()

    def test_link_asset_with_new_address_counts_as_replaced(self):
        product = self.make_product()
        asset = self.approved_asset(product, type='url', url='https://video.example.com/a', datas=False, name='Video')
        content = self.content(product, asset_ids=[(6, 0, asset.ids)])
        self.approve(content)
        publication = self.scheduled(content)
        asset.with_user(self.designer).url = 'https://video.example.com/b'
        asset.with_user(self.designer).action_pi_submit_asset()
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        self.assertEqual(publication.action_publish()['params']['type'], 'danger')
