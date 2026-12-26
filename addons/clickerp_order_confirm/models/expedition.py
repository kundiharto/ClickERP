from odoo import fields, models


class Expedition(models.Model):
    _name = 'clickerp.expedition'
    _description = 'Ekspedisi'
    _order = 'name'

    name = fields.Char('Nama', required=True)
    active = fields.Boolean(default=True)

    _name_unique = models.UniqueIndex('(lower(name))', 'Ekspedisi ini sudah ada.')
