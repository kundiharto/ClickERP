## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales Proyek | Mencatat jaminannya, memperpanjang, dan meminta aslinya kembali |
| Keuangan | Membukukan setoran, provisi, dan uang yang kembali |
| Manajer Penjualan | Mengatur jenis jaminan dan membetulkan status yang keliru |

**Dipakai saat** tender atau kontrak meminta jaminan penawaran, pelaksanaan, uang muka, atau pemeliharaan. **Hasil akhirnya** jaminannya tidak habis di tengah pekerjaan, dan uangnya kembali seluruhnya.

## 2. Skenario Lapangan

Tender kalah pada bulan Maret. Jaminan penawarannya masih di panitia, dan uang yang ditahan bank tidak pernah diminta.

Di proyek lain, pekerjaannya mundur dua bulan. Jaminan pelaksanaannya habis lebih dulu, dan pemilik pekerjaannya menahan pembayaran.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu proyek di **Proyek Pasar** dan klik **Jaminan**, lalu **Baru**.
2. Pilih jenisnya, isi persentasenya, dan perhatikan nilainya terhitung sendiri.
3. Buka **Uang Jaminan Belum Kembali** sebagai Keuangan untuk melihat jumlah seluruhnya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka proyek pasarnya, lalu klik **Jaminan**. Tendernya tidak dicatat sebagai proyek pasar? Buka peluang atau pesanannya, klik **⋮** di samping namanya, lalu pilih **Catat Jaminan Tender**. Pemilik pekerjaan dan nilainya sudah terisi.
2. Isi jenis, bentuk, nilai, penerbit, nomor, dan masa berlakunya. Isi **Biaya Provisi** dan **Uang yang Ditahan** bila ada.
3. Klik **Nyatakan Berlaku**.
4. Pekerjaannya mundur? Klik **Perpanjang** begitu pengingatnya masuk.
5. Setelah ditandai boleh ditarik, minta aslinya kembali, lalu klik **Sudah Dikembalikan**.
6. Keuangan mengklik **Siapkan Jurnal Uang Kembali** setelah uangnya masuk.

> **Estafet ke Keuangan:** begitu jaminannya berlaku, Keuangan menyiapkan jurnal setorannya. Uang yang belum dibukukan tetap tampil di daftarnya.

## 5. Aturan & Guardrail di Balik Layar

- **Diingatkan 30 hari dan 7 hari sebelum habis,** ke penanggung jawab dan Keuangan.
- **Yang ditutup tidak hilang.** Pengingatnya muncul lagi tiap 14 hari selama jaminan atau uangnya belum kembali.
- **Jurnalnya selalu draf.** Keuangan memeriksa dan mempostingnya.
- **Riwayat perpanjangan tersimpan,** lengkap dengan tanggal, nomor, dan biaya lamanya.
- **Sales hanya melihat jaminan miliknya.** Setelah berlaku, nilai dan tanggalnya hanya dibetulkan Keuangan atau Manajer Penjualan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol **Jaminan** tidak ada di peluang atau pesanan | Belum terhubung ke proyek pasar, dan belum punya jaminan | Klik **⋮** di samping namanya, lalu pilih **Catat Jaminan Tender**. Tombolnya tampil setelah jaminan pertamanya tersimpan |
| Tombol jurnalnya menolak | Jurnal atau akunnya belum diatur | Minta Manajer Keuangan mengisinya di Keuangan & Akuntansi ▸ Konfigurasi ▸ Jaminan Tender |
| Jurnal uang kembali tertahan | Tambahan setoran belum diposting | Posting dulu setorannya |
| Ditandai boleh ditarik padahal belum | Proyek atau pesanannya sudah selesai di sistem | Manajer mengklik **Kembalikan Status** |
| Uangnya kembali lewat jalur lain | Tidak dibukukan dari jaminan ini | Klik **Uang Sudah Kembali** |

## 7. Checklist Selesai dengan Benar

- [ ] Aslinya sudah kembali dan statusnya **Dikembalikan**.
- [ ] Uangnya tidak lagi tampil di **Uang Jaminan Belum Kembali**.
- [ ] Biaya provisinya sudah dibukukan.
