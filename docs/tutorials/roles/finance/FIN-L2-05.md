---
id: FIN-L2-05
title: "Biaya dibayar di muka: sewa, asuransi, dan langganan setahun"
summary: "Bayar setahun sekali, tetapi biayanya dibagi rata tiap bulan tanpa menghitung dan menjurnal sendiri."
primary_role: finance
related_roles: [manajer-direksi]
department: "Keuangan"
level: L2
category: variation
modules: [clickerp_account_deferred, account]
menu_paths:
  - "Keuangan & Akuntansi ▸ Vendor ▸ Tagihan"
  - "Keuangan & Akuntansi ▸ Laporan ▸ Manajemen ▸ Beban Dibayar di Muka"
deep_links:
  - label: "Buka Tagihan"
    url: "/odoo/vendor-bills"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Beban Dibayar di Muka"
    url: "/odoo/action-clickerp_account_deferred.action_report_deferred_expense"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [dibayar di muka, prepaid, sewa, asuransi, langganan tahunan, amortisasi]
required_permissions: [account.group_account_invoice, account.group_account_readonly]
visibility: role_restricted
status: verified
sandbox_anchor: "Tagihan pemasok berstatus draf untuk jasa yang berlaku beberapa bulan."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 5
automation_potential: none
friction_refs: []
key_buttons: ["Konfirmasi"]
evidence_files:
  - addons/clickerp_account_deferred/models/account_move.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dipakai saat** | Tagihannya mencakup lebih dari satu bulan, misalnya sewa, asuransi, domain, atau lisensi |
| **Yang harus sudah ada** | Tagihan dari pemasok beserta masa berlakunya |
| **Hasil akhir** | Biayanya tercatat tiap bulan sesuai masa berlakunya |

## 2. Skenario Lapangan

Sewa kantor setahun dibayar di bulan Januari. Laba Januari tampak rugi besar, dan sebelas bulan berikutnya tampak terlalu bagus.

Akuntan lalu membuat jurnal pembagi tiap bulan dari catatan sendiri. Bulan Juli terlewat, dan baru ketahuan saat tutup tahun.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Beban Dibayar di Muka** untuk melihat yang sedang berjalan.
2. Buat satu **Tagihan** draf dengan satu baris, lalu tampilkan kolom **Mulai Penangguhan** dan **Akhir Penangguhan** dari ikon pengatur kolom di ujung kanan tabel.
3. Isi keduanya, tetapi jangan diposting. Hapus drafnya setelah selesai mencoba.

## 4. Langkah Penyelesaian & Titik Estafet

1. Catat tagihannya dari **Tagihan ▸ Baru**, dengan akun biaya yang sebenarnya, misalnya beban sewa.
2. Isi **Mulai Penangguhan** dan **Akhir Penangguhan** di barisnya sesuai masa berlakunya. Bila kolomnya tidak tampak, munculkan dari ikon pengatur kolom.
3. Klik **Konfirmasi**. Entri pembaginya langsung dibuat: satu entri memindahkan biayanya ke Biaya Dibayar Dimuka, lalu satu entri untuk tiap bulan.
4. Bayar tagihannya seperti biasa. Jadwal pembayarannya tidak memengaruhi pembagian biayanya.
5. Tiap akhir bulan, buka **Beban Dibayar di Muka** dan cocokkan sisanya.

## 5. Aturan & Guardrail di Balik Layar

- **Dibagi menurut masa berlakunya, bukan tanggal bayarnya.**
- **Entri bulan yang belum tiba tetap draf** sampai tanggalnya. Itu bukan kesalahan.
- **Entri yang seharusnya sudah berjalan tetapi masih draf menahan penutupan tahun.**
- **Akunnya sudah disiapkan di pengaturan perusahaan,** jadi tidak perlu dipilih tiap kali.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kolom penangguhannya tidak ada | Disembunyikan dari tabel | Klik ikon pengatur kolom di ujung kanan judul tabel, lalu centang keduanya |
| Tagihannya sudah diposting tanpa masa berlaku | Terlewat | Selama masanya belum ditutup, klik **Reset ke Draft**, isi tanggalnya, lalu konfirmasi lagi |
| Langganannya dihentikan di tengah jalan | Pemasok mengembalikan sisanya | Minta nota kredit, lalu periksa entri bulan berikutnya yang belum terposting bersama akuntan |
| Nilainya kecil, misalnya domain setahun | Tidak sebanding dengan pekerjaannya | Langsung biayakan. Sepakati batas nilainya sekali untuk seluruh perusahaan |

## 7. Checklist Selesai dengan Benar

- [ ] Biaya bulan ini hanya seperduabelas dari tagihan setahun.
- [ ] Sisanya tampil di **Beban Dibayar di Muka**.
