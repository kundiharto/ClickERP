---
id: HRG-L4-01
title: "Periksa siapa mengubah data gaji lewat Jejak Audit"
summary: "Temukan siapa mengubah gaji, PTKP, penyesuaian, isi slip, atau tarif, beserta nilai lama dan barunya."
primary_role: hr-ga
related_roles: [manajer-direksi, finance]
department: "SDM"
level: L4
category: control_strategy
modules: [clickerp_payroll]
menu_paths:
  - "Payroll ▸ Laporan ▸ Log ▸ Jejak Audit"
deep_links:
  - label: "Buka Jejak Audit"
    url: "/odoo/action-clickerp_payroll.action_audit_trail"
    required_permissions: [clickerp_payroll.group_payroll_manager]
tags: [jejak audit, perubahan gaji, pemeriksaan, tarif]
required_permissions: [clickerp_payroll.group_payroll_manager]
visibility: management_only
status: verified
sandbox_anchor: "Riwayat perubahan 2026 di Payroll ▸ Laporan ▸ Log ▸ Jejak Audit."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 4
automation_potential: none
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_payroll/views/report_views.xml
  - addons/clickerp_payroll/models/audit.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer SDM |
| **Dibantu oleh** | Keuangan, untuk mencocokkan slip dengan uang yang dibayar |
| **Dipakai saat** | Angka slip berbeda dari bulan lalu, atau pemeriksaan sebelum gaji disahkan |
| **Yang harus sudah ada** | Nama karyawan atau perkiraan tanggal perubahannya |
| **Hasil akhir** | Diketahui apa yang berubah, dari berapa ke berapa, oleh siapa, dan kapan |

## 2. Skenario Lapangan

Gaji bersih seorang staf gudang naik dari bulan lalu. Tidak ada yang ingat komponen mana yang diubah. Tanpa catatan, pemeriksaannya berubah menjadi saling bertanya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Payroll ▸ Laporan ▸ Log ▸ Jejak Audit**.
2. Klik saringan **Data Karyawan**, lalu baca kolom **Perubahan**.

Layar ini hanya bisa dibaca, jadi aman dipakai berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Payroll ▸ Laporan ▸ Log ▸ Jejak Audit**.
2. Ketik nama karyawannya di kotak pencarian, lalu tekan Enter. Saringan **Nilai yang Berubah** sudah menyala, jadi catatan rutin tidak ikut tampil.
3. Baca kolom **Perubahan**: nilai lama di kiri panah, nilai baru di kanannya. Kolom **Oleh** menyebut siapa yang mengubahnya. Klik **Buka** untuk melihat datanya.
4. Bila semua karyawan ikut berubah, hapus namanya dan klik saringan **Tarif**. Perubahan tarif pajak atau BPJS mengenai semua slip.

> **Estafet ke Keuangan:** bila perubahannya keliru dan slipnya sudah disahkan, sebutkan nomor slipnya supaya pembayarannya ditahan sampai slip koreksinya selesai.

## 5. Aturan & Guardrail di Balik Layar

- **Yang tercatat:** gaji, PTKP, dan data kontrak; penyesuaian; pay run; tarif; serta setiap baris slip, input, dan hari kerja yang ditambah, diubah, atau dihapus orang.
- **Perhitungan sistem tidak dicatat sebagai perubahan manual.** Menekan **Hitung** mengganti isi slip, tetapi bukan perbuatan yang perlu diperiksa.
- **Catatannya tidak bisa diubah dari layar ini**, dan menunya hanya untuk Manajer SDM.
- **Membuka data pribadi** seperti KTP dan rekening dicatat terpisah di **Jejak Akses Data Pribadi**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Perubahan baris slip lama tidak ada | Perubahan manual baru dicatat sejak 27 Desember 2026 | Bandingkan slipnya dengan bulan sebelumnya |
| Slipnya tidak ada di daftar | Slipnya dihapus, dan catatannya ikut terhapus. Penyesuaian yang dihapus tetap tercatat dengan nama karyawannya | Minta Administrator memeriksa cadangan. Biasakan **Batalkan** atau **Selesai**, bukan hapus |
| Tarif panjang hanya tampil sebagian | Yang ditampilkan hanya bagian yang berbeda | Klik **Buka** untuk melihat seluruh tarifnya |
| Kolom **Oleh** berisi ClickBot | Perubahannya dari pembaruan aplikasi atau tugas terjadwal | Tanyakan kepada Administrator kapan aplikasi diperbarui |

## 7. Checklist Selesai dengan Benar

- [ ] Nilai lama, nilai baru, dan orangnya sudah jelas.
- [ ] Alasannya sudah ditanyakan kepada orang yang mengubah.
- [ ] Perubahan yang keliru sudah dibetulkan, dan slipnya dihitung ulang atau dikoreksi.
