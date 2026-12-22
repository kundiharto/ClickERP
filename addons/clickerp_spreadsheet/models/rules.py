"""Bantuan spreadsheet tanpa AI: templat terdekat, rumus sederhana, dan arti fungsi. Yang tidak dikenali tidak ditebak."""
import re

STOP = {'buat', 'buatkan', 'dengan', 'untuk', 'yang', 'dari', 'data', 'sheet', 'lembar', 'per', 'dan', 'hidup', 'isi', 'manual', 'tolong', 'baru', 'sederhana', 'kosong'}
RANGE = r'([A-Za-z]{1,2}\d+:[A-Za-z]{1,2}\d+)'
FORMULAS = (        # (kata kunci, fungsi, penjelasan)
    (r'rata|average|mean', 'AVERAGE', 'Rata-rata nilai'),
    (r'terbesar|tertinggi|maks|max', 'MAX', 'Nilai terbesar'),
    (r'terkecil|terendah|minimum|\bmin\b', 'MIN', 'Nilai terkecil'),
    (r'banyak(?:nya)?\s+(?:sel|baris|isi|data)|hitung\s+(?:baris|isi|sel|data)|berapa\s+(?:baris|banyak)', 'COUNTA', 'Banyaknya sel yang terisi'),
    (r'jumlah|total|sum', 'SUM', 'Jumlah nilai'),
)
FUNCTIONS = {
    'SUM': 'menjumlahkan nilai', 'AVERAGE': 'menghitung rata-rata', 'MAX': 'mengambil nilai terbesar', 'MIN': 'mengambil nilai terkecil',
    'COUNT': 'menghitung banyaknya angka', 'COUNTA': 'menghitung banyaknya sel terisi', 'IF': 'memilih hasil berdasarkan syarat',
    'IFERROR': 'memberi hasil pengganti bila terjadi galat', 'AND': 'benar bila semua syarat benar', 'OR': 'benar bila salah satu syarat benar',
    'NOT': 'membalik benar/salah', 'ROUND': 'membulatkan angka', 'ROUNDUP': 'membulatkan ke atas', 'ROUNDDOWN': 'membulatkan ke bawah',
    'SUMIF': 'menjumlahkan yang memenuhi satu syarat', 'SUMIFS': 'menjumlahkan yang memenuhi beberapa syarat',
    'COUNTIF': 'menghitung sel yang memenuhi satu syarat', 'COUNTIFS': 'menghitung sel yang memenuhi beberapa syarat',
    'VLOOKUP': 'mencari nilai di kolom pertama tabel lalu mengambil kolom lain', 'INDEX': 'mengambil isi pada baris/kolom tertentu',
    'MATCH': 'mencari posisi sebuah nilai', 'TODAY': 'tanggal hari ini', 'DATE': 'menyusun tanggal', 'YEAR': 'mengambil tahun', 'MONTH': 'mengambil bulan',
    'CONCATENATE': 'menggabungkan teks', 'LEFT': 'mengambil karakter dari kiri', 'RIGHT': 'mengambil karakter dari kanan', 'ABS': 'nilai tanpa tanda minus',
}


def words(text):
    return {w for w in re.findall(r'\w+', (text or '').lower()) if len(w) > 2 and w not in STOP}


def best_match(prompt, options):
    """Kunci dari `options` {kunci: (judul, penjelasan)} yang paling cocok; kata pada judul berbobot 2. Seri atau nihil → None."""
    have = words(prompt)
    scores = {}
    for key, (title, desc) in options.items():
        scores[key] = 2 * len(words(title) & have) + len((words(desc) - words(title)) & have)
    best = max(scores.values(), default=0)
    top = [k for k, v in scores.items() if v == best]
    return top[0] if best >= 2 and len(top) == 1 else None


def formula(prompt):
    """{'formula', 'explanation'} atau None."""
    m = re.search(r'(\d+(?:[.,]\d+)?)\s*%\s*(?:dari|x|kali)?\s*([A-Za-z]{1,2}\d+)\b', prompt or '')
    if m:
        rate = '%.6f' % (float(m.group(1).replace(',', '.')) / 100)
        return {'formula': '=%s*%s' % (m.group(2).upper(), rate.rstrip('0').rstrip('.')), 'explanation': '%s%% dari sel %s.' % (m.group(1), m.group(2).upper())}
    target = re.search(RANGE, prompt or '')
    column = re.search(r'\bkolom\s+([A-Za-z]{1,2})\b', prompt or '', re.I)
    where = target.group(1).upper() if target else '%s:%s' % ((column.group(1).upper(),) * 2) if column else None
    if where:
        for pattern, func, label in FORMULAS:
            if re.search(pattern, prompt, re.I):
                return {'formula': '=%s(%s)' % (func, where), 'explanation': '%s pada %s.' % (label, where)}
    return None


def explain(text):
    """Arti tiap fungsi yang dikenal di dalam rumus, atau None."""
    names = list(dict.fromkeys(re.findall(r'([A-Z][A-Z0-9.]+)\s*\(', (text or '').upper())))
    known = ['%s: %s.' % (n, FUNCTIONS[n]) for n in names if n in FUNCTIONS]
    unknown = [n for n in names if n not in FUNCTIONS]
    if not known:
        return None
    return '\n'.join(known + (['Belum ada penjelasan untuk: %s.' % ', '.join(unknown)] if unknown else []))
