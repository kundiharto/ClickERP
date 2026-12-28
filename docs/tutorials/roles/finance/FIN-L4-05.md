---
id: FIN-L4-05
title: "Membuat anggaran tahunan dan tahu sejak awal bila akan terlampaui"
summary: "Tetapkan batas tiap bagian, lalu bandingkan dengan yang sudah terpakai dan yang sudah dipesan."
primary_role: finance
related_roles: [manajer-direksi, purchasing]
department: "Keuangan"
level: L4
category: control_strategy
modules: [clickerp_account_budget]
menu_paths:
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Anggaran Analitik"
  - "Keuangan & Akuntansi ▸ Laporan ▸ Manajemen ▸ Laporan Anggaran"
deep_links:
  - label: "Buka Anggaran Analitik"
    url: "/odoo/action-clickerp_account_budget.action_budget"
    required_permissions: [account.group_account_user]
  - label: "Buka Laporan Anggaran"
    url: "/odoo/action-clickerp_account_budget.action_report_budget"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [anggaran, budget, batas biaya, realisasi, rencana tahunan]
required_permissions: [account.group_account_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Akun analitik tiap bagian yang sudah punya realisasi tahun ini."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 7
automation_potential: none
friction_refs: []
key_buttons: ["Buka", "Revisi", "Hasilkan"]
evidence_files:
  - addons/clickerp_account_budget/models/budget.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan yang menyusun |
| **Dibantu oleh** | Tiap kepala bagian, yang mengusulkan dan menyepakati angkanya |
| **Dipakai saat** | November sampai Desember, untuk tahun berikutnya |
| **Yang harus sudah ada** | Akun analitik tiap bagian, dan realisasi tahun ini |
| **Hasil akhir** | Setiap bagian tahu batasnya, dan sisanya bisa dilihat kapan saja |

## 2. Skenario Lapangan

Tiap bagian boleh membeli selama atasannya setuju. Tidak ada yang tahu jumlahnya sudah berapa.

Di bulan Oktober direktur meminta semua pembelian dihentikan. Yang terkena justru bagian yang paling hemat.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Laporan Anggaran** dan lihat kolom yang dianggarkan, tercapai, dan berkomitmen.
2. Buka satu **Anggaran Analitik** yang berjalan. Cukup dibaca, karena **Revisi** langsung membuat versi baru.

## 4. Langkah Penyelesaian & Titik Estafet

1. Ambil realisasi tahun ini per bagian sebagai titik awal.

> **Estafet ke kepala bagian:** kirim angkanya, lalu minta usulan tahun depan beserta alasannya. Beri tenggat dua minggu.

2. Setelah disepakati pimpinan, buka **Anggaran Analitik ▸ Baru**. Isi nama, periode, dan tipenya.
3. Tambahkan satu baris untuk tiap akun analitik beserta jumlahnya.
4. Klik **Hasilkan** bila ingin memecahnya menjadi bulanan atau kuartalan.
5. Klik **Buka**. Sejak itu angkanya dibandingkan dengan jurnal yang diposting.
6. Tiap awal bulan, buka **Laporan Anggaran**. Perhatikan yang **Tercapai** sudah melewati **Teoritis**, karena pemakaiannya lebih cepat dari waktunya.
7. Bila batasnya memang harus berubah, klik **Revisi**. Versi lamanya tetap tersimpan.

## 5. Aturan & Guardrail di Balik Layar

- **Anggaran tidak menahan pembelian.** Ia hanya memperlihatkan. Untuk menahan, minta pimpinan menyalakan persetujuan pembelian di atas nilai tertentu.
- **Hanya jurnal yang punya akun analitik yang terhitung.** Tagihan yang analitiknya kosong tidak muncul.
- **Berkomitmen berarti sudah dipesan tetapi belum ditagih,** dan hanya dihitung dari order pembelian.
- **Teoritis dihitung dari hari yang sudah lewat.** Biaya yang musiman wajar berbeda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Tercapai** nol padahal sudah banyak biaya | Analitik di tagihannya kosong | Isi analitiknya di baris tagihan, mulai dari yang nilainya besar |
| Pameran besar menghabiskan setengah anggaran di satu bulan | Musiman | Pecah per bulan dengan jumlah yang berbeda |
| Dua bagian berbagi satu biaya | Misalnya sewa | Bagi persentasenya di analitik baris tagihannya |
| Direktur menambah anggaran lewat chat | Tidak ada jejaknya | Klik **Revisi**, lalu lampirkan persetujuannya |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap bagian punya satu baris anggaran yang sudah dibuka.
- [ ] Kepala bagian tahu cara melihat sisanya, atau menerima laporannya tiap bulan.
- [ ] Perubahan angka selalu lewat **Revisi**.
