---
id: FIN-L1-04
title: "Faktur DP, pelunasan, dan nomor Faktur Pajak dari Coretax"
summary: "Tagih uang muka, lalu sisanya setelah barang dikirim, dan isi nomor Faktur Pajaknya sekaligus."
primary_role: finance
related_roles: [admin-sales-cs, sales-b2b]
department: "Keuangan"
level: L1
category: daily_ops
modules: [clickerp_sale_control, clickerp_l10n_id_tax, account, sale]
menu_paths:
  - "Penjualan ▸ Order ▸ Order"
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Faktur"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Impor Nomor Coretax"
deep_links:
  - label: "Buka Faktur"
    url: "/odoo/customer-invoices"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Admin Penjualan: Order"
    url: "/odoo/orders"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Impor Nomor Coretax"
    url: "/odoo/action-clickerp_l10n_id_tax.action_number_import"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
tags: [faktur dp, uang muka, pelunasan, faktur pajak, coretax, nomor seri faktur, e-faktur]
required_permissions: [account.group_account_invoice, sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Pesanan yang isian DP-nya terisi. Saring daftar Order dengan Uang Muka Belum Ditagih."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 9
automation_potential: partial
friction_refs: []
key_buttons: ["Konfirmasi", "Kirim", "Bayar", "Buat Faktur", "Impor Nomor dari Coretax", "Isi Nomor yang Dicentang"]
evidence_files:
  - addons/clickerp_sale_control/models/down_payment.py
  - addons/clickerp_l10n_id_tax/models/number_import.py
  - docs/pajak-indonesia.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Admin Penjualan, yang menyiapkan draf fakturnya |
| **Dipakai saat** | Pesanan memakai uang muka, atau barangnya sudah dikirim |
| **Yang harus sudah ada** | Pesanan yang sudah dikonfirmasi |
| **Hasil akhir** | Uang muka dan sisanya tertagih, dan setiap faktur ber-PPN punya nomor Faktur Pajak |

> Bentuk berkas untuk Coretax dan daftar nomornya baru diuji dengan contoh buatan. Pada pemakaian pertama, coba dengan satu atau dua faktur dulu.

## 2. Skenario Lapangan

Pesanan memakai DP 50%. DP-nya ditagih lewat chat tanpa faktur.

Dua minggu kemudian barang dikirim dan fakturnya ditulis penuh. Pelanggan menolak membayar, dan Finance menghitung ulang dari mutasi bank.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penjualan ▸ Order ▸ Order**, lalu pasang saringan **Uang Muka Belum Ditagih**.
2. Buka satu pesanan dan lihat isian **DP** serta **Uang Muka**.
3. Klik **Buat Faktur**. Pilihan **Uang Muka (persentase)** dan angkanya sudah terisi. Klik **Buang** untuk keluar.

## 4. Langkah Penyelesaian & Titik Estafet

**Admin Penjualan**

1. Di pesanannya, klik **Buat Faktur**. Periksa persentasenya, lalu klik **Buat Draft**.

> **Estafet ke Akuntan:** draf fakturnya ada di **Keuangan & Akuntansi ▸ Pelanggan ▸ Faktur**.

**Akuntan**

2. Buka drafnya, cocokkan nilainya, lalu klik **Konfirmasi** dan **Kirim**.
3. Setelah uangnya masuk, cocokkan lewat [mutasi bank](/help/FIN-L1-02). Bila mutasinya belum diimpor, klik **Bayar**, pilih rekeningnya di **Jurnal**, lalu klik **Buat Pembayaran**.

> **Estafet ke Penjualan dan Gudang:** isian **Uang Muka** di pesanan berubah menjadi **Diterima**, dan pita kuning di pengirimannya hilang sendiri.

**Admin Penjualan, setelah barang dikirim**

4. Klik **Buat Faktur** lagi. Kali ini terpilih **Faktur reguler**, dan uang mukanya muncul sebagai pengurang. Klik **Buat Draft**.

**Akuntan**

5. Periksa bahwa totalnya tinggal sisanya, lalu klik **Konfirmasi** dan **Kirim**.
6. Di daftar **Faktur**, centang faktur yang perlu Faktur Pajak. Klik **Tindakan**, lalu **Unduh e-Faktur**.
7. Unggah berkasnya ke Coretax. Setelah nomornya terbit, unduh daftar Faktur Pajak keluarannya sebagai .xlsx atau .csv.
8. Buka **Impor Nomor Coretax**, klik **Impor Nomor dari Coretax**, pilih berkasnya, lalu klik **Cocokkan**.
9. Baca baris yang tidak tercentang, lalu klik **Isi Nomor yang Dicentang**.

## 5. Aturan & Guardrail di Balik Layar

- **Faktur DP jatuh tempo hari itu juga,** tidak mengikuti termin pesanannya.
- **DP dan pelunasan sama-sama ber-PPN,** masing-masing sebesar nilainya.
- **Uang Muka baru berstatus Diterima setelah pembayarannya dicocokkan,** bukan saat faktur dikirim.
- **Hanya akuntan yang bisa mengonfirmasi faktur.** Admin Penjualan berhenti di draf.
- **Nomor Faktur Pajak yang sudah terisi tidak ditimpa.** Baris yang masuk Masa PPN tertutup juga tidak bisa diisi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Fakturnya menagih penuh tanpa pengurang | DP-nya diterima tanpa dibuatkan faktur | Batalkan drafnya, buat faktur uang mukanya, lalu ulangi langkah 4 |
| **Buat Faktur** tidak bisa untuk pesanan rekan | Pesanannya dipegang sales lain | Minta Admin Penjualan atau pemiliknya |
| **Unduh e-Faktur** menolak | Kode transaksi atau NPWP pelanggan belum lengkap | Baca alasannya, lengkapi di faktur atau kontaknya, lalu unduh lagi |
| Kolom berkas Coretax tidak dikenali | Judul kolomnya berbeda | Pilih kolomnya di layar, lalu klik **Cocokkan Ulang**. Pilihannya diingat |
| Salah mengunggah berkas | Berkas bulan lain | Klik **Batalkan Impor** |

## 7. Checklist Selesai dengan Benar

- [ ] Isian **Uang Muka** di pesanan berstatus **Diterima**.
- [ ] Jumlah faktur DP dan pelunasannya sama dengan total pesanan.
- [ ] Setiap faktur ber-PPN punya nomor Faktur Pajak sebelum [Masa PPN ditutup](/help/FIN-L4-01).
