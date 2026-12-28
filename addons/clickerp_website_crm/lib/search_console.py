"""Pembaca berkas ekspor Google Search Console (ZIP berisi beberapa CSV, atau satu CSV). Semuanya di memori; tidak ada yang ditulis ke disk atau diambil dari luar."""
import io
import re
import zipfile
import zlib
from datetime import date

from odoo.addons.clickerp_smartfill.lib.tabular import MAX_FILE, TableError, read_table

MAX_ENTRIES = 30
HEADERS = {   # judul kolom Inggris dan Indonesia
    'page': {'top pages', 'pages', 'page', 'halaman teratas', 'halaman', 'url', 'url teratas'},
    'query': {'top queries', 'queries', 'query', 'kueri teratas', 'kueri', 'kueri penelusuran teratas', 'kueri penelusuran', 'kata kunci'},
    'date': {'date', 'tanggal'},
    'filter': {'filter'},
    'clicks': {'clicks', 'klik'},
    'impressions': {'impressions', 'tayangan', 'impresi'},
    'position': {'position', 'posisi', 'average position', 'posisi rata-rata'},
}


def _tables(content, filename):
    if content[:4] != b'PK\x03\x04':
        if not filename.lower().endswith('.csv'):
            raise TableError('Unggah berkas .zip atau .csv dari tombol Ekspor di Search Console.')
        return [read_table(content, 'ekspor.csv', values=True)]
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            files = [info for info in archive.infolist() if info.filename.lower().endswith('.csv')]
            if len(files) > MAX_ENTRIES:
                raise TableError('Isi ZIP-nya terlalu banyak. Unggah berkas asli dari Search Console.')
            tables = []
            for info in files:
                with archive.open(info) as handle:
                    data = handle.read(MAX_FILE + 1)   # ukuran di daftar isi ZIP bisa dipalsukan, jadi yang dibatasi hasil bacanya
                if len(data) > MAX_FILE:
                    raise TableError('Salah satu berkas di dalam ZIP terlalu besar.')
                tables.append(read_table(data, 'ekspor.csv', values=True))
            return tables
    except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, EOFError, OSError):
        raise TableError('Berkas ZIP tidak terbaca. Unduh ulang dari Search Console.') from None


def _whole(text):
    return min(int(re.sub(r'\D', '', text) or 0), 2_000_000_000)


def _decimal(text):
    try:
        return float(text.replace(' ', '').replace(',', '.'))
    except ValueError:
        return 0.0


def read_export(content, filename):
    """{'page': [(alamat, klik, tayangan, posisi)], 'query': [...], 'period': (dari, sampai) | None, 'page_url': alamat | None}"""
    if len(content) > MAX_FILE:
        raise TableError('Berkas lebih dari 2 MB.')
    result = {'page': [], 'query': [], 'period': None, 'page_url': None}
    for table in _tables(content, filename):
        if not table:
            continue
        titles = [title.strip().lower() for title in table[0]]
        column = {name: next((i for i, title in enumerate(titles) if title in known), None) for name, known in HEADERS.items()}
        rows = [row + [''] * (len(titles) - len(row)) for row in table[1:]]
        kind = next((name for name in ('page', 'query', 'date', 'filter') if column[name] == 0), None)
        if kind == 'date':
            days = []
            for row in rows:
                try:
                    days.append(date.fromisoformat(row[0]))
                except ValueError:
                    continue
            if days:
                result['period'] = (min(days), max(days))
        elif kind == 'filter':
            for row in rows:
                if row[0].lower() in HEADERS['page'] and len(row) > 1 and re.fullmatch(r'\+?https?://\S+', row[1]):
                    result['page_url'] = row[1].lstrip('+')
        elif kind and None not in (column['clicks'], column['impressions'], column['position']):
            result[kind] += [(row[0], _whole(row[column['clicks']]), _whole(row[column['impressions']]), _decimal(row[column['position']])) for row in rows if row[0]]
    if not result['page'] and not result['query']:
        raise TableError('Tidak ada tabel Halaman atau Kueri di berkas ini. Buka Performa di Search Console, klik Ekspor, lalu pilih Unduh CSV.')
    return result
