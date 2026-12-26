from odoo import api, fields, models


class HrPayslipRun(models.Model):
    _inherit = 'hr.payslip.run'

    email_summary = fields.Char('Email Slip', compute='_compute_email_summary')
    can_send_slips = fields.Boolean(compute='_compute_email_summary')

    @api.depends('slip_ids.email_status', 'slip_ids.state')
    def _compute_email_summary(self):
        for run in self:
            slips = run.slip_ids.filtered(lambda s: s.state in ('validated', 'paid') and not s.refund_of_id)
            count = lambda status: len(slips.filtered(lambda s: s.email_status == status))
            parts = [(count('sent'), self.env._('%s terkirim')), (count('queued'), self.env._('%s dalam antrean')), (count('failed'), self.env._('%s gagal')), (count('no'), self.env._('%s belum dikirim'))]
            run.can_send_slips = bool(count('no') or count('failed'))
            run.email_summary = ', '.join(text % number for number, text in parts if number) if slips else False

    def action_send_slips(self):
        """Yang sudah terkirim tidak dikirim lagi; mengirim ulang satu slip dilakukan dari slipnya."""
        return self.slip_ids.filtered(lambda s: s.email_status in ('no', 'failed')).action_send_slip()
