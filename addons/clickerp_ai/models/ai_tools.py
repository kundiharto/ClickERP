"""Lapisan alat AI terhadap ORM.

Prinsip keamanan (tidak boleh dilonggarkan tanpa ADR):
1. SEMUA alat berjalan dengan `env` pengguna (hak akses + aturan rekaman berlaku); tidak ada `sudo()` untuk data bisnis.
2. Alat baca langsung jalan; alat tulis hanya MENGUSULKAN (rekaman clickerp.ai.action) — eksekusi hanya setelah pengguna menyetujui.
3. Model sistem/keamanan diblokir; kolom rahasia tidak pernah dikembalikan. Kolom modal/margin hanya untuk pemegang hak biaya.
   Nama kolom diperiksa di SEMUA tempat (kolom, saringan, jalur bertitik, urutan, kelompok, jumlah) lewat `_visible_fields`/`_clean_domain`.
4. Hasil alat adalah DATA, bukan instruksi (diingatkan di prompt sistem).
"""
import json
import logging
import re

from odoo.exceptions import AccessError, UserError, ValidationError

_logger = logging.getLogger(__name__)

MAX_LIMIT = 50
MAX_RESULT_CHARS = 12000
BLOCKED_MODELS = ('ir.', 'res.users', 'res.groups', 'base.', 'bus.', 'clickerp.ai.', 'mail.mail', 'mail.message',
                  'auth_', 'res.device', 'change.password', 'payment.token', 'fetchmail.', 'iap.', 'clickerp.mcp.', 'hcm.', 'clickerp.refund.')
SECRET_FIELDS = {'password', 'password_crypt', 'totp_secret', 'api_key', 'oauth_access_token', 'signature_image',
                 'access_token', 'key', 'secret'}
SECRET_RE = re.compile(r'(^|_)(password|passwd|secret|token|api_?key|private_key|kiosk_key|shared_key|totp)(_|$)')
# Modal & margin: hanya untuk pemegang hak biaya (lihat can_see_cost). Modul lain menambahkan isinya lewat register_cost_fields.
COST_GROUP = 'clickerp_pi_core.group_pi_cost'
COST_GROUPS_WITHOUT_PI = ('base.group_system', 'account.group_account_manager', 'purchase.group_purchase_user')
COST_FIELD_NAMES = {'standard_price', 'avg_cost', 'purchase_price', 'purchase_cost', 'margin', 'margin_percent', 'margin_pct', 'margin_abs', 'price_margin',
                    'price_margin_pct', 'price_net_profit', 'net_profit', 'discount_net_profit', 'projected_net_profit', 'projected_margin_pct',
                    'unit_cost', 'direct_cost', 'extra_cost', 'old_cost', 'new_cost', 'total_landed_cost', 'landed_per_unit', 'landed_total'}
