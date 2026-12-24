# Audit Arsitektur — Laporan Penjualan & Pemasaran

Ditulis 24 Desember 2026 sebelum kode dibuat, di atas `master` 969cc9e. Dicocokkan ulang 25 Desember 2026 dengan `master` 59b5d9f dan kode akhirnya; hasilnya di bagian 9. Modul: `clickerp_sales_marketing_report` (nama yang diminta `sales_marketing_report`, disesuaikan dengan awalan `clickerp_` di repo ini).

## 1. Yang dibaca

`MASTER_ROADMAP.md`, `PROGRESS_LOG.md`, `PR_TERAKHIR.md`, `docs/KONVENSI_INTEGRASI.md`, `docs/IZIN_DAN_PERAN.md`, `docs/STANDAR_PANDUAN_PENGGUNA.md`, `docs/STANDAR_ZERO_FRICTION.md`, `docs/work-performance.md`, `docs/dashboard.md`, dan kode modul di tabel berikut. `CLAUDE.md` tidak ada di repo.

## 2. Fondasi yang ada dan keputusannya

| Kebutuhan | Yang ditemukan di kode | Keputusan |
|---|---|---|
| Backend, ORM, migrasi | Skema dibuat dari model; kolom baru terpasang saat pembaruan modul | Ikuti. Tidak ada skrip migrasi untuk modul baru |
| Hak akses | `security/ir.access.csv` (operasi `crud` + domain), aturan perusahaan wajib untuk model ber-`company_id` | Ikuti |
| Cakupan tim | `res.users.work_team_user_ids` (`clickerp_performance`), ketua `crm.team` | Pakai keduanya |
| Target | `clickerp.kpi.target`: hanya persen 0–100 untuk kecepatan, kapasitas, kualitas, dan nilai gabungan | Tidak cocok untuk Rupiah dan bobot per metrik. Model baru; target kinerja kerja tidak disentuh |
| Kunci periode | `lock_trigger()` di `clickerp_performance`: baris terkunci ditolak PostgreSQL | Pakai ulang fungsinya, dengan tabel sendiri |
| Snapshot | `clickerp.kpi.snapshot` berisi SLA dan kapasitas | Isinya berbeda. Model baru dengan pola yang sama |
| Layar | Token `--ck-*`, kelas `ck-*` dan `wp-*`, `AreaChart` dari `clickerp_dashboard` | Pakai ulang. Peramban hanya menggambar; tidak ada rumus di JavaScript |
| PDF | `ir.actions.report` + QWeb | Pakai |
| XLSX dan CSV | `xlsxwriter` di laporan keuangan dan pajak, masing-masing khusus modulnya dan tanpa penangkal formula | `xlsxwriter` yang sama, ditambah penangkal formula |
| Tanda tangan | `clickerp.sign.mixin` | Pakai lewat `clickerp_roles`, sesuai konvensi |
| Persetujuan | `clickerp.approval.mixin` (gerbang opsional) | Pakai lewat `clickerp_roles` untuk penguncian periode |
| Saran | `@rule` dari `clickerp_insights` | Tambah dua ringkasan dari modul ini. Berkas `clickerp_insights` tidak diubah |
| Penjadwal, peristiwa, notifikasi | `ir.cron`, `clickerp.domain.event`, `mail.activity` | Tidak perlu yang baru. Angka dihitung saat dibuka |
| Cache | Tidak ada cache laporan bersama | Tidak ditambah. Tanpa cache tidak ada angka basi |
| Audit | Chatter dan buku catatan khusus per modul; tidak ada audit umum | Buku catatan kecil yang hanya bertambah |
| Tes | `TransactionCase` dan `HttpCase`, dijalankan lewat Docker | Ikuti |

## 3. Modul sumber dan relasinya

