"""Daftar alat yang boleh keluar lewat pintu MCP. Alat baru dari modul lain TIDAK otomatis terbuka: harus ditulis di sini beserta bidangnya."""
import json
import time

from odoo import models

from odoo.addons.clickerp_ai.models.ai_tools import TOOLS, WRITE_TOOLS, ToolError, can_see_cost, run_tool

from .tools import MAX_PENDING

COST = 'cost'
FREE = 'free'
ANY = 'any'
COST_METRIC_AREAS = ('sourcing', 'commercial')
PAY_REPORTS = ('buku_besar_mitra', 'umur_hutang', 'umur_piutang')


def _guard_metrics(env, args):
    if args.get('area') in COST_METRIC_AREAS and not can_see_cost(env):
        raise ToolError('Bidang ini memuat harga beli atau margin, yang tidak dibuka untuk koneksi ini.')


def _filter_report(env, args, data):
    """Baris laporan per mitra yang menyangkut karyawan disamarkan. Jumlah total ikut disamarkan, karena selisihnya membuka nilai yang disembunyikan."""
    if args.get('report') not in PAY_REPORTS or 'hr.employee' not in env or not isinstance(data.get('baris'), list):
        return data
    staff = env['hr.employee'].sudo().with_context(active_test=False).search([])
    names = {n.strip().lower() for r in (staff, staff.work_contact_id) for rec in r for n in (rec.name, rec.display_name) if n}
    unnamed = 'hr.payslip' in env and bool(env['account.move.line'].sudo().search_count([
        ('move_id', 'in', env['hr.payslip'].sudo().search([('move_id', '!=', False)]).move_id.ids), ('partner_id', '=', False)], limit=1))
    label = [str(row.get('baris') or '').strip().lower() for row in data['baris']]
    hide = {i for i, name in enumerate(label) if name in names or unnamed and name == 'tanpa nilai'}
    if hide:
        hide |= {i for i, name in enumerate(label) if name.startswith('total')}
        data['catatan'] = 'Saldo karyawan dan jumlah totalnya disamarkan.'
    for i in hide:
        row = data['baris'][i]
        row.update(baris=row['baris'] if label[i].startswith('total') or label[i] == 'tanpa nilai' else '(karyawan)', nilai=['disamarkan' for _v in row.get('nilai') or []])
    return data


