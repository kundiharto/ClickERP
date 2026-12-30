---
id: MGT-L4-13
title: "Membagi komisi pesanan yang dikerjakan dua orang"
summary: "Baca siapa mengerjakan apa beserta buktinya, sesuaikan persennya, lalu setujui atau tolak."
primary_role: manajer-direksi
related_roles: [sales-b2b, sales-proyek, hr-ga]
department: "Manajemen"
level: L4
category: control_strategy
modules: [clickerp_sales_attribution, clickerp_hcm_commission]
menu_paths:
  - "Laporan Penjualan ▸ Kontribusi ▸ Per Pesanan"
  - "Laporan Penjualan ▸ Kontribusi ▸ Per Orang"
  - "CRM ▸ Konfigurasi ▸ Kontribusi Penjualan"
deep_links:
  - label: "Buka Kontribusi per Pesanan"
    url: "/odoo/action-clickerp_sales_attribution.action_attribution"
    required_permissions: [sales_team.group_sale_salesman, clickerp_sales_attribution.group_approver]
tags: [komisi, kontribusi, pembagian, prospek, peluang, alih sales, persetujuan]
required_permissions: [clickerp_sales_attribution.group_approver]
visibility: role_restricted
status: verified
sandbox_anchor: "Laporan Penjualan ▸ Kontribusi ▸ Per Pesanan. Bila semua pesanan dikerjakan satu orang, daftarnya memang kosong."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_sales_attribution/models/attribution.py
  - addons/clickerp_sales_attribution/models/links.py
  - addons/clickerp_sales_attribution/lib/sharing.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Penyetuju | Membaca buktinya, menyesuaikan persennya, dan memutuskan |
| Sales yang ikut | Mencatat bantuan yang belum tertulis, beserta buktinya |
| Penggajian | Menghitung komisi seperti biasa. Pembagiannya sudah terisi |

**Dipakai saat** ada permintaan persetujuan **Pembagian Kontribusi Penjualan**, atau saat dua sales memperdebatkan satu pesanan. **Hasil akhirnya** komisi faktur itu terbagi menurut keputusan orang yang tidak ikut menerimanya.

## 2. Skenario Lapangan

Budi menemukan sebuah pabrik dan menggarapnya dua bulan. Pelanggannya lalu dialihkan ke Ani, dan seminggu kemudian pesanannya jadi atas nama Ani.

Seluruh komisinya masuk ke Ani. Budi merasa kerjanya hilang, dan prospek berikutnya ia simpan sendiri.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Per Pesanan** dan pilih satu pesanan yang dikerjakan beberapa orang.
2. Baca **Siapa Mengerjakan Apa**, lalu cocokkan dengan persen di **Pembagian**.
3. Buka **Per Orang** untuk melihat siapa yang banyak menemukan prospek tetapi jarang menutupnya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka permintaannya dari **Persetujuan**, atau dari **Laporan Penjualan ▸ Kontribusi ▸ Per Pesanan** dengan saringan **Menunggu Persetujuan**.
2. Baca **Siapa Mengerjakan Apa**. Tiap baris menyebut buktinya, misalnya lamanya seseorang memegang peluang itu.
3. Persennya kurang tepat? Ubah langsung di **Pembagian** sampai jumlahnya 100%.
4. Klik **Setujui**. Bila tidak perlu dibagi, tulis alasannya di **Catatan Keputusan**, lalu klik **Tolak**.
5. Sering menyesuaikan bobot yang sama? Ubah bobotnya sekali di **CRM ▸ Konfigurasi ▸ Kontribusi Penjualan**.

> **Estafet ke Penggajian:** fakturnya langsung punya **Pembagian Komisi**, dan komisi bulan itu dihitung dari sana.

## 5. Aturan & Guardrail di Balik Layar

- **Tanpa persetujuan, tidak ada yang berubah.** Komisinya tetap untuk penjual di fakturnya.
- **Yang ikut menerima bagian tidak bisa memutuskan,** termasuk manajer yang ikut menjual.
- **Pengalihan tidak menghapus riwayat.** Lamanya tiap orang memegang peluang dihitung dari riwayatnya.
- **Kontribusi yang dicatat orang diperiksa dulu,** oleh orang lain yang bukan pencatatnya.
- **Komisi yang sudah terkunci tidak disentuh.** Selisihnya dicatat sebagai penyesuaian di Komisi Bulanan.
- **Penemu Proyek Pasar bawaannya hanya diakui,** tanpa bagian komisi. Beri bobot bila kebijakannya berbeda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pesanannya tidak ada di daftar | Baru dikonfirmasi, atau hanya dikerjakan satu orang | Tunggu sebentar, atau hapus saringan **Dikerjakan Beberapa Orang** |
| Tidak diajukan sendiri | Bagian orang lain di bawah batas usulan | Klik **Ajukan Pembagian** bila memang perlu |
| Tertulis belum punya data karyawan | Akunnya belum terhubung ke karyawan | Minta SDM menghubungkannya, lalu klik **Ajukan Pembagian** |
| Fakturnya tidak ikut terbagi | Komisinya sudah terkunci, atau pembagiannya diisi tangan | Catat penyesuaian di Komisi Bulanan |
| Disetujui, lalu ada bukti baru | | Klik **Tinjau Ulang**, sesuaikan, lalu ajukan lagi |

## 7. Checklist Selesai dengan Benar

- [ ] Bukti tiap orang sudah dibaca, bukan hanya persennya.
- [ ] Jumlah pembagiannya 100%.
- [ ] Penyetujunya tidak ikut menerima bagian.
