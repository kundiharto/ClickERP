from datetime import timedelta

from odoo import api, fields, models, Command
from odoo.exceptions import UserError


class HrPayslipRun(models.Model):
    _name = 'hr.payslip.run'
    _description = 'Pay Run'
    _inherit = ['mail.thread']
    _order = 'date_end desc, id desc'

    name = fields.Char('Nama', required=True, tracking=True)
    company_id = fields.Many2one('res.company', string='Perusahaan', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    date_start = fields.Date('Periode Mulai', required=True, default=lambda s: fields.Date.today().replace(day=1))
    date_end = fields.Date('Periode Akhir', required=True,
                           default=lambda s: (fields.Date.today().replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1))
    struct_id = fields.Many2one('hr.payroll.structure', string='Struktur Gaji')
    employee_type_ids = fields.Many2many('hr.employee.type', string='Tipe Karyawan')
    slip_ids = fields.One2many('hr.payslip', 'payslip_run_id', string='Slip Gaji')
    state = fields.Selection(
        [('draft', 'Siap'), ('validated', 'Selesai'), ('paid', 'Dibayar')], string='Status',
        compute='_compute_state', store=True, tracking=True)
    slip_count = fields.Integer('Jumlah Karyawan', compute='_compute_stats', store=True)
    total_cost = fields.Monetary('Total Biaya', compute='_compute_stats', store=True)
    total_net = fields.Monetary('Neto', compute='_compute_stats', store=True)
    warning_count = fields.Integer('Peringatan', compute='_compute_warning_count')
    paid_date = fields.Date('Tanggal Pembayaran', readonly=True)
    extra_reason = fields.Char('Alasan Slip Tambahan', readonly=True, copy=False, tracking=True,
                               help='Pay run ini sengaja membuat slip lagi untuk karyawan yang sudah punya slip pada periode yang sama.')

    @api.depends('slip_ids.state')
    def _compute_state(self):
        for run in self:
            slips = run.slip_ids.filtered(lambda s: s.state != 'cancel')
            if slips and all(s.state == 'paid' for s in slips):
                run.state = 'paid'
            elif slips and all(s.state in ('validated', 'paid') for s in slips):
                run.state = 'validated'
            else:
                run.state = 'draft'

    @api.depends('slip_ids.state', 'slip_ids.employer_cost', 'slip_ids.net_wage', 'slip_ids.warning_text')
    def _compute_stats(self):
        for run in self:
            slips = run.slip_ids.filtered(lambda s: s.state != 'cancel')
            run.slip_count = len(slips)
            run.total_cost = sum(slips.mapped('employer_cost'))
            run.total_net = sum(slips.mapped('net_wage'))

    @api.depends('slip_ids.warning_text', 'slip_ids.state')
    def _compute_warning_count(self):
        for run in self:
            run.warning_count = len(run.slip_ids.filtered(lambda s: s.state != 'cancel' and s.warning_text))

    def _eligible_employees(self):
        """Karyawan dengan kontrak yang mencakup periode, kategori gaji punya struktur ini, dan belum punya slip.
        Yang gajinya sudah dibuat di pay run lain dilewati, kecuali pay run ini memang untuk slip tambahan.
        Yang sudah diarsipkan ikut selama tanggal keluarnya diketahui. Kontrak yang tanpa akhir, atau berakhir sesudah periode ini
        tanpa catatan keluar, tidak menunjukkan hari terakhirnya, jadi hanya muncul di peringatan dashboard."""
        return self._sort_employees()[0]

    def _sort_employees(self):
        """(karyawan yang akan dibuatkan slip, slip lain yang membuat sisanya dilewati)"""
        self.ensure_one()
        employees = self.env['hr.employee'].sudo().with_context(active_test=False).search([('company_id', '=', self.company_id.id)])
        res = self.env['hr.employee']
        taken = self.slip_ids.employee_id
        Slip = self.env['hr.payslip'].sudo()
        existing = Slip._in_period(employees, self.date_start, self.date_end).grouped('employee_id')
        covering, types = Slip, self.employee_type_ids._origin
        for emp in employees - taken:
            versions = emp._get_versions_with_contract_overlap_with_period(self.date_start, self.date_end)
            if not versions:
                continue
            v = versions[-1]
            known = v.contract_date_end and (v.contract_date_end <= self.date_end or v.departure_id)
            if not emp.active and not known:
                continue
            st = v.structure_type_id
            if not st:
                continue
            if self.struct_id:
                if self.struct_id.type_id != st:
                    continue
            elif not st.default_struct_id:
                continue
            if types and v.employee_type_id not in types:
                continue
            if self.struct_id and self.struct_id.employee_type_ids and v.employee_type_id not in self.struct_id.employee_type_ids:
                continue
            struct = self.struct_id or st.default_struct_id
            others = existing.get(emp, Slip).filtered(lambda s: s._pays_same(struct))
            if others and not self.extra_reason:
                covering |= others
                continue
            res |= emp
        return res.with_context(active_test=True), covering.with_env(self.env)

    def action_generate_slips(self):
        for run in self:
            if run.state != 'draft':
                raise UserError(self.env._('Slip gaji hanya bisa ditambah pada pay run berstatus Siap.'))
            employees = run._eligible_employees()
            vals = []
            for emp in employees:
                v = emp._get_versions_with_contract_overlap_with_period(run.date_start, run.date_end)[-1]
                vals.append({
                    'employee_id': emp.id, 'date_from': run.date_start, 'date_to': run.date_end,
                    'payslip_run_id': run.id, 'company_id': run.company_id.id,
                    # Tipe struktur di kontrak tertutup bagi petugas payroll; yang diambil hanya struktur bawaannya.
                    'struct_id': (run.struct_id or v.sudo().structure_type_id.default_struct_id).id,
                    'version_id': v.id,
                })
            slips = self.env['hr.payslip'].create(vals)
            slips._attach_default_inputs()
            slips.action_compute_sheet()
        return True

    def action_recompute(self):
        self.slip_ids.filtered(lambda s: s.state == 'draft').action_compute_sheet()
        return True

    def action_validate(self):
        for run in self:
            slips = run.slip_ids.filtered(lambda s: s.state == 'draft')
            if not slips:
                raise UserError(self.env._('Tidak ada slip gaji berstatus Draf pada pay run ini.'))
            if not self.env.user.has_group('clickerp_payroll.group_payroll_manager') and slips.filtered('warning_text'):
                raise UserError(self.env._(
                    'Hanya Administrator Payroll yang bisa memvalidasi pay run yang masih memiliki peringatan.'))
            slips.action_validate()
        return True

    def action_open_pay_wizard(self):
        return self.slip_ids.filtered(lambda s: s.state == 'validated').action_open_pay_wizard()

    def action_draft(self):
        for run in self:
            if run.state == 'paid':
                raise UserError(self.env._('Tandai belum dibayar terlebih dahulu.'))
            run.slip_ids.filtered(lambda s: s.state == 'validated').action_payslip_draft()
        return True

    def action_mark_unpaid(self):
        self.slip_ids.action_mark_unpaid()
        return True

    def action_open_slips(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': self.name, 'res_model': 'hr.payslip',
            'view_mode': 'list,form', 'domain': [('payslip_run_id', '=', self.id)],
            'context': {'default_payslip_run_id': self.id, 'default_date_from': self.date_start,
                        'default_date_to': self.date_end},
        }

    def action_open_work_times(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Waktu Kerja'), 'res_model': 'hr.payslip.worked.days',
            'view_mode': 'pivot,list', 'domain': [('payslip_run_id', '=', self.id)],
        }

    def action_open_payroll_journal(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Jurnal Payroll'), 'res_model': 'hr.payslip.line',
            'view_mode': 'pivot,list', 'domain': [('payslip_run_id', '=', self.id)],
        }

    def action_add_employees(self):
        return self.action_generate_slips()

    def unlink(self):
        for run in self:
            if run.state != 'draft' or run.slip_ids.filtered(lambda s: s.state != 'draft'):
                raise UserError(self.env._('Pay run yang sudah divalidasi tidak bisa dihapus. Setel ke draf dahulu.'))
        return super().unlink()


class HrPayslipExt(models.Model):
    _inherit = 'hr.payslip'

    def _attach_default_inputs(self):
        for slip in self._as_engine():
            slip.input_line_ids = [Command.create(v) for v in slip._get_input_vals() if not v.get('attachment_id')]
