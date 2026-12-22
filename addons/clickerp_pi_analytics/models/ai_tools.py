"""Alat asisten AI Product Intelligence. SEMUA hanya membaca dengan hak akses pengguna; tidak ada yang mengusulkan atau menulis.
Setiap jawaban menyertakan sumber supaya asisten dapat menyebutkannya."""
from odoo.addons.clickerp_ai.models.ai_tools import ToolError, _dump, register_tool

from .metric import AREAS

BASE = 'clickerp_pi_core.group_pi_user'
COST = 'clickerp_pi_core.group_pi_cost'


def _check(env, group=BASE, message='Alat ini untuk pengguna Product Intelligence.'):
    if not env.user.has_group(group):
        raise ToolError(message)


def _ids(value, most):
    try:
        ids = [int(i) for i in (value if isinstance(value, (list, tuple)) else [value])]
    except (TypeError, ValueError):
        raise ToolError('ID harus berupa angka.') from None
    if len(ids) > most:
        raise ToolError(f'Paling banyak {most} sekaligus.')
    return ids


def _products(env, value, most=5):
    products = env['product.template'].search([('id', 'in', _ids(value, most))])
    if not products:
        raise ToolError('Produk tidak ditemukan atau tidak boleh Anda lihat. Cari dulu dengan pi_search_products.')
    return products


def tool_search_products(env, args, ctx):
    _check(env)
    text = str(args.get('text') or '').strip()
    if not text:
        raise ToolError('Isi text dengan kebutuhan atau nama produk.')
    status = dict(env['product.template']._fields['pi_eligibility_status'].selection)
    rows = [{'product_id': m['product'].id, 'produk': m['product'].display_name, 'merek': m['product'].pi_brand or '', 'model': m['product'].pi_model or '',
             'skor_kecocokan': m['score'], 'alasan': m['reasons'], 'kelayakan_penawaran': status.get(m['product'].pi_eligibility_status) or 'Belum diperiksa'}
            for m in env['pi.matching.service'].find_matches(text, limit=10)]
    return _dump({'produk': rows, 'sumber': 'Pencocokan produk lokal',
                  'catatan': 'Kelayakan adalah hasil pemeriksaan terakhir. Hanya pemeriksaan sistem saat penawaran dibuat yang menentukan boleh atau tidaknya ditawarkan.'})


def tool_compare_specs(env, args, ctx):
    _check(env)
    products = _products(env, args.get('product_ids') or [])
    if len(products) < 2:
        raise ToolError('Perlu minimal dua produk untuk dibandingkan.')
    table = {}
    for spec in env['pi.product.spec'].search([('product_tmpl_id', 'in', products.ids), ('filled', '=', True)]):
        row = table.setdefault(spec.attribute_id, {})
        row[spec.product_tmpl_id.id] = spec.display_value + ('' if spec.verified else ' (belum diverifikasi)')
    rows = [{'atribut': attribute.name, **{p.display_name: row.get(p.id, 'tidak ada data') for p in products}}
            for attribute, row in sorted(table.items(), key=lambda kv: (kv[0].sequence, kv[0].id))]
    return _dump({'produk': [{'product_id': p.id, 'nama': p.display_name} for p in products], 'perbandingan': rows, 'sumber': 'Spesifikasi Produk',
                  'catatan': '"tidak ada data" berarti belum dicatat, bukan berarti produk tidak memilikinya.'})


def tool_supplier_summary(env, args, ctx):
    _check(env, COST, 'Ringkasan pemasok memuat harga beli dan hanya untuk peran yang berhak melihatnya.')
    product = _products(env, args['product_id'], 1) if args.get('product_id') else env['product.template']
    Line = env['pi.supplier.quotation.line']
    if args.get('partner_id'):
        partners = env['res.partner'].search([('id', 'in', _ids(args['partner_id'], 1))])
    elif product:
        partners = Line.search([('product_tmpl_id', '=', product.id)], order='id desc').partner_id[:5]
    else:
        raise ToolError('Isi partner_id atau product_id.')
    states = dict(env['pi.supplier.profile']._fields['state'].selection)
    out = []
    for partner in partners:
        profile = env['pi.supplier.profile'].search([('partner_id', '=', partner.id)], limit=1)
        quotes = Line.search([('partner_id', '=', partner.id)] + ([('product_tmpl_id', '=', product.id)] if product else []), order='id desc', limit=5)
        row = {'pemasok': partner.display_name, 'status': states.get(profile.state) or 'belum punya profil pemasok',
               'kutipan_terbaru': [{'nomor': q.quotation_id.name, 'produk': q.product_tmpl_id.display_name or q.description_supplier, 'harga': q.unit_price,
                                    'mata_uang': q.currency_id.name, 'berlaku_sampai': str(q.quotation_id.valid_until_date), 'lead_time_hari': q.lead_time_days} for q in quotes]}
        if profile.perf_receipts:
            row.update(penerimaan_12_bulan=profile.perf_receipts, tepat_waktu_pct=round(profile.perf_otd_pct, 1),
                       lulus_mutu_pct=round(profile.perf_quality_pct, 1) or 'nol atau belum ada pemeriksaan',
                       harga_sesuai_kutipan_pct=round(profile.perf_price_accuracy_pct, 1) or 'nol atau belum ada pembanding')
        else:
            row['kinerja'] = 'belum ada data penerimaan'
        out.append(row)
    return _dump({'pemasok': out, 'sumber': 'Profil Pemasok, Kutipan Pemasok, dan penerimaan barang'})


