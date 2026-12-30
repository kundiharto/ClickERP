---
id: HRG-L2-12
title: "Keahlian penting tidak bergantung pada satu orang"
summary: "Keahlian yang hanya dikuasai satu orang terlihat lebih dulu, lalu dilatihkan ke orang yang bebannya masih longgar."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L2
category: variation
modules: [clickerp_hcm_growth]
menu_paths:
  - "Karyawan ▸ Keahlian dan Pelatihan ▸ Peta Keahlian"
  - "Karyawan ▸ Keahlian dan Pelatihan ▸ Pelatihan"
  - "Kinerja ▸ Tim ▸ Radar Beban"
deep_links:
  - label: "Buka peta keahlian"
    url: "/odoo/action-clickerp_hcm_growth.action_skill"
    required_permissions: [hr.group_hr_user]
  - label: "Buka pelatihan"
    url: "/odoo/action-clickerp_hcm_growth.action_training"
    required_permissions: [hr.group_hr_user]
  - label: "Buka radar beban"
    url: "/odoo/action-clickerp_hcm_growth.action_workload"
    required_permissions: [clickerp_performance.group_kpi_org, clickerp_performance.group_kpi_team]
tags: [keahlian, pelatihan, beban kerja, cadangan orang]
required_permissions: [hr.group_hr_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Satu keahlian yang sudah tercatat pada seorang karyawan di Karyawan ▸ Keahlian dan Pelatihan ▸ Peta Keahlian."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: ["Siapkan Pelatihan", "Rencanakan", "Selesai"]
evidence_files:
  - addons/clickerp_hcm_growth/models/skill.py
  - addons/clickerp_hcm_growth/models/training.py
  - addons/clickerp_hcm_growth/models/workload.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | Atasan, untuk memilih siapa yang dilatih |
| **Dipakai saat** | Tiap bulan, atau sebelum orang kunci mengambil cuti panjang |
| **Yang harus sudah ada** | Keahlian karyawan sudah tercatat |
| **Hasil akhir** | Keahlian penting dikuasai cukup banyak orang |

## 2. Skenario Lapangan

Hanya satu orang yang bisa mengkalibrasi. Saat ia sakit dua minggu, semua pesanan kalibrasi berhenti.

## 3. Latihan Langsung di Data Sandbox 2026

1. Di **Peta Keahlian**, nyalakan **Penting bagi Usaha** pada satu keahlian, lalu baca kolom **Ketersediaan**.
2. Klik **Orangnya** untuk melihat siapa yang menguasainya.

Matikan lagi tandanya setelah selesai berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Peta Keahlian**, lalu nyalakan **Penting bagi Usaha** pada keahlian yang menentukan pekerjaan.
2. Cari yang tertulis **Hanya Satu Orang**, lalu klik **Latih**.
3. **Atasan** membuka **Radar Beban** untuk memilih peserta yang bebannya masih longgar.
4. Isi peserta dan tanggalnya, lalu klik **Rencanakan**.
5. Sesudah pelatihan, isi hasil tiap peserta, lalu klik **Selesai**.

> **Estafet ke Atasan:** jumlah yang menguasai bertambah sendiri. Beri pesertanya pekerjaan nyata supaya keahliannya terpakai.

## 5. Aturan & Guardrail di Balik Layar

- **Hanya yang lulus** yang tingkat keahliannya naik. Pelatihan tidak pernah menurunkan tingkat.
- **Selesai ditolak** selama masih ada peserta tanpa hasil.
- **Penilaian diri sendiri** tidak dihitung sebagai dinilai orang lain.
- **Radar Beban** adalah petunjuk pekerjaan, bukan penilaian kesehatan atau kemauan seseorang.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Yang menguasai tertulis nol, padahal ada orangnya | Keahliannya belum tercatat atau tingkatnya di bawah batas siap | Lengkapi di data karyawannya |
| Indeks beban kosong | Data pekerjaannya belum cukup | Tanyakan langsung ke atasannya |
| Sertifikatnya sudah habis | Tidak dihitung lagi sebagai menguasai | Buat pelatihan baru, lalu isi masa berlakunya |

## 7. Checklist Selesai dengan Benar

- [ ] Keahlian yang menentukan pekerjaan sudah ditandai penting.
- [ ] Tidak ada lagi yang tertulis **Hanya Satu Orang** tanpa rencana pelatihan.
- [ ] Hasil semua peserta sudah terisi.
