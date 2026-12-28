---
id: HRG-L3-03
title: "Pesangon dan bukti potong pajak karyawan yang berhenti"
summary: "Hitung pesangon dari Keluar Kerja, minta persetujuan, bayar lewat tagihannya, lalu siapkan bukti potong pajaknya."
primary_role: hr-ga
related_roles: [finance]
department: "SDM"
level: L3
category: edge_case
modules: [clickerp_hcm_severance, clickerp_payroll_id, account]
menu_paths:
  - "Karyawan ▸ Masuk dan Keluar ▸ Hak Akhir"
  - "Payroll ▸ Laporan ▸ Rekap Pajak Tahunan"
  - "Keuangan & Akuntansi ▸ Vendor ▸ Tagihan"
deep_links:
  - label: "Buka Hak Akhir"
    url: "/odoo/action-clickerp_hcm_severance.action_severance"
    required_permissions: [clickerp_payroll.group_payroll_manager]
  - label: "Buka Rekap Pajak Tahunan"
    url: "/odoo/action-clickerp_payroll_id.action_tax_recap"
    required_permissions: [clickerp_payroll.group_payroll_manager]
  - label: "Buka Tagihan"
    url: "/odoo/vendor-bills"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [pesangon, bukti potong, pajak, karyawan keluar]
required_permissions: [clickerp_payroll.group_payroll_manager]
visibility: role_restricted
status: verified
sandbox_anchor: "Karyawan contoh dengan proses keluar yang sudah dijadwalkan."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 4
automation_potential: none
friction_refs: [FRIC-SEV-01]
key_buttons: []
evidence_files:
  - addons/clickerp_hcm_severance/models/severance.py
  - addons/clickerp_hcm_severance/data/rule_pp35.xml
  - addons/clickerp_payroll_id/models/tax_recap.py
  - addons/clickerp_payroll_id/views/tax_recap_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Manajer SDM | Menghitung hak akhirnya, mengajukan, dan membuat rekap pajak |
| Atasannya | Menyetujui atau menolak |
| Finance | Membayar tagihannya, lalu membuat bukti potong |

**Dipakai saat** karyawan berhenti dan menerima haknya. **Hasil akhirnya** pesangon dibayar sesuai alasan berhentinya, dan bukti potong diserahkan.

> Formulir bukti potong dibuat di Coretax. ClickERP menyiapkan angkanya. Pengali pesangon dan tarif pajaknya wajib diperiksa konsultan sebelum pembayaran pertama.

## 2. Skenario Lapangan

Seorang teknisi yang sudah bekerja tujuh tahun diberhentikan karena efisiensi. Dulu HR mencari pasalnya, menghitung di lembar kerja, dan mengirim totalnya lewat chat. Setahun kemudian tidak ada yang bisa menjelaskan dari mana angkanya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu proses di **Karyawan ▸ Masuk dan Keluar ▸ Keluar Kerja**, lalu klik **Hitung Hak Akhir**.
2. Ganti **Alasan Berhenti** beberapa kali. Perhatikan pesangon, pasal, dan pajaknya berubah.
3. Klik **Cetak Rincian**. Tulisannya menyebut hitungan itu belum disetujui.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Manajer SDM:** buka proses keluarnya, klik **Hitung Hak Akhir**, lalu periksa **Alasan Berhenti**. Mengundurkan diri, pensiun, dan meninggal sudah terpilih dari proses keluarnya; selain itu, pilih sendiri. Masa kerja dan upahnya sudah terisi.
2. **Manajer SDM:** baca pita kuningnya, betulkan bila perlu, lalu klik **Ajukan**.

> **Estafet ke atasan:** permintaannya memuat semua angka beserta dasarnya.

3. **Atasannya:** periksa alasan dan jumlahnya, lalu klik **Setujui**.

> **Estafet ke Finance:** tagihannya sudah dibuat, dan kegiatannya masuk ke Finance.

4. **Finance:** buka tagihannya, klik **Konfirmasi**, lalu bayar.

**Bukti potong**, setelah slip terakhirnya dibayar: Manajer SDM membuka **Payroll ▸ Laporan ▸ Rekap Pajak Tahunan** dan mengirim hasil **Unduh Excel** ke Finance. Finance membuat bukti potong gajinya di Coretax. Pesangon memakai bukti potong tersendiri, dengan pajak yang tercantum di **Cetak Rincian**.

## 5. Aturan & Guardrail di Balik Layar

- **Hitungannya mengikuti aturan pada hari terakhir bekerja.** Setelah diajukan, perubahan gaji atau aturan tidak mengubahnya.
- **Tabel, pengali, dan tarif pajaknya bisa diubah** di **Payroll ▸ Konfigurasi ▸ Aturan Hak Akhir**. Bawaannya mengikuti PP 35/2021.
- **Karyawan kontrak menerima uang kompensasi**, sebanding dengan lama kontrak yang dijalani. Pajaknya tidak dihitung; tanyakan ke konsultan pajak.
- **Uang pisah, ongkos pulang, dan hak lain diisi sendiri**, karena besarnya mengikuti perjanjian kerja atau peraturan perusahaan.
- **Pesangon jangan dimasukkan ke slip gaji.** Pajaknya akan dihitung seperti gaji biasa.
- **Sisa cuti dibayar sekali saja.** Bila sudah dihitung di sini, jangan ditambahkan lagi di **Penyesuaian Slip Gaji**.
- **Tarif pajaknya berlaku untuk pembayaran dalam dua tahun kalender.** Cicilan yang lebih lama dihitung berbeda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol **Hitung Hak Akhir** tidak ada | Hanya untuk Manajer SDM dan pengelola gaji | Minta mereka yang menghitungnya |
| "Akun beban dan utang pajak hak akhir belum dipilih" | Belum diatur | Isi sekali di **Kebijakan SDM**, bagian **Keluar Kerja** |
| Sisa cutinya nol, padahal masih ada | Jenis cuti tahunannya belum dipilih | Pilih di **Kebijakan SDM**, lalu klik **Hitung Ulang** |
| Masa kerjanya keliru | Tanggal mulai bekerjanya salah | Betulkan **Mulai Bekerja** selama masih draf |
| Permintaannya ditolak | Alasan atau angkanya tidak disetujui | Baca alasannya, betulkan, lalu klik **Ajukan** lagi |
| Karyawannya batal keluar | Proses keluarnya dibatalkan | Hak akhir dan tagihannya ikut batal. Bila sudah dibukukan, Finance membatalkan tagihannya dulu |
| "Slip memotong terlalu banyak" di rekap | Potongan bulanan lebih besar daripada pajak setahun | Finance menentukan pengembaliannya sebelum bukti potong dibuat |

## 7. Checklist Selesai dengan Benar

- [ ] Alasan berhentinya sama dengan surat keputusannya.
- [ ] Konsultan sudah memeriksa aturan yang dipakai.
- [ ] Tagihannya lunas dan pajaknya disetor.
- [ ] Karyawan menerima rincian hak akhir dan bukti potongnya.
