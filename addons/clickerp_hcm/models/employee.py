from datetime import timedelta

from dateutil.relativedelta import relativedelta
from lxml import etree

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.clickerp_guide.navigation import guide_error

from .secret_char import SecretChar

HR = 'hr.group_hr_user'
STATES = [('candidate', 'Akan Masuk'), ('onboarding', 'Masuk Kerja'), ('probation', 'Masa Percobaan'), ('active', 'Aktif'), ('notice', 'Akan Keluar'),
          ('resigned', 'Mengundurkan Diri'), ('terminated', 'Diberhentikan'), ('archived', 'Diarsipkan')]
KINDS = [('pkwt', 'PKWT (kontrak)'), ('pkwtt', 'PKWTT (tetap)'), ('intern', 'Magang'), ('freelance', 'Pekerja Lepas')]


class HrEmployeeType(models.Model):
    _inherit = 'hr.employee.type'

    hcm_kind = fields.Selection(KINDS, 'Jenis Perjanjian Kerja', help='Dipakai memeriksa aturan kontrak. Kosong berarti tidak diperiksa.')


class HrDepartureReason(models.Model):
    _inherit = 'hr.departure.reason'

    hcm_outcome = fields.Selection([('resigned', 'Mengundurkan Diri'), ('terminated', 'Diberhentikan'), ('archived', 'Lainnya')], 'Dicatat sebagai', default='archived', required=True)


class HrVersion(models.Model):
    _name = 'hr.version'
    _inherit = ['hr.version', 'hcm.secret.mixin']

    identification_id = SecretChar(tracking=False)
    passport_id = SecretChar(tracking=False)
    private_street = SecretChar(tracking=False, mask='full')
    private_street2 = SecretChar(tracking=False, mask='full')
    l10n_id_npwp = SecretChar(tracking=False)

    @api.constrains('contract_date_start', 'trial_date_end', 'contract_date_end')
    def _check_trial(self):
        for version in self.sudo():
            if version.trial_date_end and version.contract_date_start and version.trial_date_end < version.contract_date_start:
                raise ValidationError(self.env._('Akhir masa percobaan %s tidak boleh sebelum tanggal mulai kerjanya.', version.employee_id.name or ''))

    def write(self, vals):
        before = self._hcm_before(vals)
        res = super().write(vals)
        if before:
            self._hcm_log_changes(vals, before)
        return res


