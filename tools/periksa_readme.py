#!/usr/bin/env python3
"""Periksa README dan CHANGELOG: semua modul tercatat dan masuk peta tutorial, jumlahnya benar, tautan lokal hidup, jam tiap pembaruan tertulis benar, dan gambarnya ada.

Cara menambah pembaruan dan gambar: docs/MERAWAT_README.md"""
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
BULAN = ("Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember")
WAKTU = re.compile(rf"(\d{{1,2}}) ({'|'.join(BULAN)}) (\d{{4}}), (\d{{2}})\.(\d{{2}}) WIB")
MAKS_BARIS, MAKS_KB = 10, 300
TANPA_JAM = "Perhatikan saat memperbarui"  # catatan pemasangan, bukan pembaruan


def baca_waktu(teks):
    cocok = WAKTU.fullmatch(teks)
    if not cocok:
        return None
    hari, bulan, tahun, jam, menit = cocok.groups()
    try:
        return datetime(int(tahun), BULAN.index(bulan) + 1, int(hari), int(jam), int(menit))
    except ValueError:
        return None


def periksa_riwayat(riwayat, sekarang):
    """Jam tiap butir CHANGELOG. Mengembalikan daftar galat dan semua waktu yang tercatat."""
    galat, tercatat, hari_sebelumnya = [], set(), None
    for blok in re.split(r"^## ", riwayat, flags=re.M)[1:]:
        tanggal, *baris = blok.splitlines()
        hari = baca_waktu(f"{tanggal}, 00.00 WIB")
        if not hari:
            galat.append(f"CHANGELOG: judul tanggal salah {tanggal!r}")
            continue
        if hari_sebelumnya and hari >= hari_sebelumnya:
            galat.append(f"CHANGELOG: urutan tanggal salah, yang terbaru di atas: {tanggal}")
        hari_sebelumnya, kelompok, sebelumnya = hari, "", None
        for b in baris:
            if judul := re.fullmatch(r"\*\*(.+)\*\*", b):
                kelompok, sebelumnya = judul[1], None
            if not b.startswith("- ") or kelompok == TANPA_JAM:
                continue
            jam = re.match(r"- `(\d{2}\.\d{2}) WIB` · ", b)
            waktu = jam and baca_waktu(f"{tanggal}, {jam[1]} WIB")
            if not waktu:
                galat.append(f"CHANGELOG {tanggal}: jam belum ada atau salah tulis. Contoh: - `14.45 WIB` · **Judul.** Didapat: {b[:70]}")
                continue
            if waktu > sekarang:
                galat.append(f"CHANGELOG {tanggal}: belum terjadi: {b[:70]}")
            if sebelumnya and waktu > sebelumnya:
                galat.append(f"CHANGELOG {tanggal}: urutan jam salah, yang terbaru di atas: {b[:70]}")
            sebelumnya = waktu
            tercatat.add(waktu)
    return galat, tercatat


def periksa_pembaruan(readme, riwayat, sekarang):
    """Tabel Pembaruan Terbaru. `sekarang` dalam WIB, tanpa zona waktu."""
    bagian = re.search(r"^## Pembaruan Terbaru\n(.*?)(?=^## |\Z)", readme, re.M | re.S)
    if not bagian:
        return ["Bagian Pembaruan Terbaru tidak ada di README"]
    baris = [b.split("|")[1].strip() for b in bagian[1].splitlines() if b.startswith("|")][2:]  # tanpa kepala tabel
    if not baris:
        return ["Tabel Pembaruan Terbaru kosong"]
    tercatat = periksa_riwayat(riwayat, sekarang)[1]
    galat, sebelumnya = [], None
    if len(baris) > MAKS_BARIS:
        galat.append(f"Pembaruan Terbaru berisi {len(baris)} baris, paling banyak {MAKS_BARIS}")
    for teks in baris:
        waktu = baca_waktu(teks)
        if not waktu:
            galat.append(f"Tulisan waktu salah: {teks!r}. Contoh: 27 Desember 2026, 14.45 WIB")
            continue
        if waktu > sekarang:
            galat.append(f"Pembaruan belum terjadi: {teks}")
        if sebelumnya and waktu > sebelumnya:
            galat.append(f"Urutan salah, yang terbaru di atas: {teks}")
        if waktu not in tercatat:
            galat.append(f"Tidak ada butir CHANGELOG pada waktu ini: {teks}")
        sebelumnya = waktu
    return galat


