---
id: HRG-L2-17
title: "Membuka lowongan sampai lamaran pertama masuk"
summary: "Kebutuhannya disetujui dulu, lalu lowongannya tayang di situs dan lamarannya terkumpul di satu tempat."
primary_role: hr-ga
related_roles: [manajer-direksi, it-markom]
department: "SDM"
level: L2
category: variation
modules: [hr_recruitment, clickerp_hcm_recruit, clickerp_hcm_growth]
menu_paths:
  - "Kinerja ▸ Tim ▸ Tambahan Orang"
  - "Perekrutan ▸ Lamaran ▸ Berdasarkan Jabatan Kerja"
  - "Perekrutan ▸ Lamaran ▸ Semua Aplikasi"
deep_links:
  - label: "Buka Tambahan Orang"
    url: "/odoo/action-clickerp_hcm_growth.action_manpower"
    required_permissions: [clickerp_performance.group_kpi_org, clickerp_performance.group_kpi_team]
  - label: "Buka Jabatan Kerja"
    url: "/odoo/recruitment"
    required_permissions: [hr_recruitment.group_hr_recruitment_user]
  - label: "Buka Semua Lamaran"
    url: "/odoo/recruitment-applications"
    required_permissions: [hr_recruitment.group_hr_recruitment_interviewer, hr_recruitment.group_hr_recruitment_user]
tags: [lowongan, rekrutmen, karir, pelamar, iklan kerja, tambah orang]
required_permissions: [hr_recruitment.group_hr_recruitment_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Jabatan yang sudah punya lamaran."
last_verified_at: "2027-01-01"
friction_level: smooth
current_step_count: 7
automation_potential: none
friction_refs: []
key_buttons: ["Ajukan", "Setujui"]
evidence_files:
  - docs/modul/sdm.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | Atasan yang membutuhkan, dan pimpinan yang menyetujui |
| **Dipakai saat** | Ada posisi baru, atau pengganti orang yang keluar |
| **Yang harus sudah ada** | Alasan kebutuhannya, dan rentang gaji yang disetujui |
| **Hasil akhir** | Lowongannya tayang, dan setiap lamaran punya status |

## 2. Skenario Lapangan

Seorang manajer meminta tambahan teknisi lewat obrolan. SDM memasang iklan di media sosial.

Tiga puluh lamaran masuk ke WhatsApp. Dua minggu kemudian, ternyata anggarannya belum pernah disetujui.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Berdasarkan Jabatan Kerja** dan lihat jumlah lamaran di tiap jabatan.
2. Buka satu jabatan, lalu tab **Perincian**, **Ringkasan**, dan **Info lamaran**. Jangan menyalakan **Terpublikasi** saat latihan.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Atasan:** buka **Kinerja ▸ Tim ▸ Tambahan Orang ▸ Baru**. Isi jabatan, jumlah, dan alasannya, lalu klik **Ajukan**.

> **Estafet ke pimpinan:** permintaannya diputuskan orang lain, bukan pengajunya. Jumlah orang atau biayanya bisa ia kurangi sebelum menyetujui. Setelah **Setujui**, target lowongannya bertambah.

2. **SDM:** buka **Perekrutan ▸ Berdasarkan Jabatan Kerja ▸ Baru**, atau buka jabatan yang sudah ada.
3. Isi target, perekrut, departemen, dan **Para pewawancara**.
4. Tulis ringkasannya: tugas sehari-hari, syarat wajib, lokasi, dan cara melamar. Bedakan syarat wajib dari nilai tambah.
5. Nyalakan **Terpublikasi**. Klik **Pergi ke Website** dan baca halamannya seperti pelamar.
6. Bagikan alamat halaman itu di media sosial dan situs lowongan. **Jangan menerima lamaran lewat chat**, arahkan ke halaman itu.
7. Pantau di **Semua Aplikasi**, lalu lanjutkan ke [menilai pelamar](/help/HRG-L2-13).

## 5. Aturan & Guardrail di Balik Layar

- **Hanya SDM yang bisa membuat dan menayangkan lowongan.** Atasan mengajukan kebutuhannya.
- **Lamaran dari situs langsung masuk** ke jabatan yang dilamar.
- **Lamaran lewat email baru otomatis** bila email perusahaannya sudah tersambung. Selama belum, minta pelamar memakai situs.
- **Jangan menulis syarat yang tidak berhubungan dengan pekerjaannya,** misalnya status menikah.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Halamannya tidak bisa dibuka pelamar | Belum terpublikasi, atau situsnya hanya bisa dibuka dari kantor | Nyalakan **Terpublikasi**, lalu coba dari HP dengan internet lain |
| Tidak ada yang melamar | Syaratnya terlalu banyak | Sisakan tiga syarat wajib, dan sebutkan kisaran gajinya |
| Lamaran tetap datang lewat WhatsApp | Kebiasaan | Balas dengan alamat halamannya, atau SDM yang memasukkannya sendiri |
| Posisinya sudah terisi | Lowongannya masih tayang | Matikan **Terpublikasi**, lalu beri kabar ke semua pelamar |

## 7. Checklist Selesai dengan Benar

- [ ] Kebutuhannya disetujui sebelum lowongannya tayang.
- [ ] Halaman lowongannya terbuka dari HP di luar kantor.
- [ ] Setiap lamaran punya tahap dan penanggung jawab.
