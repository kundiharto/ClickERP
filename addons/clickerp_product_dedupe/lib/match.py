"""Pencocokan produk dan kategori tanpa database: masuk daftar dict, keluar pasangan yang diduga sama beserta alasannya."""
import re
import unicodedata
from collections import defaultdict
from difflib import SequenceMatcher

from odoo.addons.clickerp_smartfill.lib.identifiers import compact

MAX_BLOCK = 200      # kelompok sebesar ini tidak dibandingkan satu per satu: namanya terlalu umum
TYPO_RATIO = 0.8     # kemiripan minimal satu kata; "dalam"/"luar" jauh di bawahnya
TYPO_MIN_WORD = 5    # kata pendek biasanya kode atau ukuran (CO, NO, XL), jadi harus sama persis


def words(name):
    text = unicodedata.normalize('NFKD', str(name or '')).encode('ascii', 'ignore').decode().lower()
    return re.findall(r'[a-z0-9]+', text)


def numbers(name):
    """Deret angka dalam nama, sesuai urutannya. Ukuran dan tipe yang berbeda berarti barang yang berbeda."""
    return tuple(re.findall(r'\d+', ' '.join(words(name))))


def same_name(a, b):
    wa, wb = words(a), words(b)
    if not wa or not wb or numbers(a) != numbers(b):
        return False
    return ''.join(wa) == ''.join(wb) or sorted(wa) == sorted(wb)


def typo_name(a, b):
    """Kata-katanya sama kecuali salah ketik di kata yang cukup panjang."""
    wa, wb = sorted(words(a)), sorted(words(b))
    if len(wa) != len(wb) or numbers(a) != numbers(b):
        return False
    left, right = list(wa), list(wb)
    for word in wa:
        if word in right:
            left.remove(word)
            right.remove(word)
    if not left or len(left) > 2:
        return False
    for word in left:
        best = max(right, key=lambda other: SequenceMatcher(None, word, other).ratio())
        if min(len(word), len(best)) < TYPO_MIN_WORD or SequenceMatcher(None, word, best).ratio() < TYPO_RATIO:
            return False
        right.remove(best)
    return True


def _differ(a, b, key):
    left, right = compact(a.get(key)), compact(b.get(key))
    return bool(left and right and left != right)


def _pairs(rows, key):
    """Semua anggota kelompok dibandingkan dengan anggota tertuanya."""
    groups = defaultdict(list)
    for row in rows:
        value = key(row)
        if value:
            groups[value].append(row)
    for members in groups.values():
        members.sort(key=lambda r: r['id'])
        for other in members[1:]:
            yield members[0], other


def _similar(rows, found, allowed):
    blocks = defaultdict(list)
    for row in rows:
        tokens = words(row['name'])
        if tokens:
            blocks[numbers(row['name']), ''.join(sorted(t[0] for t in tokens))].append(row)
            joined = ''.join(tokens)
            blocks['sama', joined].append(row)
    for members in blocks.values():
        if not 2 <= len(members) <= MAX_BLOCK:
            continue
        members.sort(key=lambda r: r['id'])
        for i, a in enumerate(members):
            for b in members[i + 1:]:
                pair = (a['id'], b['id'])
                if pair in found or not allowed(a, b):
                    continue
                if same_name(a['name'], b['name']):
                    found[pair] = [('name', '')]
                elif typo_name(a['name'], b['name']):
                    found[pair] = [('typo', '')]


def product_pairs(rows):
    """rows: id, name, code, part, brand, model, distinct (ada alasan bukan produk ganda), company → {(a, b): [(alasan, nilai)]}, a < b."""
    found = {}

    def comparable(a, b):
        return not (a.get('distinct') or b.get('distinct')) and not (a.get('company') and b.get('company') and a['company'] != b['company'])

    def hit(a, b, reason, value):
        if comparable(a, b):
            found.setdefault((a['id'], b['id']), []).append((reason, value))

    for a, b in _pairs(rows, lambda r: len(compact(r.get('part'))) >= 4 and compact(r.get('part'))):
        if not _differ(a, b, 'brand'):
            hit(a, b, 'part', b['part'])
    for a, b in _pairs(rows, lambda r: compact(r.get('brand')) and compact(r.get('model')) and (compact(r['brand']), compact(r['model']))):
        if not _differ(a, b, 'part'):
            hit(a, b, 'model', f"{b['brand']} {b['model']}")
    for a, b in _pairs(rows, lambda r: (r.get('code') or '').strip().lower()):
        hit(a, b, 'code', b['code'])
    _similar(rows, found, lambda a, b: comparable(a, b) and not any(_differ(a, b, key) for key in ('part', 'brand', 'model')))
    return found


def category_pairs(rows):
    """rows: id, name, parent, company. Nama yang sama di bawah dua induk berbeda dianggap wajar."""
    found = {}
    _similar(rows, found, lambda a, b: not (a.get('company') and b.get('company') and a['company'] != b['company'])
             and (a['parent'] == b['parent'] or not a['parent'] or not b['parent']) and a['id'] != b['parent'] and b['id'] != a['parent'])
    return found
