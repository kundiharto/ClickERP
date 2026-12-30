---
id: ADS-L2-04
title: "Meminta penilaian pelanggan dan menindaklanjuti yang tidak puas"
summary: "Penilaian diminta sendiri saat tiket selesai, dan yang buruk dihubungi di hari yang sama."
primary_role: admin-sales-cs
related_roles: [teknisi-qc, manajer-direksi]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_helpdesk]
menu_paths:
  - "Helpdesk ▸ Pelaporan ▸ Rating Pelanggan"
deep_links:
  - label: "Buka Rating Pelanggan"
    url: "/odoo/action-clickerp_helpdesk.action_ticket_rating"
    required_permissions: [clickerp_helpdesk.group_helpdesk_user, clickerp_roles.group_business_view]
tags: [rating, penilaian pelanggan, kepuasan, ulasan, tidak puas, csat]
required_permissions: [clickerp_helpdesk.group_helpdesk_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Tiket yang sudah mendapat penilaian."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 6
automation_potential: none
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_helpdesk/models/ticket.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Agen Layanan Pelanggan |
| **Dibantu oleh** | Manajer Layanan, yang menghubungi pelanggan yang kecewa |
| **Dipakai saat** | Setiap kali tiket selesai |
| **Yang harus sudah ada** | Email pelanggan di tiketnya, dan server email yang sudah disetel |
| **Hasil akhir** | Keluhan yang tersisa ketahuan selagi masih bisa diperbaiki |

## 2. Skenario Lapangan

Alat seorang pelanggan diperbaiki, dan tiketnya ditutup. Menurut kita, selesai.

Menurut pelanggan, teknisinya datang terlambat dua kali. Ia tidak mengeluh. Kontrak tahun depannya diberikan ke perusahaan lain.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Rating Pelanggan**, lalu kelompokkan menurut agen atau bulan.
2. Buka satu yang bernilai **Tidak Puas** dan baca komentarnya. Tidak ada yang berubah.

## 4. Langkah Penyelesaian & Titik Estafet

1. Pastikan email pelanggannya terisi di tiket, lalu tutup tiketnya seperti biasa. Permintaan penilaian terkirim sendiri saat tiketnya masuk tahap **Selesai**.
2. Pelanggan mengklik salah satu: **Puas**, **Biasa Saja**, atau **Tidak Puas**, dan boleh menulis komentar.
3. Tiap pagi, buka **Rating Pelanggan** dan lihat yang masuk sejak kemarin.
4. **Tidak Puas:** telepon hari itu juga. Dengarkan dulu, jangan membela diri. Buka lagi tiketnya bila masalahnya belum selesai.

> **Estafet ke Manajer Layanan:** pelanggan besar yang tidak puas dihubungi langsung oleh manajer, bersama salesnya.

5. **Puas:** ucapkan terima kasih, lalu minta izin memakai komentarnya sebagai testimoni.
6. Sebulan sekali, cari pola: satu agen, satu produk, atau satu jenis masalah. Perbaiki satu.

## 5. Aturan & Guardrail di Balik Layar

- **Tautannya khusus untuk tiket itu** dan tidak perlu masuk dengan akun.
- **Tiket tanpa email pelanggan tidak mendapat permintaan.**
- **Bila server email belum disetel, permintaannya tidak sampai.** Tanyakan ke administrator bila tidak ada satu pun jawaban.
- **Jangan memakai nilainya untuk menghukum.** Agen akan memilih tiket yang mudah, dan masalahnya disembunyikan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tidak ada yang menilai | Emailnya tidak terkirim atau kosong | Periksa satu tiket: emailnya terisi, dan server emailnya berfungsi |
| Nilainya buruk karena hal di luar layanan | Misalnya harga | Tetap telepon, lalu teruskan ke bagian yang tepat |
| Satu pelanggan selalu menilai buruk | Bisa jadi ada masalah lama | Baca semua tiketnya sebelum menelepon |
| Nilainya bagus tetapi pelanggannya hilang | Yang kecewa memilih diam | Tanyakan langsung saat menawarkan perpanjangan |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap **Tidak Puas** punya catatan telepon.
- [ ] Satu pola sudah diperbaiki bulan ini.