def tool_content_ideas(env, args, ctx):
    _check(env)
    product = _products(env, args.get('product_id'), 1)
    existing = {(t or '').strip().lower() for t in env['pi.content'].search([('product_ids', 'in', product.id)]).mapped('title')}
    ideas = [{'judul': title, 'jenis': kind, 'sumber': source} for title, kind, source, _article in env['pi.content.idea.wizard']._ideas(product)
             if title.strip().lower() not in existing]
    return _dump({'produk': product.display_name, 'ide': ideas[:20], 'catatan': 'Ide belum disimpan. Untuk membuatnya, pengguna membuka menu Konten, Ide Konten.'})


def tool_metrics(env, args, ctx):
    _check(env)
    area = args.get('area')
    if area not in dict(AREAS):
        raise ToolError('area harus salah satu dari: %s.' % ', '.join(dict(AREAS)))
    if not env['pi.analytics']._can_area(area):
        raise ToolError('Peran Anda tidak mencakup data bidang ini.')
    rows = [{'metrik': m['name'], 'nilai': m['display'], 'periode_sebelumnya': m['previous_display'], 'status': m['status'], 'definisi': m['definition'],
             'sumber': m['source'], 'catatan': m['note']} for m in env['pi.analytics'].get_metrics(area, args.get('days') or 90)]
    return _dump({'bidang': dict(AREAS)[area], 'metrik': rows,
                  'catatan': 'Status unavailable, restricted, dan no_data berarti TIDAK ADA angka. Sampaikan apa adanya; jangan memperkirakan dan jangan menyebutnya nol.'})


def tool_demand_forecast(env, args, ctx):
    _check(env)
    if not env['pi.analytics']._can_area('demand'):
        raise ToolError('Peran Anda tidak mencakup data permintaan pelanggan.')
    service = env['pi.demand.forecast']
    if args.get('product_id'):
        data = service.product(_products(env, args['product_id'], 1), args.get('months') or 3)
        items = [data] if data else []
    else:
        items = service.top()
    return _dump({'prakiraan': [{**i, 'confidence': i['confidence'] or 'data belum cukup'} for i in items], 'sumber': 'Inquiry pelanggan, bulan-bulan lengkap',
                  'catatan': 'Jumlah unit yang DIMINTA, bukan penjualan. Sebutkan keyakinannya dan jangan sampaikan sebagai kepastian.'})


_O, _I = 'object', {'type': 'integer'}
register_tool('pi_search_products', tool_search_products, 'Cari produk dari uraian kebutuhan, merek, model, atau nomor part. Mengembalikan skor, alasan, dan kelayakan penawaran.',
              {'type': _O, 'properties': {'text': {'type': 'string'}}, 'required': ['text']})
register_tool('pi_compare_specs', tool_compare_specs, 'Bandingkan spesifikasi 2–5 produk berdampingan (ID dari pi_search_products).',
              {'type': _O, 'properties': {'product_ids': {'type': 'array', 'items': _I}}, 'required': ['product_ids']})
register_tool('pi_supplier_summary', tool_supplier_summary, 'Ringkasan pemasok: status, kinerja 12 bulan, kutipan terbaru. Menurut pemasok atau produk. Hanya untuk yang berhak melihat harga beli.',
              {'type': _O, 'properties': {'partner_id': _I, 'product_id': _I}})
register_tool('pi_content_ideas', tool_content_ideas, 'Ide konten untuk satu produk dari pengetahuan produk (aplikasi, FAQ, relasi, artikel). Tidak menyimpan apa pun.',
              {'type': _O, 'properties': {'product_id': _I}, 'required': ['product_id']})
register_tool('pi_metrics', tool_metrics, 'Angka dasbor Product Intelligence beserta definisi dan sumbernya. area: demand, sourcing, commercial, content, atau presence.',
              {'type': _O, 'properties': {'area': {'type': 'string', 'enum': [a for a, _l in AREAS]}, 'days': _I}, 'required': ['area']})
register_tool('pi_demand_forecast', tool_demand_forecast, 'Prakiraan jumlah permintaan produk 1–6 bulan ke depan dari inquiry pelanggan, dengan tingkat keyakinan. Tanpa product_id: 10 produk teratas.',
              {'type': _O, 'properties': {'product_id': _I, 'months': _I}})
