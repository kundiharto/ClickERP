"""Layanan baca Pusat Panduan. Sumbernya berkas di content/, dibuat oleh tools/tutorials_tool.py dari docs/tutorials.

Semua penyaringan menurut hak terjadi di sini, sebelum data dikirim. Metode publiknya bisa dipanggil lewat RPC, jadi masing-masing memeriksa
haknya sendiri; pengendali HTTP hanya menerjemahkan hasil dan galatnya.
"""
import json
import re
from collections import Counter
from pathlib import Path

from markupsafe import Markup

from odoo import api, models
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.tools import html_sanitize

from ..markdown import internal_route, render

CONTENT = Path(__file__).resolve().parent.parent / 'content'
CODE = re.compile(r'[A-Z0-9]{3}-L[1-4]-[0-9]{2}')
MANAGER = 'clickerp_help.group_help_manager'
# Satu-satunya kolom yang dikirim ke semua orang. Kolom baru di indeks tidak ikut terkirim sebelum ditambahkan di sini.
PUBLIC = ('id', 'title', 'summary', 'problem', 'primary_role', 'related_roles', 'department', 'level', 'category', 'modules', 'tags', 'status', 'feature_status',
          'availability', 'review_state', 'sandbox_anchor', 'last_verified_at', 'menu_paths', 'searchable_text')
MAX_MATCHES = 6
AFTER_STEPS = re.compile(r'(?=<h2>5\. )')
_cache = {}


def content(name):
    """Isi berkas JSON, dibaca ulang hanya bila berkasnya berubah. None bila berkasnya tidak ada."""
    path = CONTENT / name
    if not path.is_file():
        return None
    stamp = path.stat().st_mtime_ns
    if _cache.get(name, (None,))[0] != stamp:
        _cache[name] = (stamp, json.loads(path.read_text(encoding='utf-8')))
    return _cache[name][1]


