from datetime import timedelta

from odoo import fields, models


class HrPayrollWarning(models.Model):
    _name = 'hr.payroll.warning'
    _description = 'Peringatan Dashboard Payroll'
    _order = 'sequence, id'

    name = fields.Char('Nama', required=True, translate=True)
    description = fields.Text('Deskripsi', translate=True)
    color_class = fields.Selection(
        [('warning', 'Peringatan'), ('danger', 'Bahaya'), ('info', 'Info')], string='Kelas Warna', default='warning', required=True)
    check_key = fields.Selection(
        [('no_contract', 'Karyawan tanpa kontrak berjalan'),
         ('no_bank', 'Rekening bank belum diisi'),
         ('duplicate', 'Slip gaji ganda'),
         ('no_structure', 'Karyawan tanpa kategori gaji'),
         ('left_unpaid', 'Karyawan keluar belum punya slip'),
         ('leave_modified', 'Slip gaji perlu dikoreksi')],
        string='Pemeriksaan', required=True)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    count = fields.Integer('Jumlah', compute='_compute_count')

    def _get_records(self):
        self.ensure_one()
        Emp = self.env['hr.employee'].sudo()
        Slip = self.env['hr.payslip']
        today = fields.Date.context_today(self)
        if self.check_key == 'no_contract':
            emps = Emp.search([('company_id', 'in', self.env.companies.ids)])
            return emps.filtered(lambda e: not e._get_versions_with_contract_overlap_with_period(today, today)), 'hr.employee'
        if self.check_key == 'no_bank':
            emps = Emp.search([('company_id', 'in', self.env.companies.ids)])
            return emps.filtered(lambda e: e._get_versions_with_contract_overlap_with_period(today, today)
                                 and not e.primary_bank_account_id), 'hr.employee'
        if self.check_key == 'no_structure':
            emps = Emp.search([('company_id', 'in', self.env.companies.ids)])
            return emps.filtered(lambda e: (v := e._get_versions_with_contract_overlap_with_period(today, today))
                                 and not v[-1].structure_type_id), 'hr.employee'
        if self.check_key == 'left_unpaid':
            # Yang keluar sejak awal bulan lalu, ditambah arsip yang tanggal keluarnya tidak diketahui.
            since = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
            emps = Emp.with_context(active_test=False).search([
                ('company_id', 'in', self.env.companies.ids), ('contract_date_start', '!=', False),
                '|', '&', '&', ('active', '=', False), ('departure_id', '=', False), '|', ('contract_date_end', '=', False), ('contract_date_end', '>', today),
                '&', ('contract_date_end', '>=', since), ('contract_date_end', '<=', today)])
            return emps.filtered(lambda e: not e.contract_date_end or e.contract_date_end > today or not e._has_payslip(e.contract_date_end, e.contract_date_end)), 'hr.employee'
        if self.check_key == 'duplicate':
            slips = Slip.search([('state', '!=', 'cancel'), ('refund_of_id', '=', False)])
            dup = Slip
            for emp, group in slips._not_reversed().filtered(lambda s: not s.payslip_run_id.extra_reason).grouped('employee_id').items():
                for s in group:
                    if group.filtered(lambda o: o != s and o.date_from <= s.date_to and o.date_to >= s.date_from and o._pays_same(s.struct_id)):
                        dup |= s
            return dup, 'hr.payslip'
        return Slip.search([('leave_modified', '=', True)]), 'hr.payslip'

    def _compute_count(self):
        for w in self:
            w.count = len(w._get_records()[0])

    def action_open(self):
        self.ensure_one()
        recs, model = self._get_records()
        return {'type': 'ir.actions.act_window', 'name': self.name, 'res_model': model, 'view_mode': 'list,form',
                'domain': [('id', 'in', recs.ids)], 'context': {'active_test': False}}
