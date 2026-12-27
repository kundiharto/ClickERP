---
id: SLB-L1-01
title: "Tempel chat pelanggan jadi Inquiry berisi kontak dan daftar alat"
summary: "Salin pesan pelanggan ke satu kotak; kontak, daftar alat, dan jumlahnya terisi untuk Anda periksa."
primary_role: sales-b2b
related_roles: [admin-sales-cs]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_pi_inquiry, clickerp_smartfill, clickerp_partner_dedupe]
menu_paths:
  - "Produk Intelijen ▸ Inquiry ▸ Ruang Kerja Inquiry"
  - "Produk Intelijen ▸ Inquiry ▸ Semua Inquiry"
deep_links:
  - label: "Buka Ruang Kerja Inquiry"
    url: "/odoo/action-clickerp_pi_inquiry.action_pi_workspace"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Lihat semua inquiry"
    url: "/odoo/action-clickerp_pi_inquiry.action_pi_inquiry"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [inquiry, whatsapp, chat, tempel, isian cepat, permintaan]
required_permissions: [clickerp_pi_core.group_pi_sales]
visibility: role_restricted
status: verified
sandbox_anchor: "Contoh pesan di bagian 3. Tidak perlu mencari data apa pun."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: ["Cocokkan Produk"]
evidence_files:
  - addons/clickerp_pi_inquiry/models/smartfill.py
  - addons/clickerp_smartfill/models/parsers.py
  - addons/clickerp_smartfill/static/src/paste_zone/paste_zone.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Penjualan |
| **Dibantu oleh** | Admin Sales, bila pesannya masuk ke nomor kantor |
| **Dipakai saat** | Pelanggan mengirim daftar alat lewat chat, email, atau potongan Excel |
| **Yang harus sudah ada** | Teks pesannya. Pelanggannya boleh belum terdaftar |
| **Hasil akhir** | Satu inquiry berisi kontak pelanggan dan daftar kebutuhannya |

## 2. Skenario Lapangan

Pelanggan mengirim lima alat dalam satu pesan, lengkap dengan jumlah dan nomor teleponnya. Sales membacanya di ponsel sambil mengetik ulang di komputer.

Di baris keempat ia terganggu telepon masuk. Jumlahnya tertukar dengan baris di atasnya, dan satu alat terlewat. Kesalahannya baru ketahuan saat pelanggan membaca penawaran.

## 3. Latihan Langsung di Data Sandbox 2026

Salin pesan ini:

```text
Selamat pagi, saya Latihan dari PT Contoh Latihan
latihan@contoh-latihan.test
Mohon penawaran untuk:
1. Digital caliper 150 mm 3 unit
2. pH meter portable 2 pcs
3. Termometer inframerah
```

Baris ketiga sengaja tidak menyebut jumlah. Setelah selesai, klik **Batalkan** di inquiry latihannya, lalu **Ok**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Di Ruang Kerja Inquiry, klik **Baru**.
2. Tempel pesannya di kotak **Isian Cepat**. Hasil bacaannya langsung tampil. Bila Anda mengetik sendiri di kotak itu, klik **Baca Teks**.
3. Cocokkan hasilnya dengan pesan asli. Baris kuning bertanda **Perlu dicek** harus dilihat lebih dulu, terutama **Pelanggan**. Hilangkan centang **Ikut** pada baris yang bukan barang.
4. Klik **Terapkan**. Inquiry langsung tersimpan dan mendapat nomor, dengan kontak dan tab **Kebutuhan** yang sudah terisi.
5. Perbaiki jumlah yang ditandai, lalu klik **Cocokkan Produk**.

> **Estafet:** dari sini Anda melanjutkan ke [Penawaran Cepat](/help/SLB-L1-02). Bila Admin Sales yang mencatat, ia mengisi **PIC** dengan nama salesnya, dan inquiry itu muncul di Pekerjaan Saya milik sales tersebut.

## 5. Aturan & Guardrail di Balik Layar

- **Tidak ada yang tersimpan sebelum Terapkan diklik.** Yang tampil lebih dulu hanya hasil bacaan.
- **Isian yang sudah ada tidak ditimpa**, kecuali Anda mencentang **Timpa** di barisnya.
- **Jumlah yang tidak disebut diisi 1 dan ditandai kuning.** Itu usulan, bukan isi pesan.
- **Ukuran tetap menempel di nama barang.** "150 mm" adalah ukuran, jadi tidak dibaca sebagai jumlah.
- **Pelanggan lama dikenali** dari email, telepon, atau namanya, sehingga tidak dibuatkan kontak kedua. Yang hanya mirip diberi tanda **Perlu dicek** dan tidak dicentang.
- **Pesan WhatsApp bisa diambil tanpa disalin** lewat **Ambil dari WhatsApp** di daftar Inquiry, bila administrator sudah menyalakannya dan akun OmniCRM Anda sudah dipasangkan. Hanya pesan yang dicentang yang tersimpan.
- **Teks aslinya tersimpan** di catatan inquiry, jadi masih bisa dibandingkan minggu depan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Foto atau PDF hasil pindai tidak menghasilkan daftar | Isinya gambar, bukan teks. Berkasnya hanya dilampirkan | Ketik daftarnya di tab **Kebutuhan**, atau minta pelanggan mengirim teksnya |
| Kalimat salam ikut menjadi barang | Kalimatnya mirip nama barang | Hilangkan centang **Ikut** di barisnya sebelum **Terapkan** |
| Baris **Pelanggan** berisi nama yang tidak Anda kenal | Domain email atau namanya mirip dengan kontak lain. Itu baru dugaan, jadi tidak dicentang | Biarkan saja; **Nama Pelanggan Baru** yang dipakai. Bila memang pelanggan itu, centang barisnya |
| "Isi "Pelanggan" atau "Nama Pelanggan Baru" (atau pilih lead) lebih dulu" | Tidak ada pelanggan yang ikut diterapkan, misalnya karena usulannya baru dugaan | Klik **Tutup**, isi salah satunya, lalu **Terapkan** lagi |
| "Inquiry … sudah ditutup" | Inquiry itu sudah menang, kalah, atau batal | Klik **Buka Kembali**, atau buat inquiry baru |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah baris di tab **Kebutuhan** sama dengan jumlah barang di pesan.
- [ ] Setiap jumlah yang ditandai kuning sudah dicek ke pesan atau ditanyakan ke pelanggan.
- [ ] Pelanggannya terpilih, atau nama, email, dan teleponnya terisi.
