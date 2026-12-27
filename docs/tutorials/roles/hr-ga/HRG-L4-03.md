---
id: HRG-L4-03
title: "Siapkan hari libur, cuti bersama, dan jatah cuti untuk tahun baru"
summary: "Sekali isi di akhir tahun, supaya absensi, cuti, dan gaji setahun ke depan memakai kalender yang benar."
primary_role: hr-ga
related_roles: [manajer-direksi, finance]
department: "SDM"
level: L4
category: control_strategy
modules: [clickerp_hcm_time, hr_holidays]
menu_paths:
  - "Cuti ▸ Konfigurasi ▸ Isi Hari Libur"
  - "Cuti ▸ Konfigurasi ▸ Libur Perusahaan"
  - "Cuti ▸ Manajemen ▸ Alokasi"
  - "Karyawan ▸ Konfigurasi ▸ Kebijakan SDM"
deep_links:
  - label: "Buka Isi Hari Libur"
    url: "/odoo/action-clickerp_hcm_time.action_holiday_load"
    required_permissions: [hr.group_hr_manager]
  - label: "Buka Libur Perusahaan"
    url: "/odoo/action-hr_holidays.open_view_public_holiday"
    required_permissions: [hr_holidays.group_hr_holidays_manager]
  - label: "Buka Alokasi Cuti"
    url: "/odoo/action-hr_holidays.hr_leave_allocation_action_approve_department"
    required_permissions: [hr_holidays.group_hr_holidays_responsible]
  - label: "Buka Kebijakan SDM"
    url: "/odoo/action-clickerp_hcm.action_policy"
    required_permissions: [hr.group_hr_manager]
tags: [hari libur, cuti bersama, tahun baru, jatah cuti, kalender kerja, skb]
required_permissions: [hr.group_hr_manager]
visibility: role_restricted
status: verified
sandbox_anchor: "Daftar libur tahun berjalan di Libur Perusahaan."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: none
friction_refs: []
key_buttons: ["Alokasi Kelompok Baru"]
evidence_files:
  - addons/clickerp_hcm_time/wizard/holiday_load.py
  - addons/clickerp_hcm_time/models/entitlement.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer SDM |
| **Dibantu oleh** | Keuangan, yang memakai kalendernya untuk gaji dan THR |
| **Dipakai saat** | Desember, setelah pemerintah menerbitkan daftar libur tahun depan |
| **Yang harus sudah ada** | Surat keputusan hari libur dan cuti bersama |
| **Hasil akhir** | Kalender dan jatah cuti tahun baru siap sebelum 1 Januari |

## 2. Skenario Lapangan

Bulan Januari ada tiga tanggal merah. Tidak ada yang mengisinya.

Saat gaji dihitung, semua orang tampak tidak hadir tiga hari, dan SDM membetulkannya satu per satu di hari gajian.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Libur Perusahaan** dan lihat daftar tahun ini.
2. Buka **Isi Hari Libur**, lalu tempel satu baris, misalnya **17 Agustus 2027 Hari Kemerdekaan**. Lihat hasil bacanya, lalu klik **Batal**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Salin daftar libur dari surat keputusannya. Satu baris satu tanggal, diikuti namanya.
2. Buka **Isi Hari Libur**, tempel daftarnya, lalu tulis nomor surat keputusannya.
3. Pilih perlakuan **cuti bersama**: menjadi libur, memotong cuti tahunan, atau tetap masuk. Ini keputusan perusahaan.
4. Periksa tabel hasil bacanya. Baris yang tidak terbaca disebutkan di layar. Betulkan, lalu klik **Simpan Hari Libur**.
5. Atur jatah cutinya. Pilih salah satu:
   - **Otomatis:** di **Kebijakan SDM**, tab **Cuti**, isi jenis cuti tahunan, jumlah harinya, dan nyalakan **Beri Hak Cuti Otomatis**.
   - **Manual:** di **Alokasi**, klik **Alokasi Kelompok Baru** untuk semua karyawan yang berhak.
6. Umumkan kalendernya, lalu periksa batas bayar THR yang ikut dihitung dari tanggal hari rayanya.

> **Estafet ke Keuangan:** kabari bahwa kalendernya sudah siap sebelum penggajian Januari dimulai.

## 5. Aturan & Guardrail di Balik Layar

- **Daftar libur nasional tidak terisi sendiri,** karena keputusannya terbit setiap tahun dan kadang direvisi.
- **Menempel ulang daftar yang sama aman.** Tanggal yang sudah ada diperbarui, bukan digandakan.
- **Hak cuti otomatis bawaannya mati.** Selama mati, jatahnya harus dibagikan sendiri.
- **Sisa cuti tahun lalu hanya terbawa bila diizinkan** di **Kebijakan SDM**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Ada baris yang tidak terbaca | Format tanggalnya tidak umum | Tulis seperti **1 Januari 2027 Tahun Baru** |
| Pemerintah menambah cuti bersama di tengah tahun | Keputusannya direvisi | Tempel tanggal tambahannya saja lewat **Isi Hari Libur** |
| Karyawan tidak bisa mengajukan cuti tahunan | Jatah tahun barunya belum diberikan | Kerjakan langkah 5 |
| Toko atau gudang tetap buka di tanggal merah | Jadwalnya berbeda | Biarkan liburnya tercatat, lalu atur orang yang masuk lewat jadwal shift dan lembur |

## 7. Checklist Selesai dengan Benar

- [ ] Semua tanggal merah tahun depan tampil di **Libur Perusahaan**.
- [ ] Satu karyawan contoh sudah punya jatah cuti tahun baru.
- [ ] Perlakuan cuti bersama sudah diumumkan.
