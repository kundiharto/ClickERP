"""Penulis berkas CSV dan XLSX untuk laporan pajak (tanpa dependensi di luar pustaka bawaan Odoo)."""
import csv
import io


def to_csv(header, rows):
    """CSV titik-koma + BOM UTF-8 agar terbuka benar di Excel Indonesia."""
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=';', lineterminator='\r\n')
    writer.writerow(header)
    for row in rows:
        writer.writerow(row)
    return ('\ufeff' + buf.getvalue()).encode('utf-8')


def to_xlsx(sheets):
    """`sheets` = [(nama_lembar, header, rows)] -> bytes XLSX."""
    import xlsxwriter
    out = io.BytesIO()
    book = xlsxwriter.Workbook(out, {'in_memory': True})
    bold = book.add_format({'bold': True, 'bg_color': '#E8EEF4', 'border': 1})
    money = book.add_format({'num_format': '#,##0.00'})
    for name, header, rows in sheets:
        sheet = book.add_worksheet(name[:31])
        for c, title in enumerate(header):
            sheet.write(0, c, title, bold)
            sheet.set_column(c, c, max(14, min(40, len(str(title)) + 4)))
        for r, row in enumerate(rows, start=1):
            for c, value in enumerate(row):
                if isinstance(value, float):
                    sheet.write_number(r, c, value, money)
                else:
                    sheet.write(r, c, '' if value is None else value)
    book.close()
    return out.getvalue()


def attachment_action(env, name, content, mimetype):
    """Buat lampiran sementara dan kembalikan aksi unduh."""
    att = env['ir.attachment'].create({'name': name, 'raw': content, 'mimetype': mimetype})
    return {'type': 'ir.actions.act_url', 'url': '/web/content/%d?download=true' % att.id, 'target': 'self'}


XLSX_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
CSV_MIME = 'text/csv'
