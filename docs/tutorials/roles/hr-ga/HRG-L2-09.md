---
id: HRG-L2-09
title: "Rekening gaji berganti setelah diperiksa orang kedua"
summary: "Pengajuan ganti rekening dicocokkan dulu oleh orang lain, dan gaji tetap masuk ke rekening lama sampai disetujui."
primary_role: hr-ga
related_roles: [finance]
department: "SDM"
level: L2
category: variation
modules: [clickerp_hcm]
menu_paths:
  - "Kepegawaian Saya"
  - "Karyawan ▸ Berkas dan Aset ▸ Perubahan Rekening"
deep_links:
  - label: "Buka perubahan rekening"
    url: "/odoo/action-clickerp_hcm.action_bank_change"
    required_permissions: [account.group_account_manager, hr.group_hr_user]
  - label: "Buka Kepegawaian Saya"
    url: "/odoo/kepegawaian-saya"
    required_permissions: [base.group_user]
tags: [rekening, gaji, ganti bank, persetujuan]
required_permissions: [hr.group_hr_user, account.group_account_manager]
visibility: role_restricted
status: verified
sandbox_anchor: "Pengajuan di Karyawan ▸ Berkas dan Aset ▸ Perubahan Rekening."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: ["Ajukan", "Setujui", "Tolak"]
evidence_files:
  - addons/clickerp_hcm/models/bank_change.py
  - addons/clickerp_hcm/models/secret_char.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Karyawan atau Staf SDM yang mengajukan |
| **Dibantu oleh** | Manajer SDM atau Manajer Keuangan, untuk memeriksa |
| **Dipakai saat** | Karyawan pindah bank atau nomor rekeningnya salah |
| **Yang harus sudah ada** | Nama bank, nomor, dan nama pemilik rekeningnya |
| **Hasil akhir** | Gaji berikutnya masuk ke rekening baru yang sudah dicocokkan |

## 2. Skenario Lapangan

Bagian SDM menerima pesan dari nomor yang mengaku karyawan: rekeningnya sudah ganti. Nomornya langsung diubah menjelang gajian.

Karyawan yang sebenarnya tidak pernah mengirim pesan itu, dan gajinya terkirim ke orang lain.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kepegawaian Saya**, lalu klik **Ganti Rekening Gaji** di kartu **Data Diri**.
2. Perhatikan **Rekening Sekarang**: nomornya hanya tampil empat angka terakhir.

Tutup tanpa menyimpan bila hanya berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Karyawan** membuka **Kepegawaian Saya**, lalu mengklik **Ganti Rekening Gaji**.
2. Isi nama bank dan nomor rekening barunya. Lampirkan buktinya bila ada, lalu klik **Ajukan**.
3. **Pemeriksa** membuka pengajuannya dari pemberitahuan atau dari **Karyawan ▸ Berkas dan Aset ▸ Perubahan Rekening**.
4. Klik ikon mata untuk melihat nomornya. Hubungi karyawannya lewat nomor yang sudah dikenal, lalu cocokkan.
5. Klik **Setujui**. Untuk menolak, isi **Alasan Ditolak**, lalu klik **Tolak**.

> **Estafet ke Penggajian:** setelah disetujui, rekening di data karyawan langsung berganti dan dipakai pay run berikutnya.

## 5. Aturan & Guardrail di Balik Layar

- **Pengaju dan pemilik rekening tidak bisa menyetujui**, walaupun ia Manajer SDM atau Manajer Keuangan.
- **Rekening lama tetap dipakai** selama pengajuannya belum disetujui.
- **Setiap nomor yang dibuka tercatat** di Jejak Akses.
- **Aturannya bisa disesuaikan** di **Kebijakan SDM**, tab **Rekening**: siapa yang memeriksa, dan apakah bukti rekening wajib.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pengajuannya tidak bisa dikirim | Belum ada orang lain yang boleh memeriksa | Tambahkan pemeriksanya di Kebijakan SDM |
| Karyawan merasa tidak mengajukan | Akunnya mungkin dipakai orang lain | Tolak pengajuannya, lalu minta Administrator mengganti sandi akunnya |
| File transfer sudah dibuat dengan rekening lama | Persetujuannya terlambat | Beri tahu Keuangan sebelum berkasnya diunggah ke bank |

## 7. Checklist Selesai dengan Benar

- [ ] Karyawannya sudah dihubungi lewat nomor yang dikenal.
- [ ] Status pengajuannya **Disetujui** atau **Ditolak**, tidak menggantung sampai hari gajian.
- [ ] Rekening di data karyawan sudah yang baru.
