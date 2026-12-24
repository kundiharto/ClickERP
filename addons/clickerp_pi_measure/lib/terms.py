"""Istilah dan sinonim ID–EN: normalisasi dan kemiripan. Fungsi murni."""
import re

from odoo.addons.clickerp_smartfill.lib.identifiers import plain_text


def split_terms(text):
    return [t.strip() for t in re.split(r'[\n;]+', text or '') if t.strip()]


def normalized(values):
    """Istilah ternormalisasi tanpa pengulangan, urutannya dipertahankan."""
    return list(dict.fromkeys(filter(None, (plain_text(v) for v in values))))


def search_key(values):
    """'|pressure gauge|manometer|' supaya satu istilah utuh bisa dicari persis dengan LIKE '%|istilah|%'."""
    terms = normalized(values)
    return '|%s|' % '|'.join(terms) if terms else False


def _grams(word_text):
    grams = set()
    for word in word_text.split():
        padded = f'  {word} '
        grams.update(padded[i:i + 3] for i in range(len(padded) - 2))
    return grams


def similarity(a, b):
    """0–1, tidak bergantung urutan kata (cara yang sama dengan pg_trgm)."""
    left, right = _grams(plain_text(a)), _grams(plain_text(b))
    return len(left & right) / len(left | right) if left and right else 0.0


def best_similarity(terms, others):
    return max((similarity(a, b) for a in terms for b in others), default=0.0)
