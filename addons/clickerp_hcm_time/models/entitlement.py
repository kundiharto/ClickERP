from datetime import date

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

from odoo.addons.clickerp_guide.navigation import guide_error

from ..lib.holidays import end_of_month


class HrLeaveAllocation(models.Model):
    _inherit = 'hr.leave.allocation'

    hcm_year = fields.Integer('Hak Cuti Tahun', readonly=True, copy=False, aggregator=None)
    hcm_kind = fields.Selection([('annual', 'Hak Setahun'), ('carry', 'Sisa Tahun Lalu')], 'Asal Hak Cuti', readonly=True, copy=False)

    _hcm_once = models.UniqueIndex("(employee_id, hcm_year, hcm_kind) WHERE hcm_kind IS NOT NULL AND state != 'refuse'", 'Hak cuti tahun ini sudah diberikan kepada karyawan ini.')


class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    def _joined(self, employee):
        return employee.sudo().hcm_join_date

    def _annual_for(self, employee, year, today):
        """(hari, mulai) hak cuti setahun, atau None bila belum berhak pada `today`."""
        self.ensure_one()
        joined = self._joined(employee)
        if not joined or not self.annual_days:
            return None
        entitled = joined + relativedelta(months=self.annual_after_months)
        if entitled.year > year or entitled > today:
            return None
        start = max(entitled, date(year, 1, 1))
        days = self.annual_days
        if self.annual_prorate and entitled.year == year:
            days = round(days * (13 - entitled.month) / 12 * 2) / 2      # dibulatkan ke setengah hari
        return (days, start) if days else None

    def _carry_for(self, employee, year):
        """Sisa hak tahun lalu yang boleh dibawa. Sisa dari tahun sebelumnya lagi tidak ikut terbawa."""
        self.ensure_one()
        if not self.carry_days:
            return 0.0
        Allocation, last = self.env['hr.leave.allocation'].sudo(), year - 1
        old = Allocation.search([('employee_id', '=', employee.id), ('hcm_year', '=', last), ('state', '=', 'validate'), ('work_entry_type_id', '=', self.annual_type_id.id)])
        annual = sum(old.filtered(lambda a: a.hcm_kind == 'annual').mapped('number_of_days'))
        taken = sum(self.env['hr.leave'].sudo().search([
            ('employee_id', '=', employee.id), ('state', '=', 'validate'), ('work_entry_type_id', '=', self.annual_type_id.id),
            ('request_date_from', '>=', date(last, 1, 1)), ('request_date_from', '<=', date(last, 12, 31))]).mapped('number_of_days'))
        left = min(annual, sum(old.mapped('number_of_days')) - taken)
        return max(0.0, min(self.carry_days, left))

    def _give_annual(self, year=None):
        """Beri hak cuti yang belum diberikan. Boleh diulang: satu karyawan hanya mendapat satu hak per tahun."""
        self.ensure_one()
        policy, today = self.sudo(), self.env['hcm.reminder']._today(self.company_id)
        year, kind = year or today.year, policy.annual_type_id
        if not kind:
            raise guide_error(self.env, self.env._('Jenis cuti tahunannya belum dipilih. Pilih di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM.'),
                              'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'))
        Allocation, end = self.env['hr.leave.allocation'].sudo().with_company(policy.company_id).with_context(tracking_disable=True, mail_activity_automation_skip=True), date(year, 12, 31)
        given = {(a.employee_id.id, a.hcm_kind) for a in Allocation.search([('hcm_year', '=', year), ('hcm_kind', '!=', False), ('employee_id.company_id', '=', policy.company_id.id)])}
        rows = []
        for employee in self.env['hr.employee'].sudo().search([('company_id', '=', policy.company_id.id)]):
            annual = policy._annual_for(employee, year, today)
            if annual and (employee.id, 'annual') not in given:
                days, start = annual
                rows.append({'name': self.env._('Hak cuti %s', year), 'employee_id': employee.id, 'number_of_days': days, 'date_from': start, 'date_to': end, 'hcm_kind': 'annual'})
            carried = policy._carry_for(employee, year) if (employee.id, 'carry') not in given else 0
            if carried:
                rows.append({'name': self.env._('Sisa cuti %s', year - 1), 'employee_id': employee.id, 'number_of_days': carried, 'date_from': date(year, 1, 1),
                             'date_to': end_of_month(year, int(policy.carry_month)), 'hcm_kind': 'carry'})
        new = Allocation.create([dict(row, work_entry_type_id=kind.id, hcm_year=year, state='confirm') for row in rows])
        new.filtered(lambda a: a.state != 'validate')._action_validate()
        return new

    def action_give_annual(self):
        self.check_access('write')
        new = self._give_annual()
        people = len(new.employee_id)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success' if new else 'info', 'title': self.env._('Hak cuti diperiksa'),
            'message': self.env._('%s karyawan mendapat hak cuti tahun ini.', people) if new else self.env._('Semua yang berhak sudah mendapatnya. Karyawan tanpa tanggal mulai kontrak dilewati.')}}

    @api.model
    def _cron_annual(self):
        for policy in self.sudo().search([('annual_auto', '=', True), ('annual_type_id', '!=', False)]):
            policy._give_annual()