# nama alat: (judul, bidang, keterangan tambahan). Bidang: kode area, 'any' (selalu), atau 'free' (butuh Pencarian data bebas).
CATALOG = {
    'ringkasan_pelanggan': ('Ringkasan pelanggan', 'sales', {'models': ['res.partner']}),
    'ringkasan_penjualan': ('Ringkasan penjualan', 'sales', {'models': ['sale.order']}),
    'usulkan_penawaran': ('Usulkan draf penawaran', 'sales', {'models': ['sale.order']}),
    'cek_stok': ('Cek stok', 'stock', {'models': ['stock.quant']}),
    'stock_cover': ('Perkiraan stok habis', 'stock', {'models': ['clickerp.forecast', 'stock.move']}),
    'piutang_jatuh_tempo': ('Piutang jatuh tempo', 'finance', {'models': ['account.move']}),
    'financial_report': ('Laporan keuangan', 'finance', {'models': ['account.report', 'account.move'], 'filter': _filter_report}),
    'forecast_cashflow': ('Prakiraan arus kas', 'finance', {'models': ['clickerp.forecast', 'account.move']}),
    'payment_profile': ('Kebiasaan bayar pelanggan', 'finance', {'models': ['clickerp.forecast', 'account.move']}),
    'list_anomalies': ('Anomali transaksi', 'finance', {'models': ['clickerp.anomaly'], COST: True}),
    'pi_search_products': ('Cari produk', 'product', {'models': ['pi.matching.service'], 'group': 'clickerp_pi_core.group_pi_user'}),
    'pi_compare_specs': ('Bandingkan spesifikasi', 'product', {'models': ['pi.product.spec'], 'group': 'clickerp_pi_core.group_pi_user'}),
    'pi_content_ideas': ('Ide konten produk', 'product', {'models': ['pi.content.idea.wizard'], 'group': 'clickerp_pi_core.group_pi_user'}),
    'pi_demand_forecast': ('Prakiraan permintaan', 'product', {'models': ['pi.demand.forecast'], 'group': 'clickerp_pi_core.group_pi_user'}),
    'pi_metrics': ('Angka Product Intelligence', 'product', {'models': ['pi.analytics'], 'group': 'clickerp_pi_core.group_pi_user', 'guard': _guard_metrics}),
    'pi_supplier_summary': ('Ringkasan pemasok', 'product', {'models': ['pi.supplier.profile'], 'group': 'clickerp_pi_core.group_pi_cost', COST: True}),
    'tiket_terbuka': ('Tiket terbuka', 'service', {'models': ['clickerp.helpdesk.ticket']}),
    'pekerjaan_hari_ini': ('Pekerjaan hari ini', ANY, {'models': ['clickerp.insight']}),
    'status_usulan': ('Status usulan', ANY, {'propose': True}),
    'list_models': ('Daftar jenis data', FREE, {}),
    'describe_model': ('Kolom sebuah data', FREE, {}),
    'search_records': ('Cari data', FREE, {}),
    'get_record': ('Baca satu data', FREE, {}),
    'aggregate': ('Hitung ringkasan data', FREE, {}),
    'forecast_series': ('Prakiraan deret waktu', FREE, {'models': ['clickerp.forecast']}),
    'propose_create': ('Usulkan data baru', FREE, {}),
    'propose_update': ('Usulkan perubahan data', FREE, {}),
    'propose_action': ('Usulkan tindakan', FREE, {}),
}

_TYPES = {'string': str, 'integer': int, 'number': (int, float), 'boolean': bool, 'array': list, 'object': dict}


def check_arguments(schema, args, path=''):
    """Pemeriksaan bentuk argumen terhadap skema alat (jenis, wajib, pilihan). Melempar ToolError yang bisa dibaca AI."""
    for name in schema.get('required') or []:
        if args.get(name) in (None, ''):
            raise ToolError(f'Argumen “{path}{name}” wajib diisi.')
    properties = schema.get('properties') or {}
    unknown = sorted(set(args) - set(properties))
    if unknown and properties is not None and 'properties' in schema:
        raise ToolError(f'Argumen tidak dikenal: {", ".join(path + str(u) for u in unknown)}. Yang tersedia: {", ".join(properties) or "tidak ada"}.')
    for name, value in args.items():
        spec = properties.get(name) or {}
        kinds = spec.get('type')
        if value is None or not kinds:
            continue
        kinds = kinds if isinstance(kinds, list) else [kinds]
        if not any(isinstance(value, _TYPES[k]) and not (isinstance(value, bool) and k in ('integer', 'number')) for k in kinds):
            raise ToolError(f'Argumen “{path}{name}” harus berjenis {" atau ".join(kinds)}.')
        if spec.get('enum') and value not in spec['enum']:
            raise ToolError(f'Argumen “{path}{name}” harus salah satu dari: {", ".join(map(str, spec["enum"]))}.')
        if isinstance(value, dict) and 'properties' in spec:
            check_arguments(spec, value, f'{path}{name}.')
        if isinstance(value, list) and 'properties' in (spec.get('items') or {}):
            for i, item in enumerate(value):
                if not isinstance(item, dict):
                    raise ToolError(f'Argumen “{path}{name}[{i}]” harus berjenis object.')
                check_arguments(spec['items'], item, f'{path}{name}[{i}].')


