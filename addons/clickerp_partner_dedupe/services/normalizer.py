"""Lapis 1 — normalisasi murni Python (tanpa ORM, tanpa Odoo).

Semua fungsi deterministik dan aman dipanggil dengan nilai kosong/None. Hasil normalisasi
hanya dipakai untuk pencocokan; field tampilan tidak pernah diubah.
"""
import re
import unicodedata
from typing import NamedTuple

try:  # opsional: bila terpasang, dipakai untuk validasi nomor internasional
    import phonenumbers
except ImportError:  # pragma: no cover - bergantung lingkungan
    phonenumbers = None

# --------------------------------------------------------------------- umum


def strip_accents(text):
    text = unicodedata.normalize('NFKD', text or '')
    return ''.join(c for c in text if not unicodedata.combining(c))


def _plain(text):
    """Huruf kecil, tanpa aksen, tanda baca → spasi (titik di dalam singkatan dibuang dulu), spasi tunggal."""
    text = strip_accents(str(text or '')).lower()
    text = text.replace('&', ' dan ')
    text = re.sub(r"(?<=\w)\.(?=\w)", '', text)  # "s.t." → "st", "p.t" → "pt"
    text = re.sub(r"[^a-z0-9]+", ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


# --------------------------------------------------------------- badan hukum

# kunci = token(s) setelah _plain(); nilai = kode entity_type
LEGAL_FORMS = {
    'pt': 'pt', 'perseroan terbatas': 'pt', 'persero': 'pt', 'tbk': 'tbk', 'cv': 'cv', 'commanditaire vennootschap': 'cv',
    'ud': 'ud', 'pd': 'pd', 'tb': 'tb', 'firma': 'firma', 'fa': 'firma', 'yayasan': 'yayasan', 'koperasi': 'koperasi',
    'kop': 'koperasi', 'ltd': 'ltd', 'limited': 'ltd', 'inc': 'inc', 'incorporated': 'inc', 'corp': 'corp',
    'corporation': 'corp', 'llc': 'llc', 'pte': 'pte', 'sdn bhd': 'sdn_bhd', 'sdn': 'sdn_bhd', 'bhd': 'sdn_bhd',
    'gmbh': 'gmbh',
}
# bentuk berkata-banyak diperiksa lebih dulu
_MULTI = sorted((k for k in LEGAL_FORMS if ' ' in k), key=len, reverse=True)
_SINGLE = {k for k in LEGAL_FORMS if ' ' not in k}
# bentuk yang bukan awalan/akhiran nama biasa dan sering ikut sebagai "suffix pelengkap" (mis. PT ... Tbk)
_PRIORITY = ('pt', 'cv', 'ud', 'pd', 'tb', 'firma', 'yayasan', 'koperasi', 'ltd', 'inc', 'corp', 'llc', 'pte', 'sdn_bhd', 'gmbh', 'tbk')


class NormalizedName(NamedTuple):
    name: str
    entity_type: str


def normalize_company_name(name):
    """→ NormalizedName(name, entity_type). Bentuk hukum hanya dilepas di tepi (awal/akhir), per token utuh."""
    tokens = _plain(name).split()
    found = []
    # lepas dari awal
    changed = True
    while tokens and changed:
        changed = False
        for multi in _MULTI:
            parts = multi.split()
            if tokens[:len(parts)] == parts and len(tokens) > len(parts):
                found.append(LEGAL_FORMS[multi]); tokens = tokens[len(parts):]; changed = True; break
        else:
            if tokens[0] in _SINGLE and len(tokens) > 1:
                found.append(LEGAL_FORMS[tokens[0]]); tokens = tokens[1:]; changed = True
    # lepas dari akhir
    changed = True
    while tokens and changed:
        changed = False
        for multi in _MULTI:
            parts = multi.split()
            if tokens[-len(parts):] == parts and len(tokens) > len(parts):
                found.append(LEGAL_FORMS[multi]); tokens = tokens[:-len(parts)]; changed = True; break
        else:
            if tokens[-1] in _SINGLE and len(tokens) > 1:
                found.append(LEGAL_FORMS[tokens[-1]]); tokens = tokens[:-1]; changed = True
    entity = next((e for e in _PRIORITY if e in found), '')
    return NormalizedName(' '.join(tokens), entity)


# ------------------------------------------------------------------- orang

HONORIFICS = {'bpk', 'bapak', 'pak', 'ibu', 'bu', 'sdr', 'sdri', 'saudara', 'saudari', 'mr', 'mrs', 'ms', 'miss', 'mas', 'mbak',
              'dr', 'drs', 'dra', 'ir', 'prof', 'hj', 'haji', 'hajjah', 'kh', 'ust', 'ustadz', 'ustadzah', 'dn', 'tn', 'ny', 'nn',
              'h', 'drg', 'drh'}
# gelar belakang (sudah tanpa titik); hanya dilepas bila token utuh & sisa nama ≥ 1 kata
DEGREES = {'st', 'se', 'sh', 'skom', 'skom', 'ssi', 'sp', 'spd', 'ssos', 'sip', 'sked', 'skep', 'sfarm', 'sag', 'sth', 'sht', 'shi',
           'mt', 'mm', 'msi', 'mkom', 'mh', 'mkn', 'mpd', 'msc', 'mba', 'mbm', 'ma', 'mag', 'mpa', 'mhum', 'mak', 'mkes',
           'phd', 'amd', 'amk', 'amkeb', 'ak', 'ca', 'cpa', 'dds', 'md', 'drs', 'dr', 'ph', 'spa', 'spog', 'spb', 'spd', 'spjp',
           'sppd', 'spm', 'spkj', 'sptht', 'apt', 'ners', 'sarjana', 'bsc', 'bba', 'ba', 'llb', 'llm', 'jr', 'sr'}
# gelar yang aman dibuang hanya bila didahului koma (bentuk pendek berisiko jadi bagian nama)
_AMBIGUOUS_DEGREES = {'ma', 'ba', 'ph', 'md', 'ak', 'ca', 'apt', 'jr', 'sr', 'sp'}


def normalize_person_name(name):
    raw = strip_accents(str(name or '')).lower()
    # pisahkan bagian setelah koma sebagai kandidat gelar: "budi santoso, s.t., m.m."
    head, _, tail = raw.partition(',')
    tail_tokens = _plain(tail).split() if tail else []
    tokens = _plain(head).split()
    while len(tokens) > 1 and tokens[0] in HONORIFICS:
        tokens = tokens[1:]
    # gelar setelah koma dibuang selama semuanya dikenali; sisanya dianggap bagian nama
    if tail_tokens and all(t in DEGREES or t in HONORIFICS for t in tail_tokens):
        pass  # seluruh ekor adalah gelar
    elif tail_tokens:
        tokens += [t for t in tail_tokens if t not in DEGREES]
    # gelar menempel di akhir tanpa koma (hanya yang tidak ambigu)
    while len(tokens) > 1 and tokens[-1] in DEGREES and tokens[-1] not in _AMBIGUOUS_DEGREES:
        tokens = tokens[:-1]
    return ' '.join(tokens)


def normalize_name_auto(name, is_company=False):
    """Pilih normalisasi nama. Di Odoo 20 `is_company` diturunkan dari NPWP (tanpa NPWP = False), jadi nama yang
    jelas berbadan hukum (PT/CV/…) tetap diperlakukan sebagai perusahaan. → NormalizedName"""
    company = normalize_company_name(name)
    if is_company or company.entity_type:
        return company
    return NormalizedName(normalize_person_name(name), '')


# ------------------------------------------------------------------ telepon

def _fallback_phone_id(raw):
    """Fallback deterministik ID (+62). Mengembalikan '' bila tidak valid."""
    s = str(raw or '').strip()
    if not s:
        return ''
    plus = s.startswith('+')
    s = re.split(r'(?i)\b(?:ext|x|ekst)\b|\bext\.|\bx\d', s)[0] if re.search(r'(?i)\b(ext|ekst)\b', s) else s
    digits = re.sub(r'\D', '', s)
    if not digits:
        return ''
    if digits.startswith('00'):
        digits = digits[2:]
        plus = True
    if plus or digits.startswith('62'):
        if digits.startswith('62'):
            national = digits[2:]
            if national.startswith('0'):
                national = national[1:]
            return '+62' + national if 8 <= len(national) <= 12 and national[0] in '2345678' and not _repetitive(national) else ''
        # nomor luar negeri berawalan +
        return '+' + digits if 8 <= len(digits) <= 15 and not _repetitive(digits) else ''
    if digits.startswith('0'):
        national = digits[1:]
        return '+62' + national if 8 <= len(national) <= 12 and national[0] in '2345678' and not _repetitive(national) else ''
    if digits.startswith('8') and 9 <= len(digits) <= 12:  # "812-3456-7890" tanpa awalan nol
        return '+62' + digits
    return ''


def _repetitive(digits):
    return len(set(digits)) <= 2 and len(digits) >= 8


def normalize_phone_e164(raw, default_region='ID'):
    s = str(raw or '').strip()
    if not s:
        return ''
    if phonenumbers is not None:
        try:
            digits = re.sub(r'\D', '', s)
            if _repetitive(digits):
                return ''
            if not s.startswith('+') and default_region == 'ID' and digits.startswith('62'):
                s = '+' + digits  # "6281234567890" → internasional
            num = phonenumbers.parse(s, default_region)
            if phonenumbers.is_possible_number(num) and not _repetitive(str(num.national_number)):
                return phonenumbers.format_number(num, phonenumbers.PhoneNumberFormat.E164)
            return ''
        except Exception:  # noqa: BLE001 - NumberParseException → pakai fallback deterministik
            pass
    return _fallback_phone_id(s) if default_region == 'ID' else _fallback_generic(s)


def _fallback_generic(raw):
    s = str(raw or '').strip()
    digits = re.sub(r'\D', '', s)
    if s.startswith('+') and 8 <= len(digits) <= 15 and not _repetitive(digits):
        return '+' + digits
    return ''


def phone_is_mobile_id(e164):
    return bool(e164) and e164.startswith('+628')


# -------------------------------------------------------------------- email

PUBLIC_EMAIL_DOMAINS = frozenset({
    'gmail.com', 'googlemail.com', 'yahoo.com', 'yahoo.co.id', 'yahoo.co.uk', 'ymail.com', 'rocketmail.com', 'hotmail.com',
    'hotmail.co.id', 'outlook.com', 'outlook.co.id', 'live.com', 'msn.com', 'icloud.com', 'me.com', 'mac.com', 'aol.com',
    'proton.me', 'protonmail.com', 'gmx.com', 'mail.com', 'yandex.com', 'zoho.com', 'rediffmail.com', 'telkom.net',
    'plasa.com', 'indosat.net.id', 'cbn.net.id',
})
_EMAIL_RE = re.compile(r"^[a-z0-9._%+'\-]+@([a-z0-9\-]+(?:\.[a-z0-9\-]+)+)$")


class NormalizedEmail(NamedTuple):
    email: str
    domain: str
    is_public: bool


def normalize_email(raw, public_domains=None):
    s = str(raw or '').strip().lower()
    m = re.search(r'<([^<>]+)>', s)  # "Nama <a@b.com>"
    if m:
        s = m.group(1).strip()
    mt = _EMAIL_RE.match(s)
    if not mt:
        return NormalizedEmail('', '', False)
    domain = mt.group(1)
    publics = PUBLIC_EMAIL_DOMAINS if public_domains is None else frozenset(d.strip().lower() for d in public_domains)
    return NormalizedEmail(s, domain, domain in publics)


def parse_public_domains(text):
    """Teks konfigurasi (dipisah koma/baris) → himpunan domain publik = bawaan ∪ tambahan."""
    extra = {d.strip().lower() for d in re.split(r'[,\n;\s]+', text or '') if d.strip()}
    return PUBLIC_EMAIL_DOMAINS | extra


# ---------------------------------------------------------------- NPWP & NIK

def normalize_tax_id(raw):
    """NPWP: 15 digit (lama) atau 16 digit. Bentuk 16 digit berawalan 0 (= 0 + 15 digit lama, badan usaha) disatukan ke 15 digit.
    NPWP 16 digit orang pribadi = NIK (tidak berawalan 0) tetap 16 digit. Mengembalikan '' bila tidak valid."""
    s = str(raw or '').strip().upper()
    s = re.sub(r'^(ID|NPWP)[\s:.\-]*', '', s)
    digits = re.sub(r'\D', '', s)
    if len(digits) == 16 and digits.startswith('0'):
        digits = digits[1:]
    if len(digits) not in (15, 16) or len(set(digits)) == 1:
        return ''
    return digits


def normalize_nik(raw):
    """NIK 16 digit; dua digit awal = kode provinsi (11–96), bukan angka berulang."""
    digits = re.sub(r'\D', '', str(raw or ''))
    if len(digits) != 16 or len(set(digits)) == 1 or not (11 <= int(digits[:2]) <= 96):
        return ''
    return digits


def normalize_nitku(raw):
    """NITKU = NPWP 16 digit + 6 digit identitas cabang (22 digit)."""
    digits = re.sub(r'\D', '', str(raw or ''))
    return digits if len(digits) == 22 else ''


# ------------------------------------------------------------------- alamat

_ADDR_MAP = {
    'jalan': 'jl', 'jln': 'jl', 'jl': 'jl', 'gang': 'gg', 'gg': 'gg', 'gank': 'gg', 'nomor': 'no', 'nmr': 'no', 'no': 'no',
    'kavling': 'kav', 'kaveling': 'kav', 'kav': 'kav', 'blok': 'blk', 'blk': 'blk', 'komplek': 'kompl', 'kompleks': 'kompl',
    'komp': 'kompl', 'perumahan': 'perum', 'perum': 'perum', 'kelurahan': 'kel', 'kel': 'kel', 'kecamatan': 'kec', 'kec': 'kec',
    'raya': 'raya', 'lantai': 'lt', 'lt': 'lt', 'gedung': 'gd', 'gd': 'gd', 'utara': 'utara', 'selatan': 'selatan',
}


def normalize_street(street, street2=''):
    text = _plain(f'{street or ""} {street2 or ""}')
    # "rt 03 / rw 05", "rt.03/05", "rt03 rw05" → "rt3 rw5"
    text = re.sub(r'\brt\s*0*(\d+)\s*/\s*(?:rw\s*)?0*(\d+)\b', r'rt\1 rw\2', text)
    text = re.sub(r'\b(rt|rw)\s*0*(\d+)\b', r'\1\2', text)
    out = []
    for tok in text.split():
        tok = _ADDR_MAP.get(tok, tok)
        if re.fullmatch(r'no\d+[a-z]?', tok):  # "no5" → "no 5"
            out += ['no', tok[2:]]
        elif re.fullmatch(r'(jl|gg|blk|kav)\d+[a-z]?', tok):
            m = re.match(r'(jl|gg|blk|kav)(\d.*)', tok)
            out += [m.group(1), m.group(2)]
        else:
            out.append(tok)
    # hilangkan nol di depan angka murni ("no 05" → "no 5") dan duplikat penanda bersebelahan ("no no")
    clean = []
    for tok in out:
        if tok.isdigit():
            tok = str(int(tok))
        if clean and clean[-1] == tok and tok in ('no', 'jl', 'gg'):
            continue
        clean.append(tok)
    return ' '.join(clean)


def normalize_zip(raw):
    d = re.sub(r'\D', '', str(raw or ''))
    return d if len(d) == 5 else ''


def normalize_address_fingerprint(street, street2='', zip_code='', city=''):
    """Kunci pencocokan persis alamat. Kosong bila jalan tidak punya satu pun angka (terlalu umum)."""
    s = normalize_street(street, street2)
    if not s or not re.search(r'\d', s):
        return ''
    z = normalize_zip(zip_code)
    key = s + '|' + z
    if not z:
        key += '|' + _plain(city)
    return key


# ------------------------------------------------------ petunjuk hierarki

ENTITY_TYPES = [
    ('pt', 'PT'), ('tbk', 'Tbk'), ('cv', 'CV'), ('ud', 'UD'), ('pd', 'PD'), ('tb', 'TB'), ('firma', 'Firma'), ('yayasan', 'Yayasan'),
    ('koperasi', 'Koperasi'), ('ltd', 'Ltd'), ('inc', 'Inc'), ('corp', 'Corp'), ('llc', 'LLC'), ('pte', 'Pte'),
    ('sdn_bhd', 'Sdn Bhd'), ('gmbh', 'GmbH'),
]
_BRANCH_WORDS = r'(?:cabang|branch|gudang|warehouse|pabrik|plant|kantor|office|depo|outlet|workshop|toko|showroom|site|proyek|project)'


class HierarchyHint(NamedTuple):
    base: str   # nama induk yang disarankan (belum dinormalisasi)
    kind: str   # 'branch' (cabang/lokasi di bawah perusahaan) | 'contact' (PIC di bawah perusahaan)


def parse_hierarchy_hint(name):
    """Mengenali pola "PT X - Gudang", "PT X Cabang Surabaya", "Budi (PT X)". Mengembalikan HierarchyHint atau None."""
    s = str(name or '').strip()
    if not s:
        return None
    m = re.match(r'^(?P<person>[^()]+?)\s*\((?P<org>[^()]{2,})\)\s*$', s)
    if m and m.group('person').strip():
        return HierarchyHint(m.group('org').strip(), 'contact')
    m = re.match(r'^(?P<base>.+?)\s+[-–—/]\s+(?P<rest>.+)$', s)
    if m and len(_plain(m.group('base'))) >= 3:
        return HierarchyHint(m.group('base').strip(), 'branch')
    m = re.match(r'^(?P<base>.+?)\s+' + _BRANCH_WORDS + r'\b.*$', s, re.I)
    if m and len(_plain(m.group('base'))) >= 3:
        return HierarchyHint(m.group('base').strip(), 'branch')
    return None
