---
id: HRG-L3-04
title: "Karyawan keluar dengan pekerjaan, aset, dan akun yang beres"
summary: "Pekerjaan yang ditinggalkan dipindai dulu, dialihkan ke penerusnya, lalu akunnya berhenti sendiri sesudah hari terakhir."
primary_role: hr-ga
related_roles: [it-markom, manajer-direksi]
department: "SDM"
level: L3
category: edge_case
modules: [clickerp_hcm, clickerp_ownership]
menu_paths:
  - "Karyawan ▸ Masuk dan Keluar ▸ Keluar Kerja"
  - "Karyawan ▸ Berkas dan Aset ▸ Serah Terima Aset"
deep_links:
  - label: "Buka rencana keluar"
    url: "/odoo/action-clickerp_hcm.action_offboarding"
    required_permissions: [hr.group_hr_user]
  - label: "Buka serah terima aset"
    url: "/odoo/action-clickerp_hcm.action_handover"
    required_permissions: [hr.group_hr_user]
tags: [resign, keluar kerja, serah terima, aset, akun]
required_permissions: [hr.group_hr_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Rencana di Karyawan ▸ Masuk dan Keluar ▸ Keluar Kerja."
last_verified_at: "2026-12-26"
friction_level: smooth
current_step_count: 7
automation_potential: none
friction_refs: []
key_buttons: ["Lanjut", "Jadwalkan Keluar", "Catat Kembali"]
evidence_files:
  - addons/clickerp_hcm/models/offboarding.py
  - addons/clickerp_hcm/models/asset.py
  - addons/clickerp_hcm/models/departure.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf SDM |
| **Dibantu oleh** | Atasannya sebagai penerima serah terima, IT untuk aset |
| **Dipakai saat** | Karyawan mengundurkan diri, kontraknya tidak diperpanjang, atau diberhentikan |
| **Yang harus sudah ada** | Tanggal hari terakhir dan nama penerima pekerjaannya |
| **Hasil akhir** | Pekerjaannya punya pemilik baru, asetnya kembali, dan akunnya berhenti tepat waktu |

## 2. Skenario Lapangan

Seorang sales keluar. Seminggu kemudian pelanggan bertanya soal penawaran yang tidak pernah dijawab, dan laptopnya belum ada yang menagih.

Semuanya tercatat atas nama akun yang sudah mati, jadi tidak muncul di daftar kerja siapa pun.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Karyawan ▸ Masuk dan Keluar ▸ Keluar Kerja**, lalu buka satu rencana.
2. Baca daftar **Pekerjaan yang Ditinggalkan**. Yang jumlahnya nol tampil pudar.

Rencana yang masih **Disiapkan** belum mengubah apa pun pada karyawannya. Jangan mengklik **Jadwalkan Keluar** dari latihan ini.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka data karyawannya, lalu klik **Proses Keluar**.
2. Isi alasan, hari terakhir, dan penerima serah terimanya. Klik **Lanjut**.
3. Periksa pekerjaan yang ditemukan. Klik **Alihkan** per baris, **Biarkan** bila memang tidak perlu, atau **Alihkan Semua yang Belum**.
4. Klik **Lanjut**. Periksa aset yang masih dipegang dan akun yang akan berakhir.
5. Klik **Lanjut**, tinjau semuanya, lalu klik **Jadwalkan Keluar**.
6. Saat asetnya kembali, buka **Karyawan ▸ Berkas dan Aset ▸ Serah Terima Aset**. Isi kondisinya, lalu klik **Catat Kembali**.
7. Menjelang hari terakhir, klik **Pindai Ulang** untuk melihat pekerjaan yang baru muncul.

> **Estafet ke Penerima:** pekerjaan yang dialihkan langsung berpindah ke namanya. Minta karyawan yang keluar menjelaskan yang masih berjalan sebelum hari terakhirnya.

## 5. Aturan & Guardrail di Balik Layar

- **Akun masuknya berhenti sehari sesudah hari terakhir**, walaupun asetnya belum kembali.
- **Aset yang belum kembali menahan penyelesaian**, bukan menahan penutupan akun. Manajer SDM boleh melepasnya dengan menulis alasan.
- **Pekerjaan yang jumlahnya tidak diketahui ditulis Tidak Tersedia**, bukan nol. Percakapan WhatsApp termasuk di sini dan perlu diperiksa di OmniCRM.
- **Aturannya bisa disesuaikan** di **Kebijakan SDM**, tab **Keluar Kerja**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Orangnya batal keluar | Rencananya sudah dijadwalkan | Klik **Batalkan**. Pekerjaan yang sudah dialihkan perlu dikembalikan sendiri |
| Statusnya tidak juga **Selesai** | Masih ada aset yang dipegang | Catat pengembaliannya, atau minta Manajer SDM melepasnya |
| Penerimanya juga keluar | Penerusnya salah pilih | Buat rencana keluar untuk penerimanya dan alihkan lagi |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada baris pekerjaan yang masih **Belum**.
- [ ] Semua asetnya **Kembali**, atau dilepas dengan alasan.
- [ ] Gaji terakhirnya masuk pay run. Lihat [gaji terakhir karyawan yang keluar](/help/HRG-L3-02).
