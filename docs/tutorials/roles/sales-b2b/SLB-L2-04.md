---
id: SLB-L2-04
title: "Harga di bawah batas: Ajukan Diskon sebelum mengirim"
summary: "Masukkan harga yang diminta pelanggan, lihat langsung apakah boleh dilepas, dan ajukan ke penyetuju bila di bawah batas."
primary_role: sales-b2b
related_roles: [manajer-direksi]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_quotation, clickerp_pi_pricing, clickerp_approvals]
menu_paths:
  - "Penjualan ▸ Order ▸ Penawaran"
  - "Penjualan ▸ Order ▸ Pengajuan Diskon"
deep_links:
  - label: "Buka Penawaran"
    url: "/odoo/sales"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Buka Pengajuan Diskon"
    url: "/odoo/action-clickerp_quotation.action_discount"
    required_permissions: [clickerp_pi_pricing.group_discount_approver, clickerp_roles.group_business_view, sales_team.group_sale_salesman]
tags: [diskon, harga khusus, nego, batas harga, persetujuan, penawaran]
required_permissions: [sales_team.group_sale_salesman, clickerp_pi_pricing.group_discount_approver]
visibility: role_restricted
status: verified
sandbox_anchor: "Penawaran draf mana pun milik Anda yang sudah berisi produk dan harga."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Ajukan Diskon"]
evidence_files:
  - addons/clickerp_quotation/models/discount.py
  - addons/clickerp_quotation/models/discount_wizard.py
  - addons/clickerp_quotation/models/composer.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Penjualan |
| **Dibantu oleh** | Penyetuju Diskon |
| **Dipakai saat** | Pelanggan menawar, sebelum penawarannya dikirim |
| **Yang harus sudah ada** | Penawaran draf yang sudah berisi produk |
| **Hasil akhir** | Harga baru tercatat di penawaran dan boleh dikirim |

## 2. Skenario Lapangan

Pelanggan menulis, "Kalau turun sepuluh persen, saya pesan hari ini." Sales menjawab "bisa" lewat telepon, baru kemudian bertanya ke manajer.

Ternyata harganya di bawah batas. Sales harus menarik ucapannya, atau perusahaan menjual rugi.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu penawaran draf milik Anda, lalu klik **Ajukan Diskon**.
2. Ketik diskon kecil di satu baris dan lihat statusnya. Naikkan pelan-pelan sampai statusnya berubah menjadi **Perlu persetujuan**.
3. Tutup jendelanya tanpa mengajukan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka penawarannya, lalu klik **Ajukan Diskon**.
2. Isi diskon atau harga baru di barisnya. Untuk semua baris sekaligus, isi **Diskon Semua Baris (%)**.
3. Baca status setiap baris. **Langsung berlaku** berarti harganya masih boleh dilepas.
4. Bila semua barisnya langsung berlaku, klik **Terapkan Diskon**. Selesai, penawarannya boleh dikirim.
5. Bila ada yang perlu persetujuan, pilih **Alasan**, tulis **Catatan**, lalu klik **Ajukan**.
6. Tunggu keputusannya. Setelah disetujui, harga barunya masuk sendiri dan riwayat penawaran menulis "Penawaran siap dikirim". Baru klik **Kirim**.

> **Estafet ke Penyetuju Diskon:** permintaannya muncul di Pekerjaan Saya milik penyetuju, dan di **Penjualan ▸ Order ▸ Pengajuan Diskon**. Yang memutuskan boleh mengubah harga dan **Min. Jumlah** dulu, lalu memilih **Setujui** atau **Tolak** dengan alasan di **Catatan Keputusan**.

## 5. Aturan & Guardrail di Balik Layar

- **Yang mengikat adalah angka yang disetujui.** Harga atau jumlah yang lebih rendah harus diajukan lagi. Bila disetujui untuk jumlah yang lebih banyak, harganya baru berubah setelah Anda klik **Pakai Harga Disetujui**.
- **Harga lama tetap berlaku selama menunggu.** Itu termasuk baris yang tadinya langsung berlaku, karena satu pengajuan diputuskan sekaligus.
- **Layar kirim mengingatkan.** Selama diskonnya menunggu, email dan WhatsApp menulis bahwa pesannya memakai harga lama. Anda tetap boleh mengirimnya.
- **Termin, DP, dan jumlah minimum yang tertahan ikut diajukan** dalam jendela yang sama. Catatannya menjadi wajib, dan **Kirim** menunggu keduanya disetujui.
- **Mengubah isi penawaran membatalkan pengajuannya**, supaya yang disetujui sama dengan yang dikirim.
- **Alasan "Menyamai harga pesaing" meminta rujukannya.** Tulis dari mana Anda tahu harga itu.
- **Anda tidak melihat biaya atau labanya.** Yang tampil hanya boleh atau perlu persetujuan.
- **Pengajuan penyetuju sendiri diputuskan atasannya** bila atasannya juga Penyetuju Diskon.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Penawaran terkirim dengan harga lama | **Kirim** diklik saat pengajuannya masih menunggu | Baca peringatan kuning di layar kirim. Bila terlanjur, kabari pelanggan dan kirim lagi setelah disetujui |
| Tombol **Ajukan Diskon** hilang | Masih ada pengajuan yang menunggu | Klik **Lihat Pengajuan** di pitanya |
| Pengajuannya batal sendiri | Isi penawarannya diubah | Ajukan lagi dengan isi yang terbaru |
| Ditolak | Harganya terlalu rendah | Baca **Catatan Keputusan**, lalu tawarkan jumlah, termin, atau barang pengganti |
| Pelanggan minta jawaban sekarang juga | Penyetuju belum membuka permintaannya | Hubungi penyetujunya. Jangan menjanjikan harga sebelum ada keputusan |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada pita "Diskon sedang menunggu keputusan" di penawarannya.
- [ ] Harga di PDF sama dengan harga yang Anda sebutkan ke pelanggan.
- [ ] Alasan diskonnya bisa dipahami orang yang tidak ikut menawar.
