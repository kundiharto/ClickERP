---
id: HRG-L1-04
title: "Karyawan baru siap bekerja di hari pertamanya"
summary: "Daftar langkah dibuat sendiri begitu karyawannya dicatat, dan langkah yang datanya sudah lengkap selesai sendiri."
primary_role: hr-ga
related_roles: [it-markom, manajer-direksi]
department: "SDM"
level: L1
category: daily_ops
modules: [clickerp_hcm, hr]
menu_paths:
  - "Karyawan ▸ Masuk dan Keluar ▸ Masuk Kerja"
deep_links:
  - label: "Buka daftar masuk kerja"
    url: "/odoo/action-clickerp_hcm.action_onboarding"
    required_permissions: [hr.group_hr_user]
tags: [karyawan baru, masuk kerja, kontrak, akun, aset]
required_permissions: [hr.group_hr_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Daftar berstatus Berjalan di Karyawan ▸ Masuk dan Keluar ▸ Masuk Kerja."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: ["Selesaikan"]
evidence_files:
  - addons/clickerp_hcm/models/onboarding.py
  - addons/clickerp_hcm/models/policy.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | IT untuk akun, atasan untuk perkenalan dan peralatan |
| **Dipakai saat** | Ada orang yang mulai bekerja |
| **Yang harus sudah ada** | Data karyawannya di menu Karyawan |
| **Hasil akhir** | Identitas, jabatan, kontrak, akun, dan asetnya beres sebelum target selesai |

## 2. Skenario Lapangan

Karyawan baru datang hari Senin. Akunnya belum ada, laptopnya belum disiapkan, dan kontraknya belum bertanggal. Tiap bagian mengira bagian lain sudah mengurusnya.

Daftar di kertas tidak menolong, karena tidak ada yang tahu langkah mana yang sudah dikerjakan orang lain.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Karyawan ▸ Masuk dan Keluar ▸ Masuk Kerja**. Daftarnya langsung berisi yang masih berjalan.
2. Klik satu baris. Lihat kolom **Yang Belum** di tiap langkah: isinya menyebut data yang masih kurang.

Latihan ini hanya membaca. Jangan mengklik **Batalkan**, karena daftarnya berhenti untuk semua orang.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buat karyawannya di **Karyawan**. Daftar masuk kerjanya terbentuk sendiri.
2. Buka **Karyawan ▸ Masuk dan Keluar ▸ Masuk Kerja**, lalu klik namanya.
3. Klik **Kerjakan** di langkah yang belum selesai. Layar yang perlu diisi langsung terbuka.
4. Isi datanya, lalu kembali. Langkahnya selesai sendiri bila datanya sudah lengkap. Langkah yang tidak bisa diperiksa dari data ditandai lewat **Tandai Selesai**.
5. Setelah tidak ada lagi yang **Belum**, klik **Selesaikan**.

> **Estafet ke Atasan:** tab **Naskah Perkenalan** berisi kalimat perkenalan yang bisa disalin ke grup kerja. Isinya hanya nama, jabatan, dan departemen, tanpa data pribadi.

## 5. Aturan & Guardrail di Balik Layar

- **Langkah wajib tidak bisa dilewati.** Yang tidak wajib bisa, asalkan kolom **Alasan Dilewati** diisi.
- **Langkahnya bisa berbeda** untuk tiap departemen dan jabatan. Pengaturannya di **Karyawan ▸ Konfigurasi ▸ Kebijakan SDM**, tab **Masuk Kerja**.
- **Target selesainya** dihitung dari tanggal mulai, mengikuti pengaturan yang sama.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Langkahnya tetap **Belum** padahal sudah diisi | Ada data lain yang masih kurang | Baca kolom **Yang Belum** |
| Daftarnya tidak terbentuk | Pembuatan otomatis dimatikan di Kebijakan SDM | Buka karyawannya, klik ikon titik tiga di sebelah namanya, lalu pilih **Buat Daftar Masuk Kerja** |
| Orangnya batal bergabung | Tidak ada yang perlu dilanjutkan | Klik **Batalkan**, lalu arsipkan karyawannya |

## 7. Checklist Selesai dengan Benar

- [ ] Semua langkah wajib berstatus selesai.
- [ ] Setiap langkah yang dilewati punya alasan.
- [ ] Karyawannya bisa masuk dengan akunnya sendiri.
