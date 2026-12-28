from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_MODELS
from odoo.addons.clickerp_pi_core.models.util import internal

from .common import ContentCommon


@tagged('post_install', '-at_install', 'clickerp_pi_content')
class TestContent(ContentCommon):

    def test_full_flow_from_idea_to_published(self):
        product = self.make_product()
        content = self.content(product)
        self.assertEqual((content.state, content.name[:3]), ('idea', 'KN/'))
        content.with_user(self.writer).planned_date = fields.Date.today()
        content.with_user(self.writer).action_plan()
        version, publication = self.publish(content)
        self.assertEqual((content.state, version.state, publication.state), ('published', 'approved', 'published'))
        self.assertTrue(publication.published_at)
        self.assertEqual(publication.content_hash, version.content_hash)
        self.assertIn('cara-kerja-anemometer', publication.seo_snapshot_json)
        self.assertEqual(self.env['pi.product.website'].search([('product_tmpl_id', '=', product.id)]).website_id, self.site)
        self.assertTrue(self.env['pi.decision'].search([('decision_type', '=', 'content_approval'), ('subject_id', '=', content.id)]))

    def test_outline_uses_only_verified_specs_and_facts_panel(self):
        product = self.make_air_product()
        spec = self.spec(product, self.attr_ip, value_enum='IP65')
        content = self.content(product)
        self.assertIn('IP65', content.product_facts)
        self.assertIn('belum diverifikasi', content.product_facts)
        spec.with_user(self.tech).action_verify()
        content.with_user(self.writer).action_start()
        self.assertIn('IP65', content.current_version_id.body)

    def test_author_cannot_approve_and_force_approve_is_refused(self):
        content = self.content(self.make_product(), user=self.editor)
        content.with_user(self.editor).action_start()
        version = content.current_version_id
        version.with_user(self.editor).write({'body': '<p>x</p>'})
        version.with_user(self.editor).action_submit()
        request = version.approval_request_id
        self.assertNotIn(self.editor, request.approver_ids.user_id)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            request.with_user(self.env.ref('base.user_admin')).action_force_approve()
        self.env.invalidate_all()
        self.assertEqual(version.state, 'in_review')

    def test_rejection_returns_to_drafting_and_cancel_unlocks(self):
        content = self.content(self.make_product())
        content.with_user(self.writer).action_start()
        version = content.current_version_id
        version.with_user(self.writer).write({'body': '<p>x</p>'})
        version.with_user(self.writer).action_submit()
        version.approval_request_id.with_user(self.editor).action_refuse('Belum lengkap')
        self.assertEqual((content.state, version.state), ('drafting', 'rejected'))
        version.with_user(self.writer).write({'body': '<p>diperbaiki</p>'})
        content.with_user(self.writer).action_submit()
        version.approval_request_id.sudo().action_cancel()
        self.assertEqual((content.state, version.state), ('drafting', 'draft'))

    def test_approved_version_is_immutable_and_states_protected(self):
        content = self.content(self.make_product())
        version = self.approve(content)
        with self.assertRaises(UserError):
            version.with_user(self.writer).write({'body': '<p>diam-diam</p>'})
        with self.assertRaises(UserError):
            version.with_user(self.writer).unlink()
        with self.assertRaises(UserError):
            content.with_user(self.writer).write({'product_ids': [(5, 0, 0)]})
        for record, vals in ((content, {'state': 'published'}), (version, {'state': 'draft'})):
            with self.assertRaises(AccessError):
                record.with_user(self.writer).write(vals)

    def test_price_in_text_requires_embedded_offer_version(self):
        product = self.make_product()
        content = self.content(product)
        content.with_user(self.writer).action_start()
        version = content.current_version_id
        version.with_user(self.writer).write({'body': '<p>Harga Rp 1.500.000</p>'})
        with self.assertRaises(UserError):
            version.with_user(self.writer).action_submit()
        offer = self.priced(product)
        version.with_user(self.writer).write({'offer_version_ids': [(6, 0, offer.ids)]})
        version.with_user(self.writer).action_submit()
        self.assertEqual(content.commercial_dependency, 'price')

    def test_unapproved_product_cannot_be_submitted(self):
        content = self.content(self.candidate())
        content.with_user(self.writer).action_start()
        content.current_version_id.with_user(self.writer).write({'body': '<p>x</p>'})
        with self.assertRaises(UserError):
            content.with_user(self.writer).action_submit()

    def test_only_approved_version_can_be_scheduled(self):
        content = self.content(self.make_product())
        content.with_user(self.writer).action_start()
        with self.assertRaises(UserError):
            self.env['pi.publication'].with_user(self.writer).create(
                {'content_version_id': content.current_version_id.id, 'website_id': self.site.id})

    def _scheduled(self, content):
        content.with_user(self.writer).action_schedule()
        publication = content.publication_ids.filtered(lambda p: p.state == 'scheduled')
        publication.with_user(self.writer).url = 'https://www.contoh-uji.co.id/a'
        return publication

    def _assert_refused(self, content, publication):
        action = publication.with_user(self.writer).action_publish()
        self.assertEqual(action['params']['type'], 'danger')
        self.assertEqual((publication.state, content.state), ('scheduled', 'update_needed'))
        self.assertTrue(publication.block_reason)

    def test_publish_refused_when_spec_changed(self):
        product = self.make_air_product()
        content = self.content(product)
        self.approve(content)
        publication = self._scheduled(content)
        self.spec(product, self.attr_ip, value_enum='IP65')
        self._assert_refused(content, publication)     # tanpa menunggu antrean peristiwa

    def test_publish_refused_when_offer_replaced_or_product_blocked(self):
        product = self.make_product()
        offer = self.priced(product)
        content = self.content(product)
        self.approve(content, offers=offer)
        publication = self._scheduled(content)
        self.priced(product, price=1800.0)
        self._assert_refused(content, publication)
        other = self.make_product('Blokir', pi_model='B1')
        content2 = self.content(other, title='Lain')
        self.approve(content2)
        publication2 = self._scheduled(content2)
        other.sudo().write({'pi_blocked': True, 'pi_block_reason': 'recall'})
        self._assert_refused(content2, publication2)

    def test_publish_refused_when_asset_retired(self):
        product = self.make_product()
        asset = self.make_asset(product)
        asset.with_user(self.designer).action_pi_submit_asset()
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        content = self.content(product, asset_ids=[(6, 0, asset.ids)])
        self.approve(content)
        publication = self._scheduled(content)
        asset.with_user(self.manager).action_pi_retire()
        self._assert_refused(content, publication)

    def test_spec_change_after_publish_marks_update_needed_then_republish(self):
        product = self.make_air_product()
        content = self.content(product)
        version, publication = self.publish(content)
        self.spec(product, self.attr_ip, value_enum='IP65')
        self.process_events()
        self.assertEqual((content.state, publication.state, publication.stale), ('update_needed', 'stale', True))
        self.assertEqual(len(self.tasks(content, 'content.update_needed')), 1)
        self.assertTrue(self.env['pi.spec.impact'].search([('res_model', '=', 'pi.content'), ('res_id', '=', content.id), ('state', '=', 'open')]))
        with self.assertRaises(UserError):
            publication.with_user(self.writer).action_publish_latest()
        content.with_user(self.writer).action_new_version()
        new = content.current_version_id
        self.assertEqual((new.version_no, content.state), (2, 'drafting'))
        self.approve(content, body='<p>Isi baru.</p>')
        self.assertEqual(version.state, 'superseded')
        self.assertFalse(self.env['pi.spec.impact'].search([('res_model', '=', 'pi.content'), ('res_id', '=', content.id), ('state', '=', 'open')]))
        publication.with_user(self.writer).action_publish_latest()
        replacement = content.publication_ids.filtered(lambda p: p.state == 'scheduled')
        self.assertEqual(replacement.url, publication.url)
        replacement.with_user(self.writer).action_publish()
        self.assertEqual((replacement.state, publication.state, content.state), ('published', 'unpublished', 'published'))

    def test_offer_superseded_marks_stale_and_withdrawn_requests_unpublish(self):
        product = self.make_product()
        offer = self.priced(product)
        content = self.content(product)
        _version, publication = self.publish(content, offers=offer)
        newer = self.priced(product, price=1900.0)
        self.process_events()
        self.assertEqual((content.state, publication.state), ('update_needed', 'stale'))
        second = self.content(product, title='Promo')
        _v2, pub2 = self.publish(second, url='https://www.contoh-uji.co.id/promo', offers=newer)
        newer.with_user(self.pricer).action_withdraw()
        self.process_events()
        self.assertEqual((second.state, pub2.state), ('update_needed', 'unpublish_requested'))
        self.assertEqual(len(self.tasks(pub2, 'content.publication.unpublish')), 1)
        pub2.with_user(self.writer).action_confirm_unpublished()
        self.assertEqual(pub2.state, 'unpublished')

    def test_daily_sweep_finds_stale_content_without_events_and_reminds_due(self):
        product = self.make_product()
        content = self.content(product)
        _version, publication = self.publish(content)
        product.sudo().write({'pi_blocked': True, 'pi_block_reason': 'recall'})
        self.env['pi.content']._cron_check_sources()
        self.assertEqual((content.state, publication.state), ('update_needed', 'stale'))
        later = self.content(self.make_product('Jadwal', pi_model='J1'), title='Terjadwal',
                             planned_date=fields.Date.today() - timedelta(days=1))
        self.approve(later)
        later.with_user(self.writer).action_schedule()
        self.env['pi.content']._cron_check_sources()
        self.env['pi.content']._cron_check_sources()
        self.assertEqual(len(self.tasks(later.publication_ids, 'content.publication.due')), 1)

    def test_broken_publication_and_recovery_keeps_stale_flag(self):
        content = self.content(self.make_product())
        _version, publication = self.publish(content)
        self.responses[publication.url] = (410, None)
        publication.with_user(self.writer).action_recheck()
        self.assertEqual(publication.state, 'broken')
        self.process_events()
        self.assertEqual(len(self.tasks(publication, 'content.link.broken')), 1)
        self.responses[publication.url] = (200, None)
        publication.with_user(self.writer).action_recheck()
        self.assertEqual(publication.state, 'published')
        internal(publication.sudo()).write({'stale': True, 'state': 'broken'})
        publication.with_user(self.writer).action_recheck()
        self.assertEqual(publication.state, 'stale')

    def test_scheduled_publication_follows_the_newest_approved_version(self):
        content = self.content(self.make_product())
        self.approve(content)
        publication = self._scheduled(content)
        with self.assertRaises(UserError):
            self.env['pi.content.version'].with_user(self.writer).create({'content_id': content.id})
        content.with_user(self.writer).action_new_version()
        with self.assertRaises(UserError):
            publication.with_user(self.writer).action_publish()      # sedang ditulis ulang
        self.approve(content, body='<p>Versi dua.</p>')
        with self.assertRaises(UserError):
            publication.with_user(self.writer).action_publish()      # versi lama
        content.with_user(self.writer).action_schedule()
        self.assertEqual(content.publication_ids, publication)
        self.assertEqual(publication.content_version_id.version_no, 2)
        publication.with_user(self.writer).action_publish()
        self.assertEqual((publication.state, content.state), ('published', 'published'))

    def test_publication_rules_and_archive(self):
        content = self.content(self.make_product())
        _version, publication = self.publish(content)
        with self.assertRaises(AccessError):
            publication.with_user(self.writer).write({'state': 'unpublished'})
        with self.assertRaises(UserError):
            publication.with_user(self.writer).unlink()
        with self.assertRaises(UserError):
            content.with_user(self.writer).action_archive_content()
        publication.with_user(self.writer).action_request_unpublish()
        publication.with_user(self.writer).action_confirm_unpublished()
        self.assertEqual(content.state, 'unpublished')
        content.with_user(self.writer).action_archive_content()
        self.assertEqual(content.state, 'archived')

    def test_security_roles_company_and_ai(self):
        content = self.content(self.make_product())
        with self.assertRaises(AccessError):
            self.env['pi.content'].with_user(self.sales).create({'title': 'x'})
        with self.assertRaises(AccessError):
            content.with_user(self.sales).action_start()
        outsider = self.env['res.users'].create({'name': 'Luar', 'login': 'pk_outsider', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        for model in ('pi.content', 'pi.website', 'pi.publication'):
            with self.assertRaises(AccessError):
                self.env[model].with_user(outsider).search([])
        other = self.env['res.company'].create({'name': 'PT Lain Konten'})
        content.sudo().company_id = other
        self.env.invalidate_all()
        self.assertFalse(self.env['pi.content'].with_user(self.writer).search([('id', '=', content.id)]))
        for model in ('pi.website', 'pi.content', 'pi.content.version', 'pi.publication', 'pi.product.website'):
            self.assertIn(model, WRITE_DENIED_MODELS)
