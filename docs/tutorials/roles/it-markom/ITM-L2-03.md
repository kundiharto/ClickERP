---
id: ITM-L2-03
title: "Akun hasil impor tidak bisa mengajukan cuti atau absen"
summary: "Akun hasil impor bisa masuk, tetapi cuti atau absensinya tidak bisa dipakai. Periksa perannya, lalu hubungkan ke data karyawan."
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
sandbox_anchor: "Pengaturan ▸ User & Perusahaan ▸ User. Buka satu akun karyawan dan baca Peran ClickERP serta data karyawannya."
last_verified_at: "2027-01-01"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: ["Buat karyawan"]
evidence_files:
  - addons/clickerp_roles/security/roles.xml
  - docs/IZIN_DAN_PERAN.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Administrator (tim IT) |
| **Dibantu oleh** | Staf SDM (memastikan data karyawannya) |
| **Dipakai saat** | Banyak akun dibuat sekaligus lewat impor, lalu ada yang tidak bisa mengajukan cuti atau absen |
| **Yang harus sudah ada** | Akunnya aktif |
| **Hasil akhir** | Setiap akun punya peran dan terhubung ke satu data karyawan |

## 2. Skenario Lapangan

Dua belas akun gudang diimpor hari Jumat. Semuanya bisa masuk, dan semua menu Inventaris tampil.

Hari Senin, seorang di antaranya ingin mengajukan cuti. Pengajuannya tidak bisa dibuat, padahal perannya sama persis dengan rekan lama yang tidak pernah bermasalah.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pengaturan ▸ User & Perusahaan ▸ User** dan buka satu akun karyawan lama.
2. Baca **Peran ClickERP** di tab **Hak Akses**.
3. Lihat apakah akun itu terhubung ke data karyawan. Jangan mengubah apa pun.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka akun yang bermasalah di **User**.
2. Pastikan **Peran ClickERP** sudah dipilih. Setiap peran sudah termasuk hak mengajukan cuti dan mencatat absensi sendiri.
3. Periksa apakah akunnya sudah terhubung ke data karyawan. Bila data karyawannya sudah ada, hubungkan dari formulir karyawan itu. Bila memang belum ada, klik **Buat karyawan**.
4. Minta orangnya keluar lalu masuk lagi, dan coba mengajukan cuti.
5. Periksa semua akun dari impor yang sama, bukan hanya yang melapor.

> **Estafet ke Staf SDM:** kirim daftar akun yang baru dihubungkan. Ia melengkapi atasan, jadwal kerja, dan jatah cutinya. Tanpa jatah, sebagian jenis cuti tetap tidak bisa diajukan.

> **Estafet ke karyawan:** beri tahu bahwa akunnya sudah diperbaiki dan minta ia mencoba hari itu juga.

## 5. Aturan & Guardrail di Balik Layar

- **Peran memuat hak cuti dan absensi milik sendiri.** Kolom peran di berkas impor sudah cukup; hak itu tidak perlu ditambahkan satu per satu.
- **Haknya hanya untuk diri sendiri.** Menyetujui cuti atau melihat absensi orang lain tetap mengikuti peran dan jabatannya.
- **Akun dan data karyawan adalah dua hal berbeda.** Cuti dan absensi dicatat atas nama data karyawan.
- **Hanya Administrator yang bisa mengubah hak akses.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Anda tidak terhubung ke karyawan" saat membuka cuti | Akunnya belum terhubung ke data karyawan | Kerjakan langkah 3 |
| Menu **Cuti** tidak ada | **Peran ClickERP** kosong, dan hak bawaannya hilang saat diimpor | Pilih perannya |
| Seorang karyawan punya dua data | **Buat karyawan** diklik padahal datanya sudah ada | Arsipkan yang baru sebelum dipakai mencatat apa pun |
| Akun orang baru, hanya satu | Tidak perlu impor | Ikuti [Akun karyawan baru dengan peran yang pas](/help/ITM-L1-02) |

## 7. Checklist Selesai dengan Benar

- [ ] Semua akun dari impor itu punya **Peran ClickERP**.
- [ ] Setiap akun terhubung ke tepat satu data karyawan.
- [ ] Orangnya sudah berhasil mengajukan cuti sendiri.
