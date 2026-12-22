"""Lapisan alat AI terhadap ORM.

Prinsip keamanan (tidak boleh dilonggarkan tanpa ADR):
1. SEMUA alat berjalan dengan `env` pengguna (hak akses + aturan rekaman berlaku); tidak ada `sudo()` untuk data bisnis.
2. Alat baca langsung jalan; alat tulis hanya MENGUSULKAN (rekaman clickerp.ai.action) — eksekusi hanya setelah pengguna menyetujui.
3. Model sistem/keamanan diblokir; kolom rahasia tidak pernah dikembalikan.
4. Hasil alat adalah DATA, bukan instruksi (diingatkan di prompt sistem).
"""
import json
import logging

from odoo.exceptions import AccessError, UserError, ValidationError

_logger = logging.getLogger(__name__)

MAX_LIMIT = 50
MAX_RESULT_CHARS = 12000
BLOCKED_MODELS = ('ir.', 'res.users', 'res.groups', 'base.', 'bus.', 'clickerp.ai.', 'mail.mail', 'mail.message',
                  'auth_', 'res.device', 'change.password', 'payment.token')
SECRET_FIELDS = {'password', 'password_crypt', 'totp_secret', 'api_key', 'oauth_access_token', 'signature_image',
                 'access_token', 'key', 'secret'}
# Model/kolom yang tidak boleh DITULIS lewat AI (boleh dibaca). Modul lain menambahkan isinya.
WRITE_DENIED_MODELS = set()
WRITE_DENIED_FIELDS = {}
DOMAIN_OPS = {'=', '!=', '>', '>=', '<', '<=', 'like', 'ilike', 'not like', 'not ilike', '=like', '=ilike',
              'in', 'not in', 'child_of', 'parent_of'}
AGG_OPS = {'sum', 'avg', 'min', 'max', 'count_distinct'}
GRANULARITIES = {'day', 'week', 'month', 'quarter', 'year'}
# Metode bisnis yang boleh diusulkan (selalu butuh persetujuan).
METHOD_WHITELIST = {
    'sale.order': {'action_confirm', 'action_cancel'},
    'purchase.order': {'button_confirm', 'button_cancel', 'button_approve'},
    'account.move': {'action_post'},
    'stock.picking': {'button_validate'},
    'crm.lead': {'action_set_won'},
}
# Nama awam untuk metode di daftar putih (dipakai uraian usulan di layar; metode lain tampil dengan nama teknisnya).
METHOD_LABELS = {
    'action_confirm': 'Konfirmasi', 'action_cancel': 'Batalkan', 'button_confirm': 'Konfirmasi pesanan', 'button_cancel': 'Batalkan',
    'button_approve': 'Setujui', 'action_post': 'Posting ke pembukuan', 'button_validate': 'Validasi (pindahkan stok)',
    'action_set_won': 'Tandai menang', 'action_close': 'Tutup', 'action_publish': 'Terbitkan', 'action_send': 'Kirim',
    'action_invoice_now': 'Tagih sekarang', 'action_sub_pause': 'Jeda langganan', 'action_sub_resume': 'Lanjutkan langganan',
    'action_sub_renew': 'Perpanjang langganan', 'action_mark_verified': 'Tandai terverifikasi',
}
DEFAULT_FIELDS = ('name', 'state', 'partner_id', 'amount_total', 'date_order', 'date', 'stage_id', 'email',
                  'phone', 'list_price', 'qty_available', 'user_id')


class ToolError(Exception):
    """Galat yang aman ditampilkan ke model AI (pesan Indonesia)."""


def _blocked(model):
    return any(model == b or model.startswith(b) for b in BLOCKED_MODELS)


def _get_model(env, model, mode='read'):
    if not isinstance(model, str) or model not in env:
        raise ToolError(f"Model '{model}' tidak ada.")
    if _blocked(model):
        raise ToolError(f"Model '{model}' tidak boleh diakses lewat AI.")
    Model = env[model]
    if Model._transient or Model._abstract:
        raise ToolError(f"Model '{model}' bukan model data bisnis.")
    if not Model.has_access(mode):
        raise ToolError(f"Anda tidak punya izin '{mode}' pada model '{model}'.")
    return Model


