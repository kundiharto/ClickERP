"""Mencocokkan permintaan dengan proyek yang terdaftar. Hanya hitungan dari teks; tidak menulis apa pun dan selalu bisa dijelaskan."""
import re

from odoo.addons.clickerp_smartfill.lib.identifiers import compact, strip_accents

COMMON = {'dan', 'untuk', 'dengan', 'dari', 'yang', 'atau', 'di', 'ke', 'pada', 'paket', 'proyek', 'pengadaan', 'tender', 'lelang', 'pekerjaan', 'kegiatan', 'belanja', 'modal', 'tahun', 'anggaran', 'pt', 'cv',
          'kota', 'kabupaten', 'provinsi', 'dinas', 'alat', 'barang', 'unit', 'set', 'lot', 'tahap', 'kebutuhan', 'permintaan', 'produk'}
REGION = {'kota', 'kabupaten', 'kab', 'provinsi', 'prov', 'administrasi', 'adm'}
YEAR = re.compile(r'\b(20[2-4]\d)\b')
LOT = re.compile(r'\b(lot|paket|tahap)\s*([0-9]{1,3}|[ivx]{1,5})\b', re.I)
EXACT, HIGH, POSSIBLE = 'exact', 'high', 'possible'
SURE_DIGITS = 8     # nomor yang hanya angka dan lebih pendek dari ini mudah tertukar dengan telepon atau tanggal


def number_key(text):
    """Nomor pengadaan tanpa tanda baca. Terlalu pendek berarti bukan nomor."""
    key = compact(text or '').lower()
    return key if len(key) >= 5 and any(c.isdigit() for c in key) else ''


def plain(text):
    return strip_accents(str(text or '')).casefold()


def tokens(text):
    return {w for w in re.findall(r'[a-z0-9]{3,}', plain(text)) if w not in COMMON and not YEAR.fullmatch(w)}


def overlap(small, big):
    return len(small & big) / len(small) if small else 0.0


def place(text):
    """"Kota Cirebon" dan "Cirebon" adalah tempat yang sama."""
    return {w for w in re.findall(r'[a-z]{3,}', plain(text)) if w not in REGION}


def lots(text):
    found = {}
    for kind, number in LOT.findall(plain(text)):
        found.setdefault(kind, set()).add(number)
    return found


def prepare(project):
    """Bagian yang sama untuk semua permintaan cukup dihitung sekali per proyek."""
    city = place(project['city'])
    number = project['number'] if project['number'] and (not project['number'].isdigit() or len(project['number']) >= SURE_DIGITS) else ''
    pattern = re.compile(r'(?<![a-z0-9])' + r'[\s./\\_:-]{0,3}'.join(map(re.escape, number)) + r'(?![a-z0-9])') if number else None
    return {**project, 'pattern': pattern, 'place': city, 'names_': [named for named in (tokens(name) - city for name in project['names']) if len(named) >= 2], 'need_': tokens(project['need']),
            'user_': tokens(project['end_user']), 'lots_': lots(project['name'])}


def score(project, ask):
    """→ (tingkat | None, [alasan]). `project` hasil prepare(); `ask` dict biasa.

    ask['city'], ask['year'], dan ask['end_user'] adalah isian yang pasti, jadi perbedaannya menggugurkan. ask['place'] teks bebas, jadi perbedaannya hanya menurunkan tingkatnya."""
    said, reasons, points = plain(ask['text']), [], 0
    if project['number'] and project['number'] == ask['number'] or project['pattern'] and project['pattern'].search(said):
        return EXACT, ['nomor pengadaan sama']
    city, asked_city = project['place'], place(ask.get('city'))
    if city and asked_city and not city & asked_city or project['year'] and ask.get('year') and project['year'] != ask['year']:
        return None, []
    asked_user = tokens(ask.get('end_user'))
    if asked_user and project['user_'] and max(overlap(asked_user, project['user_']), overlap(project['user_'], asked_user)) < 0.5:
        return None, []         # dua instansi yang jelas berbeda
    theirs = lots(ask['text'])
    if any(kind in theirs and not numbers & theirs[kind] for kind, numbers in project['lots_'].items()):
        return None, []
    words = tokens(said)
    # Pelanggan yang memang pihak proyek ini tidak dihitung dua kali karena namanya sendiri ikut tertulis.
    party, mentioned = bool(ask['partner'] and ask['partner'] in project['parties']), project['user_'] and overlap(project['user_'], words) >= 0.75
    if party or mentioned:
        points += 3
        reasons.append('pelanggannya terdaftar sebagai pihak proyek ini' if party else 'pengguna akhirnya disebut')
    need = project['need_'] and (overlap(project['need_'], words) >= 0.5 or overlap(tokens(ask['need']), project['need_']) >= 0.5)
    if need:
        points += 2
        reasons.append('kebutuhannya serupa')
    named = any(overlap(name, words) >= 0.7 for name in project['names_'])
    if named:
        points += 2
        reasons.append('nama proyeknya disebut')
    if city and city <= place(said):
        points += 1
        reasons.append('kotanya sama')
    said_years = {int(y) for y in YEAR.findall(said)}
    if project['year'] and project['year'] in said_years:
        points += 1
        reasons.append('tahunnya sama')
    if not (need or named and not party or mentioned and not party):
        return None, []         # pelanggan yang sama membeli hal lain bukan alasan untuk bertanya
    level = HIGH if points >= 5 else POSSIBLE if points >= 3 else None
    elsewhere = city and place(ask.get('place')) and not city & place(ask['place'])
    if level and (elsewhere or project['year'] and said_years and project['year'] not in said_years):
        level = POSSIBLE if level == HIGH else None
    return level, reasons
