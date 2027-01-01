---
id: HRG-L2-15
title: "Cuti melahirkan atau sakit panjang tanpa mengganggu gaji dan pekerjaan"
summary: "Catat cuti yang berbulan-bulan dengan jenis yang benar, siapkan penggantinya, dan periksa gajinya sebelum dikunci."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L2
category: variation
modules: [hr_holidays, clickerp_hcm_time]
menu_paths:
  - "Cuti ▸ Manajemen ▸ Cuti"
  - "Karyawan ▸ Manajemen"
deep_links:
  - label: "Buka daftar cuti"
    url: "/odoo/time-off-approval"
    required_permissions: [hr_holidays.group_hr_holidays_responsible]
  - label: "Buka Karyawan"
    url: "/odoo/employees"
    required_permissions: [hr.group_hr_user]
tags: [cuti melahirkan, cuti hamil, sakit panjang, rawat inap, pengganti, cuti panjang]
required_permissions: [hr.group_hr_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Pengajuan cuti yang lamanya lebih dari dua minggu."
last_verified_at: "2027-01-01"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Setujui"]
evidence_files:
  - docs/modul/sdm.md
  - addons/clickerp_hcm_time/models/leave.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | Atasan karyawannya, yang mengatur pengganti |
| **Dipakai saat** | Karyawan akan melahirkan, dirawat, atau harus istirahat lama |
| **Yang harus sudah ada** | Surat dokter, dan tanggal mulai yang diperkirakan |
| **Hasil akhir** | Cutinya tercatat dengan jenis yang benar, dan pekerjaannya sudah berpindah tangan |

## 2. Skenario Lapangan

Seorang admin cuti melahirkan selama tiga bulan. Cutinya dicatat sebagai izin biasa karena jenisnya tidak ketemu.

Bulan pertama gajinya terpotong. Pelanggannya mengirim pertanyaan ke emailnya, dan tidak ada yang membalas.

## 3. Latihan Langsung di Data Sandbox 2026

1. Dari **Kepegawaian Saya**, klik **Ajukan Cuti**, lalu buka daftar jenisnya. Cari **Cuti Hamil Ibu**, **Cuti Hamil Ayah**, dan **Sakit**.
2. Klik **Buang** untuk keluar tanpa mengajukan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Karyawan mengajukan dari **Kepegawaian Saya**, atau SDM membuatkannya. Pilih **Cuti Hamil Ibu** untuk melahirkan, atau **Sakit** untuk sakit panjang.
2. Isi seluruh rentang tanggalnya sekaligus, lalu lampirkan surat dokternya. Bila suratnya menyusul, aplikasi yang mengingatkan.
3. Isi **Pengganti Persetujuan** di pengajuannya bila orangnya juga menyetujui pekerjaan orang lain. Untuk itu ada [panduan mengalihkan keputusan](/help/MGT-L2-01).
4. SDM memeriksa jenis dan tanggalnya, lalu menyetujui. Bila tanggalnya dibetulkan SDM, cutinya berlaku setelah karyawan mengklik **Terima Perubahan**. Cuti melahirkan cukup disetujui SDM. Sakit juga menunggu atasannya.

> **Estafet ke atasan:** sebutkan tanggal perkiraan masuk kembali, dan minta daftar pekerjaan yang harus dipindahkan minggu ini.

5. Pindahkan pelanggan, tiket, dan tugasnya ke pengganti sebelum hari pertama cutinya.
6. Pada penggajian berikutnya, buka slipnya dan pastikan tidak ada potongan yang keliru sebelum dikunci.
7. Seminggu sebelum masuk, hubungi orangnya. Bila tanggalnya bergeser, perbaiki rentangnya.

## 5. Aturan & Guardrail di Balik Layar

- **Jenisnya menentukan gajinya.** **Izin Tanpa Gaji** memotong gaji, sedangkan cuti melahirkan dan sakit tidak.
- **Cuti melahirkan tidak mengurangi jatah cuti tahunan.**
- **Lama cuti dan besar upah saat sakit panjang diatur undang-undang** dan bisa berubah menurut lamanya. Aplikasi tidak menurunkan upahnya sendiri. Pastikan angkanya, lalu isi lewat penyesuaian slip gaji.
- **Surat dokter termasuk data pribadi.** Lampirkan di pengajuannya, bukan di grup chat.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Masih ada jenis cuti yang tidak dipakai perusahaan | Hanya jenis penggajian, misalnya lembur, yang disembunyikan sendiri | Manajer SDM membuka **Kebijakan SDM ▸ Cuti ▸ Atur Jenis Cuti yang Bisa Diajukan**, lalu mematikan **Muncul di Ajukan Cuti** |
| Melahirkan lebih cepat dari perkiraan | Pengajuannya belum dibuat | Ajukan setelahnya dengan tanggal yang benar, lalu lampirkan suratnya |
| Slip gajinya sudah dikunci | Cutinya terlambat disetujui | Ikuti [cuti disetujui setelah slip disahkan](/help/HRG-L3-01) |
| Sakitnya berubah menjadi berbulan-bulan | Awalnya hanya tiga hari | Buat pengajuan lanjutan dengan surat baru, jangan mengubah yang sudah disetujui |

## 7. Checklist Selesai dengan Benar

- [ ] Jenis cutinya bukan **Izin Tanpa Gaji**.
- [ ] Tidak ada pelanggan atau tugas yang masih menunggu orang yang cuti.
- [ ] Slip gaji bulan pertama sudah diperiksa.
