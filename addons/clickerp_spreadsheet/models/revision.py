from odoo import fields, models


class SpreadsheetRevision(models.Model):
    _name = 'clickerp.spreadsheet.revision'
    _description = 'Revisi Spreadsheet (Edit Bersama)'
    _order = 'id'

    document_id = fields.Many2one('clickerp.documents.document', required=True, ondelete='cascade', index=True)
    revision_id = fields.Char('ID Revisi', required=True)
    message = fields.Text('Pesan (JSON)', required=True)