```
pi.inquiry ─ line.sale_line_id ─┐
crm.lead ── sale_order.opportunity_id
                                ▼
clickerp.quotation.version ─▶ sale.order ─▶ stock.picking.sale_id ─▶ stock.move.sale_line_id (value)
 (saat terkirim)                 │
clickerp.quotation.discount ─────┤
                                 └ sale.order.line ─ sale_order_line_invoice_rel ─▶ account.move.line ─▶ account.move
                                       │                                              │ cogs_origin_id (jurnal HPP)
                                       └ purchase.order.line.sale_line_id             ▼
                                                                        account.partial.reconcile ─▶ pembayaran / mutasi bank
```

| Data | Sumber | Catatan |
|---|---|---|
| Sales | `sale.order.user_id`, `account.move.invoice_user_id` | Dibaca saat laporan dibuka |
| Sales pada tanggal transaksi | `clickerp.ownership.history` | Ada untuk pesanan. Faktur tidak punya riwayat, jadi memakai sales yang tertulis di faktur |
| Tim pada tanggal transaksi | `team_id` di pesanan dan faktur | Tim tersimpan di dokumennya, sehingga perpindahan anggota tidak menggeser hasil lama |
| Jabatan, departemen | `hr.employee` → `hr.version` menurut tanggal | Riwayat jabatan tersedia. **Nomor induk karyawan** tidak punya field umum; nomor badge dipakai bila terisi. Nomor KTP tidak ditampilkan |
| Pelanggan | `res.partner.commercial_partner_id`, `merged_into_id` | Penggabungan kontak sudah memindahkan dokumennya |
| Penawaran | `sale.order` + `clickerp.quotation.version` | **Satu penawaran dihitung sekali**, berapa pun revisinya |

## 4. Sumber tiap metrik

| Metrik | Sumber | Ketersediaan |
|---|---|---|
| SQ | Penawaran yang pernah terkirim (`quotation.version`) atau langsung dikonfirmasi. Tanggal = kirim pertama | Ada |
| SO Confirmed | `sale.order` berstatus `sale`, tanggal konfirmasi, sebelum pajak, kurs tanggal pesanan | Ada |
| DO | `stock.picking` keluar yang selesai | Ada |
| Invoice Posted, nota kredit, penjualan bersih | `account.move` terposting, `amount_untaxed_signed` | Ada |
| Cash Collected | Alokasi pembayaran atau mutasi bank ke piutang | Ada |
| Invoice Paid | Faktur bersaldo nol yang dilunasi pembayaran | Ada |
| HPP | Jurnal HPP → nilai pengiriman stok → pembelian tertaut → modal di pesanan (**estimasi**) → modal produk saat ini (**estimasi**) | Bergantung isi data |
| Diskon | `sale.order.line`; penurunan harga dari `clickerp.quotation.discount` dan `pi.price.override` | Ada |
| Pelanggan baru dan lama | Tanggal lunas pertama per pelanggan | Ada |
| Kalah dan alasannya | Peluang CRM yang kalah, pembatalan penawaran, `pi.inquiry.lost_reason` | Ada bila diisi |
| Pesaing | `competitor_ref` pada pengajuan diskon dan override. Tidak ada field pesaing pada penawaran yang kalah | **Sebagian** |
| Umur piutang | Baris piutang dan `account.partial.reconcile` sampai tanggal batas; cara yang sama dengan Laporan Keuangan | Ada |
| Aksesori dan jasa kalibrasi | `product.category`; yang dianggap aksesori dan jasa kalibrasi dipilih di pengaturan | **Belum didukung** sampai kategorinya dipilih |
| CSAT | `clickerp.helpdesk.ticket.rating_value` | Hanya tingkat perusahaan. Penilaian tiket tidak terhubung ke sales |

## 5. Celah dan penanganannya

