import json
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.clickerp_pi_core.models.util import internal

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """Persetujuan kini juga mengikat website, kata kunci, dan versi berkas aset. Untuk versi yang sudah disetujui, keadaan hari ini
    dijadikan patokannya. Sidik isinya tidak disentuh, jadi semuanya tetap sah."""
    cr.execute('ALTER TABLE pi_publication DROP CONSTRAINT IF EXISTS pi_publication_unique_url')      # diganti indeks yang tidak menghitung yang Ditarik
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    approved = env['pi.content.version'].search([('state', '=', 'approved'), ('approved_scope_json', '=', False)])
    for rec in approved:
        scope = json.loads(rec._current_scope())
        published = rec.content_id.publication_ids.filtered(lambda p: p.state != 'unpublished').website_id
        scope.update(baseline=True, websites=sorted({*scope['websites'], *published.ids}))
        internal(rec).write({'approved_scope_json': json.dumps(scope, sort_keys=True)})
    # Konten yang dulu dipulihkan dari arsip tertinggal di "Ditulis" walau versi terakhirnya sudah disetujui.
    stuck = env['pi.content'].search([('state', '=', 'drafting')]).filtered(lambda c: c.current_version_id.state == 'approved')
    for content in stuck:
        content._set_state(content._settled_state())
    _logger.info('Konten: %s versi disetujui diberi patokan, %s konten dipulihkan ke statusnya.', len(approved), len(stuck))
