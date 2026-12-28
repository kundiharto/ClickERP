"""Isi buatan untuk tes, supaya tes tidak bergantung pada artikel yang sedang ditulis."""
import json
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

from odoo.addons.clickerp_help.models import service

LINK = {'label': 'Buka pengguna', 'url': '/odoo/users', 'required_permissions': ['base.group_erp_manager'],
        'menu_xmlid': 'base.menu_action_res_users', 'action_xmlid': 'base.action_res_users'}
HELP = {'label': 'Buka panduan', 'url': '/odoo/help', 'required_permissions': ['base.group_user'],
        'menu_xmlid': 'clickerp_help.menu_root', 'action_xmlid': 'clickerp_help.action_help'}


def case(code, **extra):
    ready = extra.get('availability', 'ready') == 'ready'
    return {
        'id': code, 'title': f'Judul {code}', 'summary': f'Ringkasan {code}', 'problem': f'Masalah {code}', 'primary_role': 'sales-b2b', 'related_roles': [],
        'department': 'Penjualan', 'level': code.split('-')[1], 'category': 'daily_ops', 'modules': ['clickerp_help'], 'tags': [], 'visibility': 'all_internal',
        'required_permissions': [], 'status': 'verified' if ready else 'planned', 'feature_status': 'active', 'availability': 'ready', 'review_state': 'current' if ready else None,
        'review_reasons': [], 'sandbox_anchor': None, 'last_verified_at': None, 'menu_paths': [], 'deep_links': [], 'friction': {}, 'searchable_text': code.lower(), **extra}


TUTORIALS = [
    case('SLB-L1-01', images=[{'src': '/clickerp_help/static/panduan/bank/01-impor.webp', 'alt': 'Jendela "impor" <b>'}], deep_links=[HELP, LINK], friction={'friction_level': 'moderate', 'friction_refs': ['FRIC-UJI-01']}),
    case('SLB-L1-02', availability='planned'),
    case('SLB-L2-01', availability='gap_waiting_feature', feature_status='missing'),
    case('SLB-L3-01', visibility='role_restricted', required_permissions=['base.group_partner_manager']),
    case('MGT-L4-01', primary_role='manajer-direksi', visibility='management_only'),
    case('ITM-L4-01', primary_role='it-markom', visibility='admin_only'),
    case('ITM-L4-02', primary_role='it-markom', visibility='nilai_baru'),
]
BODY = """## 1. Kartu Identitas

Teks <script>alert(1)</script> dan <img src=x onerror=alert(1)>.

[jahat](javascript:alert(1)) [luar](https://evil.example/x) [boleh](/odoo/help) [terkunci](/odoo/users) [rahasia](/help/ITM-L4-01)

## 4. Langkah Penyelesaian & Titik Estafet

1. Klik **Impor**.

## 5. Aturan & Guardrail di Balik Layar

Aturannya.
"""
INTERNAL = 'RAHASIA-BAGIAN-DELAPAN'
FRICTION = {'items': [{
    'id': 'FRIC-UJI-01', 'title': 'RAHASIA-FRICTION', 'tutorial_ids': ['SLB-L1-01', 'ITM-L4-01'], 'priority': 'P1', 'observed_steps': ['a', 'b'], 'control_steps': ['b'],
    'current_steps_count': 2, 'target_steps_count': 1, 'proposed_solution_type': 'ux_smart_default', 'proposed_permission_mode': 'always_on_default', 'requires_ai': False,
    'frequency': 'daily', 'status': 'open', 'evidence': [], 'module_key': 'clickerp_help'}]}


def use_sample_content(case_class):
    folder = Path(tempfile.mkdtemp(prefix='clickerp-help-'))
    case_class.addClassCleanup(shutil.rmtree, folder)
    index = {
        'roles': [{'slug': slug, 'name': slug, 'department': 'Uji', 'summary': 'Uji', 'rbac': rbac} for slug, rbac in (
            ('sales-b2b', ['base.group_partner_manager']), ('manajer-direksi', ['clickerp_help.group_help_manager']), ('it-markom', ['base.group_system']))],
        'modules': {'clickerp_help': {'name': 'Pusat Panduan'}}, 'tutorials': TUTORIALS,
        'route_to_tutorials': {'/odoo/help': ['SLB-L1-01', 'ITM-L4-01']}, 'route_targets': {'/odoo/help': 'clickerp_help'}}
    (folder / 'tutorials_index.json').write_text(json.dumps(index))
    (folder / 'friction_backlog.json').write_text(json.dumps(FRICTION))
    for name, text in (('isi', BODY), ('internal', INTERNAL)):
        (folder / name).mkdir()
        for code in ('SLB-L1-01', 'SLB-L3-01', 'MGT-L4-01', 'ITM-L4-01'):
            (folder / name / f'{code}.md').write_text(text)
    for patcher in (patch.object(service, 'CONTENT', folder), patch.object(service, '_cache', {})):
        patcher.start()
        case_class.addClassCleanup(patcher.stop)
    return folder
