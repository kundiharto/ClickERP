"""Audit menu aktual ClickERP. Dijalankan di dalam `odoo-bin shell` pada database yang memasang semua modul ClickERP:

    odoo-bin shell -c /etc/odoo/odoo.conf -d <db-uji> --no-http --log-level=error < tools/tutorials_audit.py > actual_menu_map.json

Hanya membaca. Pengguna contoh per peran dibuat di dalam transaksi yang selalu dibatalkan. Lihat docs/tutorials/README.md.
"""
import ast
import hashlib
import json
import os
import re
import sys

from lxml import etree

ROOTS = [('/mnt/clickerp-addons', 'addons'), ('/opt/odoo/addons', 'odoo/addons'), ('/opt/odoo/odoo/addons', 'odoo/odoo/addons')]
ctx = {'lang': 'id_ID', 'ir.ui.menu.full_list': True}
ENV = env(context={**env.context, **ctx})  # noqa: F821  (env disediakan oleh shell)
MAX_ACTIONS = 30


# ---------------------------------------------------------------- bukti berkas
def module_dir(module):
    for real, shown in ROOTS:
        if os.path.isdir(f'{real}/{module}'):
            return f'{real}/{module}', f'{shown}/{module}'
    return None, None


INDEX = {}


def index_module(module):
    """{nama id XML: 'berkas:baris'} untuk satu modul, dibaca dari berkas sumbernya."""
    if module in INDEX:
        return INDEX[module]
    out = INDEX[module] = {}
    real, shown = module_dir(module)
    if not real:
        return out
    for base, dirs, files in os.walk(real):
        dirs[:] = sorted(d for d in dirs if d not in ('static', 'tests', 'i18n', 'node_modules', 'demo'))
        for name in sorted(files):
            if name.endswith('.xml'):
                path = os.path.join(base, name)
                with open(path, encoding='utf-8', errors='replace') as handle:
                    for number, line in enumerate(handle, 1):
                        for found in re.findall(r"""\bid=["']([\w.]+)["']""", line):
                            out.setdefault(found.split('.')[-1] if found.startswith(module + '.') else found, f'{shown}{path[len(real):]}:{number}')
    return out


def source(xmlid):
    if not xmlid or '.' not in xmlid:
        return ''
    module, name = xmlid.split('.', 1)
    return index_module(module).get(name, '')


def client_tags():
    """{tag aksi klien: (berkas JS, [berkas templat di folder yang sama])}"""
    out = {}
    for real, shown in ROOTS:
        for module in sorted(os.listdir(real)):
            top = f'{real}/{module}/static/src'
            for base, _dirs, files in os.walk(top):
                for name in sorted(files):
                    if not name.endswith('.js'):
                        continue
                    path = os.path.join(base, name)
                    with open(path, encoding='utf-8', errors='replace') as handle:
                        text = handle.read()
                    if 'category("actions")' not in text and "category('actions')" not in text and 'actionRegistry' not in text:
                        continue
                    for tag in re.findall(r"""(?:category\(["']actions["']\)|actionRegistry)\s*\.add\(\s*["']([\w.\-]+)["']""", text):
                        out.setdefault(tag, (f'{shown}{path[len(real):]}', [os.path.join(base, f) for f in sorted(files) if f.endswith('.xml')]))
    return out


TAGS = client_tags()


def template_buttons(paths):
    out = []
    for path in paths:
        try:
            root = etree.parse(path).getroot()
        except etree.XMLSyntaxError:
            continue
        for node in root.iter('button'):
            label = ' '.join(''.join(node.itertext()).split()) or node.get('title') or node.get('aria-label') or ''
            if label and label not in out and len(label) <= 60 and not label.startswith('{'):
                out.append(label)
    return out[:MAX_ACTIONS]


# ---------------------------------------------------------------- nama di layar
def sidebar_labels():
    with open('/mnt/clickerp-addons/clickerp_dashboard/static/src/sidebar/menu_map.js', encoding='utf-8') as handle:
        text = handle.read()
    return dict(re.findall(r'"([\w.]+)": \["[\w-]+", "([^"]+)"\]', text))


LABELS = sidebar_labels()
menus = ENV['ir.ui.menu'].with_context(active_test=False).search([])
XMLID = menus.get_external_id()
by_id = {m.id: m for m in menus}


def chain(menu):
    out = []
    while menu:
        out.insert(0, menu)
        menu = menu.parent_id
    return out


# ---------------------------------------------------------------- siapa yang melihat
Users = ENV['res.users'].with_context(no_reset_password=True, tracking_disable=True, mail_create_nolog=True)
roles = ENV['res.groups'].search([('privilege_id', '=', ENV.ref('clickerp_roles.privilege_roles').id)], order='sequence, id')
role_ids = {g.get_external_id()[g.id]: g for g in roles}
viewers = {'base.group_user': ENV.ref('base.group_user'), **role_ids}
visible = {}
for number, (xmlid, group) in enumerate(viewers.items()):
    person = Users.create({'name': f'Audit {number}', 'login': f'audit.{number}@example.invalid', 'group_ids': [(6, 0, group.ids)]})
    visible[xmlid] = ENV['ir.ui.menu'].with_user(person)._visible_menu_ids(False)
