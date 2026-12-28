---
id: ITM-L2-07
title: "Email promosi yang dibaca, bukan ditandai spam"
summary: "Pilih penerima yang tepat, uji dulu, dan hormati yang ingin berhenti."
primary_role: it-markom
related_roles: [sales-b2b, admin-sales-cs]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [mass_mailing]
menu_paths:
  - "Email Marketing ▸ Surat"
  - "Email Marketing ▸ Penerima ▸ Milis"
  - "Email Marketing ▸ Laporan ▸ Analisis Mailing"
deep_links:
  - label: "Buka Surat"
    url: "/odoo/email-marketing"
    required_permissions: [mass_mailing.group_mass_mailing_user]
  - label: "Buka Milis"
    url: "/odoo/mailing-lists"
    required_permissions: [mass_mailing.group_mass_mailing_user]
  - label: "Buka Analisis Mailing"
    url: "/odoo/action-mass_mailing.mailing_trace_report_action_mail"
    required_permissions: [mass_mailing.group_mass_mailing_user]
tags: [email promosi, newsletter, email blast, milis, spam, berhenti berlangganan]
required_permissions: [mass_mailing.group_mass_mailing_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Milis pelanggan yang sudah ada, dan surat yang pernah dikirim."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 8
automation_potential: none
friction_refs: []
key_buttons: ["Baru", "Tes", "Kirim", "Jadwal"]
evidence_files:
  - docs/modul/penjualan-layanan.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf pemasaran atau sales |
| **Dibantu oleh** | Administrator, yang menyiapkan server email |
| **Dipakai saat** | Ada produk baru, pameran, atau penawaran yang cocok untuk kelompok tertentu |
| **Yang harus sudah ada** | Server email yang sudah disetel, dan milis yang penerimanya memang bersedia |
| **Hasil akhir** | Penerima yang tepat membaca, dan yang membalas menjadi peluang |

## 2. Skenario Lapangan

Promosi alat laboratorium dikirim ke semua kontak, termasuk pemasok dan pelamar kerja.

Puluhan orang menandainya sebagai spam. Sejak itu penawaran resmi pun masuk ke folder spam pelanggan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Milis** dan lihat kelompok beserta jumlah kontaknya.
2. Buka **Surat ▸ Baru**, isi judul, lalu pilih templat. **Jangan klik Kirim atau Jadwal.** Hapus drafnya setelah selesai.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Sekali di awal:** administrator menyetel server email keluar dan mengirim satu email percobaan. Tanpa itu, suratnya hanya menunggu di antrean.
2. Tentukan **satu tujuan** dan **satu kelompok**. Pilih milisnya, atau buat yang baru di **Penerima ▸ Milis**.
3. Buka **Surat ▸ Baru**. Tulis judul yang menyebut manfaatnya, di bawah 50 huruf.
4. Pilih templatnya, lalu tulis singkat: masalahnya, solusinya, dan **satu** tombol. Biarkan tautan berhenti berlangganan di bagian bawah.
5. Klik **Tes** dan kirim ke alamat Anda sendiri. Buka di HP, dan coba semua tautannya.
6. Klik **Jadwal** untuk hari kerja pagi, atau **Kirim** bila memang harus sekarang.

> **Estafet ke Sales:** beri tahu sebelum dikirim, supaya mereka siap menjawab pertanyaan pelanggannya.

7. Dua hari kemudian, buka **Analisis Mailing**. Perhatikan yang terbuka, diklik, terpental, dan berhenti.
8. Bersihkan alamat yang terpental sebelum pengiriman berikutnya.

## 5. Aturan & Guardrail di Balik Layar

- **Yang berhenti berlangganan tidak menerima lagi,** walau masih ada di milis.
- **Berhenti di email tidak menghentikan WhatsApp,** dan sebaliknya. Lihat [permintaan berhenti](/help/ITM-L2-06).
- **Kirim hanya ke orang yang pernah berhubungan** atau menyetujui. Alamat hasil membeli daftar merusak nama baik perusahaan.
- **Surat yang sudah terkirim tidak bisa ditarik.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Statusnya tertahan di antrean | Server emailnya belum disetel | Minta administrator mengerjakan langkah 1 |
| Banyak yang terpental | Alamatnya sudah lama | Hapus yang terpental, lalu kirim lebih sering ke kelompok yang lebih kecil |
| Masuk folder spam | Domainnya belum dikonfirmasi | Minta administrator mengatur SPF dan DKIM di penyedia domain |
| Ada harga yang salah setelah terkirim | Tidak diuji | Kirim ralat singkat ke milis yang sama, hari itu juga |

## 7. Checklist Selesai dengan Benar

- [ ] Email percobaannya sudah dibuka di HP.
- [ ] Penerimanya hanya kelompok yang dituju.
- [ ] Hasilnya dicatat untuk dibandingkan dengan surat berikutnya.
