"""Mesin otomasi deklaratif: validasi, pratinjau, dan penerapan aksi.
Semua aksi berjalan dengan env PEMILIK otomasi (bukan sudo) sehingga tak bisa melampaui hak pemiliknya."""
import re
from datetime import timedelta

from odoo import fields
from odoo.tools import html_escape
from odoo.tools.misc import format_amount, formatLang

from odoo.addons.clickerp_ai.models.ai_tools import (
    ToolError, _check_values, _clean_domain, _get_model, _visible_fields)

SCHEDULES = {'15min': 15, 'hourly': 60, 'daily': 1440}
SCHEDULE_LABEL = {'15min': 'setiap 15 menit', 'hourly': 'setiap jam', 'daily': 'setiap hari'}
MAX_PER_RUN = 100
MAX_ACTIONS = 3
MAX_ACTIVE_PER_USER = 20
PLACEHOLDER = re.compile(r'\{([a-z_][a-z0-9_]*)\}')


def _text(action, key, limit):
    value = str(action.get(key) or '').strip()
    if not value:
        raise ToolError(f"Aksi '{action.get('type')}' butuh '{key}'.")
    return value[:limit]


def clean_automation(env, d):
    if not isinstance(d, dict):
        raise ToolError('Definisi otomasi harus berupa objek.')
    name = str(d.get('name') or '').strip()[:80]
    if not name:
        raise ToolError('Otomasi butuh name.')
    Model = _get_model(env, d.get('model'))
    visible = _visible_fields(Model)
    schedule = d.get('schedule') or 'hourly'
    mode = d.get('mode') or 'once_per_record'
    if schedule not in SCHEDULES:
        raise ToolError(f'schedule harus salah satu dari {sorted(SCHEDULES)}.')
    if mode not in ('once_per_record', 'each_run'):
        raise ToolError("mode harus 'once_per_record' atau 'each_run'.")
    if mode == 'each_run' and schedule == '15min':
        raise ToolError("mode 'each_run' minimal per jam (hindari spam).")
    actions = d.get('actions') or []
    if not 1 <= len(actions) <= MAX_ACTIONS:
        raise ToolError(f'Otomasi butuh 1–{MAX_ACTIONS} aksi.')
    clean_actions = []
    for a in actions:
        t = (a or {}).get('type')
        to = a.get('to') or 'owner'
        if to not in ('owner', 'record_user'):
            raise ToolError("'to' harus 'owner' atau 'record_user'.")
        if to == 'record_user' and not (visible.get('user_id', {}).get('relation') == 'res.users'):
            raise ToolError("'record_user' butuh kolom user_id pada model ini.")
        if t == 'notify':
            clean_actions.append({'type': t, 'to': to, 'message': _text(a, 'message', 300)})
        elif t == 'create_activity':
            if not hasattr(Model, 'activity_schedule'):
                raise ToolError('Model ini tidak mendukung aktivitas.')
            days = int(a.get('days') if a.get('days') is not None else 1)
            if not 0 <= days <= 90:
                raise ToolError('days harus 0–90.')
            clean_actions.append({'type': t, 'to': to, 'summary': _text(a, 'summary', 120), 'days': days})
        elif t == 'post_message':
            if not hasattr(Model, 'message_post'):
                raise ToolError('Model ini tidak mendukung catatan/chatter.')
            clean_actions.append({'type': t, 'message': _text(a, 'message', 300)})
        elif t == 'set_values':
            _get_model(env, Model._name, 'write')
            _check_values(Model, a.get('values'))
            clean_actions.append({'type': t, 'values': a['values']})
        else:
            raise ToolError(f"Tipe aksi '{t}' tidak dikenal. Pilihan: notify, create_activity, post_message, set_values.")
    return {'name': name, 'model': Model._name, 'domain': [list(x) if isinstance(x, tuple) else x for x in _clean_domain(d.get('domain'), Model)],
            'schedule': schedule, 'mode': mode, 'actions': clean_actions}


def _domain(clean):
    return [tuple(x) if isinstance(x, list) else x for x in clean['domain']]


def preview(env, clean):
    Model = _get_model(env, clean['model'])
    domain = _domain(clean)
    return {'count': Model.search_count(domain), 'sample': Model.search(domain, limit=5).mapped('display_name')}


def describe(clean, matches=None):
    parts = []
    for a in clean['actions']:
        if a['type'] == 'notify':
            parts.append(f"kirim notifikasi ke {'pemilik' if a['to'] == 'owner' else 'penanggung jawab rekaman'}: “{a['message']}”")
        elif a['type'] == 'create_activity':
            parts.append(f"buat aktivitas “{a['summary']}” (tenggat {a['days']} hari) untuk {'pemilik' if a['to'] == 'owner' else 'penanggung jawab rekaman'}")
        elif a['type'] == 'post_message':
            parts.append(f"tulis catatan di rekaman: “{a['message']}”")
        else:
            parts.append(f"ubah kolom {', '.join(a['values'])}")
    when = SCHEDULE_LABEL[clean['schedule']] + (', sekali per rekaman' if clean['mode'] == 'once_per_record' else ', setiap kali cocok')
    txt = f"Otomasi “{clean['name']}” ({clean['model']}, {when}): " + '; '.join(parts)
    if matches is not None:
        txt += f'. Cocok saat ini: {matches} rekaman.'
    return txt


def render(template, rec, visible):
    def sub(m):
        key = m.group(1)
        if key == 'id':
            return str(rec.id)
        if key == 'display_name':
            return rec.display_name or ''
        if key not in visible or visible[key]['type'] in ('one2many', 'many2many'):
            return '?'
        v = rec[key]
        field = rec._fields[key]
        try:
            if field.type == 'monetary' and rec[getattr(field, 'currency_field', None) or 'currency_id']:
                return format_amount(rec.env, v, rec[getattr(field, 'currency_field', None) or 'currency_id'])
            if field.type == 'float':
                return formatLang(rec.env, v, digits=2)
        except Exception:  # pylint: disable=broad-except
            pass
        return (v.display_name or '') if hasattr(v, 'display_name') else ('' if v is False or v is None else str(v))
    return PLACEHOLDER.sub(sub, template)


def apply_action(env, owner, rec, action, name):
    """Terapkan satu aksi pada satu rekaman dengan env pemilik."""
    visible = _visible_fields(rec)
    target = owner if action.get('to', 'owner') == 'owner' else rec.user_id
    t = action['type']
    if t == 'notify':
        if not target:
            raise ToolError('Rekaman tidak punya penanggung jawab.')
        env['mail.thread'].message_notify(
            partner_ids=[target.partner_id.id], subject=f'Otomasi: {name}',
            body=html_escape(render(action['message'], rec, visible)), model=rec._name, res_id=rec.id)
    elif t == 'create_activity':
        if not target:
            raise ToolError('Rekaman tidak punya penanggung jawab.')
        rec.activity_schedule('mail.mail_activity_data_todo',
                              date_deadline=fields.Date.today() + timedelta(days=action['days']),
                              summary=render(action['summary'], rec, visible), user_id=target.id)
    elif t == 'post_message':
        rec.message_post(body=html_escape(render(action['message'], rec, visible)), message_type='comment',
                         subtype_xmlid='mail.mt_note')
    elif t == 'set_values':
        rec.write(action['values'])
