from odoo import api, models


class HcmPayrollFinding(models.Model):
    _inherit = 'hcm.payroll.finding'

    @api.model
    def _scan(self, slip):
        rows, _ = super()._scan(slip), self.env._
        if slip.refund_of_id:
            return rows
        loose = slip.input_line_ids.filtered(lambda i: i.salary_rule_id.code == 'COMMISSION' and i.amount and not i.attachment_id.hcm_statement_id)
        if loose and self.env['hcm.commission.plan'].search_count([('company_id', '=', slip.company_id.id)], limit=1):
            rows.append({'code': 'commission_loose', 'severity': 'warn', 'evidence': _('Komisinya diisi langsung, bukan dari periode yang terkunci.'), 'impact': _('Bisa terbayar dua kali saat periodenya dikunci.'),
                         'advice': _('Catat sebagai penyesuaian di Komisi, atau jelaskan sebabnya.'), 'source': _('Input slip gaji'), 'res_model': slip._name, 'res_id': slip.id})
        waiting = self.env['hcm.commission.statement'].search([('employee_id', '=', slip.employee_id.id), ('period_state', '!=', 'locked'), ('period_id.pay_date', '<=', slip.date_to), ('payable', '>', 0)], limit=1)
        if waiting:
            rows.append({'code': 'commission_open', 'severity': 'warn', 'evidence': _('%s belum dikunci.', waiting.period_id.display_name), 'impact': _('Komisinya belum ikut di slip ini.'),
                         'advice': _('Kunci dulu komisinya, lalu hitung ulang slipnya.'), 'source': _('Komisi'), 'res_model': 'hcm.commission.period', 'res_id': waiting.period_id.id})
        return rows
