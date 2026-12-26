"""Potret slip pada saat dikunci. Hanya bertambah; isinya dibuktikan dengan sidik jari."""
import hashlib
import json

from odoo import api, fields, models
from odoo.exceptions import UserError


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


class HcmPayrollSnapshot(models.Model):
    _name = 'hcm.payroll.snapshot'
    _description = 'Potret Gaji'
    _order = 'id desc'

    payslip_id = fields.Many2one('hr.payslip', 'Slip Gaji', required=True, readonly=True, ondelete='restrict', index=True)
    employee_id = fields.Many2one('hr.employee', 'Karyawan', related='payslip_id.employee_id', store=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', related='payslip_id.company_id', store=True)
    date = fields.Datetime('Dipotret Pada', required=True, readonly=True, default=fields.Datetime.now)
    user_id = fields.Many2one('res.users', 'Dikunci Oleh', required=True, readonly=True, default=lambda s: s.env.uid)
    data = fields.Json('Isi', required=True, readonly=True)
    data_text = fields.Text('Isi Potret', compute='_compute_data_text')
    checksum = fields.Char('Sidik Jari', required=True, readonly=True)
    is_intact = fields.Boolean('Utuh', compute='_compute_data_text')

    @api.depends('payslip_id', 'date')
    def _compute_display_name(self):
        for shot in self:
            shot.display_name = self.env._('Potret %s', shot.payslip_id.display_name or '')

    @api.depends('data', 'checksum')
    def _compute_data_text(self):
        for shot in self:
            shot.data_text = json.dumps(shot.data, indent=2, ensure_ascii=False)
            shot.is_intact = digest(shot.data) == shot.checksum

    @api.model
    def _take(self, slips):
        rows = []
        for slip in slips.sudo():
            data = json.loads(json.dumps(self._content(slip)))      # bentuk yang sama dengan yang tersimpan di database
            rows.append({'payslip_id': slip.id, 'data': data, 'checksum': digest(data), 'user_id': self.env.uid})
        return self.sudo().create(rows)

    @api.model
    def _content(self, slip):
        """Semua yang menentukan angkanya. Nama dan nilai ditulis langsung, supaya tetap terbaca walau datanya kelak berubah."""
        text, version = fields.Date.to_string, slip.version_id
        rules = {line.salary_rule_id.id: line.salary_rule_id for line in slip.line_ids}
        values = {row['value_id'] for line in slip.line_ids for row in (line.trace or {}).get('parameters', [])}
        return {
            'slip': {'number': slip.number, 'employee': slip.employee_id.name, 'employee_code': slip.employee_id.hcm_code or '', 'from': text(slip.date_from), 'to': text(slip.date_to), 'structure': slip.struct_id.name,
                     'basic': slip.basic_wage, 'gross': slip.gross_wage, 'net': slip.net_wage, 'cost': slip.employer_cost, 'note': slip.basis_note or ''},
            'contract': {'wage': version.wage, 'since': text(version.date_version), 'ptkp': version.l10n_id_ptkp or '', 'tax_method': version.l10n_id_tax_method or ''},
            'lines': [{'code': l.code, 'name': l.name, 'quantity': l.quantity, 'rate': l.rate, 'amount': l.amount, 'total': l.total, 'manual': l.manual, 'trace': l.trace or {}} for l in slip.line_ids],
            'formulas': [{'code': r.code, 'type': r.amount_select, 'condition': r.condition_python if r.condition_select == 'python' else r.condition_select,
                          'formula': r.amount_python_compute if r.amount_select == 'code' else r.amount_fix if r.amount_select == 'fix' else r.amount_percentage_base or ''} for r in rules.values()],
            'tariffs': [{'code': v.rule_parameter_id.code, 'name': v.rule_parameter_id.name, 'value': v.parameter_value, 'since': text(v.date_from), 'version': v.version, 'source': v.source_reference or '',
                         'verified_by': v.verified_by_id.name or '', 'verified_at': fields.Datetime.to_string(v.verified_at) or ''} for v in self.env['hr.rule.parameter.value'].sudo().browse(sorted(values))],
            'inputs': [{'code': i.salary_rule_id.code, 'amount': i.amount, 'note': i.description or ''} for i in slip.input_line_ids],
            'worked_days': [{'name': w.work_entry_type_id.name, 'days': w.number_of_days, 'hours': w.number_of_hours, 'amount': w.amount} for w in slip.worked_days_line_ids],
            'attendance': [{'date': text(d.date), 'late_minutes': d.late_minutes, 'late': d.late_amount, 'absence': d.absence_amount, 'overtime_hours': d.overtime_hours, 'overtime': d.overtime_amount}
                           for d in slip.policy_day_ids],
            'review': {'prepared_by': slip.prepared_by_id.name or '', 'prepared_at': fields.Datetime.to_string(slip.prepared_at) or '', 'approved_by': slip.pay_approved_by_id.name or '',
                       'approved_at': fields.Datetime.to_string(slip.pay_approved_at) or '', 'locked_by': slip.locked_by_id.name or '', 'locked_at': fields.Datetime.to_string(slip.locked_at) or '',
                       'findings': [{'code': f.code, 'state': f.state, 'evidence': f.evidence, 'reason': f.reason or ''} for f in slip.finding_ids]},
        }

    def write(self, vals):
        raise UserError(self.env._('Potret gaji tidak bisa diubah.'))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Potret gaji tidak bisa dihapus.'))
