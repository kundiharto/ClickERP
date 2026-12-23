#!/usr/bin/env python3
"""Periksa README dan CHANGELOG: semua modul tercatat, jumlahnya benar, tautan lokal hidup."""
import re
import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
readme = (AKAR / "README.md").read_text(encoding="utf-8")
galat = []

modul = {p.parent.name for p in AKAR.glob("addons/*/__manifest__.py")}
tercatat = re.findall(r"<code>(clickerp_\w+)</code>", readme)
galat += [f"Modul belum ada di README: {m}" for m in sorted(modul - set(tercatat))]
galat += [f"Modul di README tidak ada di addons: {m}" for m in sorted(set(tercatat) - modul)]
galat += [f"Modul tercatat dua kali: {m}" for m in sorted(set(tercatat)) if tercatat.count(m) > 1]

for pola, tempat in ((r"badge/Modul-(\d+)-", "lencana"), (r"^(\d+) modul dalam", "bagian Aplikasi")):
    cocok = re.search(pola, readme, re.M)
    if not cocok or int(cocok[1]) != len(modul):
        galat.append(f"Jumlah modul di {tempat} seharusnya {len(modul)}")

for judul, jumlah, isi in re.findall(r"<summary><b>(.*?)</b> · (\d+) modul</summary>(.*?)</details>", readme, re.S):
    nyata = isi.count("<code>clickerp_")
    if nyata != int(jumlah):
        galat.append(f"Kelompok {judul}: tertulis {jumlah}, tabelnya {nyata}")


def jangkar(teks):
    hasil = set()
    for baris in re.findall(r"^#+ (.+)$", teks, re.M):
        bersih = re.sub(r"[^\w\- ]", "", re.sub(r"[`*]", "", baris).strip().lower())
        hasil.add(bersih.replace(" ", "-"))
    return hasil


for nama in ("README.md", "CHANGELOG.md", "docs/README.md"):
    berkas = AKAR / nama
    teks = berkas.read_text(encoding="utf-8")
    for tautan in re.findall(r'\]\(([^)\s]+)\)|(?:href|src)="([^"]+)"', teks):
        tujuan = tautan[0] or tautan[1]
        if re.match(r"[a-z]+:", tujuan):
            continue
        jalur, _, bagian = tujuan.partition("#")
        sasaran = (berkas.parent / jalur).resolve() if jalur else berkas
        if not sasaran.exists():
            galat.append(f"{nama}: tautan mati {tujuan}")
        elif bagian and sasaran.suffix == ".md" and bagian not in jangkar(sasaran.read_text(encoding="utf-8")):
            galat.append(f"{nama}: bagian tidak ditemukan {tujuan}")

print("\n".join(galat) if galat else f"Beres: {len(modul)} modul tercatat dan semua tautan lokal hidup.")
sys.exit(bool(galat))