def ada_persis(akar, jalur):
    """GitHub membedakan huruf besar dan kecil; macOS tidak."""
    letak = akar
    for nama in Path(jalur).parts:
        if nama != ".." and (not letak.is_dir() or nama not in {p.name for p in letak.iterdir()}):
            return False
        letak = letak / nama
    return letak.is_file()


def periksa_gambar(akar, readme):
    tanda = re.findall(r"<img\b[^>]*>", readme)
    dipakai = set(re.findall(r'<img\b[^>]*?\bsrc="([^"]+)"', readme)) | set(re.findall(r'\bsrcset="([^"\s]+)', readme)) | set(re.findall(r"!\[[^\]]*\]\(([^)\s]+)", readme))
    galat = [f"Gambar tanpa teks pengganti (alt): {t[:90]}" for t in tanda if not re.search(r'\balt="[^"]+"', t)]
    lokal = {g for g in dipakai if not re.match(r"[a-z]+:", g)}
    for g in sorted(lokal):
        if not ada_persis(akar, g):
            galat.append(f"README: gambar tidak ada {g}")
        elif (akar / g).stat().st_size > MAKS_KB * 1024:
            galat.append(f"README: gambar lebih dari {MAKS_KB} KB {g}")
    folder = akar / "docs/assets/layar"
    galat += [f"Gambar tidak dipakai README: {p.relative_to(akar)}" for p in sorted(folder.glob("*")) if p.relative_to(akar).as_posix() not in lokal]
    return galat


def jangkar(teks):
    hasil = set()
    for baris in re.findall(r"^#+ (.+)$", teks, re.M):
        bersih = re.sub(r"[^\w\- ]", "", re.sub(r"[`*]", "", baris).strip().lower())
        hasil.add(bersih.replace(" ", "-"))
    return hasil


def periksa_peta(modul, peta):
    dipetakan = set(re.findall(r"\bclickerp_\w+", re.sub(r"^\s*//.*$", "", peta, flags=re.M)))
    return [f"Modul belum ada di tutorial/src/data/cakupan.mjs: {m}" for m in sorted(modul - dipetakan)]


def main():
    readme = (AKAR / "README.md").read_text(encoding="utf-8")
    galat = []

    modul = {p.parent.name for p in AKAR.glob("addons/*/__manifest__.py")}
    tercatat = re.findall(r"<code>(clickerp_\w+)</code>", readme)
    galat += [f"Modul belum ada di README: {m}" for m in sorted(modul - set(tercatat))]
    galat += [f"Modul di README tidak ada di addons: {m}" for m in sorted(set(tercatat) - modul)]
    galat += [f"Modul tercatat dua kali: {m}" for m in sorted(set(tercatat)) if tercatat.count(m) > 1]

    # Tanpa ini penerbitan situs tutorial di GitHub gagal, dan commit-nya bertanda silang merah.
    galat += periksa_peta(modul, (AKAR / "tutorial/src/data/cakupan.mjs").read_text(encoding="utf-8"))

    for pola, tempat in ((r"badge/Modul-(\d+)-", "lencana"), (r"^(\d+) modul dalam", "bagian Aplikasi")):
        cocok = re.search(pola, readme, re.M)
        if not cocok or int(cocok[1]) != len(modul):
            galat.append(f"Jumlah modul di {tempat} seharusnya {len(modul)}")

    for judul, jumlah, isi in re.findall(r"<summary><b>(.*?)</b> · (\d+) modul</summary>(.*?)</details>", readme, re.S):
        nyata = isi.count("<code>clickerp_")
        if nyata != int(jumlah):
            galat.append(f"Kelompok {judul}: tertulis {jumlah}, tabelnya {nyata}")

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

    riwayat = (AKAR / "CHANGELOG.md").read_text(encoding="utf-8")
    sekarang = datetime.now(timezone(timedelta(hours=7))).replace(tzinfo=None)
    galat += periksa_riwayat(riwayat, sekarang)[0]
    galat += periksa_pembaruan(readme, riwayat, sekarang)
    galat += periksa_gambar(AKAR, readme)

    print("\n".join(galat) if galat else f"Beres: {len(modul)} modul tercatat, tautan lokal hidup, jam pembaruan benar, dan semua gambar ada.")
    return bool(galat)


if __name__ == "__main__":
    sys.exit(main())
