---
id: HRG-L2-11
title: "Nilai kinerja yang bisa dijelaskan asal angkanya"
summary: "Sebagian nilai terisi sendiri dari pekerjaan yang tercatat, sisanya diisi penilai, dan yang datanya kurang ditahan."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L2
category: variation
modules: [clickerp_hcm_growth, clickerp_appraisals]
menu_paths:
  - "Appraisal ▸ Appraisal"
  - "Appraisal ▸ Konfigurasi ▸ Templat Appraisal"
  - "Karyawan ▸ Keahlian dan Pelatihan ▸ Pelatihan"
deep_links:
  - label: "Buka penilaian"
    url: "/odoo/action-clickerp_appraisals.action_appraisal"
    required_permissions: [base.group_user]
  - label: "Buka pelatihan"
    url: "/odoo/action-clickerp_hcm_growth.action_training"
    required_permissions: [hr.group_hr_user]
tags: [penilaian, kinerja, bobot, bukti, rencana pelatihan]
required_permissions: [hr.group_hr_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Templat penilaian yang sudah punya Indikator Berbobot, dan satu karyawan dengan atasan."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: ["Konfirmasi", "Tandai Selesai", "Rencanakan"]
evidence_files:
  - addons/clickerp_hcm_growth/models/review.py
  - addons/clickerp_hcm_growth/models/training.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | Atasan sebagai penilai, dan karyawannya sendiri |
| **Dipakai saat** | Masa penilaian, misalnya tiap enam bulan |
| **Yang harus sudah ada** | Templat dengan indikator yang jumlah bobotnya 100% |
| **Hasil akhir** | Nilai dengan bukti tiap barisnya, dan rencana pelatihan |

## 2. Skenario Lapangan

Seorang karyawan bertanya mengapa nilainya 78. Atasannya hanya bisa menjawab "menurut pengamatan saya", dan pembicaraannya berhenti di situ.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu penilaian yang sedang berjalan, lalu buka tab **Nilai Berbobot**.
2. Kalikan nilai tiap baris dengan bobotnya, lalu cocokkan jumlahnya dengan **Nilai Akhir**.

**Perbarui Angka** aman dipakai berlatih. Isian penilai tidak ikut berubah.

## 4. Langkah Penyelesaian & Titik Estafet

1. Sekali di awal, isi **Indikator Berbobot** di templatnya.
2. Buat penilaiannya, lalu klik **Konfirmasi**. Angka dari pekerjaan, sasaran, penjualan, dan layanan terisi sendiri.
3. **Atasan** mengisi baris perilaku dan kemampuan di tab **Nilai Berbobot**.
4. Bahas hasilnya bersama karyawan, lalu klik **Tandai Selesai**.
5. Klik **Buat Rencana Pelatihan**, periksa isinya, lalu klik **Rencanakan**.

> **Estafet ke Atasan:** hasil pelatihannya kembali ke data karyawan dan tampil di **Perjalanan**.

## 5. Aturan & Guardrail di Balik Layar

- **Data yang kurang tidak dianggap nol.** Barisnya tertulis **Belum Ada Data** atau **Contoh Terlalu Sedikit**, dan nilai akhirnya ditahan.
- **Waktu menunggu orang lain** disebut terpisah dari waktu mengerjakan.
- **Menyesuaikan nilai** perlu hak khusus dan alasan. Nilai asalnya tetap tersimpan.
- **Nilai ini bahan pertimbangan,** bukan satu-satunya dasar promosi atau pemutusan kerja.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Nilai akhirnya kosong | Ada baris yang datanya belum cukup | Baca kolom **Data**, lengkapi, lalu klik **Perbarui Angka** |
| Templat ditolak saat disimpan | Jumlah bobotnya bukan 100% | Sesuaikan bobotnya |
| Penjualan tidak terisi | Bulannya belum utuh atau belum punya target | Isi targetnya di Laporan Penjualan |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap baris punya nilai dan bukti.
- [ ] Karyawan sudah membahas hasilnya dengan atasan.
- [ ] Hal yang paling lemah sudah punya rencana pelatihan.
