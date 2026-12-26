---
id: PRD-L3-02
title: "Komponen diganti padahal order produksi lama masih berjalan"
summary: "Ganti komponen lewat ECO supaya order baru memakai resep baru, sementara order yang sudah dibuka selesai dengan resep lamanya."
primary_role: produksi
related_roles: [teknisi-qc, purchasing]
department: "Teknik & Layanan"
level: L3
category: edge_case
modules: [clickerp_plm, mrp]
menu_paths:
  - "Manufaktur ▸ Produk ▸ Perubahan Teknik (ECO)"
  - "Manufaktur ▸ Operasi ▸ Order Produksi"
deep_links:
  - label: "Buka Perubahan Teknik (ECO)"
    url: "/odoo/action-clickerp_plm.action_eco"
    required_permissions: [mrp.group_mrp_user]
  - label: "Buka Order Produksi"
    url: "/odoo/manufacturing"
    required_permissions: [clickerp_roles.group_business_view, mrp.group_mrp_manager, mrp.group_mrp_user]
tags: [eco, resep, bom, ganti komponen, revisi]
required_permissions: [mrp.group_mrp_user, clickerp_quality.group_quality_user, purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Produk rakitan yang punya resep dan satu order produksi yang belum selesai."
last_verified_at: "2026-12-26"
friction_level: high_friction
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-ECO-01, FRIC-ECO-02]
key_buttons: ["Buat / Buka Revisi BoM", "Bandingkan Perubahan", "Tahap Berikutnya", "Terapkan Perubahan"]
evidence_files:
  - addons/clickerp_plm/models/eco.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Manajer Produksi | Membuat ECO, merevisi resep, dan menerapkannya |
| Penyetuju teknik | Memeriksa perubahannya |
| Supervisor Produksi | Menyelesaikan order yang sudah berjalan |
| Staf Pembelian | Menghentikan pembelian komponen lama |

**Dipakai saat** sebuah komponen tidak diproduksi lagi atau harus diganti. **Hasil akhirnya** order baru memakai komponen baru, dan setiap order lama punya keputusan.

## 2. Skenario Lapangan

Pemasok menghentikan produksi sebuah sensor. Resepnya langsung diganti, padahal tiga order masih berjalan dengan sensor lama.

Operator bingung karena bahan di meja berbeda dengan daftar terbaru. Pembelian juga masih memesan sensor lama.

## 3. Latihan Langsung di Data Sandbox 2026

1. Pilih produk rakitan yang punya resep. Buat satu order produksi kecil dan konfirmasi.
2. Buat ECO untuk produk itu, lalu ganti satu komponennya.
3. Setelah diterapkan, buat order kedua. Bandingkan komponen keduanya.

## 4. Langkah Penyelesaian & Titik Estafet

**Manajer Produksi**

1. Buka **Manufaktur ▸ Produk ▸ Perubahan Teknik (ECO)**, lalu buat baru. Isi judul, produk, resepnya, dan alasannya.
2. Klik **Buat / Buka Revisi BoM**. Ganti komponennya di resep revisi itu. Resep yang dipakai sekarang belum berubah.
3. Kembali ke ECO, klik **Bandingkan Perubahan**. Pastikan hanya komponen yang dimaksud yang berubah.
4. Klik **Tahap Berikutnya** sampai tahap persetujuan.

> **Estafet ke penyetuju teknik:** ia mendapat aktivitas untuk meninjau. Lampirkan alasan teknis dan hasil ujinya.

**Penyetuju teknik**

5. Buka ECO-nya, periksa perbandingannya, lalu setujui.

**Manajer Produksi**

6. Sebelum menerapkan, buka **Order Produksi**. Catat order yang belum selesai untuk produk itu dan putuskan nasib masing-masing.
7. Klik **Terapkan Perubahan**. Resep lama diarsipkan dan resep baru berlaku.

> **Estafet ke Supervisor:** sebutkan order mana yang diteruskan dengan komponen lama.

> **Estafet ke Pembelian:** sebutkan komponen yang berhenti dipesan dan penggantinya.

## 5. Aturan & Guardrail di Balik Layar

- **Order yang sudah dibuka tetap memakai resep lama.** Isinya tidak berubah saat ECO diterapkan, supaya bahan yang sudah disiapkan tetap cocok.
- **Order baru langsung memakai resep baru.**
- **Tidak ada tanda di order lama.** Sistem tidak menunjukkan order mana yang terdampak, jadi langkah 6 dikerjakan sendiri.
- **ECO tidak bisa diterapkan sebelum semua persetujuan wajibnya selesai.** Hanya orang yang ditunjuk yang bisa menyetujui.
- **Supervisor boleh mengusulkan ECO, tetapi resep revisinya dibuat Manajer Produksi.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Anda tidak termasuk penyetuju" | Persetujuannya ditunjuk ke orang lain | Hubungi nama yang tertera di aktivitas ECO |
| Penyetuju yang ditunjuk ditolak karena tidak punya akses | Ia hanya berperan Direktur, tanpa hak Manufaktur | Minta Administrator memberi hak Manufaktur, atau tunjuk penyetuju teknik yang sudah memilikinya |
| "ECO belum dapat diterapkan" | Tahap atau persetujuannya belum selesai | Lihat persetujuan yang masih tertunda di ECO itu |
| Komponen lama habis sebelum order lama selesai | Order lama tetap meminta komponen lama | Batalkan yang belum mulai, lalu buat ulang supaya memakai resep baru |

## 7. Checklist Selesai dengan Benar

- [ ] Order baru memuat komponen pengganti.
- [ ] Setiap order lama punya keputusan: diteruskan atau dibuat ulang.
- [ ] Pembelian sudah berhenti memesan komponen lama.
