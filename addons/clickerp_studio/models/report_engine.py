"""Mesin laporan deklaratif. Definisi (JSON) divalidasi ketat lalu dijalankan dengan env PENGGUNA
(ACL + aturan rekaman berlaku). Tidak ada kode/ekspresi bebas."""
import csv
import io
from datetime import date, datetime

from odoo.addons.clickerp_ai.models.ai_tools import (
    AGG_OPS, GRANULARITIES, MAX_LIMIT, ToolError, _clean_domain, _get_model, _visible_fields)

MAX_GROUPS = 500
MAX_FIELDS = 10
NUMERIC = ('integer', 'float', 'monetary')
EMPTY = 'Tanpa nilai'
GRAN_LABEL = {'day': 'hari', 'week': 'minggu', 'month': 'bulan', 'quarter': 'kuartal', 'year': 'tahun'}


def clean_report(env, d):
    if not isinstance(d, dict):
        raise ToolError('Definisi laporan harus berupa objek.')
    name = str(d.get('name') or '').strip()[:80]
    if not name:
        raise ToolError('Laporan butuh name.')
    Model = _get_model(env, d.get('model'))
    visible = _visible_fields(Model)
    out = {'name': name, 'model': Model._name, 'domain': [list(l) if isinstance(l, tuple) else l for l in _clean_domain(d.get('domain'), Model)]}
    out['chart'] = d.get('chart') or 'table'
    if out['chart'] not in ('table', 'bar', 'line', 'pie'):
        raise ToolError("chart harus 'table', 'bar', 'line', atau 'pie'.")
    groupby = d.get('groupby') or []
    measures = d.get('measures') or []
    if len(groupby) > 2 or len(measures) > 4:
        raise ToolError('Maksimal 2 groupby dan 4 measures.')
    for g in groupby:
        base, _, gran = str(g).partition(':')
        if base not in visible or not Model._fields[base].store or (gran and gran not in GRANULARITIES):
            raise ToolError(f'groupby tidak valid: {g!r}.')
    clean_measures = []
    for m in measures:
        f, op = (m or {}).get('field'), (m or {}).get('op')
        if f not in visible or visible[f]['type'] not in NUMERIC or op not in AGG_OPS:
            raise ToolError(f'measure tidak valid: {m!r} (kolom numerik; op: {sorted(AGG_OPS)}).')
        clean_measures.append({'field': f, 'op': op})
    out['groupby'], out['measures'] = list(groupby), clean_measures
    if groupby or clean_measures:
        out['kind'] = 'grouped'
        out['sort'] = d.get('sort') or 'auto'
        if out['sort'] not in ('auto', 'group', 'value_desc', 'value_asc'):
            raise ToolError('sort tidak valid.')
        out['limit'] = max(1, min(int(d.get('limit') or MAX_LIMIT), MAX_LIMIT))
    else:
        out['kind'] = 'list'
        fields = d.get('fields') or ['display_name']
        if len(fields) > MAX_FIELDS or any(f != 'display_name' and f not in visible for f in fields):
            raise ToolError(f'fields tidak valid (maks {MAX_FIELDS}); gunakan describe_model.')
        out['fields'] = list(fields)
        order = d.get('order') or ''
        if order:
            for part in order.split(','):
                col = part.strip().split(' ')[0]
                if col not in visible and col != 'id':
                    raise ToolError(f'order memakai kolom yang tidak ada: {col}')
        out['order'] = order
        out['limit'] = max(1, min(int(d.get('limit') or 50), 100))
    return out


def _fmt_group(env, Model, spec, val):
    base, _, gran = spec.partition(':')
    if val is None or val is False or (hasattr(val, '_name') and not val):
        return EMPTY
    if hasattr(val, 'display_name'):
        return val.display_name
    if isinstance(val, datetime):
        return val.strftime({'month': '%Y-%m', 'year': '%Y'}.get(gran, '%Y-%m-%d'))
    if isinstance(val, date):
        return val.strftime({'month': '%Y-%m', 'year': '%Y'}.get(gran, '%Y-%m-%d'))
    field = Model._fields[base]
    if field.type == 'selection':
        try:
            return dict(field._description_selection(env)).get(val, str(val))
        except Exception:  # pylint: disable=broad-except
            return str(val)
    if field.type == 'boolean':
        return 'Ya' if val else 'Tidak'
    return str(val)


def _num(v):
    return round(v, 2) if isinstance(v, float) else (v or 0)


