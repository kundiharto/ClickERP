"""Daftar tujuan petunjuk: semua jalur menu dan bagian Pengaturan yang benar-benar ada. Dijalankan di dalam `odoo-bin shell`
pada database yang memasang semua modul ClickERP, lalu keluarannya disimpan sebagai docs/ux/navigation_targets.json:

    odoo-bin shell -c /etc/odoo/odoo.conf -d <db-uji> --no-http --log-level=error < scripts/navigation_targets.py > docs/ux/navigation_targets.json

Hanya membaca. Dipakai scripts/check_actionable_guidance.py untuk memeriksa jalur dan ID aksi yang ditulis di kode.
"""
import json
import sys

from lxml import etree

service = env(context={**env.context, 'lang': 'id_ID'})['clickerp.guide.service'].sudo()  # noqa: F821  (env disediakan oleh shell)
actions = {}
for model in ('ir.actions.act_window', 'ir.actions.client', 'ir.actions.server'):
    records = service.env[model].search([])
    for action in records:
        xmlid = action.get_external_id()[action.id]
        if xmlid:
            groups = (action.group_ids if 'group_ids' in action._fields else service.env['res.groups']) or service._menu_groups(action)
            actions[xmlid] = {'type': model, 'model': getattr(action, 'res_model', '') or '', 'groups': sorted(filter(None, groups.get_external_id().values()))}
arch = etree.fromstring(service.env['res.config.settings']._get_view_cache(None, 'form')['arch'])
json.dump({
    'menus': [{'path': list(path), 'action': xmlid} for path, xmlid, _module, _setting, _menu in service._menu_paths()],
    'settings': [{'path': list(path), 'module': module, 'setting': setting} for path, _xmlid, module, setting, _menu in service._setting_paths()],
    'setting_ids': {app.get('name'): sorted({node.get('id') for node in app.iter('setting') if node.get('id')}) for app in arch.iter('app') if app.get('name')},
    'actions': dict(sorted(actions.items())),
}, sys.stdout, ensure_ascii=False, indent=1)