def _visible_fields(Model):
    out = {}
    for name, info in Model.fields_get(attributes=['type', 'string', 'relation', 'selection', 'readonly']).items():
        if name in SECRET_FIELDS or info['type'] in ('binary', 'image', 'properties', 'properties_definition'):
            continue
        out[name] = info
    return out


def _clean_domain(domain):
    if domain in (None, ''):
        return []
    if not isinstance(domain, list):
        raise ToolError('domain harus berupa daftar, mis. [["state","=","sale"]].')
    out = []
    for leaf in domain:
        if leaf in ('&', '|', '!'):
            out.append(leaf)
        elif isinstance(leaf, (list, tuple)) and len(leaf) == 3 and isinstance(leaf[0], str) and leaf[1] in DOMAIN_OPS:
            out.append((leaf[0], leaf[1], leaf[2]))
        else:
            raise ToolError(f'Kondisi domain tidak valid: {leaf!r}. Operator diizinkan: {sorted(DOMAIN_OPS)}')
    return out


def _pick_fields(Model, requested, visible):
    if requested:
        bad = [f for f in requested if f not in visible]
        if bad:
            raise ToolError(f'Kolom tidak tersedia: {bad}. Gunakan describe_model untuk melihat kolom.')
        return list(requested)
    return ['display_name'] + [f for f in DEFAULT_FIELDS if f in visible][:8]


def _cap(text):
    if len(text) > MAX_RESULT_CHARS:
        return text[:MAX_RESULT_CHARS] + '\n…[dipotong; persempit kueri]'
    return text


def _dump(obj):
    return _cap(json.dumps(obj, ensure_ascii=False, default=str))


# ---------------------------------------------------------------- alat baca
def tool_list_models(env, args, ctx):
    query = (args.get('query') or '').lower()
    rows = []
    for rec in env['ir.model'].sudo().search([('transient', '=', False)]):  # sudo hanya untuk daftar nama model
        m = rec.model
        if _blocked(m) or m not in env or env[m]._abstract:
            continue
        if query and query not in m.lower() and query not in (rec.name or '').lower():
            continue
        if env[m].has_access('read'):
            rows.append({'model': m, 'nama': rec.name})
    return _dump(sorted(rows, key=lambda r: r['model'])[:60])


def tool_describe_model(env, args, ctx):
    Model = _get_model(env, args.get('model'))
    fields = [
        {'nama': n, 'label': i['string'], 'tipe': i['type'], 'relasi': i.get('relation'),
         **({'pilihan': [s[0] for s in i['selection']]} if i.get('selection') and isinstance(i['selection'], list) else {})}
        for n, i in sorted(_visible_fields(Model).items())
    ]
    return _dump({'model': Model._name, 'kolom': fields[:120]})


def tool_search_records(env, args, ctx):
    Model = _get_model(env, args.get('model'))
    visible = _visible_fields(Model)
    domain = _clean_domain(args.get('domain'))
    fields = _pick_fields(Model, args.get('fields'), visible)
    limit = min(int(args.get('limit') or 20), MAX_LIMIT)
    order = args.get('order') or None
    if order and any(p.strip().split(' ')[0] not in visible and p.strip().split(' ')[0] != 'id' for p in order.split(',')):
        raise ToolError('order memakai kolom yang tidak ada.')
    total = Model.search_count(domain)
    rows = Model.search_read(domain, fields, limit=limit, order=order)
    return _dump({'total_cocok': total, 'ditampilkan': len(rows), 'data': rows})


def tool_get_record(env, args, ctx):
    Model = _get_model(env, args.get('model'))
    visible = _visible_fields(Model)
    fields = _pick_fields(Model, args.get('fields'), visible)
    rec = Model.browse(int(args.get('id') or 0)).exists()
    if not rec:
        raise ToolError('Rekaman tidak ditemukan atau tidak boleh Anda lihat.')
    return _dump(rec.read(fields)[0])


