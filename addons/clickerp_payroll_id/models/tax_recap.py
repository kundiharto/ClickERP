import io
from collections import defaultdict
from datetime import date

import xlsxwriter

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.addons.clickerp_smartfill.lib.identifiers import digits

BONUS_CODES = ('BONUS', 'THR')
MONTHS = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember']


class HrPayrollTaxRecap(models.Model):
    """Angka PPh 21 setahun per karyawan, untuk disalin ke bukti potong di Coretax. Ini bukan formulir resminya."""
    _name = 'hr.payroll.tax.recap'
    _description = 'Rekap Pajak Tahunan'
    _order = 'year desc, id desc'
    _rec_name = 'year'

    year = fields.Integer('Tahun Pajak', required=True, default=lambda s: s._default_year())
    company_id = fields.Many2one('res.company', string='Perusahaan', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    computed_on = fields.Datetime('Dihitung Pada', readonly=True)
    line_ids = fields.One2many('hr.payroll.tax.recap.line', 'recap_id', string='Karyawan', readonly=False)
    gross_total = fields.Monetary('Total Bruto', compute='_compute_totals')
    withheld_total = fields.Monetary('Total PPh 21 Dipotong', compute='_compute_totals')
    problem_count = fields.Integer('Perlu Diperiksa', compute='_compute_totals')

    _unique_year = models.Constraint('unique(company_id, year)', 'Rekap untuk tahun ini sudah ada. Buka yang itu, lalu klik Hitung Ulang.')
    _year_range = models.Constraint('CHECK(year BETWEEN 2024 AND 2100)', 'Tahun pajaknya mulai 2024, sejak tarif efektif bulanan berlaku.')

    def _default_year(self):
        """Januari sampai Maret biasanya menyiapkan bukti potong tahun lalu."""
        today = fields.Date.context_today(self)
        return today.year - 1 if today.month <= 3 else today.year

    @api.depends('line_ids.gross', 'line_ids.withheld', 'line_ids.problem')
    def _compute_totals(self):
        for recap in self:
            recap.gross_total = sum(recap.line_ids.mapped('gross'))
            recap.withheld_total = sum(recap.line_ids.mapped('withheld'))
            recap.problem_count = len(recap.line_ids.filtered('problem'))

    @api.depends('year')
    def _compute_display_name(self):
        for recap in self:
            recap.display_name = self.env._('Rekap Pajak %s', recap.year)

    @api.model_create_multi
    def create(self, vals_list):
        recaps = super().create(vals_list)
        recaps.action_compute()
        return recaps

    def action_compute(self):
        for recap in self:
            first, last = date(recap.year, 1, 1), date(recap.year, 12, 31)
            slips = self.env['hr.payslip'].sudo().search([
                ('company_id', '=', recap.company_id.id), ('state', 'in', ('validated', 'paid')), ('date_to', '>=', first), ('date_to', '<=', last)], order='date_to, id')
            annualized = set(recap.line_ids.filtered('annualized').employee_id.ids)
            rows = []
            for employee, group in sorted(slips.grouped('employee_id').items(), key=lambda item: item[0].name or ''):
                totals = defaultdict(float)
                for line in group.line_ids:
                    totals[line.code] += line.total
                    if line.category_id.code == 'ALW':
                        totals['bonus' if line.code in BONUS_CODES else 'allowance'] += line.total
                if not totals['BRUTO_PAJAK'] and not totals['PPH21']:
                    continue
                last_slip = group.filtered(lambda s: not s.refund_of_id)[-1:] or group[-1]
                version = last_slip.version_id
                end = version.contract_date_end
                rows.append({
                    'employee_id': employee.id, 'version_id': version.id, 'annualized': employee.id in annualized,
                    'month_from': min(group.mapped('date_from')).month if min(group.mapped('date_from')).year == recap.year else 1, 'month_to': last_slip.date_to.month,
                    'salary': totals['BASIC'], 'allowance': totals['allowance'], 'bonus': totals['bonus'],
                    'premium': totals['BRUTO_PAJAK'] - totals['BASIC'] - totals['allowance'] - totals['bonus'],
                    'gross': totals['BRUTO_PAJAK'], 'pension': totals['IURAN_PENSIUN'], 'withheld': -totals['PPH21'],
                    'is_final': last_slip.date_to.month == 12 or bool(end and end <= last_slip.date_to)})
            recap.write({'line_ids': [Command.clear(), *(Command.create(row) for row in rows)], 'computed_on': fields.Datetime.now()})
        return True

    def action_export(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError(self.env._('Belum ada slip gaji tervalidasi untuk tahun %s, jadi belum ada yang bisa diunduh.', self.year))
        columns = [
            ('Nama', 'employee_name'), ('NIK/NPWP', 'tax_number'), ('Jabatan', 'job_name'), ('Status PTKP', 'ptkp_status'), ('Dari Bulan', 'month_from'), ('Sampai Bulan', 'month_to'),
            ('Gaji Pokok', 'salary'), ('Tunjangan dan Lembur', 'allowance'), ('Bonus dan THR', 'bonus'), ('Premi Dibayar Perusahaan', 'premium'), ('Penghasilan Bruto', 'gross'),
            ('Biaya Jabatan', 'occupational_cost'), ('Iuran Pensiun dan JHT', 'pension'), ('Penghasilan Neto', 'net'), ('Disetahunkan', 'annualized'), ('PTKP', 'ptkp'),
            ('Penghasilan Kena Pajak', 'taxable'), ('PPh 21 Terutang', 'tax_due'), ('PPh 21 Dipotong di Slip', 'withheld'), ('Selisih', 'difference'), ('Perlu Diperiksa', 'problem')]
        out = io.BytesIO()
        book = xlsxwriter.Workbook(out, {'in_memory': True})
        sheet = book.add_worksheet(f'PPh 21 {self.year}')
        bold, money = book.add_format({'bold': True, 'bg_color': '#E8EEF4', 'border': 1, 'text_wrap': True}), book.add_format({'num_format': '#,##0'})
        for c, (title, name) in enumerate(columns):
            sheet.write(0, c, title, bold)
            sheet.set_column(c, c, 28 if name in ('employee_name', 'problem') else 18)
        for r, line in enumerate(self.line_ids, start=1):
            for c, (title, name) in enumerate(columns):
                value = line[name]
                if name in ('month_from', 'month_to'):
                    sheet.write_string(r, c, MONTHS[value - 1])
                elif isinstance(value, bool):
                    sheet.write_string(r, c, 'Ya' if value and name == 'annualized' else '')
                elif isinstance(value, (int, float)):
                    sheet.write_number(r, c, value, money)
                else:       # NIK tetap teks, supaya angkanya tidak dibulatkan Excel dan isian tidak dibaca sebagai rumus
                    sheet.write_string(r, c, value or '')
        sheet.freeze_panes(1, 1)
        book.close()
        attachment = self.env['ir.attachment'].create({
            'name': f'Rekap PPh 21 {self.year}.xlsx', 'raw': out.getvalue(), 'res_model': self._name, 'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'})
        return {'type': 'ir.actions.act_url', 'url': f'/web/content/{attachment.id}?download=true', 'target': 'self'}


class HrPayrollTaxRecapLine(models.Model):
    _name = 'hr.payroll.tax.recap.line'
    _description = 'Rekap Pajak per Karyawan'
    _order = 'recap_id, id'

    recap_id = fields.Many2one('hr.payroll.tax.recap', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='recap_id.company_id', store=True)
    currency_id = fields.Many2one(related='recap_id.currency_id')
    employee_id = fields.Many2one('hr.employee', string='Karyawan', required=True, readonly=True)
    employee_name = fields.Char(related='employee_id.name')
    version_id = fields.Many2one('hr.version', readonly=True)
    job_name = fields.Char('Jabatan', compute='_compute_identity', compute_sudo=True)
    tax_number = fields.Char('NIK/NPWP', compute='_compute_identity', compute_sudo=True)
    ptkp_status = fields.Char('Status PTKP', compute='_compute_identity', compute_sudo=True)
    month_from = fields.Integer('Dari Bulan', readonly=True)
    month_to = fields.Integer('Sampai Bulan', readonly=True)
    is_final = fields.Boolean(readonly=True)
    salary = fields.Monetary('Gaji Pokok', readonly=True)
    allowance = fields.Monetary('Tunjangan dan Lembur', readonly=True)
    bonus = fields.Monetary('Bonus dan THR', readonly=True)
    premium = fields.Monetary('Premi Dibayar Perusahaan', readonly=True, help='JKK, JKM, dan BPJS Kesehatan bagian perusahaan.')
    gross = fields.Monetary('Bruto', readonly=True)
    pension = fields.Monetary('Iuran Pensiun dan JHT', readonly=True)
    withheld = fields.Monetary('Dipotong di Slip', readonly=True)
    annualized = fields.Boolean('Disetahunkan', help='Centang hanya bila orangnya baru menjadi atau berhenti menjadi wajib pajak dalam negeri di tengah tahun, misalnya pekerja asing. '
                                                     'Pindah kerja, baru bekerja, atau berhenti bekerja biasa tidak disetahunkan.')
    occupational_cost = fields.Monetary('Biaya Jabatan', compute='_compute_tax', store=True, compute_sudo=True)
    net = fields.Monetary('Neto', compute='_compute_tax', store=True, compute_sudo=True)
    ptkp = fields.Monetary('PTKP', compute='_compute_tax', store=True, compute_sudo=True)
    taxable = fields.Monetary('Kena Pajak', compute='_compute_tax', store=True, compute_sudo=True)
    tax_due = fields.Monetary('PPh 21 Terutang', compute='_compute_tax', store=True, compute_sudo=True)
    difference = fields.Monetary('Selisih', compute='_compute_tax', store=True, compute_sudo=True, help='Terutang dikurangi yang sudah dipotong di slip. Seharusnya 0 setelah slip Desember divalidasi.')
    problem = fields.Char('Perlu Diperiksa', compute='_compute_problem', compute_sudo=True)

    @api.depends('version_id')
    def _compute_identity(self):
        for line in self:
            version = line.version_id
            line.tax_number = version.l10n_id_npwp or version.identification_id
            line.ptkp_status = version.l10n_id_ptkp or 'TK/0'
            line.job_name = version.job_title or version.job_id.name

    @api.depends('gross', 'pension', 'withheld', 'annualized', 'month_from', 'month_to', 'version_id', 'recap_id.year')
    def _compute_tax(self):
        Parameter = self.env['hr.rule.parameter']
        for line in self:
            end = date(line.recap_id.year, 12, 31)
            value = lambda code: Parameter._get_parameter_from_code(code, end)
            months = max(line.month_to - line.month_from + 1, 1)
            cost = value('id_biaya_jabatan')
            line.occupational_cost = min(max(line.gross, 0.0) * cost['rate'] / 100.0, cost['max_month'] * months)
            line.net = line.gross - line.occupational_cost - line.pension
            line.ptkp = value('id_ptkp')[line.version_id.l10n_id_ptkp or 'TK/0']
            factor = 12.0 / months if line.annualized else 1.0
            line.taxable = int(max(line.net * factor - line.ptkp, 0.0) / 1000) * 1000
            remaining, lower, tax = line.taxable, 0.0, 0.0
            for upper, rate in value('id_pph_pasal17'):
                part = remaining if upper is None else min(remaining, upper - lower)
                tax += part * rate / 100.0
                remaining -= part
                lower = upper or lower
                if remaining <= 0:
                    break
            surcharge = 1.0 if line.version_id.l10n_id_has_npwp else 1.0 + value('id_npwp_surcharge') / 100.0
            line.tax_due = round(tax / factor * surcharge)
            line.difference = line.tax_due - line.withheld

    @api.depends('is_final', 'difference', 'version_id', 'month_from', 'month_to')
    def _compute_problem(self):
        for line in self:
            version, notes = line.version_id, []
            if len(digits(version.l10n_id_npwp or version.identification_id or '')) not in (15, 16):
                notes.append(self.env._('NIK/NPWP belum lengkap'))
            if not line.is_final:
                notes.append(self.env._('belum final, slip terakhirnya belum ada'))
            elif abs(line.difference) > 1:
                notes.append(self.env._('slip memotong terlalu banyak') if line.difference < 0 else self.env._('slip memotong kurang'))
            start = version.contract_date_start
            if start and start.year == line.recap_id.year and start.month > 1:
                notes.append(self.env._('masuk di tengah tahun, minta bukti potong dari tempat kerja sebelumnya'))
            line.problem = '; '.join(notes).capitalize().replace('nik/npwp', 'NIK/NPWP').replace('Nik/npwp', 'NIK/NPWP') or False
