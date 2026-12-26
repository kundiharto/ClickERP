"""Membaca berkas mesin absen. Tidak menyentuh database, supaya setiap bentuk berkas bisa diuji sendiri."""
import csv
import io
import re
from datetime import date, datetime, time, timedelta

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 20000
RISKY = ('=', '+', '-', '@', '\t', '\r')

ALIASES = {
    'code': {'id', 'nik', 'kode', 'kodekaryawan', 'pin', 'noid', 'userid', 'employeeid', 'badge', 'noabsen', 'enrollno', 'acno', 'nip', 'idkaryawan', 'nomorabsen'},
    'moment': {'waktu', 'tanggaljam', 'tanggalwaktu', 'datetime', 'scandate', 'logtime', 'waktuscan', 'tglwaktu', 'timestamp'},
    'date': {'tanggal', 'tgl', 'date'},
    'time': {'jam', 'jamscan', 'time'},
    'in': {'masuk', 'jammasuk', 'checkin', 'scanmasuk', 'in', 'clockin'},
    'out': {'keluar', 'pulang', 'jamkeluar', 'jampulang', 'checkout', 'scanpulang', 'scankeluar', 'out', 'clockout'},
}


class FileProblem(Exception):
    """Berkasnya sendiri tidak bisa dipakai. `code`: too_big | empty | encoding | columns | too_many."""

    def __init__(self, code, detail=''):
        super().__init__(code)
        self.code, self.detail = code, detail


class CellProblem(ValueError):
    """Satu baris tidak bisa dibaca. `code`: formula | code | date | time."""

    def __init__(self, code, detail=''):
        super().__init__(code)
        self.code, self.detail = code, detail


def safe_cell(value):
    """Teks yang aman dibuka di program lembar kerja: tidak pernah dijalankan sebagai rumus."""
    text = '' if value is None or value is False else str(value)
    return f"'{text}" if text.startswith(RISKY) else text


def _decode(data):
    if len(data) > MAX_BYTES:
        raise FileProblem('too_big')
    if not data.strip():
        raise FileProblem('empty')
    if data[:4] in (b'PK\x03\x04', b'\xd0\xcf\x11\xe0') or b'\x00' in data[:2000] and data[:2] not in (b'\xff\xfe', b'\xfe\xff'):
        raise FileProblem('encoding')
    for encoding in ('utf-16',) if data[:2] in (b'\xff\xfe', b'\xfe\xff') else ('utf-8-sig', 'cp1252'):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise FileProblem('encoding')


def parse_date(text, order='dmy'):
    text = text.strip()
    found = re.fullmatch(r'(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})', text)
    if found:
        year, month, day = map(int, found.groups())
    else:
        found = re.fullmatch(r'(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})', text)
        if not found:
            raise CellProblem('date', text)
        first, second, year = map(int, found.groups())
        day, month = (first, second) if order == 'dmy' else (second, first)
        year += 2000 if year < 100 else 0
    try:
        return date(year, month, day)
    except ValueError as error:
        raise CellProblem('date', text) from error


def parse_time(text):
    found = re.fullmatch(r'(\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?\s*([AaPp][Mm])?', text.strip())
    if not found:
        raise CellProblem('time', text)
    hour, minute, second, half = int(found[1]), int(found[2]), int(found[3] or 0), (found[4] or '').lower()
    if half:
        hour = hour % 12 + (12 if half == 'pm' else 0)
    try:
        return time(hour, minute, second)
    except ValueError as error:
        raise CellProblem('time', text) from error


def parse_moment(text, order='dmy'):
    parts = text.strip().replace('T', ' ', 1).split(None, 1)
    if len(parts) != 2:
        raise CellProblem('time', text)
    return datetime.combine(parse_date(parts[0], order), parse_time(parts[1]))


def read(data, order='dmy'):
    """[(nomor baris, kode, [waktu setempat], galat)]. Baris yang gagal tetap dikembalikan bersama galatnya."""
    text = _decode(data)
    lines = text.splitlines()
    first = next((line for line in lines if line.strip()), '')
    delimiter = max(';,\t|', key=first.count)
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    columns, result = None, []
    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        if columns is None:
            columns = _columns(row)
            continue
        if len(result) >= MAX_ROWS:
            raise FileProblem('too_many')
        result.append(_row(reader.line_num, row, columns, order))
    if not result:
        raise FileProblem('empty')
    return result


def _columns(header):
    found = {}
    for index, name in enumerate(header):
        key = re.sub(r'[^a-z]', '', name.lower())
        for column, names in ALIASES.items():
            if key in names:
                found.setdefault(column, index)
    if 'time' in found and 'date' not in found:     # kolom “time” berisi tanggal sekaligus jam
        found.setdefault('moment', found.pop('time'))
    if 'code' not in found or not ('moment' in found or 'date' in found and {'time', 'in', 'out'} & set(found)):
        raise FileProblem('columns', ', '.join(name.strip() for name in header if name.strip())[:200])
    return found


def _row(number, row, columns, order):
    cell = lambda name: row[columns[name]].strip() if name in columns and columns[name] < len(row) else ''
    code = cell('code')
    try:
        if code.startswith(RISKY):
            raise CellProblem('formula', code)
        if not code:
            raise CellProblem('code')
        if 'moment' in columns:
            return number, code, [parse_moment(cell('moment'), order)], None
        day = parse_date(cell('date'), order)
        if 'time' in columns:
            return number, code, [datetime.combine(day, parse_time(cell('time')))], None
        start, stop = (datetime.combine(day, parse_time(cell(name))) if cell(name) else None for name in ('in', 'out'))
        if start and stop and stop < start:         # pulang lewat tengah malam
            stop += timedelta(days=1)
        moments = [m for m in (start, stop) if m]
        if not moments:
            raise CellProblem('time', '')
        return number, code, moments, None
    except CellProblem as problem:
        return number, code, [], problem


def group(moments, cutoff=4.0, gap=5):
    """{hari kerja: [waktu]}: tempelan sebelum `cutoff` milik hari sebelumnya, dan tempelan berulang dalam `gap` menit dihitung sekali."""
    days = {}
    for moment in sorted(set(moments)):
        day = (moment - timedelta(hours=cutoff)).date()
        kept = days.setdefault(day, [])
        if not kept or moment - kept[-1] >= timedelta(minutes=gap):
            kept.append(moment)
    return days
