## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales | Menawarkan perpanjangan, atau mencatat bahwa pelanggannya tidak berminat |
| Manajer Penjualan atau Manajer Layanan | Memilih jasa perpanjangannya sekali di awal, dan mengatur pengingatnya |

**Dipakai saat** garansi barang pelanggan segera habis. **Hasil akhirnya** perpanjangannya terjual, atau tertulis jelas bahwa tidak diperpanjang.

## 2. Skenario Lapangan

Pelanggan menelepon karena alatnya rusak. Garansinya habis dua minggu lalu, dan tidak ada yang pernah memberi tahu.

Perbaikannya jadi berbayar dan pelanggan kecewa, padahal ia mau membeli perpanjangan seandainya ditawari.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kartu Garansi**, lalu saring yang segera habis.
2. Buka satu barang dan baca dari mana masa garansinya dihitung.
3. Klik **Tawarkan Perpanjangan** dan lihat barang apa saja yang ikut masuk.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka barangnya dari aktivitas pengingat, atau dari **Kartu Garansi**.
2. Klik **Tawarkan Perpanjangan**. Barang lain milik pelanggan itu yang juga segera habis ikut masuk ke satu penawaran.
3. Periksa harganya, lalu kirim seperti penawaran biasa. Setelah dikonfirmasi, masa garansinya bertambah sendiri.
4. Bila pelanggannya tidak berminat, klik **Tidak Diperpanjang** supaya tidak diingatkan lagi.

> **Estafet ke Layanan:** tidak ada yang perlu dikirim. Tiket berikutnya langsung membaca masa garansi yang baru.

## 5. Aturan & Guardrail di Balik Layar

- **Masa garansi dihitung dari pengirimannya,** memakai lama garansi di pesanan, atau di produknya bila di pesanan tidak tertulis.
- **Perpanjangan menyambung dari garansi lama.** Membelinya lebih awal tidak merugikan pelanggan.
- **Angka garansinya hanya dikoreksi manajer,** dan namanya ikut tercatat.
- **Unit pengganti mewarisi sisa garansi unit lama,** kecuali perusahaan memilih garansi baru.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Tawarkan Perpanjangan** meminta jasanya dipilih | Jasa perpanjangan belum ditentukan | Minta manajer mengisinya di **Aturan Garansi** |
| Barangnya tidak ada di daftar | Masa garansinya tidak tertulis di pesanan maupun produk | Minta manajer melengkapi produknya, lalu mengisi ulang dari pengiriman |
| Pesanannya ditolak karena jumlahnya berbeda | Pelanggan hanya mau memperpanjang sebagian | Batalkan penawarannya, pilih alatnya di **Kartu Garansi**, lalu tawarkan lagi |
| Barangnya sudah dikembalikan | Retur sudah divalidasi Gudang | Tidak perlu apa-apa. Barang itu keluar dari daftar |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap pengingat garansi berakhir dengan penawaran atau tanda tidak diperpanjang.
- [ ] Tanggal garansi baru terlihat di Kartu Garansi setelah perpanjangannya dibeli.
