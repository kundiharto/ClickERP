---
id: HRG-L2-14
title: "Kontrak kerja hampir habis: perpanjang, angkat tetap, atau akhiri"
summary: "Putuskan sebelum tanggalnya lewat, lalu catat perpanjangannya sebagai versi baru supaya riwayatnya utuh."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L2
category: variation
modules: [clickerp_hcm, hr]
menu_paths:
  - "Karyawan ▸ Manajemen"
  - "Karyawan ▸ Konfigurasi ▸ Kebijakan SDM"
deep_links:
  - label: "Buka Karyawan"
    url: "/odoo/employees"
    required_permissions: [hr.group_hr_user]
  - label: "Buka Kebijakan SDM"
    url: "/odoo/action-clickerp_hcm.action_policy"
    required_permissions: [hr.group_hr_manager]
tags: [kontrak habis, pkwt, perpanjang kontrak, karyawan tetap, masa percobaan, pengingat kontrak]
required_permissions: [hr.group_hr_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Karyawan yang tanggal akhir kontraknya kurang dari 60 hari lagi."
last_verified_at: "2026-12-28"
friction_level: moderate
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-REM-01]
key_buttons: []
evidence_files:
  - addons/clickerp_hcm/models/reminder.py
  - addons/clickerp_hcm/models/policy.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | Atasan karyawannya, yang menilai dan mengusulkan |
| **Dipakai saat** | Pengingat kontrak muncul, atau dua bulan sebelum kontraknya habis |
| **Yang harus sudah ada** | Tanggal mulai dan akhir kontrak yang terisi di data karyawan |
| **Hasil akhir** | Kontrak barunya berlaku tanpa jeda, atau proses keluarnya dimulai tepat waktu |

## 2. Skenario Lapangan

Kontrak seorang teknisi habis di akhir bulan. Atasannya mengira SDM yang mengurus, SDM menunggu kabar dari atasannya.

Ia tetap masuk kerja selama tiga minggu tanpa kontrak yang berlaku.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Karyawan**, pilih satu orang, lalu buka tab **Penggajian**. Lihat **Kontrak** dari kapan sampai kapan.
2. Lihat tanggal di kanan atas formulirnya. Itu tanggal berlaku versi datanya, dan tombol **+** di sebelahnya membuat versi baru. Jangan diklik saat latihan.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Sekali di awal:** Manajer SDM membuka **Kebijakan SDM**, tab **Dokumen dan Kontrak**, lalu mengisi **Penerima Pengingat**. Bawaannya mengingatkan 60, 30, dan 7 hari sebelum habis.
2. Saat pengingatnya datang, tanyakan ke atasannya: diperpanjang, diangkat tetap, atau diakhiri?

> **Estafet ke atasan:** beri batas waktu menjawab, paling lambat 30 hari sebelum kontraknya habis.

3. **Diperpanjang:** buka data karyawannya, klik **+** di kanan atas, lalu pilih tanggal mulai kontrak barunya.
4. Di tab **Penggajian**, ubah tanggal mulai dan akhir kontraknya. Ubah gajinya juga bila memang naik.
5. **Diangkat tetap:** langkahnya sama, tetapi kosongkan tanggal akhirnya dan sesuaikan jenis perjanjiannya.
6. **Diakhiri:** jangan membuat versi baru. Mulai [proses keluar kerja](/help/HRG-L3-04).
7. Buat surat perjanjiannya, lalu ikuti [tanda tangan jarak jauh](/help/HRG-L2-05).

## 5. Aturan & Guardrail di Balik Layar

- **Versi lama tidak hilang.** Klik tanggalnya di kanan atas untuk melihat kontrak, jabatan, dan gaji sebelumnya.
- **Tanpa Penerima Pengingat, pengingatnya ke penanggung jawab SDM di data karyawannya.** Bila akunnya tidak aktif, pengingatnya ke Manajer SDM. **Yang Sekarang Menerima** di layar yang sama menyebutkan orangnya.
- **Pengingatnya satu kegiatan yang diperbarui,** bukan menumpuk tiga kali.
- **Batas lama PKWT dan uang kompensasinya diatur undang-undang.** Batas tahunnya bisa diisi di **Kebijakan SDM**. Pastikan hitungannya dengan penasihat ketenagakerjaan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tidak pernah ada pengingat | Tanggal akhir kontraknya belum diisi, atau pengingatnya masuk ke orang lain | Isi tanggalnya, lalu baca **Yang Sekarang Menerima** di **Kebijakan SDM** |
| Kontraknya diubah langsung tanpa versi baru | Tanggal lamanya tertimpa | Kembalikan tanggal lamanya, lalu buat versi baru dengan **+** |
| Kontraknya sudah lewat | Terlambat diputuskan | Jangan memundurkan tanggal surat. Hubungi penasihat ketenagakerjaan sebelum membuat kontrak baru |
| Perpanjangan dan kenaikan gaji di tengah bulan | Gajinya perlu dibagi | Ikuti [naik gaji di tengah bulan](/help/HRG-L2-04) |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada jeda antara kontrak lama dan baru.
- [ ] Kontrak lamanya masih bisa dilihat dari tanggal di kanan atas.
- [ ] Surat yang sudah ditandatangani tersimpan di dokumen karyawannya.
