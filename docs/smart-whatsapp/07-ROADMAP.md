# 07. Roadmap

Kembali ke [ringkasan](README.md). Setiap tahap berakhir dengan sesuatu yang bisa dipakai, dan dimulai setelah disetujui. Keputusan yang berlaku: [K1–K15](README.md#keputusan-pemilik-k1k15).

| Tahap | Status 23 Desember 2026 |
|---|---|
| 1 dan H1 | **Dibangun dan diuji otomatis**; belum dipasang |
| 2 (OmniCRM) | Dikerjakan di repo OmniCRM; belum digabung |
| 0 (uji nyata) | Belum. Perlu nomor uji milik sendiri |
| Lainnya | Belum dimulai |

Ada dua jalur yang bisa berjalan berdampingan: **Pesan** (0–7) dan **Hubungan** (H1–H4).

```mermaid
flowchart LR
  T0[0 Prasyarat] --> T1[1 Penawaran dan invoice]
  T1 --> T2[2 Tambahan OmniCRM]
  T1 --> T3[3 Perluasan modul]
  T2 --> T4[4 Otomasi]
  T3 --> T4
  T4 --> T5[5 Massal]
  T4 --> T6[6 Balasan dan lampiran]
  T5 --> T7[7 Cloud API]
  H1[H1 Atribusi dan riwayat] --> H2[H2 Pengenalan kontak]
  T1 --> H2
  H2 --> H3[H3 Panel ERP di OmniCRM]
  H3 --> H4[H4 Tindakan dari OmniCRM]
```

| Urutan saran | Mengapa |
|---|---|
| 1 dan H1, lalu 0 | Kode diuji dengan OmniCRM tiruan dulu, baru nomor uji nyata |
| H2 dan 2 | CS mengenali pelanggan; pagar pengiriman lengkap |
| 3 dan H3 | Modul bertambah, CS melihat transaksi |
| 4 dan H4 | Otomasi dan tindakan, setelah dasar terbukti |
| 5, 6, 7 | Sesuai kebutuhan |

## Tahap 0. Prasyarat

| | |
|---|---|
| Isi | Jawaban atas keputusan; nomor uji milik sendiri; kunci API jenis "User yang sedang bekerja"; uji jaringan dua arah; catatan perilaku status pada nomor nyata |
| Bergantung pada | Pemilik |
| Selesai bila | Satu pesan ke nomor uji milik sendiri menghasilkan webhook terkirim dan sampai, dan tautan ERP terbuka dari ponsel |
| Pengujian | Manual, di salinan ClickERP dan OmniCRM yang terpisah dari layanan harian |

## Tahap 1. Kirim dari penawaran dan invoice ⭐

**Memerlukan versi OmniCRM dengan kontrak pada [dokumen 11](11-KONTRAK-OMNICRM.md).**

| | |
|---|---|
| Isi | `clickerp_wa_hub`: nomor bertipe, hak akses 3 sumbu, delegasi, tujuh templat, jendela kirim, antrean, webhook dan pencocokan, riwayat, STOP dua tingkat, uji coba, CS Ringkasan Terbatas, perbaikan tautan penilaian Helpdesk |
| Tidak termasuk | Otomasi, massal, isi balasan |
| Bergantung pada | Tahap 0 |
| Selesai bila | Staf mengirim penawaran dalam dua klik; statusnya tampil di dokumen; percakapan terbuka di OmniCRM; pesan gagal menyebut sebabnya; ClickERP yang dimatikan 15 menit tetap mendapat status akhir |
| Pengujian | Server OmniCRM tiruan untuk: putus koneksi, 409, 429, 5xx, webhook kembar, terbalik, salah tanda tangan, dan datang sebelum balasan kirim. Tes hak akses, antarperusahaan, dan klik ganda. Satu tes ujung ke ujung |

## Tahap 2. Tambahan OmniCRM

| | |
|---|---|
| Isi | ACL nomor per pengguna, bukti pengguna, rekonsiliasi, STOP dua tingkat, peringatan kontak ganda. Tersisa: O7, O10 |
| Bergantung pada | Tahap 1 dan persetujuan K2 |
| Selesai bila | Uji dengan channel Simulator lulus dari ClickERP; klien lama tetap berjalan |
| Pengujian | Tes kontrak di kedua repo, di salinan OmniCRM yang terisolasi |

## Tahap 3. Perluasan modul

| | |
|---|---|
| Isi | CRM, Pembelian, Gudang, Rekrutmen, Helpdesk, Sign, Dokumen, Inquiry, Sourcing, Proyek; tombol umum untuk modul lain; penyunting templat lengkap |
| Bergantung pada | Tahap 1 |
| Selesai bila | Semua baris matriks bertanda Tahap 3 tersedia; modul contoh baru mendapat tombol tanpa mengubah mesin |
| Pengujian | Tes setiap konteks dengan data contoh; tes bidang terlarang; tes modul tanpa jembatan |

Urutan saran: Pembelian dan Gudang, Rekrutmen, Helpdesk dan Sign, lalu sisanya.

## Tahap 4. Otomasi

> **Sebagian sudah dibangun** di `clickerp_wa_marketing`: jadwal, syarat, pemeriksaan ulang, dan saklar henti lewat kampanye. Belum: persetujuan per pesan, pemberitahuan internal, dan aksi di Workflow Studio.

| | |
|---|---|
| Isi | Tiga tingkat otomasi; pemicu status, tanggal, aktivitas, dan kondisi; persetujuan sebelum kirim; pemberitahuan internal; jadwal; aksi di Workflow Studio |
| Bergantung pada | Tahap 2 dan 3 |
| Selesai bila | Aturan bisa dicoba tanpa mengirim; satu peristiwa menghasilkan tepat satu pesan; faktur lunas membatalkan pengingat yang masih antre; satu saklar menghentikan semuanya |
| Pengujian | Cron dijalankan dua kali; status berubah saat antre; zona waktu; jam tenang; gagal beruntun |

Resi pengiriman memerlukan pemasangan `stock_delivery`.

## Tahap 5. Kiriman massal

> **Sebagian sudah dibangun**: kirim ke banyak penerima lewat kampanye, dengan persetujuan promosi dan batas harian. Belum: kirim langsung dari daftar, dan promosi rutin lewat Cloud API (K4).

| | |
|---|---|
| Isi | Kirim dari daftar, personalisasi, pemeriksaan penerima, persetujuan, laporan; aktivitas WA di Otomasi Pemasaran |
| Bergantung pada | Tahap 4 dan Cloud API untuk promosi rutin (K4). Hanya pemegang `can_send_bulk` (K7) |
| Selesai bila | Penerima tanpa persetujuan tidak pernah masuk; kiriman bisa dihentikan; hasil per penerima tercatat di dokumennya |
| Pengujian | 1.000 baris dengan penyedia tiruan; uji nyata maksimal 10 nomor sendiri |

## Tahap 6. Balasan, karyawan, lampiran

| | |
|---|---|
| Isi | Inquiry dari balasan; pesan karyawan; bantuan menulis AI; tautan yang bisa dicabut |
| Bergantung pada | Tahap 4 |
| Selesai bila | Balasan terlihat dari dokumen tanpa menyalin percakapan yang tidak terkait |
| Pengujian | Penyaringan percakapan, privasi karyawan, isi balasan yang mencoba memerintah AI |

## Tahap 7. Meta Cloud API

| | |
|---|---|
| Isi | Sinkron templat yang disetujui, jendela 24 jam, biaya per pesan |
| Bergantung pada | Akun bisnis Meta milik perusahaan |
| Selesai bila | Nomor resmi dan Baileys berjalan berdampingan tanpa mengubah modul bisnis |
| Pengujian | Nomor uji Meta |

Tahap ini **dimajukan sebelum Tahap 5** bila promosi massal akan menjadi kegiatan rutin.

## H1. Atribusi dan riwayat hubungan ⭐

**Tidak memerlukan WhatsApp maupun OmniCRM. Makin cepat dimulai, makin lengkap datanya.**

| | |
|---|---|
| Isi | `clickerp_ownership`: pencatat pertama, sumber lead, riwayat PJ, koreksi oleh Manajer Penjualan. Belum: pemprospek pertama, status hubungan, garis waktu lintas modul |
| Bergantung pada | – |
| Selesai bila | Memindahkan PJ, menggabungkan kontak, dan menggabungkan lead tidak pernah menghapus catatan sebelumnya |
| Pengujian | Setiap jalur pembuatan kontak: manual, impor, formulir web, lead, inquiry; penggabungan; hak baca garis waktu |

## H2. Pengenalan dan sinkronisasi kontak

| | |
|---|---|
| Isi | Tautan identitas, kandidat, antrean tinjau, sinkron bidang, penggabungan dua arah, usulan petugas. Hasil pengenalan tampil di OmniCRM sebagai **catatan internal dan bidang kustom** |
| Bergantung pada | Tahap 1, H1. O13–O16 mempermudah, tetapi tidak menghalangi |
| Selesai bila | Chat dari pelanggan yang dikenal menampilkan status dan PJ dalam 1 menit; nomor yang dipakai dua orang selalu ditanyakan; tidak ada kontak yang tergabung otomatis |
| Pengujian | Nomor bersama, nomor berpindah, konflik dua sisi, webhook terlewat, putaran perubahan |

Catatan internal muncul saat percakapan **pertama kali dibuat**. Untuk percakapan lama, bidang kustom di profil yang menjadi pegangan sampai H3.

## H3. Panel ERP di OmniCRM

| | |
|---|---|
| Isi | `clickerp_connect` (baca), tautan pengguna, panel aplikasi terhubung (O17, O18), kartu transaksi, garis waktu |
| Bergantung pada | H2 dan persetujuan K10 |
| Selesai bila | Dua CS dengan hak berbeda melihat isi berbeda untuk pelanggan yang sama; pencabutan akses berlaku seketika; ClickERP yang mati tidak mengganggu chat |
| Pengujian | Matriks hak, antarperusahaan, putar ulang permintaan, kebocoran bidang terlarang |

## H4. Tindakan dari OmniCRM

| | |
|---|---|
| Isi | Draf penawaran, tiket, tindak lanjut, dan pengingat invoice lebih dulu; lalu permintaan pesanan, invoice, retur, dan persetujuan |
| Bergantung pada | H3 |
| Selesai bila | Setiap tindakan menghasilkan satu dokumen di ClickERP dengan pelaku yang benar; permintaan ganda tidak membuat dokumen kedua; gerbang persetujuan tetap berlaku |
| Pengujian | Klik ganda, koneksi putus di tengah, hak dicabut saat berjalan, nilai di atas batas persetujuan |

## Definisi selesai untuk semua tahap

- Tes lulus, termasuk standar Panduan Pengguna dan Zero-Friction.
- Bisa dimatikan dari pengaturan tanpa mencopot modul.
- Dokumentasi pengguna diperbarui.
- Tidak ada pesan ke pelanggan nyata selama pengujian.
