"""Penangan peristiwa Dossier (idempoten; dijalankan outbox pi_core)."""
from odoo import models

from odoo.addons.clickerp_pi_core.models.events import on_event


class DossierEvents(models.AbstractModel):
    _name = 'pi.dossier.events'
    _description = 'Penangan Peristiwa Dossier'

    @on_event('pi.spec.changed')
    def _spec_changed(self, event, payload):
        """Spesifikasi berubah: tandai penawaran pelanggan terbuka yang memuat produk. Konten/aset (Fase 5–6) menandai diri lewat peristiwa ini."""
        product = self.env['product.template'].sudo().browse(event.res_id).exists()
        if product:
            self.env['pi.spec.impact']._flag_open_documents(product, payload.get('revision') or product.pi_spec_revision,
                                                           payload.get('reason') or '', event.occurred_at)

    @on_event('pi.validity.expired')
    def _document_validity_expired(self, event, payload):
        """Dokumen/sertifikat berakhir: skor dossier turun, jadi segarkan."""
        validity = self.env['pi.validity'].sudo().browse(event.res_id).exists()
        if validity and validity.target_model == 'clickerp.documents.document':
            validity.product_tmpl_id._pi_dossier_refresh()
