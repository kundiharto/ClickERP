from odoo import fields, models


class ApprovalGate(models.Model):
    _inherit = 'clickerp.approval.gate'

    scope = fields.Selection(selection_add=[('entry', 'Jurnal Manual'), ('credit_note', 'Nota Kredit')], ondelete={'entry': 'cascade', 'credit_note': 'cascade'})
