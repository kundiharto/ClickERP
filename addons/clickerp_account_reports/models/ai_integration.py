"""Alat AI: membaca laporan keuangan dengan hak pengguna (hanya baca, langsung jalan)."""
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_ai.models.ai_tools import ToolError, _dump, register_tool

KEYS = ['neraca', 'laba_rugi', 'neraca_saldo', 'buku_besar', 'buku_besar_mitra', 'umur_piutang', 'umur_hutang', 'ringkasan_eksekutif']
MAX_ROWS = 120


def tool_financial_report(env, args, ctx):
    if 'clickerp_key' not in env['account.report']._fields:
        raise ToolError('Modul Laporan Keuangan belum terpasang.')
    rep = env['account.report'].search([('clickerp_key', '=', args.get('report'))], limit=1)
    if not rep:
        raise ToolError(f"Laporan tidak dikenal. Pilihan: {', '.join(KEYS)}")
    opts = {'date_from': args.get('date_from'), 'date_to': args.get('date_to'), 'include_draft': bool(args.get('include_draft')),
            'comparison': {'number': int(args.get('compare_periods') or 0), 'type': args.get('compare_type') or 'previous_period'}}
    if not opts['date_to']:
        opts.pop('date_to')
        opts.pop('date_from')
    try:
        data = rep.clickerp_get_report(opts)
    except (UserError, AccessError) as exc:
        raise ToolError(str(exc)) from exc
    cols = [f"{c['label']} {c.get('sub') or ''}".strip() for c in data['columns']]
    rows = [{'baris': ('  ' * l['level']) + l['name'], 'nilai': [c['text'] for c in l['columns']]} for l in data['lines'][:MAX_ROWS]]
    return _dump({'laporan': data['report']['name'], 'mata_uang': data['currency'], 'opsi': data['options'], 'kolom': cols, 'baris': rows,
                  'terpotong': len(data['lines']) > MAX_ROWS,
                  'catatan': 'Baris Buku Besar/Umur hanya tingkat akun/mitra; gunakan search_records pada account.move.line untuk rinci.'})


register_tool('financial_report', tool_financial_report,
              'Baca laporan keuangan resmi (hanya baca). report: ' + ', '.join(KEYS) + '. Tanggal ISO (YYYY-MM-DD); untuk neraca/umur cukup date_to. '
              'compare_periods 0-3 untuk membandingkan periode (compare_type: previous_period|previous_year).',
              {'type': 'object', 'properties': {'report': {'type': 'string', 'enum': KEYS}, 'date_from': {'type': 'string'},
                                                 'date_to': {'type': 'string'}, 'compare_periods': {'type': 'integer'},
                                                 'compare_type': {'type': 'string'}, 'include_draft': {'type': 'boolean'}},
               'required': ['report']})
