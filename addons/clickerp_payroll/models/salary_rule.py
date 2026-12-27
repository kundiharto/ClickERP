from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import format_date
from odoo.tools.safe_eval import safe_eval

from .audit import difference

PYTHON_HELP = """# Variabel yang tersedia:
#   payslip, employee, version, company, categories, result_rules,
#   worked_days, inputs, payslip.rule_parameter('kode')
# Keluaran: result (wajib), result_rate, result_qty, result_name
"""


class HrSalaryRule(models.Model):
    _name = 'hr.salary.rule'
    _description = 'Aturan Gaji'
    _order = 'sequence, id'

    name = fields.Char('Nama Aturan', required=True, translate=True)
    code = fields.Char('Kode', required=True, help='Kode unik dalam struktur gaji; dipakai untuk merujuk aturan ini. Peka huruf besar/kecil.')
    sequence = fields.Integer('Urutan', required=True, default=5, index=True,
                              help='Aturan dihitung dari urutan terkecil ke terbesar.')
    active = fields.Boolean(default=True)
    struct_id = fields.Many2one('hr.payroll.structure', string='Struktur Gaji', required=True, ondelete='cascade')
    category_id = fields.Many2one('hr.salary.rule.category', string='Kategori', required=True)
    country_id = fields.Many2one('res.country', string='Negara', related='struct_id.country_id', store=True)
    appears_on_employee_cost = fields.Boolean('Masuk Biaya Karyawan',
                                              help='Sertakan aturan ini dalam biaya perusahaan pada slip gaji.')
    input_usage = fields.Selection(
        [('none', 'Tidak'), ('employee', 'Karyawan'), ('payslip', 'Slip Gaji'), ('both', 'Keduanya')],
        string='Dapat Diinput Pada', default='none', required=True,
        help='Jadikan aturan ini input gaji yang nilainya diisi pada data karyawan (penyesuaian) atau slip gaji.')
    input_label = fields.Char('Label Input', translate=True)
    input_suffix = fields.Char('Akhiran Input', help='Satuan setelah nilai, misalnya "per bulan".')
    input_default = fields.Boolean('Dipilih Otomatis', help='Tambahkan input ini pada slip gaji baru.')
    input_default_value = fields.Float('Nilai Bawaan')
    input_instructions = fields.Text('Petunjuk Pengguna')

    # Kondisi
    condition_select = fields.Selection(
        [('none', 'Selalu Ada'), ('input', 'Nilai Input'), ('python', 'Ekspresi Python')],
        string='Berdasarkan', default='none', required=True)
    condition_python = fields.Text('Kondisi Python', default='result = True\n')

    # Perhitungan
    amount_select = fields.Selection(
        [('percentage', 'Persentase (%)'), ('fix', 'Jumlah Tetap'), ('input', 'Nilai Input'), ('code', 'Kode Python')],
        string='Tipe Jumlah', default='fix', required=True)
    amount_fix = fields.Float('Jumlah Tetap')
    amount_percentage = fields.Float('Persentase (%)')
    amount_percentage_base = fields.Char('Persentase Dari', help='Ekspresi Python, misalnya: version.wage atau categories["BASIC"]')
    quantity = fields.Char('Kuantitas', default='1.0', help='Ekspresi Python; total aturan = jumlah × kuantitas × rasio / 100.')
    amount_python_compute = fields.Text('Kode Python', default=PYTHON_HELP + 'result = 0.0\n')
    partner_id = fields.Many2one('res.partner', string='Penerima Iuran',
                                 help='Pihak yang menerima nilai ini, misalnya BPJS.')

    # Tampilan
    appears_on_payslip = fields.Selection(
        [('always', 'Selalu'), ('nonzero', 'Jika Hasil Bukan Nol'), ('never', 'Tidak Pernah')],
        string='Tampil di Slip', default='nonzero', required=True)
    note = fields.Html('Deskripsi')

    # Akuntansi
    account_debit_id = fields.Many2one('account.account', string='Akun Debit', company_dependent=True,
                                       domain="[('account_type', '!=', 'off_balance')]")
    account_credit_id = fields.Many2one('account.account', string='Akun Kredit', company_dependent=True,
                                        domain="[('account_type', '!=', 'off_balance')]")

    _code_struct_unique = models.Constraint('unique(struct_id, code)', 'Kode aturan harus unik dalam satu struktur.')

    @api.depends('name', 'code')
    def _compute_display_name(self):
        for rule in self:
            rule.display_name = f'{rule.name} [{rule.code}]' if rule.code else rule.name

    def _is_inputtable(self, where):
        return self.input_usage in ('both', where)

    def _eval_expression(self, expr, localdict, mode='eval'):
        try:
            return safe_eval(expr, localdict if mode == 'exec' else dict(localdict), mode=mode)
        except Exception as e:  # noqa: BLE001
            raise UserError(self.env._(
                'Kesalahan pada aturan "%(rule)s" (%(code)s): %(error)s',
                rule=self.name, code=self.code, error=e))

    def _satisfy_condition(self, localdict):
        self.ensure_one()
        if self.condition_select == 'none':
            return True
        if self.condition_select == 'input':
            inp = localdict['inputs'].get(self.code)
            return bool(inp and inp.amount)
        local = dict(localdict)
        self._eval_expression(self.condition_python or 'result = True', local, mode='exec')
        return bool(local.get('result'))

    def _compute_rule(self, localdict):
        """Kembalikan (jumlah, kuantitas, rasio, nama)."""
        self.ensure_one()
        qty = 1.0
        if self.quantity:
            qty = float(self._eval_expression(self.quantity, localdict))
        if self.amount_select == 'fix':
            return self.amount_fix, qty, 100.0, False
        if self.amount_select == 'percentage':
            base = float(self._eval_expression(self.amount_percentage_base or '0', localdict))
            return base, qty, self.amount_percentage, False
        if self.amount_select == 'input':
            inp = localdict['inputs'].get(self.code)
            return (inp.amount if inp else 0.0), qty, 100.0, False
        local = dict(localdict)
        self._eval_expression(self.amount_python_compute or 'result = 0.0', local, mode='exec')
        if 'result' not in local:
            raise UserError(self.env._('Aturan "%s" tidak menghasilkan "result".', self.code))
        return (float(local['result']), float(local.get('result_qty', qty)),
                float(local.get('result_rate', 100.0)), local.get('result_name'))

    @api.constrains('code')
    def _check_code(self):
        for rule in self:
            if not rule.code or not rule.code.replace('_', '').isalnum():
                raise ValidationError(self.env._('Kode aturan hanya boleh huruf, angka, dan garis bawah.'))


