---
id: HRG-L2-13
title: "Pelamar dinilai dengan kriteria yang sama sampai masuk kerja"
summary: "Tiap pewawancara mengisi lembarnya sendiri, lalu pelamar yang diterima menjadi karyawan tanpa diketik ulang."
primary_role: hr-ga
related_roles: [manajer-direksi, it-markom]
department: "SDM"
level: L2
category: variation
modules: [clickerp_hcm_recruit, clickerp_hcm]
menu_paths:
  - "Perekrutan ▸ Lamaran ▸ Semua Aplikasi"
  - "Perekrutan ▸ Lamaran ▸ Lembar Wawancara"
deep_links:
  - label: "Buka lamaran"
    url: "/odoo/recruitment-applications"
    required_permissions: [hr_recruitment.group_hr_recruitment_interviewer, hr_recruitment.group_hr_recruitment_user]
  - label: "Buka lembar wawancara"
    url: "/odoo/action-clickerp_hcm_recruit.action_scorecard"
    required_permissions: [hr_recruitment.group_hr_recruitment_interviewer, hr_recruitment.group_hr_recruitment_user]
tags: [perekrutan, wawancara, pelamar, penawaran, karyawan baru]
required_permissions: [hr_recruitment.group_hr_recruitment_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Satu lamaran di tahap wawancara, dengan pewawancara yang sudah dipilih."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: ["Kirim Penilaian"]
evidence_files:
  - addons/clickerp_hcm_recruit/models/applicant.py
  - addons/clickerp_hcm_recruit/models/scorecard.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM sebagai perekrut |
| **Dibantu oleh** | Atasan sebagai pewawancara, dan Admin IT untuk akunnya |
| **Dipakai saat** | Ada pelamar yang diwawancarai |
| **Yang harus sudah ada** | Lowongan, lamarannya, dan pewawancaranya |
| **Hasil akhir** | Karyawan baru dengan daftar langkah masuk kerja |

## 2. Skenario Lapangan

Tiga pewawancara menilai dengan ukuran masing-masing. Yang pertama bicara memengaruhi dua lainnya, dan sebulan kemudian tidak ada yang ingat mengapa orang itu diterima.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu lamaran di tahap wawancara, lalu klik **Isi Lembar Wawancara**.
2. Isi semua kriteria tanpa mengirimnya.

Lembar yang belum dikirim tidak terlihat oleh pewawancara lain.

## 4. Langkah Penyelesaian & Titik Estafet

1. Sekali di awal, isi **Kriteria Wawancara** di jabatannya. Bila kosong, dipakai empat kriteria umum.
2. **Tiap pewawancara** mengklik **Isi Lembar Wawancara**, menulis yang dikatakan atau dikerjakan pelamar, lalu mengklik **Kirim Penilaian**.
3. **Perekrut** membandingkan lembarnya, lalu memindahkan lamaran ke tahap **Penawaran**.
4. Di tab **Wawancara dan Penawaran**, isi gaji, tanggal mulai, dan jawaban pelamar.
5. Klik **Terima sebagai Karyawan**. Daftar langkah masuk kerjanya langsung terbuka.

> **Estafet ke Admin IT:** akun karyawan baru dibuat dari daftar langkah itu, sesuai perannya.

## 5. Aturan & Guardrail di Balik Layar

- **Tahap Penawaran terkunci** sampai lembar wawancara yang terkirim cukup jumlahnya.
- **Pewawancara tidak melihat gaji** yang ditawarkan.
- **Tidak ada yang ditolak otomatis,** berapa pun nilainya.
- **Diklik dua kali** tetap menghasilkan satu karyawan.
- **Kontraknya mulai pada tanggal yang disetujui pelamar**, dan atasannya diisi dari kepala departemen. Yang masih kosong disebut di data karyawannya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Lamaran tidak bisa dipindah ke **Penawaran** | Lembar wawancaranya belum cukup | Minta pewawancara mengirim lembarnya |
| Penilaian tidak bisa dikirim | Ada kriteria atau saran yang kosong | Lengkapi, lalu kirim lagi |
| Pelamar mundur | Bukan ditolak perusahaan | Klik **Tolak**, lalu pilih alasan yang berarti mundur |

## 7. Checklist Selesai dengan Benar

- [ ] Semua pewawancara sudah mengirim lembarnya.
- [ ] Karyawan barunya punya daftar langkah masuk kerja.
- [ ] Peringatan **Belum siap digaji** di datanya sudah hilang sebelum gajian pertama.
