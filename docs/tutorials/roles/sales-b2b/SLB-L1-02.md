---
id: SLB-L1-02
title: "Dari Inquiry ke penawaran: Cocokkan Produk lalu Penawaran Cepat"
summary: "Ubah permintaan pelanggan menjadi penawaran draf tanpa menyalin produk, jumlah, dan harga satu per satu."
primary_role: sales-b2b
related_roles: [purchasing]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_pi_inquiry, clickerp_pi_pricing, sale]
menu_paths:
  - "Produk Intelijen ▸ Inquiry ▸ Ruang Kerja Inquiry"
  - "Penjualan ▸ Order ▸ Penawaran"
deep_links:
  - label: "Buka Ruang Kerja Inquiry"
    url: "/odoo/action-clickerp_pi_inquiry.action_pi_workspace"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Lihat penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
tags: [inquiry, permintaan, penawaran cepat, cocokkan, quotation]
required_permissions: [clickerp_pi_core.group_pi_sales]
visibility: role_restricted
status: verified
sandbox_anchor: "Pelanggan perusahaan mana pun yang sudah ada di Kontak, dan satu produk yang kelayakannya Siap Ditawarkan."
last_verified_at: "2027-01-02"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Cocokkan Produk", "Penawaran Cepat", "Kirim"]
evidence_files:
  - addons/clickerp_pi_inquiry/models/quote.py
  - addons/clickerp_pi_inquiry/models/line.py
  - addons/clickerp_pi_pricing/models/quote.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Penjualan |
| **Dibantu oleh** | Pembelian, bila barangnya belum terdaftar |
| **Dipakai saat** | Pelanggan menyebut barang yang dibutuhkan, lewat pesan, telepon, atau surat |
| **Yang harus sudah ada** | Pelanggan di Kontak, atau nama pelanggan barunya, dan produk yang kelayakannya **Siap Ditawarkan** |
| **Hasil akhir** | Satu penawaran draf yang tertaut ke inquiry asalnya |

## 2. Skenario Lapangan

Sebuah pabrik meminta harga untuk tiga alat ukur. Permintaannya sudah dicatat sebagai inquiry, tetapi sales masih membuka penawaran kosong dan mengetik ulang semuanya.

Akibatnya mudah ditebak. Jumlahnya salah ketik, harganya memakai angka bulan lalu, dan penawarannya tidak tertaut ke permintaan. Saat pelanggan membatalkan, tidak ada yang bisa melihat mengapa.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Produk Intelijen ▸ Inquiry ▸ Ruang Kerja Inquiry**.
2. Untuk mencari produk latihan, buka daftar produk dan pilih satu yang berstatus **Siap Ditawarkan**. Salin namanya.
3. Pakai pelanggan perusahaan mana pun yang sudah ada.

Latihan ini membuat satu inquiry dan satu penawaran draf. Setelah selesai, batalkan penawarannya, lalu tutup inquiry dengan **Batalkan**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Di Ruang Kerja Inquiry, klik **Baru**. Pilih pelanggannya.
2. Di tab **Kebutuhan**, tulis nama barang seperti yang disebut pelanggan, lalu isi jumlahnya. Satu barang satu baris.
3. Klik **Cocokkan Produk**. ClickERP mengisi daftar kecocokan untuk setiap baris.
4. Buka barisnya. Di tab **Kecocokan**, bandingkan calon produknya, lalu klik **Pilih** pada yang benar. Harga rekomendasinya langsung terisi, dan Anda kembali ke inquiry-nya.
5. Pastikan **Kesiapan** barisnya **Siap Ditawarkan**, lalu klik **Penawaran Cepat**.
6. Periksa jumlah, harga, dan masa berlaku di penawaran yang terbuka, lalu klik **Kirim**.

> **Estafet ke Pembelian:** bila tidak ada produk yang cocok, klik **Minta Discovery** di baris itu. Pembelian menerimanya di Permintaan Discovery. Kelanjutannya ada di [Alat belum terdaftar](/help/E2E-L3-02).

## 5. Aturan & Guardrail di Balik Layar

- **Calon produk tidak dipilihkan otomatis** walau namanya sama persis. Dua alat dengan nama mirip bisa berbeda rentang ukurnya, jadi keputusannya tetap pada Anda.
- **Kelayakan dihitung ulang** saat Penawaran Cepat diklik. Produk yang harganya baru saja kedaluwarsa tidak akan lolos.
- **Harga berasal dari mesin harga**, bukan dari ketikan. Bila berbeda dari harga yang pernah Anda ingat, ikuti yang ini.
- **Harga Terakhir di baris penawaran hanya pembanding.** Isinya harga yang pernah dibayar pelanggan itu, menurut pesanan yang boleh Anda buka.
- **Masa berlaku mengikuti batas tersempit**, yaitu masa berlaku harga atau biaya produknya. Karena itu tanggalnya bisa lebih pendek dari biasanya.
- **Baris yang sudah ditawarkan tidak masuk dua kali.** Klik kedua ditolak dan jumlah penawarannya tetap satu.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol **Penawaran Cepat** tidak terlihat | Belum ada baris yang siap | Buka tiap baris, klik **Pilih**, dan selesaikan **Langkah Berikutnya** yang tertulis |
| "Belum ada baris yang siap ditawarkan" | Semua baris sudah pernah ditawarkan, atau belum ada yang dipilih | Klik tombol penawaran di bagian atas inquiry untuk membuka yang sudah ada |
| "… pilih variannya dulu" | Produknya punya pilihan, misalnya ukuran atau rentang, dan permintaannya tidak menyebut yang mana | Buka barisnya, isi **Varian**, lalu klik **Penawaran Cepat** lagi |
| "… kebutuhan belum ikut di penawaran ini" | Baris itu belum siap. Baris lain tetap ditawarkan | Selesaikan **Langkah Berikutnya** di baris yang disebut |
| Baris tidak siap karena harganya lewat masa berlaku | Harganya perlu dipastikan ke pemasok | Klik **Cek Harga**. Anda dikabari begitu Pembelian menjawab |
| Baris tetap tidak siap setelah dipilih | Data produknya belum lengkap | Klik **Minta Revalidasi**, lalu tunggu Pembelian atau penyetuju harga |

## 7. Checklist Selesai dengan Benar

- [ ] Penawaran berstatus draf atau terkirim, dan kolom sumbernya menyebut nomor inquiry.
- [ ] Jumlah setiap barang sama dengan yang diminta pelanggan.
- [ ] Inquiry menampilkan tepat satu penawaran untuk permintaan ini.
