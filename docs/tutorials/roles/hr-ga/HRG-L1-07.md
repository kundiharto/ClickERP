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
  - "Payroll ▸ Slip Gaji ▸ Rekap Setoran"
  - "Payroll ▸ Laporan ▸ Slip Gaji ▸ Slip Gaji"
  - "Payroll ▸ Laporan ▸ Rekap Pajak Tahunan"
deep_links:
  - label: "Buka Rekap Setoran"
    url: "/odoo/action-clickerp_hcm_payroll.action_deposit"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka Laporan Slip Gaji"
    url: "/odoo/action-clickerp_payroll.action_report_payslip_lines"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka Rekap Pajak Tahunan"
    url: "/odoo/action-clickerp_payroll_id.action_tax_recap"
    required_permissions: [clickerp_payroll.group_payroll_manager]
tags: [bpjs kesehatan, bpjs ketenagakerjaan, pph 21, setoran, iuran, jht]
required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
visibility: role_restricted
status: verified
sandbox_anchor: "Pay run bulan lalu yang sudah dikunci."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: ["Sudah Disetor"]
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

1. Buka **Payroll ▸ Slip Gaji ▸ Rekap Setoran**. Baca jumlah, tenggat, dan statusnya.
2. Buka satu baris dan lihat rinciannya. Jangan klik **Sudah Disetor** saat berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. Kunci gajinya. Tiga setoran bulan itu langsung tercatat di **Payroll ▸ Slip Gaji ▸ Rekap Setoran**: BPJS Kesehatan, BPJS Ketenagakerjaan, dan PPh 21, lengkap dengan tenggatnya.
2. Cocokkan jumlahnya dengan tagihan di situs BPJS. Bila berbeda, periksa karyawan yang masuk, keluar, atau gajinya berubah bulan itu.

> **Estafet ke Akuntan:** ia mendapat satu tugas untuk tiap setoran di **Pekerjaan Saya**. Kirim kode bayarnya.

3. **Akuntan:** bayar sejumlah **Belum Disetor**, lalu bukukan mutasinya ke akun utang yang sama. Tugasnya selesai sendiri.
4. Laporkan PPh 21 di Coretax, bersama [PPh lainnya](/help/FIN-L1-05).
5. Simpan bukti setornya. Di akhir tahun, pakai **Rekap Pajak Tahunan** untuk bukti potong tiap karyawan.

## 5. Aturan & Guardrail di Balik Layar

- **Bagian perusahaan bukan potongan gaji.** Ia menjadi biaya, tetapi disetor bersama bagian karyawan.
- **Tenggatnya diatur di Kebijakan SDM ▸ Penggajian.** Bawaannya BPJS Kesehatan tanggal 10, BPJS Ketenagakerjaan dan PPh 21 tanggal 15 bulan berikutnya. Bila iuran BPJS Kesehatan Anda dibayar di bulan gajinya sendiri, nyalakan **BPJS Kesehatan Dibayar di Bulan yang Sama**. Pastikan ke sumber resminya, karena aturannya bisa berubah.
- **Rekapnya per bulan, bukan per pay run.** Pay run tambahan dan slip koreksi ikut dihitung. Setoran sebagian tetap **Belum Disetor** dengan sisanya.
- **Akuntan melihat jumlahnya saja.** Rincian per karyawan hanya terbuka bagi petugas gaji.
- **Tarif bawaannya hanya untuk mencoba** sampai diperiksa Manajer Keuangan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Jumlahnya beda dengan tagihan BPJS | Karyawan baru atau keluar belum dilaporkan di situs BPJS | Laporkan perubahannya di sana, lalu cocokkan lagi |
| Sudah dibayar, tetapi tetap **Belum Disetor** | Pembayarannya dibukukan ke akun lain, atau aturan gajinya belum punya akun utang | Pindahkan ke akun utangnya. Atau isi **Nomor Bukti**, lalu klik **Sudah Disetor** |
| Muncul lagi sebagai **Belum Disetor** | Ada slip koreksi yang menambah jumlahnya | Setor kekurangannya saja |
| Seorang karyawan belum punya nomor BPJS | Datanya belum lengkap | Daftarkan segera, dan isi nomornya di data karyawannya |
| Terlambat menyetor | Lewat batasnya | Setor hari itu juga, dan catat dendanya terpisah. Denda bukan tanggungan karyawan |

## 7. Checklist Selesai dengan Benar

- [ ] Ketiga setoran bulan itu berstatus **Sudah Disetor**.
- [ ] Bukti setor tersimpan di folder bulannya.
