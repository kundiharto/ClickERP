"""Peran Auditor (hanya baca) dan akun yang berakhir pada tanggalnya.

Setiap pengguna internal bawaannya boleh menulis di banyak tempat (dokumen, pengeluaran, cuti, chat) dan membaca data yang tidak ada hubungannya dengan
pembukuan. Untuk auditor keduanya dibalik di satu tempat, `_access_domain`, yang dilewati semua pemeriksaan hak: tidak ada yang bisa ditulis selain setelan
dirinya sendiri, dan hanya model di daftar `READS` yang terbaca. Modul baru tertutup baginya sampai ditulis di daftar itu.

Jurnal gaji memuat nama dan nilai per karyawan, jadi barisnya disembunyikan dari auditor. Laporan keuangan tetap menghitungnya, sebagai satu jumlah."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessDenied, AccessError, ValidationError
from odoo.fields import Domain
from odoo.tools import SQL
from odoo.tools.misc import format_date

from odoo.addons.clickerp_guide.navigation import guide_note

AUDITOR = 'clickerp_roles.role_auditor'
DAYS, NOTICE = ('clickerp_roles.auditor_access_days', 90), ('clickerp_roles.access_notice_days', 7)

# Kerangka aplikasi: menu, tampilan, mitra, mata uang, riwayat dokumen yang memang boleh ia buka, dan bantuan.
FRAME = ('ir.', 'res.', 'base.', 'bus.', 'web_tour.', 'report.', 'mail.', 'discuss.', 'uom.', 'barcode.', 'digest.', 'iap.', 'auth.', 'auth_', 'onboarding.', 'spreadsheet.dashboard')
BOOKS = ('account.', 'clickerp.tax.', 'clickerp.budget', 'clickerp.closing', 'clickerp.documents.', 'l10n_id_efaktur_coretax.')
READS = {'clearing.label', 'clickerp.change.log', 'clickerp.change.seal', 'clickerp.change.rule', 'clickerp.bad.debt', 'clickerp.bank.import.batch', 'clickerp.followup.line', 'clickerp.petty.count', 'clickerp.guide.rule', 'portal.entry',
         'product.product', 'product.template', 'product.category', 'product.template.attribute.value', 'product.attribute', 'product.attribute.value', 'product.template.attribute.line',
         'payment.provider', 'payment.method', 'website'}
CLOSED = {'account.analytic.line', 'account.batch.payment', 'account.full.reconcile', 'mail.call.artifact', 'mail.canned.response', 'mail.guest', 'mail.template'}
# Bukan data bisnis: setelan layarnya, filternya sendiri, dan pengaman masuknya sendiri. Batas "miliknya sendiri" berasal dari aturan inti.
OWN = {'res.users', 'res.partner', 'res.users.settings', 'res.users.settings.embedded.action', 'res.users.settings.volumes', 'ir.filters', 'discuss.channel.member', 'auth.passkey.key'}


# Bukan Domain.FALSE: kerangka layar mencari di tugas, departemen, atau kalender untuk siapa pun. Hasilnya kosong, dan membuka barisnya tetap ditolak.
NOTHING = Domain('id', '<', 0)


# Aplikasi yang tampil baginya, menurut modul pemilik menu utamanya. Aplikasi baru tidak tampil sampai ditulis di sini.
APPS = ('account.', 'clickerp_documents.', 'clickerp_dashboard.', 'clickerp_help.')


# Layar rencana perusahaan, bukan pembukuan yang diperiksa.
PLANS = {'clickerp_cash_forecast'}


def _readable(name):
    return name not in CLOSED and (name in READS or name.startswith(FRAME) or name.startswith(BOOKS))


class Base(models.AbstractModel):
    _inherit = 'base'

    @api.model
    @api.ormcache('operation', 'self.env._access_context')
    def _access_domain(self, operation):
        domain = super()._access_domain(operation)
        if domain.is_false() or not self.env.user._is_auditor():
            return domain
        if self._transient:
            return domain
        if operation != 'read':
            own = Domain('id', '=', self.env.user.partner_id.id) if self._name == 'res.partner' else Domain.TRUE      # nama dan zona waktunya sendiri
            return domain & own if self._name in OWN and (own.is_true() or operation == 'write') else Domain.FALSE
        return domain & self.env['ir.access']._auditor_reads(self._name) if _readable(self._name) else NOTHING


    def has_access(self, operation):
        """Menu, panduan, dan tombol bertanya "boleh membaca model ini?": untuk yang tertutup jawabannya tidak, walau pencariannya hanya kosong."""
        allowed = super().has_access(operation)
        if allowed and operation == 'read' and not self and not self.env.su and not self._transient and not _readable(self._name) and self.env.user._is_auditor():
            return False
        return allowed


class IrAccess(models.Model):
    _inherit = 'ir.access'

    @api.model
    def _auditor_reads(self, name):
        """Batas baris di model yang terbaca auditor."""
        shown = {
            'account.move': [('is_staff_entry', '=', False)],
            'account.move.line': [('move_id.is_staff_entry', '=', False)],
            'account.partial.reconcile': [('debit_move_id.move_id.is_staff_entry', '=', False), ('credit_move_id.move_id.is_staff_entry', '=', False)],
            'account.payment': [('partner_id.is_staff_contact', '=', False)],
            'res.partner.bank': [('partner_id.is_staff_contact', '=', False)],
            'discuss.channel': [('is_member', '=', True)],
            'clickerp.change.log': [('res_model', 'not =like', 'hr.%'), ('res_model', 'not =like', 'hcm.%')],
        }
        return Domain(shown.get(name, Domain.TRUE))

    def _make_model_access_error(self, model_name, operation):
        if operation != 'read' and self.env.user._is_auditor():
            return AccessError(self.env._('Peran Auditor hanya membaca. Bila ada yang perlu diperbaiki, sampaikan kepada bagian Keuangan.'))
        return super()._make_model_access_error(model_name, operation)


class IrUiMenu(models.Model):
    _inherit = 'ir.ui.menu'

    @api.model
    def _visible_menu_ids(self, debug=False):
        """Menu yang isinya pasti kosong bagi auditor tidak ditampilkan, begitu pula induknya bila tidak ada lagi isinya."""
        visible = super()._visible_menu_ids(debug)
        if not self.env.user._is_auditor():
            return visible
        menus, kept = self.sudo().browse(visible), self.sudo().browse()
        for menu in menus.filtered('action'):
            field = {'ir.actions.act_window': 'res_model', 'ir.actions.report': 'model', 'ir.actions.server': 'model_name'}.get(menu.action._name)
            if menu.action._name == 'ir.actions.client' and menu.action.tag in PLANS:
                continue
            model = field and menu.action[field]
            chain = menu
            while chain[-1:].parent_id:
                chain += chain[-1:].parent_id
            app = chain[-1:].get_external_id()[chain[-1:].id]
            if chain <= menus and app.startswith(APPS) and (not model or model in self.env and not self.env[model]._transient and _readable(model)):
                kept |= chain
        return frozenset(kept.ids)


class Forecast(models.AbstractModel):
    _inherit = 'clickerp.forecast'

    @api.model
    def _sees_cash(self):
        return super()._sees_cash() and (self.env.su or not self.env.user._is_auditor())


class MailThread(models.AbstractModel):
    _inherit = 'mail.thread'

    def message_post(self, **kwargs):
        if self and not self.env.su and self._name != 'discuss.channel' and self.env.user._is_auditor():
            raise AccessError(self.env._('Peran Auditor hanya membaca. Sampaikan pertanyaan Anda langsung kepada bagian Keuangan.'))
        return super().message_post(**kwargs)


# ---------------------------------------------------------------------- gaji dan karyawan di pembukuan
class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_staff_contact = fields.Boolean(compute='_compute_is_staff_contact', search='_search_is_staff_contact', groups='base.group_system')

    @api.model
    def _staff_contacts(self):
        return self.env['hr.employee'].sudo().with_context(active_test=False)._search([('work_contact_id', '!=', False)]).subselect(SQL('work_contact_id'))

    def _compute_is_staff_contact(self):
        staff = self.env['hr.employee'].sudo().with_context(active_test=False).search([('work_contact_id', 'in', self.ids)]).work_contact_id
        for partner in self:
            partner.is_staff_contact = partner in staff

    def _search_is_staff_contact(self, operator, value):
        if operator != 'in':
            return NotImplemented
        return [('id', 'in' if True in value else 'not in', self._staff_contacts())]


class AccountMove(models.Model):
    _inherit = 'account.move'

    is_staff_entry = fields.Boolean(compute='_compute_is_staff_entry', search='_search_is_staff_entry', groups='base.group_system',
                                    help='Jurnal slip gaji beserta pembaliknya, dan pembayaran atau jurnal lain atas nama karyawan. Tagihan dan struk atas nama karyawan tidak termasuk.')

    @api.model
    def _staff_entry_domain(self):
        slips = self.env['hr.payslip'].sudo().with_context(active_test=False)._search([('move_id', '!=', False)]).subselect(SQL('move_id'))
        lines = self.env['account.move.line'].sudo().with_context(active_test=False)._search([
            ('partner_id', 'in', self.env['res.partner']._staff_contacts()), ('move_id.move_type', 'not in', ('in_invoice', 'in_receipt'))]).subselect(SQL('move_id'))
        return Domain('id', 'in', slips) | Domain('reversed_entry_id', 'in', slips) | Domain('id', 'in', lines)

    def _compute_is_staff_entry(self):
        found = self.sudo().search(Domain('id', 'in', self.ids) & self._staff_entry_domain())
        for move in self:
            move.is_staff_entry = move._origin in found

    def _search_is_staff_entry(self, operator, value):
        if operator != 'in':
            return NotImplemented
        return self._staff_entry_domain() if True in value else ~self._staff_entry_domain()


class AccountReport(models.Model):
    _inherit = 'account.report'

    @api.model
    def _clickerp_masked_lines(self):
        """Gaji tetap dihitung di laporan auditor, tetapi tanpa nama dan nilai per orangnya."""
        return Domain('move_id.is_staff_entry', '=', True) if self.env.user._is_auditor() else super()._clickerp_masked_lines()


# ---------------------------------------------------------------------- akses berjangka
class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    auditor_access_days = fields.Integer('Lama Akses Auditor (hari)', config_parameter=DAYS[0], default=DAYS[1])
    access_notice_days = fields.Integer('Kabari Sebelum Akses Berakhir (hari)', config_parameter=NOTICE[0], default=NOTICE[1])

    @api.constrains('auditor_access_days', 'access_notice_days')
    def _check_access_days(self):
        if any(not 1 <= settings.auditor_access_days <= 730 or not 0 <= settings.access_notice_days <= 90 for settings in self):
            raise ValidationError(self.env._('Isi lama akses auditor antara 1 dan 730 hari, dan pemberitahuan antara 0 dan 90 hari.'))


class ResUsers(models.Model):
    _inherit = 'res.users'

    access_until = fields.Date('Akses Berakhir', copy=False, help='Hari terakhir akun ini bisa dipakai. Sesudahnya akunnya nonaktif sendiri dan sesi yang terbuka berhenti.')
    access_noticed_for = fields.Date(copy=False, readonly=True)      # tanggal yang sudah dikabarkan; tanggal baru dikabarkan lagi

    def _is_auditor(self):
        return bool(self.id) and self.has_group(AUDITOR)

    @api.model
    def _access_setting(self, setting):
        return self.env['ir.config_parameter'].sudo().get_int(setting[0], setting[1])

    # ------------------------------------------------------------------ aturan perannya
    def _fill_access_until(self):
        """Auditor selalu punya tanggal berakhir. Yang lupa mengisinya mendapat lama bawaan dari Pengaturan."""
        for user in self.sudo().filtered(lambda u: not u.access_until and u._is_auditor()):
            user.access_until = user._access_today() + timedelta(days=self._access_setting(DAYS))

    @api.model_create_multi
    def create(self, vals_list):
        users = super().create(vals_list)
        users._fill_access_until()
        return users

    def write(self, vals):
        auditors = self.filtered(lambda u: u._is_auditor()) if 'access_until' in vals and not vals['access_until'] else self.browse()
        result = super().write(vals)
        if auditors.filtered(lambda u: u._is_auditor()):
            raise ValidationError(self.env._('Akses auditor harus punya tanggal berakhir. Isi Akses Berakhir, atau ganti perannya.'))
        if 'group_ids' in vals:
            self._fill_access_until()
        return result

    @api.constrains('group_ids')
    def _check_auditor_alone(self):
        """Hak peran lain akan membuka yang seharusnya tertutup, atau perannya sendiri terkunci oleh batas auditor."""
        role = self.env.ref(AUDITOR, raise_if_not_found=False)
        if not role:
            return
        for user in self:
            others = (user.sudo().all_group_ids & role.sudo().privilege_id.group_ids) - role
            if role in user.sudo().all_group_ids and others:
                raise ValidationError(self.env._('Peran Auditor tidak digabung dengan peran lain (%s). Buat akun terpisah untuk auditornya.', ', '.join(others.mapped('name'))))

    def _refuse_auditor(self):
        found = self.filtered(lambda u: u._is_auditor())
        if found:
            raise ValidationError(self.env._('%s memegang peran Auditor yang hanya membaca, jadi tidak bisa menjadi penyetuju atau diberi tugas. Pilih orang lain.', ', '.join(found.mapped('name'))))

    # ------------------------------------------------------------------ berakhir
    def _access_today(self):
        return self.sudo().company_id._clickerp_local_day()

    def _access_ended(self):
        """Tanggalnya sudah lewat. Administrator terakhir yang masih bisa masuk tidak pernah ikut terkunci."""
        self.ensure_one()
        user = self.sudo()
        if not user.access_until or user.access_until >= user._access_today():
            return False
        return not user.has_group('base.group_system') or bool(self._access_administrators() - user)

    @api.model
    def _access_administrators(self):
        """Administrator yang masih bisa masuk hari ini."""
        found = self.sudo().search([('all_group_ids', 'in', self.env.ref('base.group_system').id), ('share', '=', False)])
        return found.filtered(lambda u: not u.access_until or u.access_until >= u._access_today())

    def _check_credentials(self, credential, env):
        info = super()._check_credentials(credential, env)
        if self.env.user._access_ended():
            raise AccessDenied(self.env._('Masa akses akun ini sudah berakhir. Minta administrator memperpanjangnya.'))
        return info

    @api.model
    def _check_uid_passwd(self, uid, passwd):
        # Hasil pemeriksaan sandi disimpan di memori, jadi tanggalnya diperiksa terpisah.
        if self.browse(uid)._access_ended():
            raise AccessDenied()
        return super()._check_uid_passwd(uid, passwd)

    def _compute_session_token(self, sid):
        """Token kosong = sesinya dihentikan pada permintaan berikutnya, walau jadwal hariannya belum berjalan."""
        return False if self._access_ended() else super()._compute_session_token(sid)

    @api.model
    def _cron_access_until(self):
        users = self.sudo().search([('access_until', '!=', False), ('share', '=', False)])
        ended = self.browse()
        for user in users:
            if user._access_ended() and user != self.env.user:
                user.active = False
                ended |= user
        if ended:
            self._tell_administrators(self.env._('Akses berakhir: %s', ', '.join(ended.mapped('name'))),
                                      self.env._('Akunnya sudah dinonaktifkan sesuai tanggal Akses Berakhir. Masih diperlukan? Aktifkan lagi di Pengaturan ▸ ClickERP ▸ Pengguna & Peran dan perbarui tanggalnya.'))
        days = self._access_setting(NOTICE)
        soon = (users - ended).filtered(lambda u: days and u.access_noticed_for != u.access_until and u.access_until <= u._access_today() + timedelta(days=days))
        for user in soon:
            user.access_noticed_for = user.access_until
            self._tell_administrators(self.env._('Akses %(name)s berakhir %(day)s', name=user.name, day=format_date(self.env, user.access_until)),
                                      self.env._('Setelah tanggal itu akunnya nonaktif sendiri. Masih diperlukan? Ubah Akses Berakhir di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.'))

    @api.model
    def _tell_administrators(self, subject, body):
        body = guide_note(self.env, body, 'base.action_res_users', self.env._('Buka Pengguna & Peran'), self._access_administrators()[:1])
        admins = self._access_administrators().filtered(lambda u: u.id != self.env.ref('base.user_root').id)
        if admins:
            self.env['mail.thread'].sudo().message_notify(partner_ids=admins.partner_id.ids, subject=subject, body=body)


class ResGroups(models.Model):
    _inherit = 'res.groups'

    def write(self, vals):
        result = super().write(vals)
        role = self.env.ref(AUDITOR, raise_if_not_found=False)
        if 'user_ids' in vals and role and role in self:
            role.sudo().user_ids._fill_access_until()
            role.sudo().user_ids._check_auditor_alone()
        return result


class ResUsersApikeys(models.Model):
    _inherit = 'res.users.apikeys'

    def _check_credentials(self, *, scope, key):
        uid = super()._check_credentials(scope=scope, key=key)
        return uid if uid and not self.env['res.users'].browse(uid)._access_ended() else None


# ---------------------------------------------------------------------- bukan petugas
class ApprovalCategoryApprover(models.Model):
    _inherit = 'clickerp.approval.category.approver'

    @api.constrains('user_id')
    def _check_not_auditor(self):
        self.user_id._refuse_auditor()


class ApprovalApprover(models.Model):
    _inherit = 'clickerp.approval.approver'

    @api.constrains('user_id')
    def _check_not_auditor(self):
        self.user_id._refuse_auditor()


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    @api.constrains('user_id')
    def _check_not_auditor(self):
        self.user_id._refuse_auditor()
