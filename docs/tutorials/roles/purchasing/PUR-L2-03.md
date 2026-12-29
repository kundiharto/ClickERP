---
id: PUR-L2-03
title: "Minta harga ke tiga pemasok lalu bandingkan"
summary: "Kumpulkan harga beberapa pemasok dalam satu permintaan, bandingkan berdampingan, lalu catat mengapa yang satu dipilih."
primary_role: purchasing
related_roles: [gudang, manajer-direksi]
department: "Pembelian & Gudang"
level: L2
category: variation
modules: [purchase, clickerp_pi_sourcing]
menu_paths:
  - "Produk Intelijen ▸ Sourcing ▸ Permintaan Discovery"
  - "Pembelian ▸ Order ▸ Permintaan Penawaran"
deep_links:
  - label: "Buka Permintaan Discovery"
    url: "/odoo/action-clickerp_pi_sourcing.action_pi_discovery"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Permintaan Penawaran"
    url: "/odoo/purchase"
    required_permissions: [clickerp_roles.group_business_view, purchase.group_purchase_manager, purchase.group_purchase_user]
tags: [bandingkan pemasok, tiga pemasok, sourcing, discovery, harga beli, lead time]
required_permissions: [clickerp_pi_core.group_pi_cost, purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Sourcing ▸ Permintaan Discovery. Buka satu yang sudah selesai dan baca tab Kandidat & Perbandingan."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 8
automation_potential: none
friction_refs: []
key_buttons: ["Mulai Cari", "Kandidat Ditemukan", "Mulai Verifikasi Teknis", "Selesaikan"]
evidence_files:
  - addons/clickerp_pi_sourcing/models/discovery.py
  - addons/clickerp_pi_sourcing/models/verification.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Pembelian |
| **Dibantu oleh** | Verifikator Teknis, Gudang (kebutuhan stok), dan Manajer |
| **Dipakai saat** | Pembelian cukup besar, atau pemasok lamanya tidak lagi cocok |
| **Yang harus sudah ada** | Kebutuhan yang jelas: barang apa, berapa, dan kapan |
| **Hasil akhir** | Satu pemasok terpilih, dengan alasan yang bisa dibaca orang lain |

## 2. Skenario Lapangan

Tiga pemasok mengirim penawaran: satu PDF, satu email, satu foto. Semuanya disalin ke lembar kerja.

Yang termurah dipilih. Belakangan ketahuan harganya belum termasuk ongkos kirim, garansinya hanya tiga bulan, dan lembar kerjanya sudah tidak ditemukan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu **Permintaan Discovery** yang sudah selesai.
2. Di tab **Kandidat & Perbandingan**, bandingkan **Biaya Mendarat / Unit**, **Lead Time (hari)**, dan **Garansi (bulan)**.
3. Buka tab **Hasil** dan baca alasan pemilihannya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Permintaan Discovery**, lalu klik **Baru**. Isi **Yang Dicari**, **Jumlah Permintaan**, dan **Tenggat**.
2. Klik **Mulai Cari**, lalu minta harga ke tiga pemasok dengan jumlah dan syarat yang sama.
3. Di tab **Kandidat & Perbandingan**, tambahkan satu baris untuk setiap pemasok. Produknya boleh sama.
4. Setiap kali penawarannya datang, klik **Buat Kutipan** di barisnya. Kutipannya tersambung sendiri ke perbandingan ini.
5. Buat **Analisis Biaya** untuk yang barangnya diimpor, supaya yang dibandingkan biaya sampai gudang.
6. Klik **Kandidat Ditemukan**, lalu **Mulai Verifikasi Teknis**.
7. Bandingkan harga, lama kirim, dan garansinya, lalu klik **Pilih** di baris yang terbaik.
8. Tulis alasannya di tab **Hasil**, lalu klik **Selesaikan**. Setelah itu, buka kutipan yang terpilih dan klik **Buat Permintaan Pembelian**.

> **Estafet ke Verifikator Teknis:** yang menyatakan spesifikasinya cocok adalah Verifikator Teknis. Kirim datasheet setiap kandidat.

> **Estafet ke Manajer:** saat pesanannya diminta persetujuan, sebutkan nomor permintaan ini supaya perbandingannya bisa dibaca.

## 5. Aturan & Guardrail di Balik Layar

- **Tanda Termurah, Tercepat, dan Garansi Terlama dihitung sendiri.** Termurah dihitung dari biaya mendarat, jadi kandidat tanpa analisis biaya tidak ikut dibandingkan.
- **Tidak bisa diselesaikan sebelum yang dipilih lulus verifikasi teknis.** Murah tetapi tidak cocok bukan pilihan.
- **Alasan menolak kandidat ikut tersimpan**, sehingga tahun depan tidak perlu mengulang dari nol.
- **Pesanannya lahir dari kutipan yang terpilih**, sebagai draf. Isinya sudah tersalin, dan Anda yang memeriksa lalu mengonfirmasinya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tidak ada tanda Termurah | Analisis biayanya belum ada | Buat **Analisis Biaya** di kutipan setiap kandidat |
| **Selesaikan** ditolak | Verifikasi teknisnya belum lulus | Hubungi Verifikator Teknis |
| Hanya satu pemasok yang menjawab | Yang lain terlambat atau tidak menjual | Catat siapa saja yang sudah dihubungi, lalu putuskan bersama Manajer |
| Jumlah atau syaratnya berbeda-beda | Permintaannya tidak sama | Minta penawaran ulang dengan jumlah dan syarat yang sama |
| Tidak ada yang cocok | Barangnya sudah tidak diproduksi | Klik **Tidak Bisa Dipenuhi** dan tulis alasannya |

## 7. Checklist Selesai dengan Benar

- [ ] Semua pemasok ditanya dengan jumlah dan syarat yang sama.
- [ ] Yang dibandingkan biaya sampai gudang, bukan harga pabrik.
- [ ] Yang dipilih lulus verifikasi teknis.
- [ ] Alasannya bisa dipahami orang yang tidak ikut memilih.