def run_report(env, clean):
    """Jalankan definisi yang sudah divalidasi. Kembalikan dict siap tampil."""
    Model = _get_model(env, clean['model'])
    visible = _visible_fields(Model)
    domain = [tuple(l) if isinstance(l, list) else l for l in clean['domain']]
    if clean['kind'] == 'list':
        fields = clean['fields']
        rows = Model.search_read(domain, fields, limit=clean['limit'], order=clean['order'] or None)
        cols = [{'key': f, 'label': 'Nama' if f == 'display_name' else visible[f]['string'],
                 'numeric': f != 'display_name' and visible[f]['type'] in NUMERIC} for f in fields]
        table = []
        for r in rows:
            line = []
            for f in fields:
                v = r.get(f)
                line.append(v[1] if isinstance(v, (list, tuple)) and len(v) == 2 and isinstance(v[0], int) else
                            ('' if v is False or v is None else v))
            table.append(line)
        total = Model.search_count(domain)
        return {'kind': 'list', 'columns': cols, 'rows': table, 'chart': None, 'total_rows': total,
                'truncated': total > len(table), 'totals': None}

    groupby, measures = clean['groupby'], clean['measures']
    aggregates = ['__count'] + [f"{m['field']}:{m['op']}" for m in measures]
    raw = Model._read_group(domain, groupby, aggregates, limit=MAX_GROUPS)
    ng = len(groupby)
    rows = []
    for row in raw:
        keys = [_fmt_group(env, Model, g, v) for g, v in zip(groupby, row[:ng])]
        rows.append((row[:ng], keys, [_num(v) for v in row[ng:]]))
    sort = clean['sort']
    if ng and sort == 'auto':
        sort = 'group' if ':' in groupby[0] else 'value_desc'
    if ng and sort == 'group':
        rows.sort(key=lambda r: (r[0][0] is None or r[0][0] is False, str(r[0][0]) if not hasattr(r[0][0], 'id') else r[0][0].display_name or ''))
    elif ng and sort in ('value_desc', 'value_asc'):
        vi = 1 if measures else 0  # nilai[0] = jumlah rekaman, nilai[1] = ukuran pertama
        rows.sort(key=lambda r: r[2][vi], reverse=(sort == 'value_desc'))
    truncated = len(rows) > clean['limit']
    rows = rows[:clean['limit']]
    cols = [{'key': g, 'label': (visible[g.partition(':')[0]]['string'] + (f" ({GRAN_LABEL[g.partition(':')[2]]})" if ':' in g else '')), 'numeric': False}
            for g in groupby]
    cols.append({'key': '__count', 'label': 'Jumlah', 'numeric': True})
    op_label = {'sum': '', 'avg': 'Rata-rata ', 'min': 'Min ', 'max': 'Maks ', 'count_distinct': 'Unik '}
    cols += [{'key': f"{m['field']}:{m['op']}", 'label': f"{op_label[m['op']]}{visible[m['field']]['string']}", 'numeric': True}
             for m in measures]
    table = [keys + vals for _raw, keys, vals in rows]
    totals = None
    if ng:
        totals = [''] * ng + [sum(r[ng + i] for r in table) if i == 0 or measures[i - 1]['op'] == 'sum' else None
                              for i in range(len(cols) - ng)]
    chart = None
    if clean['chart'] in ('bar', 'line', 'pie') and table:
        vi = ng + (1 if measures else 0)
        labels = [' / '.join(r[:ng]) for r in table] if ng else ['Total']
        values = [r[vi] for r in table]
        if clean['chart'] == 'pie':
            pairs = sorted(((l, v) for l, v in zip(labels, values) if v > 0), key=lambda x: -x[1])
            if len(pairs) > 8:
                pairs = pairs[:7] + [('Lainnya', sum(v for _l, v in pairs[7:]))]
            labels, values = [p[0] for p in pairs], [p[1] for p in pairs]
        chart = {'type': clean['chart'], 'labels': labels, 'values': values, 'label': cols[vi]['label']} if values else None
    return {'kind': 'grouped', 'columns': cols, 'rows': table, 'chart': chart, 'total_rows': len(raw),
            'truncated': truncated, 'totals': totals}


def to_csv(result):
    out = io.StringIO()
    w = csv.writer(out)

    def safe(v):  # cegah injeksi rumus spreadsheet
        s = '' if v is None else str(v)
        return "'" + s if s[:1] in ('=', '+', '-', '@') and not s.replace('.', '', 1).lstrip('-').isdigit() else s
    w.writerow([safe(c['label']) for c in result['columns']])
    for r in result['rows']:
        w.writerow([safe(v) for v in r])
    return out.getvalue()
