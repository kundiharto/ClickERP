"""Siap digaji: isian yang menentukan apakah seseorang ikut pay run, dan jumlahnya benar, disebut dan diisi sebelum hari gajian."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_payroll_id.models.hr_version import PTKP_STATUS

from .secret_char import SecretChar

HR, MANAGER = 'hr.group_hr_user', 'hr.group_hr_manager'
MANAGER_GAPS = {'wage', 'structure'}        # hanya Manajer SDM yang bisa mengisinya


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    hcm_bank_change_ids = fields.One2many('hcm.bank.change', 'employee_id', groups=HR)
    hcm_pay_missing = fields.Char('Belum Siap Digaji', compute='_compute_hcm_pay', compute_sudo=True, groups=HR, help='Isian yang masih kosong dan memengaruhi gajinya.')
    hcm_pay_ready = fields.Boolean('Siap Digaji', compute='_compute_hcm_pay', search='_search_hcm_pay_ready', compute_sudo=True, groups=HR)

    @api.depends('active', 'parent_id', 'child_ids', 'bank_account_ids', 'hcm_bank_change_ids.state', 'version_ids.contract_date_start', 'version_ids.structure_type_id', 'version_ids.wage',
                 'version_ids.hourly_wage', 'version_ids.wage_type', 'version_ids.employee_type_id', 'version_ids.l10n_id_has_npwp', 'version_ids.l10n_id_npwp', 'version_ids.identification_id')
    def _compute_hcm_pay(self):
        for employee in self:
            gaps = employee._hcm_pay_gaps()
            employee.hcm_pay_missing = ', '.join(gaps.values()) or False
            employee.hcm_pay_ready = not gaps

    def _search_hcm_pay_ready(self, operator, value):
        if operator != 'in':
            return NotImplemented
        return [('id', 'in', self.sudo().search([]).filtered(lambda e: e.hcm_pay_ready in value).ids)]

    def _hcm_pay_gaps(self):
        """{kode: sebutannya} dari isian yang masih kosong."""
        self.ensure_one()
        _, person = self.env._, self.sudo()
        version, gaps = person.current_version_id, {}
        if not person.active or version.employee_type_id.hcm_kind == 'freelance' and not version.contract_date_start:
            return gaps
        filled = lambda name: bool(version._fields[name]._raw(version))      # cukup tahu ada isinya, tanpa membuka sandinya
        if not person.parent_id and not person.child_ids:
            gaps['manager'] = _('atasan')
        if not version.contract_date_start:
            gaps['contract'] = _('tanggal mulai kontrak')
        if not version.structure_type_id:
            gaps['structure'] = _('kategori gaji')
        if not version._get_contract_wage():
            gaps['wage'] = _('gaji')
        if version.l10n_id_has_npwp and not filled('l10n_id_npwp') and not filled('identification_id'):
            gaps['tax'] = _('NPWP / NIK')
        if not person.primary_bank_account_id:
            waiting = 'pending_verification' in person.hcm_bank_change_ids.mapped('state')
            gaps['bank'] = _('rekening (menunggu diperiksa)') if waiting else _('rekening')
        return gaps

    def action_hcm_pay_setup(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Siapkan Penggajian %s', self.name), 'res_model': 'hcm.pay.setup', 'view_mode': 'form', 'views': [(False, 'form')],
                'target': 'new', 'context': {'default_employee_id': self.id}}

    def _hcm_pay_task(self, user):
        """Satu tugas terbuka per karyawan. Isinya mengikuti yang masih kosong, dan diingatkan lagi bulan berikutnya bila belum juga lengkap."""
        self.ensure_one()
        missing, today = ', '.join(self._hcm_pay_gaps().values()), self.env['hcm.reminder']._today(self.company_id)
        return self.env['hcm.reminder']._remind(
            self, self, user, f'pay:{self.id}:{today:%Y%m}:{missing}', self.env._('Lengkapi data gaji %(name)s: %(missing)s.', name=self.name, missing=missing),
            max(self.sudo().contract_date_start or today, today), 'hcm_pay')

    # ------------------------------------------------------------------ akun
    def _hcm_ask_account(self):
        """Bagian SDM tidak bisa membuat akun, jadi permintaannya masuk ke daftar tugas pembuat akun."""
        self.ensure_one()
        _, person = self.env._, self.sudo()
        if not person.work_email:
            raise UserError(_('Isi dulu email kerja %s di data karyawannya. Email itu menjadi nama masuknya.', person.name))
        task = person.activity_ids.filtered(lambda a: a.technical_usage == 'hcm_account')[:1]
        if not task:
            maker = self.env['hcm.policy']._for(person.company_id)._account_maker()
            if not maker:
                raise guide_error(self.env, _('Belum ada yang bisa membuatkan akun. Isi Pembuat Akun di Karyawan ▸ Konfigurasi ▸ Kebijakan SDM, tab Masuk Kerja.'),
                                  'clickerp_hcm.action_policy', _('Buka Kebijakan SDM'))
            task = person.activity_schedule('mail.mail_activity_data_todo', user_id=maker.id, technical_usage='hcm_account', summary=_(
                'Buatkan akun untuk %(name)s (%(email)s), jabatan %(job)s.', name=person.name, email=person.work_email, job=person.job_id.name or '-'))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'message': _('Permintaan akun sudah masuk ke daftar tugas %s.', task.user_id.name), 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def write(self, vals):
        res = super().write(vals)
        if vals.get('user_id'):
            self.sudo().activity_ids.filtered(lambda a: a.technical_usage == 'hcm_account').unlink()
        return res

    def action_send_invitation(self):
        """Akunnya bisa jadi walau emailnya gagal. Kegagalan itu ditunjukkan, bukan ditulis sudah terkirim."""
        self.ensure_one()
        result = super().action_send_invitation()
        if self.sudo().user_id.partner_id.signup_type:      # inti membatalkan tanda ini bila emailnya gagal keluar
            return result
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'danger', 'sticky': True,
            'message': self.env._('Undangan %s belum terkirim, tetapi akunnya sudah jadi. Periksa %%s, lalu klik Diundang untuk mengirim ulang, atau pilih Salin Link Undangan dan kirim lewat chat.', self.name.replace('%', '%%')),
            'links': [{'label': self.env._('server email'), 'url': '/odoo/action-base.action_ir_mail_server_list'}],
            'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}


class HcmPolicy(models.Model):
    _inherit = 'hcm.policy'

    account_user_id = fields.Many2one('res.users', 'Pembuat Akun', domain="[('share', '=', False)]", tracking=True,
                                      help='Penerima permintaan akun untuk karyawan baru. Kosong berarti administrator pertama yang bisa membuka data karyawan.')

    pay_remind = fields.Boolean('Ingatkan Data Gaji yang Kosong', default=True, tracking=True, help='Karyawan baru yang data gajinya belum lengkap menjadi tugas SDM sebelum ia mulai bekerja.')
    pay_remind_days = fields.Integer('Diingatkan Sebelum Mulai (hari)', default=7, required=True, tracking=True)

    _pay_numbers = models.Constraint('CHECK(pay_remind_days >= 0)', 'Jumlah hari pengingat data gaji tidak boleh minus.')

    def _account_maker(self):
        self.ensure_one()
        admins = self.env.ref('base.group_erp_manager').sudo().all_user_ids.sorted('id')
        able = (self.sudo().account_user_id | admins).filtered(lambda u: u.active and not u.share and not u._is_superuser() and u.has_group('base.group_erp_manager') and u.has_group(HR)
                                                               and self.company_id in u.company_ids)
        return able[:1]


class HcmReminder(models.Model):
    _inherit = 'hcm.reminder'

    @api.model
    def _radar_steps(self):
        return [*super()._radar_steps(), self._radar_pay]

    def _radar_pay(self, policy):
        """Karyawan yang baru atau segera mulai. Yang lama tidak diingatkan satu per satu; mereka disebut saat pay run dibuat."""
        today, Employee = self._today(policy.company_id), self.env['hr.employee'].sudo()
        mine = [('company_id', '=', policy.company_id.id)]
        done = Employee.search([*mine, ('activity_ids.technical_usage', '=', 'hcm_pay')]).filtered('hcm_pay_ready')
        done.activity_ids.filtered(lambda a: a.technical_usage == 'hcm_pay').unlink()
        if not policy.pay_remind:
            return
        until = today + timedelta(days=policy.pay_remind_days)
        soon = Employee.search([*mine, ('contract_date_start', '>=', today - timedelta(days=45)), ('contract_date_start', '<=', until)])
        soon |= self.env['hcm.onboarding'].sudo().search([*mine, ('state', '=', 'open'), ('date_start', '<=', until)]).employee_id.filtered(lambda e: not e.contract_date_start)
        for employee in soon.filtered(lambda e: e.active and not e.hcm_pay_ready):
            employee._hcm_pay_task(self._receiver(employee, policy))


class HcmPaySetup(models.TransientModel):
    """Satu jendela untuk semua yang memengaruhi gaji pertama, menggantikan empat tab dan satu pengajuan terpisah."""
    _name = 'hcm.pay.setup'
    _description = 'Siapkan Penggajian'

    employee_id = fields.Many2one('hr.employee', 'Karyawan', required=True, readonly=True, ondelete='cascade')
    company_id = fields.Many2one(related='employee_id.company_id')
    currency_id = fields.Many2one(related='company_id.currency_id')
    missing = fields.Char('Yang Masih Kosong', related='employee_id.hcm_pay_missing')
    paid_before = fields.Boolean(compute='_compute_paid_before', compute_sudo=True)
    parent_id = fields.Many2one('hr.employee', 'Atasan')
    parent_hint = fields.Boolean(compute='_compute_parent_hint')
    contract_date_start = fields.Date('Mulai Kontrak')
    contract_date_end = fields.Date('Akhir Kontrak')
    employee_type_id = fields.Many2one('hr.employee.type', 'Jenis Perjanjian', groups=MANAGER)
    structure_type_id = fields.Many2one('hr.payroll.structure.type', 'Kategori Gaji', groups=MANAGER)
    wage_type = fields.Selection(related='structure_type_id.wage_type', groups=MANAGER)
    wage = fields.Monetary('Gaji Dasar', groups=MANAGER)
    hourly_wage = fields.Monetary('Gaji Per Jam', groups=MANAGER)
    l10n_id_ptkp = fields.Selection(PTKP_STATUS, 'Status PTKP', groups=MANAGER, help='Menentukan pajak yang dipotong tiap bulan. Tanyakan status dan jumlah tanggungannya ke orangnya.')
    need_tax = fields.Boolean(compute='_compute_need_bank', compute_sudo=True)
    nik = SecretChar('NIK', copy=False, help='Cukup untuk pajaknya; NPWP bisa menyusul.')
    need_bank = fields.Boolean(compute='_compute_need_bank', compute_sudo=True)
    bank_dual = fields.Boolean(compute='_compute_need_bank', compute_sudo=True)
    proof_required = fields.Boolean(compute='_compute_need_bank', compute_sudo=True)
    bank_name = fields.Char('Nama Bank')
    account_number = SecretChar('Nomor Rekening', copy=False)
    holder_name = fields.Char('Atas Nama')
    proof = fields.Binary('Bukti Rekening')
    proof_name = fields.Char()

    @api.model
    def _own_fields(self):
        """Isian milik data karyawan yang boleh diubah pengguna ini."""
        names = ['parent_id', 'contract_date_start', 'contract_date_end']
        return names + ['employee_type_id', 'structure_type_id', 'wage', 'hourly_wage', 'l10n_id_ptkp'] if self.env.user.has_group(MANAGER) else names

    @api.model
    def default_get(self, fields):
        values = super().default_get(fields)
        person = self.env['hr.employee'].browse(values.get('employee_id') or self.env.context.get('default_employee_id'))
        if person:
            for name in set(self._own_fields()) & set(fields):
                value = person[name]
                values[name] = value.id if isinstance(value, models.BaseModel) else value
            if 'parent_id' in fields and not values.get('parent_id') and not person.child_ids:
                values['parent_id'] = person._hcm_department_head().id
            if 'contract_date_start' in fields and not values.get('contract_date_start'):
                values['contract_date_start'] = person.hcm_onboarding_ids.filtered(lambda o: o.state == 'open')[:1].date_start
            if 'holder_name' in fields:
                values['holder_name'] = person.name
        return values

    @api.depends('employee_id')
    def _compute_paid_before(self):
        for setup in self:
            setup.paid_before = bool(self.env['hr.payslip'].search_count([('employee_id', '=', setup.employee_id.id), ('state', 'in', ('validated', 'paid'))], limit=1))

    @api.depends('employee_id', 'parent_id')
    def _compute_parent_hint(self):
        for setup in self:
            setup.parent_hint = bool(setup.parent_id and not setup.employee_id.parent_id and setup.parent_id == setup.employee_id._hcm_department_head())

    @api.depends('employee_id')
    def _compute_need_bank(self):
        for setup in self:
            person, policy = setup.employee_id, self.env['hcm.policy']._for(setup.company_id)
            setup.need_bank = not person.primary_bank_account_id and 'pending_verification' not in person.hcm_bank_change_ids.mapped('state')
            setup.need_tax = 'tax' in person._hcm_pay_gaps()
            setup.bank_dual, setup.proof_required = policy.bank_dual, policy.bank_proof

    def action_save(self):
        self.ensure_one()
        _, person = self.env._, self.employee_id
        names = ['parent_id'] if self.paid_before else self._own_fields()        # gaji yang sudah pernah dibayar diubah sebagai kenaikan, bukan ditimpa
        vals = {}
        for name in names:
            new, old = self[name], person[name]
            if new != old:
                vals[name] = new.id if isinstance(new, models.BaseModel) else new
        if self.need_tax and self.sudo().nik:
            vals['identification_id'] = self.sudo().nik
        if vals:
            person.write(vals)
        if self.need_bank:
            self._ask_bank()
        person.invalidate_recordset(['hcm_pay_missing', 'hcm_pay_ready'])
        gaps = person._hcm_pay_gaps()
        passed = self._pass_on(gaps)
        message = _('%s siap digaji.', person.name) if not gaps else _('Tersimpan. Yang masih kosong: %s.', ', '.join(gaps.values()))
        if passed:
            message += ' ' + _('Bagian gajinya sudah masuk ke daftar tugas %s.', passed.name)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'warning' if gaps else 'success', 'message': message, 'next': {'type': 'ir.actions.act_window_close'}}}

    def _ask_bank(self):
        number, bank = self.sudo().account_number, (self.bank_name or '').strip()
        if not number and not bank:
            return
        if not (number and bank):
            raise UserError(self.env._('Isi nama bank dan nomor rekeningnya, atau kosongkan keduanya dulu.'))
        change = self.env['hcm.bank.change'].create({'employee_id': self.employee_id.id, 'bank_name': bank, 'account_number': number, 'holder_name': self.holder_name or self.employee_id.name,
                                                     'proof': self.proof, 'proof_name': self.proof_name, 'reason': self.env._('Rekening pertama')})
        change.action_submit()

    def _pass_on(self, gaps):
        """Yang tidak bisa diisi Staf SDM diteruskan ke Manajer SDM, tanpa perlu menghubunginya sendiri."""
        if not MANAGER_GAPS & gaps.keys() or self.env.user.has_group(MANAGER):
            return False
        person, policy = self.employee_id.sudo(), self.env['hcm.policy']._for(self.company_id)
        managers = policy._hr_managers()
        user = ((policy.reminder_user_id | person.hr_responsible_id) & managers | managers)[:1]
        if user:
            person._hcm_pay_task(user)
        return user


class HrPayslipRunWizard(models.TransientModel):
    _inherit = 'hr.payslip.run.wizard'

    unready_note = fields.Text('Belum Siap Digaji', compute='_compute_unready')

    def _unready(self):
        """{'out': tidak dibuatkan slip, 'zero': slipnya nol, 'bank': tidak ikut berkas transfer} untuk periode ini."""
        Employee = self.env['hr.employee'].sudo()
        groups = {'out': Employee, 'zero': Employee, 'bank': Employee}
        if not (self.date_start and self.date_end):
            return groups
        for person in Employee.search([('company_id', '=', self.env.company.id)]):
            gaps = person._hcm_pay_gaps()
            if not gaps:
                continue
            if 'contract' in gaps:
                first = person.hcm_onboarding_ids.filtered(lambda o: o.state == 'open')[:1].date_start
                if not first or first <= self.date_end:
                    groups['out'] |= person
            elif person._get_versions_with_contract_overlap_with_period(self.date_start, self.date_end):
                for key, code in (('out', 'structure'), ('zero', 'wage'), ('bank', 'bank')):
                    if code in gaps:
                        groups[key] |= person
                        break
        return groups

    @api.depends('date_start', 'date_end')
    def _compute_unready(self):
        _ = self.env._
        texts = {'out': _('Tidak dibuatkan slip karena kontrak atau kategori gajinya kosong: %s.'), 'zero': _('Slipnya akan nol karena gajinya belum diisi: %s.'),
                 'bank': _('Tidak ikut berkas transfer karena belum punya rekening: %s.')}
        for wizard in self:
            wizard.unready_note = '\n'.join(texts[key] % self._few(people) for key, people in wizard._unready().items() if people) or False

    def _few(self, people, limit=5):
        names = ', '.join(people[:limit].mapped('name'))
        return self.env._('%(names)s, dan %(more)s lainnya', names=names, more=len(people) - limit) if len(people) > limit else names

    def action_open_unready(self):
        people = self.env['hr.employee'].union(*(group.sudo(self.env.su) for group in self._unready().values()))
        return {'type': 'ir.actions.act_window', 'name': self.env._('Belum Siap Digaji'), 'res_model': 'hr.employee', 'view_mode': 'list,form',
                'views': [(self.env.ref('clickerp_hcm.view_employee_pay_list').id, 'list'), (False, 'form')], 'domain': [('id', 'in', people.ids)]}
