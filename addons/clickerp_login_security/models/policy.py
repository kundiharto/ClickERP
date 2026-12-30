"""Satu halaman untuk semua pilihan. Nilainya tetap disimpan di tempat yang dibaca mesin bawaan, jadi tidak ada pengaturan ganda."""
import math

from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.clickerp_guide.navigation import guide_error

from .res_groups import STEPS

OLD_PASSWORDS = [('off', 'Dibiarkan'), ('remind', 'Diingatkan menggantinya'), ('required', 'Wajib diganti saat masuk')]
# kolom: (parameter, jenis, bawaan, pengali dari satuan di layar)
PARAMS = {
    'password_length': ('auth_password_policy.minlength', 'int', 0, 1),
    'password_mixed': ('clickerp_login.password_mixed', 'bool', False, 1),
    'password_personal': ('clickerp_login.password_personal', 'bool', False, 1),
    'password_old': ('clickerp_login.password_old', 'str', 'off', 1),
    'attempts': ('base.login_cooldown_after', 'int', 5, 1),
    'attempts_wait': ('base.login_cooldown_duration', 'int', 60, 60),
    'session_days': ('sessions.max_inactivity_seconds', 'int', 604800, 86400),
    'device_days': ('auth_totp.trusted_device_age', 'int', 90, 1),
    'email_code': ('clickerp_login.email_code', 'bool', False, 1),
}
SENSITIVE = ('base.group_system', 'clickerp_roles.role_admin', 'clickerp_roles.role_director', 'clickerp_roles.role_finance_manager',
             'clickerp_roles.role_accountant', 'clickerp_roles.role_hr_manager', 'clickerp_roles.role_hr')


