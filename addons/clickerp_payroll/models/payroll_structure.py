from odoo import api, fields, models


class HrPayrollStructureType(models.Model):
    _inherit = 'hr.payroll.structure.type'

    wage_type = fields.Selection(
        [('monthly', 'Gaji Tetap'), ('hourly', 'Gaji Per Jam')],
        string='Tipe Gaji', default='monthly', required=True)
    default_schedule_pay = fields.Selection(
        [('monthly', 'Bulanan'), ('bi-weekly', '2 Mingguan'), ('weekly', 'Mingguan')],
        string='Pembayaran Terjadwal', default='monthly', required=True)
    default_struct_id = fields.Many2one(
        'hr.payroll.structure', string='Struktur Bawaan', domain="[('type_id', '=', id)]")
    struct_ids = fields.One2many('hr.payroll.structure', 'type_id', string='Struktur Gaji')
    default_work_entry_type_id = fields.Many2one(
        'hr.work.entry.type', string='Tipe Waktu',
        default=lambda self: self.env.ref('hr_work_entry.generic_work_entry_type_attendance', raise_if_not_found=False),
        help='Tipe waktu untuk jam kerja reguler.')


class HrPayrollStructure(models.Model):
    _name = 'hr.payroll.structure'
    _description = 'Struktur Gaji'
    _order = 'sequence, id'

    name = fields.Char('Nama', required=True)
    sequence = fields.Integer(default=10)
    type_id = fields.Many2one('hr.payroll.structure.type', string='Tipe', required=True)
    country_id = fields.Many2one('res.country', string='Negara', related='type_id.country_id', store=True)
    employee_type_ids = fields.Many2many(
        'hr.employee.type', string='Tipe Karyawan',
        help='Kosongkan agar berlaku untuk semua tipe karyawan.')
    use_worked_day_lines = fields.Boolean(
        'Gunakan Baris Hari Kerja', default=True,
        help='Hitung dan tampilkan waktu kerja pada slip gaji. Matikan untuk struktur yang tidak bergantung '
             'pada waktu kerja, misalnya bonus.')
    ytd = fields.Boolean('Hitung Year to Date', help='Tambahkan kolom akumulasi sejak awal tahun.')
    payslip_name = fields.Char('Nama Slip Gaji', translate=True,
                               help='Kosong: memakai "Slip Gaji".')
    hide_basic_on_pdf = fields.Boolean('Sembunyikan Gaji Pokok di PDF')
    schedule_pay = fields.Selection(related='type_id.default_schedule_pay', string='Pembayaran Terjadwal', readonly=True)
    journal_id = fields.Many2one(
        'account.journal', string='Jurnal Gaji', domain="[('type', '=', 'general')]",
        company_dependent=True)
    rule_ids = fields.One2many('hr.salary.rule', 'struct_id', string='Aturan Gaji', copy=True)
    active = fields.Boolean(default=True)

    def action_view_rules(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': self.env._('Aturan Gaji'),
            'res_model': 'hr.salary.rule', 'view_mode': 'list,form',
            'domain': [('struct_id', '=', self.id)], 'context': {'default_struct_id': self.id},
        }


class HrSalaryRuleCategory(models.Model):
    _name = 'hr.salary.rule.category'
    _description = 'Kategori Aturan Gaji'
    _order = 'sequence, id'

    name = fields.Char('Nama', required=True, translate=True)
    code = fields.Char('Kode', required=True)
    parent_id = fields.Many2one('hr.salary.rule.category', string='Induk', ondelete='restrict')
    sequence = fields.Integer(default=10)
    note = fields.Text('Catatan')

    _code_unique = models.Constraint('unique(code)', 'Kode kategori harus unik.')

    @api.constrains('parent_id')
    def _check_parent(self):
        if self._has_cycle():
            raise models.ValidationError(self.env._('Kategori tidak boleh menjadi induk dirinya sendiri.'))
