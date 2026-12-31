"""Menyisipkan penjelasan ke tombol dan menyusun isi dialog konfirmasinya."""
import logging

from lxml import etree

from odoo import api, fields, models, tools
from odoo.exceptions import AccessError

from ..action_info import ACTIONS, ADDED, ASKS, FACTS, Info

_logger = logging.getLogger(__name__)

NAMES = 5
LEVEL = 'clickerp_guide.confirm_from'
BUTTONS = ('button', 'a')


class ResUsersSettings(models.Model):
    _inherit = 'res.users.settings'

    muted_confirmations = fields.Json('Konfirmasi yang Dimatikan', help='Tindakan yang tidak ditanyakan lagi kepada pengguna ini, untuk satu dokumen.')


class ResUsers(models.Model):
    _inherit = 'res.users'

    muted_confirmation_count = fields.Integer('Konfirmasi yang Dimatikan', compute='_compute_muted_confirmation_count')

    def _compute_muted_confirmation_count(self):
        for user in self:
            user.muted_confirmation_count = len(user.sudo().res_users_settings_id.muted_confirmations or [])

    def action_unmute_confirmations(self):
        """Tanyakan lagi semua tindakan yang pernah dimatikan pengguna ini sendiri."""
        self.ensure_one()
        if self != self.env.user:
            raise AccessError(self.env._('Pilihan ini hanya untuk akun Anda sendiri.'))
        self.sudo().res_users_settings_id.muted_confirmations = False
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'message': self.env._('Semua konfirmasi ditampilkan lagi.'), 'next': {'type': 'ir.actions.act_window_close'}}}


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_confirm_from = fields.Selection(
        [('high', 'Tindakan penting dan yang tidak bisa dibatalkan'), ('critical', 'Hanya yang tidak bisa dibatalkan')], 'Tanyakan Sebelum',
        config_parameter=LEVEL, default='high', help='Tindakan penting: menyentuh stok, pembukuan, persetujuan, atau pihak luar.')


class Base(models.AbstractModel):
    _inherit = 'base'

    @api.model
    def _get_view_postprocessed(self, view, arch, **options):
        """Hasilnya ikut tersimpan di cache tampilan, jadi penyisipannya hanya dikerjakan sekali."""
        arch, models_ = super()._get_view_postprocessed(view, arch, **options)
        if '<button' in arch or 'type="object"' in arch:
            try:
                arch = self.env['clickerp.guide.service']._explain_arch(self._name, arch)
            except Exception:  # noqa: BLE001  (penjelasan tidak boleh menggagalkan tampilan)
                _logger.exception('Penjelasan tombol %s gagal disisipkan', self._name)
        return arch, models_