class McpConnection(models.Model):
    _inherit = 'clickerp.mcp.connection'

    def _user_env(self, ip='', started=None):
        """Lingkungan kerja alat: pengguna pemilik (bukan sudo), ditambah penanda yang hanya mempersempit hak."""
        self.ensure_one()
        user = self.user_id
        return self.env(user=user.id, su=False, context={
            'lang': user.lang or 'id_ID', 'tz': user.tz or 'Asia/Jakarta', 'clickerp_ai_external': True, 'clickerp_ai_hide_cost': not self.show_cost,
            'clickerp_mcp_log': {'connection_id': self.id, 'ip': ip, 'started': started or time.monotonic()}})

    def _tool_open(self, env, name):
        """Apakah alat ini terbuka untuk koneksi ini: cakupan, hak pengguna, dan modul yang terpasang."""
        if name not in CATALOG or name not in TOOLS:
            return False
        me = self.sudo()
        _title, area, rule = CATALOG[name]
        if area == FREE and not me.free_search or area not in (FREE, ANY) and area not in me._areas():
            return False
        if (name in WRITE_TOOLS or rule.get('propose')) and not me.allow_propose:
            return False
        if rule.get(COST) and not can_see_cost(env):
            return False
        if rule.get('group') and not env.user.has_group(rule['group']):
            return False
        return all(m in env and (env[m]._abstract or env[m]._transient or env[m].has_access('read')) for m in rule.get('models') or [])

    def _list_tools(self, env):
        tools = []
        for name in sorted(CATALOG):
            if not self._tool_open(env, name):
                continue
            title = CATALOG[name][0]
            _fn, description, schema = TOOLS[name]
            schema = dict(schema, properties=schema.get('properties') or {}, additionalProperties=False)
            tools.append({'name': name, 'title': title, 'description': description, 'inputSchema': schema,
                          'annotations': {'title': title, 'readOnlyHint': name not in WRITE_TOOLS, 'destructiveHint': False,
                                          'idempotentHint': name not in WRITE_TOOLS, 'openWorldHint': False}})
        return tools

    def _call_tool(self, env, name, args):
        """→ (hasil MCP, ditolak?). Penolakan ikut tercatat di log."""
        conversation = self._get_conversation().with_env(env)
        log = env['clickerp.ai.log']
        try:
            check_arguments(dict(TOOLS[name][2], properties=TOOLS[name][2].get('properties') or {}), args)
            rule = CATALOG[name][2]
            if rule.get('guard'):
                rule['guard'](env, args)
            if name in WRITE_TOOLS and env['clickerp.ai.action'].search_count([('conversation_id', '=', conversation.id), ('state', '=', 'pending')]) >= MAX_PENDING:
                raise ToolError(f'Sudah ada {MAX_PENDING} usulan yang menunggu. Minta pengguna memutuskannya di ClickERP dulu.')
        except ToolError as exc:
            log._record(conversation, 'tool_error', name, args, str(exc))
            return {'content': [{'type': 'text', 'text': str(exc)}], 'isError': True}, True
        text, is_error = run_tool(env, conversation, name, args)
        result = {'content': [{'type': 'text', 'text': text}], 'isError': is_error}
        if not is_error:
            try:
                data = json.loads(text)
            except ValueError:
                data = None  # hasil terpotong atau berupa kalimat: cukup teksnya
            if isinstance(data, (dict, list)):
                data = data if isinstance(data, dict) else {'data': data}
                if rule.get('filter'):
                    data = rule['filter'](env, args, data)
                result = {'content': [{'type': 'text', 'text': json.dumps(data, ensure_ascii=False)}], 'structuredContent': data, 'isError': False}
            elif rule.get('filter') and args.get('report') in PAY_REPORTS:
                # Hasil terpotong tidak bisa disaring dengan pasti, jadi tidak dikirim.
                return {'content': [{'type': 'text', 'text': 'Laporan terlalu panjang. Persempit periodenya.'}], 'isError': True}, False
        return result, is_error
