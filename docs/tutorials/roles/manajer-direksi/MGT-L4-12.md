---
id: MGT-L4-12
title: "Menilai usulan pembagian prospek sebelum dinyalakan"
summary: "Bandingkan pembagian menurut sistem dengan kenyataannya, lalu coba aturan lain di simulasi."
primary_role: manajer-direksi
related_roles: [sales-b2b]
department: "Manajemen"
level: L4
category: control_strategy
modules: [clickerp_sales_allocation]
menu_paths:
  - "CRM ▸ Laporan ▸ Perbandingan Pembagian"
  - "CRM ▸ Laporan ▸ Usulan Pembagian"
  - "CRM ▸ Laporan ▸ Simulasi Pembagian"
  - "CRM ▸ Konfigurasi ▸ Aturan Khusus Pembagian"
deep_links:
  - label: "Buka Simulasi Pembagian"
    url: "/odoo/action-clickerp_sales_allocation.action_simulation"
    required_permissions: [sales_team.group_sale_manager]
tags: [prospek, pembagian, giliran, jatah, bayangan, simulasi, inquiry, beban kerja]
required_permissions: [sales_team.group_sale_manager]
visibility: role_restricted
status: verified
sandbox_anchor: "CRM ▸ Laporan ▸ Simulasi Pembagian. Jalankan dengan rentang bawaan; tidak ada dokumen yang berubah."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Jalankan", "Jadikan Aturan yang Berlaku"]
evidence_files:
  - addons/clickerp_sales_allocation/models/allocation.py
  - addons/clickerp_sales_allocation/models/simulation.py
  - addons/clickerp_sales_allocation/models/policy.py
  - addons/clickerp_sales_allocation/lib/queue.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Manajer Penjualan | Membandingkan, mencoba aturan, dan memutuskan |
| Sales | Tidak ada. Inquiry tetap dikerjakan seperti biasa |

**Dipakai saat** pengingat **Tinjau Pembagian Prospek** muncul, atau saat pembagian prospek terasa timpang. **Hasil akhirnya** keputusan: aturannya sudah pas, atau perlu diubah dulu.

## 2. Skenario Lapangan

Dua sales mengeluh jarang mendapat prospek baru, sedangkan satu orang kewalahan. Tidak ada angka yang bisa ditunjukkan, jadi pembicaraannya berputar di perasaan.

Mode bayangan sudah berjalan dua minggu. Tiap prospek punya catatan: siapa yang menanganinya, siapa yang akan dipilih sistem, dan apa sebabnya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Simulasi Pembagian**, lalu klik **Jalankan** tanpa mengubah apa pun.
2. Bandingkan kolom **Kenyataan** dan **Simulasi** tiap sales.
3. Ubah **Pengaruh Indeks Performa** ke **Tidak dipakai**, jalankan lagi, dan lihat siapa yang bergeser.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Perbandingan Pembagian**. Lihat siapa yang batangnya paling berbeda antara **Kenyataan** dan **Usulan Sistem**.
2. Buka **Usulan Pembagian**, saring **Berbeda dari Kenyataan**, lalu buka beberapa. Baca sebabnya di bagian atas, dan sebab tiap calon di **Semua Calonnya**.
3. Ada usulan yang keliru karena keahliannya? Klik **Buat Aturan Khusus** di usulan itu. Kebutuhan dan salesnya sudah terisi. Sisakan kata yang khas, pilih **Hanya mereka** atau **Mereka didahulukan**, lalu simpan.
4. Bagiannya terlalu condong ke satu orang? Buka **Simulasi Pembagian**, lalu klik **Bandingkan Beberapa Susunan**. Klik **Pakai** di susunan yang cocok; yang paling merata sudah ditandai.
5. Hasilnya cocok? Klik **Jadikan Aturan yang Berlaku**. Usulan berikutnya memakai aturan itu.
6. Usulannya sudah bisa dipercaya? Pilih **Dibantu** di **Konfigurasi ▸ Performa dan Beban Sales**, tab **Pembagian Prospek**. Sejak itu usulannya tampil di Inquiry, dan prospeknya berpindah setelah Anda klik **Serahkan ke Usulannya**.

> **Estafet ke ketua tim:** bicarakan hasilnya dengan ketua tim sebelum pembagian otomatis dipertimbangkan.

## 5. Aturan & Guardrail di Balik Layar

- **Dalam mode Bayangan tidak ada penanggung jawab yang berubah.** Dalam mode Dibantu, baru berubah setelah Manajer Penjualan atau ketua timnya menyetujui.
- **Memilih orang lain memindahkan gilirannya juga,** jadi yang tidak jadi menerima tidak dirugikan.
- **PJ kontak pelanggannya tidak ikut berganti.** Itu punya persetujuannya sendiri.
- **Pelanggan yang masih dilayani tidak dibagi.** Yang terlindungi tetap ke PJ-nya, dan yang permintaannya masih terbuka tetap ke sales yang melayaninya.
- **Indeks rendah tidak menutup kesempatan.** Selama tersedia dan sanggup, setiap sales tetap mendapat bagian.
- **Tanpa acakan.** Keadaan yang sama selalu menghasilkan pilihan yang sama.
- **Usulan yang sudah tercatat tidak bisa diubah,** dan aturan yang dipakainya ikut tersimpan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Usulan Pembagian kosong | Belum ada Inquiry baru sejak bayangannya menyala | Tunggu, atau pakai **Simulasi Pembagian** untuk prospek yang sudah lewat |
| Seorang sales tidak pernah diusulkan | Ia ditandai tidak ikut menerima prospek, atau selalu penuh | Periksa tab **Kapasitas** miliknya di **Performa dan Beban** |
| Hasilnya **Belum Ada yang Bisa** | Semua calon penuh, cuti, atau bukan pemegang bidangnya | Baca kolom **Syarat** tiap calon |
| Sebagian besar **Tetap ke PJ-nya** | Pelanggannya memang pelanggan lama | Wajar. Yang dibagi hanya pelanggan baru dan yang sudah tidak terlindungi |
| **Jadikan Aturan yang Berlaku** hilang | Isiannya diubah setelah simulasi dijalankan | Klik **Jalankan** lagi, lihat hasilnya, baru terapkan |
| Tombolnya **Buka Aturan Khususnya** | Yang menanganinya ditolak oleh aturan **Hanya mereka** yang sudah ada | Klik, lalu tambahkan namanya di aturan itu bila memang memegang bidangnya |
| Aturan khusus tidak pernah kena | Katanya terlalu lengkap, atau kotanya ikut diisi padahal bidangnya berlaku di mana saja | Sisakan kata yang khas, dan kosongkan kotanya |
| Hasilnya **Gagal Dihitung** | Ada galat saat menghitung | Dicoba lagi sendiri tiap jam, paling banyak lima kali |
| Ingin berhenti | | Pilih **Mati** di **Konfigurasi ▸ Performa dan Beban Sales**, tab **Pembagian Prospek** |

## 7. Checklist Selesai dengan Benar

- [ ] Beberapa usulan yang berbeda sudah dibaca sebabnya.
- [ ] Bidang yang hanya dikuasai orang tertentu sudah punya Aturan Khusus.
- [ ] Aturan baru sudah disimulasikan sebelum dijadikan aturan yang berlaku.
