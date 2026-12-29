---
id: HRG-L1-02
title: "Memutuskan pengajuan cuti sebelum hari mulainya"
summary: "Lihat sisa cuti dan siapa yang sudah libur di hari yang sama, lalu putuskan selagi masih sempat mencari pengganti."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L1
category: daily_ops
modules: [hr_holidays, clickerp_insights, clickerp_planning]
menu_paths:
  - "Cuti ▸ Manajemen ▸ Cuti"
  - "Cuti ▸ Overview"
deep_links:
  - label: "Buka daftar cuti"
    url: "/odoo/time-off-approval"
    required_permissions: [hr_holidays.group_hr_holidays_responsible]
  - label: "Buka kalender cuti tim"
    url: "/odoo/time-off-overview"
    required_permissions: [base.group_user]
tags: [cuti, izin, persetujuan cuti, libur, kalender tim]
required_permissions: [hr_holidays.group_hr_holidays_responsible]
visibility: role_restricted
status: verified
sandbox_anchor: "Pengajuan berstatus Akan Disetujui di Cuti ▸ Manajemen ▸ Cuti."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_roles/models/insight_setup.py
  - addons/clickerp_planning/models/planning.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Atasan yang ditunjuk sebagai penyetuju cuti, atau staf SDM |
| **Dibantu oleh** | Karyawan yang mengajukan, untuk serah terima pekerjaannya |
| **Dipakai saat** | Ada pengajuan cuti yang masuk |
| **Yang harus sudah ada** | Jatah cuti karyawan yang sudah diisi untuk tahun berjalan |
| **Hasil akhir** | Cuti disetujui atau ditolak sebelum hari mulainya |

## 2. Skenario Lapangan

Dua orang dari tim yang sama meminta tanggal libur yang sama. Masing-masing mengira yang lain tetap masuk.

Tidak ada yang memutuskan sampai pagi hari H. Keduanya tidak datang, dan pelanggan yang menelepon tidak ada yang melayani.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Cuti ▸ Overview** dan lihat siapa yang libur minggu ini.
2. Buka **Cuti ▸ Manajemen ▸ Cuti**, lalu klik satu pengajuan. Baca sisa cutinya di kotak ringkasan sebelah kanan.

Jangan mengklik **Setujui** atau **Tolak** dari latihan ini, karena karyawannya langsung menerima kabar.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Cuti ▸ Manajemen ▸ Cuti**. Daftarnya langsung berisi pengajuan yang menunggu Anda.
2. Klik barisnya. Periksa tanggal, keterangan, dan sisa cutinya.
3. Buka **Cuti ▸ Overview** untuk melihat rekan satu tim yang libur di tanggal yang sama.
4. Klik **Setujui** atau **Tolak**.
5. Bila menolak, buka **Pesan** di tepi kanan halamannya, lalu klik **Kirim pesan**. Tulis alasannya dan tanggal lain yang bisa dipakai.

> **Estafet ke Karyawan:** keputusannya tercatat di pengajuan, dan karyawannya mendapat kabar. Bila disetujui, minta ia menyerahkan pekerjaannya sebelum libur.

## 5. Aturan & Guardrail di Balik Layar

- **Penyetujunya tertulis di data karyawan**, yaitu kolom **Cuti** di tab **Pengaturan**. HR juga melihat pengajuan yang penyetujunya atasan.
- **Cuti yang mulai dalam tiga hari dan belum diputuskan** muncul di Insights sebagai pengingat untuk penyetujunya.
- **Tim yang bertabrakan tidak ditolak otomatis.** Kotak **Tumpang tindih** hanya memberi tahu bila rekan satu timnya sudah libur. Keputusannya tetap di tangan Anda.
- **Jadwal kerja ikut memperingatkan.** Shift yang bertabrakan dengan cuti diberi tanda di Planning.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Salah memutuskan | Terburu-buru | Buka pengajuannya, klik **Kembali ke Persetujuan**, lalu putuskan lagi |
| Pengajuannya tidak ada di daftar | Penyetujunya orang lain, jadi tersaring oleh **Menunggu Saya** | Hapus saringannya di kotak pencarian |
| Statusnya **Persetujuan Kedua** | Jenis cutinya memerlukan dua keputusan | Beri tahu penyetuju berikutnya |
| Penyetujunya sedang cuti juga | Tidak ada yang memutuskan | HR membuka pengajuannya dan memutuskan setelah menghubungi atasannya |
| Sisa cutinya tidak cocok dengan ingatan karyawan | Jatahnya belum diisi, atau ada cuti yang belum dicatat | Periksa jatahnya sebelum memutuskan |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada pengajuan yang mulainya tinggal tiga hari dan belum diputuskan.
- [ ] Setiap penolakan punya alasan dan pilihan tanggal lain.
- [ ] Setiap tim masih punya orang yang masuk di tanggal itu.