class GuideActions(models.AbstractModel):
    _inherit = 'clickerp.guide.service'

    # ------------------------------------------------------------------ katalog
    @api.model
    def _action_info(self, model, name):
        """Penjelasan untuk model itu, atau untuk model yang diturunkannya."""
        models = self._action_models(model)
        info = next((ACTIONS[parent, name] for parent in models if (parent, name) in ACTIONS), None)
        more = [line for parent in models for line in ADDED.get((parent, name), [])] if info else []
        return info._replace(effects=(*info.effects, *more)) if more else info

    @api.model
    def _action_models(self, model):
        """Modelnya sendiri dulu, lalu yang diturunkannya: penjelasan di mixin berlaku bagi semua pemakainya."""
        found = [model]
        if model in self.env:
            found += [name for parent in type(self.env[model]).__mro__ if (name := parent.__dict__.get('_name')) and name not in found]
        return list(dict.fromkeys(found))

    @api.model
    @tools.ormcache(cache='templates')
    def _action_xmlids(self):
        """{nomor aksi: ID XML} untuk aksi yang dijelaskan. Tombol di tampilan menyebut nomornya."""
        found = {}
        for name in {name for _model, name in ACTIONS if '.' in name}:
            action = self.env.ref(name, raise_if_not_found=False)
            if action:
                found[action.id] = name
        return found

    @api.model
    def _button_name(self, name, kind):
        if kind in ('action', 'server') and str(name).isdigit():
            return self._action_xmlids().get(int(name), str(name))
        return str(name or '')

    @api.model
    def _explain_arch(self, model, arch):
        root, changed = etree.fromstring(arch), False

        def walk(node, model):
            nonlocal changed
            for child in node:
                if not isinstance(child.tag, str):
                    continue
                if child.tag in ('field', 'groupby') and len(child) and model in self.env:     # tombol di kepala kelompok milik dokumen kelompoknya
                    comodel = getattr(self.env[model]._fields.get(child.get('name')), 'comodel_name', None)
                    walk(child, comodel or model)
                    continue
                if child.tag in BUTTONS and child.get('type') in ('object', 'action') and child.get('name'):
                    info = self._action_info(model, self._button_name(child.get('name'), child.get('type')))
                    changed = bool(info) and self._explain_button(child, info) or changed
                walk(child, model)
        walk(root, model)
        return etree.tostring(root, encoding='unicode') if changed else arch

    @api.model
    def _explain_button(self, node, info: Info):
        if not node.get('help'):
            node.set('help', info.tooltip())
        if info.confirm:
            # konfirmasi yang ditulis tampilannya sudah tercakup penjelasannya
            node.set('confirm', info.summary())
            node.set('confirm-label', info.confirm)
            node.set('cancel-label', self.env._('Batal'))
            title = node.get('string') or ' '.join(' '.join(node.itertext()).split())
            if title:
                node.set('confirm-title', title)
        return True

    # ------------------------------------------------------------------ isi dialog
    @api.model
    def action_brief(self, model, name, kind='object', ids=None, label='', clean=True):
        """Isi dialog konfirmasi sebuah tindakan. None bila tidak ada yang perlu ditanyakan khusus.

        :param clean: False bila formulirnya punya perubahan yang belum disimpan; faktanya belum tentu berlaku, jadi tidak ditampilkan."""
        if model not in self.env:
            return None
        ids = [i for i in ids or [] if isinstance(i, int)]
        records = self.env[model].sudo(False).browse(ids)
        if not self.env[model].sudo(False).has_access('read'):
            return None
        name = self._button_name(name, kind)
        info = self._action_info(model, name)
        if name in ('unlink', 'action_archive') and not info:
            brief = self._brief_unlink(records) if name == 'unlink' else self._brief_archive(records)
        else:
            if not info:
                return {'known': False, 'records': self._brief_records(records)} if kind != 'server' else None
            if not info.confirm and name not in ('unlink', 'action_archive'):
                return None
            brief = {'risk': info.risk, 'purpose': info.purpose, 'effects': list(info.effects), 'undo': info.undo, 'check': info.check, 'confirm': info.confirm}
            if name == 'unlink':
                brief = {**self._brief_unlink(records), **{key: value for key, value in brief.items() if value}}
        many = len(ids) > 1
        brief.update(known=True, name=name, records=self._brief_records(records), facts=self._brief_facts(model, name, records) if clean else [],
                     dirty=not clean, mutable=bool(info) and brief['risk'] != 'critical' and not many,
                     acknowledge=brief['risk'] == 'critical' and many)
        brief['skip'] = brief['mutable'] and (
            f'{model},{name}' in (self.env.user.sudo().res_users_settings_id.muted_confirmations or [])
            or brief['risk'] == 'high' and self.env['ir.config_parameter'].sudo().get_str(LEVEL) == 'critical')
        brief['skip'] = brief['skip'] or not many and clean and not self._still_asks(model, name, records)
        return brief

    @api.model
    def _still_asks(self, model, name, records):
        fn = next((ASKS[parent, name] for parent in self._action_models(model) if (parent, name) in ASKS), None)
        if not fn or not records:
            return True
        try:
            return bool(fn(records))
        except Exception:  # noqa: BLE001  (lebih baik bertanya daripada terlewat)
            _logger.info('Syarat bertanya %s %s tidak bisa dinilai', model, name, exc_info=True)
            return True

    @api.model
    def _brief_records(self, records):
        """Jumlahnya selalu utuh; yang tidak boleh dibaca pengguna tidak disebut namanya."""
        shown = records[:NAMES * 4]._filtered_access('read')[:NAMES] if records else records
        return {'count': len(records), 'names': [name for name in shown.mapped('display_name') if name], 'more': max(len(records) - len(shown), 0)}

    @api.model
    def _brief_facts(self, model, name, records):
        lines = []
        for fn in [fn for parent in self._action_models(model) for fn in FACTS.get((parent, name), [])] if records else []:
            try:
                with self.env.cr.savepoint(flush=False):
                    lines += [str(line) for line in fn(records) or [] if line]
            except Exception:  # noqa: BLE001  (dialognya tetap tampil dengan penjelasan umumnya)
                _logger.info('Fakta %s %s tidak bisa dihitung', model, name, exc_info=True)
        return lines[:8]

    @api.model
    def _brief_unlink(self, records):
        _, effects = self.env._, []
        lost = []
        for field in records._fields.values():
            if field.type != 'one2many' or not field.store and not field.inverse_name or not field.comodel_name or field.comodel_name.startswith(('mail.', 'bus.', 'rating.')):
                continue
            inverse = self.env[field.comodel_name]._fields.get(field.inverse_name) if field.inverse_name else None
            if inverse is None or inverse.type != 'many2one' or inverse.ondelete != 'cascade' or not self.env[field.comodel_name].has_access('read'):
                continue
            count = self.env[field.comodel_name].with_context(active_test=False).search_count([(inverse.name, 'in', records.ids)])
            if count and (count, field.comodel_name) not in {(c, m) for c, m, _s in lost}:
                named = 'string' in field._args__      # tanpa judul sendiri, namanya hanya dibentuk dari nama teknis isiannya
                lost.append((count, field.comodel_name, field.get_description(self.env, ['string'])['string'] if named else self.env['ir.model']._get(field.comodel_name).name))
        if lost:
            effects.append(_('Ikut terhapus: %s.', ', '.join(f'{count} {label}' for count, _model, label in sorted(lost, reverse=True)[:4])))
        if 'message_ids' in records._fields:
            effects.append(_('Lampiran dan riwayat pesannya ikut terhapus.'))
        check = _('Hanya ingin menyembunyikannya? Pilih Arsipkan.') if 'active' in records._fields else ''
        return {'risk': 'critical', 'purpose': _('Menghapus data ini untuk seterusnya.'), 'effects': effects, 'undo': _('Tidak bisa dikembalikan dari aplikasi.'),
                'check': check, 'confirm': _('Ya, Hapus %s Data', len(records)) if len(records) > 1 else _('Ya, Hapus')}

    @api.model
    def _brief_archive(self, records):
        _ = self.env._
        return {'risk': 'medium', 'purpose': _('Menyembunyikan data ini dari daftar dan pilihan. Datanya tidak dihapus.'), 'effects': [],
                'undo': _('Bisa dikembalikan: saring yang diarsipkan, lalu pilih Batal Arsip di menu Tindakan.'), 'check': '',
                'confirm': _('Ya, Arsipkan %s Data', len(records)) if len(records) > 1 else _('Ya, Arsipkan')}

    @api.model
    def mute_action(self, model, name):
        """“Jangan tanya lagi”: hanya untuk pengguna ini, hanya untuk satu dokumen, dan tidak berlaku bagi yang tidak bisa dibatalkan."""
        info = self._action_info(model, name) if model in self.env else None
        if not info or not info.confirm or info.risk == 'critical':
            return False
        settings = self.env['res.users.settings'].sudo()._find_or_create_for_user(self.env.user)
        muted = set(settings.muted_confirmations or [])
        settings.muted_confirmations = sorted(muted | {f'{model},{name}'})
        return True
