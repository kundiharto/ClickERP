---
id: FIN-L4-03
title: "Tahan pembayaran tagihan yang tidak cocok sampai ada pengecualian"
summary: "Cari penyebab tagihan ditahan, betulkan sumbernya, dan minta pengecualian hanya bila memang harus dibayar."
primary_role: finance
related_roles: [purchasing, manajer-direksi]
department: "Keuangan"
level: L4
category: control_strategy
modules: [clickerp_purchase_match, clickerp_approvals]
menu_paths:
  - "Keuangan & Akuntansi ▸ Vendor ▸ Tagihan"
  - "Persetujuan ▸ Manajer ▸ Persetujuan untuk Ditinjau"
deep_links:
  - label: "Buka Tagihan"
    url: "/odoo/vendor-bills"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Persetujuan untuk Ditinjau"
    url: "/odoo/action-clickerp_approvals.action_request_review"
    required_permissions: [base.group_user]
tags: [tagihan vendor, pencocokan, pembayaran ditahan, pengecualian, selisih harga]
required_permissions: [account.group_account_invoice]
visibility: role_restricted
status: verified
sandbox_anchor: "Buat tagihan dari order pembelian yang barangnya sudah diterima, lalu naikkan harganya."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: [FRIC-APV-06]
key_buttons: []
evidence_files:
  - addons/clickerp_purchase_match/models/account_move.py
  - addons/clickerp_roles/models/purchase_match.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan yang mencatat tagihan vendor |
| **Dibantu oleh** | Pembelian untuk urusan harga, Gudang untuk urusan jumlah |
| **Diputuskan oleh** | Penyetuju yang ditunjuk, bila harus tetap dibayar |
| **Dipakai saat** | Tagihan bertanda **Pembayaran ditahan** |
| **Hasil akhir** | Tagihannya cocok, atau pengecualiannya tercatat beserta alasannya |

## 2. Skenario Lapangan

Vendor menagih dengan harga baru, padahal ordernya memakai harga lama. Selisihnya kecil per unit, jadi tidak ada yang curiga. Setelah dibayar, uangnya sulit diminta kembali.

## 3. Latihan Langsung di Data Sandbox 2026

1. Pilih order pembelian yang barangnya sudah diterima dan belum ditagih, lalu buat tagihannya.
2. Naikkan harganya 10%, lalu konfirmasi. Pita **Pembayaran ditahan** muncul beserta alasannya.
3. Kembalikan ke draft dan betulkan harganya. Pitanya hilang.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Keuangan & Akuntansi ▸ Vendor ▸ Tagihan**, lalu buka tagihannya.
2. Baca alasannya di pita kuning. Buka tab **Pencocokan** untuk melihat barisnya.
3. Cocokkan dengan tagihan asli dari vendor. Bila salah ketik, klik **Reset ke Draft** dan betulkan.
4. Bila tagihan vendornya yang keliru, minta nota kredit atau tagihan pengganti. Bila barangnya belum lengkap, tunggu penerimaannya dicatat. Tahanannya lepas sendiri setelah cocok.
5. Bila memang harus dibayar, klik **Minta Pengecualian**. Alasannya terisi sendiri; tambahkan mengapa selisih itu diterima.

> **Estafet ke Penyetuju:** permintaannya muncul di **Persetujuan untuk Ditinjau**. Penyetuju membuka tagihannya, memeriksa selisihnya, lalu memutuskan. Setelah disetujui, tombol **Bayar** bisa dipakai.

## 5. Aturan & Guardrail di Balik Layar

- **Yang dicocokkan ada tiga:** harga di order, jumlah yang diterima, dan jumlah yang sudah ditagih di tagihan lain.
- **Selisih kecil boleh lewat menurut batas yang diatur Administrator.** Bawaannya 1% untuk harga dan 0% untuk jumlah.
- **Harga yang lebih rendah juga ditahan.** Barangnya bisa berbeda, atau tagihannya belum lengkap.
- **Pengecualian berlaku untuk isi yang disetujui.** Bila tagihannya diubah sesudah itu, pembayarannya ditahan lagi dan perlu diminta ulang.
- **Pengaju tidak bisa menyetujui permintaannya sendiri.**
- **Tagihan tanpa order pembelian tidak dicocokkan.** Contohnya listrik dan sewa. Periksa tagihan seperti ini dengan bukti lain.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Persetujuan sudah menunggu." | Pengecualiannya sudah diminta | Tanyakan kepada penyetujunya. Jangan membuat tagihan baru |
| Beberapa tagihan dipilih, semuanya gagal dibayar | Satu di antaranya ditahan | Keluarkan tagihan yang disebut di pesannya, lalu bayar sisanya |
| Alasannya menyebut barang sudah ditagih di tagihan lain | Vendor menagih dua kali, atau tagihannya tercatat dobel | Buka ordernya dan periksa semua tagihannya sebelum membatalkan salah satu |
| Tagihan barang dagangan tidak ditahan dan tidak bertanda cocok | Tagihannya dibuat tanpa memilih order | Batalkan, lalu buat tagihannya dari order pembeliannya |

## 7. Checklist Selesai dengan Benar

- [ ] Penyebab selisihnya diketahui, bukan hanya disetujui.
- [ ] Yang bisa dibetulkan sudah dibetulkan di sumbernya.
- [ ] Setiap pengecualian punya alasan yang bisa dibaca orang lain.
