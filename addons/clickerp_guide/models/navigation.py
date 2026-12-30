"""Tujuan petunjuk: aksi yang sah, hak atasnya, peran yang mengerjakannya, dan jalur menu yang ditulis di teks."""
import json
import logging
import re
import time

from markupsafe import Markup

from odoo import api, models, tools
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import consteq, hmac

from ..lib.paths import SEPARATOR, clean, find_paths
from ..navigation import SETTINGS_ACTION
from .guide import SENTENCES, without_orders

_logger = logging.getLogger(__name__)

TARGET_TYPES = ('ir.actions.act_window', 'ir.actions.client', 'ir.actions.server')
HELP_SCOPE = 'clickerp_guide.minta_bantuan'
HELP_AGE = 24 * 3600
MAX_LINKS = 3


class GuideNavigation(models.AbstractModel):
    _inherit = 'clickerp.guide.service'

    # ------------------------------------------------------------------ tujuan yang sah
    @api.model
    def _target(self, xmlid, context=None, domain=None, res_id=None, operation='write'):
        """{'action', 'context', 'allowed', 'groups', 'xmlid'}. ValueError bila bukan aksi yang terdaftar."""
        action = self._target_action(xmlid)
        context = dict(context or {})
        allowed, groups = self._target_right(action, operation, res_id)
        value = action.id
        if allowed and (domain is not None or res_id):
            value = action._get_action_dict()
            if domain is not None:
                value['domain'] = domain
            if res_id:
                forms = [view for view in action.views if view[1] == 'form'] or [(False, 'form')]
                value.update(res_id=res_id, views=forms, view_mode='form')
        return {'xmlid': xmlid, 'action': value, 'context': context, 'allowed': allowed, 'groups': groups}

    @api.model
    def _target_action(self, xmlid):
        if not isinstance(xmlid, str) or not re.fullmatch(r'\w+\.[\w.]+', xmlid):
            raise ValueError(f'Bukan ID XML aksi: {xmlid!r}')
        action = self.env.ref(xmlid, raise_if_not_found=False)
        if not action or action._name not in TARGET_TYPES:
            raise ValueError(f'Aksi {xmlid} tidak terdaftar, atau bukan layar yang bisa dibuka')
        return action.sudo()

    @api.model
    def _target_right(self, action, operation='write', res_id=None):
        """(boleh, grup yang boleh). Hak model dan aturan rekamannya yang menentukan, bukan nama grup semata."""
        user = self.env.user
        if user.share:
            return False, self.env['res.groups'].sudo()       # pelanggan di portal tidak punya layar kita
        required = action.group_ids if 'group_ids' in action._fields else self.env['res.groups']
        in_groups = not required or bool(set(required.ids) & set(user._get_group_ids()))
        model = action.res_model if action._name == 'ir.actions.act_window' else action.model_id.model if action._name == 'ir.actions.server' else None
        if model and model in self.env:
            Model = self.env[model].sudo(False)
            if Model._transient or Model._abstract:
                operation = 'create'
            record = Model.browse(res_id).exists() if res_id else Model
            allowed = in_groups and Model.has_access('read') and Model.has_access(operation) and (not res_id or bool(record) and record.has_access(operation))
            # layar yang menunya disembunyikan hanya ditawarkan kepada yang memang mengerjakannya, bukan kepada yang kebetulan boleh membaca datanya.
            # Server action selalu disaring menunya, karena modelnya hanya tempat menjalankan.
            if operation == 'read' or action._name == 'ir.actions.server':
                allowed = allowed and self._menu_visible(action)
            return allowed or self._sees_everything(), required or self._groups_with(model, operation)
        return (in_groups and self._menu_visible(action)) or self._sees_everything(), required or self._menu_groups(action)

    @api.model
    def _menus_of(self, action):
        return self.env['ir.ui.menu'].sudo().with_context(**{'ir.ui.menu.full_list': True}).search([('action', '=', f'{action._name},{action.id}')])

    @api.model
    def _menu_visible(self, action):
        menus = self._menus_of(action)
        return not menus or self._reachable(menus.ids)

    @api.model
    def _reachable(self, menu_ids):
        """Menunya benar-benar bisa dicapai pengguna ini, sampai ke aplikasinya. Inti menganggap menu tanpa grup tampil walau menu induknya tertutup.
        Menu teknis tersembunyi tanpa mode pengembang, tetapi haknya tetap ada, jadi ikut dihitung."""
        Menu = self.env['ir.ui.menu'].sudo(False)
        visible, menus = Menu._visible_menu_ids(True) - set(Menu._load_menus_blacklist()), Menu.sudo().browse(menu_ids)
        return any(all(int(part) in visible for part in (menu.parent_path or f'{menu.id}/').split('/') if part) for menu in menus)

    @api.model
    def _menu_groups(self, action):
        for menu in self._menus_of(action):
            while menu:
                if menu.group_ids:
                    return menu.group_ids
                menu = menu.parent_id
        return self.env['res.groups'].sudo()

    # ------------------------------------------------------------------ bagi yang tidak berhak
    @api.model
    def _without_orders(self, message):
        """Tanpa kalimat yang menyuruh atau menunjuk menu, karena tujuannya tidak bisa dibuka pembacanya."""
        lines = [' '.join(s for s in SENTENCES.split(without_orders(line)) if SEPARATOR not in s) for line in str(message).splitlines()]
        return '\n'.join(line for line in lines if line) or str(message)

    @api.model
    def _who_text(self, target):
        who = self._who('res.users', group_ids=target['groups'].ids) if target['groups'] else ''
        return self.env._('Bagian ini dikerjakan oleh %s.', who or self.env._('administrator'))

    @api.model
    def _helpers(self, target, record):
        """Rekan yang bisa membereskannya dan boleh membaca dokumennya, yang pekerjaannya paling sedikit lebih dulu."""
        if not target['groups']:
            return self.env['res.users']
        company = 'company_id' in record._fields and record.sudo().company_id or self.env.company
        users = self.env['res.users'].sudo().search([
            ('all_group_ids', 'in', target['groups'].ids), ('share', '=', False), ('id', 'not in', [self.env.uid, 1]), ('company_ids', 'in', company[:1].ids)], limit=50)
        users = users.filtered(lambda u: record.with_user(u).with_company(company[:1]).has_access('read'))
        busy = dict(self.env['mail.activity'].sudo()._read_group([('user_id', 'in', users.ids)], ['user_id'], ['__count']))
        # administrator bisa segalanya, jadi ia yang terakhir ditanya
        return users.sorted(lambda u: (u.has_group('base.group_system'), busy.get(u, 0), u.id))

    @api.model
    def _help_token(self, target, message, button, record):
        """Permintaan bantuan yang isinya ditetapkan server dan ditandatangani, jadi tidak bisa ditulis ulang dari peramban."""
        if record is None or len(record) != 1 or not record.id or not isinstance(record.id, int) or 'activity_ids' not in record._fields or self.env.su and not self.env.uid:
            return False
        mine = record.sudo(False).with_user(self.env.uid)
        if not mine.exists() or not mine.has_access('read') or not self._helpers(target, mine):
            return False
        payload = json.dumps([self.env.uid, record._name, record.id, target['xmlid'], str(button)[:80], str(message)[:1000], int(time.time())], ensure_ascii=False)
        return {'payload': payload, 'sign': hmac(self.env(su=True), HELP_SCOPE, payload)}

    @api.model
    def request_help(self, token):
        """Buat satu aktivitas di dokumennya bagi rekan yang berwenang. → kalimat hasilnya."""
        payload = token.get('payload') if isinstance(token, dict) else None
        if not isinstance(payload, str) or not consteq(hmac(self.env(su=True), HELP_SCOPE, payload), str(token.get('sign') or '')):
            raise AccessError(self.env._('Permintaan bantuan ini tidak dikenali. Muat ulang halamannya, lalu coba lagi.'))
        uid, model, res_id, xmlid, button, message, made = json.loads(payload)
        if uid != self.env.uid or time.time() - made > HELP_AGE:
            raise AccessError(self.env._('Permintaan bantuan ini sudah kedaluwarsa. Ulangi langkah yang tadi, lalu minta bantuan lagi.'))
        record = self.env[model].sudo(False).browse(res_id).exists()
        record.check_access('read')
        try:
            target = self._target(xmlid)
        except ValueError:
            target = {'groups': self.env['res.groups']}
        helper = record and self._helpers(target, record)[:1]
        if not helper:
            raise UserError(self.env._('Belum ada rekan yang bisa membereskannya. Hubungi administrator langsung.'))
        summary = self.env._('Minta bantuan: %s', button)
        waiting = self.env['mail.activity'].sudo().search([('res_model', '=', model), ('res_id', '=', res_id), ('summary', '=', summary), ('create_uid', '=', self.env.uid)], limit=1)
        if waiting:
            return self.env._('Sudah diminta ke %s. Tunggu jawabannya di dokumen ini.', waiting.user_id.name)
        note = Markup('<p>%s</p><p>%s</p>') % (message, self._guide_link(xmlid, button))
        record.sudo().activity_schedule('mail.mail_activity_data_todo', summary=summary, note=note, user_id=helper.id)
        return self.env._('Permintaan bantuan dikirim ke %s.', helper.name)

    @api.model
    def _guide_link(self, xmlid, label):
        """Tautan ke layar ClickERP untuk pesan dan aktivitas. Labelnya diamankan; tujuannya selalu aksi yang terdaftar."""
        self._target_action(xmlid)
        return Markup('<a href="/odoo/action-%s">%s</a>') % (xmlid, label)

    # ------------------------------------------------------------------ jalur menu yang ditulis di teks
    @api.model
    def _menu_labels(self):
        """{ID XML menu: nama yang tampil} bila bilah menunya memakai nama lain. Diisi modul yang punya bilah menunya."""
        return {}

    @api.model
    @tools.ormcache('self.env.lang')        # wadah yang dikosongkan inti saat menu berubah
    def _menu_paths(self):
        """Semua layar menurut menunya: ((nama, …), ID XML aksi, '', '', id menu)."""
        menus = self.env['ir.ui.menu'].sudo().with_context(**{'ir.ui.menu.full_list': True}).search([])
        names = {menu.id: clean(menu.name).strip() for menu in menus}
        parents = {menu.id: menu.parent_id.id for menu in menus}
        shown, xmlids = self._menu_labels(), menus.get_external_id()
        aliases = {menu.id: clean(shown[xmlids[menu.id]]).strip() for menu in menus if xmlids.get(menu.id) in shown}
        actions = {}
        for menu in menus:
            if menu.action and menu.action._name in TARGET_TYPES:
                actions.setdefault(menu.action._name, {})[menu.id] = menu.action.id
        opens = {menu_id for found in actions.values() for menu_id in found}
        out = set()
        for model, found in actions.items():
            xmlids = self.env[model].sudo().browse(set(found.values())).get_external_id()
            for menu_id, action_id in found.items():
                nodes, node = [], menu_id
                while node:
                    nodes.append(node)
                    node = parents.get(node)
                nodes.reverse()
                if not xmlids.get(action_id):
                    continue
                # judul kelompok di menu turun boleh dilewati: "Konfigurasi ▸ Jurnal" untuk "Konfigurasi ▸ Akuntansi ▸ Jurnal"
                short = [n for i, n in enumerate(nodes) if i < 2 or i == len(nodes) - 1 or n in opens]
                for chain in (nodes, short):
                    for labels in (names, {**names, **aliases}):
                        out.add((tuple(labels.get(n, '') for n in chain), xmlids[action_id], '', '', menu_id))
        return tuple(sorted(out))

    @api.model
    @tools.ormcache('self.env.lang', cache='templates')
    def _setting_paths(self):
        """Bagian di layar Pengaturan: (("Pengaturan", aplikasi, judul bagian), None, modul, id bagian, None)."""
        from lxml import etree
        root = self.env['ir.ui.menu'].sudo().env.ref('base.menu_administration', raise_if_not_found=False)
        top = clean(root.name).strip() if root else 'Pengaturan'
        arch = etree.fromstring(self.env['res.config.settings'].sudo()._get_view_cache(None, 'form')['arch'])
        shown = self._menu_labels()
        roots = self.env['ir.ui.menu'].sudo().with_context(**{'ir.ui.menu.full_list': True}).search([('parent_id', '=', False)])
        aliases = {clean(menu.name).strip(): shown[xmlid] for menu in roots if (xmlid := menu.get_external_id()[menu.id]) in shown}
        out = {}
        for app in arch.iter('app'):
            label, module = clean(app.get('string')).strip(), app.get('name') or app.get('data-key') or ''
            if not label or not module:
                continue
            for name in {label, aliases.get(label, label)}:
                out[top, name] = (module, '')
                for node in app.iter('block', 'setting'):
                    title = clean(node.get('title') or node.get('string')).strip()
                    first = node if node.tag == 'setting' else next(iter(node.iter('setting')), None)
                    if title and first is not None:
                        out.setdefault((top, name, title), (module, first.get('id') or ''))
        return tuple((path, None, module, setting, None) for path, (module, setting) in out.items())

    @api.model
    def _path_links(self, *texts):
        """Tombol untuk setiap jalur menu yang ditulis di `texts` dan dikenali dengan pasti: [{'label', 'xmlid', 'context', 'allowed', 'who'}]."""
        links, seen = [], set()
        if not any(SEPARATOR in clean(text) for text in texts):
            return links
        for spot in [spot for text in texts for spot in find_paths(text, self._menu_paths(), self._setting_paths())]:
            targets = {(SETTINGS_ACTION, module, setting) if xmlid is None else (xmlid, '', '') for _path, xmlid, module, setting, _menu in spot}
            if len(targets) != 1 or targets <= seen:
                continue        # lebih dari satu layar cocok: lebih baik tanpa tombol daripada salah tujuan
            seen |= targets
            (xmlid, module, setting), = targets
            try:
                action = self._target_action(xmlid)
            except ValueError:
                continue
            path = spot[0][0]
            if module:
                allowed, groups = self._target_right(action, 'create')
                label, context = f'{path[0]} {path[1]}', {'module': module, 'clickerp_setting': setting} if setting else {'module': module}
            else:
                allowed, groups = self._target_right(action, 'read')
                allowed = allowed and (self._sees_everything() or self._reachable([entry[4] for entry in spot]))
                groups = self._menu_groups(action) or groups
                label, context = path[-1], {}
            links.append({'label': self.env._('Buka %s', label), 'xmlid': xmlid, 'context': context, 'allowed': allowed,
                          'who': '' if allowed else self._who('res.users', group_ids=groups.ids)})
        return links[:MAX_LINKS]

    @api.model
    def links_for(self, text):
        """Untuk dialog galat: tombol bagi jalur menu yang disebut pesannya. Yang tidak berhak hanya mendapat nama perannya."""
        try:
            links = self.sudo(False)._path_links(str(text or '')[:4000])
        except Exception:  # noqa: BLE001  (tombol tambahan tidak boleh menutupi galat aslinya)
            _logger.exception('Jalur menu pada pesan gagal dibaca')
            return []
        return [{key: link[key] for key in ('label', 'xmlid', 'context', 'who')} if link['allowed'] else {'label': '', 'xmlid': '', 'context': {}, 'who': link['who']}
                for link in links if link['allowed'] or link['who']]
