---
id: ITM-L1-02
title: "Akun karyawan baru dengan peran yang pas"
summary: "Undang dari data karyawannya, lalu centang kartu peran yang sesuai pekerjaannya, bukan hak administrator."
primary_role: it-markom
related_roles: [hr-ga]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_roles]
menu_paths:
  - "Karyawan ▸ Manajemen"
  - "Pengaturan ▸ ClickERP ▸ Pengguna & Peran"
deep_links:
  - label: "Buka Pengguna & Peran"
    url: "/odoo/users"
    required_permissions: [base.group_system]
tags: [akun, pengguna baru, peran, hak akses, undangan, kata sandi]
required_permissions: [base.group_system]
visibility: admin_only
status: verified
sandbox_anchor: "Daftar Pengguna & Peran. Buka satu akun staf dan baca Peran ClickERP-nya."
last_verified_at: "2027-01-01"
friction_level: smooth
current_step_count: 6
automation_potential: none
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_roles/views/settings_menu.xml
  - docs/IZIN_DAN_PERAN.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Administrator ClickERP |
| **Dibantu oleh** | HR yang mendaftarkan karyawannya, dan atasan yang menyebutkan tugasnya |
| **Dipakai saat** | Karyawan baru mulai bekerja, atau seseorang pindah bagian |
| **Yang harus sudah ada** | Data karyawan beserta email kerjanya |
| **Hasil akhir** | Karyawan bisa masuk dan hanya melihat menu untuk pekerjaannya |

## 2. Skenario Lapangan

Karyawan baru sudah duduk di mejanya dan akunnya belum bisa membuka apa pun. Supaya cepat, ia diberi hak administrator "sementara".

Enam bulan kemudian haknya masih sama. Ia bisa membuka gaji rekan-rekannya dan mengubah pengaturan sistem, dan tidak ada yang ingat mengapa.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pengaturan ▸ ClickERP ▸ Pengguna & Peran**, lalu klik satu akun staf.
2. Lihat kelompok **Peran ClickERP** di tab **Hak Akses**. Hak lain yang tulisannya abu-abu datang dari peran itu.

Jangan mengubah apa pun di akun orang lain dari latihan ini.

## 4. Langkah Penyelesaian & Titik Estafet

1. Tanyakan kepada atasannya, pekerjaan apa yang dilakukan orang ini di sistem.
2. Buka karyawannya dari tugas **Buatkan akun**, atau dari **Karyawan ▸ Manajemen**. Pastikan email kerjanya benar, lalu klik **Undang**. Akunnya dibuat dan langsung tertaut ke data karyawan itu.
3. Buka **Pengaturan ▸ ClickERP ▸ Pengguna & Peran**, lalu klik akun yang baru.
4. Di **Peran ClickERP**, centang kartu yang sesuai pekerjaannya, misalnya **Staf Gudang**. Tiap kartu menyebut apa yang boleh dan apa yang tidak. Hak lainnya mengikuti sendiri.
5. Biarkan pilihan lain seperti adanya, lalu simpan.
6. Minta karyawannya membuka email undangan dan membuat kata sandinya sendiri.

> **Estafet ke HR:** kabari bahwa akunnya sudah aktif. HR memeriksa penyetuju cuti dan pengeluarannya di tab **Pengaturan** pada data karyawan.

## 5. Aturan & Guardrail di Balik Layar

- **Satu paket sudah berisi hak yang saling cocok.** Menambah izin satu per satu membuat orang di jabatan yang sama punya hak berbeda.
- **Setiap peran sudah termasuk mengajukan cuti dan mencatat absensi sendiri.** Tidak perlu ditambahkan satu per satu.
- **Permintaan akun datang sebagai tugas** dari HR, lengkap dengan email dan jabatannya. Tugasnya hilang sendiri begitu akunnya jadi.
- **Administrator ClickERP bukan jalan pintas.** Pemegangnya bisa mengubah hak siapa pun, termasuk dirinya sendiri.
- **Penyetuju Diskon diberikan per orang**, terpisah dari paketnya. Pemegangnya melihat biaya dan laba.
- **Hak menyetujui pengeluaran bawahan datang sendiri** begitu seseorang dicatat sebagai atasan. Tidak perlu diisi di sini.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Undangan belum terkirim** | Server email keluar belum disiapkan, atau menolak | Akunnya sudah jadi. Klik status akun di data karyawannya, pilih **Salin Link Undangan**, lalu kirim lewat chat ke orangnya langsung. Pengaturan emailnya diperbaiki dari tautan di pesan itu |
| Undangannya tidak sampai padahal terkirim | Alamat emailnya salah, atau masuk folder spam | Periksa alamatnya, lalu kirim ulang |
| Karyawan bisa masuk, tetapi menunya hampir kosong | **Peran ClickERP** belum dipilih | Kerjakan langkah 4 |
| Absensi atau cutinya tidak bisa dipakai | Akunnya dibuat terpisah dan belum tertaut ke data karyawan | Isi **User** di tab **Pengaturan** pada data karyawannya |
| Pekerjaannya mencakup dua bagian | Satu peran tidak cukup | Centang kedua kartunya, misalnya **Staf Pembelian** dan **Staf Gudang**. Haknya digabung, jadi batas salah satunya bisa hilang: gudang yang merangkap pembelian tetap melihat harga beli |
| Orangnya pindah bagian | Peran lama masih menempel | Ganti **Peran ClickERP**, lalu periksa **Penyetuju Diskon** dan hak tambahan lainnya |

## 7. Checklist Selesai dengan Benar

- [ ] Karyawan sudah masuk sendiri dan status akunnya **Dikonfirmasi**.
- [ ] Akunnya memakai kartu peran sesuai pekerjaannya, bukan **Administrator ClickERP**.
- [ ] Data karyawannya menampilkan akun yang benar di kolom **User**.