def tool_aggregate(env, args, ctx):
    Model = _get_model(env, args.get('model'))
    visible = _visible_fields(Model)
    domain = _clean_domain(args.get('domain'))
    groupby = args.get('groupby') or []
    for g in groupby:
        base, _, gran = str(g).partition(':')
        if base not in visible or not Model._fields[base].store or (gran and gran not in GRANULARITIES):
            raise ToolError(f"groupby tidak valid: {g!r} (granularitas tanggal: {sorted(GRANULARITIES)}).")
    aggregates = ['__count']
    for m in args.get('measures') or []:
        f, op = m.get('field'), m.get('op')
        if f not in visible or visible[f]['type'] not in ('integer', 'float', 'monetary') or op not in AGG_OPS:
            raise ToolError(f'measure tidak valid: {m!r} (kolom numerik; op: {sorted(AGG_OPS)}).')
        aggregates.append(f'{f}:{op}')
    rows = Model._read_group(domain, groupby, aggregates, limit=MAX_LIMIT)
    out = []
    for row in rows:
        item = {}
        for key, val in zip(list(groupby) + aggregates, row):
            item[key] = val.display_name if hasattr(val, 'display_name') else val
        out.append(item)
    return _dump(out)


# ---------------------------------------------------------------- alat usul (butuh persetujuan)
def write_denied(model, values=()):
    """Pesan penolakan bila AI tidak boleh menulis model/kolom ini; False bila boleh."""
    if model in WRITE_DENIED_MODELS:
        return f"AI tidak boleh mengubah '{model}'. Lakukan sendiri lewat tombol di layar."
    denied = set(values or ()) & WRITE_DENIED_FIELDS.get(model, set())
    return f"AI tidak boleh mengubah kolom {sorted(denied)} pada '{model}'." if denied else False


def execute_step(env, step):
    """Jalankan satu langkah dengan env pemanggil (hak akses berlaku). Melempar galat bila gagal atau tidak tuntas."""
    kind, model = step.get('kind'), step.get('model')
    if model not in env or _blocked(model):
        raise UserError(env._('Model tidak diizinkan.'))
    Model = env[model]
    denied = write_denied(model, step.get('values')) if kind in ('create', 'write') else False
    if denied:
        raise UserError(denied)
    if kind == 'create':
        rec = Model.with_context(partner_dedupe_enforce=True).create(step.get('values') or {})
        return env._('Dibuat: %s', rec.display_name)
    ids = step.get('res_ids') or []
    recs = Model.browse(ids).exists()
    if not ids or len(recs) != len(ids):
        raise UserError(env._('Sebagian rekaman sudah tidak ada.'))
    if kind == 'write':
        recs.write(step.get('values') or {})
        return env._('Diubah: %s', ', '.join(recs.mapped('display_name')[:3]))
    if kind == 'method':
        if step.get('method') not in METHOD_WHITELIST.get(model, ()):
            raise UserError(env._('Metode tidak diizinkan.'))
        getattr(recs, step['method'])()
        expect = step.get('expect')
        if expect:
            recs.invalidate_recordset([expect['field']])
            if any(r[expect['field']] not in expect['in'] for r in recs):
                raise UserError(env._('Langkah %(m)s pada %(r)s tidak tuntas.', m=step['method'], r=', '.join(recs.mapped('display_name')[:3])))
        return env._('%(m)s: %(r)s', m=step['method'], r=', '.join(recs.mapped('display_name')[:3]))
    raise UserError(env._('Jenis langkah tidak dikenal.'))


def _check_values(Model, values):
    if not isinstance(values, dict) or not values:
        raise ToolError('values harus objek berisi minimal satu kolom.')
    denied = write_denied(Model._name, values)
    if denied:
        raise ToolError(denied)
    visible = _visible_fields(Model)
    for k in values:
        if k not in visible or visible[k].get('readonly') and not Model._fields[k].store:
            raise ToolError(f"Kolom '{k}' tidak ada atau tidak dapat diisi.")