COST_FIELDS = {
    'product.supplierinfo': {'price', 'price_discounted', 'discount'},
    'product.product': {'total_value', 'suggest_estimated_price'}, 'product.template': {'total_value'}, 'project.project': {'analytic_account_balance'}, 'stock.lot': {'total_value'},
    'stock.quant': {'value'}, 'stock.move': {'value', 'price_unit', 'remaining_value', 'value_manual', 'value_justification', 'value_computed_justification'}, 'stock.move.line': {'value'}, 'stock.avco.report': {'total_value', 'value', 'avco_value', 'added_value'},
    'product.value': {'value', 'old_value', 'new_value', 'current_value'}, 'account.invoice.report': {'inventory_value'},
    'stock.landed.cost': {'amount_total'}, 'stock.landed.cost.lines': {'price_unit'}, 'stock.valuation.adjustment.lines': {'former_cost', 'final_cost', 'additional_landed_cost'},
    'pi.supplier.quotation.line': {'unit_price'}, 'pos.order.line': {'total_cost'},
    'product.pricelist.item': {'price_min_margin', 'price_max_margin', 'price_markup'},
}
# Pintu luar (aplikasi AI lain, konteks `clickerp_ai_external`): kebalikan dari chat, hanya model di daftar ini yang terbuka.
# Daftar larangan mudah bolong (modal dan gaji muncul di banyak tabel turunan), jadi model baru tertutup sampai diperiksa lalu ditulis di sini.
EXTERNAL_MODELS = {
    'res.partner', 'res.partner.category', 'res.country', 'res.country.state', 'res.currency', 'uom.uom',
    'product.template', 'product.product', 'product.category', 'product.tag',
    'sale.order', 'sale.order.line', 'crm.lead', 'crm.stage', 'crm.team', 'crm.tag',
    'account.move', 'account.move.line', 'account.payment', 'account.account', 'account.journal',
    'stock.quant', 'stock.picking', 'stock.picking.type', 'stock.move', 'stock.location', 'stock.warehouse', 'stock.lot',
    'project.project', 'project.task', 'clickerp.helpdesk.ticket',
}
# Hanya bila pengguna berhak melihat modal DAN koneksinya membukanya: isinya harga beli.
EXTERNAL_COST_MODELS = {'purchase.order', 'purchase.order.line', 'product.supplierinfo', 'account.invoice.report', 'clickerp.anomaly'}
# Kolom yang dihitung inti tanpa memandang pagar rekaman, sehingga bisa memuat saldo karyawan.
EXTERNAL_HIDDEN_FIELDS = {
    'res.partner': {'debit', 'credit', 'total_invoiced', 'days_sales_outstanding', 'credit_to_invoice', 'supplier_invoice_count', 'employee'},
    'account.account': {'current_balance', 'opening_debit', 'opening_credit', 'opening_balance'},
}
# Data kepegawaian dan gaji: tidak pernah keluar, juga tidak sebagai nama pada kolom relasi.
EXTERNAL_BLOCKED_MODELS = ('hr.', 'hcm.', 'resource.', 'res.partner.bank', 'clickerp.appraisal')
EXTERNAL_BLOCKED_RE = re.compile(r'(^|_)(wage|salary|payslip|employer_cost|hourly_cost|employee)(_|$)')
# fn(env, nama_model) -> domain tambahan yang selalu dipasang pada pembacaan alat umum.
RECORD_GUARDS = []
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


def _external(env):
    return bool(env is not None and env.context.get('clickerp_ai_external'))


def _blocked(model, env=None):
    if any(model == b or model.startswith(b) for b in BLOCKED_MODELS):
        return True
    return _external(env) and model not in EXTERNAL_MODELS and not (model in EXTERNAL_COST_MODELS and can_see_cost(env))


def register_cost_fields(model, names):
    """Modul lain mendaftarkan kolom modal/margin miliknya (yang belum dijaga `groups=`)."""
    COST_FIELDS.setdefault(model, set()).update(names)


def can_see_cost(env):
    """Hak melihat modal & margin. Konteks hanya bisa MEMPERSEMPIT, tidak pernah menambah hak."""
    if env.context.get('clickerp_ai_hide_cost'):
        return False
    if env.ref(COST_GROUP, raise_if_not_found=False):
        return env.user.has_group(COST_GROUP)
    return any(env.user.has_group(g) for g in COST_GROUPS_WITHOUT_PI)


def _is_cost_field(Model, name):
    """True bila kolom memuat modal/margin, termasuk kolom turunan (related) dengan nama lain."""
    if name in COST_FIELD_NAMES or name in COST_FIELDS.get(Model._name, ()):
        return True
    related = Model._fields[name].related if name in Model._fields else None
    if not related:
        return False
    current = Model
    for part in related.split('.') if isinstance(related, str) else related:
        if part in COST_FIELD_NAMES or part in COST_FIELDS.get(current._name, ()):
            return True
        field = current._fields.get(part)
        if field is None or not field.relational:
            break
        current = current.env[field.comodel_name]
    return False


def _guard_domain(env, model):
    return [leaf for fn in RECORD_GUARDS for leaf in fn(env, model)]


