"""Pengolahan teks pesan yang pasti (tanpa AI): isi variabel, periksa sisa placeholder, dan ringkas balasan."""
import re

LINK = 'tautan'   # satu-satunya placeholder yang boleh tersisa di composer; diganti tautan aman saat dikirim
LINK_TOKEN = '{{%s}}' % LINK
MAX_BODY = 4096
_VAR = re.compile(r'\{\{\s*([a-z0-9_]+)\s*\}\}')
_RAW = re.compile(r'\{\{.*?\}\}|\{\{|\}\}|\{%.*?%\}|\$\{.*?\}|<%.*?%>|\[(?:nama|nomor|total|tanggal|isi)\]', re.I | re.S)


def names(raw):
    return [n.strip() for n in (raw or '').split(',') if n.strip()]


def pairs(raw):
    """'nama=Bapak/Ibu' per baris → dict."""
    out = {}
    for line in (raw or '').splitlines():
        key, sep, value = line.partition('=')
        if sep and key.strip():
            out[key.strip()] = value.strip()
    return out


def facts_of(raw):
    return pairs((raw or '').replace(',', '\n'))


def variables_in(body):
    return list(dict.fromkeys(_VAR.findall(body or '')))


def render(body, values, fallbacks=None, link=False):
    """→ (teks, variabel wajib-isi yang kosong). Baris yang memuat {{tautan}} dibuang bila tautan tidak dipakai."""
    fallbacks = fallbacks or {}
    lines = (body or '').splitlines()
    if not link:
        lines = [line for line in lines if LINK not in _VAR.findall(line)]
    missing = []

    def swap(match):
        key = match.group(1)
        if key == LINK:
            return LINK_TOKEN
        value = values.get(key)
        if value in (None, False, ''):
            value = fallbacks.get(key)
        if value in (None, False, ''):
            missing.append(key)
            return match.group(0)
        return str(value).replace('\xa0', ' ')

    text = _VAR.sub(swap, '\n'.join(lines))
    return re.sub(r'\n{3,}', '\n\n', text).strip(), list(dict.fromkeys(missing))


def raw_placeholders(body):
    return [m for m in _RAW.findall(body or '') if _VAR.sub(lambda v: v.group(1), m) != LINK]


def one_sentence(value, limit=160):
    """Ringkasan balasan paling banyak satu kalimat, tanpa baris baru."""
    value = re.sub(r'\s+', ' ', value or '').strip()
    first = re.split(r'(?<=[.!?])\s', value, maxsplit=1)[0]
    return first[:limit].rstrip()
