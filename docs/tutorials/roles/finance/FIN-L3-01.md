---
id: FIN-L3-01
title: "Tagihan yang sama masuk dua kali lewat email dan kurir"
summary: "Kenali tagihan pemasok yang sudah pernah dicatat, pastikan mana yang asli, dan batalkan salinannya sebelum dibayar."
primary_role: finance
related_roles: [purchasing]
department: "Keuangan"
level: L3
category: edge_case
modules: [account, clickerp_duplicate_guard]
menu_paths:
  - "Keuangan & Akuntansi ▸ Vendor ▸ Tagihan"
deep_links:
  - label: "Buka tagihan pemasok"
    url: "/odoo/vendor-bills"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
tags: [tagihan ganda, pemasok, bayar dua kali, faktur pajak]
required_permissions: [account.group_account_invoice, purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Tagihan pemasok yang nomor referensinya terisi, untuk dicoba dicatat ulang."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Konfirmasi", "Batal"]
evidence_files:
  - addons/clickerp_duplicate_guard/models/account_move.py
  - addons/clickerp_duplicate_guard/models/duplicate_mixin.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Staf Pembelian, untuk memastikan ke pemasok |
| **Dipakai saat** | Tagihan datang lagi lewat jalur yang berbeda |
| **Yang harus sudah ada** | Nomor tagihan dan tanggalnya, persis seperti di dokumen pemasok |
| **Hasil akhir** | Satu tagihan pemasok tercatat sekali dan dibayar sekali |

## 2. Skenario Lapangan

Pemasok mengirim tagihan lewat email. Seminggu kemudian aslinya datang lewat kurir, lalu dicatat orang lain.

Keduanya masuk daftar bayar. Bila lolos, uangnya baru kembali setelah berminggu-minggu menagih ke pemasok.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Keuangan & Akuntansi ▸ Vendor ▸ Tagihan**. Pilih satu yang nomor referensinya terisi.
2. Buat tagihan baru dengan pemasok, nomor, dan tanggal yang sama, lalu simpan. Baca pesan penolakannya.
3. Ubah nomornya sedikit dan coba lagi. Kali ini hanya muncul peringatan. Batalkan hasil latihannya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Sebelum mencatat, cari nomor tagihannya di daftar **Tagihan**.
2. Isi nomor dan tanggal persis seperti di dokumen pemasok. Jangan disingkat.
3. Bila tersimpan tetapi muncul pita peringatan, buka tagihan yang disebut. Bandingkan nomor, tanggal, order pembelian, dan totalnya.

> **Estafet ke Pembelian:** bila masih ragu, minta Pembelian memastikan ke pemasok apakah itu satu tagihan atau dua.

4. **Bila sama dan salinannya masih draf:** klik **Batal** di salinannya.
5. **Bila salinannya terlanjur dikonfirmasi dan belum dibayar:** klik **Reset ke Draft**, lalu **Batal**.
6. **Bila keduanya memang berbeda:** tulis alasannya di riwayat tagihan, lalu klik **Konfirmasi**.

## 5. Aturan & Guardrail di Balik Layar

- **Pemasok, nomor, dan tanggal yang sama ditolak saat disimpan.** Pesannya menyebut tagihan yang sudah ada.
- **Nomor mirip atau tanggal berbeda hanya diperingatkan.** Sebagian pemasok memang memakai ulang nomornya.
- **Nomor seri Faktur Pajak juga diperiksa.** Nomor yang sudah dipakai di tagihan lain akan ditahan.
- **Pemeriksaannya membandingkan nomor dan tanggal.** Ketik keduanya persis seperti di dokumen pemasok.
- **Tagihan yang sudah lunas tidak bisa dibayar lagi.** Karena itu pastikan tidak ada salinannya sebelum membayar.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Data ini sudah ada: … Tidak bisa disimpan atau dikonfirmasi" | Tagihannya sudah dicatat | Buka tagihan yang disebut. Lampirkan dokumen barunya di sana |
| Tidak ada peringatan sama sekali | Nomor tagihannya dikosongkan | Isi nomornya. Untuk tagihan dari pesanan, nomornya ditanyakan saat **Konfirmasi**; untuk listrik atau sewa tidak |
| **Buat Tagihan** di order pembelian menjawab "sudah ditagih seluruhnya" | Tidak ada sisa yang bisa ditagih | Klik **Buka Tagihannya** untuk melihat tagihan yang lama |
| Dua-duanya sudah dibayar | Terlambat diketahui | Minta Pembelian menagih pengembalian atau nota kredit dari pemasok |

## 7. Checklist Selesai dengan Benar

- [ ] Mencari nomor tagihan itu hanya menghasilkan satu tagihan aktif.
- [ ] Salinannya berstatus batal, bukan draf yang dibiarkan.
- [ ] Setiap peringatan yang dilewati punya alasan tertulis.