def _propose(env, ctx, kind, model, summary, **vals):
    action = env['clickerp.ai.action'].sudo().create({
        'conversation_id': ctx['conversation'].id, 'user_id': env.user.id, 'kind': kind, 'model': model,
        'summary': summary[:500], 'tool_use_id': ctx.get('tool_use_id'), **vals,
    })
    return (f'Usulan #{action.id} dicatat dan MENUNGGU persetujuan pengguna di jendela chat. '
            'Belum terlaksana — jangan katakan sudah selesai.')


def tool_propose_create(env, args, ctx):
    Model = _get_model(env, args.get('model'), 'create')
    values = args.get('values')
    _check_values(Model, values)
    return _propose(env, ctx, 'create', Model._name, f"Buat {Model._description or Model._name}: {args.get('reason') or ''}",
                    values=values)


def tool_propose_update(env, args, ctx):
    Model = _get_model(env, args.get('model'), 'write')
    values = args.get('values')
    _check_values(Model, values)
    ids = [int(i) for i in (args.get('ids') or [])][:50]
    recs = Model.browse(ids).exists()
    if not ids or len(recs) != len(ids):
        raise ToolError('ids kosong, tidak ada, atau tidak boleh Anda ubah.')
    recs.check_access('write')
    return _propose(env, ctx, 'write', Model._name,
                    f"Ubah {len(ids)} {Model._description or Model._name} ({', '.join(recs.mapped('display_name')[:3])}): {args.get('reason') or ''}",
                    res_ids=ids, values=values)


def tool_propose_action(env, args, ctx):
    model, method = args.get('model'), args.get('method')
    if method not in METHOD_WHITELIST.get(model, ()):
        raise ToolError(f'Metode tidak diizinkan. Daftar putih: {json.dumps({k: sorted(v) for k, v in METHOD_WHITELIST.items()})}')
    Model = _get_model(env, model, 'write')
    ids = [int(i) for i in (args.get('ids') or [])][:20]
    recs = Model.browse(ids).exists()
    if not ids or len(recs) != len(ids):
        raise ToolError('ids kosong, tidak ada, atau tidak boleh Anda akses.')
    recs.check_access('write')
    return _propose(env, ctx, 'method', model,
                    f"Jalankan {method} pada {', '.join(recs.mapped('display_name')[:3])}: {args.get('reason') or ''}",
                    res_ids=ids, method=method)


