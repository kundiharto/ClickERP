"""Parser alamat berbasis aturan (rule-based) untuk alamat Indonesia — tanpa layanan eksternal.

Hasil: dict dengan `fields` (street, rt, rw, subdistrict, district, city, state, zip, country_code),
`confidence` (0..1), `matched_by` (daftar aturan yang cocok) dan `warnings`.
Pencocokan ke master wilayah dilakukan oleh AddressService (parse_raw_address)."""
import re

from .text import normalize

STREET_RE = re.compile(
    r'\b(?:jl|jln|jalan|gg|gang|kp|kampung|komp|komplek|perum|perumahan|dusun|dsn|blok)\b\.?\s*[^,\n]*?'
    r'(?=(?:\s*(?:,|\n)|\s+(?:rt|rw|kel|kec|kab|kota|prov|no)\b|$))', re.I)
NO_RE = re.compile(r'\b(?:no|nomor|nmr)\.?\s*([\w/\-]+)', re.I)
RT_RE = re.compile(r'\brt\.?\s*[:/]?\s*0*(\d{1,3})\b(?:\s*[/,]?\s*rw\.?\s*[:/]?\s*0*(\d{1,3}))?', re.I)
RW_RE = re.compile(r'\brw\.?\s*[:/]?\s*0*(\d{1,3})\b', re.I)
SLASH_RTRW_RE = re.compile(r'\b0*(\d{1,3})\s*/\s*0*(\d{1,3})\b')
KEL_RE = re.compile(r'\b(?:kel|kelurahan|desa|ds)\.?\s+([A-Za-z][A-Za-z\s\.\-]*?)(?=\s*(?:,|\n|\bkec\b|\bkecamatan\b|\bkab\b|\bkota\b|\bprov\b|\d{5}|$))', re.I)
KEC_RE = re.compile(r'\b(?:kec|kecamatan)\.?\s+([A-Za-z][A-Za-z\s\.\-]*?)(?=\s*(?:,|\n|\bkab\b|\bkabupaten\b|\bkota\b|\bprov\b|\bprovinsi\b|\d{5}|$))', re.I)
KAB_RE = re.compile(r'\b(kab|kabupaten|kota)\.?\s+([A-Za-z][A-Za-z\s\.\-]*?)(?=\s*(?:,|\n|\bprov\b|\bprovinsi\b|\d{5}|$))', re.I)
PROV_RE = re.compile(r'\b(?:prov|provinsi)\.?\s+([A-Za-z][A-Za-z\s\.\-]*?)(?=\s*(?:,|\n|\d{5}|$))', re.I)
ZIP_ID_RE = re.compile(r'(?<!\d)(\d{5})(?!\d)')
ZIP_SG_RE = re.compile(r'\bsingapore?a?\s*[,\-]?\s*(\d{6})\b|(?<!\d)(\d{6})(?!\d)', re.I)
PHONE_RE = re.compile(r'(?:\+?62|0)\d[\d\s\-]{7,}\d')
LABEL_RE = re.compile(r'^\s*(?:nama|penerima|alamat|telp|telepon|hp|no\.?\s*hp|wa|whatsapp|kode\s*pos)\s*[:\-]\s*', re.I | re.M)
DROP_LINE_RE = re.compile(r'^\s*(?:nama|penerima|telp|telepon|hp|no\.?\s*hp|wa|whatsapp)\s*[:\-].*$', re.I | re.M)
SG_HINT = re.compile(r'\bsingapore\b|\bsingapura\b', re.I)


def _clean(v):
    return re.sub(r'\s+', ' ', (v or '')).strip(' ,.;-\n')


