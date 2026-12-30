"""Mengenali jalur menu di dalam kalimat. Tanpa Odoo, supaya scripts/check_actionable_guidance.py memakai aturan yang sama."""
import re

SEPARATOR = '▸'
SPACES = re.compile(r'\s+')


def clean(text):
    return SPACES.sub(' ', str(text or '')).replace(' ‣ ', f' {SEPARATOR} ').replace(' › ', f' {SEPARATOR} ')


def _boundary(text, index):
    """Batas kata: "Jurnal" tidak cocok pada "Jurnalis"."""
    return not (0 <= index < len(text)) or not text[index].isalnum()


def _spots(text, entries, whole):
    found = []
    for entry in entries:
        path = entry[0]
        for start in range(1 if whole else len(path) - 1):
            needle = f' {SEPARATOR} '.join(path[start:])
            index = text.find(needle)
            if index >= 0 and _boundary(text, index - 1) and _boundary(text, index + len(needle)):
                if not text[:index].rstrip().endswith(SEPARATOR):       # bagian belakang dari jalur lain
                    found.append((index, index + len(needle), entry))
                break
    return found


def find_paths(text, menus, settings=()):
    """[[entri, …]] untuk tiap jalur yang tertulis di `text`, menurut urutannya. Lebih dari satu entri di satu tempat berarti meragukan.

    Entri: (jalur, …). Jalur menu boleh dimulai dari tengah, mis. "Konfigurasi ▸ Jurnal"; jalur Pengaturan harus lengkap, dan menu didahulukan."""
    text = clean(text)
    if f' {SEPARATOR} ' not in text:
        return []
    found = [(*spot, 0) for spot in _spots(text, menus, False)] + [(*spot, 1) for spot in _spots(text, settings, True)]
    out = {}
    for start, end, entry, rank in found:
        # di tempat yang sama, yang terpanjang yang dimaksud
        if not any(s <= start and e >= end and ((s, e) != (start, end) or r < rank) for s, e, _entry, r in found):
            out.setdefault(start, []).append(entry)
    return [out[start] for start in sorted(out)]