| Celah | Penanganan |
|---|---|
| Waktu pembatalan dan konfirmasi pertama pesanan tidak tersimpan; konfirmasi menimpa `date_order` | Dua kolom waktu pada `sale.order`, terisi otomatis oleh sistem sejak modul dipasang. Data lama ditandai perkiraan |
| Pajak dipotong pelanggan (mis. PPh 23) ikut melunasi faktur tetapi bukan kas | Kas dihitung menurut porsi akun kas pada jurnal pembayarannya |
| Pembayaran tanpa jurnal (rekening penampung dihapus) tidak punya alokasi | Tidak dihitung, dan jumlahnya disebut di laporan |
| Pesanan terkonfirmasi yang diubah belakangan ikut mengubah periode terbuka | Wajar untuk periode berjalan. Periode terkunci tidak berubah |
| Margin tertutup bagi sebagian peran (`cost_privacy.py`), termasuk Direktur tanpa hak biaya | Diikuti. Laba kotor hanya untuk pemegang hak biaya di layar, ekspor, target, dan snapshot |
| Direktur tidak membuka dokumen penjualan | Telusur dokumen menampilkan nomor, tanggal, pelanggan, dan nilai dari server; tombol Buka hanya bila berhak |

## 6. Risiko

- **Hitung ganda** pada relasi satu-ke-banyak. Setiap tahap funnel dihitung dari himpunan ID dokumennya sendiri, bukan dari hasil gabungan tabel.
- **Presisi.** Nilai Monetary dibaca ORM sebagai `float`. Mesin membaca kolom `numeric` sebagai teks lalu menghitung dengan `Decimal`.
- **Zona waktu.** Semua batas memakai `Asia/Jakarta`.
- **Beban.** Mesin memuat fakta satu kali per perusahaan, lalu memakainya untuk semua cakupan.
- **Bentrok sesi lain.** Pekerjaan Insights dan Proyek sudah ada di `master` 59b5d9f. Modul ini hanya menambah berkas baru di `clickerp_roles` serta baris pada manifest dan peran.

Tidak ada penghalang yang berisiko bagi integritas data atau keamanan.

## 7. Rancangan

```
models/facts.py      A. Lapisan integrasi: membaca modul sumber menjadi fakta (Decimal, tanggal Jakarta)
models/engine.py     B. Mesin perhitungan: satu-satunya rumus → satu "hasil" per cakupan
models/target.py     C. Target dan bobot        lib/scoring.py  skor
models/snapshot.py   D. Penguncian, nomor, dan revisi  models/policy.py  kebijakan berversi, format nomor
lib/analytics.py     E. Umur piutang, siklus, cohort, konsentrasi
models/report.py     F. Layar; models/export.py + controllers/main.py: PDF, XLSX, CSV
models/access.py     Cakupan diri sendiri, tim, dan organisasi; diperiksa di setiap pintu
```

Layar, PDF, XLSX, CSV, dan snapshot membaca **hasil yang sama**. Periode terkunci memakai hasil yang tersimpan, bukan hitungan baru.

| Izin yang diminta | Padanan |
|---|---|
| `view_self` | Grup **Laporan Penjualan: Data Sendiri**, otomatis untuk pengguna Penjualan |
| `view_team` | Otomatis bagi ketua tim penjualan dan atasan di struktur organisasi |
| `view_org` | Grup **Laporan Penjualan: Seluruh Perusahaan** |
| `manage_targets` | Grup **Laporan Penjualan: Kelola Target**, dibatasi ke timnya bila tidak punya `view_org` |
| `lock_period` | Grup **Laporan Penjualan: Kunci Periode** |
| `export_pdf` | Grup **Laporan Penjualan: Ekspor** (PDF, XLSX, dan CSV) |

Batasnya: modul ini menghitung hasil penjualan. Kecepatan kerja, beban, dan kualitas kerja tetap milik `clickerp_performance`.

## 8. Aturan hitung yang diputuskan

