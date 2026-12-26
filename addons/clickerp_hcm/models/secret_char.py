"""Field Char yang tersamar bagi pengguna dan bersandi di database.

Cache dan kolom berisi nilai mentah: token sandi, atau teks asli selama enkripsi belum diaktifkan. Yang keluar lewat API ditentukan saat dibaca:
kode server yang berjalan sebagai sudo (gaji, email slip) mendapat teks asli, pengguna selalu mendapat samarannya.
"""
from odoo import fields
from odoo.exceptions import UserError

from ..lib import vault as V

PARAM = 'clickerp_hcm.encryption_active'


def active(env):
    return env['ir.config_parameter'].sudo().get_bool(PARAM)


def explain(env, error):
    return {
        'missing': env._('Kunci data pribadi (%s) belum terpasang di server. Data tidak dibuka dan tidak disimpan sampai kuncinya dipasang.', V.ENV),
        'malformed': env._('Kunci data pribadi (%(name)s) versi “%(version)s” salah tulis. Setiap kunci harus 32 byte dalam bentuk base64.', name=V.ENV, version=error.detail),
        'unknown_key': env._('Data ini disandikan dengan kunci versi “%s”, tetapi kunci itu tidak ada lagi di server. Pasang kembali kunci lamanya.', error.detail),
    }.get(error.code, env._('Data pribadi ini tidak bisa dibuka: isinya rusak atau kuncinya bukan kunci yang dipakai menyimpannya.'))


class SecretChar(fields.Char):
    mask: str | None = None             # tail (bawaan) | full | email | initial
    _related_mask = property(lambda self: self.mask)        # hr.employee mewarisi field hr.version: samarannya harus ikut

    def _setup_attrs__(self, model_class, name):
        super()._setup_attrs__(model_class, name)
        if self.copy is True:
            self.copy = self._copy_raw

    # ------------------------------------------------------------------ mentah
    def _raw(self, record):
        cache = self._get_cache(record.env)
        if record.id not in cache:
            try:
                self.__get__(record)
            except UserError as error:      # gagal membuka sandi bukan alasan gagal menyalin tokennya
                if not isinstance(error.__cause__, V.VaultError):
                    raise
        return self._get_cache(record.env).get(record.id)

    def _copy_raw(self, record):
        return self._raw(record) or False

    def _plain(self, raw, env):
        if not V.is_token(raw):
            return raw
        try:
            return V.decrypt(raw, self.name)
        except V.VaultError as error:
            raise UserError(explain(env, error)) from error

    def masked(self, raw):
        if not raw:
            return False
        if V.is_token(raw):
            try:
                raw = V.decrypt(raw, self.name)
            except V.VaultError:
                return V.DOT * 4
        return raw if V.DOT in raw else V.mask(raw, self.mask or 'tail')

    # ------------------------------------------------------------------ keluar
    def convert_to_record(self, value, record):
        if not value:
            return False
        return self._plain(value, record.env) if record.env.su else self.masked(value)

    def convert_to_write(self, value, record):
        return value or False

    # ------------------------------------------------------------------ masuk
    def convert_to_cache(self, value, record, validate=True):
        value = super().convert_to_cache(value, record, validate)
        if not value or V.is_token(value) or V.DOT in value or not active(record.env):
            return value
        try:
            return V.encrypt(value, self.name)
        except V.VaultError as error:
            raise UserError(explain(record.env, error)) from error

    def convert_to_column(self, value, record, values=None, validate=True):
        value = super().convert_to_column(value, record, values, validate)
        if value and V.DOT in value:
            raise self._partial(record.env)
        return value

    def _partial(self, env):
        return UserError(env._('Isi %s masih memuat bagian yang disamarkan. Hapus dulu, lalu ketik lengkap.', self._description_string(env)))

    def write(self, records, value):
        """Mengirim balik samaran atau nilai yang sama bukan perubahan. Tanpa ini setiap simpan membuat sandi baru."""
        if isinstance(value, str) and value and not V.is_token(value) and any(records._ids):
            changed = records.browse()
            for record in records:
                raw = self._raw(record) if record.id else None
                if raw and (value == self.masked(raw) or value == self._readable(raw)):
                    continue
                if V.DOT in value and record.id:
                    raise self._partial(records.env)
                changed += record
            records = changed
            if not records:
                return
        super().write(records, value)

    def _readable(self, raw):
        try:
            return V.decrypt(raw, self.name) if V.is_token(raw) else raw
        except V.VaultError:
            return None

    # ------------------------------------------------------------------ field warisan hr.employee → hr.version: yang disalin nilai mentahnya
    def _compute_related(self, records):
        path = self.related.split('.')[:-1]
        for record in records:
            target = record
            for name in path:
                target = target[name][:1]
            raw = self.related_field._raw(target) if target else None
            self._update_cache(record, raw)

    def _inverse_related(self, records):
        raws = {record: self._raw(record) for record in records}
        path = self.related.split('.')[:-1]
        for record in records:
            target = record
            for name in path:
                target = target[name][:1]
            if target and bool(target.id) == bool(record.id):
                target[self.related_field.name] = raws[record]
