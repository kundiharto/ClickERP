---
id: ITM-L2-09
title: "Memasukkan data awal dari Excel tanpa membuat data ganda"
summary: "Kontak, produk, dan karyawan masuk sekaligus, setelah diuji dengan sedikit baris lebih dulu."
primary_role: it-markom
related_roles: [admin-sales-cs, finance, hr-ga]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [base, clickerp_partner_dedupe]
menu_paths:
  - "Kontak ▸ Kontak"
  - "Penjualan ▸ Produk ▸ Produk"
deep_links:
  - label: "Buka Kontak"
    url: "/odoo/contacts"
    required_permissions: [base.group_partner_manager, base.group_user_regular]
  - label: "Buka Produk"
    url: "/odoo/products"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
tags: [impor excel, data awal, migrasi, csv, unggah kontak, saldo awal]
required_permissions: [base.group_system]
visibility: admin_only
status: verified
sandbox_anchor: null
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 8
automation_potential: partial
friction_refs: []
key_buttons: ["Baru"]
evidence_files:
  - docs/partner-dedupe-and-places.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Administrator |
| **Dibantu oleh** | Pemilik datanya: Penjualan, Keuangan, atau SDM |
| **Dipakai saat** | Mulai memakai aplikasi, atau menerima daftar dari sistem lain |
| **Yang harus sudah ada** | File Excel yang sudah dibersihkan, dan cadangan data |
| **Hasil akhir** | Datanya masuk lengkap, tanpa salinan |

## 2. Skenario Lapangan

Daftar pelanggan dari sistem lama langsung diunggah. Setengahnya sudah ada di aplikasi.

Kini setiap pelanggan besar tercatat dua atau tiga kali, dan membereskannya butuh berminggu-minggu.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kontak**, klik ikon roda gigi, lalu **Impor**. Klik **Template untuk Kontak** untuk mengunduh contohnya.
2. Isi tiga baris karangan, unggah, lalu klik **Tes**. **Tes tidak menyimpan apa pun.** Keluar setelah selesai.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Cadangkan datanya dulu:** klik **Cadangkan Sekarang** di **Pengaturan ▸ Pencadangan**, lalu tunggu sampai berhasil. Lihat [pencadangan](/help/ITM-L4-04).
2. Unduh contohnya dari layar **Impor**. Salin data Anda ke kolomnya, satu baris satu data.
3. **Bersihkan di Excel:** hapus baris kembar, samakan penulisan nama, dan pastikan nomor telepon serta NPWP tidak berubah menjadi angka seperti 8,12E+11.

> **Estafet ke pemilik datanya:** minta mereka memeriksa dua puluh baris acak sebelum diunggah.

4. Unggah **sepuluh baris dulu**. Cocokkan tiap kolom, lalu klik **Tes**.
5. Baca kotak kuningnya: baris yang telepon, email, NPWP, atau NIK-nya keliru disebut nomornya. Betulkan di Excel, lalu **Tes** lagi. Bila tidak ada pesan merah, klik **Impor**. Buka kesepuluh datanya dan periksa satu per satu.
6. Baru unggah sisanya, paling banyak sekitar seribu baris sekali jalan.
7. Urutannya: kontak, produk, daftar harga, lalu karyawan. Saldo awal **dimasukkan paling akhir**, bersama akuntan.
8. Buka [daftar kontak ganda](/help/ITM-L3-04), lalu gabungkan yang masih kembar.

## 5. Aturan & Guardrail di Balik Layar

- **Hanya administrator yang mendapat hak ekspor.** Impor juga sebaiknya lewat satu orang, supaya tidak ada yang mengunggah file yang sama.
- **Kontak yang mirip ditahan sampai ada alasannya.** Isi kolom alasannya hanya bila memang orang yang berbeda.
- **Tes hanya memeriksa bentuknya.** Nomor yang benar bentuknya tetapi sudah tidak aktif tetap lolos. Kotak kuning juga tidak menahan impor, jadi bacalah sebelum lanjut.
- **Untuk memperbarui data yang sudah ada,** ekspor dulu beserta kolom ID-nya. Tanpa ID, aplikasi membuat data baru.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pesan merah menyebut nilai yang tidak ditemukan | Kategori atau provinsinya belum ada | Buat dulu, atau samakan penulisannya |
| Angka nol di depan hilang | Excel mengubahnya menjadi angka | Ubah kolomnya menjadi teks sebelum mengetik |
| Semua data menjadi ganda | File yang sama diunggah dua kali | Hentikan. Pulihkan dari cadangan bila belum ada transaksi baru |
| Produknya ribuan | Butuh kategori dan satuan | Impor kategori dulu, lalu produknya per kategori |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah data di layar sama dengan jumlah baris di Excel.
- [ ] Dua puluh data acak sudah diperiksa pemiliknya.
- [ ] File yang diunggah disimpan, beserta tanggalnya.
