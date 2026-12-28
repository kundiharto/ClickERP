---
id: FIN-L4-01
title: "Tutup Masa PPN tanpa ada faktur bermasalah yang terlewat"
summary: "Lengkapi nomor Faktur Pajak dan NPWP lebih dulu, lalu tutup masanya setelah daftar masalahnya kosong."
primary_role: finance
related_roles: [manajer-direksi]
department: "Keuangan"
level: L4
category: control_strategy
modules: [clickerp_l10n_id_tax]
menu_paths:
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Masa PPN"
  - "Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Faktur Pajak"
deep_links:
  - label: "Buka Masa PPN"
    url: "/odoo/action-clickerp_l10n_id_tax.action_tax_vat_period"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
  - label: "Buka Impor Nomor Coretax"
    url: "/odoo/action-clickerp_l10n_id_tax.action_number_import"
    required_permissions: [clickerp_l10n_id_tax.group_tax_user, clickerp_roles.role_auditor]
tags: [ppn, masa ppn, faktur pajak, coretax, npwp, lapor pajak, tutup masa]
required_permissions: [clickerp_l10n_id_tax.group_tax_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Masa PPN Desember 2026 yang masih draf."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 8
automation_potential: partial
friction_refs: []
key_buttons: ["Hitung Ulang dari Pembukuan", "Tutup Masa PPN", "Impor Nomor dari Coretax"]
evidence_files:
  - addons/clickerp_l10n_id_tax/models/vat_period.py
  - addons/clickerp_l10n_id_tax/models/account_move.py
  - addons/clickerp_l10n_id_tax/wizard/vat_close.py
  - addons/clickerp_l10n_id_tax/models/number_import.py
  - addons/clickerp_l10n_id_tax/views/tax_views.xml
---

## 1. Kartu Identitas

| | |
|---|---|
| **Disiapkan oleh** | Akuntan |
| **Ditutup oleh** | Manajer Keuangan |
| **Dipakai saat** | Awal bulan, untuk masa bulan sebelumnya |
| **Yang harus sudah ada** | Semua faktur dan tagihan bulan itu sudah dikonfirmasi |
| **Hasil akhir** | Masa tertutup, jurnal PPN terbentuk, dan rekapnya siap dibandingkan dengan Coretax |

## 2. Skenario Lapangan

Rekap PPN dibuka sehari sebelum batas lapor. Ratusan faktur belum punya nomor Faktur Pajak, dan sebagian pelanggannya belum punya NPWP.

Masanya tetap ditutup supaya tidak terlambat. Bulan berikutnya, angka di pembukuan tidak sama dengan yang dilaporkan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Masa PPN**, lalu buka masa Desember 2026.
2. Klik **Hitung Ulang dari Pembukuan**. Lihat **Faktur Bermasalah** dan bandingkan dengan jumlah barisnya.
3. Baris yang bermasalah berwarna. Baca kolom **Catatan/Masalah** di paling kanan. Jangan menutup masanya.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Akuntan:** pastikan faktur dan tagihan bulan itu tidak ada yang masih draf.
2. **Akuntan:** buka **Masa PPN**, pilih masanya, lalu klik **Hitung Ulang dari Pembukuan**.
3. **Akuntan:** buka **Impor Nomor Coretax**, klik **Impor Nomor dari Coretax**, pilih daftar Faktur Pajak dari Coretax, lalu klik **Cocokkan**.
4. **Akuntan:** periksa baris yang belum dicentang, lalu klik **Isi Nomor yang Dicentang**. Masalahnya di Masa PPN langsung berkurang.
5. **Akuntan:** lengkapi NPWP atau NIK di kontak pelanggan, dan nomor Faktur Pajak di tagihan vendor. Lalu hitung ulang sampai **Faktur Bermasalah** nol.

> **Estafet ke Manajer Keuangan:** kirim jumlah kurang atau lebih bayarnya. Bila masih ada masalah yang tersisa, sebutkan fakturnya dan alasannya.

6. **Manajer Keuangan:** buka masanya, lalu periksa **Faktur Bermasalah** dan bandingkan jumlah PPN dengan Coretax.
7. **Manajer Keuangan:** klik **Tutup Masa PPN**. Bila masih ada yang bermasalah, baca jumlahnya, lalu klik **Lihat Fakturnya**, atau isi alasannya dan klik **Tetap Tutup**. Jurnal penutupnya dibuat pada tanggal akhir masa.
8. **Manajer Keuangan:** laporkan lewat Coretax, lalu simpan rekapnya dengan **Ekspor XLSX**.

## 5. Aturan & Guardrail di Balik Layar

- **Hanya Manajer Keuangan yang menutup dan membuka kembali.** Akuntan menyiapkan sampai siap ditutup.
- **Masa ditutup berurutan.** Bulan sebelumnya harus tertutup dulu.
- **Masanya mengikuti tanggal Faktur Pajak.** Bila kosong, yang dipakai tanggal pencatatannya.
- **Masa tertutup menolak dokumen baru.** Faktur ber-PPN di masa itu tidak bisa dikonfirmasi, dan yang sudah dihitung tidak bisa dikembalikan ke draf.
- **Menutup dengan masalah butuh alasan.** Alasannya tersimpan di riwayat masa.
- **Faktur Pajak yang fakturnya sudah ditarik ikut disebut** bila belum diurus di Coretax. Klik **Lihat yang Belum Diurus**, lalu ikuti [caranya](/help/FIN-L3-07).
- **PPN masukan tanpa nomor tidak dikreditkan.** Bila nomornya datang sebelum masa ditutup, isi lalu hitung ulang.
- **Lebih bayar terbawa ke masa berikutnya**, kecuali ditandai restitusi.
- **Batas lapor diingatkan di Insights** beberapa hari sebelumnya, beserta jumlah faktur bermasalahnya.
- **Rekap ini bukan SPT.** Pelaporan resminya tetap lewat Coretax.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Hampir semua faktur bermasalah | Nomor dari Coretax belum diisi | Impor daftarnya sekaligus, jangan diketik satu per satu |
| Baris impor bertanda **Periksa dulu** | Nilai atau NPWP di berkas berbeda | Baca keterangannya. Betulkan di sumber yang keliru sebelum dicentang |
| "Hanya Administrator Pajak yang boleh menutup Masa PPN." | Anda masuk sebagai Akuntan | Serahkan ke Manajer Keuangan |
| "Tutup … terlebih dahulu." | Bulan sebelumnya masih draf | Selesaikan bulan itu dulu |
| Faktur ditolak karena tanggalnya di masa yang sudah ditutup | Dokumennya terlambat | Pakai tanggal di masa yang masih terbuka bila memang boleh. Bila tidak, minta Manajer Keuangan membuka kembali masanya, lalu laporannya dibetulkan di Coretax |
| Faktur yang sudah dilaporkan tidak bisa dikembalikan ke draf | PPN-nya sudah dihitung di masa tertutup | Buat nota kredit di masa yang masih terbuka, atau minta masanya dibuka kembali |

## 7. Checklist Selesai dengan Benar

- [ ] **Faktur Bermasalah** nol, atau setiap sisanya punya alasan tertulis.
- [ ] Jumlah faktur dan PPN sama dengan di Coretax.
- [ ] Masanya berstatus ditutup sebelum batas lapor.