_OBJ = 'object'
TOOLS = {
    'list_models': (tool_list_models, 'Daftar model data yang boleh dibaca pengguna. Opsional filter teks.',
                    {'type': _OBJ, 'properties': {'query': {'type': 'string'}}}),
    'describe_model': (tool_describe_model, 'Daftar kolom sebuah model (nama, label, tipe, pilihan).',
                       {'type': _OBJ, 'properties': {'model': {'type': 'string'}}, 'required': ['model']}),
    'search_records': (tool_search_records,
                       'Cari rekaman. domain = daftar kondisi [["kolom","operator","nilai"]] (boleh "&","|","!"). Maks 50 baris.',
                       {'type': _OBJ, 'properties': {
                           'model': {'type': 'string'}, 'domain': {'type': 'array'},
                           'fields': {'type': 'array', 'items': {'type': 'string'}},
                           'limit': {'type': 'integer'}, 'order': {'type': 'string'}}, 'required': ['model']}),
    'get_record': (tool_get_record, 'Baca satu rekaman berdasarkan id.',
                   {'type': _OBJ, 'properties': {'model': {'type': 'string'}, 'id': {'type': 'integer'},
                                                'fields': {'type': 'array', 'items': {'type': 'string'}}},
                    'required': ['model', 'id']}),
    'aggregate': (tool_aggregate,
                  'Agregasi (jumlah/rata-rata/dll) dengan pengelompokan, mis. total penjualan per bulan: '
                  'groupby ["date_order:month"], measures [{"field":"amount_total","op":"sum"}].',
                  {'type': _OBJ, 'properties': {
                      'model': {'type': 'string'}, 'domain': {'type': 'array'},
                      'groupby': {'type': 'array', 'items': {'type': 'string'}},
                      'measures': {'type': 'array', 'items': {'type': _OBJ, 'properties': {
                          'field': {'type': 'string'}, 'op': {'type': 'string'}}}}}, 'required': ['model']}),
    'propose_create': (tool_propose_create,
                       'USULKAN membuat rekaman baru. Tidak langsung terlaksana: pengguna harus menyetujui.',
                       {'type': _OBJ, 'properties': {'model': {'type': 'string'}, 'values': {'type': _OBJ},
                                                    'reason': {'type': 'string'}}, 'required': ['model', 'values', 'reason']}),
    'propose_update': (tool_propose_update,
                       'USULKAN mengubah rekaman. Tidak langsung terlaksana: pengguna harus menyetujui.',
                       {'type': _OBJ, 'properties': {'model': {'type': 'string'}, 'ids': {'type': 'array', 'items': {'type': 'integer'}},
                                                    'values': {'type': _OBJ}, 'reason': {'type': 'string'}},
                        'required': ['model', 'ids', 'values', 'reason']}),
    'propose_action': (tool_propose_action,
                       'USULKAN menjalankan aksi bisnis (konfirmasi pesanan, posting faktur, dsb.) dari daftar putih. Butuh persetujuan.',
                       {'type': _OBJ, 'properties': {'model': {'type': 'string'}, 'ids': {'type': 'array', 'items': {'type': 'integer'}},
                                                    'method': {'type': 'string'}, 'reason': {'type': 'string'}},
                        'required': ['model', 'ids', 'method', 'reason']}),
}
TOOL_SPECS = [{'name': n, 'description': d, 'input_schema': s} for n, (_f, d, s) in TOOLS.items()]
WRITE_TOOLS = {'propose_create', 'propose_update', 'propose_action'}
TOOL_LOG_KIND = {}


def register_tool(name, fn, description, schema, log_kind=None, proposes=False):
    """Titik ekstensi untuk modul lain (mis. Studio). `fn(env, args, ctx)` berjalan dengan env pengguna.
    `proposes=True` bila alat hanya mengusulkan (dicatat sebagai usulan). `log_kind` = jenis log audit khusus."""
    if name in TOOLS:
        return
    TOOLS[name] = (fn, description, schema)
    TOOL_SPECS.append({'name': name, 'description': description, 'input_schema': schema})
    if proposes:
        WRITE_TOOLS.add(name)
    if log_kind:
        TOOL_LOG_KIND[name] = log_kind


def run_tool(env, conversation, name, args, tool_use_id=None):
    """Jalankan satu alat dengan env pengguna. Mengembalikan (teks, is_error). Selalu mencatat audit."""
    log = env['clickerp.ai.log']
    args = args if isinstance(args, dict) else {}
    if name not in TOOLS:
        log._record(conversation, 'tool_error', name, args, 'alat tidak dikenal')
        return f"Alat '{name}' tidak ada.", True
    try:
        with env.cr.savepoint():
            result = TOOLS[name][0](env, args, {'conversation': conversation, 'tool_use_id': tool_use_id})
        kind = TOOL_LOG_KIND.get(name) or ('action_proposed' if name in WRITE_TOOLS else 'tool_read')
        log._record(conversation, kind, name, args, result[:300])
        return result, False
    except ToolError as exc:
        log._record(conversation, 'tool_error', name, args, str(exc))
        return str(exc), True
    except (AccessError, UserError, ValidationError) as exc:
        log._record(conversation, 'tool_error', name, args, f'{type(exc).__name__}: {exc}')
        return f'Ditolak sistem: {exc}', True
    except Exception as exc:  # pylint: disable=broad-except
        _logger.exception('Alat AI %s gagal', name)
        log._record(conversation, 'tool_error', name, args, f'{type(exc).__name__}')
        return 'Alat gagal dijalankan (galat internal). Coba kueri yang lebih sederhana.', True
