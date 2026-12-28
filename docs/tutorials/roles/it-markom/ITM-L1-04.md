---
id: ITM-L1-04
title: "Obrolan tim yang tidak menenggelamkan pekerjaan"
summary: "Tentukan apa yang dibahas di dokumen, di channel, dan di pesan pribadi, supaya keputusannya bisa dicari lagi."
primary_role: it-markom
related_roles: [sales-b2b, admin-sales-cs, finance, purchasing, gudang, teknisi-qc, produksi, hr-ga, manajer-direksi]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [mail]
menu_paths:
  - "Diskusi ▸ Diskusi"
  - "Diskusi ▸ Channel"
deep_links:
  - label: "Buka Diskusi"
    url: "/odoo/discuss"
    required_permissions: [base.group_user_regular]
  - label: "Buka Channel"
    url: "/odoo/action-mail.discuss_channel_action"
    required_permissions: [base.group_user_regular]
tags: [diskusi, chat, channel, grup, pesan, sebut nama]
required_permissions: [base.group_user_regular]
visibility: role_restricted
status: verified
sandbox_anchor: "Channel umum yang sudah Anda ikuti."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Baru", "Gabung", "Keluar"]
evidence_files:
  - docs/modul/produktivitas.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Semua karyawan |
| **Dipakai saat** | Ingin bertanya, memberi kabar, atau meminta sesuatu kepada rekan |
| **Yang harus sudah ada** |  |
| **Hasil akhir** | Orang yang tepat membacanya, dan jawabannya bisa dicari |

## 2. Skenario Lapangan

Sales meminta potongan harga di grup. Manajernya menjawab "oke" di antara puluhan pesan lain.

Tiga minggu kemudian Keuangan menanyakan siapa yang menyetujui. Orangnya sudah ganti HP.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Diskusi**, lalu lihat channel yang Anda ikuti.
2. Buka satu dokumen, misalnya penawaran, lalu gulir ke bawah. Kotak **Log catatan** ada di sana, dan isinya hanya dibaca tim.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Tentang satu dokumen? Tulis di dokumennya.** Klik **Log catatan**, lalu sebut orangnya dengan **@nama**. Riwayatnya ikut dokumen itu.
2. **Tentang satu topik tim? Pakai channel.** Buka **Diskusi**, lalu pilih atau buat channel dengan nama yang jelas. Saat membuatnya, pilih siapa yang boleh bergabung: **Semua karyawan**, **Hanya yang diundang**, atau **Grup tertentu**.
3. **Urusan dua orang? Pakai pesan pribadi.** Bila ada keputusan, pindahkan ke dokumennya.
4. **Minta sesuatu? Jangan lewat pesan.** Buat aktivitas atau tugas, supaya punya tenggat dan tidak hilang.
5. **Persetujuan harga, termin, dan pembelian** selalu lewat tombol persetujuan di dokumennya, tidak pernah lewat obrolan.
6. Matikan suara channel yang tidak mendesak, lalu baca dua kali sehari.

> **Estafet ke rekan:** sebut satu nama untuk satu permintaan. Pesan untuk semua orang biasanya tidak dikerjakan siapa pun.

## 5. Aturan & Guardrail di Balik Layar

- **Log catatan** hanya dibaca tim. **Kirim pesan** di dokumen bisa sampai ke pelanggan. Periksa tombolnya sebelum mengetik.
- **Channel bertanda "Terbuka untuk semua karyawan" bisa dibaca siapa pun di perusahaan.** Nama seperti "management" tidak membuatnya rahasia.
- **Channel lama tidak berubah sendiri.** Untuk hal yang tertutup, buat yang baru dengan **Hanya yang diundang**. Letaknya di bagian percakapan grup, dan administrator sistem tetap bisa membukanya.
- **Gaji, data pribadi, dan kata sandi tidak ditulis di obrolan mana pun.**
- **Yang menyebut nama Anda** masuk ke kotak pesan Anda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Terlanjur mengirim pesan internal ke pelanggan | Yang diklik **Kirim pesan** | Hubungi pelanggannya segera. Pesannya tidak bisa ditarik |
| Tidak ada yang menjawab di channel | Tidak menyebut nama | Sebut satu orang, atau buat tugasnya |
| Terlalu banyak pemberitahuan | Mengikuti semua channel | Keluar dari yang tidak perlu, atau matikan suaranya |
| Butuh jawaban sekarang juga | Mendesak | Telepon. Obrolan bukan untuk keadaan darurat |

## 7. Checklist Selesai dengan Benar

- [ ] Keputusan hari ini tertulis di dokumennya.
- [ ] Tidak ada permintaan yang hanya hidup di obrolan.
