from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from ..lib import hours as H

DAY_KINDS = [('workday', 'Hari Kerja'), ('rest', 'Hari Istirahat Mingguan'), ('holiday', 'Hari Libur')]


class HrPayrollPolicy(models.Model):
    """Aturan perusahaan sendiri tentang lembur, kehadiran, uang harian, dan slip gaji. Mesin gaji hanya membaca dari sini."""
    _name = 'hr.payroll.policy'
    _description = 'Kebijakan Penggajian'
    _inherit = ['mail.thread']
    _order = 'state, date_from desc, id desc'

    def _default_rules(self, code):
        return self.env['hr.salary.rule'].search([('code', '=', code), ('input_usage', '!=', 'none')])

    name = fields.Char('Nama', required=True, tracking=True)
    company_id = fields.Many2one('res.company', string='Perusahaan', required=True, default=lambda s: s.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    state = fields.Selection([('active', 'Berlaku'), ('draft', 'Belum Berlaku')], string='Status', default='draft', required=True, tracking=True, copy=False, index=True)
    date_from = fields.Date('Berlaku Mulai', required=True, tracking=True, default=lambda s: fields.Date.context_today(s).replace(day=1),
                            help='Hari sebelum tanggal ini tidak dihitung dengan kebijakan ini. Slip yang sudah divalidasi tidak berubah.')
    note = fields.Text('Catatan')

    # ---- untuk siapa
    department_ids = fields.Many2many('hr.department', string='Departemen', help='Termasuk departemen di bawahnya.')
    job_ids = fields.Many2many('hr.job', string='Jabatan')
    employee_ids = fields.Many2many('hr.employee', 'hr_payroll_policy_employee_rel', string='Karyawan Tertentu',
                                    help='Mengalahkan kebijakan untuk jabatan, departemen, dan semua karyawan.')
    scope_label = fields.Char('Berlaku Untuk', compute='_compute_scope_label')

    # ---- jam kerja
    work_start = fields.Float('Jam Masuk', default=8.0, tracking=True, help='Dipakai untuk menghitung terlambat dan jam pulang.')
    break_hours = fields.Float('Lama Istirahat', default=1.0, tracking=True, help='Jam pulang = jam masuk + jam kerja di Jadwal Kerja + istirahat.')
    cutoff_day = fields.Integer('Tanggal Tutup Absensi', default=0, tracking=True,
                                help='0 = akhir bulan. Isi 20 bila gaji bulan ini memakai absensi tanggal 21 bulan lalu sampai 20 bulan ini.')
    exempt_job_ids = fields.Many2many('hr.job', 'hr_payroll_policy_exempt_job_rel', string='Jabatan Tidak Wajib Absen')
    exempt_employee_ids = fields.Many2many('hr.employee', 'hr_payroll_policy_exempt_employee_rel', string='Karyawan Tidak Wajib Absen',
                                           help='Tidak pernah dipotong karena terlambat atau tidak absen, dan dianggap hadir setiap hari kerja.')

    # ---- upah sejam
    hourly_divisor = fields.Float('Pembagi Upah Sejam', default=173.0, tracking=True, help='Upah sejam = dasar upah dibagi angka ini. Ketentuan pemerintah: 173.')
    base_rule_ids = fields.Many2many('hr.salary.rule', 'hr_payroll_policy_base_rule_rel', string='Tunjangan yang Ikut Dihitung',
                                     domain="[('input_usage', '!=', 'none')]", default=lambda s: s._default_rules('TUNJ_TETAP'),
                                     help='Ditambahkan ke gaji pokok sebagai dasar upah lembur dan potongan. Biasanya tunjangan tetap.')
    variable_rule_ids = fields.Many2many('hr.salary.rule', 'hr_payroll_policy_variable_rule_rel', string='Tunjangan Tidak Tetap',
                                         domain="[('input_usage', '!=', 'none')]", default=lambda s: s._default_rules('TUNJ_TIDAK_TETAP'),
                                         help='Hanya dipakai untuk memeriksa batas 75% pada dasar upah lembur.')

    # ---- lembur
    overtime_mode = fields.Selection([
        ('none', 'Tidak dihitung'), ('approved', 'Yang disetujui atasan'), ('attendance', 'Langsung dari absensi'), ('manual', 'Diisi HR')],
        string='Lembur yang Dibayar', default='approved', required=True, tracking=True)
    overtime_rate = fields.Selection([('government', 'Ketentuan pemerintah'), ('tiers', 'Pengali sendiri'), ('fixed', 'Rupiah tetap per jam')],
                                     string='Tarif Lembur', default='government', required=True, tracking=True)
    overtime_tier_ids = fields.One2many('hr.payroll.policy.overtime.tier', 'policy_id', string='Pengali Lembur', copy=True)
    overtime_fixed_workday = fields.Monetary('Per Jam di Hari Kerja', tracking=True)
    overtime_fixed_rest = fields.Monetary('Per Jam di Hari Istirahat dan Libur', tracking=True)
    overtime_min_base = fields.Boolean('Dasar Minimal 75% dari Seluruh Upah', default=True, tracking=True,
                                       help='Bila gaji pokok dan tunjangan tetap kurang dari 75% seluruh upah, dasarnya memakai 75% itu.')
    overtime_max_day = fields.Float('Batas Jam per Hari Kerja', default=4.0, tracking=True, help='0 = tanpa batas. Hari istirahat dan libur tidak ikut dibatasi.')
    overtime_max_week = fields.Float('Batas Jam per Minggu', default=18.0, tracking=True, help='0 = tanpa batas. Hari istirahat dan libur tidak ikut dibatasi.')
    overtime_limit_action = fields.Selection([('warn', 'Diperingatkan, tetap dibayar'), ('cap', 'Hanya dibayar sampai batasnya')],
                                             string='Bila Melewati Batas', default='warn', required=True, tracking=True)
    overtime_round_minutes = fields.Integer('Pembulatan ke Bawah (Menit)', default=0, tracking=True, help='Contoh 30: lembur 1 jam 50 menit dihitung 1,5 jam. 0 = tanpa pembulatan.')
    overtime_min_minutes = fields.Integer('Paling Sedikit (Menit)', default=0, tracking=True, help='Lembur yang lebih singkat dari ini tidak dibayar.')
    overtime_break_after = fields.Float('Potong Istirahat Bila Lebih dari (Jam)', default=4.0, tracking=True, help='Lembur yang lebih lama dari ini dikurangi lama istirahat. 0 = tidak dipotong.')
    overtime_excluded_job_ids = fields.Many2many('hr.job', 'hr_payroll_policy_no_overtime_job_rel', string='Jabatan Tanpa Lembur')
    overtime_excluded_employee_ids = fields.Many2many('hr.employee', 'hr_payroll_policy_no_overtime_employee_rel', string='Karyawan Tanpa Lembur')

    # ---- terlambat
    late_mode = fields.Selection([
        ('none', 'Tidak dicatat'), ('report', 'Dicatat saja, tidak dipotong'), ('minute', 'Dipotong sebanding menitnya'), ('fixed', 'Dipotong tetap per kejadian'),
        ('tiers', 'Dipotong berjenjang'), ('allowance', 'Uang harian hari itu hangus')], string='Terlambat', default='minute', required=True, tracking=True)
    late_grace = fields.Integer('Toleransi (Menit)', default=5, tracking=True)
    late_count_from = fields.Selection([('grace', 'Setelah toleransi'), ('start', 'Sejak jam masuk')], string='Menit Dihitung', default='grace', required=True, tracking=True,
                                       help='Contoh toleransi 5 menit, datang terlambat 20 menit: dihitung 15 menit, atau 20 menit bila sejak jam masuk.')
    late_fixed_amount = fields.Monetary('Potongan per Kejadian', tracking=True)
    late_tier_ids = fields.One2many('hr.payroll.policy.late.tier', 'policy_id', string='Potongan Berjenjang', copy=True)

    # ---- tidak hadir
    absence_mode = fields.Selection([('none', 'Tidak dicatat'), ('decide', 'Menunggu keputusan HR'), ('auto', 'Dipotong otomatis')],
                                    string='Tidak Hadir', default='decide', required=True, tracking=True,
                                    help='Hari kerja tanpa absensi, cuti, atau libur.')
    absence_divisor = fields.Integer('Pembagi Upah Sehari', default=0, tracking=True, help='0 = jumlah hari kerja di periode slip. Bisa diisi tetap, misalnya 21, 25, atau 30.')

    # ---- uang harian
    allowance_ids = fields.One2many('hr.payroll.policy.allowance', 'policy_id', string='Uang Harian', copy=True)

    # ---- slip gaji
    slip_email_when = fields.Selection([('manual', 'Saat tombolnya diklik'), ('validated', 'Otomatis setelah divalidasi'), ('paid', 'Otomatis setelah dibayar')],
                                       string='Slip Dikirim', default='manual', required=True, tracking=True)
    slip_email_to = fields.Selection([('work', 'Email kerja'), ('private', 'Email pribadi')], string='Ke Alamat', default='work', required=True, tracking=True,
                                     help='Bila yang dipilih kosong, alamat satunya yang dipakai.')
    slip_password = fields.Selection([('birthday', 'Tanggal lahir'), ('identity', '6 angka terakhir NIK'), ('phone', '6 angka terakhir nomor HP'), ('none', 'Tanpa sandi')],
                                     string='Sandi PDF', default='birthday', required=True, tracking=True)

    compliance_note = fields.Text('Perlu Diperiksa', compute='_compute_compliance_note')

    _divisor_positive = models.Constraint('CHECK(hourly_divisor > 0)', 'Pembagi upah sejam harus lebih dari 0.')
    _cutoff_range = models.Constraint('CHECK(cutoff_day >= 0 AND cutoff_day <= 28)', 'Tanggal tutup absensi diisi 1 sampai 28, atau 0 untuk akhir bulan.')
    _clock_range = models.Constraint('CHECK(work_start >= 0 AND work_start < 24 AND break_hours >= 0 AND break_hours < 12)', 'Jam masuk atau lama istirahat tidak masuk akal.')
    _not_negative = models.Constraint(
        'CHECK(late_grace >= 0 AND overtime_max_day >= 0 AND overtime_max_week >= 0 AND overtime_round_minutes >= 0 AND overtime_min_minutes >= 0 '
        'AND overtime_break_after >= 0 AND absence_divisor >= 0)', 'Angka di kebijakan tidak boleh minus.')

    @api.depends('department_ids', 'job_ids', 'employee_ids')
    def _compute_scope_label(self):
        for policy in self:
            names = [*policy.department_ids.mapped('name'), *policy.job_ids.mapped('name'), *policy.employee_ids.mapped('name')]
            policy.scope_label = ', '.join(names[:4]) + (self.env._(' dan %s lainnya', len(names) - 4) if len(names) > 4 else '') if names else self.env._('Semua karyawan')

    @api.depends('overtime_mode', 'overtime_rate', 'overtime_tier_ids.day_kind', 'overtime_tier_ids.hour_from', 'overtime_tier_ids.multiplier', 'hourly_divisor',
                 'overtime_max_day', 'overtime_max_week', 'overtime_min_base', 'late_mode', 'overtime_excluded_job_ids', 'overtime_excluded_employee_ids')
    def _compute_compliance_note(self):
        """Yang di bawah atau di luar ketentuan umum. Hanya memberi tahu; keputusannya milik perusahaan."""
        for policy in self:
            notes = []
            if policy.overtime_mode != 'none':
                if policy.overtime_rate == 'tiers':
                    low = [label for kind, label in DAY_KINDS if policy._below_government(kind)]
                    if low:
                        notes.append(self.env._('Pengali lembur di bawah ketentuan pemerintah untuk: %s.', ', '.join(low)))
                elif policy.overtime_rate == 'fixed':
                    notes.append(self.env._('Tarif rupiah tetap bisa berada di bawah ketentuan pemerintah untuk karyawan bergaji lebih tinggi. Periksa lewat Coba Hitung.'))
                if policy.overtime_rate != 'fixed' and policy.hourly_divisor > 173:
                    notes.append(self.env._('Pembagi upah sejam lebih dari 173, jadi upah lemburnya lebih kecil dari ketentuan pemerintah.'))
                if policy.overtime_rate == 'government' and not policy.overtime_min_base:
                    notes.append(self.env._('Dasar minimal 75% dari seluruh upah dimatikan, padahal termasuk ketentuan pemerintah.'))
                if not policy.overtime_max_day or policy.overtime_max_day > 4 or not policy.overtime_max_week or policy.overtime_max_week > 18:
                    notes.append(self.env._('Batas lembur pemerintah adalah 4 jam sehari dan 18 jam seminggu di hari kerja.'))
                if policy.overtime_excluded_job_ids or policy.overtime_excluded_employee_ids:
                    notes.append(self.env._('Pastikan pengecualian lembur tertulis di perjanjian kerja atau peraturan perusahaan.'))
            if policy.late_mode in ('minute', 'fixed', 'tiers'):
                notes.append(self.env._('Pastikan potongan terlambat tertulis di perjanjian kerja atau peraturan perusahaan.'))
            policy.compliance_note = '\n'.join(f'• {note}' for note in notes) or False

    def _below_government(self, kind):
        self.ensure_one()
        own, official = self._overtime_tiers(kind), H.government_tiers(kind)
        return any(H.weighted_hours(h, own) < H.weighted_hours(h, official) - 1e-6 for h in (1, 2, 3, 4, 8, 9, 10))

    @api.constrains('overtime_mode', 'overtime_rate', 'overtime_tier_ids', 'late_mode', 'late_tier_ids', 'state')
    def _check_complete(self):
        for policy in self.filtered(lambda p: p.state == 'active'):
            if policy.overtime_mode != 'none' and policy.overtime_rate == 'tiers' and not policy.overtime_tier_ids:
                raise ValidationError(self.env._('Isi dulu Pengali Lembur, atau pilih tarif lembur yang lain.'))
            if policy.late_mode == 'tiers' and not policy.late_tier_ids:
                raise ValidationError(self.env._('Isi dulu Potongan Berjenjang, atau pilih cara potong terlambat yang lain.'))

    # ------------------------------------------------------------------ tombol
    def action_activate(self):
        for policy in self:
            twin = self.search([('id', '!=', policy.id), ('state', '=', 'active'), ('company_id', '=', policy.company_id.id), ('date_from', '=', policy.date_from)]).filtered(
                lambda other: other._scope() == policy._scope())[:1]
            if twin:
                raise UserError(self.env._('“%(name)s” sudah berlaku untuk karyawan yang sama sejak tanggal yang sama. Ubah tanggal mulainya, atau hentikan yang lama dulu.', name=twin.name))
            policy.state = 'active'
        return True

    def action_deactivate(self):
        self.state = 'draft'
        return True

    def action_new_version(self):
        """Salinan yang berlaku mulai bulan depan; yang lama tetap dipakai sampai hari sebelumnya."""
        self.ensure_one()
        start = max(fields.Date.context_today(self), self.date_from).replace(day=1) + relativedelta(months=1)
        new = self.copy({'name': self.name, 'date_from': start})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': new.id, 'view_mode': 'form', 'name': new.name}

    def action_try(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'hr.payroll.policy.trial', 'view_mode': 'form', 'target': 'new',
                'name': self.env._('Coba Hitung'), 'context': {'default_policy_id': self.id}}

    @api.ondelete(at_uninstall=False)
    def _unlink_except_active(self):
        if self.filtered(lambda p: p.state == 'active'):
            raise UserError(self.env._('Kebijakan yang sedang berlaku tidak bisa dihapus. Klik Hentikan dulu.'))

    # ------------------------------------------------------------------ dipakai mesin gaji
    def _scope(self):
        self.ensure_one()
        return (frozenset(self.department_ids.ids), frozenset(self.job_ids.ids), frozenset(self.employee_ids.ids))

    @api.model
    def _for_company(self, company):
        """Kebijakan yang bisa dipakai di perusahaan ini. Coba Hitung memaksakan satu kebijakan yang belum tentu berlaku."""
        trial = self.env.context.get('clickerp_policy_trial')
        if trial is not None:
            return self.sudo().browse(trial).exists()
        return self.sudo().search([('state', '=', 'active'), ('company_id', '=', company.id)])

    def _pick(self, version, day):
        """Kebijakan karyawan pada satu hari: yang paling khusus menang, lalu yang paling baru."""
        if self.env.context.get('clickerp_policy_trial'):
            return self[:1]
        best, best_key = self.browse(), None
        departments = set(map(int, (version.department_id.parent_path or '').split('/')[:-1]))
        for policy in self:
            if policy.date_from > day:
                continue
            if version.employee_id in policy.employee_ids:
                rank = 3
            elif version.job_id and version.job_id in policy.job_ids:
                rank = 2
            elif departments & set(policy.department_ids.ids):
                rank = 1
            elif policy.employee_ids or policy.job_ids or policy.department_ids:
                continue
            else:
                rank = 0
            key = (rank, policy.date_from, policy.id)
            if best_key is None or key > best_key:
                best, best_key = policy, key
        return best

    def _is_exempt(self, version):
        return version.employee_id in self.exempt_employee_ids or bool(version.job_id and version.job_id in self.exempt_job_ids)

    def _has_overtime(self, version):
        return self.overtime_mode != 'none' and version.employee_id not in self.overtime_excluded_employee_ids and not (
            version.job_id and version.job_id in self.overtime_excluded_job_ids)

    def _overtime_tiers(self, kind, days_per_week=5, shortest_day=False):
        self.ensure_one()
        if self.overtime_rate == 'government':
            return H.government_tiers(kind, days_per_week, shortest_day)
        tiers = self.overtime_tier_ids.filtered(lambda t: t.day_kind == kind)
        if not tiers and kind == 'holiday':     # hari libur mengikuti hari istirahat bila tidak diatur sendiri
            tiers = self.overtime_tier_ids.filtered(lambda t: t.day_kind == 'rest')
        return H.tiers_from_starts([(t.hour_from, t.multiplier) for t in tiers])

    def _net_overtime(self, hours):
        """Jam lembur setelah istirahat, batas paling sedikit, dan pembulatan."""
        self.ensure_one()
        if self.overtime_break_after and hours > self.overtime_break_after + 1e-6:
            hours = max(hours - self.break_hours, self.overtime_break_after)
        if hours * 60 + 1e-6 < self.overtime_min_minutes:
            return 0.0
        return H.round_down(hours, self.overtime_round_minutes)

    def _late_minutes(self, minutes):
        """Menit yang dianggap terlambat; 0 bila masih dalam toleransi."""
        self.ensure_one()
        if self.late_mode == 'none' or minutes <= self.late_grace:
            return 0
        return minutes - self.late_grace if self.late_count_from == 'grace' else minutes

    def _late_amount(self, minutes, hourly):
        self.ensure_one()
        if self.late_mode == 'minute':
            return hourly * minutes / 60.0
        if self.late_mode == 'fixed':
            return self.late_fixed_amount
        if self.late_mode == 'tiers':
            return self.late_tier_ids.filtered(lambda t: t.minutes_from <= minutes).sorted('minutes_from')[-1:].amount
        return 0.0

    def _attendance_period(self, date_from, date_to):
        """Rentang absensi untuk slip satu periode menurut tanggal tutupnya."""
        self.ensure_one()
        if not self.cutoff_day or self.cutoff_day >= date_to.day or (date_to - date_from).days < 27:
            return date_from, date_to
        end = date_to.replace(day=self.cutoff_day)
        return end - relativedelta(months=1) + timedelta(days=1), end


class HrPayrollPolicyOvertimeTier(models.Model):
    _name = 'hr.payroll.policy.overtime.tier'
    _description = 'Pengali Lembur'
    _order = 'day_kind, hour_from'

    policy_id = fields.Many2one('hr.payroll.policy', required=True, ondelete='cascade', index=True)
    day_kind = fields.Selection(DAY_KINDS, string='Hari', required=True, default='workday')
    hour_from = fields.Float('Setelah Jam Ke-', default=0.0, help='0 = sejak awal lembur. Isi 1 untuk jam kedua dan seterusnya.')
    multiplier = fields.Float('Pengali Upah Sejam', required=True, default=1.5)

    _unique_start = models.Constraint('unique(policy_id, day_kind, hour_from)', 'Tingkat lembur ini sudah ada.')
    _positive = models.Constraint('CHECK(hour_from >= 0 AND multiplier >= 0)', 'Jam dan pengali tidak boleh minus.')


class HrPayrollPolicyLateTier(models.Model):
    _name = 'hr.payroll.policy.late.tier'
    _description = 'Potongan Terlambat Berjenjang'
    _order = 'minutes_from'

    policy_id = fields.Many2one('hr.payroll.policy', required=True, ondelete='cascade', index=True)
    currency_id = fields.Many2one(related='policy_id.currency_id')
    minutes_from = fields.Integer('Mulai Menit', required=True, default=1, help='Mengikuti pilihan Menit Dihitung.')
    amount = fields.Monetary('Potongan', required=True)

    _unique_start = models.Constraint('unique(policy_id, minutes_from)', 'Jenjang ini sudah ada.')
    _positive = models.Constraint('CHECK(minutes_from >= 0 AND amount >= 0)', 'Menit dan potongan tidak boleh minus.')


class HrPayrollPolicyAllowance(models.Model):
    _name = 'hr.payroll.policy.allowance'
    _description = 'Uang Harian'
    _order = 'sequence, id'

    policy_id = fields.Many2one('hr.payroll.policy', required=True, ondelete='cascade', index=True)
    currency_id = fields.Many2one(related='policy_id.currency_id')
    sequence = fields.Integer(default=10)
    name = fields.Char('Nama', required=True, default='Uang Makan')
    amount = fields.Monetary('Per Hari Hadir', required=True)
    min_hours = fields.Float('Paling Sedikit (Jam)', default=0.0, help='Hari dengan jam hadir kurang dari ini tidak mendapat uang harian. 0 = cukup absen masuk.')
    skip_when_late = fields.Boolean('Hangus Bila Terlambat', help='Hari yang terlambatnya dimaafkan HR tetap dibayar.')
    on_rest_days = fields.Boolean('Juga di Hari Libur', help='Dibayar juga saat karyawan absen di hari istirahat atau hari libur.')
    rate_ids = fields.One2many('hr.payroll.policy.allowance.rate', 'allowance_id', string='Tarif Khusus', copy=True)
    rate_count = fields.Integer('Tarif Khusus (Orang)', compute='_compute_rate_count')

    _positive = models.Constraint('CHECK(amount >= 0 AND min_hours >= 0)', 'Uang harian dan jamnya tidak boleh minus.')

    @api.depends('rate_ids')
    def _compute_rate_count(self):
        for allowance in self:
            allowance.rate_count = len(allowance.rate_ids)

    def _amount_for(self, employee):
        self.ensure_one()
        own = self.rate_ids.filtered(lambda r: r.employee_id == employee)[:1]
        return own.amount if own else self.amount


class HrPayrollPolicyAllowanceRate(models.Model):
    _name = 'hr.payroll.policy.allowance.rate'
    _description = 'Tarif Uang Harian Khusus'

    allowance_id = fields.Many2one('hr.payroll.policy.allowance', required=True, ondelete='cascade', index=True)
    currency_id = fields.Many2one(related='allowance_id.currency_id')
    employee_id = fields.Many2one('hr.employee', string='Karyawan', required=True)
    amount = fields.Monetary('Per Hari Hadir', required=True)

    _unique_employee = models.Constraint('unique(allowance_id, employee_id)', 'Karyawan ini sudah punya tarif khusus.')
    _positive = models.Constraint('CHECK(amount >= 0)', 'Uang harian tidak boleh minus.')
