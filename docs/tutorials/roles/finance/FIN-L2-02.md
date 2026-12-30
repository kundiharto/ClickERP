---
id: FIN-L2-02
title: "Bayar jasa kalibrasi luar: potong PPh 23 dan terbitkan bukti potong"
summary: "Pilih objek pajak di baris tagihan jasa supaya PPh 23 terpotong sendiri, bayar sisanya, lalu terbitkan dan kirim bukti potongnya."
primary_role: finance
related_roles: [teknisi-qc, purchasing]
department: "Keuangan"
level: L2
category: variation
modules: [account, clickerp_l10n_id_tax]
menu_paths:
  - "Keuangan & Akuntansi ▸ Vendor ▸ Tagihan"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Bukti Potong PPh"
deep_links:
  - label: "Buka Tagihan"
    url: "/odoo/vendor-bills"
    required_permissions: [account.group_account_invoice, account.group_account_readonly]
  - label: "Buka Bukti Potong PPh"
    url: "/odoo/action-clickerp_l10n_id_tax.action_tax_withholding"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
tags: [PPh 23, bukti potong, jasa, kalibrasi, NPWP, Coretax, tagihan]
required_permissions: [account.group_account_invoice, clickerp_l10n_id_tax.group_tax_user, purchase.group_purchase_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Pajak Indonesia ▸ Bukti Potong PPh. Buka satu bukti yang sudah diterbitkan dan telusuri tagihannya."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Rekam", "Bayar", "Terbitkan", "Cetak PDF", "Batalkan"]
evidence_files:
  - addons/clickerp_l10n_id_tax/models/withholding.py
  - addons/clickerp_l10n_id_tax/models/tax_object.py
  - addons/clickerp_l10n_id_tax/models/account_move.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan yang memegang pajak |
| **Dibantu oleh** | Teknisi (memastikan jasanya selesai) dan Pembelian (data pemasok) |
| **Dipakai saat** | Tagihan berisi jasa, misalnya kalibrasi di laboratorium luar atau perbaikan alat |
| **Yang harus sudah ada** | Tagihan pemasok dan NPWP atau NIK-nya di kontak |
| **Hasil akhir** | Pemasok menerima bayaran setelah dipotong PPh, beserta bukti potongnya |

## 2. Skenario Lapangan

Laboratorium luar menagih jasa kalibrasi. Keuangan membayar penuh seperti membeli barang.

Akhir bulan baru ketahuan bahwa PPh-nya tidak dipotong. Perusahaan tetap wajib menyetor, dan meminta uangnya kembali dari laboratorium itu tidak mudah.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pajak Indonesia ▸ Bukti Potong PPh** dan pilih satu yang sudah diterbitkan.
2. Baca **DPP**, **Tarif (%)**, dan **PPh Dipotong**.
3. Buka tagihannya dari bukti itu. Lihat kolom **Objek Pajak PPh** di barisnya, dan sisa tagihan yang sudah berkurang.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka tagihannya. Pisahkan baris jasa dan baris barang bila keduanya ditagih bersama.
2. Di baris jasa, pilih **Objek Pajak PPh** yang sesuai, misalnya jasa teknik atau jasa perawatan dan perbaikan.
3. Periksa NPWP atau NIK pemasoknya di kontak.
4. Klik **Rekam**. Bukti potongnya dibuat sebagai draf, dan sisa tagihannya berkurang sebesar potongan.
5. Klik **Bayar**. Jumlah yang ditawarkan sudah jumlah setelah dipotong. Bila nilainya mencapai batas di **Kendali Keuangan**, pembayarannya menunggu persetujuan dulu, lalu Anda klik **Konfirmasi** setelah uangnya ditransfer.
6. Buka **Bukti Potong PPh**, periksa isinya, lalu klik **Terbitkan**.
7. Isi **Nomor Bukti Potong Coretax** setelah dilaporkan. Klik **Cetak PDF**, lalu kirim ke pemasok.

> **Estafet ke Pembelian:** bila NPWP pemasoknya kosong, minta sebelum tagihannya direkam. Tarif tanpa NPWP lebih tinggi.

## 5. Aturan & Guardrail di Balik Layar

- **Tarifnya mengikuti objek pajak dan NPWP.** Untuk PPh 23 jasa, tarifnya 2%, dan menjadi 4% bila pemasoknya tidak punya NPWP.
- **PPh dihitung dari nilai jasa sebelum PPN**, bukan dari total tagihan.
- **Pilihan terakhir diingat.** Untuk pemasok dan produk yang sama, **Objek Pajak PPh** terisi sendiri. Tetap periksa.
- **Tagihan tidak bisa kembali ke draf** selama bukti potongnya masih terbit.
- **Membatalkan bukti potong mengembalikan sisa tagihannya** menjadi penuh.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tagihan jasa terbayar penuh | **Objek Pajak PPh** tidak diisi | Bicarakan dengan pemasok: uangnya dikembalikan, atau dipotong dari tagihan berikutnya |
| Tarifnya 4%, padahal pemasok punya NPWP | NPWP belum dicatat di kontak | Batalkan buktinya, isi NPWP, lalu rekam ulang |
| Tagihan ditolak saat direkam | Jumlah digit NPWP-nya salah | Perbaiki di kontak pemasok |
| Tagihan perlu diperbaiki setelah bukti terbit | Buktinya mengunci tagihan | **Batalkan** buktinya, perbaiki tagihannya, lalu terbitkan yang baru |
| Pemasok menolak dipotong | Pemasok punya surat keterangan bebas | Minta suratnya, lalu tanyakan ke Administrator Pajak sebelum merekam |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap baris jasa punya **Objek Pajak PPh**.
- [ ] Yang dibayar sama dengan tagihan dikurangi PPh.
- [ ] Bukti potongnya **Diterbitkan** dan nomor Coretax-nya terisi.
- [ ] PDF-nya sudah dikirim ke pemasok.
