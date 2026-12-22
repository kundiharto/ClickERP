"""Penangan peristiwa Studio Kreatif (idempoten; dijalankan outbox pi_core).

- `pi.spec.changed`        → aset & katalog berisi produk itu ditandai kedaluwarsa (tercatat di `pi.spec.impact`).
- `pi.offer.version.expired|superseded|withdrawn` → aset ber-harga dan katalog ber-harga yang menyematkan versi itu dipensiunkan otomatis."""
from odoo import models

from odoo.addons.clickerp_pi_core.models.events import on_event
from odoo.addons.clickerp_pi_core.models.util import internal


class CreativeEvents(models.AbstractModel):
    _name = 'pi.creative.events'
    _description = 'Penangan Peristiwa Studio Kreatif'

    # ------------------------------------------------------------------ spesifikasi berubah
    @on_event('pi.spec.changed')
    def _spec_changed(self, event, payload):
        product = self.env['product.template'].sudo().browse(event.res_id).exists()
        if not product:
            return
        revision = payload.get('revision') or product.pi_spec_revision
        reason = payload.get('reason') or ''
        Impact = self.env['pi.spec.impact']
        assets = self.env['clickerp.documents.document'].sudo().search([
            ('pi_product_ids', 'in', product.id), ('pi_creative_state', '!=', 'retired'), ('pi_asset_type_id.spec_sensitive', '=', True),
            ('create_date', '<=', event.occurred_at)])
        for asset in assets:
            latest = asset.version_ids.sorted('id')[-1:]
            if latest and latest.create_date > event.occurred_at:
                continue    # versi file diunggah sesudah revisi: sudah memakai spesifikasi terbaru
            flagged = Impact._flag_record(product, revision, reason, asset, asset.name)
            if not flagged:
                continue
            internal(asset).write({'pi_spec_stale': True, 'pi_spec_stale_revision': revision})
            asset.message_post(body=self.env._('Spesifikasi %(p)s direvisi (revisi %(r)s). Periksa apakah isi aset masih benar; bila ya klik "Tandai Sudah Diperiksa", bila tidak unggah versi baru.',
                                               p=product.display_name, r=revision))
            owner = asset.owner_id if asset.owner_id and not asset.owner_id.share else asset.pi_request_id.assignee_id
            self.env['pi.creative.tasks'].create_for('creative.asset.spec_stale', asset, owner=owner, key=str(revision), product=product)
        catalogs = self.env['pi.catalog'].sudo().search([('line_ids.product_tmpl_id', '=', product.id), ('line_ids.included', '=', True),
                                                         ('state', 'in', ('compiled', 'released')), ('compiled_at', '<=', event.occurred_at)])
        for catalog in catalogs:
            if not Impact._flag_record(product, revision, reason, catalog, catalog.display_name):
                continue
            internal(catalog).write({'spec_stale': True})
            catalog.message_post(body=self.env._('Spesifikasi %(p)s direvisi (revisi %(r)s). Susun ulang katalog dan periksa isi berkasnya.',
                                                 p=product.display_name, r=revision))
            self.env['pi.creative.tasks'].create_for('creative.catalog.spec_stale', catalog, owner=catalog.create_uid, key=str(revision), product=product)

    # ------------------------------------------------------------------ versi penawaran berakhir
    def _retire_for_version(self, event, label):
        version = self.env['pi.offer.version'].sudo().browse(event.res_id).exists()
        if not version:
            return
        reason = self.env._('Versi penawaran %(v)s %(l)s', v=version.display_name, l=label)
        assets = self.env['clickerp.documents.document'].sudo().search([('pi_offer_version_ids', 'in', version.id), ('pi_creative_state', '!=', 'retired')])
        assets._creative_retire(reason)
        self.env['pi.catalog'].sudo().search([('line_ids.offer_version_id', '=', version.id), ('line_ids.included', '=', True),
                                              ('state', 'in', ('compiled', 'released'))])._retire(reason)
        for request in self.env['pi.creative.request'].sudo().search([('offer_version_ids', 'in', version.id), ('state', 'in', ('in_production', 'review', 'revision', 'approved'))]):
            request.message_post(body=self.env._('Perhatian: %s. Materi yang memuat harga lama tidak boleh dirilis; sematkan versi terbaru.', reason))

    @on_event('pi.offer.version.expired')
    def _version_expired(self, event, payload):
        self._retire_for_version(event, self.env._('berakhir'))

    @on_event('pi.offer.version.superseded')
    def _version_superseded(self, event, payload):
        self._retire_for_version(event, self.env._('digantikan versi baru'))

    @on_event('pi.offer.version.withdrawn')
    def _version_withdrawn(self, event, payload):
        self._retire_for_version(event, self.env._('ditarik'))
