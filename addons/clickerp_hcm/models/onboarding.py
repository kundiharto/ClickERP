from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

CODES = [('identity', 'Identitas'), ('position', 'Jabatan'), ('contract', 'Kontrak'), ('payroll', 'Penggajian'), ('account', 'Akun'), ('schedule', 'Jam Kerja'), ('asset', 'Aset'),
         ('activities', 'Kegiatan'), ('tutorial', 'Panduan'), ('intro', 'Perkenalan'), ('confirm', 'Konfirmasi'), ('custom', 'Langkah Sendiri')]
# Langkah yang selesai bila datanya memang sudah ada. Yang lain ditandai orang yang mengerjakannya.
AUTOMATIC = {'identity', 'position', 'contract', 'payroll', 'account', 'schedule'}
WHO = [('hr', 'Bagian SDM'), ('manager', 'Atasan'), ('employee', 'Karyawan')]


class HcmOnboardingStep(models.Model):
    _name = 'hcm.onboarding.step'
    _description = 'Langkah Masuk Kerja'
    _order = 'sequence, id'

    policy_id = fields.Many2one('hcm.policy', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=100)
    name = fields.Char('Langkah', required=True)
    code = fields.Selection(CODES, 'Jenis', default='custom', required=True)
    responsible = fields.Selection(WHO, 'Dikerjakan Oleh', default='hr', required=True)
    mandatory = fields.Boolean('Wajib', default=True, help='Langkah yang tidak wajib boleh dilewati dengan alasan.')
    department_ids = fields.Many2many('hr.department', string='Hanya Departemen', help='Kosong berarti semua.')
    job_ids = fields.Many2many('hr.job', string='Hanya Jabatan', help='Kosong berarti semua.')
    guidance = fields.Char('Petunjuk')

    @api.model
    def _defaults(self):
        _ = self.env._
        rows = [('identity', _('Lengkapi identitas'), 'hr', True, _('NIK, tanggal lahir, dan telepon pribadi.')),
                ('position', _('Tetapkan jabatan dan atasan'), 'hr', True, _('Departemen, jabatan, dan atasannya.')),
                ('contract', _('Isi kontrak'), 'hr', True, _('Jenis perjanjian dan tanggal mulai; tanggal akhir untuk PKWT.')),
                ('payroll', _('Siapkan penggajian'), 'hr', False, _('Gaji, nomor pajak, dan rekeningnya, supaya gaji pertamanya tidak tertinggal.')),
                ('account', _('Siapkan akun masuk'), 'hr', True, _('Hubungkan atau buat akun, lalu pilih perannya.')),
                ('schedule', _('Tentukan jam kerja'), 'hr', True, _('Jadwal ini dipakai absensi dan cuti.')),
                ('asset', _('Serahkan aset kerja'), 'hr', False, _('Laptop, ponsel, kunci, atau alat kerja lain.')),
                ('activities', _('Jadwalkan kegiatan awal'), 'manager', False, _('Misalnya pengenalan tim dan target bulan pertama.')),
                ('tutorial', _('Pelajari panduan aplikasi'), 'employee', False, _('Artikel di Pusat Panduan yang sesuai perannya.')),
                ('intro', _('Perkenalkan ke tim'), 'manager', False, _('Naskahnya sudah disiapkan; kirim sendiri setelah diperiksa.'))]
        return [{'sequence': 10 * (i + 1), 'code': code, 'name': name, 'responsible': who, 'mandatory': must, 'guidance': text} for i, (code, name, who, must, text) in enumerate(rows)]

    def _fits(self, employee):
        return (not self.department_ids or employee.department_id in self.department_ids) and (not self.job_ids or employee.job_id in self.job_ids)


