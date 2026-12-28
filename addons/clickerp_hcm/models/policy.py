"""Kebijakan SDM: satu baris per perusahaan, dipakai semua modul SDM. Panduan Pengaturan adalah tampilan lain dari baris yang sama, bukan salinannya."""
import re

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

STEPS = [('privacy', 'Data Pribadi'), ('bank', 'Rekening'), ('document', 'Dokumen dan Kontrak'), ('onboarding', 'Masuk Kerja'),
         ('offboarding', 'Keluar Kerja'), ('done', 'Ringkasan')]
# kemampuan → awalan kolom pemegang hak di kebijakan
CONFIGURABLE = {'view_sensitive_pii': 'pii', 'view_medical': 'medical', 'approve_bank_change': 'bank'}
FIXED = {'manage_core_hr': 'hr.group_hr_user', 'manage_assets': 'hr.group_hr_user', 'manage_policies': 'hr.group_hr_manager', 'view_audit_logs': 'hr.group_hr_manager'}


def day_list(text):
    return sorted({int(n) for n in re.findall(r'\d+', text or '')}, reverse=True)


class HcmPolicy(models.Model):
    _name = 'hcm.policy'
    _description = 'Kebijakan SDM'
    _inherit = ['mail.thread']
    _rec_name = 'company_id'

    def _groups(*xmlids):
        return lambda self: [g.id for x in xmlids if (g := self.env.ref(x, raise_if_not_found=False))]

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    setup_step = fields.Selection(STEPS, 'Langkah', default='privacy', required=True)
    setup_done = fields.Boolean('Sudah Ditinjau', copy=False, tracking=True)
    setup_summary = fields.Html('Ringkasan', compute='_compute_setup_summary', sanitize=False)

    # Data pribadi
    pii_group_ids = fields.Many2many('res.groups', 'hcm_policy_pii_group_rel', string='Peran yang Boleh Membuka Data Pribadi', default=_groups('hr.group_hr_user'), tracking=True,
                                     help='KTP, NPWP, paspor, telepon, alamat, dan email pribadi, serta kontak darurat. Yang lain hanya melihat samarannya. Setiap kali dibuka tercatat di Jejak Akses.')
    pii_user_ids = fields.Many2many('res.users', 'hcm_policy_pii_user_rel', string='Orang Tertentu', domain="[('share', '=', False)]", tracking=True)
    medical_group_ids = fields.Many2many('res.groups', 'hcm_policy_medical_group_rel', string='Peran yang Boleh Membuka Dokumen Medis', default=_groups('hr.group_hr_manager'), tracking=True)
    medical_user_ids = fields.Many2many('res.users', 'hcm_policy_medical_user_rel', string='Orang Tertentu untuk Medis', domain="[('share', '=', False)]", tracking=True)
    reveal_reason = fields.Boolean('Wajib Menulis Alasan', tracking=True, help='Bila menyala, alasan ditanyakan setiap kali data pribadi dibuka.')
    reveal_seconds = fields.Integer('Lama Ditampilkan (detik)', default=30, required=True)

    # Rekening
    bank_dual = fields.Boolean('Perubahan Rekening Harus Disetujui', default=True, tracking=True,
                               help='Bila menyala, rekening gaji hanya berubah lewat pengajuan yang disetujui orang lain.')
    bank_group_ids = fields.Many2many('res.groups', 'hcm_policy_bank_group_rel', string='Peran yang Menyetujui Rekening',
                                      default=_groups('hr.group_hr_manager', 'account.group_account_manager'), tracking=True,
                                      help='Cukup salah satu yang menyetujui. Pengaju dan pemilik rekening tidak bisa menyetujui pengajuannya sendiri.')
    bank_user_ids = fields.Many2many('res.users', 'hcm_policy_bank_user_rel', string='Orang Tertentu untuk Rekening', domain="[('share', '=', False)]", tracking=True)
    bank_self = fields.Boolean('Karyawan Boleh Mengajukan Sendiri', default=True, tracking=True)
    bank_proof = fields.Boolean('Bukti Rekening Wajib', tracking=True, help='Foto buku tabungan atau tangkapan layar aplikasi bank.')

    # Dokumen, kontrak, masa percobaan
    reminder_days = fields.Char('Ingatkan Sebelum Habis (hari)', default='60, 30, 7', required=True, tracking=True, help='Berlaku untuk dokumen dan kontrak. Pisahkan dengan koma.')
    reminder_user_id = fields.Many2one('res.users', 'Penerima Pengingat', domain="[('share', '=', False)]", tracking=True,
                                       help='Kosong berarti penanggung jawab SDM yang tertulis di data karyawannya. Bila akunnya tidak aktif, pengingatnya ke Manajer SDM.')
    reminder_now = fields.Char('Yang Sekarang Menerima', compute='_compute_reminder_now', compute_sudo=True)
    probation_months = fields.Integer('Lama Masa Percobaan (bulan)', default=3, required=True, tracking=True, help='Dipakai mengisi akhir masa percobaan karyawan tetap baru. 0 berarti tanpa masa percobaan.')
    probation_days = fields.Char('Tinjau Masa Percobaan Hari ke-', default='30, 60, 90', tracking=True, help='Atasan diingatkan pada hari-hari ini sejak mulai bekerja.')
    pkwt_max_years = fields.Integer('Batas Lama Kontrak PKWT (tahun)', default=5, required=True, tracking=True, help='Termasuk perpanjangannya. Hanya peringatan, tidak menghalangi.')
    manager_other_company = fields.Boolean('Atasan Boleh dari Perusahaan Lain', tracking=True)
    code_prefix = fields.Char('Awalan Kode Karyawan', default='K', tracking=True)

    # Masuk dan keluar
    onboarding_auto = fields.Boolean('Buat Daftar Masuk Kerja Otomatis', default=True, tracking=True, help='Dibuat saat karyawan baru disimpan.')
    onboarding_days = fields.Integer('Target Selesai (hari)', default=14, required=True, tracking=True)
    onboarding_step_ids = fields.One2many('hcm.onboarding.step', 'policy_id', string='Langkah Masuk Kerja', copy=True)
    asset_rule = fields.Selection([('block', 'Tahan penyelesaian sampai aset kembali'), ('warn', 'Ingatkan saja')], 'Aset Belum Kembali', default='block', required=True, tracking=True,
                                  help='Akses akun tetap berakhir tepat waktu pada kedua pilihan. Manajer SDM bisa melepas kewajiban satu aset dengan alasan tertulis.')
    impact_rule = fields.Selection([('block', 'Semua serah terima harus diputuskan dulu'), ('warn', 'Ingatkan saja')], 'Pekerjaan yang Ditinggalkan', default='warn', required=True, tracking=True)
    final_handover = fields.Boolean('Alihkan Sisanya pada Hari Terakhir', default=True, tracking=True,
                                    help='Pekerjaan yang belum diputuskan atau baru masuk ikut berpindah ke penerimanya tepat sebelum akunnya ditutup. Yang ditandai Dibiarkan tidak disentuh.')
    offboarding_days = fields.Integer('Jarak Pemberitahuan (hari)', default=30, required=True, tracking=True, help='Dipakai mengisi hari terakhir saat pengunduran diri dicatat.')

    # Sandi data pribadi (berlaku untuk seluruh database)
    vault_state = fields.Selection([('off', 'Belum bersandi'), ('ready', 'Kunci siap, belum diaktifkan'), ('on', 'Bersandi'), ('locked', 'Terkunci: kunci tidak terpasang')],
                                   'Penyimpanan Data Pribadi', compute='_compute_vault')
    vault_note = fields.Char('Keterangan Penyimpanan', compute='_compute_vault')
    vault_old = fields.Integer(compute='_compute_vault')

    _company_unique = models.Constraint('unique(company_id)', 'Perusahaan ini sudah punya Kebijakan SDM.')
    _numbers = models.Constraint('CHECK(reveal_seconds BETWEEN 5 AND 300 AND probation_months BETWEEN 0 AND 12 AND pkwt_max_years >= 1 AND onboarding_days >= 1 AND offboarding_days >= 0)',
                                 'Periksa angkanya: lama ditampilkan 5–300 detik, masa percobaan 0–12 bulan, dan jumlah hari tidak boleh negatif.')

    @api.depends('company_id')
    def _compute_display_name(self):
        for policy in self:
            policy.display_name = self.env._('Kebijakan SDM %s', policy.company_id.name or '')

    def _compute_vault(self):
        vault = self.env['hcm.vault']
        state, totals = vault._state(), vault._count()
        note = {
            'off': self.env._('Data pribadi tersamar di layar, tetapi di database belum bersandi. Minta pengelola server memasang kunci HCM_ENCRYPTION_KEY.'),
            'ready': self.env._('Kunci sudah terpasang. %s data akan disandikan saat diaktifkan.', totals['plain']),
            'on': self.env._('%s data tersimpan bersandi.', totals['current'] + totals['old']),
            'locked': self.env._('Data pribadi tidak bisa dibuka atau diubah sampai kuncinya dipasang kembali.')}[state]
        if state == 'on' and totals['old']:
            note += ' ' + self.env._('%s di antaranya masih memakai kunci lama.', totals['old'])
        if state == 'on' and totals['plain']:
            note += ' ' + self.env._('%s data belum bersandi.', totals['plain'])
        for policy in self:
            policy.vault_state, policy.vault_note, policy.vault_old = state, note, totals['old'] + totals['plain'] if state == 'on' else 0

    @api.constrains('reminder_days', 'probation_days')
    def _check_days(self):
        for policy in self:
            for text in (policy.reminder_days, policy.probation_days):
                if text and not re.fullmatch(r'\s*\d{1,3}(\s*,\s*\d{1,3})*\s*,?\s*', text):
                    raise ValidationError(self.env._('Tulis hari sebagai angka yang dipisahkan koma, misalnya 60, 30, 7. Yang tertulis: “%s”.', text))
            if not day_list(policy.reminder_days):
                raise ValidationError(self.env._('Isi sedikitnya satu hari pengingat.'))

    @api.constrains('bank_dual', 'bank_group_ids', 'bank_user_ids')
    def _check_bank_approver(self):
        for policy in self:
            if policy.bank_dual and not (policy.bank_group_ids or policy.bank_user_ids):
                raise ValidationError(self.env._('Pilih siapa yang menyetujui perubahan rekening, atau matikan persetujuannya.'))

    @api.model_create_multi
    def create(self, vals_list):
        policies = super().create(vals_list)
        for policy in policies.filtered(lambda p: not p.onboarding_step_ids):
            policy.sudo().onboarding_step_ids = [(0, 0, vals) for vals in self.env['hcm.onboarding.step']._defaults()]
        policies._sync_company()
        return policies

    def write(self, vals):
        res = super().write(vals)
        if 'reminder_days' in vals:
            self._sync_company()
        return res

    def _sync_company(self):
        """Pengingat kontrak bawaan memakai ambang terjauh yang sama, supaya tidak ada dua angka yang berbeda."""
        for policy in self:
            policy.company_id.sudo().contract_expiration_notice_period = max(day_list(policy.reminder_days))

    # ------------------------------------------------------------------ penerima pengingat
    @staticmethod
    def _can_be_told(user):
        return bool(user and user.active and not user.share and not user._is_superuser())

    def _hr_managers(self):
        """Manajer SDM perusahaan ini. Administrator sistem ditaruh terakhir, karena haknya ikut tanpa memegang pekerjaannya."""
        self.ensure_one()
        users = self.env.ref('hr.group_hr_manager').sudo().all_user_ids.filtered(lambda u: self._can_be_told(u) and self.company_id in u.company_ids)
        return users.sorted(lambda u: (u.has_group('base.group_system'), u.id))

    @api.depends('reminder_user_id', 'company_id')
    def _compute_reminder_now(self):
        for policy in self:
            backup = policy._hr_managers()[:1]
            if policy._can_be_told(policy.reminder_user_id):
                policy.reminder_now = policy.reminder_user_id.name
            elif backup:
                policy.reminder_now = self.env._('Penanggung jawab SDM di data karyawan. Bila akunnya tidak aktif: %s', backup.name)
            else:
                policy.reminder_now = self.env._('Penanggung jawab SDM di data karyawan. Belum ada Manajer SDM sebagai cadangan')

    # ------------------------------------------------------------------ dipakai modul lain
    @api.model
    def _for(self, company=None):
        company = company or self.env.company
        policy = self.sudo().search([('company_id', '=', company.id)], limit=1)
        return policy or self.sudo().create({'company_id': company.id})

    @api.model
    def _fill_new_roles(self, *capabilities):
        """Dipanggil saat modul dipasang. Kebijakan yang sudah ada sebelum modulnya tidak mendapat isi bawaan, sehingga tak seorang pun berhak memutuskan."""
        empty = lambda policy, prefix: not (policy[f'{prefix}_group_ids'] or policy[f'{prefix}_user_ids'])
        for policy in self.sudo().search([]):
            names = [f'{prefix}_group_ids' for prefix in map(CONFIGURABLE.get, capabilities) if empty(policy, prefix)]
            if names:
                policy.write({name: value for name, value in self.default_get(names).items() if name in names})       # sekaligus: pemeriksaan pemegang hak membaca semuanya

    @api.model
    def _can(self, capability, company=None, user=None):
        """Satu pintu pemeriksaan hak SDM. Yang bisa diatur dibaca dari kebijakan, sisanya dari peran."""
        user = (user or self.env.user).sudo()
        if user._is_superuser():
            return True
        if capability in FIXED:
            return user.has_group(FIXED[capability])
        prefix, policy = CONFIGURABLE[capability], self._for(company)
        return user in policy[f'{prefix}_user_ids'] or bool(policy[f'{prefix}_group_ids'] & user.all_group_ids)

    def _holders(self, capability):
        """Pengguna aktif pemegang hak di perusahaan kebijakan ini."""
        self.ensure_one()
        prefix, policy = CONFIGURABLE[capability], self.sudo()
        return (policy[f'{prefix}_user_ids'] | policy[f'{prefix}_group_ids'].all_user_ids).filtered(lambda u: u.active and not u.share and policy.company_id in u.company_ids)

    # ------------------------------------------------------------------ layar
    @api.model
    def _open(self, setup=False):
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise UserError(self.env._('Kebijakan SDM hanya bisa dibuka Manajer SDM.'))
        policy = self._for(self.env.company)
        view = self.env.ref('clickerp_hcm.view_policy_setup' if setup else 'clickerp_hcm.view_policy_form')
        return {'type': 'ir.actions.act_window', 'name': self.env._('Panduan Pengaturan SDM') if setup else self.env._('Kebijakan SDM'), 'res_model': self._name,
                'res_id': policy.id, 'views': [(view.id, 'form')], 'view_mode': 'form', 'target': 'new' if setup else 'current'}

    def _step_keys(self):
        """Urutan panduan. Modul tambahan menyisipkan langkahnya di sini."""
        return [key for key, _label in STEPS]

    def _move(self, offset):
        self.ensure_one()
        keys = self._step_keys()
        self.setup_step = keys[max(0, min(len(keys) - 1, keys.index(self.setup_step) + offset))]
        return self._open(setup=True)

    def action_next(self):
        return self._move(1)

    def action_previous(self):
        return self._move(-1)

    def action_open_setup(self):
        self.ensure_one()
        if self.setup_done:
            self.write({'setup_step': self._step_keys()[0]})
        return self._open(setup=True)

    def action_finish_setup(self):
        self.write({'setup_done': True, 'setup_step': self._step_keys()[0]})
        return self._open()

    def _people(self, prefix):
        return ', '.join([*self.sudo()[f'{prefix}_group_ids'].mapped('full_name'), *self.sudo()[f'{prefix}_user_ids'].mapped('name')]) or self.env._('tidak ada')

    def _summary_lines(self):
        """(judul, isi) untuk langkah terakhir panduan."""
        self.ensure_one()
        _ = self.env._
        label = lambda name: dict(self._fields[name]._description_selection(self.env))[self[name]]
        return [
            (_('Data pribadi dibuka oleh'), self._people('pii')), (_('Dokumen medis dibuka oleh'), self._people('medical')),
            (_('Alasan membuka data'), _('wajib ditulis') if self.reveal_reason else _('tidak ditanyakan')),
            (_('Perubahan rekening'), _('disetujui oleh %s', self._people('bank')) if self.bank_dual else _('langsung berlaku tanpa persetujuan')),
            (_('Pengingat masa berlaku'), _('%s hari sebelumnya', self.reminder_days)),
            (_('Masa percobaan'), _('%(months)s bulan, ditinjau hari ke-%(days)s', months=self.probation_months, days=self.probation_days or '-') if self.probation_months else _('tidak dipakai')),
            (_('Masuk kerja'), _('%(steps)s langkah, target %(days)s hari', steps=len(self.onboarding_step_ids), days=self.onboarding_days)),
            (_('Data gaji karyawan baru'), _('diingatkan %s hari sebelum mulai', self.pay_remind_days) if self.pay_remind else _('tidak diingatkan')),
            (_('Aset belum kembali'), label('asset_rule')), (_('Pekerjaan yang ditinggalkan'), label('impact_rule'))]

    @api.depends('setup_step')
    def _compute_setup_summary(self):
        for policy in self:
            rows = Markup().join(Markup('<tr><th class="fw-normal text-muted pe-3">%s</th><td>%s</td></tr>') % line for line in policy._summary_lines())
            policy.setup_summary = Markup('<table class="table table-sm mb-0">%s</table>') % rows

    def action_activate_vault(self):
        if not self.env.user.has_group('base.group_system'):
            raise UserError(self.env._('Sandi data pribadi hanya bisa diaktifkan Administrator.'))
        changed = self.env['hcm.vault'].sudo()._activate()
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'title': self.env._('Data pribadi sudah bersandi'), 'sticky': True,
            'message': self.env._('%s data disandikan. Simpan salinan kuncinya di tempat aman dan terpisah dari cadangan database: tanpa kunci itu datanya tidak bisa dibuka lagi.', changed),
            'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}
