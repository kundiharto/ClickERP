"""Nomor yang tersamar saat keluar ke pengguna. Kode server selalu membaca nomor aslinya, jadi faktur, pencocokan, dan cetakan tidak berubah."""
import re

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain
from odoo.tools import SQL

from odoo.addons.clickerp_vault.lib.cipher import DOT, mask

LEAST = 8       # nomor rekening terpendek yang masih dianggap lengkap saat dicari


def clean(value):
    return re.sub(r'[^0-9A-Z]', '', str(value or '').upper())


class SecretNumber(fields.Char):
    """Yang keluar lewat API, ekspor, dan pencarian mengikuti Privasi Kontak. Membaca `record.vat` di server tidak berubah."""
    secret: str | None = None
    _related_secret = property(lambda self: self.secret)        # akun pengguna mewarisi isian kontaknya, jadi samarannya harus ikut

    def _shown(self, value, record):
        if not value or not self.secret or not record.id or DOT in value:
            return value
        owner = record.sudo().partner_id.with_env(record.env) if self.inherited else record
        return mask(value) if owner and owner._secret_hidden() else value

    def convert_to_read(self, value, record, use_display_name=True):
        return self._shown(super().convert_to_read(value, record, use_display_name), record)

    def convert_to_export(self, value, record):
        return self._shown(super().convert_to_export(value, record), record)

    def condition_to_sql(self, table, field_expr, operator, value):
        """Yang tidak melihat nomornya hanya menemukan dengan nomor lengkap. Bila sepotong pun cocok, isinya bisa ditebak angka demi angka."""
        model = table._model
        if operator in ('in', 'not in', 'any!', 'not any!') or not self.secret or model.env['clickerp.partner.privacy']._sees(self.secret):
            return super().condition_to_sql(table, field_expr, operator, value)
        whole, negative = clean(value) if operator.endswith('like') else '', operator in Domain.NEGATIVE_OPERATORS
        if len(whole) < LEAST:
            return SQL('TRUE') if negative else SQL('FALSE')
        found = SQL("regexp_replace(upper(coalesce(%s, '')), '[^0-9A-Z]', '', 'g') = %s", table[field_expr], whole)
        return SQL('NOT (%s)', found) if negative else found