class HrEmployee(models.Model):
    _name = 'hr.employee'
    _inherit = ['hr.employee', 'hcm.secret.mixin']

    private_phone = SecretChar(tracking=False)
    private_email = SecretChar(tracking=False, mask='email')
    emergency_contact = SecretChar(tracking=False, mask='initial')
    emergency_phone = SecretChar(tracking=False)

    hcm_code = fields.Char('Kode Karyawan', copy=False, groups=HR, tracking=True, index='btree_not_null')
    hcm_state = fields.Selection(STATES, 'Status Kerja', compute='_compute_hcm_state', store=True, index=True, groups=HR, tracking=True,
                                 help='Mengikuti kontrak, masa percobaan, daftar masuk kerja, dan rencana keluarnya. Tidak perlu diubah sendiri.')
    hcm_join_date = fields.Date('Mulai Bergabung', compute='_compute_hcm_contract', groups=HR)
    hcm_tenure = fields.Char('Masa Kerja', compute='_compute_hcm_contract', groups=HR)
    hcm_contract_note = fields.Char('Perlu Diperiksa', compute='_compute_hcm_contract', groups=HR)
    hcm_document_ids = fields.One2many('hcm.document', 'employee_id', 'Dokumen', groups=HR)
    hcm_document_count = fields.Integer(compute='_compute_hcm_counts', groups=HR)
    hcm_document_alert = fields.Integer(compute='_compute_hcm_counts', groups=HR)
    hcm_handover_ids = fields.One2many('hcm.asset.handover', 'employee_id', 'Serah Terima Aset', groups=HR)
    hcm_onboarding_ids = fields.One2many('hcm.onboarding', 'employee_id', groups=HR)
    hcm_onboarding_progress = fields.Integer(compute='_compute_hcm_counts', groups=HR)
    hcm_offboarding_ids = fields.One2many('hcm.offboarding', 'employee_id', groups=HR)
    hcm_audit_ids = fields.One2many('hcm.audit.log', 'employee_id', 'Jejak Akses', groups='hr.group_hr_manager')
    hcm_bank_locked = fields.Boolean(compute='_compute_hcm_bank_locked', groups=HR)

    _hcm_code_unique = models.UniqueIndex('(company_id, hcm_code) WHERE hcm_code IS NOT NULL', 'Kode karyawan itu sudah dipakai.')

    # ------------------------------------------------------------------ status kerja: selalu diturunkan, jadi tidak bisa bertentangan dengan datanya
    @api.depends('active', 'version_ids.active', 'current_version_id.contract_date_start', 'current_version_id.trial_date_end', 'current_version_id.departure_id.apply_date',
                 'current_version_id.departure_id.departure_reason_id.hcm_outcome', 'hcm_onboarding_ids.state')
    def _compute_hcm_state(self):
        for employee in self:
            version, today = employee.sudo().current_version_id, self.env['hcm.reminder']._today(employee.company_id)
            departure = version.departure_id
            if not employee.active:
                employee.hcm_state = departure.departure_reason_id.hcm_outcome or 'archived'
            elif departure:
                employee.hcm_state = 'notice'
            elif version.contract_date_start and version.contract_date_start > today:
                employee.hcm_state = 'candidate'
            elif 'open' in employee.sudo().hcm_onboarding_ids.mapped('state'):
                employee.hcm_state = 'onboarding'
            elif version.trial_date_end and version.trial_date_end >= today:
                employee.hcm_state = 'probation'
            else:
                employee.hcm_state = 'active'

    @api.model
    def _cron_hcm_state(self):
        """Pergantian hari bisa mengganti status tanpa ada data yang ditulis."""
        self.with_context(active_test=False).search([])._compute_hcm_state()

    @api.depends('version_ids.contract_date_start', 'contract_date_end', 'employee_type_id', 'trial_date_end')
    def _compute_hcm_contract(self):
        for employee in self:
            person, today = employee.sudo(), self.env['hcm.reminder']._today(employee.company_id)
            starts = [d for d in person.version_ids.mapped('contract_date_start') if d]
            employee.hcm_join_date = min(starts, default=False)
            if starts and min(starts) <= today:
                span = relativedelta(today, min(starts))
                employee.hcm_tenure = ' '.join(filter(None, (span.years and self.env._('%s tahun', span.years), span.months and self.env._('%s bulan', span.months)))) or self.env._('%s hari', span.days)
            else:
                employee.hcm_tenure = False
            kind, notes = person.employee_type_id.hcm_kind, []
            if kind == 'pkwt':
                if not person.contract_date_end:
                    notes.append(self.env._('PKWT belum punya tanggal akhir'))
                elif starts and person.contract_date_end > min(starts) + relativedelta(years=self.env['hcm.policy']._for(employee.company_id).pkwt_max_years):
                    notes.append(self.env._('lama PKWT melewati batas di Kebijakan SDM'))
                if person.trial_date_end:
                    notes.append(self.env._('PKWT tidak boleh mensyaratkan masa percobaan'))
            elif kind == 'pkwtt' and person.contract_date_end and not person.departure_id:
                notes.append(self.env._('karyawan tetap tidak punya tanggal akhir kontrak'))
            employee.hcm_contract_note = '; '.join(notes).capitalize().replace('Pkwt', 'PKWT').replace('pkwt', 'PKWT').replace('kebijakan sdm', 'Kebijakan SDM') or False

    @api.depends('hcm_document_ids', 'hcm_onboarding_ids.progress')
    def _compute_hcm_counts(self):
        for employee in self:
            documents = employee.sudo().hcm_document_ids.filtered('is_latest')
            employee.hcm_document_count = len(documents)
            employee.hcm_document_alert = len(documents.filtered(lambda d: d.state in ('expiring', 'expired')))
            employee.hcm_onboarding_progress = employee.sudo().hcm_onboarding_ids.filtered(lambda o: o.state == 'open')[:1].progress

    @api.depends('company_id')
    def _compute_hcm_bank_locked(self):
        for employee in self:
            employee.hcm_bank_locked = bool(employee.id) and self.env['hcm.policy']._for(employee.company_id).bank_dual

    @api.depends(lambda self: ['emergency_phone', 'private_phone'] + self._phone_get_sanitize_triggers())
    def _compute_restricted_phone_companion_fields(self):
        """Pendamping nomor telepon dipakai bersama satu transaksi, jadi isinya selalu samaran."""
        for employee in self:
            for name in ('emergency_phone', 'private_phone'):
                field = self._fields[name]
                employee[f'{name}_sanitized'] = False
                employee[f'{name}_formatted'] = field.masked(field._raw(employee))

    # ------------------------------------------------------------------ pemeriksaan
    @api.constrains('parent_id')
    def _check_hcm_manager(self):
        for employee in self.filtered('parent_id'):
            if employee.sudo()._has_cycle('parent_id'):
                raise ValidationError(self.env._('%(manager)s tidak bisa menjadi atasan %(name)s, karena %(manager)s sendiri melapor kepadanya.',
                                                 manager=employee.parent_id.name, name=employee.name))
            other = employee.parent_id.sudo().company_id
            if other and employee.company_id and other != employee.company_id and not self.env['hcm.policy']._for(employee.company_id).manager_other_company:
                raise guide_error(self.env, self.env._('%(manager)s bekerja di %(company)s. Nyalakan “Atasan Boleh dari Perusahaan Lain” di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM bila memang begitu.',
                                                 manager=employee.parent_id.name, company=other.name),
                                  'clickerp_hcm.action_policy', self.env._('Buka Kebijakan SDM'), record=employee, kind=ValidationError)

    def _hcm_check_bank(self, vals):
        if 'bank_account_ids' not in vals or (self.env.su and self.env.context.get('hcm_bank_approved')) or self.env.user._is_superuser():
            return
        for employee in self:
            if self.env['hcm.policy']._for(employee.sudo().company_id).bank_dual:
                before = employee.sudo().bank_account_ids
                after = self.new({'bank_account_ids': vals['bank_account_ids']}, origin=employee).sudo().bank_account_ids._origin
                if before != after or any(c[0] in (0, 1) for c in vals['bank_account_ids'] if isinstance(c, (list, tuple))):
                    raise UserError(self.env._('Rekening gaji %s hanya berubah lewat “Ajukan Ubah Rekening”, supaya ada orang kedua yang memeriksanya.', employee.name))

    # ------------------------------------------------------------------ simpan
    @api.model_create_multi
    def create(self, vals_list):
        employees = super().create(vals_list)
        if self.env.context.get('salary_simulation'):
            return employees
        employees._hcm_assign_code()
        if not (self.env.context.get('install_mode') or self.env.context.get('import_file') or self.env.context.get('hcm_no_onboarding')):
            for employee in employees.sudo():
                recent = not employee.contract_date_start or employee.contract_date_start >= fields.Date.today() - timedelta(days=30)
                if employee.active and recent and self.env['hcm.policy']._for(employee.company_id).onboarding_auto:
                    self.env['hcm.onboarding'].sudo()._ensure(employee)
        return employees

    def write(self, vals):
        self._hcm_check_bank(vals)
        if vals.keys() & {'user_id', 'work_contact_id'}:    # rekening ikut pindah ke kontak yang baru; nomornya tetap
            self = self.with_context(hcm_bank_approved=True)  # noqa: PLW0642
        before = self._hcm_before(vals)
        res = super().write(vals)
        if before:
            self._hcm_log_changes(vals, before)
        return res

    def _hcm_assign_code(self):
        Sequence = self.env['ir.sequence'].sudo()
        for employee in self.sudo().filtered(lambda e: not e.hcm_code):
            company = employee.company_id or self.env.company
            sequence = Sequence.search([('code', '=', 'hcm.employee'), ('company_id', '=', company.id)], limit=1) or Sequence.create({
                'name': f'Kode Karyawan {company.name}', 'code': 'hcm.employee', 'company_id': company.id, 'padding': 4, 'implementation': 'no_gap'})
            code = f"{self.env['hcm.policy']._for(company).code_prefix or ''}{sequence.next_by_id()}"
            employee.with_context(tracking_disable=True).hcm_code = code

    def export_data(self, fields_to_export):
        res = super().export_data(fields_to_export)
        self.env['hcm.audit.log']._record('export_hr', note=self.env._('%(n)s karyawan, kolom: %(cols)s', n=len(self), cols=', '.join(fields_to_export)[:300]))
        return res

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """Rekening di layar karyawan hanya dibaca selama perubahannya harus disetujui."""
        arch, view = super()._get_view(view_id, view_type, **options)
        nodes = arch.xpath("//field[@name='bank_account_ids'][not(ancestor::field)]") if view_type == 'form' else []
        for node in nodes:
            node.set('readonly', 'hcm_bank_locked')
        if nodes:
            nodes[0].addprevious(etree.Element('field', name='hcm_bank_locked', invisible='1'))
        return arch, view

    # ------------------------------------------------------------------ tombol
    def _hcm_action(self, name, model, **extra):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'view_mode': 'list,form', 'domain': [('employee_id', '=', self.id)],
                'context': {'default_employee_id': self.id, 'search_default_latest': 1}, **extra}

    def action_hcm_documents(self):
        return self._hcm_action(self.env._('Dokumen %s', self.name), 'hcm.document')

    def action_hcm_onboarding(self):
        self.ensure_one()
        record = self.env['hcm.onboarding'].sudo()._ensure(self)
        return self._hcm_action(self.env._('Masuk Kerja'), 'hcm.onboarding', view_mode='form', res_id=record.id)

    def action_hcm_offboarding(self):
        self.ensure_one()
        record, person = self.env['hcm.offboarding'].search([('employee_id', '=', self.id), ('state', 'in', ('draft', 'scheduled'))], limit=1), self.sudo()
        action = self._hcm_action(self.env._('Keluar Kerja'), 'hcm.offboarding', view_mode='form', res_id=record.id)
        end = person.contract_date_end or not person.active and person.departure_id.departure_date       # hari terakhirnya sudah tercatat
        if not record and end and end < fields.Date.context_today(self):
            action['context'] = {**action['context'], 'default_dismissal_date': end}
        return action

    def action_new_departure(self):
        """“Akhir Kerja Sama” membuka proses yang sama, supaya pekerjaannya tidak tertinggal."""
        self.ensure_one()
        if self.departure_id and not self.env['hcm.offboarding'].search_count([('employee_id', '=', self.id), ('state', 'in', ('draft', 'scheduled'))]):
            return super().action_new_departure()
        return {**self.action_hcm_offboarding(), 'views': [(False, 'form')]}

    def _hcm_department_head(self):
        """Kepala departemennya, atau kepala departemen di atasnya bila ia sendiri yang memimpin."""
        department = self.sudo().department_id
        while department and (not department.manager_id.active or department.manager_id == self):
            department = department.parent_id
        return department.manager_id.sudo(self.env.su)

    def _hcm_superior(self, without=None, with_account=False):
        """Atasan terdekat yang masih bekerja. `without`: yang ikut keluar bersamaan."""
        self.ensure_one()
        person, seen, gone = self.sudo(), self.sudo(), (without or self.browse()).sudo()
        while person.parent_id and person.parent_id not in seen:
            person = person.parent_id
            seen |= person
            if person.active and person not in gone and (not with_account or person.user_id.active):
                return person.sudo(self.env.su)
        return self.browse()

    def action_archive(self):
        """Bawahannya naik ke atasan di atasnya, bukan kehilangan atasan."""
        leaving = self.filtered('active')
        for person in leaving:
            heir = person._hcm_superior(without=leaving)
            if heir:
                (self.env['hr.employee'].sudo().search([('parent_id', '=', person.id)]) - leaving.sudo() - heir.sudo()).write({'parent_id': heir.id})
        return super().action_archive()

    def action_hcm_bank_change(self):
        self.ensure_one()
        return self._hcm_action(self.env._('Ajukan Ubah Rekening'), 'hcm.bank.change', view_mode='form', target='new', views=[(False, 'form')])


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    technical_usage = fields.Selection(selection_add=[('hcm_probation', 'Tinjauan Masa Percobaan'), ('hcm_document', 'Masa Berlaku Dokumen'), ('hcm_asset', 'Pengembalian Aset'),
                                                      ('hcm_onboarding', 'Masuk Kerja'), ('hcm_bank', 'Perubahan Rekening'), ('hcm_pay', 'Data Gaji'),
                                                      ('hcm_account', 'Permintaan Akun')])