class LoginPolicy(models.Model):
    _name = 'clickerp.login.policy'
    _description = 'Keamanan Masuk'
    _inherit = ['mail.thread']

    password_length = fields.Integer('Panjang Minimum', compute='_compute_params', inverse='_inverse_params', help='0 berarti tidak dibatasi.')
    password_mixed = fields.Boolean('Harus Huruf dan Angka', compute='_compute_params', inverse='_inverse_params')
    password_personal = fields.Boolean('Tolak yang Memuat Nama atau Login', compute='_compute_params', inverse='_inverse_params')
    password_old = fields.Selection(OLD_PASSWORDS, 'Kata Sandi Lama yang Lemah', compute='_compute_params', inverse='_inverse_params')
    attempts = fields.Integer('Ditahan Setelah Salah', compute='_compute_params', inverse='_inverse_params', help='0 berarti tidak ditahan.')
    attempts_wait = fields.Integer('Lama Ditahan', compute='_compute_params', inverse='_inverse_params')
    session_days = fields.Integer('Harus Masuk Lagi Setelah Tidak Dipakai', compute='_compute_params', inverse='_inverse_params')
    device_days = fields.Integer('Perangkat Diingat', compute='_compute_params', inverse='_inverse_params',
                                 help='Selama itu kode masuk tidak ditanyakan lagi di perangkat yang sama, bila penggunanya mencentang ingat perangkat.')
    email_code = fields.Boolean('Kode Boleh Lewat Email', compute='_compute_params', inverse='_inverse_params',
                                help='Bagi yang wajib memakai kode tetapi belum menyiapkan aplikasinya. Nyalakan hanya bila email percobaan sudah sampai.')
    rule_ids = fields.One2many('clickerp.login.rule', 'policy_id', 'Aturan per Peran')
    mail_ready = fields.Boolean(compute='_compute_state')
    unprotected_count = fields.Integer('Belum Memakai Kode', compute='_compute_state')
    weak_count = fields.Integer('Kata Sandi Lemah', compute='_compute_state')
    default_admin = fields.Boolean(compute='_compute_state')
    general_rule = fields.Boolean(compute='_compute_state', help='Pengaturan Umum sudah mewajibkan kode masuk, di luar tabel ini.')
    stage = fields.Selection(STEPS, compute='_compute_stage', help='Keadaan peran administrator, direktur, keuangan, dan SDM.')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Keamanan Masuk')

    # ------------------------------------------------------------------ nilai
    def _compute_params(self):
        Param = self.env['ir.config_parameter'].sudo()
        for name, (key, kind, default, factor) in PARAMS.items():
            value = getattr(Param, f'get_{kind}')(key, default)
            self[name] = math.ceil(value / factor) if kind == 'int' else value

    def _inverse_params(self):
        """Dikerjakan di `write`, supaya hanya yang diubah yang ditulis."""

    def _check_chosen(self, chosen):
        """Hanya yang diubah. Nilai yang ditulis di tempat lain tidak menahan halaman ini."""
        limits = {'password_length': (0, 64), 'attempts': (0, 100), 'attempts_wait': (1, 1440), 'session_days': (1, 365), 'device_days': (1, 365)}
        for name in chosen:
            if name in limits and not limits[name][0] <= self[name] <= limits[name][1]:
                raise ValidationError(self.env._('%(label)s diisi antara %(low)s dan %(high)s.', label=self._fields[name].string, low=limits[name][0], high=limits[name][1]))
        if 'email_code' in chosen and self.email_code and not self.env['res.users']._login_mail_server():
            raise guide_error(self.env, self.env._('Email keluar belum disiapkan, jadi kodenya tidak akan sampai. Siapkan server email keluarnya dulu, lalu kirim email percobaan.'),
                              'base.action_ir_mail_server_list', self.env._('Buka Server Email'))

    def write(self, vals):
        chosen = [name for name in PARAMS if name in vals]
        if chosen:
            self.check_access('write')
        before = {name: self._shown(name) for name in chosen}
        res = super().write(vals)
        Param = self.env['ir.config_parameter'].sudo()
        for name in chosen:
            key, kind, _default, factor = PARAMS[name]
            getattr(Param, f'set_{kind}')(key, vals[name] * factor if kind == 'int' else vals[name])
        self.invalidate_recordset(chosen)
        self._check_chosen(chosen)
        self._log([(self._fields[name].string, before[name], self._shown(name)) for name in chosen])
        return res

    def _shown(self, name):
        value, field = self[name], self._fields[name]
        if field.type == 'boolean':
            return self.env._('Ya') if value else self.env._('Tidak')
        return dict(field._description_selection(self.env)).get(value, '') if field.type == 'selection' else str(value)

    def _log(self, changes):
        changes = [c for c in changes if c[1] != c[2]]
        if changes:
            self.message_post(body=Markup('<br/>').join(escape(f'{label}: {old} → {new}') for label, old, new in changes))

    # ------------------------------------------------------------------ keadaan
    def _compute_state(self):
        for rec in self:
            rec.mail_ready = self.env['res.users']._login_mail_server()
            rec.unprotected_count = len(self._people('unprotected'))
            rec.weak_count = len(self._people('weak'))
            rec.default_admin = self._default_admin_password()
            rec.general_rule = bool(self.env['ir.config_parameter'].sudo().get_str('auth_totp.policy'))

    @api.model
    def _people(self, kind):
        people = self.env['res.users'].sudo().search([('share', '=', False)])
        if kind == 'weak':
            return people.filtered('password_weak')
        return people.filtered(lambda u: u.login_protection in ('setup', 'password') and u.login_need != 'off')

    @api.depends('rule_ids.second_step')
    def _compute_stage(self):
        for rec in self:
            steps = set(rec._sensitive_rules().mapped('second_step'))
            rec.stage = 'off' if 'off' in steps or not steps else 'remind' if 'remind' in steps else 'required'

    def _sensitive_rules(self):
        groups = self.env['res.groups'].union(self.env.ref(x, raise_if_not_found=False) or self.env['res.groups'] for x in SENSITIVE)
        return self.rule_ids.filtered(lambda r: r.group_id in groups)

    @api.model
    def _default_admin_password(self):
        """Kata sandi bawaan pemasangan masih dipakai."""
        self.env.cr.execute("SELECT password FROM res_users WHERE login = 'admin' AND active AND password IS NOT NULL")
        stored = self.env.cr.fetchone()
        return bool(stored) and self.env['res.users']._crypt_context().verify('admin', stored[0])

    # ------------------------------------------------------------------ membuka
    @api.model
    def _open(self):
        policy = self.search([], limit=1) or self.create({})
        policy._fill_rules()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Keamanan Masuk'), 'res_model': self._name, 'res_id': policy.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}

    def _fill_rules(self):
        """Satu baris untuk semua karyawan, administrator, dan tiap peran."""
        groups = self.env.ref('base.group_user') | self.env.ref('base.group_system')
        if roles := self.env.ref('clickerp_roles.privilege_roles', raise_if_not_found=False):
            groups |= roles.sudo().group_ids
        self.env['clickerp.login.rule'].create([{'policy_id': self.id, 'group_id': group.id} for group in groups - self.rule_ids.group_id])

    # ------------------------------------------------------------------ susunan siap pakai
    def _preset(self, step):
        self.check_access('write')
        self.ensure_one()
        self._fill_rules()
        stricter = {'password_personal': True}
        if self.password_length < 10:
            stricter['password_length'] = 10
        if self.password_old == 'off':
            stricter['password_old'] = 'remind'
        self.write(stricter)
        for rule in self._sensitive_rules():
            rule.write({**({} if step == 'remind' and rule.second_step == 'required' else {'second_step': step}), **({} if rule.lock_minutes else {'lock_minutes': 30})})

    def action_preset_remind(self):
        self._preset('remind')

    def action_preset_required(self):
        self._preset('required')

    def action_open_unprotected(self):
        self.check_access('read')
        return self._open_users(self._people('unprotected'))

    def action_open_weak(self):
        self.check_access('read')
        return self._open_users(self._people('weak'))

    def _open_users(self, people):
        """Bila tidak ada yang bermasalah, semua orang ditampilkan supaya daftarnya tidak kosong."""
        return {'type': 'ir.actions.act_window', 'name': self.env._('Cara Masuk Karyawan'), 'res_model': 'res.users', 'view_mode': 'list,form',
                'views': [(self.env.ref('clickerp_login_security.view_users_login_list').id, 'list'), (False, 'form')], 'domain': [('id', 'in', people.ids)] if people else [('share', '=', False)]}


