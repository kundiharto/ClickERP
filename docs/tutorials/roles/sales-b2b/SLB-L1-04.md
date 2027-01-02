---
id: SLB-L1-04
title: "Minta Penagihan sampai pelanggan menyetujui Konfirmasi Order"
summary: "Serahkan pesanan ke petugas, pastikan pelanggan menyetujui datanya, lalu konfirmasi tanpa data yang keliru."
primary_role: sales-b2b
related_roles: [finance, admin-sales-cs]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_order_confirm, sale]
menu_paths:
  - "Penjualan ▸ Order ▸ Penawaran"
  - "Penjualan ▸ Order ▸ Konfirmasi Order"
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Konfirmasi Order"
deep_links:
  - label: "Sales: Penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Petugas: Konfirmasi Order"
    url: "/odoo/action-clickerp_order_confirm.action_confirmation"
    required_permissions: [account.group_account_basic, account.group_account_invoice, account.group_account_manager, account.group_account_readonly, account.group_account_user, clickerp_l10n_id_tax.group_tax_manager, clickerp_l10n_id_tax.group_tax_user, clickerp_money_control.group_money_payer, clickerp_money_control.group_money_verifier, clickerp_pi_core.group_pi_sales, clickerp_quotation.group_pick_salesperson, clickerp_roles.group_business_view, clickerp_roles.role_accountant, clickerp_roles.role_admin, clickerp_roles.role_director, clickerp_roles.role_finance_manager, clickerp_roles.role_sales, clickerp_roles.role_sales_admin, clickerp_roles.role_sales_manager, clickerp_subscriptions.group_subscription_manager, clickerp_subscriptions.group_subscription_user, sales_team.group_sale_manager, sales_team.group_sale_salesman, sales_team.group_sale_salesman_all_leads]
tags: [konfirmasi order, minta penagihan, ekspedisi, alamat kirim, pelanggan setuju, petugas]
required_permissions: [sales_team.group_sale_salesman, account.group_account_invoice, clickerp_roles.group_business_view]
visibility: role_restricted
status: verified
sandbox_anchor: "Penawaran Terkirim milik sendiri. Pengaturan Konfirmasi Order menyala untuk semua pesanan."
last_verified_at: "2027-01-02"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Minta Penagihan", "Kirim Konfirmasi Order", "Pelanggan Setuju", "Perlu Direvisi", "Konfirmasi"]
evidence_files:
  - addons/clickerp_order_confirm/models/sale_order.py
  - addons/clickerp_order_confirm/wizard/confirm_send.py
  - addons/clickerp_order_confirm/views/sale_views.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Sales yang meminta, dan petugas yang memastikan ke pelanggan |
| **Petugasnya** | Orang yang ditunjuk di **Kendali Penjualan**. Bila tidak ada yang ditunjuk, semua staf Keuangan |
| **Dipakai saat** | Pelanggan sudah setuju memesan |
| **Yang harus sudah ada** | Penawaran yang sudah terkirim, ekspedisi, dan alamat kirimnya |
| **Hasil akhir** | Pesanan terkonfirmasi, dan surat jalannya muncul di Gudang |

> Bila tombol **Minta Penagihan** tidak ada dan **Konfirmasi** langsung tampil, perusahaan Anda tidak mewajibkan langkah ini untuk pesanan itu.

## 2. Skenario Lapangan

Pelanggan bilang "jadi, ya" lewat chat. Sales langsung mengonfirmasi dan Gudang mengirim hari itu juga.

Barangnya sampai di kantor lama, karena alamat proyeknya hanya disebut di telepon. Ongkos kirim kedua ditanggung sendiri.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka penawaran milik Anda yang berstatus **Penawaran Terkirim**.
2. Lihat isian **Ekspedisi** dan alamat kirimnya. Keduanya ikut tertulis di pesan untuk pelanggan.
3. Buka **Penjualan ▸ Order ▸ Konfirmasi Order** untuk melihat pesanan yang sedang menunggu.

Jangan klik **Kirim** di jendela konfirmasi. Pesannya bisa benar-benar terkirim ke pelanggan.

## 4. Langkah Penyelesaian & Titik Estafet

**Sales**

1. Buka penawarannya. Pilih **Ekspedisi** dan pastikan alamat kirimnya.
2. Klik **Minta Penagihan**.

> **Estafet ke petugas:** permintaannya masuk ke **Konfirmasi Order** dengan status perlu dikirim.

**Petugas**

3. Buka pesanannya, lalu cocokkan barang, harga, dan alamat. Klik **Kirim Konfirmasi Order**.
4. Baca kotak **Periksa dulu sebelum mengirim**, pilih jalurnya, lalu klik **Kirim**. Bila disampaikan lewat telepon atau ponsel sendiri, pilih **Disampaikan sendiri**, lalu klik **Tandai Sudah Disampaikan**.
5. Setelah pelanggan menjawab, klik **Pelanggan Setuju**.
6. Bila ada yang keliru, klik **Perlu Direvisi**, lalu tulis yang diminta pelanggan.

> **Estafet ke Sales:** setelah disetujui, tombol **Konfirmasi** tampil. Bila perlu direvisi, permintaannya tertulis di atas pesanannya.

**Sales**

7. Klik **Konfirmasi**. Untuk revisi, klik **Buat Revisi**, perbaiki, lalu ulangi dari langkah 2.

> **Estafet ke Gudang:** surat jalannya langsung terbentuk.

## 5. Aturan & Guardrail di Balik Layar

- **Isinya terkunci setelah penawaran dikirim.** Perubahan hanya lewat **Buat Revisi**, supaya yang disetujui pelanggan sama dengan yang dikirim.
- **Persetujuannya gugur bila datanya berubah.** Barang, harga, ekspedisi, atau alamat yang diganti harus dikonfirmasi ulang.
- **WhatsApp mode Uji Coba tidak dihitung terkirim.**
- **Pelanggan yang menandatangani di portal tidak perlu dicatat lagi.** Pesanannya terkonfirmasi sendiri.
- **Melewati langkah ini hanya bisa dilakukan orang yang ditunjuk,** dengan alasan yang tercatat.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kurir yang diminta tidak ada di pilihan **Ekspedisi** | Daftarnya dijaga supaya namanya seragam | Minta Manajer Penjualan menambahkannya di **Konfigurasi ▸ Kurir dan Ekspedisi** |
| Petugas tidak bisa memilih WhatsApp | Akunnya belum dipasangkan dengan nomor WhatsApp | Pakai email atau **Disampaikan sendiri**, lalu hubungi Pengelola WhatsApp |
| Email tidak bisa dipilih | Email pelanggan kosong atau salah tulis | Lengkapi di kontaknya, lalu buka jendelanya lagi |
| "Konfirmasi Order untuk pesanan ini sudah diminta" | Tombolnya sudah pernah diklik | Tunggu petugas, atau hubungi langsung |
| Pelanggan tidak menjawab | Pesannya terlewat | Klik **Kirim Ulang Konfirmasi**, atau telepon lalu catat jawabannya |
| Pesan tidak sampai | Nomor atau alamat emailnya salah | Baca keterangan merah di atas pesanannya, betulkan kontaknya, lalu kirim ulang |

## 7. Checklist Selesai dengan Benar

- [ ] Tombol **Konfirmasi Order** di atas pesanan bertuliskan **Disetujui Pelanggan**.
- [ ] Ekspedisi dan alamat kirimnya sama dengan yang dijawab pelanggan.
- [ ] Pesanannya sudah **Order Penjualan**, dan surat jalannya ada.
