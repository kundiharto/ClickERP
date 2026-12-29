## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales | Mencatat pinjaman, mengingatkan pelanggan, dan menawarkan pembeliannya |
| Staf Gudang | Mengeluarkan unit dan memeriksanya saat kembali |
| Manajer Penjualan | Menyetujui pinjaman yang lebih lama dari batasnya |

**Dipakai saat** pelanggan ingin mencoba alat sebelum membeli. **Hasil akhirnya** unitnya kembali, atau berubah menjadi penjualan.

## 2. Skenario Lapangan

Unit demo dibawa ke pelanggan dengan surat jalan tulisan tangan. Tiga minggu kemudian unit itu dijanjikan ke pelanggan lain, karena di stok masih terlihat ada.

Tidak ada yang ingat siapa yang membawanya, dan pelanggan yang meminjam tidak pernah diingatkan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buat pinjaman untuk satu unit bernomor seri, lalu klik **Siapkan**.
2. Dengan akun Gudang, validasi transfernya.
3. Buka produknya. Unit itu tidak lagi terhitung siap jual.

## 4. Langkah Penyelesaian & Titik Estafet

**Sales**

1. Buka **Pinjaman Demo**, klik **Baru**, lalu pilih pelanggan dan unitnya. Tanggal kembalinya sudah terisi.
2. Klik **Siapkan**.

> **Estafet ke Gudang:** transfernya sudah ada di daftar Gudang. Setelah divalidasi, tanda terimanya bisa dicetak dari pinjaman itu.

3. Simpan tanda terima yang sudah ditandatangani pelanggan. Anda diingatkan sebelum tanggal kembalinya, dan lagi bila sudah lewat.
4. Bila unitnya kembali, klik **Unit Kembali**. Gudang memeriksa lalu memvalidasi transfernya.
5. Bila pelanggannya jadi membeli, klik **Jadi Dibeli**. Penawarannya memakai unit yang sudah ada di pelanggan.

## 5. Aturan & Guardrail di Balik Layar

- **Unitnya tetap milik perusahaan** sampai pesanannya dikonfirmasi dan dikirim.
- **Unit yang dipinjam tidak bisa dijanjikan** ke pelanggan lain, dan tidak bisa dipinjamkan dua kali.
- **Lebih lama dari batasnya hanya oleh Manajer Penjualan,** termasuk memperpanjang sedikit demi sedikit.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Siapkan** ditolak karena unitnya tidak bebas | Sudah dijanjikan atau sedang dipinjam | Pilih unit lain, atau tanyakan ke Gudang |
| Tanggal kembali ditolak | Melewati batas lama pinjam | Minta Manajer Penjualan yang mengisinya |
| **Jadi Dibeli** ditolak | Transfer baliknya sudah disiapkan | Minta Gudang membatalkan transfer itu, lalu klik lagi |
| **Unit Kembali** tidak tampil | Unitnya sudah dipesan pelanggan | Batalkan pesanannya dulu bila jadi dikembalikan |
| Unitnya kembali dalam keadaan rusak | Terpakai di lapangan | Gudang mencatat keadaannya sebelum memvalidasi, lalu membuat order perbaikan |

## 7. Checklist Selesai dengan Benar

- [ ] Tanda terimanya ditandatangani pelanggan.
- [ ] Pinjamannya berstatus selesai, karena kembali atau dibeli.
- [ ] Tidak ada unit yang lewat tanggal tanpa kabar.