no_one = ENV.ref('base.group_no_one')


def _auditor_reads(model):
    from odoo.addons.clickerp_roles.models.auditor import _readable
    return _readable(model)


def permissions(menu):
    """(grup yang salah satunya diperlukan, sumbernya)."""
    for level in reversed(chain(menu)):
        if level.group_ids:
            return sorted(level.group_ids.get_external_id().values()), 'menu' if level == menu else 'menu_induk'
    model = getattr(menu.action, 'res_model', None) or getattr(menu.action, 'model_name', None)
    if model and model in ENV:
        groups = ENV['ir.access']._get_groups_with_access(model, 'read')
        # Batas peran Auditor ada di kode, bukan di daftar izin, jadi model yang tertutup baginya dikeluarkan di sini.
        auditor = ENV.ref('clickerp_roles.role_auditor', raise_if_not_found=False)
        if auditor and auditor in groups and not _auditor_reads(model):
            groups -= auditor
        if groups:
            return sorted(filter(None, groups.get_external_id().values())), 'hak_baca_model'
    return ['base.group_user'], 'semua_pengguna_internal'


# ---------------------------------------------------------------- tombol
def form_buttons(action):
    model = action.res_model
    if model not in ENV:
        return [], ''
    Model = ENV[model]
    explicit = {v.view_mode: v.view_id for v in action.view_ids}
    modes = [m.strip() for m in (action.view_mode or '').split(',') if m.strip()]
    out, view_file = [], ''
    for mode in ('form', 'list', 'kanban'):
        if mode not in modes and mode != 'form':
            continue
        view = explicit.get(mode) or (action.view_id if action.view_id.type == mode else None)
        try:
            data = Model._get_view(view.id if view else None, mode)
        except Exception:  # noqa: BLE001
            continue
        arch, used = data
        if not view_file or mode == modes[0]:
            view_file = source(used.get_external_id().get(used.id, '')) if used else view_file
        if mode == 'form':
            nodes = arch.xpath('//header//button | //div[@name="button_box"]//button[@string]')
        else:
            nodes = arch.xpath('//header//button')
        for node in nodes:
            label = ' '.join((node.get('string') or ''.join(node.itertext())).split())
            if label and node.get('invisible') not in ('1', 'True') and label not in out:
                out.append(label)
    if modes and modes[0] in ('list', 'kanban', 'form') and Model.has_access('create') and "'create': False" not in (action.context or '') and '"create": false' not in (action.context or ''):
        out.insert(0, 'Baru')
    return out[:MAX_ACTIONS], view_file


entries, problems = [], []
for menu in menus.sorted(lambda m: m.parent_path):
    if not menu.action:
        continue
    action = menu.action
    line = chain(menu)
    xmlid = XMLID.get(menu.id) or ''
    action_xmlid = action.get_external_id().get(action.id) or ''
    app = line[0]
    names = [LABELS.get(XMLID.get(app.id), app.name)] + [m.name for m in line[1:]]
    module = xmlid.split('.')[0] or 'data_pengguna'
    perms, perm_source = permissions(menu)
    # induk yang tertutup menyembunyikan seluruh cabangnya, jadi setiap tingkat harus tampil
    seen_by = [r for r in viewers if all(m.id in visible[r] for m in line)]
    technical = any(no_one in m.group_ids and len(m.group_ids) == 1 for m in line)
    notes, buttons, component = [], [], ''
    status = 'active'
    if action._name == 'ir.actions.act_window':
        buttons, component = form_buttons(action)
        target = action.res_model
        if target not in ENV:
            status = 'stub'
            notes.append(f'Model {target} tidak terpasang.')
    elif action._name == 'ir.actions.client':
        target = action.tag
        found = TAGS.get(action.tag)
        if found:
            component, buttons = found[0], template_buttons(found[1])
        elif action.tag not in ('reload', 'menu', 'home'):
            status = 'stub'
            notes.append(f'Komponen untuk tag {action.tag} tidak ditemukan.')
    elif action._name == 'ir.actions.act_url':
        target = action.url
        if re.match(r'https?:', action.url or ''):
            status = 'disabled'
            notes.append('Menunjuk alamat di luar aplikasi.')
    else:
        target = action.model_name or ''
        notes.append('Aksi server: tujuannya ditentukan saat diklik.')
    if not menu.active or not all(m.active for m in line):
        status = 'disabled'
        notes.append('Menu diarsipkan.')
    elif technical:
        status = 'disabled'
        notes.append('Hanya tampil dalam mode pengembang.')
    elif not seen_by:
        status = 'disabled'
        notes.append('Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus.')
    path = getattr(action, 'path', '') or ''
    route = action.url if action._name == 'ir.actions.act_url' else f'/odoo/{path}' if path else f'/odoo/action-{action_xmlid}' if action_xmlid else f'/odoo/action-{action.id}'
    if app.name != names[0]:
        notes.append(f'Judul aplikasi di bilah atas: {app.name}.')
    menu_file = source(xmlid)
    if not menu_file:
        problems.append(xmlid)
    entries.append({
        'module_key': module, 'module_name': '', 'menu_path': ' ▸ '.join(names), 'route_url': route,
        'view_or_component': component or menu_file, 'menu_source': menu_file, 'menu_xmlid': xmlid, 'action_xmlid': action_xmlid,
        'target': target or '', 'required_permissions': perms, 'permission_source': perm_source, 'visible_to_roles': seen_by,
        'implementation_status': status, 'key_actions': buttons, 'notes': ' '.join(notes),
    })

