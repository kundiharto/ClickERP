---
id: ADS-L2-01
title: "Tagih ke kantor pusat, kirim ke lokasi proyek"
summary: "Simpan alamat proyek sebagai alamat pengiriman di kontak pelanggan, lalu pilih di pesanan supaya tagihan dan barang tidak tertukar."
primary_role: admin-sales-cs
related_roles: [gudang, finance]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_address, sale, contacts]
menu_paths:
  - "Kontak ▸ Kontak"
  - "Penjualan ▸ Order ▸ Order"
deep_links:
  - label: "Buka Kontak"
    url: "/odoo/contacts"
    required_permissions: [base.group_partner_manager, base.group_user_regular]
  - label: "Buka Order Penjualan"
    url: "/odoo/orders"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
tags: [alamat kirim, alamat proyek, alamat faktur, kantor pusat, pengiriman]
required_permissions: [sales_team.group_sale_salesman, stock.group_stock_user, account.group_account_invoice]
visibility: role_restricted
status: verified
sandbox_anchor: "Kontak perusahaan mana pun yang punya lebih dari satu lokasi. Tambahkan alamat proyek contoh, lalu arsipkan setelah selesai."
last_verified_at: "2026-12-26"
friction_level: moderate
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-KTK-02]
key_buttons: ["Konfirmasi"]
evidence_files:
  - addons/clickerp_address/models/partner_address.py
  - addons/clickerp_address/models/snapshot.py
  - addons/clickerp_address/models/hosts.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Admin Penjualan |
| **Dibantu oleh** | Gudang (mengirim) dan Keuangan (menagih) |
| **Dipakai saat** | Tagihan ditujukan ke kantor pusat, tetapi barangnya dipakai di lokasi lain |
| **Yang harus sudah ada** | Kontak perusahaan pelanggan, serta alamat lokasi lengkap dengan nama dan telepon penerima |
| **Hasil akhir** | Faktur ke kantor pusat, surat jalan ke lokasi proyek |

## 2. Skenario Lapangan

Pelanggan berkantor di Jakarta dan proyeknya di Karawang. Alamat proyeknya ditulis di kolom catatan pesanan.

Kurir membaca surat jalan, bukan catatan. Alat seberat 80 kilogram tiba di lobi kantor pusat, dan ongkos kirim keduanya harus ditanggung sendiri.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu kontak perusahaan, lalu buka tab **Kontak**.
2. Klik **Tambahkan Kontak Terkait**, lalu pilih **Pengiriman** di baris atas jendelanya.
3. Isi nama proyek dan alamatnya, lalu klik **Simpan & Tutup**.
4. Buat pesanan draf dan ketik nama perusahaan itu di **Pelanggan**. Alamat proyeknya muncul sebagai pilihan tersendiri.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka kontak perusahaan pelanggan. Di tab **Kontak**, periksa apakah alamat proyeknya sudah ada.
2. Bila belum, klik **Tambahkan Kontak Terkait**, pilih **Pengiriman**, lalu isi nama proyek, alamat, serta nama dan telepon penerima. Klik **Simpan & Tutup**.
3. Buka pesanannya selagi masih draf. Bila ada isian **Alamat Tujuan**, pilih proyeknya di sana dan biarkan **Alamat Faktur** ke kantor pusat.
4. Bila isian itu tidak ada, pilih nama perusahaan yang diikuti nama proyek di **Pelanggan**. Tagihannya tetap ke perusahaan induk.
5. Cocokkan alamatnya dengan surat pesanan pelanggan.
6. Klik **Konfirmasi**. Bila **Konfirmasi Order** diaktifkan, tombol itu baru tampil setelah Anda mengklik **Minta Penagihan** dan pelanggan menyetujui datanya.

> **Estafet ke Gudang:** surat jalannya memakai alamat proyek. Kabari bila lokasinya punya jam terima barang atau perlu izin masuk.

> **Estafet ke Keuangan:** fakturnya tetap atas nama perusahaan induk, jadi NPWP dan alamat pajaknya tidak berubah.

## 5. Aturan & Guardrail di Balik Layar

- **Isian Alamat Faktur dan Alamat Tujuan tampil bila Alamat Pelanggan dinyalakan** oleh administrator di **Penjualan ▸ Konfigurasi ▸ Pengaturan**. Pelanggan dengan banyak proyek lebih aman memakai pengaturan ini.
- **Alamat dibekukan saat pesanan dikonfirmasi.** Mengubah kontak sesudahnya tidak mengubah pesanan yang sudah jadi.
- **Alamat bertipe Pengiriman terisi sendiri** saat pelanggannya dipilih. Untuk pelanggan dengan beberapa proyek, selalu periksa proyek mana yang terpilih.
- **Yang dipakai pesanan adalah tab Kontak**, bukan tab **Alamat Lain**.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Barang menuju proyek yang salah | Pelanggan punya beberapa alamat pengiriman | Pilih sendiri proyeknya sebelum **Konfirmasi** |
| Alamat proyek tidak muncul di pesanan | Ditulis di tab **Alamat Lain** atau di catatan | Tambahkan sebagai kontak bertipe **Pengiriman** |
| Alamatnya salah dan pesanan sudah dikonfirmasi | Alamatnya sudah dibekukan | Hubungi Gudang sebelum barangnya keluar dan minta tujuan pengirimannya diperbaiki |
| Faktur ikut beralamat proyek | Alamat proyek dipilih di **Alamat Faktur** | Perbaiki di pesanan draf, atau minta Keuangan memeriksanya sebelum faktur dikirim |

## 7. Checklist Selesai dengan Benar

- [ ] Alamat proyek tersimpan di kontak, bukan di catatan.
- [ ] Nama dan telepon penerima di lokasi sudah terisi.
- [ ] Alamat di surat jalan sama dengan surat pesanan pelanggan.
- [ ] Fakturnya tetap ke kantor pusat.
