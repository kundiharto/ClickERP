"""Penangan peristiwa Konten (idempoten; dijalankan outbox pi_core)."""
from odoo import models

from odoo.addons.clickerp_pi_core.models.events import on_event
from odoo.addons.clickerp_pi_core.models.util import internal

FOLLOWING = ('approved', 'scheduled', 'published', 'update_needed', 'unpublished')


class ContentEvents(models.AbstractModel):
    _name = 'pi.content.events'
    _description = 'Penangan Peristiwa Konten'

    def _contents(self, domain):
        return self.env['pi.content'].sudo().search(domain + [('state', 'in', FOLLOWING + ('drafting', 'review'))])

    @on_event('pi.spec.changed')
    def _spec_changed(self, event, payload):
        product = self.env['product.template'].sudo().browse(event.res_id).exists()
        if not product:
            return
        sources = self.env['pi.content.sources']
        revision = payload.get('revision') or product.pi_spec_revision
        for content in self._contents([('product_ids', 'in', product.id)]):
            version = content.approved_version_id
            if content.state in ('drafting', 'review'):
                if content.publication_ids.filtered(lambda p: p.state == 'published') and version and sources.problems(version):
                    content._mark_update_needed(sources.problems(version))
                continue
            if not version:
                continue
            problems = sources.problems(version)
            if not problems:
                continue    # versi sudah memakai spesifikasi terbaru
            self.env['pi.spec.impact']._flag_record(product, revision, payload.get('reason') or '', content, content.display_name)
            content._mark_update_needed(problems)

    def _offer_version_ended(self, event, label, unpublish):
        offer_version = self.env['pi.offer.version'].sudo().browse(event.res_id).exists()
        if not offer_version:
            return
        reason = self.env._('Versi penawaran %(v)s %(l)s', v=offer_version.display_name, l=label)
        versions = self.env['pi.content.version'].sudo().search([('offer_version_ids', 'in', offer_version.id),
                                                                  ('state', 'in', ('approved', 'superseded'))])
        for content in versions.content_id:
            live = content.publication_ids.filtered(lambda p: p.state in ('published', 'stale', 'broken', 'scheduled')
                                                    and offer_version in p.content_version_id.offer_version_ids)
            if content.approved_version_id in versions:
                content._mark_update_needed([reason], publication_state='unpublish_requested' if unpublish else 'stale')
            elif live:
                live.filtered(lambda p: p.state != 'scheduled')._mark_stale(reason, unpublish=unpublish)
                live.filtered(lambda p: p.state == 'scheduled')._set_block(reason)

    @on_event('pi.offer.version.expired')
    def _offer_expired(self, event, payload):
        self._offer_version_ended(event, self.env._('sudah berakhir'), True)

    @on_event('pi.offer.version.withdrawn')
    def _offer_withdrawn(self, event, payload):
        self._offer_version_ended(event, self.env._('ditarik'), True)

    @on_event('pi.offer.version.superseded')
    def _offer_superseded(self, event, payload):
        self._offer_version_ended(event, self.env._('digantikan versi baru'), False)

    @on_event('pi.asset.retired')
    def _asset_retired(self, event, payload):
        asset = self.env['clickerp.documents.document'].sudo().browse(event.res_id).exists()
        if asset:
            self._contents([('asset_ids', 'in', asset.id)])._mark_update_needed([self.env._('Aset "%s" dipensiunkan.', asset.name)])

    @on_event('pi.asset.approved')
    def _asset_approved(self, event, payload):
        """Aset diganti lalu disetujui ulang: konten yang memakai berkas lamanya harus dilihat lagi."""
        asset = self.env['clickerp.documents.document'].sudo().browse(event.res_id).exists()
        sources = self.env['pi.content.sources']
        for content in self._contents([('asset_ids', 'in', asset.ids)]) if asset else ():
            rewriting = content.state in ('drafting', 'review')
            version = content.approved_version_id
            if not version or (rewriting and not content.publication_ids.filtered(lambda p: p.state == 'published')):
                continue
            problems = sources.problems(version)
            if problems:
                content._mark_update_needed(problems)

    @on_event('pi.product.state.changed')
    def _product_state(self, event, payload):
        product = self.env['product.template'].sudo().browse(event.res_id).exists()
        if product and payload.get('to') in ('discontinued', 'archived'):
            self._contents([('product_ids', 'in', product.id)])._mark_update_needed(
                [self.env._('Produk %s dihentikan/diarsipkan. Tinjau dan tarik bila perlu.', product.name)])

    @on_event('pi.publication.broken')
    def _publication_broken(self, event, payload):
        record = self.env[event.res_model].sudo().browse(event.res_id).exists()
        if not record:
            return
        still = record.state == 'broken' if event.res_model == 'pi.publication' else record.broken
        if still:
            self.env['pi.creative.tasks'].create_for('content.link.broken', record, owner=record.website_id.owner_id)
