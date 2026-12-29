"""Syarat khusus di halaman Persetujuan yang sudah ada, supaya penyetuju memutuskan semuanya dari satu tempat."""
from odoo import api, fields, models
from odoo.exceptions import UserError

MODEL = 'clickerp.sale.exception'


class Decision(models.Model):
    _inherit = 'pi.decision'

    decision_type = fields.Selection(selection_add=[('commercial_exception', 'Syarat Khusus Penawaran')], ondelete={'commercial_exception': 'cascade'})


class ApprovalRequest(models.Model):
    _inherit = 'clickerp.approval.request'

    exception_id = fields.Many2one(MODEL, 'Pengajuan Syarat Khusus', compute='_compute_exception_id', compute_sudo=True, search='_search_exception_id')
    exception_currency_id = fields.Many2one(related='exception_id.currency_id', string='Mata Uang Syarat')
    exception_partner_id = fields.Many2one(related='exception_id.partner_id', string='Pelanggan Syarat')
    exception_summary = fields.Text(related='exception_id.summary', string='Yang Diminta Syarat')
    exception_reason_note = fields.Text(related='exception_id.reason_note', string='Alasan Pemohon Syarat')
    exception_amount_total = fields.Monetary(related='exception_id.amount_total', string='Total Penawaran Syarat', currency_field='exception_currency_id')
    # Diubah penyetuju sebelum menyetujui; haknya diperiksa di pengajuannya
    exception_term_name = fields.Char(related='exception_id.term_name', string='Termin yang Diminta')
    exception_dp_percent = fields.Float(related='exception_id.dp_percent', string='DP yang Diminta')
    exception_ok_term_id = fields.Many2one(related='exception_id.ok_term_id', string='Termin Disetujui', readonly=False)
    exception_ok_dp_percent = fields.Float(related='exception_id.ok_dp_percent', string='DP Disetujui', readonly=False)
    exception_ok_amount = fields.Monetary(related='exception_id.ok_amount', string='Berlaku Sampai Nilai', currency_field='exception_currency_id', readonly=False)
    exception_line_ids = fields.One2many(related='exception_id.line_ids', string='Di Bawah Minimum Syarat', readonly=False)
    exception_decision_note = fields.Text('Catatan Keputusan Syarat', compute='_compute_exception_decision_note', inverse='_inverse_exception_decision_note')

    @api.depends('res_model', 'res_id')
    def _compute_exception_id(self):
        for rec in self:
            rec.exception_id = rec.res_id if rec.res_model == MODEL else False

    @api.model
    def _search_exception_id(self, operator, value):
        return [('res_model', '=', MODEL), ('res_id', operator, value)]

    @api.depends('exception_id.decision_note')
    def _compute_exception_decision_note(self):
        for rec in self:
            rec.exception_decision_note = rec.exception_id.sudo().decision_note

    def _inverse_exception_decision_note(self):
        for rec in self.filtered('exception_id'):
            rec.exception_id.decision_note = rec.exception_decision_note   # hak penyetuju diperiksa di model pengajuan

    def _exceptions(self):
        return self.env[MODEL].sudo().browse(self.filtered(lambda r: r.res_model == MODEL).mapped('res_id')).exists()

    def action_cancel(self):
        exceptions = self._exceptions()
        if exceptions.filtered(lambda e: e.state != 'pending'):
            raise UserError(self.env._('Keputusan ini tidak dapat dibatalkan dari sini. Ubah penawarannya, atau ajukan lagi.'))
        result = super().action_cancel()
        for exception in exceptions:
            exception._on_cancelled(exception.approval_request_id)
        return result

    def action_withdraw(self):
        if self._exceptions().filtered(lambda e: e.state != 'pending'):
            raise UserError(self.env._('Keputusan sudah tercatat. Penjualan perlu mengajukan ulang untuk keputusan baru.'))
        return super().action_withdraw()

    def action_draft(self):
        if self._exceptions():
            raise UserError(self.env._('Ajukan ulang dari penawaran; permintaan lama tidak dapat dibuka lagi.'))
        return super().action_draft()