class HcmOnboarding(models.Model):
    _name = 'hcm.onboarding'
    _description = 'Masuk Kerja'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'state desc, date_due, id desc'

    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', related='employee_id.company_id', store=True, index=True)
    department_id = fields.Many2one(related='employee_id.department_id', string='Departemen')
    job_id = fields.Many2one(related='employee_id.job_id', string='Jabatan')
    date_start = fields.Date('Mulai', default=fields.Date.context_today, required=True)
    date_due = fields.Date('Target Selesai')
    line_ids = fields.One2many('hcm.onboarding.line', 'onboarding_id', 'Langkah')
    progress = fields.Integer('Kemajuan', compute='_compute_progress')
    next_line = fields.Char('Berikutnya', compute='_compute_progress')
    late = fields.Boolean('Terlambat', compute='_compute_progress')
    intro_text = fields.Text('Naskah Perkenalan', compute='_compute_intro_text', store=True, readonly=False, help='Hanya naskah. Tidak dikirim otomatis.')
    state = fields.Selection([('open', 'Berjalan'), ('done', 'Selesai'), ('cancelled', 'Dibatalkan')], 'Status', default='open', required=True, readonly=True, tracking=True, index=True)

    _one_open = models.UniqueIndex("(employee_id) WHERE state = 'open'", 'Karyawan ini sudah punya daftar masuk kerja yang berjalan.')

    @api.depends('employee_id')
    def _compute_display_name(self):
        for record in self:
            record.display_name = self.env._('Masuk Kerja %s', record.employee_id.name or '')

    @api.depends('line_ids.state', 'date_due', 'state')
    def _compute_progress(self):
        for record in self:
            lines = record.line_ids
            left = lines.filtered(lambda l: l.state == 'pending')
            record.progress = round(100 * (len(lines) - len(left)) / len(lines)) if lines else 100
            record.next_line = left[:1].name
            record.late = record.state == 'open' and bool(record.date_due) and record.date_due < fields.Date.context_today(record) and bool(left)

    @api.depends('employee_id')
    def _compute_intro_text(self):
        for record in self:
            person = record.employee_id
            if record.intro_text or not person:
                continue
            role = ' '.join(filter(None, (person.job_id.name, person.department_id.name and self.env._('di %s', person.department_id.name))))
            record.intro_text = self.env._('Halo semua, mari sambut %(name)s yang bergabung sebagai %(role)s. Silakan menyapa dan membantu di hari-hari pertamanya.',
                                           name=person.name, role=role or self.env._('rekan baru kita'))

    @api.model
    def _ensure(self, employee, again=False):
        """Aman dipanggil berulang: satu karyawan satu daftar."""
        found = self.search([('employee_id', '=', employee.id)], order='id desc', limit=1)
        if found and (found.state == 'open' or not again):
            return found
        policy = self.env['hcm.policy']._for(employee.company_id)
        today = self.env['hcm.reminder']._today(employee.company_id)
        start = max(employee.sudo().contract_date_start or today, today)
        return self.create({'employee_id': employee.id, 'date_start': start, 'date_due': start + timedelta(days=policy.onboarding_days),
                            'line_ids': [(0, 0, vals) for vals in self.get_checklist(employee)]})

    @api.model
    def get_checklist(self, employee):
        """Langkah yang berlaku untuk departemen dan jabatan karyawan ini."""
        steps = self.env['hcm.policy']._for(employee.company_id).onboarding_step_ids.filtered(lambda s: s._fits(employee))
        return [{'sequence': s.sequence, 'code': s.code, 'name': s.name, 'responsible': s.responsible, 'mandatory': s.mandatory, 'guidance': s.guidance} for s in steps]

    def action_finish(self):
        for record in self.filtered(lambda r: r.state == 'open'):
            left = record.line_ids.filtered(lambda l: l.state == 'pending')
            if left:
                raise UserError(self.env._('Belum bisa diselesaikan. Langkah yang tersisa: %s.', ', '.join(f'{l.name} ({l.missing})' if l.missing else l.name for l in left)))
            person = record.employee_id.sudo()
            months = self.env['hcm.policy']._for(record.company_id).probation_months
            if person.employee_type_id.hcm_kind == 'pkwtt' and months and person.contract_date_start and not person.trial_date_end:
                person.trial_date_end = fields.Date.add(person.contract_date_start, months=months, days=-1)
            record.sudo().state = 'done'
        return True

    def action_cancel(self):
        for record in self.filtered(lambda r: r.state == 'open').sudo():
            person, record.state = record.employee_id, 'cancelled'
            if person.contract_date_start and person.contract_date_start > self.env['hcm.reminder']._today(record.company_id):
                person.write({'contract_date_start': False, 'contract_date_end': False, 'trial_date_end': False})
                record.message_post(body=self.env._('Belum mulai bekerja, jadi tanggal kontraknya dikosongkan supaya tidak ikut digaji. Arsipkan karyawannya bila memang batal bergabung.'))
        return True

    def action_reopen(self):
        self.filtered(lambda r: r.state != 'open').sudo().state = 'open'
        return True

    def write(self, vals):
        if 'state' in vals and not self.env.su:
            raise UserError(self.env._('Status masuk kerja diubah lewat tombolnya.'))
        return super().write(vals)


