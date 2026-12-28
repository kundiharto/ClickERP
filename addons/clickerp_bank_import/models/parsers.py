"""Parser mutasi bank. Setiap parser mengembalikan (daftar baris, meta).
Baris: {date, payment_ref, amount, partner_name, account_number, ref, balance, bank_id}.
Semua parser defensif: galat format -> ParseError (pesan Indonesia)."""
import csv
import io
import re
import zipfile
from datetime import date, datetime

from lxml import etree

MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 20000


class ParseError(Exception):
    pass


ALIASES = {
    'date': ['date', 'tanggal', 'tgl', 'transaction date', 'tanggal transaksi', 'booking date', 'value date', 'posting date', 'tgl transaksi'],
    'label': ['label', 'description', 'keterangan', 'deskripsi', 'uraian', 'memo', 'remark', 'remarks', 'narrative', 'details',
              'payment ref', 'payment_ref', 'berita', 'transaction details', 'uraian transaksi'],
    'partner': ['partner', 'partner name', 'nama', 'counterparty', 'mitra', 'beneficiary', 'nama penerima', 'payee'],
    'amount': ['amount', 'jumlah', 'nominal', 'mutasi', 'nilai', 'amount (idr)'],
    'debit': ['debit', 'debet', 'db', 'withdrawal', 'withdrawals', 'keluar', 'dr', 'uang keluar'],
    'credit': ['credit', 'kredit', 'cr', 'deposit', 'deposits', 'masuk', 'uang masuk'],
    'balance': ['balance', 'saldo', 'running balance', 'saldo akhir'],
    'ref': ['reference', 'ref', 'referensi', 'no. ref', 'no ref', 'id', 'transaction id', 'no referensi'],
    'account': ['account number', 'no rekening', 'rekening', 'account', 'iban', 'nomor rekening'],
    'value_date': ['value date', 'tanggal valuta', 'tgl valuta', 'tanggal efektif', 'effective date'],
}
DATE_FORMATS = ['%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y', '%Y/%m/%d', '%d %b %Y', '%d %B %Y', '%d/%m/%y', '%m/%d/%Y', '%Y%m%d']


def parse_date(value, fmt=None):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or '').strip()
    if not text:
        return None
    text = text.split('T')[0] if re.match(r'^\d{4}-\d{2}-\d{2}T', text) else text
    text = re.sub(r"\s+\d{1,2}:\d{2}(:\d{2})?$", '', text)  # buang jam
    for f in ([fmt] if fmt else []) + DATE_FORMATS:
        try:
            return datetime.strptime(text, f).date()
        except ValueError:
            continue
    raise ParseError(f'Tanggal tidak dikenali: “{text}”. Pilih format tanggal yang sesuai.')


def parse_amount(value, decimal=None):
    """Angka dari teks bank: '1.234.567,89', '1,234.56', '(500)', '500-', '1.000,00 DB'/'CR'. decimal: '.' | ',' | None (otomatis)."""
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value or '').strip()
    if not text:
        return 0.0
    sign = 1.0
    m = re.search(r'\s*(DB|DR|CR|D|C)$', text, flags=re.I)
    if m and re.search(r'\d', text[:m.start()]):
        sign = -1.0 if m.group(1).upper() in ('DB', 'DR', 'D') else 1.0
        text = text[:m.start()].strip()
    if text.startswith('(') and text.endswith(')'):
        sign, text = -sign, text[1:-1]
    if text.endswith('-'):
        sign, text = -sign, text[:-1]
    text = re.sub(r'[^\d.,\-+]', '', text)
    if text.startswith('-'):
        sign, text = -sign, text[1:]
    text = text.lstrip('+')
    if not text:
        return 0.0
    if decimal is None:
        if '.' in text and ',' in text:
            decimal = '.' if text.rfind('.') > text.rfind(',') else ','
        elif ',' in text:
            decimal = ',' if (text.count(',') == 1 and len(text.split(',')[1]) != 3) else '.'
            if decimal == '.':
                decimal = None  # koma = ribuan
        elif '.' in text:
            decimal = '.' if (text.count('.') == 1 and len(text.split('.')[1]) != 3) else None
    if decimal == ',':
        text = text.replace('.', '').replace(',', '.')
    elif decimal == '.':
        text = text.replace(',', '')
    else:
        text = text.replace(',', '').replace('.', '')
    try:
        return sign * float(text)
    except ValueError as exc:
        raise ParseError(f'Angka tidak dikenali: “{value}”.') from exc


