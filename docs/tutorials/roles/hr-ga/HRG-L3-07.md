---
id: HRG-L3-07
title: "Memberi surat peringatan yang adil dan bisa dibuktikan"
summary: "Catat teguran sampai SP3 beserta kejadian, bukti, dan masa berlakunya, supaya tidak menjadi sengketa."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L3
category: edge_case
modules: [clickerp_hcm_growth]
menu_paths:
  - "Karyawan ▸ Berkas dan Aset ▸ Penghargaan dan Peringatan"
  - "Karyawan ▸ Manajemen"
deep_links:
  - label: "Buka Penghargaan dan Peringatan"
    url: "/odoo/action-clickerp_hcm_growth.action_note"
    required_permissions: [hr.group_hr_user]
  - label: "Buka Karyawan"
    url: "/odoo/employees"
    required_permissions: [hr.group_hr_user]
tags: [surat peringatan, sp1, sp2, sp3, teguran, pelanggaran, disiplin]
required_permissions: [hr.group_hr_user]
visibility: role_restricted
status: verified
sandbox_anchor: null
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: none
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_hcm_growth/models/journey.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | Atasannya, yang melaporkan kejadian dan buktinya |
| **Dipakai saat** | Ada pelanggaran yang perlu dicatat resmi |
| **Yang harus sudah ada** | Kejadian yang jelas tanggalnya, dan penjelasan dari karyawannya |
| **Hasil akhir** | Peringatannya tercatat, dibaca orangnya, dan punya tanggal berakhir |

## 2. Skenario Lapangan

Seorang karyawan berkali-kali mangkir. Atasannya sudah menegur tiga kali, semuanya lewat obrolan.

Saat diberhentikan, ia berkata tidak pernah diperingatkan. Perusahaan tidak punya satu pun catatan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penghargaan dan Peringatan ▸ Baru**, pilih **Jenis** peringatan, lalu lihat pilihan **Tingkat** dan **Berlaku Sampai**.
2. **Tinggalkan tanpa menyimpan.** Catatan yang tersimpan langsung bisa dibaca oleh orangnya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Kumpulkan faktanya: tanggal, kejadian, dan buktinya, misalnya data absensi atau laporan pelanggan.
2. **Dengarkan dulu penjelasan karyawannya,** bersama atasannya.
3. Buka **Penghargaan dan Peringatan ▸ Baru**. Isi karyawan dan **Tentang**, lalu pilih jenis **Peringatan**.
4. Pilih **Tingkat**: **Teguran lisan**, **Surat Peringatan 1**, **2**, atau **3**. Isi tanggal dan **Berlaku Sampai**.
5. Tulis kejadian dan kesepakatan perbaikannya di penjelasan. Unggah surat yang sudah ditandatangani di **Berkas**, lalu simpan.
6. Sampaikan langsung kepada orangnya, lalu jadwalkan pertemuan untuk melihat perbaikannya.

> **Estafet ke pimpinan:** Surat Peringatan 3 dan pemberhentian jangan diputuskan SDM sendiri. Minta keputusan tertulis lebih dulu.

## 5. Aturan & Guardrail di Balik Layar

- **Orangnya, atasannya, dan direksi bisa membaca catatan ini.** Tulis kejadiannya, bukan kesan tentang orangnya.
- **Rekan kerja dan manajer bagian lain tidak bisa membacanya.**
- **Catatannya masuk ke Perjalanan** di data karyawan, menurut tanggalnya.
- **Aplikasi tidak menaikkan tingkatnya sendiri** dan tidak mengingatkan saat masa berlakunya habis.
- **Masa berlaku dan urutan peringatan mengikuti peraturan perusahaan dan undang-undang.** Umumnya enam bulan. Pastikan sebelum menerbitkan SP3.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Karyawannya menolak menandatangani | Tidak setuju dengan isinya | Catat penolakannya di penjelasan, sebutkan saksinya, dan simpan suratnya |
| Peringatan sebelumnya sudah habis masa berlakunya | Kejadian barunya jauh setelahnya | Mulai lagi dari tingkat yang sesuai, jangan langsung melanjutkan |
| Salah memilih karyawan | Namanya mirip | Hapus segera, lalu beri tahu orang yang sempat menerimanya |
| Masalahnya kinerja, bukan pelanggaran | Targetnya tidak tercapai | Pakai penilaian kinerja dan rencana perbaikan, bukan surat peringatan |

## 7. Checklist Selesai dengan Benar

- [ ] Surat yang ditandatangani terunggah di **Berkas**.
- [ ] **Berlaku Sampai** terisi.
- [ ] Tanggal pertemuan berikutnya sudah disepakati.
