---
id: SLB-L3-04
title: "Sales cuti: siapa yang membalas WhatsApp pelanggannya"
summary: "Beri rekan satu tim hak sementara untuk mengirim WhatsApp dari nomor sales yang cuti, dengan batas waktu yang berakhir sendiri."
primary_role: sales-b2b
related_roles: [manajer-direksi]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [clickerp_wa_hub]
menu_paths:
  - "WhatsApp ▸ Delegasi"
deep_links:
  - label: "Buka Delegasi"
    url: "/odoo/action-clickerp_wa_hub.action_wa_delegation"
    required_permissions: [clickerp_wa_hub.group_wa_manager, sales_team.group_sale_manager]
tags: [whatsapp, cuti, delegasi, pengganti, nomor sales]
required_permissions: [sales_team.group_sale_salesman, clickerp_wa_hub.group_wa_manager]
visibility: role_restricted
status: verified
sandbox_anchor: "Dua sales yang masing-masing punya nomor di menu WhatsApp."
last_verified_at: "2026-12-26"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Akhiri Sekarang"]
evidence_files:
  - addons/clickerp_wa_hub/models/inbox.py
  - addons/clickerp_wa_hub/models/access.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer Penjualan atau Pengelola WhatsApp |
| **Dipakai oleh** | Sales yang menggantikan |
| **Dipakai saat** | Pemegang nomor cuti, sakit, atau bertugas di luar jangkauan |
| **Yang harus sudah ada** | Nomor pemiliknya terdaftar, dan akun penggantinya sudah dipasangkan dengan OmniCRM |
| **Hasil akhir** | Pelanggan dibalas dari nomor yang sudah ia kenal |

## 2. Skenario Lapangan

Seorang sales cuti lima hari. Pelanggannya terus mengirim pesan ke nomor itu, termasuk satu yang siap memesan.

Rekannya membalas dari nomor pribadi. Pelanggan bingung, percakapannya terpecah, dan tidak ada yang tahu apa yang sudah dijanjikan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Masuk sebagai Manajer Penjualan, lalu buka **WhatsApp ▸ Delegasi**.
2. Pilih nomor milik satu sales dan rekan yang menggantikan.
3. Isi batas waktu besok. Setelah latihan, klik **Akhiri Sekarang**.

Di data latihan, pengirimannya masih mode uji, jadi tidak ada pesan yang keluar.

## 4. Langkah Penyelesaian & Titik Estafet

**Sales yang akan cuti**

1. Tulis janji yang belum selesai di setiap penawaran dan peluang yang masih terbuka.

> **Estafet ke Manajer Penjualan:** sebutkan tanggal cuti dan rekan yang diusulkan, sedikitnya sehari sebelumnya.

**Manajer Penjualan**

2. Buka **WhatsApp ▸ Delegasi**, lalu klik **Baru**.
3. Isi **Pengguna** dengan penggantinya dan **Nomor** dengan nomor yang dititipkan.
4. Isi **Berlaku Sampai** dengan hari terakhir cutinya, lalu tulis alasannya di **Catatan**. Simpan.

> **Estafet ke pengganti:** beri tahu nomor mana yang dititipkan dan sampai kapan.

**Pengganti**

5. Buka penawaran atau pesanan rekan itu, lalu klik **Kirim WA**. Pesannya dikirim atas nama pemilik dokumen.

**Manajer Penjualan**

6. Bila pemiliknya kembali lebih cepat, buka delegasinya, lalu klik **Akhiri Sekarang**.

## 5. Aturan & Guardrail di Balik Layar

- **Delegasi wajib punya batas waktu.** Setelah lewat, haknya berhenti sendiri tanpa perlu diingat.
- **Tidak ada yang bisa memberi delegasi kepada dirinya sendiri.** Manajer yang ingin menggantikan harus meminta Pengelola WhatsApp.
- **Delegasi dari Manajer Penjualan hanya untuk nomor sales**, tanpa kirim massal.
- **Pengganti boleh mengirim pesan, tetapi tidak bisa mengubah penawaran rekannya.** Harga dan jumlah tetap diubah pemiliknya atau Admin Penjualan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Dokumen ini milik …" | Belum ada delegasi, atau masanya sudah lewat | Minta Manajer Penjualan membuatnya |
| "Akun Anda belum dipasangkan dengan OmniCRM" | Penggantinya belum punya akun di OmniCRM | Hubungi Pengelola WhatsApp sebelum cutinya mulai |
| Menu **Delegasi** tidak ada | Anda bukan Manajer Penjualan atau Pengelola WhatsApp | Sampaikan ke manajer Anda |
| Cutinya diperpanjang | Batas waktunya tanggal lama | Buat delegasi baru untuk tanggal tambahannya |
| Sales mendadak sakit | Belum ada titipan | Manajer langsung membuat delegasinya, lalu membaca riwayat penawaran yang masih terbuka |

## 7. Checklist Selesai dengan Benar

- [ ] Delegasinya aktif sebelum hari pertama cuti.
- [ ] Pengganti sudah mencoba membuka **Kirim WA** di satu dokumen rekannya.
- [ ] Setelah pemiliknya kembali, tidak ada delegasi lama yang masih berlaku.
