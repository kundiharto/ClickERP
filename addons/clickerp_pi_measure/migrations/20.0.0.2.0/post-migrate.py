"""Teks merek pada produk yang sudah ada dihubungkan ke Master Merek (DK-29)."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    api.Environment(cr, SUPERUSER_ID, {})['pi.brand']._link_existing_text()
