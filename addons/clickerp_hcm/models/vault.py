import logging
import os
import re

from lxml import etree
from markupsafe import Markup, escape

from odoo import api, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL

from ..lib import vault as V
from .secret_char import PARAM, SecretChar, active, explain

_logger = logging.getLogger(__name__)
BATCH = 500


class HcmVault(models.AbstractModel):
    _name = 'hcm.vault'
    _description = 'Penyimpanan Data Pribadi'

    def _register_hook(self):
        """Kunci hilang atau salah tulis diumumkan saat server menyala. Dengan HCM_ENCRYPTION_STRICT=1 server menolak menyala."""
        super()._register_hook()
        if active(self.env):
            try:
                V.load_keys()
            except V.VaultError as error:
                message = explain(self.env, error)
                if os.environ.get('HCM_ENCRYPTION_STRICT', '').lower() in ('1', 'true', 'yes'):
                    raise RuntimeError(message) from error
                _logger.critical('%s', message)

    @api.model
    def _columns(self):
        """(model, field) yang benar-benar punya kolom."""
        for name in sorted(self.env.registry):
            model = self.env[name]
            if model._abstract or not model._auto:
                continue
            for field in model._fields.values():
                if isinstance(field, SecretChar) and field.store and field.column_type:
                    yield model, field

    @api.model
    def _state(self):
        """off: belum diaktifkan · ready: kunci sudah benar, tinggal diaktifkan · on · locked: aktif tetapi kuncinya tidak bisa dipakai"""
        try:
            V.load_keys()
            valid = True
        except V.VaultError:
            valid = False
        if active(self.env):
            return 'on' if valid else 'locked'
        return 'ready' if valid else 'off'

    @api.model
    def _count(self):
        """{'plain': n, 'current': n, 'old': n} untuk semua kolom."""
        try:
            current = next(iter(V.load_keys()))
        except V.VaultError:
            current = ''
        totals = dict.fromkeys(('plain', 'current', 'old'), 0)
        for model, field in self._columns():
            model.flush_model([field.name])
            column, table = SQL.identifier(field.name), SQL.identifier(model._table)
            plain, now, old = self.env.execute_query(SQL(
                "SELECT count(*) FILTER (WHERE %(c)s NOT LIKE 'hcm1:%%'), count(*) FILTER (WHERE %(c)s LIKE %(cur)s), "
                "count(*) FILTER (WHERE %(c)s LIKE 'hcm1:%%' AND %(c)s NOT LIKE %(cur)s) FROM %(t)s WHERE coalesce(%(c)s, '') <> ''",
                c=column, t=table, cur=f'{V.PREFIX}{current}:%'))[0]
            totals['plain'] += plain
            totals['current'] += now
            totals['old'] += old
        return totals

    @api.model
    def _seal(self):
        """Sandikan semua yang belum memakai kunci terbaru. Aman diulang: yang sudah benar dilewati. Mengembalikan jumlah nilai yang berubah."""
        try:
            keys = V.load_keys()
        except V.VaultError as error:
            raise UserError(explain(self.env, error)) from error
        current, changed = next(iter(keys)), 0
        for model, field in self._columns():
            model.flush_model([field.name])
            column, table, last = SQL.identifier(field.name), SQL.identifier(model._table), 0
            while True:
                rows = self.env.execute_query(SQL("SELECT id, %s FROM %s WHERE id > %s AND coalesce(%s, '') <> '' AND %s NOT LIKE %s ORDER BY id LIMIT %s FOR UPDATE",
                                                  column, table, last, column, column, f'{V.PREFIX}{current}:%', BATCH))
                if not rows:
                    break
                for record_id, value in rows:
                    try:
                        plain = V.decrypt(value, field.name, keys) if V.is_token(value) else value
                    except V.VaultError as error:
                        raise UserError(self.env._('%(model)s nomor %(id)s: %(problem)s Tidak ada data yang diubah.', model=model._description, id=record_id,
                                                   problem=explain(self.env, error))) from error
                    token = V.encrypt(plain, field.name, keys)
                    if V.decrypt(token, field.name, keys) != plain:
                        raise UserError(self.env._('Pemeriksaan ulang sandi gagal. Tidak ada data yang diubah.'))
                    self.env.execute_query(SQL('UPDATE %s SET %s = %s WHERE id = %s RETURNING id', table, column, token, record_id))
                    changed += 1
                last = rows[-1][0]
            model.invalidate_model([field.name])
        return changed

    @api.model
    def _scrub_history(self):
        """Nilai lama yang pernah dicatat di riwayat perubahan ikut ditutup; tanpa ini sandinya percuma. Yang tersisa: kapan dan data apa yang berubah."""
        labels, languages = set(), [code for code, _name in self.env['res.lang'].get_installed()]
        for model, field in self._columns():
            labels |= {field._description_string(self.env(context={'lang': lang})) for lang in {*languages, 'en_US'}}
        endings = {f'<i>({escape(label)})</i>' for label in labels if label}
        scrubbed = 0
        Message = self.env['mail.message'].sudo()
        for message in Message.search([('message_type', '=', 'tracking'), ('model', 'in', ['hr.employee', 'hr.version', 'hcm.bank.change'])]):
            parts, changed = re.split(r'(<br\s*/?>|</?div>)', str(message.body or '')), 0
            for i, part in enumerate(parts):
                ending = next((e for e in endings if part.rstrip().endswith(e)), None)
                if ending and V.DOT * 4 not in part:
                    parts[i], changed = f'{V.DOT * 4} → <b>{V.DOT * 4}</b> {ending}', changed + 1
            if changed:
                message.body = Markup(''.join(parts))
                scrubbed += changed
        return scrubbed

    @api.model
    def _activate(self):
        """Menyandikan dan menyalakan tanda aktif dalam satu transaksi: berhasil semua atau tidak sama sekali."""
        changed = self._seal()
        self._scrub_history()
        self.env['ir.config_parameter'].sudo().set_bool(PARAM, True)
        self.env['hcm.audit.log']._record('encryption', note=self.env._('%s data pribadi disandikan dengan kunci terbaru.', changed))
        return changed

    @api.model
    def _check_can_uninstall(self):
        if active(self.env):
            totals = self._count()
            if totals['current'] or totals['old']:
                raise UserError(self.env._('Modul ini belum bisa dilepas: %s data pribadi masih bersandi dan tidak akan terbaca lagi tanpa modul ini.',
                                           totals['current'] + totals['old']))


