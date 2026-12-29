---
id: SLB-L1-05
title: "Minta foto, brosur, atau halaman website dari dokumen yang sedang dibuka"
summary: "Klik Minta Layanan di produk, inquiry, peluang, atau proyek pasar. Data produknya ikut terkirim, dan Anda dikabari saat selesai."
primary_role: sales-b2b
related_roles: [admin-sales-cs, it-markom, gudang, purchasing]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_publish, clickerp_pi_creative]
menu_paths:
  - "ClickPublish ▸ Permintaan ▸ Minta Layanan"
  - "ClickPublish ▸ Permintaan ▸ Permintaan Saya"
deep_links:
  - label: "Buka Permintaan Saya"
    url: "/odoo/action-clickerp_publish.action_my_request"
    required_permissions: [base.group_user]
  - label: "Minta Layanan"
    url: "/odoo/action-clickerp_publish.action_service_request"
    required_permissions: [base.group_user]
tags: [minta foto, brosur, artikel, spanduk, permintaan layanan, clickpublish]
required_permissions: [base.group_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Buka satu produk, lalu klik Minta Layanan. Baca yang ikut terkirim, lalu tutup tanpa mengirim."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 4
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_publish/wizard/request.py
  - addons/clickerp_publish/models/source.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Pemohon, siapa pun | Memilih layanan dan menulis kebutuhannya |
| Tim Markom | Mengerjakan dan menyerahkan hasilnya |
| Penyetuju | Menyetujui hasilnya sebelum pemohon menerimanya |

**Dipakai saat** Anda perlu foto, brosur, artikel, spanduk, atau produknya tampil di website. **Hasil akhirnya** permintaannya tercatat beserta tenggatnya, dan hasilnya bisa diunduh dari permintaan itu.

## 2. Skenario Lapangan

Pelanggan minta brosur sebelum rapat besok. Permintaannya diketik di grup obrolan, lalu tenggelam oleh pesan lain.

Dua hari kemudian ternyata rekan lain sudah meminta brosur yang sama minggu lalu, dan berkasnya sudah jadi.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu produk, lalu klik **Minta Layanan**.
2. Pilih **Brosur** dan baca **Ikut terkirim, tidak perlu ditulis lagi**.
3. Klik **Tutup**, lalu buka **Permintaan Saya**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka dokumennya: produk, inquiry, peluang, atau proyek pasar. Klik **Minta Layanan**.
2. Pilih layanannya, lalu tulis yang dibutuhkan dan dipakai untuk apa.
3. Isi tanggalnya bila ada tenggat khusus, lalu klik **Kirim**.
4. Pantau di **Permintaan Saya**. Pertanyaan dan tambahan ditulis di pesan permintaannya.

> **Estafet ke Markom:** pelaksananya langsung mendapat aktivitas. Bila belum ada penanggung jawab, manajernya yang dikabari.

## 5. Aturan & Guardrail di Balik Layar

- **Permintaan yang sama ditampilkan dulu,** juga bila diminta orang lain dari dokumen lain.
- **Harga beli, margin, dan pemasok tidak pernah ikut terkirim.**
- **Anda hanya melihat permintaan Anda sendiri** dan hasil yang sudah disetujui atau tayang.
- **Tenggat biasanya** 5 hari untuk foto, 14 hari untuk video, dan 7 hari untuk lainnya. Manajer bisa mengubahnya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Layanannya tidak ada di pilihan | Dimatikan, atau dibatasi untuk peran tertentu | Tanyakan ke Manajer Kreatif |
| Muncul permintaan yang mirip | Sudah ada yang berjalan | Buka yang itu. **Tetap Kirim** hanya bila memang berbeda |
| Salah kirim | | Klik **Tarik Permintaan** selama belum dikerjakan |
| Perlu spanduk kantor, tanpa produk | Tidak ada dokumennya | Minta lewat **ClickPublish ▸ Permintaan ▸ Minta Layanan** |

## 7. Checklist Selesai dengan Benar

- [ ] Kebutuhannya menyebut dipakai untuk apa.
- [ ] Permintaannya ada di **Permintaan Saya**.
- [ ] Hasilnya diambil dari permintaan itu, bukan dari obrolan.
