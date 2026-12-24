"""Penawaran yang sedang terkirim disimpan sebagai versi pertamanya. Versi sebelum pembaruan ini tidak dapat dipulihkan."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['sale.order'].search([('state', '=', 'sent')])._quote_store_version(sent_at=False, sent_by=False)
