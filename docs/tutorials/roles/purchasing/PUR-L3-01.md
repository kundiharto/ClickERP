---
id: PUR-L3-01
title: "Pemasok menaikkan harga setelah kutipannya dipakai"
summary: "Catat kenaikan harga pemasok sebagai revisi kutipan dan hitung ulang modalnya. Sales dikabari sendiri untuk penawaran yang masih terbuka."
primary_role: purchasing
related_roles: [sales-b2b, finance]
department: "Pembelian & Gudang"
level: L3
category: edge_case
modules: [clickerp_pi_sourcing]
menu_paths:
  - "Produk Intelijen ▸ Sourcing ▸ Kutipan Pemasok"
  - "Produk Intelijen ▸ Sourcing ▸ Analisis Biaya"
  - "Insights ▸ Rekomendasi"
deep_links:
  - label: "Buka Kutipan Pemasok"
    url: "/odoo/action-clickerp_pi_sourcing.action_pi_quotation"
    required_permissions: [clickerp_pi_core.group_pi_cost]
  - label: "Buka Analisis Biaya"
    url: "/odoo/action-clickerp_pi_sourcing.action_pi_cost"
    required_permissions: [clickerp_pi_core.group_pi_cost]
tags: [harga naik, kutipan pemasok, revisi, analisis biaya, margin]
required_permissions: [clickerp_pi_core.group_pi_cost, sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Kutipan pemasok berstatus terverifikasi yang sudah dipakai di satu analisis biaya."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 9
automation_potential: none
friction_refs: []
key_buttons: ["Buat Revisi", "Verifikasi", "Tarik", "Buat Analisis Baru", "Ajukan ke Finance", "Pakai di Versi Penawaran"]
evidence_files:
  - addons/clickerp_pi_sourcing/models/quotation.py
  - addons/clickerp_pi_sourcing/models/cost.py
  - addons/clickerp_pi_sourcing/models/quote_cost.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Staf Pembelian | Merevisi kutipan dan menghitung ulang modal |
| Akuntan | Memeriksa perhitungan modalnya |
| Penyetuju Harga | Menyetujui harga jual yang baru |
| Sales | Menyesuaikan penawaran yang masih terbuka |

**Dipakai saat** pemasok mengubah harga yang sudah pernah dicatat dan dipakai. **Hasil akhirnya** harga jual memakai modal yang baru, dan harga lama tetap bisa ditelusuri.

## 2. Skenario Lapangan

Pemasok mengirim surat kenaikan harga delapan persen. Pembelian menyimpannya di folder, sementara tiga penawaran ke pelanggan masih memakai modal lama.

Satu di antaranya disetujui pelanggan minggu itu. Labanya hilang, dan tidak ada yang bisa menunjukkan kapan harganya berubah.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Produk Intelijen ▸ Sourcing ▸ Kutipan Pemasok**. Pilih satu yang sudah terverifikasi.
2. Klik **Buat Revisi**, naikkan harganya sedikit, lalu ikuti langkah di bawah.
3. Tunggu beberapa menit sebelum memeriksa analisis biaya lamanya. Tandanya dibuat di latar belakang.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf Pembelian**

1. Buka kutipan lamanya, lalu klik **Buat Revisi**. Kutipan yang sudah diverifikasi tidak bisa diubah langsung.
2. Ubah harga dan masa berlakunya sesuai surat pemasok. Lampirkan suratnya.
3. Klik **Verifikasi**. Kutipan lama berubah menjadi **Digantikan**.

> **Estafet ke Sales:** dalam beberapa menit, penawaran terbuka yang memuat produk itu diberi tanda dan pemiliknya mendapat saran di **Insights**. Anda tidak perlu mengabari satu per satu.

4. Buka analisis biaya lamanya. Setelah beberapa menit, analisis itu ditandai bahwa dasar biayanya berubah. Klik **Buat Analisis Baru**.
5. Periksa komponen biayanya, lalu klik **Ajukan ke Finance**.

> **Estafet ke Keuangan:** pengajuannya masuk ke **Persetujuan untuk Ditinjau**.

**Akuntan**

6. Periksa kurs dan biayanya, lalu klik **Setujui**. Bila biaya mendaratnya naik karena ongkos atau kurs, penawaran terbuka ikut ditandai.

**Staf Pembelian**

7. Di analisis yang sudah disetujui, klik **Pakai di Versi Penawaran** dan isi harga jualnya. Lalu klik **Ajukan Persetujuan**.

> **Estafet ke Penyetuju Harga:** sebut selisih modal lama dan baru.

**Penyetuju Harga**

8. Bandingkan harga jual dengan modal barunya, lalu klik **Setujui**.

**Sales**

9. Buka penawaran yang bertanda dari **Insights ▸ Rekomendasi**, lalu ubah harganya. Untuk yang sudah terkirim, klik **Buat Revisi** dulu. Bila harganya tidak perlu diubah, klik **Harga Tetap**.

## 5. Aturan & Guardrail di Balik Layar

- **Harga jual tidak berubah sendiri.** Versi penawaran yang lama tetap berlaku sampai versi barunya disetujui.
- **Pemilik produk mendapat tugas "Revalidasi komersial"** setiap kali modal produknya berubah.
- **Kutipan lama tidak dihapus.** Riwayatnya menjawab kapan harga berubah dan siapa yang mencatat.
- **Janji yang sudah disepakati tetap berlaku.** Pesanan yang sudah dikonfirmasi tidak ikut naik dan tidak ditandai.
- **Sales hanya melihat nama produknya.** Harga beli, pemasok, dan besar kenaikannya tidak ditampilkan.
- **Tandanya hilang** setelah harganya diubah atau **Harga Tetap** diklik. Pilihan itu tercatat di riwayat penawaran.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kutipannya terkunci | Sudah diverifikasi | Klik **Buat Revisi** |
| Analisis lama belum bertanda | Prosesnya berjalan di latar belakang | Tunggu beberapa menit, lalu segarkan halamannya |
| Penawarannya tidak bertanda padahal modalnya naik | Kenaikannya di bawah batas di **Pengaturan Sourcing**, analisis biaya barunya belum disetujui, atau barangnya kini diambil dari pemasok lain yang tidak lebih mahal | Periksa ketiganya. Harga yang diubah langsung di data produk tidak terbaca, jadi kabari sales-nya sendiri |
| Pemasok membatalkan harganya, tanpa harga pengganti | Tidak ada angka untuk direvisi | Klik **Tarik** dan tulis alasannya |
| Pelanggan menyetujui harga lama lebih dulu | Penawarannya masih berlaku | Hormati harganya, atau negosiasikan bersama Manajer Penjualan |

## 7. Checklist Selesai dengan Benar

- [ ] Kutipan lama berstatus **Digantikan**, dan yang baru terverifikasi.
- [ ] Versi penawaran yang aktif memakai analisis biaya yang baru.
- [ ] Tidak ada penawaran terbuka yang masih bertanda perlu ditinjau.