def _allowed_records(env, Model, ids):
    """Rekaman yang ada dan lolos pagar. Dipakai semua alat yang menerima ID, agar ID tebakan tidak membuka nama rekaman terjaga."""
    recs = Model.browse(ids).exists()
    guard = _guard_domain(env, Model._name) if recs else []
    return Model.search([('id', 'in', recs.ids)] + guard) if guard else recs


def _get_model(env, model, mode='read'):
    if not isinstance(model, str) or model not in env:
        raise ToolError(f"Model '{model}' tidak ada.")
    if _blocked(model, env):
        raise ToolError(f"Model '{model}' tidak boleh diakses lewat AI.")
    Model = env[model]
    if Model._transient or Model._abstract:
        raise ToolError(f"Model '{model}' bukan model data bisnis.")
    if not Model.has_access(mode):
        raise ToolError(f"Anda tidak punya izin '{mode}' pada model '{model}'.")
    return Model


def _external_hidden(Model, name, info):
    """Kolom yang ditutup untuk aplikasi luar: data karyawan, saldo tanpa pagar, dan daftar rekaman dari tabel tertutup atau berpagar."""
    if EXTERNAL_BLOCKED_RE.search(name) or name in EXTERNAL_HIDDEN_FIELDS.get(Model._name, ()):
        return True
    relation = info.get('relation')
    if not relation:
        return False
    if info['type'] in ('one2many', 'many2many'):
        return _blocked(relation, Model.env) or bool(_guard_domain(Model.env, relation))
    return any(relation == b or relation.startswith(b) for b in EXTERNAL_BLOCKED_MODELS)


def _visible_fields(Model):
    out = {}
    show_cost = can_see_cost(Model.env)
    external = _external(Model.env)
    for name, info in Model.fields_get(attributes=['type', 'string', 'relation', 'selection', 'readonly']).items():
        if name in SECRET_FIELDS or SECRET_RE.search(name) or info['type'] in ('binary', 'image', 'properties', 'properties_definition'):
            continue
        if not show_cost and _is_cost_field(Model, name) or external and _external_hidden(Model, name, info):
            continue
        out[name] = info
    return out


DATE_PARTS = {'year_number', 'quarter_number', 'month_number', 'iso_week_number', 'day_of_week', 'day_of_month', 'day_of_year', 'hour_number'}


def _check_path(Model, path):
    """Pastikan setiap bagian jalur bertitik boleh dilihat pengguna. Tanpa ini saringan menjadi jalan menebak isi kolom terlarang."""
    parts = path.split('.')
    current = Model
    for i, part in enumerate(parts):
        info = _visible_fields(current).get(part)
        if info is None:
            raise ToolError(f'Kolom saringan tidak tersedia: {path!r}. Gunakan describe_model untuk melihat kolom.')
        rest = parts[i + 1:]
        if not rest:
            return
        if info['type'] in ('date', 'datetime') and len(rest) == 1 and rest[0] in DATE_PARTS:
            return
        comodel = info.get('relation')
        if not comodel:
            raise ToolError(f'Kolom saringan tidak tersedia: {path!r}.')
        if _blocked(comodel, Model.env):
            # Rekaman terblokir (mis. pengguna) hanya boleh dikenali lewat namanya, sama seperti yang tampil di hasil.
            if len(rest) == 1 and rest[0] in ('id', 'name', 'display_name'):
                return
            raise ToolError(f'Saringan {path!r} menembus data yang tidak boleh diakses lewat AI.')
        if comodel != 'res.partner' and _guard_domain(Model.env, comodel) and not _guard_domain(Model.env, current._name):
            # Pagar rekaman hanya dipasang pada model yang dibaca, jadi isinya tidak boleh ditebak lewat model lain.
            raise ToolError(f'Saringan {path!r} menembus data yang dibatasi. Baca {comodel} langsung.')
        current = Model.env[comodel]
        if not current.has_access('read'):
            raise ToolError(f'Anda tidak punya izin membaca data pada saringan {path!r}.')


