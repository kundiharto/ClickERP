---
id: ITM-L3-04
title: "Menggabungkan kontak pelanggan yang tercatat dua kali"
summary: "Satukan dua kontak yang ternyata sama tanpa kehilangan pesanan, tagihan, dan riwayatnya."
primary_role: it-markom
related_roles: [admin-sales-cs, finance]
department: "Penjualan & Pemasaran"
level: L3
category: edge_case
modules: [clickerp_partner_dedupe]
menu_paths:
  - "Kontak ▸ Kebersihan Duplikat ▸ Kandidat Duplikat"
  - "Kontak ▸ Kebersihan Duplikat ▸ Jejak Penggabungan"
deep_links:
  - label: "Buka Kandidat Duplikat"
    url: "/odoo/action-clickerp_partner_dedupe.action_candidates"
    required_permissions: [clickerp_partner_dedupe.group_partner_dedupe_manager]
  - label: "Buka Jejak Penggabungan"
    url: "/odoo/action-clickerp_partner_dedupe.action_merge_logs"
    required_permissions: [clickerp_partner_dedupe.group_partner_dedupe_manager]
tags: [kontak ganda, gabung kontak, duplikat, pelanggan dobel, bersih data]
required_permissions: [base.group_system]
visibility: admin_only
status: verified
sandbox_anchor: "Daftar Kandidat Duplikat berstatus menunggu tinjauan."
last_verified_at: "2026-12-29"
friction_level: moderate
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-MRG-01]
key_buttons: ["Pindai Sekarang", "Bandingkan & Gabung", "Tandai Bukan Duplikat"]
evidence_files:
  - addons/clickerp_partner_dedupe/wizard/merge_wizard.py
  - addons/clickerp_partner_dedupe/tests/test_dedupe_engine.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Administrator |
| **Dibantu oleh** | Admin Penjualan, yang memastikan keduanya memang orang atau perusahaan yang sama |
| **Dipakai saat** | Ditemukan pelanggan atau pemasok yang tercatat dua kali |
| **Yang harus sudah ada** | Kepastian dari orang yang mengenal pelanggannya |
| **Hasil akhir** | Satu kontak aktif yang memuat seluruh riwayat keduanya |

## 2. Skenario Lapangan

PT dan CV dengan nama yang sama sama-sama terdaftar. Separuh pesanannya di kontak pertama, separuh lagi di kontak kedua.

Keuangan menagih yang satu, sementara yang lain sudah menunggak tiga bulan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kandidat Duplikat**, lalu baca kolom **Yang sama**.
2. Klik **Bandingkan & Gabung** pada satu baris. Bandingkan kedua kolomnya, lalu klik **Batal**.

Membandingkan tidak mengubah apa pun. **Penggabungan tidak bisa dibatalkan dengan satu klik**, jadi jangan dipakai untuk latihan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Kandidat Duplikat**. Klik **Pindai Sekarang** bila kontaknya baru ditambahkan.
2. Kerjakan yang NPWP, telepon, atau emailnya sama lebih dulu. Yang hanya bernama mirip sering kali memang berbeda.

> **Estafet ke Admin Penjualan:** tanyakan apakah keduanya benar-benar pelanggan yang sama. PT dan CV dengan nama yang sama bisa jadi dua badan usaha.

3. **Bukan orang yang sama:** klik **Bukan Duplikat**. Pasangan itu tidak ditawarkan lagi.
4. **Memang sama:** klik **Bandingkan & Gabung**. Pilih kontak yang dipertahankan, lalu tentukan nilai mana yang dipakai di tiap baris.
5. Baca jumlah pesanan, faktur, dan pembayaran yang ikut pindah. Centang **Saya sudah memeriksa pratinjau**, lalu klik **Gabungkan**.
6. Kontak yang dipertahankan langsung terbuka. Periksa alamat, NPWP, dan terminnya. Jejaknya ada di **Jejak Penggabungan**.

## 5. Aturan & Guardrail di Balik Layar

- **Kontak yang kalah diarsipkan, bukan dihapus.** Nama, telepon, email, dan kode pelanggan lamanya tetap bisa dicari.
- **Semua transaksi pindah ke kontak yang dipertahankan.**
- **Cetakan ulang dokumen lama memakai nama kontak yang baru.** Nama saat dokumen itu dibuat tersimpan di **Jejak Penggabungan**.
- **Dua kontak yang sama-sama punya akun pengguna tidak bisa digabung.** Layarnya menjelaskan sebabnya.
- **Badan usaha dengan NPWP berbeda jangan digabung,** walau pemiliknya sama.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kandidatnya ribuan | Banyak nama perusahaan yang mirip | Kerjakan sedikit demi sedikit, mulai dari yang sudah bertransaksi |
| Terlanjur menggabungkan dua perusahaan berbeda | Hanya melihat namanya | Hentikan dulu transaksinya, lalu buka **Jejak Penggabungan** untuk memisahkannya dengan bantuan pengelola sistem |
| Pelanggan baru terus tercatat dua kali | Kontaknya tidak dicek sebelum dibuat | Bagikan [cek kontak ganda sebelum membuat pelanggan](/help/ADS-L1-02) |
| Pasangannya tidak ada di daftar | Tidak ada data yang mirip | Di daftar **Kontak**, centang keduanya, lalu pilih **Tindakan ▸ Gabungkan Kontak (Aman)** |

## 7. Checklist Selesai dengan Benar

- [ ] Kontak yang kalah tidak lagi muncul saat mencari pelanggan.
- [ ] Jumlah pesanan di kontak yang dipertahankan sudah bertambah.
- [ ] Penggabungannya tercatat di **Jejak Penggabungan**.
