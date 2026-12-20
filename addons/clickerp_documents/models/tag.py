from odoo import fields, models


class DocumentTag(models.Model):
    _name = 'clickerp.documents.tag'
    _description = 'Label Dokumen'
    _order = 'name'

    name = fields.Char('Label', required=True, translate=True)
    color = fields.Integer('Warna')
    tooltip = fields.Char('Tooltip')

    _unique_name = models.Constraint('unique(name)', 'Nama label harus unik.')