class HcmOnboardingLine(models.Model):
    _name = 'hcm.onboarding.line'
    _description = 'Langkah Masuk Kerja Karyawan'
    _order = 'sequence, id'

    onboarding_id = fields.Many2one('hcm.onboarding', required=True, ondelete='cascade', index=True)
    employee_id = fields.Many2one(related='onboarding_id.employee_id', store=True)
    company_id = fields.Many2one(related='onboarding_id.company_id', store=True)
    sequence = fields.Integer(default=100)
    name = fields.Char('Langkah', required=True)
    code = fields.Selection(CODES, default='custom', required=True)
    responsible = fields.Selection(WHO, 'Dikerjakan Oleh', default='hr', required=True)
    mandatory = fields.Boolean('Wajib', default=True)
    guidance = fields.Char('Petunjuk')
    done_by_id = fields.Many2one('res.users', 'Ditandai Oleh', readonly=True)
    done_date = fields.Datetime('Ditandai', readonly=True)
    skip_reason = fields.Char('Alasan Dilewati')
    missing = fields.Char('Yang Belum Ada', compute='_compute_state', compute_sudo=True)
    state = fields.Selection([('pending', 'Belum'), ('done', 'Selesai'), ('skipped', 'Dilewati')], 'Status', compute='_compute_state', compute_sudo=True)
    automatic = fields.Boolean(compute='_compute_automatic')

    @api.depends('code')
    def _compute_automatic(self):
        for line in self:
            line.automatic = line.code in AUTOMATIC

    def _facts(self):
        """[(sudah ada?, sebutannya)] untuk langkah yang dinilai dari datanya."""
        person, _ = self.employee_id, self.env._
        kind = person.employee_type_id.hcm_kind
        return {
            'identity': lambda: [(person.identification_id, _('NIK')), (person.birthday, _('tanggal lahir')), (person.private_phone or person.mobile_phone, _('nomor telepon'))],
            'position': lambda: [(person.department_id, _('departemen')), (person.job_id, _('jabatan')), (person.parent_id or person.child_ids, _('atasan'))],
            'contract': lambda: [(person.contract_date_start, _('tanggal mulai')), (person.employee_type_id, _('jenis perjanjian')), (kind != 'pkwt' or person.contract_date_end, _('tanggal akhir PKWT'))],
            'payroll': lambda: [(False, label) for code, label in person._hcm_pay_gaps().items() if code not in ('manager', 'contract')],
            'account': lambda: [(person.user_id, _('akun masuk (sudah diminta ke %s)', asked.user_id.name) if (asked := person.activity_ids.filtered(lambda a: a.technical_usage == 'hcm_account')[:1]) else _('akun masuk'))],
            'schedule': lambda: [(person.resource_calendar_id, _('jam kerja'))]}[self.code]()

    @api.depends('done_date', 'skip_reason', 'code', 'employee_id.identification_id', 'employee_id.birthday', 'employee_id.private_phone', 'employee_id.mobile_phone', 'employee_id.department_id',
                 'employee_id.job_id', 'employee_id.parent_id', 'employee_id.contract_date_start', 'employee_id.contract_date_end', 'employee_id.employee_type_id', 'employee_id.user_id',
                 'employee_id.resource_calendar_id', 'employee_id.hcm_handover_ids', 'employee_id.hcm_pay_missing', 'employee_id.activity_ids')
    def _compute_state(self):
        for line in self:
            line.missing = False
            if line.code in AUTOMATIC:
                line.missing = ', '.join(label for ok, label in line._facts() if not ok) or False
                done = not line.missing
            else:
                done = bool(line.done_date) or (line.code == 'asset' and bool(line.employee_id.hcm_handover_ids))
            line.state = 'done' if done else 'skipped' if line.skip_reason and not line.mandatory else 'pending'

    def _check_may_mark(self):
        for line in self:
            person, user = line.employee_id.sudo(), self.env.user
            allowed = {'hr': False, 'manager': person.parent_id.user_id == user, 'employee': person.user_id == user}[line.responsible]
            if not (allowed or self.env['hcm.policy']._can('manage_core_hr')):
                raise UserError(self.env._('Langkah “%(step)s” ditandai %(who)s.', step=line.name, who=dict(WHO)[line.responsible].lower()))

    def action_done(self):
        self._check_may_mark()
        for line in self:
            if line.automatic:
                raise UserError(self.env._('Langkah ini selesai sendiri setelah datanya lengkap. Yang belum ada: %s.', line.missing or '-'))
            line.sudo().write({'done_by_id': self.env.uid, 'done_date': fields.Datetime.now()})
        return True

    def action_undo(self):
        self._check_may_mark()
        self.sudo().write({'done_by_id': False, 'done_date': False, 'skip_reason': False})
        return True

    def action_open(self):
        """Membuka layar tempat langkah ini dikerjakan."""
        self.ensure_one()
        person = self.employee_id
        if self.code == 'payroll':
            return person.action_hcm_pay_setup()
        if self.code == 'account' and not person.user_id and not self.env.user.has_group('base.group_erp_manager'):
            return person._hcm_ask_account()
        if self.code == 'asset':
            return {'type': 'ir.actions.act_window', 'name': self.env._('Serahkan Aset'), 'res_model': 'hcm.asset.handover', 'view_mode': 'form', 'target': 'new',
                    'views': [(False, 'form')], 'context': {'default_employee_id': person.id}}
        if self.code == 'activities':
            action = self.env['ir.actions.act_window']._for_xml_id('hr.plan_wizard_action')
            return {**action, 'context': {'active_model': 'hr.employee', 'active_id': person.id, 'active_ids': person.ids, 'default_res_model': 'hr.employee', 'default_res_ids': person.ids}}
        if self.code == 'tutorial' and 'clickerp.help.service' in self.env:
            return {'type': 'ir.actions.act_url', 'url': '/odoo/help', 'target': 'new'}
        return {'type': 'ir.actions.act_window', 'name': person.name, 'res_model': 'hr.employee', 'res_id': person.id, 'view_mode': 'form', 'views': [(False, 'form')]}
