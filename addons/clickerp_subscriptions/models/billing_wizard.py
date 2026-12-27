from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_date


class SubscriptionInvoiceWizard(models.TransientModel):
    _name = 'clickerp.subscription.invoice.wizard'
    _description = 'Konfirmasi Tagih Sebelum Waktunya'

    order_id = fields.Many2one('sale.order', 'Kontrak', required=True, readonly=True)
    period_start = fields.Date('Periode Mulai', required=True, readonly=True)
    period_end = fields.Date('Sampai', readonly=True)
    currency_id = fields.Many2one(related='order_id.currency_id')
    amount = fields.Monetary('Jumlah Termasuk Pajak', readonly=True)

    @api.model
    def _ask(self, order):
        start, following, factor, first = order._sub_period()
        wizard = self.create({'order_id': order.id, 'period_start': start, 'period_end': following - timedelta(days=1),
                              'amount': order._sub_period_amount(factor, first)})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Periode Berikutnya Belum Dimulai'), 'res_model': self._name,
                'res_id': wizard.id, 'view_mode': 'form', 'target': 'new'}

    def action_invoice(self):
        self.ensure_one()
        order = self.order_id
        order._sub_check_manual_billing()
        if order.sub_next_invoice_date != self.period_start:
            raise UserError(self.env._('Periode mulai %s sudah ditagih atau jadwalnya berubah. Tutup jendela ini, lalu lihat Faktur Langganan.', format_date(self.env, self.period_start)))
        # sudo: sama dengan Tagih Sekarang, isi faktur selalu dari kontrak
        order.sudo()._sub_create_invoice()
        return {'type': 'ir.actions.act_window_close'}


class SubscriptionResumeWizard(models.TransientModel):
    _name = 'clickerp.subscription.resume.wizard'
    _description = 'Lanjutkan Langganan Setelah Jeda'

    order_id = fields.Many2one('sale.order', 'Kontrak', required=True, readonly=True)
    mode = fields.Selection([('skip', 'Mulai menagih dari tanggal baru'), ('all', 'Tagih juga masa jeda')], 'Penagihan', default='skip', required=True)
    start_date = fields.Date('Mulai Ditagih', default=fields.Date.context_today)
    pause_date = fields.Date(related='order_id.sub_pause_date')
    missed_from = fields.Date('Belum Ditagih Sejak', readonly=True)
    missed_count = fields.Integer('Jumlah Periode', readonly=True)
    currency_id = fields.Many2one(related='order_id.currency_id')
    missed_amount = fields.Monetary('Nilai Termasuk Pajak', readonly=True)

    @api.model
    def _ask(self, order):
        periods = order._sub_unbilled_periods(fields.Date.context_today(order))
        wizard = self.create({'order_id': order.id, 'missed_from': order.sub_next_invoice_date, 'missed_count': len(periods), 'missed_amount': sum(p[2] for p in periods)})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Lanjutkan Langganan'), 'res_model': self._name,
                'res_id': wizard.id, 'view_mode': 'form', 'target': 'new'}

    def action_resume(self):
        self.ensure_one()
        order = self.order_id
        order.check_access('write')
        if order.sub_state != 'paused':
            raise UserError(self.env._('Langganan tidak sedang dijeda.'))
        if self.mode == 'all':
            order._sub_resume()
            order.message_post(body=self.env._('Dilanjutkan. Masa jeda sejak %(d)s ikut ditagih: %(n)s periode.', d=format_date(self.env, self.missed_from), n=self.missed_count))
        else:
            if not self.start_date or self.start_date < fields.Date.context_today(self):
                raise UserError(self.env._('Isi Mulai Ditagih dengan hari ini atau sesudahnya. Untuk menagih masa jeda, pilih "Tagih juga masa jeda".'))
            order._sub_resume(self.start_date)
            order.message_post(body=self.env._('Dilanjutkan. Penagihan mulai %(s)s. Masa sejak %(d)s sampai sebelum tanggal itu tidak ditagih.', s=format_date(self.env, self.start_date), d=format_date(self.env, self.missed_from)))
        return {'type': 'ir.actions.act_window_close'}