CHOICES = ('second_step', 'lock_minutes', 'lock_code', 'logout_hours')


class LoginRule(models.Model):
    _name = 'clickerp.login.rule'
    _description = 'Aturan Masuk per Peran'
    _order = 'sequence, id'

    policy_id = fields.Many2one('clickerp.login.policy', required=True, ondelete='cascade', index=True)
    group_id = fields.Many2one('res.groups', 'Berlaku untuk', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(compute='_compute_sequence', store=True)
    user_count = fields.Integer('Orang', compute='_compute_user_count')
    second_step = fields.Selection(string='Kode Masuk', related='group_id.login_second_step', readonly=False)
    lock_minutes = fields.Integer('Kunci Layar', related='group_id.lock_timeout_inactivity', readonly=False, help='Dalam menit. Setelah tidak dipakai selama itu, layar minta kata sandi lagi. 0 berarti tidak dikunci.')
    lock_code = fields.Boolean('Buka dengan Kode', related='group_id.lock_timeout_inactivity_mfa', readonly=False, help='Membuka kunci layar juga meminta kode masuk, bagi yang sudah menyiapkannya.')
    logout_hours = fields.Integer('Keluar Otomatis', compute='_compute_logout_hours', inverse='_inverse_logout_hours',
                                  help='Dalam jam. Harus masuk lagi setiap selama itu walau sedang dipakai. 0 berarti tidak.')

    _group_unique = models.Constraint('unique(group_id)', 'Peran ini sudah ada di tabel.')

    @api.depends('group_id.sequence')
    def _compute_sequence(self):
        everyone, system = self.env.ref('base.group_user'), self.env.ref('base.group_system')
        for rec in self:
            rec.sequence = {everyone: -2, system: -1}.get(rec.group_id, rec.group_id.sequence)

    @api.depends('group_id')
    def _compute_user_count(self):
        for rec in self:
            rec.user_count = self.env['res.users'].sudo().search_count([('share', '=', False), ('all_group_ids', 'in', rec.group_id.ids)])

    @api.depends('group_id.lock_timeout')
    def _compute_logout_hours(self):
        for rec in self:
            rec.logout_hours = math.ceil(rec.group_id.lock_timeout / 60)

    def _inverse_logout_hours(self):
        for rec in self:
            if rec.logout_hours != math.ceil(rec.group_id.lock_timeout / 60):
                rec.group_id.lock_timeout = rec.logout_hours * 60

    def _check_times(self):
        for rec in self:
            if rec.lock_minutes and not 5 <= rec.lock_minutes <= 1440:
                raise ValidationError(self.env._('Kunci layar paling cepat 5 menit dan paling lama 1440 menit. Isi 0 bila tidak dikunci.'))
            if not 0 <= rec.logout_hours <= 720:
                raise ValidationError(self.env._('Keluar otomatis antara 0 dan 720 jam.'))

    def _state(self):
        steps = dict(STEPS)
        return {rec: (steps.get(rec.second_step), rec.lock_minutes, rec.lock_code, rec.logout_hours) for rec in self}

    def write(self, vals):
        if 'group_id' in vals and any(rec.group_id.id != vals['group_id'] for rec in self):
            raise UserError(self.env._('Perannya tidak bisa diganti. Tambahkan baris baru untuk peran lain.'))
        before = self._state()
        res = super().write(vals)
        self._after_change(before, vals)
        return res

    @api.model_create_multi
    def create(self, vals_list):
        """Baris baru untuk peran yang sudah diatur di tempat lain membawa pilihan yang sudah ada."""
        groups = self.env['res.groups'].browse([vals.get('group_id') for vals in vals_list])
        before = [self.new({'group_id': group.id})._state() for group in groups]
        records = super().create(vals_list)
        for rec, old, vals in zip(records, before, vals_list):
            rec._after_change({rec: next(iter(old.values()))}, vals)
        return records

    def _after_change(self, before, vals):
        self.invalidate_recordset(CHOICES)   # nilainya tersimpan di kelompok, jadi dibaca ulang dari sana
        if 'lock_minutes' in vals or 'logout_hours' in vals:   # yang diatur di tempat lain tidak menahan halaman ini
            self._check_times()
        for rec, new in self._state().items():
            labels = [self._fields[name].string for name in CHOICES]
            shown = [[(self.env._('Ya') if v else self.env._('Tidak')) if isinstance(v, bool) else str(v) for v in values] for values in (before[rec], new)]
            rec.policy_id._log([(f'{rec.group_id._login_label()}, {label}', old, now) for label, old, now in zip(labels, *shown)])

    def unlink(self):
        """Baris yang dihapus tidak boleh meninggalkan aturan yang tidak terlihat lagi."""
        self.write({'second_step': 'off', 'lock_minutes': 0, 'lock_code': False, 'logout_hours': 0})
        return super().unlink()
