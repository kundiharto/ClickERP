from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Slip bulan ini dan bulan lalu yang sudah divalidasi ikut masuk Rekap Setoran."""
    if version:
        api.Environment(cr, SUPERUSER_ID, {})['hcm.deposit']._backfill()
