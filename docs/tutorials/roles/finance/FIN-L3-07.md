---
id: FIN-L3-07
title: "Faktur Pajak salah: ganti atau batalkan tanpa meninggalkan selisih"
summary: "Urutannya di Coretax dulu, baru di aplikasi, supaya dua catatan itu tidak pernah berbeda."
primary_role: finance
related_roles: [admin-sales-cs, sales-b2b]
department: "Keuangan"
level: L3
category: edge_case
modules: [clickerp_l10n_id_tax, account]
menu_paths:
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Faktur"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Faktur Pajak"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Masa PPN"
deep_links:
  - label: "Buka Faktur"
    url: "/odoo/customer-invoices"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Faktur Pajak"
    url: "/odoo/action-clickerp_l10n_id_tax.action_tax_vat_line"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user]
  - label: "Buka Masa PPN"
    url: "/odoo/action-clickerp_l10n_id_tax.action_tax_vat_period"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user]
tags: [faktur pajak pengganti, batal faktur pajak, coretax, salah npwp, salah harga, nota retur]
required_permissions: [account.group_account_invoice]
visibility: role_restricted
status: verified
sandbox_anchor: null
last_verified_at: "2026-12-28"
friction_level: moderate
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-TAX-08]
key_buttons: ["Nota Kredit", "Reset ke Draft", "Impor Nomor dari Coretax"]
evidence_files:
  - addons/clickerp_l10n_id_tax/models/account_move.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan yang memegang pajak |
| **Dibantu oleh** | Sales, yang memastikan apa yang salah ke pelanggan |
| **Dipakai saat** | Faktur Pajak sudah dibuat di Coretax, lalu ditemukan kesalahan |
| **Yang harus sudah ada** | Nomor Faktur Pajaknya, dan keputusan apa yang harus dibetulkan |
| **Hasil akhir** | Faktur di aplikasi dan di Coretax sama isinya |

## 2. Skenario Lapangan

Pelanggan mengembalikan faktur karena jumlah barangnya salah. Admin membatalkannya di aplikasi, lalu membuat yang baru.

Faktur Pajak lamanya masih berlaku di Coretax. Saat lapor PPN, jumlahnya tidak cocok, dan tidak ada yang ingat faktur mana.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pajak Indonesia ▸ Faktur Pajak** dan lihat nomor dan masanya.
2. Buka satu faktur, lalu tab **Pajak (Indonesia)**. Nomor Faktur Pajaknya ada di sana. Cukup dibaca.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Tentukan jenis kesalahannya.**
   - **Isi fakturnya salah:** NPWP, alamat, jumlah, atau harga. Jalurnya **pengganti**.
   - **Transaksinya tidak jadi:** jalurnya **pembatalan**.
   - **Barangnya dikembalikan setelah diterima:** jalurnya [retur dengan nota kredit](/help/E2E-L3-04).
2. Periksa **Masa PPN**-nya. Bila sudah ditutup atau dilaporkan, tanyakan ke konsultan pajak **sebelum** mengubah apa pun.
3. **Kerjakan di Coretax lebih dulu:** buat Faktur Pajak pengganti atau batalkan, lalu simpan buktinya.
4. **Pengganti:** di aplikasi, buka fakturnya, klik **Reset ke Draft**, betulkan, lalu konfirmasi lagi. Isi nomor yang berlaku di tab **Pajak (Indonesia)**.
5. **Pembatalan:** klik **Nota Kredit** untuk membalik fakturnya. Jangan menghapus nomornya dari faktur lama.
6. Lampirkan bukti dari Coretax, lalu kirim dokumen yang benar ke pelanggan.

> **Estafet ke Sales:** beri tahu pelanggan nomor mana yang berlaku, supaya mereka tidak mengkreditkan yang lama.

## 5. Aturan & Guardrail di Balik Layar

- **Aplikasi tidak memperingatkan** saat faktur yang sudah punya nomor Faktur Pajak dikembalikan ke draf atau dibatalkan. Karena itu urutannya harus dijaga sendiri.
- **Faktur yang PPN-nya sudah dihitung di masa tertutup tidak bisa ditarik.** Itu melindungi laporan yang sudah dikirim.
- **Aplikasi tidak terhubung langsung ke Coretax.** Mengubah di satu tempat tidak mengubah yang lain.
- **Aturan pengganti dan pembatalan bisa berubah.** Pastikan batas waktunya ke konsultan pajak Anda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Terlanjur dibatalkan di aplikasi | Coretax belum diurus | Batalkan juga di Coretax hari itu juga, lalu catat di fakturnya |
| **Reset ke Draft** ditolak | Masa PPN-nya sudah ditutup | Buat nota kredit di masa yang masih terbuka, atau minta Administrator Pajak membuka masanya |
| Fakturnya sudah dibayar | Pembayarannya terkait | Tentukan dulu apakah nilainya berubah. Bila berkurang, kelebihannya menjadi kredit pelanggan |
| Pelanggan sudah mengkreditkan Faktur Pajak lama | Sudah dilaporkan di sisi mereka | Beri tahu mereka secara tertulis. Mereka juga harus membetulkan laporannya |

## 7. Checklist Selesai dengan Benar

- [ ] Nomor Faktur Pajak di aplikasi sama dengan yang berlaku di Coretax.
- [ ] Bukti pengganti atau pembatalannya terlampir.
- [ ] Pelanggan sudah diberi tahu nomor yang berlaku.
