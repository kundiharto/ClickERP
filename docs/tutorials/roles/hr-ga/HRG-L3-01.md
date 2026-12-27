---
id: HRG-L3-01
title: "Cuti baru disetujui setelah slip gaji disahkan"
summary: "Temukan slip yang salah karena cutinya terlambat disetujui, koreksi lewat pay run tersendiri, dan bayar selisihnya dengan benar."
primary_role: hr-ga
related_roles: [finance]
department: "SDM"
level: L3
category: edge_case
modules: [clickerp_payroll, hr_holidays]
menu_paths:
  - "Payroll ▸ Dashboard"
  - "Payroll ▸ Slip Gaji ▸ Slip Gaji"
  - "Payroll ▸ Slip Gaji ▸ Pay Run"
deep_links:
  - label: "Buka Dashboard Payroll"
    url: "/odoo/action-clickerp_payroll.action_dashboard"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
  - label: "Buka Slip Gaji"
    url: "/odoo/action-clickerp_payroll.action_payslip"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
tags: [cuti terlambat, koreksi slip, payroll, pembalikan, tanpa gaji]
required_permissions: [clickerp_payroll.group_payroll_user, account.group_account_invoice]
visibility: role_restricted
status: verified
sandbox_anchor: "Slip yang sudah divalidasi, lalu satu cuti tanpa gaji di bulan yang sama yang baru disetujui sekarang."
last_verified_at: "2026-12-27"
friction_level: high_friction
current_step_count: 8
automation_potential: partial
friction_refs: [FRIC-PAY-09, FRIC-PAY-12]
key_buttons: ["Perbarui Slip Gaji", "Validasi", "Bayar"]
evidence_files:
  - addons/clickerp_payroll/wizard/payslip_wizard.py
  - addons/clickerp_payroll/models/hr_leave.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Staf HR | Menemukan slip yang terdampak dan mengoreksinya |
| Direksi | Menyetujui pay run koreksi |
| Akuntan | Mentransfer selisihnya, atau menagih kelebihannya |

**Dipakai saat** cuti disetujui setelah slip bulan itu disahkan. **Hasil akhirnya** slip yang benar tersimpan bersama slip lamanya, dan uang yang diterima karyawan cocok.

## 2. Skenario Lapangan

Karyawan mengambil satu hari tanpa gaji. Atasannya baru menyetujui setelah tanggal gajian.

Slipnya terlanjur dihitung penuh. HR mencatat "potong bulan depan" di buku, lalu lupa. Enam bulan kemudian tidak ada yang tahu selisihnya sudah dipotong atau belum.

## 3. Latihan Langsung di Data Sandbox 2026

1. Pilih karyawan yang slip bulan ini sudah divalidasi.
2. Buat cuti tanpa gaji satu hari di bulan yang sama, lalu setujui.
3. Buka **Payroll ▸ Dashboard**. Slipnya muncul di **Slip Gaji Perlu Dikoreksi**.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf HR**

1. Buka **Payroll ▸ Dashboard**, lalu klik **Slip Gaji Perlu Dikoreksi**.
2. Buka slipnya. Kotak kuningnya menyebut apa yang berubah.
3. Klik **Perbarui Slip Gaji**. Periksa **Selisih**, lalu pilih slip ini saja atau semua slip karyawan ini yang ditandai.
4. Klik **Koreksi**. Sistem membuat pay run bernama **Koreksi** berisi dua slip: pembalikan slip lama dan slip baru yang benar.
5. Buka pay run koreksi itu di **Payroll ▸ Slip Gaji ▸ Pay Run**. Bandingkan slip baru dengan yang lama, lalu klik **Minta Persetujuan**.

> **Estafet ke Direksi:** sebutkan nama, tanggal cutinya, dan selisihnya.

**Direksi**

6. Periksa selisihnya, lalu klik **Setujui**.

**Staf HR**

7. Kembali ke pay run koreksi, lalu klik **Validasi**.

8. Klik **Bayar**. Kotak biru menyebut jumlah bersih setiap orang. Pilih **File Transfer Bank (CSV)**, lalu klik **Bayar** lagi untuk membuat berkasnya.

> **Estafet ke Keuangan:** kirim berkasnya. Bila ada yang kelebihan bayar, sebutkan nama dan jumlahnya; ia tidak ada di berkas itu.

## 5. Aturan & Guardrail di Balik Layar

- **Slip yang sudah disahkan tidak diubah.** Koreksinya dokumen baru, jadi angka yang pernah dilihat karyawan tetap bisa dibuka.
- **Slip yang masih draf dihitung ulang sendiri** saat cutinya disetujui. Langkah di atas hanya untuk yang sudah divalidasi atau dibayar.
- **Yang ditransfer hanya selisihnya.** Bila slip lama belum dibayar, jumlahnya sebesar slip baru, dan slip lama ikut ditandai **Dibayar** supaya tidak dibayar dua kali.
- **Kelebihan bayar tidak masuk berkas dan tetap Divalidasi** sampai uangnya kembali atau dipotong.
- **Bonus dan potongan sekali jalan ikut pindah ke slip baru**, jadi tidak hilang dan tidak terhitung dua kali.
- **Pay run koreksi mengikuti gerbang persetujuan** yang sama dengan pay run biasa.
- **Biarkan** menghapus tandanya tanpa mengubah gaji. Alasannya wajib diisi dan masuk **Jejak Audit**.
- **Bukan hanya cuti.** Gaji atau penyesuaian yang berubah setelah slip disahkan ditandai dengan cara yang sama.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Karyawan disebut kelebihan bayar | Slip lamanya sudah dibayar lebih besar daripada slip baru | Uangnya kembali: klik **Bayar** lagi dengan mode **Manual**. Dipotong bulan depan: di daftar **Slip Gaji**, centang slip koreksinya dan slip bulan berikutnya, lalu pilih **Bayar** di menu **Tindakan** |
| Salah menandai **Dibayar** | Berkasnya belum jadi diunggah | Klik **Tandai Belum Dibayar**. Semua slip dalam transfer yang sama ikut terbuka |
| **Setel ke Draf** ditolak karena jurnal | HR tidak punya akses ke jurnal gajinya | Pakai **Perbarui Slip Gaji** |
| Slipnya tidak muncul di dashboard | Cutinya belum disetujui sampai tahap terakhir | Periksa status cutinya |
| Salah memilih **Hanya Balikkan** | Slip lama dibatalkan tanpa pengganti | Buat slip baru untuk karyawan itu di pay run yang sama, lalu periksa sebelum divalidasi |
| Sering terulang | Cuti disetujui setelah batas penggajian | Umumkan tanggal terakhir persetujuan cuti sebelum pay run dibuat |

## 7. Checklist Selesai dengan Benar

- [ ] Slip lama, pembalikan, dan slip baru tercatat, dan jumlah bersihnya sama dengan slip baru.
- [ ] Uang yang diterima karyawan sama dengan slip baru.
- [ ] Karyawan sudah diberi tahu sebab dan jumlah selisihnya.
