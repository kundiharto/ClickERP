"""Pembaca sumber kurs resmi. Tanpa ketergantungan ke basis data, sehingga bisa diuji tersendiri.

Setiap sumber mengembalikan {kode: {tanggal: nilai 1 satuan mata uang itu dalam mata uang dasar sumbernya}} (Decimal).
Alamatnya tetap di sini dan tidak bisa diubah pengguna. Yang dikirim hanya kode mata uang dan rentang tanggal."""
from datetime import date
from decimal import Decimal, InvalidOperation

import requests
from lxml import etree

BI_URL = 'https://www.bi.go.id/biwebservice/wskursbi.asmx/getSubKursLokal3'
ECB_URL = 'https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml'
TIMEOUT = (5, 20)
MAX_BYTES = 3 * 1024 * 1024
ECB_NS = '{http://www.ecb.int/vocabulary/2002-08-01/eurofxref}Cube'


class SourceError(Exception):
    """Sumber tidak bisa dipakai saat ini. Pesannya aman ditampilkan ke pengguna."""


def _get(url, params=None):
    try:
        with requests.get(url, params=params, timeout=TIMEOUT, headers={'User-Agent': 'ClickERP'}, allow_redirects=False, stream=True) as response:
            if response.status_code != 200:
                raise SourceError(f'sumber menjawab dengan kode {response.status_code}')
            body = b''
            for chunk in response.iter_content(65536):
                body += chunk
                if len(body) > MAX_BYTES:
                    raise SourceError('jawaban sumber terlalu besar')
            return body
    except requests.Timeout as error:
        raise SourceError('sumber tidak menjawab tepat waktu') from error
    except requests.RequestException as error:
        raise SourceError('sumber tidak bisa dihubungi') from error


def _xml(body):
    try:
        return etree.fromstring(body, etree.XMLParser(resolve_entities=False, no_network=True))
    except (etree.XMLSyntaxError, ValueError) as error:
        raise SourceError('jawaban sumber tidak bisa dibaca') from error


def _positive(text):
    value = Decimal((text or '').strip())
    if not value.is_finite() or value <= 0:
        raise InvalidOperation
    return value


def parse_bi(body, code):
    """Kurs tengah Bank Indonesia: (beli + jual) / 2 per satuan. Yen, misalnya, diterbitkan per 100."""
    root, out = _xml(body), {}
    if etree.QName(root).localname != 'DataSet':
        raise SourceError('jawaban sumber tidak dikenali')
    try:
        for row in root.iter('Table'):
            if (row.findtext('mts_subkurslokal') or '').strip() != code:
                continue
            buy, sell, unit = (_positive(row.findtext(f'{name}_subkurslokal')) for name in ('beli', 'jual', 'nil'))
            out[date.fromisoformat((row.findtext('tgl_subkurslokal') or '')[:10])] = (buy + sell) / 2 / unit
    except (InvalidOperation, ValueError) as error:
        raise SourceError('isi kurs dari sumber tidak wajar') from error
    return out


def parse_ecb(body):
    root, out = _xml(body), {'EUR': {}}
    try:
        for day in root.iter(ECB_NS):
            if not day.get('time'):
                continue
            when = date.fromisoformat(day.get('time'))
            out['EUR'][when] = Decimal(1)
            for row in day.iter(ECB_NS):
                if row.get('currency'):
                    out.setdefault(row.get('currency'), {})[when] = 1 / _positive(row.get('rate'))
    except (InvalidOperation, ValueError) as error:
        raise SourceError('isi kurs dari sumber tidak wajar') from error
    if not out['EUR']:
        raise SourceError('jawaban sumber tidak dikenali')
    return out


def fetch_bi(codes, start, end):
    return {code: parse_bi(_get(BI_URL, {'mts': code, 'startdate': start.isoformat(), 'enddate': end.isoformat()}), code)
            for code in sorted(codes) if code != 'IDR'}


def fetch_ecb(codes, start, end):
    table = parse_ecb(_get(ECB_URL))
    return {code: {day: value for day, value in table.get(code, {}).items() if start <= day <= end} for code in codes}


SOURCES = {'bi': ('IDR', fetch_bi), 'ecb': ('EUR', fetch_ecb)}


def cross_rates(source, company_code, codes, start, end):
    """{kode: {tanggal: jumlah satuan mata uang itu untuk 1 satuan mata uang perusahaan}}"""
    base, fetch = SOURCES[source]
    table = fetch(set(codes) | {company_code}, start, end)
    company = table.get(company_code, {})
    out = {}
    for code in codes:
        if company_code == base:
            out[code] = {day: 1 / value for day, value in table.get(code, {}).items()}
        elif code == base:
            out[code] = dict(company)
        else:
            out[code] = {day: company[day] / value for day, value in table.get(code, {}).items() if day in company}
    return out