# ---------------------------------------------------------------- modul dan alamat HTTP
modules = {}
for mod in ENV['ir.module.module'].search([('state', '=', 'installed')], order='name'):
    own = [e for e in entries if e['module_key'] == mod.name]
    if not mod.name.startswith('clickerp_') and not own:
        continue
    real, shown = module_dir(mod.name)
    modules[mod.name] = {'name': mod.shortdesc, 'version': mod.latest_version, 'source': f'{shown}/__manifest__.py',
                         'menus': len(own), 'active': sum(e['implementation_status'] == 'active' for e in own)}
for entry in entries:
    entry['module_name'] = modules.get(entry['module_key'], {}).get('name', '')

routes = []
seen = set()
for real, shown in ROOTS[:1]:
    for module in sorted(os.listdir(real)):
        top = f'{real}/{module}/controllers'
        for base, _dirs, files in os.walk(top):
            for name in sorted(f for f in files if f.endswith('.py')):
                path = os.path.join(base, name)
                with open(path, encoding='utf-8') as handle:
                    tree = ast.parse(handle.read())
                for fn in ast.walk(tree):
                    if not isinstance(fn, ast.FunctionDef):
                        continue
                    for deco in fn.decorator_list:
                        if isinstance(deco, ast.Call) and getattr(deco.func, 'attr', getattr(deco.func, 'id', '')) == 'route':
                            options = {k.arg: ast.literal_eval(k.value) for k in deco.keywords if isinstance(k.value, (ast.Constant, ast.List, ast.Tuple))}
                            try:
                                urls = ast.literal_eval(deco.args[0]) if deco.args else options.get('route', [])
                            except ValueError:      # pembungkus route: alamatnya baru diketahui di pemakainya
                                print(f'{shown}{path[len(real):]}:{fn.lineno}: alamat halaman tidak terbaca, dilewati', file=sys.stderr)
                                continue
                            for url in [urls] if isinstance(urls, str) else urls:
                                routes.append({'module_key': module, 'url': url, 'type': options.get('type', 'http'), 'auth': options.get('auth', 'user'),
                                               'methods': list(options.get('methods') or []), 'source': f'{shown}{path[len(real):]}:{fn.lineno}'})


def digest(shown):
    for real, prefix in ROOTS:
        if shown.startswith(prefix + '/'):
            with open(real + shown[len(prefix):], 'rb') as handle:
                return hashlib.sha256(handle.read()).hexdigest()[:16]
    return ''


files = sorted({e[k].rsplit(':', 1)[0] if re.search(r':\d+$', e[k]) else e[k] for e in entries for k in ('view_or_component', 'menu_source') if e[k].startswith('addons/')})
result = {
    'schema_version': 1,
    'roles': {x: g.name for x, g in viewers.items()},
    'groups': {x: (g.full_name if hasattr(g, 'full_name') else g.name) for x, g in sorted(
        (x, ENV.ref(x)) for x in {p for e in entries for p in e['required_permissions']})},
    'modules': modules, 'entries': entries, 'http_routes': routes,
    'source_digests': {f: digest(f) for f in files},
}
env.cr.rollback()  # noqa: F821
sys.stderr.write('tanpa berkas sumber menu: %s\n' % problems)


def lines(value, indent=1):
    """Satu entri per baris supaya perubahan menu terbaca di diff."""
    pad = ' ' * indent
    if isinstance(value, dict) and indent < 3:
        return '{\n' + ',\n'.join(f'{pad}{json.dumps(k)}: {lines(v, indent + 1)}' for k, v in value.items()) + '\n' + ' ' * (indent - 1) + '}'
    if isinstance(value, list) and indent < 3:
        return '[\n' + ',\n'.join(pad + json.dumps(v, ensure_ascii=False) for v in value) + '\n' + ' ' * (indent - 1) + ']'
    return json.dumps(value, ensure_ascii=False)


print(lines(result))
