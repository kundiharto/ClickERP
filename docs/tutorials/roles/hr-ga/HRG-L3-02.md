---
id: HRG-L3-02
title: "Gaji terakhir karyawan yang keluar di tengah bulan"
summary: "Pastikan karyawan yang keluar di tengah bulan tetap ikut pay run, dibayar sesuai hari kerjanya, dan semua urusannya selesai."
primary_role: hr-ga
related_roles: [finance, it-markom]
department: "SDM"
level: L3
category: edge_case
modules: [hr, clickerp_payroll, clickerp_payroll_id]
menu_paths:
  - "Karyawan ▸ Manajemen"
  - "Payroll ▸ Slip Gaji ▸ Mulai Pay Run"
  - "Payroll ▸ Dashboard"
deep_links:
  - label: "Buka Karyawan"
    url: "/odoo/employees"
    required_permissions: [hr.group_hr_user]
  - label: "Mulai Pay Run"
    url: "/odoo/action-clickerp_payroll.action_run_wizard"
    required_permissions: [clickerp_payroll.group_payroll_user, clickerp_roles.group_business_view]
tags: [gaji terakhir, karyawan keluar, prorata, payroll, pph]
required_permissions: [hr.group_hr_user, account.group_account_invoice, base.group_system]
visibility: role_restricted
status: verified
sandbox_anchor: "Karyawan contoh dengan kontrak berjalan dan bulan yang pay run-nya belum dibuat."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 9
automation_potential: none
friction_refs: []
evidence_files:
  - addons/clickerp_payroll/models/payslip_run.py
  - addons/clickerp_payroll/models/warning.py
  - addons/clickerp_payroll_id/__manifest__.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Staf HR | Mencatat tanggal keluar dan menghitung gaji terakhir |
| Direksi | Menyetujui pay run |
| Akuntan | Mentransfer gajinya |
| Administrator | Memastikan akunnya sudah nonaktif |

**Dipakai saat** seseorang keluar sebelum akhir bulan. **Hasil akhirnya** gaji terakhirnya benar, dibayar tepat waktu, dan tidak perlu disusulkan.

## 2. Skenario Lapangan

Karyawan keluar tanggal 10. Akunnya diarsipkan keesokan harinya, dan namanya tidak terlihat lagi di daftar.

Akhir bulan HR menjalankan gaji untuk semua orang yang masih terlihat. Dua minggu kemudian mantan karyawan itu menagih, dan HR harus menghitung sendiri berapa hari ia bekerja.

## 3. Latihan Langsung di Data Sandbox 2026

1. Pilih karyawan contoh yang slip bulan ini belum ada.
2. Jalankan **Proses Keluar** dengan hari terakhir di tengah bulan.
3. Buka **Payroll ▸ Dashboard**. Angka **Karyawan Keluar Belum Punya Slip** bertambah satu, lalu kembali nol setelah pay run dibuat.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf HR**

1. Buka karyawannya di **Karyawan ▸ Manajemen**, lalu klik **Proses Keluar**.
2. Isi **Alasan Keluar** sesuai kenyataannya dan **Hari Terakhir** bekerjanya.
3. Klik **Lanjut** sampai langkah terakhir, lalu **Jadwalkan Keluar**. Bila tanggalnya sudah lewat, langsung diterapkan. Bagian serah terimanya ada di [karyawan keluar](/help/HRG-L3-04).

> **Estafet ke Administrator:** akunnya nonaktif sehari sesudah hari terakhir, dan sisa pekerjaannya berpindah ke penerimanya.

4. Selesaikan yang belum beres. Sisa kasbon: buka **Payroll ▸ Slip Gaji ▸ Kasbon**, lalu klik **Potong Semua Sisanya**. Lembur di luar Kebijakan Penggajian dan barang pinjaman: catat nilainya di **Penyesuaian Slip Gaji**. Sisa cuti dan pesangon dihitung di [Hak Akhir](/help/HRG-L3-03).
5. Di akhir bulan, buka **Payroll ▸ Slip Gaji ▸ Mulai Pay Run**. Isi periodenya, lalu klik **Lanjutkan**. Karyawan yang sudah diarsipkan tetap ikut.
6. Buka slipnya. Periksa jumlah hari kerjanya, gaji pokoknya, BPJS, dan PPh.
7. Klik **Minta Persetujuan** di pay run.

> **Estafet ke Direksi:** sebutkan bahwa pay run ini memuat gaji terakhir seseorang.

**Direksi**

8. Klik **Setujui**.

**Staf HR**

9. Klik **Validasi**, lalu **Bayar**. Pastikan rekeningnya masih aktif sebelum berkas transfernya diserahkan.

> **Estafet ke Keuangan:** transfer bersama gaji lainnya, lalu kirim buktinya ke HR.

## 5. Aturan & Guardrail di Balik Layar

- **Gajinya dihitung menurut hari kerja sampai tanggal terakhir**, bukan dibagi tanggal kalender.
- **Karyawan yang diarsipkan tetap mendapat slip** selama kontraknya masih mencakup periode itu.
- **PPh bulan terakhir dihitung ulang untuk seluruh tahunnya.** Karena itu bisa muncul pengembalian pajak, dan jumlah bersihnya lebih besar dari gaji pokoknya.
- **Dashboard mengingatkan yang tertinggal** lewat **Karyawan Keluar Belum Punya Slip**.
- **Sisa kasbon dihitung sistem.** Sisa cuti dan pesangon punya hitungan sendiri di Hak Akhir, terpisah dari slip gaji.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Gajinya dihitung sebulan penuh | Tanggal terakhirnya belum diisi | Isi lewat **Proses Keluar**, lalu klik **Hitung Ulang Slip** selama pay run masih draf |
| Hari kerjanya kurang satu | Tanggal terakhir diisi sehari lebih awal | Betulkan tanggalnya, lalu hitung ulang |
| Ia tidak ikut di berkas transfer | Rekeningnya kosong atau sudah dihapus | Isi rekeningnya, lalu klik **Bayar** lagi |
| Slipnya bernilai minus | Kasbonnya lebih besar dari gajinya | Sepakati cara melunasinya secara tertulis sebelum divalidasi |

## 7. Checklist Selesai dengan Benar

- [ ] Hari kerja di slip sama dengan catatan kehadirannya.
- [ ] **Karyawan Keluar Belum Punya Slip** di dashboard bernilai nol.
- [ ] Karyawan menerima slip dan bukti transfernya.
