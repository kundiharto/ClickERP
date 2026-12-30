---
id: HRG-L2-10
title: "Dokumen karyawan diperbarui sebelum masa berlakunya habis"
summary: "Kontrak dan sertifikat yang hampir habis muncul lebih dulu, dan versi lamanya tetap tersimpan."
primary_role: hr-ga
related_roles: [manajer-direksi]
department: "SDM"
level: L2
category: variation
modules: [clickerp_hcm]
menu_paths:
  - "Karyawan ▸ Berkas dan Aset ▸ Dokumen"
deep_links:
  - label: "Buka dokumen karyawan"
    url: "/odoo/action-clickerp_hcm.action_document"
    required_permissions: [hr.group_hr_user]
tags: [dokumen, kontrak, sertifikat, masa berlaku, pengingat]
required_permissions: [hr.group_hr_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Dokumen berstatus Segera Habis di Karyawan ▸ Berkas dan Aset ▸ Dokumen."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 4
automation_potential: none
friction_refs: []
key_buttons: ["Perbarui"]
evidence_files:
  - addons/clickerp_hcm/models/document.py
  - addons/clickerp_hcm/models/reminder.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | Atasan, untuk memutuskan kontraknya diperpanjang atau tidak |
| **Dipakai saat** | Ada dokumen berstatus **Segera Habis** atau **Habis** |
| **Yang harus sudah ada** | Dokumen lamanya, lengkap dengan tanggal berlakunya |
| **Hasil akhir** | Versi baru berlaku, dan versi lama tetap bisa dibuka |

## 2. Skenario Lapangan

Kontrak seorang karyawan habis tanggal 10. Tidak ada yang ingat sampai tanggal 15, padahal ia tetap bekerja setiap hari tanpa kontrak yang berlaku.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Karyawan ▸ Berkas dan Aset ▸ Dokumen**.
2. Urutkan menurut **Berlaku Sampai**, lalu buka yang paling dekat.

Jangan mengklik **Perbarui** dari latihan ini, karena versi barunya langsung dibuat.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Karyawan ▸ Berkas dan Aset ▸ Dokumen**, lalu klik dokumen yang **Segera Habis**.
2. Tanyakan keputusannya ke atasan karyawannya.
3. Klik **Perbarui**. Versi barunya terbuka, dengan jenis dan nomor yang sudah terisi.
4. Isi **Berlaku Sampai** yang baru, lalu unggah berkasnya.

> **Estafet ke Karyawan:** dokumen yang boleh dilihat karyawannya tampil di kartu **Dokumen Saya**, di halaman **Kepegawaian Saya**.

## 5. Aturan & Guardrail di Balik Layar

- **Pengingatnya bertahap.** Bawaannya 60, 30, dan 7 hari sebelum habis, dan bisa diubah di **Kebijakan SDM** atau untuk satu jenis dokumen saja.
- **Versi lama tidak tertimpa.** Tombol **Versi Lama** di kanan atas membukanya.
- **Dokumen medis dibatasi.** Hanya orang yang ditunjuk di Kebijakan SDM yang bisa membukanya, dan setiap pembukaan tercatat.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Statusnya **Belum Lengkap** | Tanggal berlakunya kosong, jadi tidak akan diingatkan | Isi **Berlaku Sampai** |
| Tidak ada pengingat | Jenis dokumennya tidak punya masa berlaku | Nyalakan **Punya Masa Berlaku** di Jenis Dokumen |
| Kontraknya tidak diperpanjang | Karyawannya akan keluar | Buat rencana keluarnya di **Masuk dan Keluar ▸ Keluar Kerja** |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada dokumen berstatus **Habis** milik karyawan yang masih bekerja.
- [ ] Versi barunya punya tanggal dan berkas.
