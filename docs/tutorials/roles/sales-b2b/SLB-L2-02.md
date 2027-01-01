---
id: SLB-L2-02
title: "Pelanggan minta termin lebih panjang atau DP lebih kecil dari standar"
summary: "Tulis termin dan DP yang diminta pelanggan di penawaran, lalu minta keputusan penyetuju sebelum menjanjikannya."
primary_role: sales-b2b
related_roles: [manajer-direksi, finance]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_sale_control, clickerp_approvals]
menu_paths:
  - "Penjualan ▸ Order ▸ Penawaran"
  - "Penjualan ▸ Order ▸ Pengajuan Syarat Khusus"
deep_links:
  - label: "Buka Penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Buka Pengajuan Syarat Khusus"
    url: "/odoo/action-clickerp_sale_control.action_exception"
    required_permissions: [clickerp_roles.group_business_view, clickerp_sale_control.group_terms_approver, sales_team.group_sale_salesman]
tags: [termin, tempo, DP, uang muka, persetujuan, piutang, penawaran]
required_permissions: [sales_team.group_sale_salesman, clickerp_sale_control.group_terms_approver]
visibility: role_restricted
status: verified
sandbox_anchor: "Penawaran draf mana pun milik Anda. Ubah termin pembayarannya menjadi 30 hari untuk melihat peringatannya, lalu kembalikan."
last_verified_at: "2027-01-01"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: ["Ajukan Persetujuan", "Setujui", "Tolak", "Tarik Pengajuan"]
evidence_files:
  - addons/clickerp_sale_control/models/exception.py
  - addons/clickerp_sale_control/models/sale_order.py
  - addons/clickerp_sale_control/models/control.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Penjualan |
| **Dibantu oleh** | Penyetuju syarat penjualan, biasanya Manajer Penjualan, dan Keuangan |
| **Dipakai saat** | Pelanggan minta bayar lebih lama atau uang muka lebih kecil dari biasanya |
| **Yang harus sudah ada** | Penawaran draf yang sudah berisi produk dan harga |
| **Hasil akhir** | Termin dan DP-nya disetujui, tercatat alasannya, dan penawarannya boleh dikirim |

## 2. Skenario Lapangan

Pelanggan baru meminta bayar 60 hari setelah barang tiba. Sales langsung mengiyakan supaya pesanannya tidak lari.

Dua minggu setelah pengiriman, Keuangan menagih seperti biasa. Pelanggan menunjukkan janji sales di chat. Uangnya baru masuk dua bulan kemudian, padahal pemasok harus dibayar minggu ini.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu penawaran draf milik Anda.
2. Ubah **Termin Pembayaran** menjadi 30 hari, lalu simpan. Muncul pita "Perlu persetujuan" yang menyebut syarat yang diminta dan standarnya.
3. Klik **Ajukan Persetujuan** untuk melihat isiannya, lalu klik **Batal**.
4. Kembalikan terminnya seperti semula. Pitanya hilang sendiri.

## 4. Langkah Penyelesaian & Titik Estafet

1. Isi **Termin Pembayaran** dan **DP** persis seperti permintaan pelanggan, lalu simpan.
2. Baca pita di atasnya. Bila tidak ada pita, syaratnya masih dalam batas dan boleh langsung dikirim.
3. Bila ada pita "Perlu persetujuan", klik **Ajukan Persetujuan**, tulis **Alasan**, lalu klik **Ajukan**.
4. Tunggu keputusannya. Ke pelanggan, cukup bilang permintaannya sedang diproses.
5. Setelah disetujui, baca lagi termin dan DP-nya. Bila penyetuju mengubahnya, angka itu sudah masuk ke penawarannya. Sampaikan ke pelanggan, lalu klik **Kirim**.

> **Estafet ke Penyetuju:** permintaannya muncul di Pekerjaan Saya dan di **Penjualan ▸ Order ▸ Pengajuan Syarat Khusus**. Di sana tampil piutang pelanggan yang belum lunas dan yang sudah lewat jatuh tempo. Di bagian **Yang Disetujui**, penyetuju boleh mengubah termin dan DP-nya sebelum memilih **Setujui**, atau **Tolak** dengan catatan.

> **Estafet ke Keuangan:** termin yang disetujui terbawa ke fakturnya, jadi tanggal penagihannya sudah sesuai janji.

## 5. Aturan & Guardrail di Balik Layar

- **Penawaran yang masih tertahan tidak bisa dikirim atau dikonfirmasi.** Draf tetap boleh disimpan.
- **Standarnya diatur perusahaan** di **Penjualan ▸ Konfigurasi ▸ Kendali Penjualan**. Pelanggan tertentu boleh punya standar sendiri di kontaknya, dan yang bisa mengubahnya hanya penyetuju.
- **Persetujuan berlaku untuk isi yang diajukan.** Bila totalnya naik, terminnya lebih panjang, DP-nya lebih kecil, atau pelanggannya diganti, pengajuannya gugur dan harus diajukan lagi.
- **Syarat yang ditetapkan penyetuju mengikat,** juga setelah pesanan dikonfirmasi. Mengubahnya lagi harus lewat pengajuan baru.
- **Termin bisa mengikuti kejadian,** misalnya **DP 50%, lunas saat barang siap**. Pelanggan yang meminta tempo sering menerima pilihan ini, dan pelunasannya masuk sebelum barang berangkat.
- **Pemohon tidak memutuskan pengajuannya sendiri** selama ada atasan yang juga penyetuju.
- **Uang muka yang disepakati ikut terpantau.** Setelah pesanan dikonfirmasi, **Uang Muka** menunjukkan apakah sudah ditagih dan diterima.
- **Harga dan syarat diajukan sekaligus.** Bila keduanya tertahan, jendelanya memuat keduanya dengan satu catatan. Penyetujunya tetap memutuskan bagiannya masing-masing. Untuk harga saja, pakai [Ajukan Diskon](/help/SLB-L2-04).

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Kirim** ditolak | Syaratnya di luar standar dan belum disetujui | Klik **Ajukan Persetujuan**, atau kembalikan terminnya |
| Pengajuan yang sudah disetujui gugur | Isi penawarannya diubah sesudahnya | Ajukan lagi dengan isi terbaru |
| Penawaran sudah terkirim, lalu pelanggan minta tempo | Syarat berubah setelah dikirim | Klik **Buat Revisi**, ubah terminnya, lalu ajukan |
| Pesanan sudah dikonfirmasi, lalu pelanggan minta tempo | Syarat berubah setelah pesanan jadi | Klik **Ajukan Termin** di pesanannya |
| Salah satu ditolak, satunya disetujui | Harga dan syarat diputuskan terpisah | Perbaiki yang ditolak saja. Yang disetujui tetap berlaku selama totalnya tidak naik |
| Salah mengajukan | Angkanya keliru | Buka lewat **Lihat Pengajuan**, lalu klik **Tarik Pengajuan** |
| Ditolak | Piutang lama belum lunas, atau risikonya terlalu besar | Baca catatannya. Tawarkan DP lebih besar atau termin lebih pendek |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada pita "Perlu persetujuan" di penawarannya.
- [ ] Termin dan DP di PDF sama dengan yang dibicarakan dengan pelanggan.
- [ ] Tidak ada janji termin di chat sebelum keputusannya keluar.