class HelpService(models.AbstractModel):
    _name = 'clickerp.help.service'
    _description = 'Layanan Pusat Panduan'

    # ------------------------------------------------------------------ hak
    @api.model
    def _index(self):
        return content('tutorials_index.json')

    @api.model
    def _friction(self):
        """Daftar kelemahan tidak ikut di repo, jadi pemasangan tanpa berkasnya harus tetap jalan."""
        return content('friction_backlog.json')

    @api.model
    def _friction_items(self):
        return (self._friction() or {'items': []})['items']

    @api.model
    def _require_internal(self):
        if not self.env.user._is_internal():
            raise AccessError(self.env._('Pusat Panduan hanya untuk karyawan.'))

    @api.model
    def _is_manager(self):
        return self.env.user.has_group(MANAGER)

    @api.model
    def _has_any(self, groups):
        return any(self.env.ref(group, raise_if_not_found=False) and self.env.user.has_group(group) for group in groups)

    @api.model
    def _may_read(self, item):
        visibility = item['visibility']
        if visibility == 'all_internal':
            return True
        if visibility == 'management_only':
            return self._is_manager()
        if visibility == 'role_restricted':
            return self._has_any(item['required_permissions']) or self._is_manager()
        return self.env.user.has_group('base.group_system')         # admin_only, dan nilai apa pun yang belum dikenal

    @api.model
    def _readable(self):
        return [item for item in self._index()['tutorials'] if self._may_read(item)]

    @api.model
    def _find(self, code):
        if not isinstance(code, str) or not CODE.fullmatch(code):
            raise UserError(self.env._('Kode kasus tidak dikenal.'))
        item = next((t for t in self._index()['tutorials'] if t['id'] == code), None)
        if not item:
            raise MissingError(self.env._('Kasus ini tidak ada.'))
        if not self._may_read(item):
            raise AccessError(self.env._('Kasus ini hanya untuk peran tertentu.'))
        return item

    @api.model
    def _open(self, code):
        self._require_internal()
        return self._find(code)

    @api.model
    def _public(self, item):
        return {key: item[key] for key in PUBLIC}

    # ------------------------------------------------------------------ peran
    @api.model
    def _my_roles(self):
        """Peran operasional pembaca, dari paket peran yang diberikan langsung. Administrator memegang semua paket secara turunan,
        jadi yang turunan hanya dipakai bila tidak ada yang langsung."""
        user = self.env.user
        roles = self._index()['roles']
        for groups in (user.group_ids, user.all_group_ids):
            owned = set(groups.sudo().get_external_id().values())
            found = [role['slug'] for role in roles if owned & set(role['rbac'])]
            if found:
                return found
        return []

    # ------------------------------------------------------------------ tautan ke layar
    @api.model
    def _link(self, link):
        """Tautan hanya memuat alamatnya bila menunya benar-benar tampil bagi pembaca saat ini."""
        out = {'label': link['label'], 'url': False, 'badge': ''}
        menu = self.env.ref(link['menu_xmlid'], raise_if_not_found=False)
        action = self.env.ref(link['action_xmlid'], raise_if_not_found=False)
        if not menu or not action:
            return {**out, 'badge': self.env._('Belum terpasang')}
        visible, level, seen = self.env['ir.ui.menu']._visible_menu_ids(), menu.sudo(), True
        while level:
            seen = seen and level.id in visible
            level = level.parent_id
        model = action.sudo().res_model if action._name == 'ir.actions.act_window' else None
        if seen and link['url'].endswith('/new'):
            seen = model in self.env and self.env[model].has_access('create')
        if seen and internal_route(link['url']):
            return {**out, 'url': link['url']}
        groups = [g.id for g in (self.env.ref(name, raise_if_not_found=False) for name in link['required_permissions']) if g]
        # pada /new yang kurang bisa saja hak membuat, bukan hak melihat
        who = self.env['clickerp.guide.service']._who(model or 'clickerp.help.feedback', group_ids=groups) if groups else ''
        return {**out, 'badge': self.env._('Butuh izin %s', who) if who else self.env._('Butuh izin tambahan')}

    # ------------------------------------------------------------------ yang dipanggil layar
    @api.model
    def get_catalog(self):
        self._require_internal()
        index, items, mine, manager = self._index(), self._readable(), self._my_roles(), self._is_manager()
        roles = []
        for role in index['roles']:
            own = [t for t in items if t['primary_role'] == role['slug']]
            count = {key: sum(t['availability'] == key for t in own) for key in ('ready', 'planned', 'gap_waiting_feature')}
            roles.append({**{k: role[k] for k in ('slug', 'name', 'department', 'summary')}, 'mine': role['slug'] in mine, 'total': len(own), **count})
        return {
            'roles': roles, 'my_roles': mine, 'modules': {key: value['name'] for key, value in index['modules'].items()},
            'tutorials': [self._public(t) for t in items], 'can_see_friction': manager,
        }

    @api.model
    def get_case(self, code):
        self._require_internal()
        item = self._find(code)
        index, items = self._index(), self._readable()
        links = [self._link(link) for link in item['deep_links']]
        open_urls = {link['url'] for link in links if link['url']}
        shown = {t['id'] for t in items}

        def allowed(url):
            if url.startswith('/odoo'):
                return url in open_urls
            return not url.startswith('/help/') or url.split('/')[2] in shown

        def html(folder):
            path = CONTENT / folder / f'{item["id"]}.md'          # kodenya dari indeks, bukan dari permintaan
            if not path.is_file():
                return ''
            return str(html_sanitize(render(path.read_text(encoding='utf-8'), allowed), sanitize_attributes=True, strip_style=True))

        def shots(html):
            """Tangkapan layar sesudah langkahnya, supaya urutan kerjanya terbaca lebih dulu. Diklik untuk melihat ukuran penuh."""
            images = item.get('images')
            if not images:
                return html
            note = Markup('<p class="ch-note-shot">Layarnya seperti ini. Nama dan angkanya dari perusahaan contoh, dan nomor di gambar bukan nomor langkah.</p>')
            shown_images = Markup('').join(Markup('<p class="ch-shot"><a href="%s" target="_blank" rel="noopener"><img src="%s" alt="%s"></a></p>') % (i['src'], i['src'], i['alt']) for i in images)
            return AFTER_STEPS.sub(lambda _m: str(note + shown_images), html, count=1)

        siblings = [t for t in items if t['primary_role'] == item['primary_role'] and t['availability'] != 'deprecated']
        place = next((i for i, t in enumerate(siblings) if t['id'] == item['id']), 0)
        short = lambda t: {'id': t['id'], 'title': t['title']}  # noqa: E731
        ready = item['availability'] == 'ready'
        out = {
            **self._public(item), 'html': shots(html('isi')) if ready else '', 'links': links,
            'previous': short(siblings[place - 1]) if place else None,
            'next': short(siblings[place + 1]) if place + 1 < len(siblings) else None,
            'chapters': [{'module': index['modules'][m]['name'], **index['modules'][m]['chapter']} for m in item['modules'] if index['modules'].get(m, {}).get('chapter')],
        }
        if self._is_manager():
            refs = item['friction'].get('friction_refs', [])
            out['internal'] = {
                **item['friction'], 'html': html('internal') if ready else '', 'review_reasons': item['review_reasons'],
                'friction': [f for f in self._friction_items() if f['id'] in refs or item['id'] in f['tutorial_ids']],
            }
        return out

    @api.model
    def _route_of(self, action_id):
        """(alamat baku, model, modul) dari aksi yang sedang terbuka. Peramban memakai nomor aksi, indeks memakai nama tetapnya."""
        if not isinstance(action_id, int) or isinstance(action_id, bool):
            return '', '', ''
        base = self.env['ir.actions.actions'].sudo().browse(action_id).exists()
        if not base:
            return '', '', ''
        action = self.env[base.type].sudo().browse(action_id)
        xmlid = action.get_external_id().get(action_id) or ''
        model = action.res_model if base.type == 'ir.actions.act_window' else action.tag if base.type == 'ir.actions.client' else ''
        return f'/odoo/{action.path}' if action.path else f'/odoo/action-{xmlid}', model or '', xmlid.split('.')[0]

    @api.model
    def get_tutorials_for_route(self, route='', action_id=None, model=''):
        """Kasus untuk satu layar: yang alamatnya sama, lalu yang mengerjakan dokumen yang sama, lalu semodul. Hanya yang boleh dibaca pengguna."""
        self._require_internal()
        index = self._index()
        module = ''
        found_route, found_model, module = self._route_of(action_id)
        route = found_route or (route.removesuffix('/new') if internal_route(route) else '')
        model = found_model or (model if isinstance(model, str) and model in self.env else '')
        if model in self.env and not module:
            module = self.env.registry[model]._original_module or ''
        readable = {t['id']: t for t in self._readable()}
        mine = self._my_roles()
        exact = index['route_to_tutorials'].get(route, [])
        same = [code for other, codes in index['route_to_tutorials'].items() if model and index['route_targets'].get(other) == model for code in codes]
        near = [t['id'] for t in index['tutorials'] if module and module in t['modules']]
        rank = {}
        for score, codes in enumerate((exact, same, near)):
            for code in codes:
                if code in readable:
                    rank.setdefault(code, score)
        order = sorted(rank, key=lambda c: (rank[c], readable[c]['availability'] != 'ready', readable[c]['primary_role'] not in mine, readable[c]['level'], c))
        matches = [{**{k: readable[c][k] for k in ('id', 'title', 'summary', 'level', 'primary_role', 'availability')}, 'match': ('screen', 'document', 'module')[rank[c]]}
                   for c in order[:MAX_MATCHES]]
        known = index['modules'].get(module)
        screen = None
        if model in self.env and not self.env[model]._abstract and self.env[model].has_access('read'):
            guide = self.env['clickerp.guide.service'].for_screen(model)
            # judulnya ditulis untuk layar yang masih kosong ("Belum ada …"), jadi tidak ikut dikirim
            screen = guide and {key: guide[key] for key in ('body', 'steps', 'waiting')}
        return {'route': route, 'module': module if known else '', 'module_name': known['name'] if known else '', 'chapter': known.get('chapter') if known else None,
                'screen': screen or None, 'tutorials': matches}

    @api.model
    def get_onboarding_checklist(self, role=None):
        """Urutan belajar satu peran: yang siap dibaca lebih dulu, dari L1. Tanpa argumen, memakai peran pembaca."""
        self._require_internal()
        slugs = {r['slug'] for r in self._index()['roles']}
        if role is not None and role not in slugs:
            raise UserError(self.env._('Peran tidak dikenal.'))
        wanted = [role] if role else self._my_roles()
        items = [t for t in self._readable() if t['availability'] in ('ready', 'planned')
                 and (t['primary_role'] in wanted or t['primary_role'] == 'end-to-end' and set(wanted) & set(t['related_roles']))]
        items.sort(key=lambda t: (t['availability'] != 'ready', t['level'], t['primary_role'] == 'end-to-end', t['id']))
        return {'roles': wanted, 'steps': [{'order': number, **{k: t[k] for k in ('id', 'title', 'summary', 'level', 'availability')}} for number, t in enumerate(items, 1)]}

    @api.model
    def get_friction(self):
        """Peluang penyederhanaan beserta usulan pengguna. Khusus manajer dan administrator."""
        self._require_internal()
        if not self._is_manager():
            raise AccessError(self.env._('Bagian ini khusus manajer dan administrator.'))
        titles = {t['id']: t['title'] for t in self._readable()}
        items = [{**item, 'tutorials': [{'id': c, 'title': titles[c]} for c in item['tutorial_ids'] if c in titles]} for item in self._friction_items()]
        feedback = self.env['clickerp.help.feedback'].search([], limit=50)
        return {
            'installed': self._friction() is not None, 'items': items,
            'summary': {'total': len(items), 'by_priority': dict(Counter(i['priority'] for i in items))}, 'modules': {k: v['name'] for k, v in self._index()['modules'].items()},
            'feedback': [{'id': f.id, 'tutorial_id': f.tutorial_id, 'title': titles.get(f.tutorial_id, ''), 'note': f.note, 'user': f.user_id.sudo().name,
                          'date': f.created_at.isoformat() + 'Z'} for f in feedback],
        }

    @api.model
    def send_feedback(self, code, note):
        self._require_internal()
        self.env['clickerp.help.feedback']._submit(self._find(code)['id'], note)
        return {'message': self.env._('Terima kasih. Usulan Anda sudah masuk ke daftar yang dibaca manajer.')}