def sniff_format(content, filename=''):
    name = (filename or '').lower()
    head = content[:2048].lstrip(b'\xef\xbb\xbf \r\n\t')
    if content[:2] == b'PK' and zipfile.is_zipfile(io.BytesIO(content)):
        return 'xlsx'
    if head.startswith(b'<?xml') or head.startswith(b'<Document'):
        return 'camt' if b'camt' in content[:4000].lower() or b'<BkToCstmrStmt' in content[:8000] else 'camt'
    if b'OFXHEADER' in head or b'<OFX>' in content[:4000].upper():
        return 'ofx'
    if head.startswith(b'!Type') or head.startswith(b'!Account') or name.endswith('.qif'):
        return 'qif'
    if name.endswith(('.ofx', '.qfx')):
        return 'ofx'
    return 'csv'


def _decode(content):
    for enc in ('utf-8-sig', 'utf-16', 'cp1252', 'latin-1'):
        try:
            return content.decode(enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    raise ParseError('Encoding file tidak dikenali.')


# ---------------------------------------------------------------------- CSV / XLSX
def _norm(s):
    return re.sub(r'\s+', ' ', str(s or '').strip().lower())


def _text(value):
    """Isi sel sebagai teks. Excel menyimpan nomor rekening sebagai angka, jadi 12345.0 dibaca 12345."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value if value is not None else '').replace('\x00', '').strip()


def _optional_date(value, fmt=None):
    """Tanggal pelengkap: yang tidak terbaca dikosongkan, bukan ditebak dan bukan menggagalkan impornya."""
    try:
        return parse_date(value, fmt) or None
    except ParseError:
        return None


def _raw_row(header, row):
    """Baris asli dari bank: {judul kolom (atau nomornya): isi}, tanpa sel kosong."""
    raw = {}
    for number, cell in enumerate(row, start=1):
        name, text = _text(header[number - 1]) if number <= len(header) else '', _text(cell)
        if text:
            raw[f'{name} ({number})' if name in raw else name or str(number)] = text
    return raw


def _rows_to_lines(rows, opts):
    opts = opts or {}
    if not rows:
        raise ParseError('File kosong.')
    has_header = opts.get('has_header', True)
    header = [_norm(c) for c in rows[0]] if has_header else []
    body = rows[1:] if has_header else rows

    def col(key):
        want = _norm(opts.get('col_' + key))
        if want:
            if want in header:
                return header.index(want)
            if want.isdigit() and int(want) <= len(rows[0]):
                return int(want) - 1
            raise ParseError(f'Kolom “{opts.get("col_" + key)}” tidak ada di file.')
        for alias in ALIASES[key]:
            if alias in header:
                return header.index(alias)
        return None
    idx = {k: col(k) for k in ALIASES}
    if idx['date'] is None or (idx['amount'] is None and idx['debit'] is None and idx['credit'] is None):
        raise ParseError('Kolom tanggal dan jumlah (atau debit/kredit) tidak ditemukan. Isi pemetaan kolom secara manual.')
    dec = opts.get('decimal') or None
    out = []
    for n, row in enumerate(body, start=2 if has_header else 1):
        if not any(str(c).strip() for c in row if c is not None):
            continue
        get = lambda k: (row[idx[k]] if idx[k] is not None and idx[k] < len(row) else None)  # noqa: E731
        d = parse_date(get('date'), opts.get('date_format'))
        if d is None:
            continue
        if idx['amount'] is not None and str(get('amount') or '').strip() != '':
            amount = parse_amount(get('amount'), dec)
        else:
            amount = parse_amount(get('credit'), dec) - abs(parse_amount(get('debit'), dec))
        label = str(get('label') or '').strip() or str(get('ref') or '').strip() or '/'
        bal = get('balance')
        out.append({'date': d, 'payment_ref': label, 'amount': amount, 'partner_name': str(get('partner') or '').strip() or None,
                    'account_number': _text(get('account')) or None, 'ref': _text(get('ref')) or None,
                    'balance': parse_amount(bal, dec) if bal not in (None, '') else None,
                    'value_date': _optional_date(get('value_date'), opts.get('date_format')), 'external_id': None,
                    'raw': _raw_row(rows[0] if has_header else [], row), 'identity': {'ref': str(get('ref') or '').strip() or None}})
        if len(out) > MAX_ROWS:
            raise ParseError(f'Terlalu banyak baris (maks {MAX_ROWS}).')
    if not out:
        raise ParseError('Tidak ada baris transaksi yang terbaca.')
    return out, {}


def parse_csv(content, opts=None):
    opts = opts or {}
    text = _decode(content)
    delim = opts.get('delimiter')
    if not delim:
        try:
            delim = csv.Sniffer().sniff(text[:4096], delimiters=',;\t|').delimiter
        except csv.Error:
            delim = ','
    return _rows_to_lines(list(csv.reader(io.StringIO(text), delimiter=delim)), opts)


def parse_xlsx(content, opts=None):
    try:
        import openpyxl  # noqa: PLC0415
        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        ws = wb.worksheets[0]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
    except Exception as exc:  # pylint: disable=broad-except
        raise ParseError('File XLSX tidak dapat dibaca.') from exc
    return _rows_to_lines(rows, opts)


# ---------------------------------------------------------------------- OFX
def parse_ofx(content, opts=None):
    text = _decode(content)
    blocks = re.findall(r'<STMTTRN>(.*?)(?:</STMTTRN>|(?=<STMTTRN>)|(?=</BANKTRANLIST>))', text, flags=re.S | re.I)
    if not blocks:
        raise ParseError('Tidak ada transaksi (<STMTTRN>) pada file OFX.')

    def tag(block, name):
        m = re.search(rf'<{name}>\s*([^<\r\n]*)', block, flags=re.I)
        return m.group(1).strip() if m else ''
    out = []
    for b in blocks:
        dt = tag(b, 'DTPOSTED')[:8]
        out.append({'date': parse_date(dt, '%Y%m%d'), 'amount': parse_amount(tag(b, 'TRNAMT'), '.'),
                    'payment_ref': tag(b, 'MEMO') or tag(b, 'NAME') or tag(b, 'CHECKNUM') or '/',
                    'partner_name': tag(b, 'NAME') or None, 'account_number': None, 'ref': tag(b, 'FITID') or None, 'balance': None,
                    'value_date': _optional_date(tag(b, 'DTAVAIL')[:8], '%Y%m%d'), 'external_id': tag(b, 'FITID') or None,
                    'raw': {name.upper(): value.strip() for name, value in re.findall(r'<([A-Za-z0-9.]+)>\s*([^<\r\n]+)', b) if value.strip()}})
    meta = {}
    m = re.search(r'<LEDGERBAL>.*?<BALAMT>\s*([^<\r\n]+)', text, flags=re.S | re.I)
    if m:
        meta['balance_end'] = parse_amount(m.group(1), '.')
    acct = re.search(r'<ACCTID>\s*([^<\r\n]+)', text, flags=re.I)
    if acct:
        for o in out:
            o['account_number'] = None
        meta['account_number'] = acct.group(1).strip()
    return out, meta


# ---------------------------------------------------------------------- QIF
def parse_qif(content, opts=None):
    text = _decode(content)
    out, cur, source = [], {}, {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('!'):
            continue
        code, val = line[0], line[1:].strip()
        if val:
            source[code] = val
        if code == '^':
            if cur.get('date') and 'amount' in cur:
                out.append({'date': cur['date'], 'amount': cur['amount'], 'payment_ref': cur.get('memo') or cur.get('payee') or '/',
                            'partner_name': cur.get('payee'), 'account_number': None, 'ref': cur.get('num'), 'balance': None,
                            'value_date': None, 'external_id': None, 'raw': source})
            cur, source = {}, {}
        elif code == 'D':
            v = re.sub(r"'", '/20', val.replace(' ', ''))
            cur['date'] = parse_date(v)
        elif code == 'T':
            cur['amount'] = parse_amount(val, '.')
        elif code == 'P':
            cur['payee'] = val
        elif code == 'M':
            cur['memo'] = val
        elif code == 'N':
            cur['num'] = val
    if not out:
        raise ParseError('Tidak ada transaksi pada file QIF.')
    return out, {}


# ---------------------------------------------------------------------- CAMT.053
def parse_camt(content, opts=None):
    try:
        root = etree.fromstring(content, parser=etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False))
    except etree.XMLSyntaxError as exc:
        raise ParseError('File XML tidak valid.') from exc
    for el in root.iter():
        if isinstance(el.tag, str) and '}' in el.tag:
            el.tag = el.tag.split('}', 1)[1]

    def txt(node, path):
        found = node.find(path)
        return (found.text or '').strip() if found is not None and found.text else ''

    def raw(node, prefix='', found=None):
        """{jalur elemen: isi} untuk seluruh isi satu mutasi; elemen yang berulang digabung."""
        found = {} if found is None else found
        for child in node:
            if isinstance(child.tag, str):
                path, text = prefix + child.tag, _text(child.text)
                if text:
                    found[path] = f'{found[path]} | {text}' if path in found else text
                raw(child, f'{path}/', found)
        return found
    out, meta = [], {}
    stmts = root.findall('.//Stmt')
    if not stmts:
        raise ParseError('Bukan file CAMT.053 (elemen <Stmt> tidak ada).')
    for st in stmts:
        meta['account_number'] = txt(st, 'Acct/Id/IBAN') or txt(st, 'Acct/Id/Othr/Id')
        for bal in st.findall('Bal'):
            code = txt(bal, 'Tp/CdOrPrtry/Cd')
            val = parse_amount(txt(bal, 'Amt'), '.') * (-1 if txt(bal, 'CdtDbtInd') == 'DBIT' else 1)
            if code == 'CLBD':
                meta['balance_end'] = val
            elif code == 'OPBD':
                meta['balance_start'] = val
        for e in st.findall('Ntry'):
            amount = parse_amount(txt(e, 'Amt'), '.') * (-1 if txt(e, 'CdtDbtInd') == 'DBIT' else 1)
            d = parse_date(txt(e, 'BookgDt/Dt') or txt(e, 'BookgDt/DtTm') or txt(e, 'ValDt/Dt'))
            details = e.findall('NtryDtls/TxDtls')
            tx = details[0] if details else None
            role = 'Cdtr' if amount < 0 else 'Dbtr'
            # Satu mutasi untuk beberapa pengirim tidak punya satu nama atau rekening yang benar.
            single = len(details) == 1
            first_name = txt(tx, f'RltdPties/{role}/Nm') if details else ''
            partner = first_name if single else ''
            acct = (txt(tx, f'RltdPties/{role}Acct/Id/IBAN') or txt(tx, f'RltdPties/{role}Acct/Id/Othr/Id')) if single else ''
            ustrd = ' '.join(x.text.strip() for x in (tx.findall('RmtInf/Ustrd') if tx is not None else []) if x.text)
            end_to_end = txt(tx, 'Refs/EndToEndId') if tx is not None else ''
            fallback = txt(e, 'AcctSvcrRef') or txt(e, 'NtryRef')
            ref = (end_to_end if end_to_end != 'NOTPROVIDED' else '') or fallback
            out.append({'date': d, 'amount': amount, 'payment_ref': ustrd or txt(e, 'AddtlNtryInf') or end_to_end or fallback or '/',
                        'partner_name': partner or None, 'account_number': acct or None, 'ref': ref or None, 'balance': None,
                        'value_date': _optional_date(txt(e, 'ValDt/Dt') or txt(e, 'ValDt/DtTm')), 'external_id': txt(e, 'AcctSvcrRef') or None, 'raw': raw(e),
                        'identity': {'ref': end_to_end or fallback or None, 'partner_name': first_name or None}})
    if not out:
        raise ParseError('Tidak ada transaksi (<Ntry>) pada file CAMT.')
    return out, meta


PARSERS = {'csv': parse_csv, 'xlsx': parse_xlsx, 'ofx': parse_ofx, 'qif': parse_qif, 'camt': parse_camt}


def parse_file(content, filename='', fmt='auto', opts=None):
    if not content:
        raise ParseError('Pilih file terlebih dahulu.')
    if len(content) > MAX_BYTES:
        raise ParseError(f'File terlalu besar (maks {MAX_BYTES // 1024 // 1024} MB).')
    fmt = sniff_format(content, filename) if fmt in (None, '', 'auto') else fmt
    try:
        return fmt, *PARSERS[fmt](content, opts or {})
    except ParseError:
        raise
    except Exception as exc:  # pylint: disable=broad-except
        raise ParseError(f'File tidak dapat dibaca sebagai {fmt.upper()}: {type(exc).__name__}') from exc
