"""Membandingkan dua versi penawaran. Hanya membaca isi versi, jadi tidak pernah memuat biaya atau margin."""
from markupsafe import Markup

from odoo.tools import format_date, html2plaintext
from odoo.tools.misc import formatLang


def _pair(old, new):
    """Baris yang sama di kedua versi: menurut baris asalnya, lalu menurut produk bila barisnya diketik ulang."""
    left, right, pairs = list(old), list(new), []
    for same in (lambda a, b: a.source_id and a.source_id == b.source_id and a.product_id == b.product_id,
                 lambda a, b: a.product_id and a.product_id == b.product_id):
        for line in list(left):
            match = next((other for other in right if same(line, other)), None)
            if match is not None:
                pairs.append((line, match))
                left.remove(line)
                right.remove(match)
    return pairs, left, right


def _header(env, old, new, dates):
    money = lambda v, amount: formatLang(env, amount, currency_obj=v.currency_id)
    percent = lambda value: f'{value * 100:.2f}'.rstrip('0').rstrip('.') + '%'
    rows = [(env._('Pelanggan'), lambda v: v.partner_id.sudo().display_name or '-'), (env._('Mata uang'), lambda v: v.currency_id.name),
            (env._('Termin'), lambda v: v.payment_term or env._('Tunai')), (env._('DP'), lambda v: percent(v.dp_percent)),
            (env._('Keterangan'), lambda v: html2plaintext(v.note or '').strip() or '-')]
    if dates:
        rows.append((env._('Berlaku sampai'), lambda v: format_date(env, v.validity_date) if v.validity_date else '-'))
    rows.append((env._('Total'), lambda v: money(v, v.amount_total)))
    return [(label, read(old), read(new)) for label, read in rows if read(old) != read(new)]


def _line_cells(env, version, line):
    if line.display_type:
        return {}
    number = lambda value: f'{value:.4f}'.rstrip('0').rstrip('.')
    return {
        env._('Jumlah'): f"{number(line.qty)} {line.uom_name or ''}".strip(), env._('Harga satuan'): formatLang(env, line.price_unit, currency_obj=version.currency_id),
        env._('Disc.%'): number(line.discount), env._('Pajak'): line.taxes or '-', env._('Jumlah harga'): formatLang(env, line.amount, currency_obj=version.currency_id),
        env._('Stock Status'): line.stock_status or '-', env._('WTY'): line.warranty or '-', env._('Uraian'): (line.name or '').strip()}


def compare(env, old, new, dates=True):
    """{'header': [(kolom, lama, baru)], 'lines': [(jenis, nama, sel lama, sel baru)]} atau None bila isinya sama."""
    header = _header(env, old, new, dates)
    pairs, removed, added = _pair(old.line_ids, new.line_ids)
    title = lambda line: (line.product_id.sudo().display_name or (line.name or '').strip().split('\n')[0])
    lines = []
    for a, b in pairs:
        before, after = _line_cells(env, old, a), _line_cells(env, new, b)
        changed = [key for key in after if before.get(key) != after[key]]
        if changed:
            lines.append(('changed', title(b), {k: before.get(k, '-') for k in changed}, {k: after[k] for k in changed}))
    lines += [('added', title(line), {}, _line_cells(env, new, line)) for line in added]
    lines += [('removed', title(line), _line_cells(env, old, line), {}) for line in removed]
    return {'header': header, 'lines': lines} if header or lines else None


def render(env, old, new):
    result = compare(env, old, new)
    names = [v._label() if v._origin else env._('Isi sekarang') for v in (old, new)]
    if not result:
        return Markup('<p class="text-muted">%s</p>') % env._('Tidak ada perbedaan isi antara %(a)s dan %(b)s.', a=names[0], b=names[1])
    row = Markup('<tr><td>%s</td><td class="text-muted">%s</td><td><b>%s</b></td></tr>')
    head = Markup('<thead><tr><th style="width: 34%%;">%s</th><th style="width: 33%%;">%s</th><th style="width: 33%%;">%s</th></tr></thead>')
    out = Markup('')
    if result['header']:
        out += Markup('<table class="table table-sm">%s<tbody>%s</tbody></table>') % (
            head % (env._('Syarat dan total'), *names), Markup('').join(row % values for values in result['header']))
    badge = {'changed': (env._('Berubah'), 'text-bg-warning'), 'added': (env._('Ditambah'), 'text-bg-success'), 'removed': (env._('Dihapus'), 'text-bg-danger')}
    body = Markup('')
    for kind, title, before, after in result['lines']:
        label, css = badge[kind]
        body += Markup('<tr class="table-light"><td colspan="3"><span class="badge %s me-2">%s</span><b>%s</b></td></tr>') % (css, label, title)
        shown = [k for k in (before or after) if kind == 'changed' or (before or after)[k] not in ('-', '0', '')]
        body += Markup('').join(row % (key, before.get(key, ''), after.get(key, '')) for key in shown)
    if body:
        out += Markup('<table class="table table-sm">%s<tbody>%s</tbody></table>') % (head % (env._('Baris'), *names), body)
    return out
