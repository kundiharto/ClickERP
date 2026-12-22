"""Normalisasi nomor pengenal: SATU sumber untuk semua modul ClickERP (telepon, NPWP, NIK, NITKU,
rekening, nomor part, GTIN) dan teks polos untuk pencocokan.

Fungsi murni tanpa ORM; aman untuk nilai kosong. Hasilnya untuk pencocokan, bukan untuk mengubah tampilan.
Modul lain cukup `depends` ke clickerp_smartfill; jangan menulis salinan baru.
"""
import re
import unicodedata

try:  # opsional: bila terpasang, dipakai untuk validasi nomor internasional
    import phonenumbers
except ImportError:  # pragma: no cover - bergantung lingkungan
    phonenumbers = None


def digits(value):
    """Hanya angkanya: '01.234-5' → '012345'."""
    return re.sub(r'\D', '', str(value or ''))


def strip_accents(text):
    text = unicodedata.normalize('NFKD', text or '')
    return ''.join(c for c in text if not unicodedata.combining(c))


def plain_text(text):
    """Huruf kecil, tanpa aksen, tanda baca → spasi (titik di dalam singkatan dibuang dulu), spasi tunggal."""
    text = strip_accents(str(text or '')).lower()
    text = text.replace('&', ' dan ')
    text = re.sub(r"(?<=\w)\.(?=\w)", '', text)  # "s.t." → "st", "p.t" → "pt"
    text = re.sub(r"[^a-z0-9]+", ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


def compact(text):
    """Nomor part, model, dan nomor dokumen: huruf kecil dan angka saja ('6ES7 214-1AG40' → '6es72141ag40')."""
    return re.sub(r'[^a-z0-9]', '', (text or '').lower())


def normalize_account(raw):
    """Nomor rekening/IBAN: huruf besar dan angka saja, sama seperti `sanitized_account_number` Odoo."""
    return re.sub(r'\W+', '', str(raw or '')).upper()


# ------------------------------------------------------------ GTIN (EAN/UPC)

def is_gtin(code):
    """Kode polos dengan panjang GTIN dan digit pemeriksa yang benar."""
    if not code.isdigit() or len(code) not in (8, 12, 13, 14):
        return False
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(code[:-1])))
    return (10 - total % 10) % 10 == int(code[-1])


def gtin_candidates(gtin):
    """Variasi barcode produk yang setara dengan GTIN-14 (EAN-13, UPC-12, EAN-8 dengan nol di depan)."""
    stripped = gtin.lstrip('0')
    cands = {gtin, stripped}
    for width in (8, 12, 13, 14):
        if len(stripped) <= width:
            cands.add(stripped.rjust(width, '0'))
    cands.discard('')
    return cands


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
    if s.startswith('00'):          # awalan internasional: "0062812…" = "+62812…"
        s = '+' + digits(s)[2:]
    if phonenumbers is not None:
        try:
            number = digits(s)
            if _repetitive(number):
                return ''
            if not s.startswith('+') and default_region == 'ID' and number.startswith('62'):
                s = '+' + number  # "6281234567890" → internasional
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


# ------------------------------------------------------------ NPWP, NIK, NITKU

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
