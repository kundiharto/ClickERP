---
id: ADS-L1-01
title: "Kirim penawaran lewat email atau WhatsApp dari satu dokumen"
summary: "Kirim PDF penawaran langsung dari dokumennya, sehingga waktu, penerima, dan isinya tercatat."
primary_role: admin-sales-cs
related_roles: [sales-b2b]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_quotation, clickerp_wa_hub, sale]
menu_paths:
  - "Penjualan ▸ Order ▸ Penawaran"
  - "Penjualan ▸ Order ▸ Profil Sales Saya"
deep_links:
  - label: "Buka daftar penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Atur templat email dan WhatsApp"
    url: "/odoo/action-clickerp_quotation.action_profile_mine"
    required_permissions: [sales_team.group_sale_salesman]
tags: [penawaran, email, whatsapp, kirim, pdf, brosur, templat]
required_permissions: [sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Penawaran berstatus Penawaran mana pun. Cukup buka jendela kirimnya, lalu Buang."
last_verified_at: "2026-12-26"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: ["Kirim", "Kirim WA", "Buat Revisi"]
evidence_files:
  - addons/clickerp_quotation/views/sale_views.xml
  - addons/clickerp_quotation/views/menus.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Admin Sales atau Staf Penjualan |
| **Dibantu oleh** | Pengelola WhatsApp, untuk memasangkan nomor |
| **Dipakai saat** | Penawaran sudah diperiksa dan siap dikirim |
| **Yang harus sudah ada** | Email pelanggan di Kontak |
| **Hasil akhir** | Penawaran berstatus **Penawaran Terkirim**, dengan email dan PDF-nya tersimpan di riwayat |

## 2. Skenario Lapangan

PDF penawaran diunduh, dipindah ke ponsel, lalu dikirim dari nomor pribadi. Besoknya harganya direvisi dan PDF kedua dikirim dengan cara yang sama.

Seminggu kemudian pelanggan membalas, "Saya setuju dengan penawaran kemarin." Tidak ada yang tahu versi mana yang dimaksud.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka penawaran yang masih berstatus **Penawaran**.
2. Klik **Kirim**, baca isi emailnya, lalu klik **Buang**. Tidak ada yang terkirim.
3. Klik **Kirim WA**, baca pratinjaunya, lalu klik **Batal**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka penawarannya. Periksa pelanggan, jumlah, harga, **Stock Status**, dan tanggal **Kedaluwarsa**.
2. Klik **Kirim**. Email, judul, dan PDF penawarannya sudah terisi.
3. Baca kotak kuning di atas. Isinya barang yang belum punya brosur. Sesuaikan emailnya bila perlu.
4. Klik **Kirim** di jendela itu. Statusnya menjadi **Penawaran Terkirim**.
5. Pastikan tidak ada pita merah di atas penawarannya. Pita itu berarti emailnya gagal keluar.

Untuk WhatsApp, klik **Kirim WA**, pilih gaya bahasanya, lalu klik **Kirim**. Tombol itu baru bisa dipakai setelah akun Anda dipasangkan dengan nomor kantor.

> **Estafet ke Penjualan:** setelah terkirim, penawarannya dipantau di Rekomendasi. Kelanjutannya ada di [Mulai hari dari penawaran yang harus ditindaklanjuti](/help/SLB-L1-03).

## 5. Aturan & Guardrail di Balik Layar

- **Setelah terkirim, harga, jumlah, dan termin terkunci**, supaya sama dengan yang dibaca pelanggan.
- **Stock Status mengikuti stok selama masih draf**, lalu tetap begitu terkirim. Teks yang Anda ketik sendiri tidak ditimpa; kosongkan untuk kembali otomatis.
- **Perubahan dilakukan lewat Buat Revisi.** Nomornya tetap sama dan versi lamanya tersimpan.
- **Harga di bawah batas menahan pengiriman** sampai diskonnya disetujui lewat **Ajukan Diskon**.
- **Mode Uji Coba** di jendela WhatsApp berarti pesan hanya dicatat dan tidak sampai ke pelanggan.
- **Templat diatur sekali** di **Profil Sales Saya**, lalu dipakai di semua penawaran Anda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Statusnya **Penawaran Terkirim**, tetapi pelanggan tidak menerima apa pun | Emailnya gagal keluar. Status berubah saat dikirim, bukan saat diterima | Baca sebabnya di pita merah di atas penawaran. Perbaiki alamatnya, atau minta administrator memeriksa server email, lalu klik **Kirim Ulang**. Pitanya hilang setelah berhasil |
| **Kirim** ditolak dan di atasnya tertulis nama rekan | Penawaran itu dipegang sales lain | Minta pemegangnya mengirim. Yang bertugas mengirim untuk semua sales perlu peran **Admin Penjualan** |
| "Akun Anda belum dipasangkan dengan OmniCRM" | Nomor WhatsApp Anda belum disiapkan | Kirim lewat email, dan hubungi pengelola WhatsApp |
| "Nomor ini tampak seperti telepon kantor" | Nomor pelanggan bukan nomor ponsel | Isi nomor WhatsApp orangnya di **Nomor WhatsApp Penerima** |
| "Tautan aman perlu alamat publik ClickERP" | Server belum punya alamat yang bisa dibuka dari luar | Pesannya tetap bisa dikirim tanpa tautan. Kirim PDF-nya lewat email |
| Pita kuning "Stok berubah sejak penawaran ini dikirim" | Barang yang dijanjikan **Ready** sudah dipesan pelanggan lain | Kabari pelanggan, lalu klik **Buat Revisi** dan kirim lagi. Statusnya sudah mengikuti stok sekarang |
| Harga tidak bisa diubah setelah terkirim | Penawarannya terkunci | Klik **Buat Revisi** |

## 7. Checklist Selesai dengan Benar

- [ ] Status dokumen **Penawaran Terkirim**.
- [ ] Email beserta PDF-nya ada di riwayat, tanpa pita merah di atas penawaran.
- [ ] Tanggal **Kedaluwarsa** sama dengan yang tertulis di email.
