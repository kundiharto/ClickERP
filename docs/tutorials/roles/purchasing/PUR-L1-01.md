---
id: PUR-L1-01
title: "Kejar permintaan harga yang belum dijawab pemasok"
summary: "Biarkan sistem menunjukkan pemasok yang belum menjawab, lalu tegur lewat email yang sudah berisi permintaannya."
primary_role: purchasing
related_roles: []
department: "Pembelian & Gudang"
level: L1
category: daily_ops
modules: [purchase, clickerp_insights]
menu_paths:
  - "Pembelian ▸ Order ▸ Permintaan Penawaran"
  - "Insights ▸ Rekomendasi"
deep_links:
  - label: "Buka Permintaan Penawaran"
    url: "/odoo/purchase"
    required_permissions: [clickerp_roles.group_business_view, purchase.group_purchase_manager, purchase.group_purchase_user]
  - label: "Buka Rekomendasi"
    url: "/odoo/action-clickerp_insights.action_page_inbox"
    required_permissions: [base.group_user]
tags: [permintaan harga, rfq, pemasok, follow up, belum menjawab, penawaran pemasok]
required_permissions: [purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Permintaan Penawaran berstatus PPw Dikirim. Klik angka PPw Dikirim di atas daftar."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 6
automation_potential: none
friction_refs: []
key_buttons: ["Konfirmasi Order"]
evidence_files:
  - addons/clickerp_roles/models/insight_setup.py
  - addons/clickerp_insights/static/src/workspace/workspace.js
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Pembelian |
| **Dibantu oleh** | Penjualan, bila tenggat pelanggannya perlu dipastikan |
| **Dipakai saat** | Setiap pagi, setelah ada permintaan harga yang dikirim |
| **Yang harus sudah ada** | Alamat email pemasok di kontaknya |
| **Hasil akhir** | Setiap permintaan harga sudah dijawab, ditegur, atau dibatalkan |

## 2. Skenario Lapangan

Permintaan harga dikirim ke tiga pemasok hari Senin. Satu menjawab, dua diam. Pekerjaan lain datang dan keduanya terlupakan.

Hari Jumat sales menelepon, "Harganya sudah ada?" Barulah pemasoknya dihubungi lagi, dan pelanggan menunggu seminggu lebih lama.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pembelian ▸ Order ▸ Permintaan Penawaran**.
2. Klik angka di **PPw Dikirim** pada baris **Saya**. Daftarnya tersaring ke permintaan yang belum menjadi order.

Cukup dibaca. Jangan mengirim email dari latihan ini.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buat permintaannya, isi pemasok dan produknya, lalu klik **Kirim PPw** dan **Kirim**. Statusnya menjadi **PPw Dikirim**, dan sejak itu harinya dihitung.
2. Keesokan paginya, buka **Insights ▸ Rekomendasi** dan cari "belum menjawab". Permintaan tanpa kabar lima hari atau lebih muncul di sana.
3. Klik barisnya, lalu **Pesan email**. Emailnya sudah berisi permintaan yang sama beserta PDF-nya. Tambahkan satu kalimat teguran, lalu kirim.
4. Bila pemasok menjawab lewat telepon, klik **Buka dokumen** dan ketik harganya di baris produk.
5. Bila pemasok minta waktu, klik **Tunda** dan pilih lamanya.
6. Setelah harganya cocok, klik **Konfirmasi Order**. Permintaan ke pemasok lain yang tidak dipakai ditutup dengan **Batal**.

> **Estafet ke Gudang:** begitu order dikonfirmasi, penerimaannya muncul sendiri di Gudang. Isi **Perkiraan Kedatangan** dengan tanggal yang dijanjikan pemasok.

## 5. Aturan & Guardrail di Balik Layar

- **Hilang sendiri setelah dijawab.** Rekomendasinya selesai bila pemasok memberi harga atau permintaannya dibatalkan.
- **Balasan email pemasok masuk ke dokumennya** dan dihitung sebagai kabar.
- **Telepon dan obrolan tidak terbaca sistem.** Ketik harganya, atau tulis catatannya lewat **Pesan ▸ Log catatan** di tepi kanan.
- **Order di atas batas nilai perlu disetujui dulu.** Tombol **Minta Persetujuan** muncul di dokumennya sebelum bisa dikonfirmasi. Order lain ke pemasok yang sama beberapa hari terakhir bisa ikut dijumlahkan, jadi gabungkan kebutuhannya dalam satu order.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Permintaannya tidak muncul di Rekomendasi | Belum lima hari, atau statusnya masih draf karena belum dikirim dari sistem | Lihat **PPw Dikirim** di daftar Permintaan Penawaran |
| Email teguran tidak sampai | Alamat email pemasok salah atau kosong | Perbaiki di kontaknya, lalu kirim lagi |
| **Konfirmasi Order** ditolak | Nilainya, atau jumlahnya dengan order lain ke pemasok yang sama, mencapai batas dan belum disetujui | Klik **Minta Persetujuan**, lalu tunggu keputusannya |
| Harga atau jumlah tidak bisa dinaikkan setelah dikonfirmasi | Nilainya melewati batas, atau melewati nilai yang disetujui | Klik **Ajukan Kenaikan** di pesannya, isi alasannya, lalu ubah ordernya setelah disetujui |
| Pemasok menjawab untuk sebagian barang saja | Tidak semua barang mereka jual | Hapus baris yang tidak ditawarkan, lalu minta ke pemasok lain |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada rekomendasi "belum menjawab" yang belum Anda buka.
- [ ] Harga dari telepon atau obrolan sudah diketik di dokumennya.
- [ ] Permintaan yang tidak jadi dipakai sudah dibatalkan.
