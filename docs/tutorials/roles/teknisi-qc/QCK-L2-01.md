---
id: QCK-L2-01
title: "Siapkan titik pemeriksaan untuk kategori alat ukur tertentu"
summary: "Buat uji ukur bertoleransi untuk satu jenis alat, dan pastikan setiap kategorinya terpilih agar tidak ada barang yang lolos tanpa diperiksa."
primary_role: teknisi-qc
related_roles: [gudang, produksi]
department: "Teknik & Layanan"
level: L2
category: variation
modules: [clickerp_quality]
menu_paths:
  - "Mutu ▸ Konfigurasi ▸ Titik Kontrol"
  - "Mutu ▸ Kontrol ▸ Pemeriksaan Mutu"
deep_links:
  - label: "Buka Titik Kontrol"
    url: "/odoo/action-clickerp_quality.action_quality_point"
    required_permissions: [clickerp_quality.group_quality_manager]
  - label: "Buka Pemeriksaan Mutu"
    url: "/odoo/action-clickerp_quality.action_quality_check"
    required_permissions: [clickerp_quality.group_quality_user, clickerp_roles.group_business_view, mrp.group_mrp_user, stock.group_stock_user]
tags: [titik kontrol, toleransi, kategori, uji ukur, mutu, penerimaan]
required_permissions: [clickerp_quality.group_quality_manager, clickerp_quality.group_quality_user, stock.group_stock_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Mutu ▸ Konfigurasi ▸ Titik Kontrol. Ada dua titik lulus atau gagal: pemeriksaan fisik saat penerimaan dan uji fungsi sebelum kirim."
last_verified_at: "2026-12-27"
friction_level: high_friction
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-QC-03, FRIC-QC-02]
key_buttons: ["Terapkan Preset", "Simpan sebagai Preset", "Konfirmasi Hasil Ukur", "Gagal"]
evidence_files:
  - addons/clickerp_quality/models/quality.py
  - addons/clickerp_quality/models/integration.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer Mutu |
| **Dibantu oleh** | Teknisi QC (menjalankan ujinya) dan Gudang (menerima barangnya) |
| **Dipakai saat** | Satu jenis alat perlu diukur, sedangkan barang lain cukup dilihat |
| **Yang harus sudah ada** | Nilai acuan dan toleransi dari datasheet, serta alat pembandingnya |
| **Hasil akhir** | Setiap alat jenis itu tertahan sampai hasil ukurnya masuk toleransi |

## 2. Skenario Lapangan

Pressure gauge datang bersama lima puluh kabel. Kabelnya cukup dihitung, tetapi gauge-nya harus dibandingkan dengan alat acuan.

Titik kontrol yang ada hanya menanyakan "lulus atau gagal". Teknisi mengklik lulus setelah melihat bentuknya. Sebulan kemudian pelanggan mengembalikan gauge yang pembacaannya meleset.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Mutu ▸ Konfigurasi ▸ Titik Kontrol**, lalu buka "Fisik, kelengkapan, dan nomor seri".
2. Baca daftar **Kategori Produk**-nya. Setiap jenis alat ditulis satu per satu.
3. Bandingkan dengan "Uji fungsi sebelum kirim". Perhatikan **Tipe Operasi Stok** dan **Jenis Uji**-nya. Jangan mengubahnya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Titik Kontrol** dan klik **Baru**. Beri judul yang menyebut ujinya, misalnya "Uji ukur tekanan 10 bar".
2. Pilih **Jenis Uji** **Pengukuran**, lalu isi **Nilai Acuan**, **Batas Bawah**, **Batas Atas**, dan **Satuan**.
3. Pilih **Tipe Operasi Stok**: **Penerimaan** untuk memeriksa saat datang, atau **Order Pengiriman** untuk memeriksa sebelum kirim.
4. Pilih **Kategori Produk**. Tambahkan setiap kategori yang dimaksud satu per satu, termasuk kategori di bawahnya.
5. Biarkan **Wajib** tercentang, lalu tulis cara mengujinya di **Petunjuk**.
6. Baca peringatan di formulirnya. Bila tertulis titik ini berlaku untuk semua produk, kategorinya belum terpilih.
7. Coba dengan satu penerimaan sungguhan yang berikutnya, dan pastikan pemeriksaannya muncul.

> **Estafet ke Teknisi QC:** beri tahu alat acuan mana yang dipakai dan berapa toleransinya. Ia mengisi **Hasil Ukur**, lalu mengklik **Konfirmasi Hasil Ukur**.

> **Estafet ke Gudang:** kabari bahwa penerimaan jenis ini akan tertahan sampai diperiksa, supaya jadwal kirimnya memperhitungkan waktu uji.

## 5. Aturan & Guardrail di Balik Layar

- **Hasil di luar toleransi tidak bisa diluluskan.** Teknisi harus menandainya **Gagal**.
- **Titik yang wajib menahan transfernya.** Tombol validasi menyebutkan pemeriksaan mana yang belum dilakukan.
- **Kategori induk tidak mencakup kategori di bawahnya.** Memilih "Pressure" tidak otomatis memeriksa "Pressure ▸ Digital Gauge".
- **Hanya transfer baru yang ikut diperiksa.** Penerimaan yang sudah disiapkan sebelum titiknya dibuat tidak berubah.
- **Hanya Manajer Mutu yang bisa membuat titik kontrol.** Teknisi mengerjakan pemeriksaannya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Alatnya masuk stok tanpa diperiksa | Produknya berada di kategori anak yang tidak dipilih | Tambahkan kategori itu ke titik kontrolnya, lalu periksa barang yang terlanjur masuk |
| Kabel dan baut ikut tertahan | Kategori dan produknya kosong, jadi berlaku untuk semua | Isi kategorinya |
| Titiknya tidak pernah muncul | **Tipe Operasi Stok** belum dipilih | Pilih **Penerimaan** atau **Order Pengiriman** |
| Batasnya ditolak | **Batas Bawah** lebih besar daripada **Batas Atas** | Periksa angkanya. Tulis batasnya, bukan selisihnya |
| Satu pemeriksaan untuk 20 unit | Pemeriksaan dibuat per barang dalam transfer, bukan per unit | Ikuti [Satu penerimaan berisi 20 unit berseri dan tiap unit harus diukur](/help/QCK-L3-02) |
| Alatnya gagal uji | Pembacaannya di luar toleransi | Ikuti [Barang impor gagal uji saat diterima: tahan, catat, minta tindakan](/help/QCK-L3-01) |

## 7. Checklist Selesai dengan Benar

- [ ] Batas bawah dan batas atas berasal dari datasheet.
- [ ] Setiap kategori yang dimaksud terpilih, termasuk kategori anaknya.
- [ ] Peringatan "berlaku untuk SEMUA produk" tidak tampil.
- [ ] Penerimaan berikutnya memunculkan pemeriksaannya.