| Hal | Aturan |
|---|---|
| Tanggal SQ | Kiriman pertama (`MIN(version.sent_at)`). Tanpa catatan kirim: tanggal versi, atau yang lebih awal antara waktu dibuat dan `date_order`, ditandai perkiraan. Pesanan yang langsung dikonfirmasi tetap punya SQ |
| Pemilik pada tanggal transaksi | Baris riwayat terakhir sampai tanggal itu. Tidak ada: pemilik sebelum perubahan pertama. Tanpa riwayat: `user_id` |
| Kurs | Nilai pesanan dibagi `currency_rate` pesanan; faktur memakai nilai bertanda dalam mata uang perusahaan |
| Kas diterima | Alokasi ke jurnal pembayaran atau mutasi bank, dikalikan porsi akun kas. Kas yang belum dialokasikan ditampilkan terpisah |
| Tanggal lunas | Yang lebih akhir antara tanggal faktur dan pembayaran terakhir. Faktur yang ditutup nota kredit bukan faktur lunas |
| Pelanggan lama | Punya faktur lunas sebelum tanggal dokumen yang dinilai |
| Menang dan kalah | Per peluang bila ada, selain itu per penawaran. SQ kedaluwarsa ditampilkan terpisah. Alasan kosong ditulis "Tidak dicatat" |
| Piutang | Per baris jatuh tempo pada tanggal batas; alokasi dengan `max_date` sampai tanggal batas. Kredit yang belum dialokasikan ditampilkan terpisah |
| Nilai DO | Hanya barang yang sama dengan baris pesanannya. Komponen paket tidak dinilai dan disebutkan |
| Retensi dan risiko berhenti | Jendela 12 bulan. Siklus perlu 3 tanggal beli; berisiko bila jeda melebihi 1,5 kali median siklus |
| Prioritas target | Target bulan, lalu target tahunan dibagi rata, lalu jumlah target tingkat di bawahnya (tanpa skor) |
| Skor | Capaian maksimum 120%. Target nol, data kosong, dan sampel kurang tidak dinilai. Bobotnya dibagi ulang bila yang dinilai minimal 60%; di bawah itu skor ditahan |
| Revisi snapshot | Set baru dengan alasan wajib. Set lama tetap tersimpan dan tidak berubah |

Batas-batas di atas (jendela, faktor, plafon, cakupan) menjadi pengaturan kebijakan yang berversi.

## 9. Pencocokan ulang dengan `master` 59b5d9f

| Perubahan di `master` | Pengaruhnya |
|---|---|
| `clickerp_insights` 20.0.0.5.0 (tindak lanjut dan data operasional) | Tidak bentrok; berkasnya tidak diubah. Saran dari hasil penjualan ditunda, karena aturan baru di sana perlu dirancang bersama pemilik modulnya |
| `clickerp_project` | Laporan terkunci tidak masuk Pekerjaan Saya, karena tidak ada langkah yang wajib dikerjakan |
| Merek menjadi `pi_brand_id` ke `pi.brand` | Tidak dipakai laporan; pengelompokan cross-sell memakai kategori produk |
| `clickerp_roles` 20.0.0.9.0 | Naik ke 20.0.0.10.0 untuk paket peran, tanda tangan, dan gerbang persetujuan |

Yang berbeda dari rancangan awal:

- **Pemicu pengunci dibuat sendiri** dan menolak semua `UPDATE` dan `DELETE`. Fungsi `lock_trigger()` memberi kelonggaran menurut status, sedangkan laporan terkunci tidak punya status.
- **Kerangka layar Kinerja Kerja dipakai ulang.** `perf.js` dan `perf.xml` diberi titik sambung untuk bagian tambahan; tampilan Kinerja Kerja tidak berubah.
- **Grafik bersama** kini bisa menerima bulan tanpa pembanding, supaya tidak tergambar sebagai nol.
- **PDF untuk ditandatangani tidak memuat laba kotor**, karena penandatangannya belum tentu berhak melihat biaya.
