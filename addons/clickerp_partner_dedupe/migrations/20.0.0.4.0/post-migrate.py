import logging

from odoo import SUPERUSER_ID, api
from odoo.tools.sql import column_exists

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """NITKU yang sudah diketik pindah ke identitas TKU, tempat yang dibaca e-Faktur. Kolom lamanya dibiarkan."""
    if not column_exists(cr, 'res_partner', 'nitku_code'):
        return
    cr.execute("SELECT id, regexp_replace(nitku_code, '[^0-9]', '', 'g') FROM res_partner WHERE nitku_code <> ''")
    env = api.Environment(cr, SUPERUSER_ID, {'skip_dedupe_check': True, 'tracking_disable': True})
    for partner_id, number in cr.fetchall():
        partner = env['res.partner'].browse(partner_id)
        if partner._get_additional_identifier('ID_TKU'):
            continue
        if len(number) == 22:
            partner._set_additional_identifier('ID_TKU', number[-6:])
        else:
            _logger.warning('NITKU kontak #%s tidak 22 digit, jadi tidak dipindahkan. Isi ulang di kontaknya.', partner_id)
