---
id: FIN-L3-07
title: "Faktur Pajak salah: ganti atau batalkan tanpa meninggalkan selisih"
summary: "Aplikasi menanyakan keadaannya di Coretax sebelum faktur ditarik, dan mengingatkan sampai urusannya selesai."
primary_role: finance
related_roles: [admin-sales-cs, sales-b2b]
department: "Keuangan"
level: L3
category: edge_case
modules: [clickerp_l10n_id_tax, account]
menu_paths:
  - "Keuangan & Akuntansi ▸ Pelanggan ▸ Faktur"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Faktur Pajak"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Faktur Pajak yang Ditarik"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Masa PPN"
deep_links:
  - label: "Buka Faktur"
    url: "/odoo/customer-invoices"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Faktur Pajak"
    url: "/odoo/action-clickerp_l10n_id_tax.action_tax_vat_line"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
  - label: "Buka Faktur Pajak yang Ditarik"
    url: "/odoo/action-clickerp_l10n_id_tax.action_tax_fp_change"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
  - label: "Buka Masa PPN"
    url: "/odoo/action-clickerp_l10n_id_tax.action_tax_vat_period"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
tags: [faktur pajak pengganti, batal faktur pajak, coretax, salah npwp, salah harga, nota retur]
required_permissions: [account.group_account_invoice]
visibility: role_restricted
status: verified
sandbox_anchor: null
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 4
automation_potential: partial
friction_refs: [FRIC-TAX-08]
key_buttons: ["Nota Kredit", "Kembalikan ke Draf"]
evidence_files:
  - addons/clickerp_l10n_id_tax/models/fp_change.py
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
2. **Kerjakan di Coretax lebih dulu,** lalu simpan buktinya. Bila Masa PPN-nya sudah dilaporkan, tanyakan ke konsultan pajak sebelum mengubah apa pun.
3. Buka fakturnya, lalu klik **Kembalikan ke Draf**. Jawab keadaannya di Coretax:
   - **Sudah diganti** atau **Sudah dibatalkan:** nomor lamanya pindah ke riwayat, dan kolomnya kosong untuk nomor baru.
   - **Belum diurus, ingatkan saya:** fakturnya tetap bisa dibetulkan sekarang, dan satu tugas bertenggat dibuat.
4. Betulkan lalu konfirmasi lagi, atau klik **Batal** bila transaksinya tidak jadi. Isi nomor yang baru di tab **Pajak (Indonesia)**, dan lampirkan bukti dari Coretax.

> **Estafet ke Sales:** beri tahu pelanggan nomor mana yang berlaku, supaya mereka tidak mengkreditkan yang lama.

**Yang tadinya belum diurus:** setelah selesai di Coretax, buka fakturnya dan klik **Sudah Diganti** atau **Sudah Dibatalkan** di kotak kuning.

## 5. Aturan & Guardrail di Balik Layar

- **Faktur yang Faktur Pajaknya sudah dibuat tidak bisa ditarik tanpa jawaban,** juga lewat tindakan massal. Yang dihitung: sudah bernomor, atau berkas Coretax-nya sudah dibuat.
- **Isinya ternyata tidak berubah?** Bila fakturnya dikonfirmasi lagi dengan isi yang sama, tugasnya selesai sendiri dan nomornya tetap dipakai.
- **Masa PPN tidak ditutup diam-diam.** Faktur Pajak yang belum diurus disebut saat masanya ditutup, dan alasannya diminta.
- **Aplikasi tidak terhubung langsung ke Coretax.** Jawaban Anda dipercaya dan dicatat atas nama Anda, tetapi tidak bisa diperiksa sendiri oleh aplikasi.
- **Tenggat dan penerima tugasnya diatur** Administrator Pajak di **Pajak Indonesia ▸ Konfigurasi**.
- **Aturan pengganti dan pembatalan bisa berubah.** Pastikan batas waktunya ke konsultan pajak Anda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Fakturnya sudah dibatalkan, tetapi Coretax belum diurus | Dijawab **Belum diurus** | Buka **Faktur Pajak yang Ditarik**, urus yang lewat batas lebih dulu, lalu klik hasilnya di fakturnya |
| **Kembalikan ke Draf** ditolak | Masa PPN-nya sudah ditutup | Buat nota kredit di masa yang masih terbuka, atau minta Administrator Pajak membuka masanya |
| Fakturnya sudah dibayar | Pembayarannya terkait | Tentukan dulu apakah nilainya berubah. Bila berkurang, kelebihannya menjadi kredit pelanggan |
| Pelanggan sudah mengkreditkan Faktur Pajak lama | Sudah dilaporkan di sisi mereka | Beri tahu mereka secara tertulis. Mereka juga harus membetulkan laporannya |

## 7. Checklist Selesai dengan Benar

- [ ] Nomor Faktur Pajak di aplikasi sama dengan yang berlaku di Coretax.
- [ ] Bukti pengganti atau pembatalannya terlampir.
- [ ] Tidak ada kotak kuning lagi di fakturnya.
- [ ] Pelanggan sudah diberi tahu nomor yang berlaku.
