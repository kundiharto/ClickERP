---
id: FIN-L3-02
title: "Cocokkan mutasi rekening dolar setelah membayar pemasok luar negeri"
summary: "Pasangkan pembayaran ke pemasok luar negeri dengan tagihannya, dan biarkan sistem membukukan selisih kursnya."
primary_role: finance
related_roles: [purchasing]
department: "Keuangan"
level: L3
category: edge_case
modules: [clickerp_bank_reconcile]
menu_paths:
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Rekonsiliasi"
deep_links:
  - label: "Buka Rekonsiliasi"
    url: "/odoo/action-clickerp_bank_reconcile.action_clickerp_bank_matching"
    required_permissions: [account.group_account_readonly]
tags: [bank, dolar, valas, kurs, selisih kurs, pemasok luar negeri, rekonsiliasi, impor]
required_permissions: [account.group_account_readonly]
visibility: role_restricted
status: verified
sandbox_anchor: "Tagihan vendor bermata uang asing yang belum dibayar, di daftar Tagihan."
last_verified_at: "2026-12-27"
friction_level: moderate
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-BANK-06]
key_buttons: ["Validasi", "Batalkan"]
evidence_files:
  - addons/clickerp_bank_reconcile/models/bank_rec.py
  - addons/clickerp_bank_reconcile/static/src/matching.xml
  - addons/clickerp_bank_reconcile/tests/test_foreign.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Pembelian, bila tagihan pemasoknya belum jelas |
| **Dipakai saat** | Pembayaran ke pemasok luar negeri sudah muncul di mutasi bank |
| **Yang harus sudah ada** | Tagihan pemasoknya sudah dikonfirmasi, dan kurs hari pembayarannya sudah terisi |
| **Hasil akhir** | Tagihannya lunas dan selisih kursnya tercatat sendiri |

## 2. Skenario Lapangan

Tagihan pemasok dicatat bulan lalu. Saat dibayar, kursnya sudah bergeser, jadi rupiahnya tidak sama dengan yang tercatat.

Mutasinya dibiarkan menggantung karena "belum pas". Selisihnya dihitung di lembar kerja lain, dan akhir tahun tidak ada yang ingat asalnya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Tagihan**, lalu cari satu tagihan bermata uang asing yang belum dibayar. Catat nomor, pemasok, dan jumlahnya.
2. Buka **Rekonsiliasi** dan pilih rekening yang biasa dipakai membayarnya.
3. Klik **Rekonsiliasi** pada satu transaksi. Cari nomor tagihan tadi dan lihat jumlah yang tampil dalam mata uang asalnya. Tutup panelnya tanpa mengklik **Validasi**.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Rekonsiliasi**, lalu pilih rekening yang dipakai membayar: rekening dolar atau rekening rupiah.
2. Klik **Rekonsiliasi** di barisnya, lalu centang tagihan yang nomor dan nama pemasoknya sesuai. Bila tidak ada di **Saran**, cari nomornya.
3. Bila yang dibayar baru sebagian dari rekening rupiah, isi jumlah dolarnya di kotak **jumlah**. Dari rekening dolar, jumlahnya sudah terbaca sendiri.
4. Baca tabel **Yang akan dibukukan**: jumlah yang dilunasi, kursnya, dan **Selisih kurs** yang menjadi laba atau rugi. Cocokkan kursnya dengan bukti transfer.
5. Bila rekening dolar ikut dipotong biaya bank, pilih akun biayanya di **Selisih / akun**.
6. Klik **Validasi**. Selisih kursnya dibukukan bersamaan.

> **Estafet ke Pembelian:** bila jumlah yang dibayar tidak cocok dengan tagihan mana pun, kirim tanggal, jumlah, dan keterangannya. Biarkan barisnya terbuka sampai tagihannya jelas.

## 5. Aturan & Guardrail di Balik Layar

- **Dari rekening rupiah, kursnya dihitung dari uang yang benar-benar keluar.** Rupiah yang keluar dibagi dolar yang dilunasi.
- **Dari rekening dolar, rupiahnya memakai tabel kurs hari itu.** Periksa kursnya sebelum **Validasi**, terutama bila tabelnya belum diperbarui.
- **Kurs yang terlalu jauh ditolak.** Batasnya 5% dari tabel kurs, dan bisa diubah di pengaturan akuntansi. Penyebab yang paling sering adalah tagihan yang salah atau pembayaran sebagian.
- **Nomor di keterangan transfer memudahkan pencocokan.** Tagihan yang nomor pemasoknya tertulis di sana bertanda **Yakin** dan tampil paling atas.
- **Transaksi mata uang asing tidak dicocokkan otomatis.** Kursnya menentukan laba rugi, jadi selalu dilihat orang.
- **Selisih kurs masuk ke akun laba atau rugi selisih kurs perusahaan.** Akunnya tidak perlu dipilih.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Nilai transaksi … terlalu jauh dari nilai dokumennya" | Dibayar sebagian, tagihannya keliru, atau kurs hari itu belum diperbarui | Isi jumlah dolar yang dibayar. Bila sudah benar, periksa tabel kursnya |
| "Pembayaran beda mata uang memakai seluruh nilai transaksi…" | Biaya bank diisi di **Selisih / akun** pada pembayaran dari rekening rupiah | Kosongkan akunnya. Minta bank memisahkan biayanya, atau catat biayanya sebagai transaksi sendiri |
| Yang ditawarkan bukan milik pemasok itu | Jumlahnya kebetulan sama | Abaikan urutannya. Cari nomor tagihannya, lalu centang yang nama pemasoknya sesuai |
| Tagihannya sudah lunas, mutasinya masih terbuka | Pembayarannya sudah dicatat lewat tombol **Bayar** | Centang baris pembayarannya, bukan tagihan lain yang jumlahnya sama |
| Salah memasangkan | Tagihan lain yang tercentang | Klik **tampilkan semua**, cari barisnya, lalu **Batalkan**. Selisih kursnya ikut dibatalkan |

## 7. Checklist Selesai dengan Benar

- [ ] Tagihan pemasoknya berstatus lunas, atau sisanya sama dengan yang memang belum dibayar.
- [ ] Kurs di tabel sesuai dengan bukti transfer.
- [ ] Tidak ada mutasi lama yang menggantung karena selisih kurs.
