"""Pembantu pembentuk data spreadsheet (format o-spreadsheet) dan daftar templat."""
import uuid

HEADER_STYLE = {'bold': True, 'fillColor': '#D9E2F3'}
TITLE_STYLE = {'bold': True, 'fontSize': 14}
TOTAL_STYLE = {'bold': True}


def col_letter(index):
    """0 -> A, 25 -> Z, 26 -> AA."""
    letters = ''
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def xc(col, row):
    return '%s%d' % (col_letter(col), row + 1)


def new_sheet(name, rows=None, widths=None, header_rows=(), title_rows=(), total_rows=()):
    """Bangun satu sheet dari grid (list of list). Sel: str (nilai/rumus '=...'), angka, atau None.

    Mengembalikan (sheet, styles) di mana styles = {id: style} untuk digabung ke workbook.
    """
    cells = {}
    max_cols = 0
    for r, row in enumerate(rows or []):
        max_cols = max(max_cols, len(row))
        for c, value in enumerate(row):
            if value is None or value == '':
                continue
            cells[xc(c, r)] = value if isinstance(value, str) else str(value)
    sheet = {'id': uuid.uuid4().hex[:12], 'name': name, 'cells': cells}
    styles = {}
    sheet_styles = {}

    def add_style(style_id, style, rows_idx):
        styles[style_id] = style
        for r in rows_idx:
            width = max(max_cols, 1)
            sheet_styles['A%d:%s%d' % (r + 1, col_letter(width - 1), r + 1)] = style_id

    if header_rows:
        add_style(1, HEADER_STYLE, header_rows)
    if title_rows:
        add_style(2, TITLE_STYLE, title_rows)
    if total_rows:
        add_style(3, TOTAL_STYLE, total_rows)
    if sheet_styles:
        sheet['styles'] = sheet_styles
    if widths:
        sheet['cols'] = {str(i): {'size': w} for i, w in enumerate(widths) if w}
    return sheet, styles


def merge_styles(data, styles):
    """Gabungkan style sheet baru ke workbook; kembalikan pemetaan id lama -> id baru."""
    if not styles:
        return {}
    existing = data.setdefault('styles', {})
    mapping = {}
    for old_id, style in styles.items():
        for key, value in existing.items():
            if value == style:
                mapping[old_id] = int(key)
                break
        else:
            new_id = max([int(k) for k in existing] or [0]) + 1
            existing[str(new_id)] = style
            mapping[old_id] = new_id
    return mapping


def append_sheet(data, sheet, styles=None):
    mapping = merge_styles(data, styles or {})
    if mapping and sheet.get('styles'):
        sheet['styles'] = {zone: mapping.get(sid, sid) for zone, sid in sheet['styles'].items()}
    names = {s.get('name') for s in data.get('sheets', [])}
    base, n = sheet['name'], 1
    while sheet['name'] in names:
        n += 1
        sheet['name'] = '%s (%d)' % (base, n)
    data.setdefault('sheets', []).append(sheet)
    return sheet


# Daftar templat: kunci -> (judul, deskripsi, model yang dibutuhkan, nama method pembangun pada dokumen)
TEMPLATES = {
    'blank': ('Kosong', 'Lembar kosong.', (), '_tpl_blank'),
    'rab': ('RAB Sederhana', 'Rencana anggaran biaya: uraian, volume, satuan, harga satuan, jumlah, PPN, total.', (), '_tpl_rab'),
    'budget': ('Anggaran vs Realisasi', 'Anggaran, realisasi, selisih, dan persentase serapan per pos (isi manual).', (), '_tpl_budget'),
    'sales_by_customer': ('Rekap Penjualan per Pelanggan', 'Pivot pesanan penjualan terkonfirmasi per pelanggan (data hidup).', ('sale.order',), '_tpl_sales_by_customer'),
    'open_invoices': ('Faktur Pelanggan Belum Lunas', 'Daftar faktur pelanggan terposting yang belum lunas (data hidup).', ('account.move',), '_tpl_open_invoices'),
    'purchase_by_vendor': ('Rekap Pembelian per Pemasok', 'Pivot pesanan pembelian per pemasok (data hidup).', ('purchase.order',), '_tpl_purchase_by_vendor'),
    'stock_by_product': ('Stok per Produk', 'Pivot kuantitas stok di tangan per produk (data hidup).', ('stock.quant',), '_tpl_stock_by_product'),
    'employees_by_department': ('Karyawan per Departemen', 'Pivot jumlah karyawan per departemen (data hidup).', ('hr.employee',), '_tpl_employees_by_department'),
}
