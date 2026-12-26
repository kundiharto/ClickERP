from odoo import api, fields, models

from .payslip import REVIEW

ORDER = [key for key, _label in REVIEW]


class HrPayslipRun(models.Model):
    _name = 'hr.payslip.run'
    _inherit = ['hr.payslip.run', 'mail.activity.mixin']

    pay_controlled = fields.Boolean(compute='_compute_pay_controlled')
    review_state = fields.Selection(REVIEW, 'Pemeriksaan', compute='_compute_review', store=True)
    prepared_by_id = fields.Many2one('res.users', 'Disiapkan Oleh', compute='_compute_review', store=True)
    pay_approved_by_id = fields.Many2one('res.users', 'Disetujui Oleh', compute='_compute_review', store=True)
    locked_by_id = fields.Many2one('res.users', 'Dikunci Oleh', compute='_compute_review', store=True)
    reviewer_ids = fields.Many2many('res.users', 'hr_payslip_run_reviewer_rel', string='Pemeriksa', compute='_compute_review', store=True)
    finding_ids = fields.One2many('hcm.payroll.finding', 'payslip_run_id', 'Kejanggalan', readonly=True)
    blocker_count = fields.Integer('Penghalang', compute='_compute_finding_counts')
    question_count = fields.Integer('Perlu Penjelasan', compute='_compute_finding_counts')
    can_approve_pay = fields.Boolean(compute='_compute_can_approve_pay')

    @api.depends('company_id')
    def _compute_pay_controlled(self):
        for run in self:
            run.pay_controlled = bool(run.locked_by_id or run.company_id and self.env['hcm.policy']._for(run.company_id).pay_control)

    @api.depends('slip_ids.review_state', 'slip_ids.state', 'slip_ids.prepared_by_id', 'slip_ids.pay_approved_by_id', 'slip_ids.locked_by_id', 'slip_ids.reviewer_ids')
    def _compute_review(self):
        """Keadaan pay run mengikuti slip yang paling tertinggal."""
        for run in self:
            slips = run.slip_ids.filtered(lambda s: s.state != 'cancel')
            run.review_state = min(slips.mapped('review_state'), key=ORDER.index) if slips else 'draft'
            run.prepared_by_id, run.pay_approved_by_id, run.locked_by_id = slips.prepared_by_id[:1], slips.pay_approved_by_id[:1], slips.locked_by_id[:1]
            run.reviewer_ids = slips.reviewer_ids

    @api.depends('finding_ids.state', 'finding_ids.severity')
    def _compute_finding_counts(self):
        for run in self:
            open_rows = run.finding_ids.filtered(lambda f: f.state == 'open')
            run.blocker_count = len(open_rows.filtered(lambda f: f.severity == 'block'))
            run.question_count = len(open_rows) - run.blocker_count

    @api.depends_context('uid')
    @api.depends('review_state', 'prepared_by_id', 'pay_approved_by_id')
    def _compute_can_approve_pay(self):
        for run in self:
            others = run.prepared_by_id | (run.pay_approved_by_id if run.review_state == 'approved' else run.pay_approved_by_id.browse())
            run.can_approve_pay = run.review_state in ('under_review', 'approved') and self.env.user not in others and self.env['hcm.policy']._can('approve_payroll', run.company_id)

    def action_send_review(self):
        return self.slip_ids.filtered(lambda s: s.state == 'draft').action_send_review()

    def action_withdraw(self):
        return self.slip_ids.action_withdraw()

    def action_approve_pay(self):
        return self.slip_ids.action_approve_pay()

    def action_lock_pay(self):
        return self.slip_ids.action_lock_pay()

    def action_find(self):
        return self.slip_ids.filtered(lambda s: s.state == 'draft').action_find()

    def action_open_findings(self):
        return self.slip_ids.action_open_findings()