class SecretMixin(models.AbstractModel):
    _name = 'clickerp.secret.number.mixin'
    _description = 'Nomor yang Tersamar'

    privacy_note = fields.Char(compute='_compute_privacy_note')

    @api.model
    def _secret_fields(self):
        return [name for name, field in self._fields.items() if isinstance(field, SecretNumber) and field.secret]

    @api.model
    def _secret_label(self, kind):
        return self.env._('NPWP') if kind == 'npwp' else self.env._('nomor rekening')

    def _secret_kind(self):
        return next(iter({self._fields[name].secret for name in self._secret_fields()}), None)

    def _secret_owner(self):
        return self.sudo()

    def _secret_hidden(self, always=False):
        """Nomor di catatan ini tersamar bagi pengguna sekarang? `always`: juga saat dibaca dengan hak penuh atas namanya."""
        self.ensure_one()
        privacy = self.env['clickerp.partner.privacy']
        if privacy._sees_as(self.env.uid, self.env.company.id, self._secret_kind()) if always else privacy._sees(self._secret_kind()):
            return False
        owner = self._secret_owner()
        return owner.id not in privacy._own_partners() and owner != self.env.user.sudo().partner_id

    @api.depends_context('uid', 'company')
    @api.depends(lambda self: self._secret_source())
    def _compute_privacy_note(self):
        for rec in self:
            real = rec._origin
            rec.privacy_note = self.env._('Tersamar menurut Privasi Kontak. Ketik nomor lengkap untuk menggantinya.') \
                if real.id and real.sudo()[rec._secret_source()[0]] and real._secret_hidden() else False

    @api.model
    def _secret_source(self):
        return ()

    # ------------------------------------------------------------------ masuk
    def _drop_masks(self, vals):
        """Samaran yang dikirim balik bukan perubahan. Samaran yang disunting sebagian tidak bisa ditebak maksudnya, jadi ditolak."""
        out = dict(vals)
        for name in self._secret_fields():
            value = vals.get(name)
            if not isinstance(value, str) or DOT not in value:
                continue
            if not self or any(value != mask(rec.sudo()[name]) for rec in self):
                raise UserError(self.env._('Isi %s masih tersamar. Hapus dulu, lalu ketik nomor lengkapnya.', self._secret_label(self._fields[name].secret)))
            del out[name]
        return out

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self.browse()._drop_masks(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(self._drop_masks(vals))

    def onchange(self, values, field_names, fields_spec):
        """Ditolak di sini dengan kalimat yang jelas, sebelum pemeriksa NPWP membaca sisa angkanya sebagai nomor."""
        kept = self._drop_masks(values)
        changed = [name for name in field_names if name in kept or name not in values]
        return super().onchange(kept, changed, fields_spec) if changed or not field_names else {'value': {}}

    # ------------------------------------------------------------------ pintu lain
    def _refuse_secret(self, name, model=None):
        field = (self if model is None else model)._fields.get(name)
        if isinstance(field, SecretNumber) and field.secret and not self.env['clickerp.partner.privacy']._sees(field.secret):
            raise AccessError(self.env._('Daftarnya tidak bisa dikelompokkan menurut %s, karena nomornya tersamar bagi Anda.', self._secret_label(field.secret)))

    def _read_group_groupby(self, table, groupby_spec):
        self._refuse_secret(re.split(r'[.:]', groupby_spec)[0])
        return super()._read_group_groupby(table, groupby_spec)

    def _read_group_select(self, table, aggregate_spec):
        self._refuse_secret(re.split(r'[.:]', aggregate_spec)[0])
        return super()._read_group_select(table, aggregate_spec)

    def _create_mail_tracking_values(self, initial_value, new_value, col_name, col_info):
        """Riwayat di kontaknya dibaca siapa pun yang boleh membuka kontak itu. Isi lengkapnya ada di Log Perubahan."""
        if col_name in self._secret_fields():
            initial_value, new_value = mask(initial_value), mask(new_value)
        return super()._create_mail_tracking_values(initial_value, new_value, col_name, col_info)


class ResPartner(models.Model):
    _name = 'res.partner'
    _inherit = ['clickerp.secret.number.mixin', 'res.partner']      # campurannya di depan: samaran dibuang sebelum modul lain mengolahnya

    vat = SecretNumber(secret='npwp')
    npwp_normalized = SecretNumber(secret='npwp')
    nitku_code = SecretNumber(secret='npwp')

    @api.model
    def _secret_source(self):
        return ('vat',)

    def _search_nitku_code(self, operator, value):
        if operator not in ('in', 'not in') and not self.env['clickerp.partner.privacy']._sees('npwp') and len(clean(value)) < 22:
            return [(1, '=', 1)] if operator in Domain.NEGATIVE_OPERATORS else [(0, '=', 1)]
        return super()._search_nitku_code(operator, value)


class ResPartnerBank(models.Model):
    _name = 'res.partner.bank'
    _inherit = ['clickerp.secret.number.mixin', 'res.partner.bank']

    account_number = SecretNumber(secret='bank')
    sanitized_account_number = SecretNumber(secret='bank')

    @api.model
    def _secret_source(self):
        return ('account_number',)

    def _secret_owner(self):
        return self.sudo().partner_id

    def _secret_hidden(self, always=False):
        """Rekening karyawan sudah dibatasi aturannya sendiri: yang bisa membukanya memang SDM atau Keuangan."""
        owner = self._secret_owner()
        return super()._secret_hidden(always) and not ('employee_ids' in owner._fields and owner.with_context(active_test=False).employee_ids)

    @api.depends_context('uid', 'company')
    def _compute_display_name(self):
        """Nama rekening di pilihan dan kolom lain selalu dibaca sistem dengan hak penuh, jadi yang dilihat penggunanya, bukan haknya."""
        super()._compute_display_name()
        for bank in self:
            number = bank.account_number
            if number and bank._origin.id and bank._origin._secret_hidden(always=True):
                bank.display_name = (bank.display_name or '').replace(number, mask(number))


class ResUsers(models.Model):
    _inherit = 'res.users'

    def _read_group_groupby(self, table, groupby_spec):
        self.env['clickerp.secret.number.mixin']._refuse_secret(re.split(r'[.:]', groupby_spec)[0], self)
        return super()._read_group_groupby(table, groupby_spec)

    def _read_group_select(self, table, aggregate_spec):
        self.env['clickerp.secret.number.mixin']._refuse_secret(re.split(r'[.:]', aggregate_spec)[0], self)
        return super()._read_group_select(table, aggregate_spec)


class DuplicateCandidate(models.Model):
    _inherit = 'partner.duplicate.candidate'

    @api.depends_context('uid', 'company')
    def _compute_match_label(self):
        super()._compute_match_label()
        for pair in self:
            pair.match_label = pair._privacy_label(pair.match_label)

    def _privacy_label(self, label):
        for partner in self.partner_a_id | self.partner_b_id:
            if label and (number := partner.sudo().vat) and partner._secret_hidden():
                label = label.replace(number, mask(number))
        return label


class DedupeService(models.AbstractModel):
    _inherit = 'partner.dedupe.service'

    @api.model
    def normalize_payload(self, payload):
        """Radar duplikat mengirim isi formulirnya. Nomor yang tersamar bukan nomor, jadi tidak ikut dicocokkan."""
        return super().normalize_payload({name: False if isinstance(value, str) and DOT in value else value for name, value in payload.items()})
