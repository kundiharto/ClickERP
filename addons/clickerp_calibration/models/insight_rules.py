from odoo.tools import format_date

from odoo.addons.clickerp_insights.models.insight_rules import MAX_IDS, _result, rule

MANAGERS = ('clickerp_quality.group_quality_manager', 'maintenance.group_equipment_manager')


@rule('calibration_due', ['maintenance.equipment'])
def calibration_due(env):
    """Semua karyawan boleh membaca daftar alat, tetapi yang diingatkan hanya pengelola mutu dan perawatan, serta teknisi alatnya."""
    tools = env['maintenance.equipment']._calibration_to_do()
    if not any(env.user.has_group(g) for g in MANAGERS):
        tools = tools.filtered(lambda e: (e.technician_user_id or e.category_id.sudo().technician_user_id) == env.user)
    if not tools:
        return None
    count = {state: len(tools.filtered(lambda e: e.calibration_state == state)) for state in ('late', 'urgent', 'soon', 'none')}
    parts = [f'{count[state]} {text}' for state, text in (('late', 'sudah lewat jadwal'), ('urgent', 'tinggal beberapa hari'), ('soon', 'mendekati jadwal'), ('none', 'belum dijadwalkan')) if count[state]]
    first, body = tools[0], f'{", ".join(parts).capitalize()}. '
    body += f'Paling awal: {first.display_name}, {format_date(env, first.calibration_due)}.' if first.calibration_due else 'Buka alatnya, lalu klik “Jadwalkan Kalibrasi”.'
    return _result(f'{len(tools)} alat standar perlu dikalibrasi', body, 'critical' if count['late'] or count['urgent'] else 'warning' if count['soon'] else 'info',
                   'maintenance.equipment', [('id', 'in', tools.ids[:MAX_IDS])], len(tools))
