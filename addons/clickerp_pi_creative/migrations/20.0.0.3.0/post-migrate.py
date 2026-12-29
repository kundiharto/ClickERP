import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """Versi yang pernah disetujui ditandai sebagai bukti. Aset lama tanpa produk dilengkapi dari permintaannya hanya bila pasti;
    sisanya terlihat lewat saringan "Produk belum dipilih" di Pustaka Aset. Statusnya tidak berubah."""
    cr.execute("""UPDATE clickerp_documents_version v SET pi_approved = TRUE
                   WHERE EXISTS (SELECT 1 FROM clickerp_documents_document d WHERE d.pi_approved_version_id = v.id)
                      OR v.id IN (SELECT (evidence_json::json->>'version')::int FROM pi_decision
                                   WHERE decision_type = 'creative_approval' AND subject_model = 'clickerp.documents.document' AND outcome = 'approved'
                                     AND evidence_json LIKE '{%"version": %' AND evidence_json::json->>'version' ~ '^[0-9]+$')""")
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    empty = env['clickerp.documents.document'].search([('pi_request_id', '!=', False), ('pi_product_ids', '=', False)])
    filled = empty._pi_fill_products()
    _logger.info('Aset tanpa produk: %s diisi dari permintaannya, %s dibiarkan kosong untuk dipilih orang.', len(filled), len(empty - filled))
