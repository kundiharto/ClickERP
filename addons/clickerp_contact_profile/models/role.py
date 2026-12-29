from odoo import fields, models


class ContactRole(models.Model):
    _name = 'clickerp.contact.role'
    _description = 'Peran Kontak'
    _order = 'sequence, id'

    name = fields.Char('Peran', required=True)
    note = fields.Char('Penjelasan', help='Bantu sales memilih peran yang tepat.')
    sequence = fields.Integer('Urutan', default=10, help='Bila hanya satu orang yang bisa dipilih, peran teratas didahulukan.')
    color = fields.Integer('Warna')
    active = fields.Boolean('Aktif', default=True)

    _name_unique = models.UniqueIndex('(lower(name))', 'Peran dengan nama ini sudah ada.')
