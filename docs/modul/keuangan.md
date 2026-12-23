# Keuangan dan Akuntansi

Dari mutasi bank sampai penutupan tahun buku. Semua menu berada di aplikasi **Penagihan** dan hanya tampil sesuai hak akses pengguna; paket peran **Akuntan** mengaktifkannya sekaligus.

[← Kembali ke README](../../README.md) · [Semua dokumen](../README.md) · [Tutorial langkah demi langkah](../../tutorial/README.md)

| Modul | Kegunaan |
|---|---|
| [Laporan keuangan](#laporan-keuangan) | Neraca, Laba Rugi, Neraca Saldo, Buku Besar, Buku Besar Mitra, Umur Piutang, Umur Hutang, dan Ringkasan Eksekutif. |
| [Arus kas dan laporan pajak](#arus-kas-dan-laporan-pajak) | Laporan Arus Kas metode langsung (operasi, investasi, pendanaan) dan Laporan Pajak per kode pajak. |
| [Aset tetap dan penyusutan](#aset-tetap-dan-penyusutan) | Mencatat aset, menghitung penyusutannya, dan menjurnalnya sesuai jadwal. |
| [Anggaran analitik](#anggaran-analitik) | Membandingkan anggaran dengan realisasi per akun analitik. |
| [Penutupan tahun buku](#penutupan-tahun-buku) | Daftar periksa, entri penutup, dan penguncian periode. |
| [Pendapatan dan beban ditangguhkan](#pendapatan-dan-beban-ditangguhkan) | Mengakui pendapatan diterima di muka dan beban dibayar di muka sesuai masa manfaatnya. |
| [Tindak lanjut piutang](#tindak-lanjut-piutang) | Pengingat bertingkat untuk faktur yang lewat jatuh tempo. |
| [Pinjaman](#pinjaman) | Jadwal angsuran, jurnal otomatis, dan analisis pinjaman. |
| [Impor mutasi bank](#impor-mutasi-bank) | Memasukkan mutasi bank dari berkas dan menandai yang ganda. |
| [Rekonsiliasi bank](#rekonsiliasi-bank) | Mencocokkan transaksi bank dengan faktur, tagihan, dan pembayaran. |
| [Pembayaran batch](#pembayaran-batch) | Mengelompokkan pembayaran dan membuat berkas untuk bank. |
| [Digitalisasi faktur](#digitalisasi-faktur) | Membaca tagihan vendor dari PDF atau gambar menjadi draf tagihan. |

## Laporan keuangan

`clickerp_account_reports` — Neraca, Laba Rugi, Neraca Saldo, Buku Besar, Buku Besar Mitra, Umur Piutang, Umur Hutang, dan Ringkasan Eksekutif.

**Letak:** Penagihan ▸ Laporan

**Cara memakai**

1. Buka laporan yang dibutuhkan dari menu Laporan.
2. Atur periode dan, bila perlu, periode pembanding.
3. Klik angka untuk menelusuri jurnal pembentuknya, atau ekspor ke XLSX.

**Kemampuan**

- Perbandingan antarperiode
- Penelusuran dari angka laporan ke jurnal
- Ekspor XLSX

**Batasan saat ini**

- Ringkasan Eksekutif belum memuat ROI, DSO, DPO, dan prakiraan kas.

## Arus kas dan laporan pajak

`clickerp_account_reports_extra` — Laporan Arus Kas metode langsung (operasi, investasi, pendanaan) dan Laporan Pajak per kode pajak.

**Letak:** Penagihan ▸ Laporan ▸ Laporan Statement ▸ Laporan Arus Kas · Penagihan ▸ Laporan ▸ Laporan Statement ▸ Laporan Pajak

**Cara memakai**

1. Pilih laporan dan periodenya.
2. Telusuri kelompok yang nilainya perlu diperiksa.

**Kemampuan**

- Pengelompokan arus kas otomatis
- Rekap pajak per kode

**Batasan saat ini**

- Pelunasan lewat akun transit diklasifikasikan sebagai Operasi.
- Untuk PPN dan PPh Indonesia, pakai [Pajak Indonesia](../pajak-indonesia.md).

## Aset tetap dan penyusutan

`clickerp_account_asset` — Mencatat aset, menghitung penyusutannya, dan menjurnalnya sesuai jadwal.

**Letak:** Penagihan ▸ Akuntansi ▸ Aset · Penagihan ▸ Konfigurasi ▸ Akuntansi ▸ Model Penyusutan

**Cara memakai**

1. Buat aset, atau mulai dari model penyusutan agar isiannya terisi.
2. Klik **Hitung Penyusutan** untuk melihat papan penyusutan.
3. Klik **Konfirmasi**; entri diposting sesuai jadwal.
4. Saat aset dilepas, klik **Jual / Lepas**.

**Kemampuan**

- Garis lurus, saldo menurun, dan menurun lalu garis lurus
- Jeda, lanjutkan, dan ubah penyusutan
- Posting otomatis entri yang jatuh tempo

**Batasan saat ini**

- Penyusutan fiskal perlu diverifikasi terhadap aturan pajak yang berlaku.

## Anggaran analitik

`clickerp_account_budget` — Membandingkan anggaran dengan realisasi per akun analitik.

**Letak:** Penagihan ▸ Akuntansi ▸ Anggaran Analitik · Penagihan ▸ Laporan ▸ Manajemen ▸ Laporan Anggaran

**Cara memakai**

1. Buat anggaran dan isi barisnya, atau klik **Hasilkan** untuk membuat periode sekaligus.
2. Klik **Buka** agar anggaran berlaku.
3. Perlu mengubah angka? Klik **Revisi**; versi lama tetap tersimpan.

**Kemampuan**

- Dianggarkan, tercapai, dan teoritis
- Revisi berversi
- Laporan anggaran

**Batasan saat ini**

- Komitmen hanya dihitung dari pesanan pembelian yang belum ditagih.

## Penutupan tahun buku

`clickerp_account_closing` — Daftar periksa, entri penutup, dan penguncian periode.

**Letak:** Penagihan ▸ Tinjauan ▸ Penutupan Tahunan

**Cara memakai**

1. Klik **Tinjau** agar sistem memeriksa hal yang sering terlewat.
2. Perbaiki temuan, lalu klik **Periksa Ulang**.
3. Klik **Validasi**, lalu **Buat Entri Penutup**.

**Kemampuan**

- Pemeriksaan sebelum tutup buku
- Entri penutup laba/rugi
- Penguncian periode

## Pendapatan dan beban ditangguhkan

`clickerp_account_deferred` — Mengakui pendapatan diterima di muka dan beban dibayar di muka sesuai masa manfaatnya.

**Letak:** Penagihan ▸ Laporan ▸ Manajemen ▸ Pendapatan Diterima di Muka · Penagihan ▸ Laporan ▸ Manajemen ▸ Beban Dibayar di Muka

**Cara memakai**

1. Isi tanggal mulai dan selesai pada baris faktur atau tagihan.
2. Posting dokumennya; entri bulanan dibuat otomatis atau dikelompokkan manual.
3. Pantau sisanya di laporan.

**Kemampuan**

- Tanggal penangguhan per baris
- Entri bulanan otomatis
- Dua laporan pemantauan

## Tindak lanjut piutang

`clickerp_account_followup` — Pengingat bertingkat untuk faktur yang lewat jatuh tempo.

**Letak:** Penagihan ▸ Pelanggan ▸ Tindak Lanjut · Penagihan ▸ Laporan ▸ Laporan Partner ▸ Laporan Tindak Lanjut

**Cara memakai**

1. Atur tingkat pengingatnya.
2. Buka pelanggan yang menunggak, lalu klik **Kirim Pengingat**.
3. Untuk banyak pelanggan, pakai **Proses Tindak Lanjut**.

**Kemampuan**

- Email dan aktivitas per tingkat
- Proses massal
- Penjadwalan otomatis

**Batasan saat ini**

- Pengiriman lewat WhatsApp belum tersedia.

## Pinjaman

`clickerp_account_loan` — Jadwal angsuran, jurnal otomatis, dan analisis pinjaman.

**Letak:** Penagihan ▸ Akuntansi ▸ Pinjaman · Penagihan ▸ Laporan ▸ Manajemen ▸ Analisis Pinjaman

**Cara memakai**

1. Isi data pinjaman, atau terapkan preset.
2. Klik **Hitung** untuk membuat jadwal angsuran.
3. Klik **Validasi**. Bila lunas lebih awal, klik **Tutup**.

**Kemampuan**

- Anuitas dan pokok tetap
- Posting angsuran jatuh tempo
- Preset isian

## Impor mutasi bank

`clickerp_bank_import` — Memasukkan mutasi bank dari berkas dan menandai yang ganda.

**Letak:** Penagihan ▸ Akuntansi ▸ Transaksi ▸ Impor Mutasi Bank · Penagihan ▸ Akuntansi ▸ Transaksi ▸ Temukan Transaksi Duplikat

**Cara memakai**

1. Pilih berkas mutasi dan jurnal banknya.
2. Klik **Uji** untuk melihat hasil bacaannya.
3. Klik **Impor**, lalu lanjutkan ke [Rekonsiliasi bank](#rekonsiliasi-bank).

**Kemampuan**

- CAMT.053, CSV, XLSX, OFX, dan QIF
- Deteksi transaksi ganda

**Batasan saat ini**

- Sinkronisasi langsung ke bank dan format CODA belum tersedia.

## Rekonsiliasi bank

`clickerp_bank_reconcile` — Mencocokkan transaksi bank dengan faktur, tagihan, dan pembayaran.

**Letak:** Penagihan ▸ Akuntansi ▸ Transaksi ▸ Rekonsiliasi

**Cara memakai**

1. Pilih transaksi bank di layar pencocokan.
2. Terima pasangan yang disarankan atau pilih sendiri.
3. Rekonsiliasi otomatis menampilkan pratinjau dulu; tekan sekali lagi untuk membukukan.

**Kemampuan**

- Saran pencocokan
- Model rekonsiliasi dan selisih
- Pratinjau sebelum membukukan

**Batasan saat ini**

- Mata uang asing belum didukung.

## Pembayaran batch

`clickerp_payment_batch` — Mengelompokkan pembayaran dan membuat berkas untuk bank.

**Letak:** Penagihan ▸ Pelanggan ▸ Pembayaran Batch · Penagihan ▸ Vendor ▸ Pembayaran Batch

**Cara memakai**

1. Kelompokkan pembayaran masuk atau keluar dalam satu batch.
2. Klik **Validasi** untuk membuat berkas ekspor.
3. Unggah berkasnya ke internet banking.

**Kemampuan**

- ISO 20022 dan CSV
- Cetak daftar pembayaran
- Rekonsiliasi sekaligus

**Batasan saat ini**

- Templat khusus per bank (BCA, Mandiri, BNI, BRI) belum tersedia.

## Digitalisasi faktur

`clickerp_invoice_ai` — Membaca tagihan vendor dari PDF atau gambar menjadi draf tagihan.

**Letak:** Tombol **Digitalisasi Dokumen** pada tagihan vendor

**Cara memakai**

1. Lampirkan berkas tagihan.
2. Klik **Digitalisasi Dokumen**.
3. Tinjau hasilnya, terutama isian yang ditandai berkeyakinan rendah, lalu posting.

**Kemampuan**

- Mitra, tanggal, dan baris terisi otomatis
- Posting otomatis bisa diatur per vendor
- PDF berteks tetap terbaca tanpa kunci AI

**Batasan saat ini**

- Dokumen gambar membutuhkan [penyedia AI](../penyedia-ai.md).
- Tanpa AI, hanya bagian kepala tagihan yang dibaca, dan hasilnya selalu perlu ditinjau.
