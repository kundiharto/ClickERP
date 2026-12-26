---
id: ITM-L1-01
title: "Ubah chat permintaan brosur dari sales menjadi brief siap kerja"
summary: "Tempel chat dari sales, lengkapi yang kurang, lalu kunci brief-nya sebelum desain dimulai."
primary_role: it-markom
related_roles: [sales-b2b, admin-sales-cs]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_pi_creative, clickerp_pi_creative_inquiry]
menu_paths:
  - "Produk Intelijen ▸ Kreatif ▸ Tempel Permintaan (WA/Email)"
  - "Produk Intelijen ▸ Kreatif ▸ Papan Permintaan Kreatif"
deep_links:
  - label: "Buka Tempel Permintaan"
    url: "/odoo/action-clickerp_pi_creative.action_pi_creative_paste"
    required_permissions: [clickerp_pi_core.group_pi_user]
  - label: "Buka Papan Permintaan Kreatif"
    url: "/odoo/action-clickerp_pi_creative.action_pi_creative_request"
    required_permissions: [clickerp_pi_core.group_pi_user]
tags: [brosur, brief, permintaan kreatif, desain, WhatsApp, markom]
required_permissions: [clickerp_pi_core.group_pi_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Kreatif ▸ Papan Permintaan Kreatif. Buka satu permintaan yang sedang direview dan baca brief-nya."
last_verified_at: "2026-12-26"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Buka Brief", "Mulai Produksi", "Kirim ke Review", "Duplikat & Ubah"]
evidence_files:
  - addons/clickerp_pi_creative/wizard/paste_wizard.py
  - addons/clickerp_pi_creative/models/brief.py
  - addons/clickerp_pi_creative/models/request.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Markom |
| **Dibantu oleh** | Sales dan Admin Penjualan yang meminta materinya |
| **Dipakai saat** | Permintaan brosur, foto, atau materi lain datang lewat chat atau email |
| **Yang harus sudah ada** | Pesan aslinya, dan produk yang dimaksud sudah terdaftar |
| **Hasil akhir** | Brief yang lengkap dan terkunci, siap dikerjakan desainer |

## 2. Skenario Lapangan

Pesan masuk pukul empat sore: "Tolong buatkan brosur alat ukur yang kemarin ya, urgent." Tidak ada nama produk, ukuran, atau tanggal.

Desainer menebak. Hasilnya ditolak dua kali, dan pamerannya sudah lewat ketika versi ketiga jadi.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kreatif ▸ Tempel Permintaan (WA/Email)**.
2. Ketik "Tolong buatkan brosur A4 termometer inframerah untuk pameran, tenggat 15 Januari, urgent", lalu klik **Baca Teks**.
3. Lihat apa yang berhasil ditebak dan mana yang keyakinannya rendah.
4. Klik **Batal** supaya tidak membuat permintaan sungguhan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Salin pesan dari sales, tempel di **Tempel Permintaan (WA/Email)**, lalu klik **Baca Teks**.
2. Periksa judul, jenis materi, produk, tenggat, dan prioritasnya. Perbaiki yang keyakinannya **rendah**.
3. Klik **Buat Permintaan**.
4. Klik **Buka Brief**, lalu isi **Audiens** dan **Pesan Utama**. Dua hal ini jarang disebut di chat, jadi tanyakan ke peminta.
5. Klik **Brief Siap**. Isinya terkunci supaya tidak berubah di tengah jalan.
6. Kembali ke permintaannya, lalu klik **Mulai Produksi**.
7. Setelah desainnya jadi, unggah hasilnya lewat tombol **Aset**, lalu klik **Kirim ke Review**.

> **Estafet ke Sales:** kirim ringkasan brief dan tenggatnya. Minta jawaban "ya" sebelum desain dimulai.

> **Estafet ke peninjau:** materinya diperiksa sebelum boleh diserahkan ke peminta.

## 5. Aturan & Guardrail di Balik Layar

- **Tebakan dibuat dari aturan dan data produk sendiri**, tanpa AI. Pesannya tidak dikirim ke mana pun.
- **Audiens, Pesan Utama, dan minimal satu produk wajib terisi** sebelum brief bisa dinyatakan siap.
- **Brief yang siap tidak bisa diubah diam-diam.** Untuk mengubahnya, klik **Buat Revisi Brief**, sehingga semua orang tahu ada perubahan.
- **Materi yang memuat harga ditahan** sampai ada harga yang disetujui untuk produknya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Produknya tidak tertebak | Pesannya hanya menyebut "yang kemarin" | Tanya kode produknya, lalu pilih sendiri |
| Tenggatnya kosong | Pesannya hanya bilang "secepatnya" | Minta tanggal pasti dan tanggal acaranya |
| **Brief Siap** ditolak | **Audiens**, **Pesan Utama**, atau produknya masih kosong | Lengkapi yang disebut di pesannya |
| **Mulai Produksi** tertahan "Menunggu harga disetujui" | Materinya memuat harga dan belum ada versi penawaran aktif | Minta Produk Intelijen menyelesaikan harganya, atau buat materinya tanpa harga |
| Peminta mengubah isi di tengah jalan | Brief-nya sudah terkunci | Buat revisi brief, dan sepakati tenggat baru |
| Permintaan yang sama datang lagi | Materinya sudah pernah dibuat | Cari di papan, lalu pakai **Duplikat & Ubah** |

## 7. Checklist Selesai dengan Benar

- [ ] Produk, jenis materi, dan tenggatnya terisi.
- [ ] Audiens dan pesan utamanya jelas.
- [ ] Peminta sudah menyetujui ringkasannya.
- [ ] Brief-nya siap sebelum desain dimulai.
