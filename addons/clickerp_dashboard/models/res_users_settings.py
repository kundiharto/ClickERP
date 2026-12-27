from odoo import fields, models


class ResUsersSettings(models.Model):
    _inherit = 'res.users.settings'

    dashboard_cards = fields.Json('Susunan Kartu Ringkasan', help='Urutan dan kartu tersembunyi per sudut pandang, milik pengguna ini saja.')