class HcmSecretMixin(models.AbstractModel):
    """Membuka satu data tersamar: satu-satunya jalan bagi pengguna, dan selalu tercatat."""
    _name = 'hcm.secret.mixin'
    _description = 'Data Pribadi yang Bisa Dibuka'

    def _hcm_person(self):
        self.ensure_one()
        return self if self._name == 'hr.employee' else self.employee_id

    def _hcm_may_reveal(self):
        """Pemilik data boleh membuka datanya sendiri; selain itu mengikuti Kebijakan SDM."""
        person = self._hcm_person().sudo()
        return (person.user_id == self.env.user and bool(person)) or self.env['hcm.policy']._can('view_sensitive_pii', person.company_id or self.env.company)

    def hcm_reveal(self, field_name, reason=False):
        self.ensure_one()
        field = self._fields.get(field_name)
        if not isinstance(field, SecretChar):
            raise UserError(self.env._('Data ini tidak disamarkan.'))
        self.check_access('read')
        masked = self[field_name]       # menegakkan hak field sebelum apa pun
        person, policy = self._hcm_person(), self.env['hcm.policy']._for(self._hcm_person().sudo().company_id)
        if not self._hcm_may_reveal():
            raise AccessError(self.env._('Anda melihat samarannya karena Kebijakan SDM belum memberi Anda hak membuka data pribadi. Minta Manajer SDM bila memang diperlukan.'))
        own, reason = person.sudo().user_id == self.env.user, (reason or '').strip()[:200]
        if policy.reveal_reason and not own and not reason:
            return {'need_reason': True}
        if masked:
            self.env['hcm.audit.log']._record('view_pii', person, field._description_string(self.env), reason or False)
        return {'value': self.sudo()[field_name] or '', 'seconds': policy.reveal_seconds}

    def _hcm_secret_fields(self, names):
        return [self._fields[n] for n in names if isinstance(self._fields.get(n), SecretChar) and self._fields[n].store and not self._fields[n].inherited]

    def _hcm_log_changes(self, names, before):
        """Mencatat apa yang berubah tanpa mencatat isinya."""
        for field in self._hcm_secret_fields(names):
            changed = self.filtered(lambda r: field._readable(field._raw(r)) != before[field.name].get(r.id))
            people = self.env['hr.employee'].browse([p.id for r in changed if (p := r._hcm_person())])
            if people:
                self.env['hcm.audit.log']._record('update_pii', people, field._description_string(self.env))

    def _hcm_before(self, names):
        return {f.name: {r.id: f._readable(f._raw(r)) for r in self} for f in self._hcm_secret_fields(names)}

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """Semua layar yang memuat data tersamar mendapat tombol Lihat, termasuk layar dari modul lain."""
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == 'form':
            for node in arch.xpath('//field[@name]'):
                if not isinstance(self._fields.get(node.get('name')), SecretChar) or node.xpath('ancestor::field') or node.get('invisible') in ('1', 'True'):
                    continue
                if node.get('widget') == 'clickerp_address_input':      # pengisi alamat tetap dipakai; tombol Lihat ditaruh di bawahnya
                    extra = etree.Element('field', name=node.get('name'), widget='hcm_secret', readonly='1', nolabel='1', colspan='2', invisible=f"not {node.get('name')}")
                    if node.get('groups'):
                        extra.set('groups', node.get('groups'))
                    node.addnext(extra)
                else:
                    node.set('widget', 'hcm_secret')
                    node.attrib.pop('options', None)
        return arch, view
