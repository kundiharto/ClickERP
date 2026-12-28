from odoo import fields, models
from odoo.exceptions import UserError


class VatClose(models.TransientModel):
    _name = 'clickerp.tax.vat.close'
    _description = 'Tutup Masa PPN yang Masih Bermasalah'

    period_id = fields.Many2one('clickerp.tax.vat.period', 'Masa PPN', required=True, readonly=True, ondelete='cascade')
    issue_count = fields.Integer('Faktur Bermasalah', compute='_compute_issue_summary')
    line_issue_count = fields.Integer(related='period_id.issue_count')
    fp_open_count = fields.Integer(related='period_id.fp_open_count')
    issue_summary = fields.Text('Masalahnya', compute='_compute_issue_summary')
    reason = fields.Char('Alasan')

    def _compute_issue_summary(self):
        for wizard in self:
            wizard.issue_summary = wizard.period_id._issue_summary()
            wizard.issue_count = wizard.period_id.issue_count + wizard.period_id.fp_open_count

    def action_confirm(self):
        self.ensure_one()
        reason = (self.reason or '').strip()
        if not reason:
            raise UserError(self.env._('Isi alasan masanya tetap ditutup.'))
        self.period_id.close_reason = reason
        self.period_id.action_close()
        return {'type': 'ir.actions.act_window_close'}

    def action_view_issues(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Faktur bermasalah di %s', self.period_id.name),
                'res_model': 'clickerp.tax.vat.line', 'view_mode': 'list',
                'domain': [('period_id', '=', self.period_id.id), ('issue', '!=', False)]}

    def action_view_fp_open(self):
        self.ensure_one()
        return {**self.env['ir.actions.actions']._for_xml_id('clickerp_l10n_id_tax.action_tax_fp_change'), 'domain': self.period_id._fp_open_domain(), 'context': {}}
