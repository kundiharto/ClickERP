"""Pembaca CSV/XLSX yang aman untuk impor tabel: ukuran dibatasi, tanpa rumus, tanpa makro, tanpa entitas XML."""
import csv
import io
import zipfile

MAX_FILE = 2 * 1024 * 1024
MAX_UNPACKED = 20 * 1024 * 1024
MAX_ROWS = 5000
MAX_COLUMNS = 40


class TableError(ValueError):
    pass


def read_table(content, filename, values=False):
    """Mengembalikan daftar baris (daftar teks). Baris kosong dibuang.

    `values=True` untuk dokumen dari luar (mis. PO pelanggan) yang wajar berisi rumus: yang dibaca nilai terakhirnya, rumusnya tidak pernah dijalankan."""
    if len(content) > MAX_FILE:
        raise TableError('Berkas lebih dari 2 MB.')
    name = (filename or '').lower()
    if name.endswith('.csv'):
        rows = _read_csv(content)
    elif name.endswith('.xlsx'):
        rows = _read_xlsx(content, values)
    else:
        raise TableError('Gunakan berkas .csv atau .xlsx.')
    rows = [row for row in rows if any(row)]
    if len(rows) > MAX_ROWS + 1:
        raise TableError(f'Paling banyak {MAX_ROWS} baris per berkas.')
    if values:
        return [[cell.lstrip('=@') for cell in row] for row in rows]
    for index, row in enumerate(rows, 1):
        if any(cell.startswith(('=', '@')) for cell in row):
            raise TableError(f'Baris {index} berisi rumus. Tempel sebagai nilai dulu, lalu impor lagi.')
    return rows


def _read_csv(content):
    try:
        text = content.decode('utf-8-sig')
    except UnicodeDecodeError:
        raise TableError('Berkas CSV harus berformat UTF-8.') from None
    if '\x00' in text:
        raise TableError('Berkas ini bukan CSV.')
    first = text.split('\n', 1)[0]
    delimiter = max((';', ',', '\t'), key=first.count)
    return [[cell.strip() for cell in row[:MAX_COLUMNS]] for row in csv.reader(io.StringIO(text), delimiter=delimiter)]


def _read_xlsx(content, values=False):
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(info.file_size for info in archive.infolist()) > MAX_UNPACKED:
                raise TableError('Isi berkas Excel terlalu besar.')
            for info in archive.infolist():
                if info.filename.lower().endswith('vbaproject.bin'):
                    raise TableError('Berkas Excel bermakro tidak diterima.')
                if info.filename.lower().endswith(('.xml', '.rels')) and b'<!DOCTYPE' in archive.read(info).upper():
                    raise TableError('Berkas Excel ini tidak aman dibaca.')
        from openpyxl import load_workbook
        # rumus dibaca apa adanya supaya bisa ditolak, bukan diam-diam menjadi kosong
        sheet = load_workbook(io.BytesIO(content), read_only=True, data_only=values).worksheets[0]
        rows = []
        for row in sheet.iter_rows(values_only=True, max_col=MAX_COLUMNS):
            rows.append(['' if cell is None else str(cell).strip() for cell in row])
            if len(rows) > MAX_ROWS + 2:
                raise TableError(f'Paling banyak {MAX_ROWS} baris per berkas.')
        return rows
    except TableError:
        raise
    except Exception:  # noqa: BLE001 - berkas rusak bisa gagal di mana saja di dalam pembaca
        raise TableError('Berkas Excel tidak terbaca. Simpan ulang sebagai .xlsx atau .csv.') from None
