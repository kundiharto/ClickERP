---
id: ITM-L2-03
title: "Akun hasil impor tidak bisa mengajukan cuti atau absen"
summary: "Akun yang dibuat lewat impor bisa masuk, tetapi menu Cuti tidak ada. Lengkapi hak dasarnya dan hubungkan ke data karyawan."
primary_role: it-markom
related_roles: [hr-ga]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_roles, hr_holidays, hr_attendance]
menu_paths:
  - "Pengaturan ▸ User & Perusahaan ▸ User"
deep_links:
  - label: "Buka User"
    url: "/odoo/users"
    required_permissions: [base.group_erp_manager, base.group_system]
tags: [impor, pengguna, cuti, absen, akun, hak akses, karyawan]
required_permissions: [base.group_system]
visibility: admin_only
status: verified
sandbox_anchor: "Pengaturan ▸ User & Perusahaan ▸ User. Buka satu akun karyawan dan baca hak Cuti serta Absensi-nya sebagai pembanding."
last_verified_at: "2026-12-27"
friction_level: high_friction
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-USR-01]
key_buttons: ["Buat karyawan"]
evidence_files:
  - addons/clickerp_roles/security/roles.xml
  - addons/clickerp_roles/data/integration_data.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Administrator (tim IT) |
| **Dibantu oleh** | Staf SDM (memastikan data karyawannya) |
| **Dipakai saat** | Banyak akun dibuat sekaligus lewat impor, lalu ada yang tidak bisa mengajukan cuti atau absen |
| **Yang harus sudah ada** | Akunnya aktif dan perannya sudah benar |
| **Hasil akhir** | Setiap akun punya hak Cuti dan Absensi, dan terhubung ke satu data karyawan |

## 2. Skenario Lapangan

Dua belas akun gudang diimpor hari Jumat. Semuanya bisa masuk, dan semua menu Inventaris tampil.

Hari Senin, seorang di antaranya ingin mengajukan cuti. Menu **Cuti** tidak ada. Perannya sama persis dengan rekan lama yang menunya lengkap.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pengaturan ▸ User & Perusahaan ▸ User** dan buka satu akun karyawan lama.
2. Baca isian **Cuti** dan **Absensi** di hak aksesnya. Keduanya terisi.
3. Lihat apakah akun itu terhubung ke data karyawan. Jangan mengubah apa pun.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka akun yang bermasalah di **User**.
2. Pada hak aksesnya, isi **Cuti** dengan **Karyawan** dan **Absensi** dengan **Edit Absensi Sendiri**, lalu simpan.
3. Periksa apakah akunnya sudah terhubung ke data karyawan. Bila data karyawannya sudah ada, hubungkan dari formulir karyawan itu.
4. Bila memang belum ada, klik **Buat karyawan**.
5. Minta orangnya keluar lalu masuk lagi, dan coba membuka **Cuti**.
6. Ulangi untuk semua akun dari impor yang sama, bukan hanya yang melapor.

> **Estafet ke Staf SDM:** kirim daftar akun yang baru dihubungkan. Ia melengkapi atasan, jadwal kerja, dan jatah cutinya. Tanpa jatah, sebagian jenis cuti tetap tidak bisa diajukan.

> **Estafet ke karyawan:** beri tahu bahwa akunnya sudah diperbaiki dan minta ia mencoba hari itu juga.

## 5. Aturan & Guardrail di Balik Layar

- **Peran tidak memuat hak Cuti.** Hak itu diberikan sebagai bawaan saat akun baru dibuat, terpisah dari perannya.
- **Kolom peran di berkas impor menggantikan bawaannya.** Karena itu, akun yang diimpor bersama perannya kehilangan hak Cuti.
- **Akun dan data karyawan adalah dua hal berbeda.** Cuti dan absensi dicatat atas nama data karyawan.
- **Hanya Administrator yang bisa mengubah hak akses.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Menu **Cuti** tidak ada | Hak **Cuti** kosong di akunnya | Isi dengan **Karyawan** |
| **Ajukan Cuti** di **Kepegawaian Saya** ditolak | Hak **Cuti** kosong; layarnya terbuka untuk semua karyawan, pengajuannya tidak | Isi dengan **Karyawan** |
| Menunya ada, tetapi nama karyawannya kosong | Akunnya belum terhubung ke data karyawan | Hubungkan dari formulir karyawannya |
| Seorang karyawan punya dua data | **Buat karyawan** diklik padahal datanya sudah ada | Arsipkan yang baru sebelum dipakai mencatat apa pun |
| Akan mengimpor banyak akun lagi | Berkasnya memuat kolom peran | Impor tanpa kolom peran, lalu tambahkan perannya di ClickERP. Hak bawaannya tetap utuh |
| Akun orang baru, hanya satu | Tidak perlu impor | Ikuti [Akun karyawan baru dengan peran yang pas](/help/ITM-L1-02) |

## 7. Checklist Selesai dengan Benar

- [ ] Semua akun dari impor itu punya hak **Cuti** dan **Absensi**.
- [ ] Setiap akun terhubung ke tepat satu data karyawan.
- [ ] Orangnya sudah berhasil membuka **Cuti** sendiri.
- [ ] Berkas impor berikutnya tidak memuat kolom peran.
