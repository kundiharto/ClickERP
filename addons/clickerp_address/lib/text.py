"""Normalisasi teks wilayah (murni Python, tanpa dependensi Odoo)."""
import re
import unicodedata

# awalan administratif Indonesia yang dibuang agar "Kota Bandung" cocok dengan "bandung"
_ID_PREFIX = re.compile(
    r'^(daerah khusus ibukota|daerah istimewa|daerah khusus|dki|di|provinsi|prov|kota administrasi|'
    r'kabupaten administrasi|kota|kabupaten|kab|kecamatan|kec|kelurahan|kel|desa)\s+')


def strip_accents(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text or '') if not unicodedata.combining(c))


def normalize(text, country_code=None):
    """huruf kecil, tanpa aksen/tanda baca, spasi tunggal; untuk ID buang awalan kota/kab/prov."""
    t = strip_accents(text or '').lower()
    t = re.sub(r'[^a-z0-9]+', ' ', t).strip()
    t = re.sub(r'\badm\b', 'administrasi', t)
    if (country_code or '').upper() == 'ID':
        for _i in range(3):
            n = _ID_PREFIX.sub('', t)
            if n == t or not n:
                break
            t = n
    return t


def zip_digits(text):
    return re.sub(r'\s+', ' ', (text or '').strip()).upper()


def pretty_id_name(name):
    """'KOTA ADM. JAKARTA SELATAN' → 'Kota Jakarta Selatan'; 'KAB. BANYUMAS' → 'Kabupaten Banyumas'."""
    t = re.sub(r'\s+', ' ', (name or '').strip())
    if t != t.upper():  # sudah berhuruf campuran (mis. 'Kabupaten Aceh Selatan'): jangan diubah selain singkatan
        t = re.sub(r'\bAdm\b\.?\s*', '', t)
        return re.sub(r'^Kab\.?\s+', 'Kabupaten ', t)
    t = re.sub(r'\bADM\b\.?\s*', '', t, flags=re.I)
    t = re.sub(r'^KAB\.?\s+', 'KABUPATEN ', t, flags=re.I)
    words = t.lower().title().split(' ')
    small = {'Dan', 'Di', 'Ke', 'Of'}
    return ' '.join(w if i == 0 or w not in small else w.lower() for i, w in enumerate(words)).replace("'S", "'s")
