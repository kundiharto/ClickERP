"""Membandingkan isi permintaan: judul lead atau baris kebutuhan Inquiry. Fungsi murni tanpa database."""
from odoo.addons.clickerp_smartfill.lib.identifiers import plain_text

# Kata yang ada di hampir semua permintaan, jadi tidak menunjukkan barangnya
COMMON = set('ada barang beli butuh buah cv dan dari harga inquiry kebutuhan kepada lead lot minta mohon order pcs pembelian peluang penawaran '
             'pengadaan permintaan pesan produk pt rfq set tbk unit untuk yang'.split())
ENOUGH = 0.75


def words(text, ignore=()):
    return set(plain_text(text).split()) - COMMON - set(ignore)


def same_need(left, right):
    """`left`/`right`: hasil `words`. Ukuran atau tipe yang berbeda (100 kVA dan 250 kVA) berarti kebutuhan yang berbeda."""
    if not left or not right:
        return False
    numbers = [{w for w in side if any(c.isdigit() for c in w)} for side in (left, right)]
    if numbers[0] - numbers[1] and numbers[1] - numbers[0]:
        return False
    common = left & right
    return any(w.isalpha() for w in common) and len(common) / min(len(left), len(right)) >= ENOUGH
