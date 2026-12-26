---
id: PRD-L3-03
title: "Bongkar unit rakitan untuk mengambil kembali komponennya"
summary: "Bongkar unit rakitan supaya komponennya kembali ke stok, lalu buang komponen yang rusak dengan alasan yang tercatat."
primary_role: produksi
related_roles: [gudang, teknisi-qc]
department: "Teknik & Layanan"
level: L3
category: edge_case
modules: [mrp, stock]
menu_paths:
  - "Manufaktur ▸ Operasi ▸ Order Pembongkaran"
  - "Manufaktur ▸ Operasi ▸ Pembuangan"
deep_links:
  - label: "Buka Order Pembongkaran"
    url: "/odoo/unbuild-orders"
    required_permissions: [clickerp_roles.group_business_view, mrp.group_mrp_manager, mrp.group_mrp_user]
  - label: "Buka Pembuangan"
    url: "/odoo/action-stock.stock_scrapped_moves_action"
    required_permissions: [clickerp_roles.group_business_view, mrp.group_mrp_manager, mrp.group_mrp_user]
tags: [bongkar, unbuild, komponen, unit demo, pembuangan]
required_permissions: [mrp.group_mrp_user, stock.group_stock_user, clickerp_quality.group_quality_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Order produksi berstatus selesai yang produk jadinya masih ada di stok."
last_verified_at: "2026-12-26"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: ["Bongkar", "Konfirmasi"]
evidence_files:
  - docs/modul/manufaktur-mutu.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Supervisor Produksi atau Manajer Produksi |
| **Dibantu oleh** | Teknisi untuk memeriksa komponen, Staf Gudang untuk menyimpannya |
| **Dipakai saat** | Unit demo ditarik, pesanan batal setelah dirakit, atau komponennya lebih dibutuhkan |
| **Yang harus sudah ada** | Unitnya ada di stok |
| **Hasil akhir** | Unit jadi berkurang, komponen bagus kembali ke stok, dan yang rusak tercatat dibuang |

## 2. Skenario Lapangan

Unit demo sudah dua tahun dipakai pameran. Teknisi membongkarnya, mengambil sensor dan layarnya, lalu membuang sisanya.

Di sistem, unit demonya masih ada dan sensornya tidak bertambah. Saat dihitung ulang, dua angka meleset sekaligus.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Manufaktur ▸ Operasi ▸ Order Produksi** dan cari satu yang sudah selesai.
2. Pastikan produk jadinya masih ada di stok. Catat stok produk itu dan komponennya.
3. Bongkar satu unit, lalu bandingkan angkanya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Manufaktur ▸ Operasi ▸ Order Pembongkaran**, lalu buat baru.
2. Pilih **Produk**, isi **Kuantitas**, dan pilih **Order Produksi** asalnya bila diketahui. Dengan begitu komponen yang kembali sama dengan yang dulu dipakai.
3. Klik **Bongkar**. Stok unit jadi berkurang, dan semua komponennya bertambah.
4. Klik **Pergerakan Produk** untuk melihat komponen yang kembali.

> **Estafet ke Teknisi:** periksa komponennya satu per satu. Pisahkan yang layak dari yang rusak.

5. Untuk yang rusak, buka **Manufaktur ▸ Operasi ▸ Pembuangan**, lalu buat baru. Isi produk, jumlah, dan alasannya, lalu klik **Konfirmasi**.

> **Estafet ke Gudang:** serahkan komponen yang layak beserta daftarnya, supaya disimpan di raknya.

## 5. Aturan & Guardrail di Balik Layar

- **Semua komponen dianggap bagus saat dibongkar.** Sistem tidak menanyakan kondisinya, jadi langkah 5 tidak boleh ditunda.
- **Tanpa order asal, komponennya mengikuti resep yang berlaku sekarang.** Untuk unit lama, resep itu bisa berbeda dari isi sebenarnya.
- **Staf Gudang tidak bisa membongkar unit**, tetapi bisa mencatat pembuangan.
- **Pembongkaran yang selesai tidak bisa dibatalkan.** Untuk mengembalikannya, unitnya harus dirakit lagi lewat order produksi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Kuantitas Tidak Mencukupi Untuk Dibongkar" | Unitnya tidak ada di stok, misalnya masih tercatat dipinjam pelanggan | Batalkan jendelanya. Catat dulu pengembaliannya, baru bongkar |
| Komponen yang kembali tidak sesuai isinya | Order asalnya tidak dipilih | Betulkan selisihnya lewat penyesuaian stok bersama Gudang |
| Ada bagian yang tidak bisa dipakai lagi, misalnya segel atau baut | Ikut dihitung kembali ke stok | Catat di **Pembuangan** pada hari yang sama |
| Unitnya pernah dijual atau disewakan | Riwayatnya masih dibutuhkan | Tulis nomor serinya di catatan sebelum dibongkar |

## 7. Checklist Selesai dengan Benar

- [ ] Stok unit jadi berkurang sebanyak yang dibongkar.
- [ ] Komponen di rak sama dengan yang bertambah di sistem, setelah dikurangi yang dibuang.
- [ ] Setiap pembuangan punya alasan.