def parse_indonesian_address(raw):
    """Urai teks alamat bebas (mis. dari WhatsApp). Tidak pernah melempar galat."""
    text = raw or ''
    f = {}
    matched, warnings = [], []
    if not text.strip():
        return {'fields': {}, 'confidence': 0.0, 'matched_by': [], 'warnings': ['Teks kosong'], 'country_code': False}

    # Singapura: kode pos 6 digit + kata Singapore
    if SG_HINT.search(text):
        f['country_code'] = 'SG'
        matched.append('negara:singapura')
        m = ZIP_SG_RE.search(text)
        if m:
            f['zip'] = m.group(1) or m.group(2)
            matched.append('kodepos:sg6')
        body = ZIP_SG_RE.sub('', SG_HINT.sub('', text))
        body = PHONE_RE.sub('', LABEL_RE.sub('', body))
        parts = [_clean(p) for p in re.split(r'[,\n]', body) if _clean(p)]
        if parts:
            f['street'] = ', '.join(parts)
            matched.append('jalan:bebas')
        f.setdefault('city', 'Singapore')
        conf = 0.5 + (0.3 if f.get('zip') else 0) + (0.1 if f.get('street') else 0)
        if not f.get('zip'):
            warnings.append('Kode pos 6 digit Singapura tidak ditemukan')
        return {'fields': f, 'confidence': round(min(conf, 1.0), 2), 'matched_by': matched, 'warnings': warnings, 'country_code': 'SG'}

    text = DROP_LINE_RE.sub('', text)
    work = PHONE_RE.sub(' ', LABEL_RE.sub('', text))
    work = work.replace('\r', '\n')

    # kode pos
    zm = ZIP_ID_RE.findall(work)
    if zm:
        f['zip'] = zm[-1]
        matched.append('kodepos:5digit')
        if len(set(zm)) > 1:
            warnings.append('Lebih dari satu angka 5 digit; memakai yang terakhir sebagai kode pos')
    else:
        warnings.append('Kode pos tidak ditemukan')

    # RT / RW
    m = RT_RE.search(work)
    if m:
        f['rt'] = m.group(1)
        if m.group(2):
            f['rw'] = m.group(2)
        matched.append('rt')
    m = RW_RE.search(work)
    if m and not f.get('rw'):
        f['rw'] = m.group(1)
    if f.get('rw'):
        matched.append('rw')
    if 'rt' not in f:
        sm = SLASH_RTRW_RE.search(work)
        if sm and re.search(r'\brt', work, re.I) is None and not re.search(r'\bno\.?\s*' + re.escape(sm.group(0)), work, re.I):
            f['rt'], f['rw'] = sm.group(1), sm.group(2)
            matched.append('rt/rw:garis-miring')
            warnings.append('RT/RW diduga dari pola nn/nn — periksa')

    # administratif (dari yang paling spesifik)
    m = KEL_RE.search(work)
    if m:
        f['subdistrict'] = _clean(m.group(1))
        matched.append('kelurahan')
    m = KEC_RE.search(work)
    if m:
        f['district'] = _clean(m.group(1))
        matched.append('kecamatan')
    m = KAB_RE.search(work)
    if m:
        f['city'] = _clean(m.group(2))
        f['city_kind'] = 'kota' if m.group(1).lower() == 'kota' else 'kabupaten'
        matched.append('kota/kab')
    m = PROV_RE.search(work)
    if m:
        f['state'] = _clean(m.group(1))
        matched.append('provinsi')

    # jalan
    sm = STREET_RE.search(work)
    if sm:
        street = _clean(sm.group(0))
        nm = NO_RE.search(work[sm.end():sm.end() + 25]) if not NO_RE.search(street) else None
        if nm:
            street += ' No. ' + nm.group(1)
        f['street'] = street
        matched.append('jalan')
    else:
        first = _clean(re.split(r'[\n]', work.strip())[0])
        if first:
            f['street'] = first
            matched.append('jalan:baris-pertama')
            warnings.append('Awalan jalan (Jl./Gg.) tidak ditemukan; baris pertama dipakai sebagai jalan')

    # tanpa penanda eksplisit: pecah koma, ambil dua segmen terakhir sebagai kota/provinsi
    if 'city' not in f:
        pre = ZIP_ID_RE.sub('', work)
        segs = [_clean(s) for s in re.split(r'[,\n]', pre) if _clean(s)]
        known = {normalize(f.get(k, '')) for k in ('street', 'subdistrict', 'district')}
        tail = [s for s in segs if normalize(s) not in known and not re.match(r'^(jl|jln|gg|rt|rw|no)\b', s, re.I)]
        if tail:
            f['city'] = tail[-1] if len(tail) == 1 else tail[-2]
            if len(tail) >= 2 and 'state' not in f:
                f['state'] = tail[-1]
            matched.append('kota:segmen-akhir')
            warnings.append('Kota/provinsi ditebak dari segmen teks tanpa penanda (Kota/Kab./Prov.)')
        elif sm:
            rest = work[sm.end():]
            rest = re.sub(r'^\s*(?:no|nomor|nmr)\.?\s*[\w/\-]+', '', rest, flags=re.I)
            rest = _clean(re.sub(r'\b(?:rt|rw)\.?\s*\d+', '', rest, flags=re.I))
            if rest and not re.search(r'\d', rest):
                f['city'] = rest
                matched.append('kota:sisa-teks')
                warnings.append('Kota ditebak dari sisa teks setelah nomor jalan')

    # provinsi tanpa penanda: segmen setelah kota/kab, sebelum kode pos
    if 'state' not in f and f.get('city_kind'):
        pre = ZIP_ID_RE.sub('', work)
        segs = [_clean(s) for s in re.split(r'[,\n]', pre) if _clean(s)]
        for i, s in enumerate(segs):
            # segmennya harus bertanda Kota/Kab.: "Kec. Bandung Wetan" dan "Jl. Bandung" juga memuat nama kotanya
            kab = KAB_RE.search(s)
            if kab and normalize(_clean(kab.group(2))) == normalize(f['city']) and i + 1 < len(segs):
                f['state'] = segs[i + 1]
                matched.append('provinsi:segmen-setelah-kota')
                warnings.append('Provinsi ditebak dari segmen setelah kota/kab.')
                break

    f['country_code'] = 'ID'
    weights = {'jalan': .25, 'jalan:baris-pertama': .1, 'kelurahan': .12, 'kecamatan': .13, 'kota/kab': .2,
               'kota:segmen-akhir': .1, 'provinsi': .1, 'provinsi:segmen-setelah-kota': .06, 'kodepos:5digit': .15, 'rt': .03, 'rw': .02, 'rt/rw:garis-miring': .02}
    conf = sum(weights.get(k, 0) for k in matched)
    return {'fields': f, 'confidence': round(min(conf, 1.0), 2), 'matched_by': matched, 'warnings': warnings, 'country_code': 'ID'}
