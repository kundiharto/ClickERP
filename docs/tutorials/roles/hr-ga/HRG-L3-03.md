---
id: HRG-L3-03
title: "Pesangon dan bukti potong pajak karyawan yang berhenti"
summary: "Selesaikan slip terakhir, siapkan rekap pajaknya untuk bukti potong, lalu catat pesangonnya terpisah."
primary_role: hr-ga
related_roles: [finance]
department: "SDM"
level: L3
category: edge_case
modules: [clickerp_payroll_id, account]
menu_paths:
  - "Payroll ▸ Laporan ▸ Rekap Pajak Tahunan"
  - "Keuangan & Akuntansi ▸ Vendor ▸ Tagihan"
deep_links:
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
sandbox_anchor: "Rekap 2026 memuat karyawan yang berhenti di tengah tahun."
last_verified_at: "2026-12-28"
friction_level: high_friction
current_step_count: 8
automation_potential: partial
friction_refs: [FRIC-SEV-01]
key_buttons: []
evidence_files:
  - addons/clickerp_payroll_id/models/tax_recap.py
  - addons/clickerp_payroll_id/views/tax_recap_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Manajer SDM | Menyelesaikan slip terakhir, membuat rekap pajak, dan menghitung pesangon |
| Finance | Memeriksa pajaknya, membuat bukti potong, dan membayar |

**Dipakai saat** karyawan sudah berhenti dan menagih haknya. **Hasil akhirnya** slip terakhir dibayar, bukti potong diserahkan, dan pesangon tercatat.

> Rekap pajaknya tersedia di ClickERP. Pesangon dan formulir bukti potong belum. Pesangon dihitung di luar sistem, dan bukti potong dibuat di Coretax.

## 2. Skenario Lapangan

Seorang teknisi berhenti pada bulan Mei. Bulan Maret tahun berikutnya ia meminta bukti potong untuk laporan pajaknya. Slipnya tersebar di lima berkas, dan uang pisahnya dulu ditransfer tanpa catatan pajak.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Payroll ▸ Laporan ▸ Rekap Pajak Tahunan** dan buat rekap tahun 2026.
2. Cari karyawan yang **Sampai Bulan**-nya bukan bulan terakhir. Itu karyawan yang berhenti di tengah tahun.
3. Baca kolom **Perlu Diperiksa** pada barisnya, lalu klik **Unduh Excel**.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Manajer SDM:** selesaikan dulu alur keluarnya di [panduan karyawan berhenti](/help/HRG-L3-02), termasuk tanggal keluar, aset, kasbon, dan slip terakhir.
2. **Manajer SDM:** pastikan semua slipnya sudah divalidasi atau dibayar. Slip draf tidak ikut dihitung.
3. **Manajer SDM:** buka **Payroll ▸ Laporan ▸ Rekap Pajak Tahunan**, klik **Baru**, pilih tahunnya, lalu simpan. Bila rekapnya sudah ada, klik **Hitung Ulang**.
4. **Manajer SDM:** baca baris karyawan itu. Selesaikan catatan di **Perlu Diperiksa** sebelum melanjutkan, terutama selisih potongan.
5. **Manajer SDM:** hitung pesangon atau uang pisah menurut perjanjian kerja, peraturan perusahaan, dan alasan berhentinya. Simpan perhitungannya di data karyawan.

> **Estafet ke Finance:** kirim hasil **Unduh Excel**, perhitungan pesangon, dan tanggal keluarnya. Finance tidak bisa membuka rekapnya sendiri.

6. **Finance:** buat bukti potong gajinya di Coretax dengan menyalin angka dari rekap. Pesangon punya aturan pajak sendiri dan bukti potong tersendiri.
7. **Finance:** catat pesangon sebagai tagihan di **Penagihan ▸ Vendor ▸ Tagihan** atas nama karyawan itu. Isi satu baris beban pesangon dan satu baris minus untuk pajak yang dipotong ke akun utang pajak. Lalu bayar sisanya.
8. **Manajer SDM:** serahkan bukti potong dan rincian pesangonnya. Simpan salinannya di data karyawan.

## 5. Aturan & Guardrail di Balik Layar

- **Rekap mengambil angka dari slip yang sudah divalidasi atau dibayar.** Angkanya tidak bisa diketik.
- **Rekap bukan formulir resmi** dan tidak bisa diimpor ke Coretax.
- **Pesangon jangan dimasukkan sebagai bonus di slip gaji.** Pajaknya akan dihitung seperti gaji biasa dan hasilnya salah.
- **Potongan pajak di slip bulan terakhir masih dihitung seolah karyawan bekerja sampai akhir tahun.** Karena itu selisihnya wajib diperiksa di rekap.
- **Karyawan yang masuk di tengah tahun** mungkin punya penghasilan dari tempat kerja sebelumnya. Kolom **Perlu Diperiksa** mengingatkan hal ini.
- **Tarif dan aturan pesangon bisa berubah.** Minta konsultan pajak atau ketenagakerjaan memeriksa kasus pertama.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Karyawan tidak ada di rekap | Tidak ada slip yang divalidasi di tahun itu | Validasi slipnya, lalu klik **Hitung Ulang** |
| "Slip memotong terlalu banyak" | Potongan bulanan lebih besar daripada pajak setahun | Finance menentukan pengembaliannya kepada karyawan sebelum bukti potong dibuat |
| Angka berubah setelah bukti potong dibuat | Ada slip yang dikoreksi | Klik **Hitung Ulang**, bandingkan, lalu betulkan bukti potongnya |
| Finance tidak melihat menunya | Rekap hanya untuk Manajer SDM | Kirim berkas Excel-nya lewat jalur yang aman, karena isinya data pribadi |
| Karyawan mempertanyakan jumlah pesangon | Dasar perhitungannya tidak dijelaskan | Tunjukkan masa kerja, alasan berhenti, dan pasal peraturan yang dipakai |

## 7. Checklist Selesai dengan Benar

- [ ] Semua slip karyawan itu sudah divalidasi atau dibayar.
- [ ] Kolom **Perlu Diperiksa** sudah dibereskan atau dijelaskan.
- [ ] Pajak gaji dan pajak pesangon dibuat terpisah.
- [ ] Bukti potong sudah diterima karyawannya.
