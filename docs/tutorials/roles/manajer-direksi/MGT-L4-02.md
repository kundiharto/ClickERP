---
id: MGT-L4-02
title: "Pelanggan masih menunggak tetapi minta penawaran baru"
summary: "Tahan penawaran untuk pelanggan yang menunggak, lalu putuskan: lunasi dulu, uang muka, atau tetap jalan dengan alasan."
primary_role: manajer-direksi
related_roles: [sales-b2b, finance]
department: "Manajemen"
level: L4
category: control_strategy
modules: [clickerp_roles, clickerp_sale_control, clickerp_account_followup]
menu_paths:
  - "Insights ▸ Rekomendasi"
  - "CRM ▸ Penjualan ▸ Pelanggan"
  - "Penjualan ▸ Order ▸ Pengajuan Syarat Khusus"
  - "Penjualan ▸ Konfigurasi ▸ Kendali Penjualan"
deep_links:
  - label: "Buka Rekomendasi"
    url: "/odoo/action-clickerp_insights.action_page_inbox"
    required_permissions: [base.group_user]
  - label: "Buka Pelanggan"
    url: "/odoo/action-base.action_partner_form"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_manager, sales_team.group_sale_salesman]
  - label: "Buka Pengajuan Syarat Khusus"
    url: "/odoo/action-clickerp_sale_control.action_exception"
    required_permissions: [clickerp_roles.group_business_view, clickerp_sale_control.group_terms_approver, sales_team.group_sale_salesman]
tags: [menunggak, penawaran, uang muka, piutang, pelunasan]
required_permissions: [clickerp_sale_control.group_terms_approver, sales_team.group_sale_manager]
visibility: management_only
status: verified
sandbox_anchor: "Di Rekomendasi, pilih Tim saya lalu cari kata menunggak."
last_verified_at: "2027-01-02"
friction_level: smooth
current_step_count: 5
automation_potential: full_with_permission
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_sale_control/models/partner.py
  - addons/clickerp_sale_control/views/exception_views.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Diputuskan oleh** | Manajer Penjualan atau Direksi yang menjadi penyetuju |
| **Dibantu oleh** | Keuangan, untuk riwayat penagihannya |
| **Dijalankan oleh** | Sales pemilik pelanggan |
| **Dipakai saat** | Pelanggan yang fakturnya lewat jatuh tempo meminta penawaran baru |
| **Hasil akhir** | Pesanan baru jalan setelah tunggakannya lunas atau ada uang muka |

## 2. Skenario Lapangan

Pelanggan lama meminta barang lagi. Sales senang dan langsung mengirimnya. Dua bulan kemudian tunggakannya berlipat, karena faktur lamanya juga belum dibayar.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Insights ▸ Rekomendasi**, klik **Tim saya**, lalu ketik "menunggak" di kotak **Cari**.
2. Buka satu rekomendasi. Di dalamnya ada nomor penawaran dan jumlah tunggakannya.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Sekali saja:** buka **Penjualan ▸ Konfigurasi ▸ Kendali Penjualan**. Nyalakan **Tahan penawarannya**, lalu isi batas hari dan nilainya. Sejak itu penawaran untuk pelanggan yang melewati batas menunggu keputusan.
2. Buka **Penjualan ▸ Order ▸ Pengajuan Syarat Khusus** dan pilih yang menunggu. Baca **Piutang Belum Lunas**, **Sudah Lewat Jatuh Tempo**, dan alasan salesnya.
3. Tanyakan kepada Keuangan apakah uangnya sudah masuk tetapi belum dicatat, atau ada faktur yang dipersoalkan.
4. Klik **Setujui** bila ada alasannya, atau **Tolak** dengan **Catatan Keputusan** yang menyebut syaratnya, misalnya lunasi dulu.
5. Bila pelanggan itu perlu uang muka penuh untuk seterusnya, buka kontaknya di **CRM ▸ Penjualan ▸ Pelanggan**, tab **Sales & Purchase**. Pilih termin **Kontan**, tandai **DP Khusus Pelanggan Ini**, lalu isi **DP Standar Pelanggan** 100%.

> **Estafet ke Sales:** sampaikan syaratnya sebelum penawarannya dikirim. Pelanggan lebih mudah menerima syarat baru daripada pesanan yang tiba-tiba berhenti.

## 5. Aturan & Guardrail di Balik Layar

- **Penahannya mati sampai dinyalakan.** Selama mati, tunggakan hanya diingatkan di **Insights ▸ Rekomendasi**.
- **Penahannya lepas sendiri begitu tunggakannya dibayar.** Pengajuan yang masih menunggu ikut ditutup, dan salesnya diberi tahu.
- **Persetujuan berlaku untuk satu penawaran itu.** Penawaran berikutnya diperiksa lagi.
- **Standar khusus langsung mengenai penawaran draf yang sudah ada**, dan penawaran baru otomatis memakai terminnya. Penawaran yang sudah dikirim tidak ikut berubah, jadi bicarakan langsung dengan salesnya.
- **Penawaran Anda sendiri tidak menunggu bawahan.** Bila Anda penyetuju dan tidak punya atasan yang juga penyetuju, klik **Ajukan & Setujui**. Riwayatnya ditandai **Disetujui Sendiri**.
- **Hanya penyetuju yang melihat angka piutang** di pengajuan. Sales melihat statusnya, bukan jumlahnya.
- **Sales tidak bisa mengubah standar pelanggan.** Kelonggaran untuk satu penawaran diajukan dari penawarannya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Penawarannya ditahan, padahal pelanggan sudah membayar | Pembayarannya belum dicatat | Minta Keuangan mencatatnya, lalu periksa lagi |
| Daftar **Milik saya** kosong | Rekomendasinya ditujukan ke sales pemilik penawaran | Pilih **Tim saya** |
| Pelanggan yang sudah lunas masih diminta uang muka penuh | Standar khususnya belum dikembalikan | Hapus tanda **DP Khusus Pelanggan Ini** dan pilih lagi termin standarnya |
| Pesanan mendesak untuk rumah sakit atau produksi yang berhenti | Barangnya lebih penting daripada tagihannya | Setujui satu penawaran itu saja, dan tulis alasannya di **Catatan Keputusan** |

## 7. Checklist Selesai dengan Benar

- [ ] Keuangan sudah memastikan tunggakannya memang belum dibayar.
- [ ] Syarat barunya tertulis di penawaran, bukan hanya disampaikan lewat telepon.
- [ ] Ada tanggal untuk memeriksa lagi standar khusus pelanggan itu.
