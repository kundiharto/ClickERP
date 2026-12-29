---
id: ADS-L4-01
title: "Cari penyebab tiket terlambat dari analisis SLA"
summary: "Temukan jenis keluhan dan orang yang paling sering melewati target, lalu putuskan apa yang diperbaiki."
primary_role: admin-sales-cs
related_roles: [manajer-direksi, teknisi-qc]
department: "Penjualan & Pemasaran"
level: L4
category: control_strategy
modules: [clickerp_helpdesk]
menu_paths:
  - "Helpdesk ▸ Pelaporan ▸ Analisis Status SLA"
  - "Helpdesk ▸ Pelaporan ▸ Analisis Tiket"
deep_links:
  - label: "Buka Analisis Status SLA"
    url: "/odoo/action-clickerp_helpdesk.action_ticket_sla"
    required_permissions: [clickerp_helpdesk.group_helpdesk_user, clickerp_roles.group_business_view]
  - label: "Buka Analisis Tiket"
    url: "/odoo/action-clickerp_helpdesk.action_ticket_analysis"
    required_permissions: [clickerp_helpdesk.group_helpdesk_user, clickerp_roles.group_business_view]
tags: [tiket, sla, keluhan, terlambat, analisis]
required_permissions: [clickerp_helpdesk.group_helpdesk_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Tiket satu tahun dengan empat kebijakan SLA; pakai saringan SLA Gagal di Analisis Tiket."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 8
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_helpdesk/models/sla.py
  - addons/clickerp_helpdesk/models/ticket.py
  - addons/clickerp_helpdesk/views/ticket_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Manajer Layanan | Membaca analisis dan memutuskan perbaikannya |
| Agen Layanan | Menjelaskan sebab di tiket yang gagal |
| Teknisi | Menjawab bila keterlambatannya di pengerjaan |

**Dipakai saat** evaluasi bulanan, atau ketika pelanggan mulai sering menagih. **Hasil akhirnya** satu sebab utama dan satu perbaikan yang jelas pemiliknya.

## 2. Skenario Lapangan

Empat dari sepuluh tiket lewat target. Tim diminta "lebih cepat", dan bulan berikutnya angkanya sama saja.

Setelah dipilah, yang terlambat kebanyakan keluhan alat rusak. Agen menjawab dalam beberapa jam, tetapi tiketnya menunggu suku cadang berhari-hari. Meminta agen lebih cepat tidak akan mengubah apa pun.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Helpdesk ▸ Pelaporan ▸ Analisis Tiket**. Baca jumlah tiket dan **SLA Gagal (%)** tiap tim.
2. Pilih favorit **Penyebab Terlambat** di kotak pencarian.
3. Cari jenis yang jumlahnya paling banyak, lalu buka beberapa tiketnya.

Membaca analisis tidak mengubah data.

## 4. Langkah Penyelesaian & Titik Estafet

**Manajer Layanan**

1. Buka **Helpdesk ▸ Pelaporan ▸ Analisis Status SLA**. Klik **Pengukuran**, lalu centang **Hitung** dan **Jam hingga Tercapai**. Bandingkan kolom **Berhasil** dan **Gagal**: seberapa banyak, dan seberapa lama.
2. Klik **Layanan Pelanggan**, lalu pilih **Kebijakan** untuk melihat target mana yang paling sering gagal.
3. Buka **Analisis Tiket**, lalu pilih favorit **Penyebab Terlambat**. Tiket yang gagal langsung terbagi menurut **Tipe Tiket** dan tim.
4. Ulangi dengan **Penanggung Jawab**, **Prioritas**, dan **Bulan**. Cari satu kelompok yang jauh lebih banyak dari yang lain.
5. Bandingkan **Jam hingga Respons Pertama** dengan **Jam hingga Ditutup**. Keduanya rata-rata, dan tiket yang belum direspons atau belum ditutup tidak ikut. Respons dihitung dari balasan ke pelanggan, bukan dari **Log catatan**. Respons cepat tetapi lama ditutup berarti hambatannya di pengerjaan, bukan di agen.
6. Klik angkanya untuk membuka daftar tiketnya. Baca lima sampai sepuluh tiket, lalu catat apa yang ditunggu.

> **Estafet ke Agen Layanan dan Teknisi:** kirim daftar tiketnya dan tanyakan apa yang ditunggu, bukan siapa yang salah.

7. Tetapkan satu perbaikan dengan pemilik dan tanggalnya, misalnya stok suku cadang yang paling sering ditunggu.
8. Bulan berikutnya, ulangi langkah 3 dengan kelompok yang sama dan bandingkan.

## 5. Aturan & Guardrail di Balik Layar

- **Satu tiket bisa punya beberapa target.** Tiket mendesak juga terkena target prioritas di bawahnya, jadi jumlah di Analisis Status SLA lebih besar daripada jumlah tiketnya.
- **Tiket yang terlambat ikut dihitung lamanya.** **Jam hingga Tercapai** adalah rata-rata, dan target yang belum tercapai tidak ikut.
- **SLA Gagal (%)** dihitung dari tiket yang punya target. Tiket tanpa target tidak ikut membagi.
- **Tiket yang dibatalkan punya kelompok sendiri**, jadi tidak menaikkan jumlah yang berhasil.
- **Tenggat memakai jam kerja**, sedangkan **Jam hingga Ditutup** dan **Jam hingga Tercapai** memakai jam kalender. Keduanya tidak bisa dibandingkan langsung.
- **Waktu menunggu pelanggan ikut dihitung.** Baca isi tiketnya sebelum menyimpulkan timnya lambat.
- **Lama di setiap tahap tidak ada di laporan ini.** Bacanya dari riwayat di tiketnya.
- **Hanya Manajer Layanan yang bisa mengubah Kebijakan SLA.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Rata-rata jam hingga ditutup terlihat terlalu pendek | Tiket yang dibatalkan atau digabung ikut dihitung karena punya tanggal tutup | Saring tiket yang benar-benar selesai |
| Semua jenis tiket sama banyaknya | **Tipe Tiket** diisi asal | Minta agen mengisinya dengan benar sebulan, baru dianalisis lagi |
| Satu orang paling banyak gagal | Bisa jadi ia memegang tiket paling banyak atau paling sulit | Bandingkan dengan jumlah semua tiketnya, tanpa saringan |
| Targetnya selalu gagal untuk semua orang | Targetnya tidak sesuai kemampuan | Bahas dengan Manajer. Ubah target setelah sebabnya diketahui, bukan supaya angkanya bagus |

## 7. Checklist Selesai dengan Benar

- [ ] Jenis tiket yang paling sering terlambat sudah diketahui.
- [ ] Sebabnya diambil dari isi tiket, bukan dari dugaan.
- [ ] Ada satu perbaikan dengan pemilik dan tanggal.