class HrRuleParameter(models.Model):
    _name = 'hr.rule.parameter'
    _description = 'Parameter Aturan Gaji'
    _inherit = ['mail.thread']
    _order = 'code'

    name = fields.Char('Nama', required=True, tracking=True)
    code = fields.Char('Kode', required=True, tracking=True, help='Dipakai pada aturan: payslip.rule_parameter("kode").')
    country_id = fields.Many2one('res.country', string='Negara')
    parameter_version_ids = fields.One2many('hr.rule.parameter.value', 'rule_parameter_id', string='Versi')
    description = fields.Text('Keterangan')

    _code_unique = models.Constraint('unique(code)', 'Kode parameter harus unik.')

    @api.model
    def _get_parameter_from_code(self, code, date=None, raise_if_not_found=True):
        date = date or fields.Date.context_today(self)
        self.env.cr.execute(
            """SELECT v.parameter_value FROM hr_rule_parameter_value v
                 JOIN hr_rule_parameter p ON p.id = v.rule_parameter_id
                WHERE p.code = %s AND v.date_from <= %s ORDER BY v.date_from DESC LIMIT 1""",
            (code, date))
        row = self.env.cr.fetchone()
        if row:
            return safe_eval(row[0])
        if raise_if_not_found:
            raise UserError(self.env._('Parameter aturan "%(code)s" tidak ada nilainya untuk tanggal %(date)s.',
                                       code=code, date=date))
        return None


class HrRuleParameterValue(models.Model):
    _name = 'hr.rule.parameter.value'
    _description = 'Nilai Parameter Aturan Gaji'
    _order = 'date_from desc'

    rule_parameter_id = fields.Many2one('hr.rule.parameter', required=True, ondelete='cascade')
    date_from = fields.Date('Berlaku Mulai', required=True)
    parameter_value = fields.Text('Nilai', required=True, default='0.0',
                                  help='Nilai Python: angka, teks, daftar, atau kamus.')

    _unique_date = models.Constraint('unique(rule_parameter_id, date_from)', 'Tanggal berlaku harus unik per parameter.')

    @api.constrains('parameter_value')
    def _check_value(self):
        for rec in self:
            try:
                safe_eval(rec.parameter_value)
            except Exception as e:  # noqa: BLE001
                raise ValidationError(self.env._('Nilai parameter bukan ekspresi Python yang valid: %s', e))

    # ------------------------------------------------------------------ jejak: tarif mengubah gaji semua orang
    def _audit_state(self):
        return {value.id: (value.rule_parameter_id, value.date_from, value.parameter_value or '') for value in self.sudo()}

    def _audit_note(self, parameter, body):
        if parameter.exists():
            parameter.with_env(self.env)._message_log(body=body)

    @api.model_create_multi
    def create(self, vals_list):
        values = super().create(vals_list)
        for parameter, day, text in values._audit_state().values():
            self._audit_note(parameter, self.env._('Tarif ditambahkan, berlaku mulai %(date)s: %(value)s', date=format_date(self.env, day), value=text))
        return values

    def write(self, vals):
        before = self._audit_state()
        result = super().write(vals)
        for key, (parameter, day, text) in self._audit_state().items():
            _parameter, old_day, old_text = before[key]
            if text != old_text:
                old, new = difference(old_text, text)
                self._audit_note(parameter, self.env._('Tarif yang berlaku mulai %(date)s diubah: %(old)s → %(new)s', date=format_date(self.env, day), old=old, new=new))
            if day != old_day:
                self._audit_note(parameter, self.env._('Tanggal berlaku diubah: %(old)s → %(new)s', old=format_date(self.env, old_day), new=format_date(self.env, day)))
        return result

    def unlink(self):
        before = self._audit_state()
        result = super().unlink()
        for parameter, day, text in before.values():
            self._audit_note(parameter, self.env._('Tarif yang berlaku mulai %(date)s dihapus: %(value)s', date=format_date(self.env, day), value=text))
        return result
