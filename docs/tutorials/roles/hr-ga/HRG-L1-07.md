---
id: HRG-L1-07
title: "Setor BPJS dan PPh 21 karyawan setiap bulan"
summary: "Ambil jumlahnya dari gaji yang sudah dikunci, setor sebelum batasnya, lalu pastikan utangnya kembali nol."
primary_role: hr-ga
related_roles: [finance]
department: "SDM"
level: L1
category: daily_ops
modules: [clickerp_payroll, clickerp_payroll_id]
menu_paths:
  - "Payroll ▸ Laporan ▸ Slip Gaji ▸ Slip Gaji"
  - "Payroll ▸ Laporan ▸ Rekap Pajak Tahunan"
deep_links:
  - label: "Buka Laporan Slip Gaji"
    url: "/odoo/action-clickerp_payroll.action_report_payslip_lines"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka Rekap Pajak Tahunan"
    url: "/odoo/action-clickerp_payroll_id.action_tax_recap"
    required_permissions: [clickerp_payroll.group_payroll_manager]
tags: [bpjs kesehatan, bpjs ketenagakerjaan, pph 21, setoran, iuran, jht]
required_permissions: [clickerp_payroll.group_payroll_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Pay run bulan lalu yang sudah dikunci."
last_verified_at: "2026-12-28"
friction_level: moderate
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-BPJS-01]
key_buttons: ["Hitung Ulang"]
evidence_files:
  - addons/clickerp_payroll_id/models/tax_recap.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer SDM yang memegang payroll |
| **Dibantu oleh** | Akuntan, yang membayar dan mencocokkan utangnya |
| **Dipakai saat** | Setelah gaji sebulan dikunci |
| **Yang harus sudah ada** | Pay run yang sudah dikunci, dan tarif yang sudah diperiksa |
| **Hasil akhir** | Iuran dan pajaknya tersetor, dan karyawan tidak dirugikan |

## 2. Skenario Lapangan

Iuran BPJS dipotong dari gaji setiap bulan. Bulan lalu orang yang biasa menyetor sedang cuti.

Seorang karyawan masuk rumah sakit, dan kartunya tidak aktif karena iurannya menunggak.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Laporan ▸ Slip Gaji**. Ganti saringannya menjadi **Divalidasi / Dibayar**, lalu kelompokkan menurut **Aturan** dan **Pay Run**.
2. Cari baris BPJS, JHT, Jaminan Pensiun, JKK, JKM, dan PPh 21. Laporan ini hanya dibaca.

## 4. Langkah Penyelesaian & Titik Estafet

1. Pastikan gajinya sudah dikunci. Angka yang masih bisa berubah jangan disetor.
2. Buka **Laporan ▸ Slip Gaji**, pilih saringan **Divalidasi / Dibayar**, lalu kelompokkan menurut **Aturan** dan **Pay Run**.
3. Catat tiga jumlah untuk bulan itu:
   - **BPJS Kesehatan:** bagian perusahaan ditambah bagian karyawan
   - **BPJS Ketenagakerjaan:** JHT, Jaminan Pensiun, JKK, dan JKM
   - **PPh 21**
4. Cocokkan dengan tagihan di situs BPJS. Bila berbeda, periksa karyawan yang masuk, keluar, atau gajinya berubah bulan itu.

> **Estafet ke Akuntan:** kirim ketiga jumlahnya beserta kode bayarnya. Akuntan membayar, lalu membukukan mutasinya ke akun utang BPJS dan pajak yang sama.

5. Akuntan memastikan saldo utang BPJS dan PPh 21 untuk bulan itu kembali nol.
6. Laporkan PPh 21 di Coretax, bersama [PPh lainnya](/help/FIN-L1-05).
7. Simpan bukti setornya. Di akhir tahun, pakai **Rekap Pajak Tahunan** untuk bukti potong tiap karyawan.

## 5. Aturan & Guardrail di Balik Layar

- **Bagian perusahaan bukan potongan gaji.** Ia menjadi biaya, tetapi disetor bersama bagian karyawan.
- **Tanggal batasnya tidak dijaga aplikasi.** Umumnya BPJS Kesehatan tanggal 10, BPJS Ketenagakerjaan dan PPh 21 tanggal 15 bulan berikutnya. Pastikan ke sumber resminya.
- **Tarif bawaannya hanya untuk mencoba** sampai diperiksa Manajer Keuangan.
- **Saringan bawaannya hanya Dibayar.** Gaji yang sudah dikunci tetapi belum dibayar tidak tampil sebelum saringannya diganti.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Jumlahnya beda dengan tagihan BPJS | Karyawan baru atau keluar belum dilaporkan di situs BPJS | Laporkan perubahannya di sana, lalu cocokkan lagi |
| Utangnya tidak pernah nol | Pembayarannya dibukukan ke akun biaya | Minta akuntan memindahkannya ke akun utang |
| Seorang karyawan belum punya nomor BPJS | Datanya belum lengkap | Daftarkan segera, dan isi nomornya di data karyawannya |
| Terlambat menyetor | Lewat batasnya | Setor hari itu juga, dan catat dendanya terpisah. Denda bukan tanggungan karyawan |

## 7. Checklist Selesai dengan Benar

- [ ] Ketiga jumlah yang disetor sama dengan laporannya.
- [ ] Saldo utangnya untuk bulan itu nol.
- [ ] Bukti setor tersimpan di folder bulannya.