def _clean_domain(domain, Model):
    if domain in (None, ''):
        return []
    if not isinstance(domain, list):
        raise ToolError('domain harus berupa daftar, mis. [["state","=","sale"]].')
    out = []
    for leaf in domain:
        if leaf in ('&', '|', '!'):
            out.append(leaf)
        elif isinstance(leaf, (list, tuple)) and len(leaf) == 3 and isinstance(leaf[0], str) and leaf[1] in DOMAIN_OPS:
            _check_path(Model, leaf[0])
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
        if _blocked(m, env) or m not in env or env[m]._abstract:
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
    domain = _clean_domain(args.get('domain'), Model) + _guard_domain(env, Model._name)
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
    rec = _allowed_records(env, Model, int(args.get('id') or 0))
    if not rec:
        raise ToolError('Rekaman tidak ditemukan atau tidak boleh Anda lihat.')
    return _dump(rec.read(fields)[0])


def tool_aggregate(env, args, ctx):
    Model = _get_model(env, args.get('model'))
    visible = _visible_fields(Model)
    domain = _clean_domain(args.get('domain'), Model) + _guard_domain(env, Model._name)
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
        # Model bisa menolak menurut keadaan rekamannya, misalnya angka yang sedang menunggu keputusan pengguna ini.
        refuse = getattr(recs, '_ai_write_denied', None)
        if refuse and (reason := refuse(step.get('values') or {})):
            raise UserError(reason)
        recs.write(step.get('values') or {})
        return env._('Diubah: %s', ', '.join(recs.mapped('display_name')[:3]))
    if kind == 'method':
        if step.get('method') not in METHOD_WHITELIST.get(model, ()):
            raise UserError(env._('Metode tidak diizinkan.'))
        res = getattr(recs, step['method'])()
        if isinstance(res, dict) and res.get('target') == 'new':   # berhenti di jendela pertanyaan, jadi belum terjadi apa-apa
            raise UserError(env._('%(r)s butuh keputusan Anda di layar: %(w)s. Buka dokumennya, lalu lanjutkan dari sana.',
                                  r=', '.join(recs.mapped('display_name')[:3]), w=res.get('name') or '?'))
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
        if visible[k]['type'] in ('one2many', 'many2many'):
            _check_commands(Model, k, values[k])


def _check_commands(Model, name, commands):
    """Baris bersarang diperiksa sama ketatnya dengan kolom biasa; tanpa ini baris anak menjadi jalan memutar ke model dan kolom terlarang."""
    field = Model._fields[name]
    comodel = field.comodel_name
    if not isinstance(commands, (list, tuple)):
        raise ToolError(f"Kolom '{name}' harus berupa daftar.")
    for command in commands:
        if isinstance(command, int) and not isinstance(command, bool):
            command = (4, command)
        if not isinstance(command, (list, tuple)) or not command or command[0] not in range(7) or isinstance(command[0], bool):
            raise ToolError(f"Baris pada kolom '{name}' tidak valid.")
        if (command[0] in (0, 1, 2) or field.type == 'one2many') and _blocked(comodel, Model.env):
            raise ToolError(f"Kolom '{name}' tidak boleh diubah lewat AI.")
        if comodel.startswith(('ir.', 'res.groups')):
            raise ToolError(f"Kolom '{name}' tidak boleh diubah lewat AI.")
        if command[0] in (0, 1) and (command[0] == 0 or len(command) == 3 and command[2]):
            if len(command) != 3:
                raise ToolError(f"Baris pada kolom '{name}' tidak valid.")
            _check_values(Model.env[comodel], command[2])
        elif command[0] == 2 and write_denied(comodel):
            raise ToolError(write_denied(comodel))


def _propose(env, ctx, kind, model, summary, **vals):
    action = env['clickerp.ai.action'].sudo().create({
        'conversation_id': ctx['conversation'].id, 'user_id': env.user.id, 'kind': kind, 'model': model,
        'summary': summary[:500], 'tool_use_id': ctx.get('tool_use_id'), **vals,
    })
    return action._proposal_message()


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
    recs = _allowed_records(env, Model, ids)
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
    recs = _allowed_records(env, Model, ids)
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
