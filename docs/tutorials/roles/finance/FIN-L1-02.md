---
id: FIN-L1-02
title: "Impor mutasi rekening rupiah dan cocokkan dengan faktur"
summary: "Unggah mutasi dari bank, biarkan sistem mencocokkan yang nomornya jelas, lalu selesaikan sisanya satu per satu."
primary_role: finance
related_roles: []
department: "Keuangan"
level: L1
category: daily_ops
modules: [clickerp_bank_import, clickerp_bank_reconcile]
menu_paths:
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Impor Mutasi Bank"
  - "Keuangan & Akuntansi ▸ Akuntansi ▸ Transaksi ▸ Rekonsiliasi"
deep_links:
  - label: "Buka Impor Mutasi Bank"
    url: "/odoo/action-clickerp_bank_import.action_clickerp_bank_import"
    required_permissions: [account.group_account_readonly]
  - label: "Buka Rekonsiliasi"
    url: "/odoo/action-clickerp_bank_reconcile.action_clickerp_bank_matching"
    required_permissions: [account.group_account_readonly]
tags: [bank, mutasi, rekening, rekonsiliasi, pembayaran, faktur, lunas]
required_permissions: [account.group_account_readonly]
visibility: role_restricted
status: verified
sandbox_anchor: "Transaksi yang belum dicocokkan di layar Rekonsiliasi, pada rekening rupiah mana pun."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Rekonsiliasi otomatis", "Validasi", "Batalkan"]
evidence_files:
  - addons/clickerp_bank_import/views/bank_import_views.xml
  - addons/clickerp_bank_reconcile/static/src/matching.js
  - addons/clickerp_bank_reconcile/models/bank_rec.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Finance, sebaiknya setiap hari |
| **Dibantu oleh** | Penjualan, bila pengirim uangnya tidak dikenali |
| **Dipakai saat** | Mutasi rekening rupiah sudah bisa diunduh dari bank |
| **Yang harus sudah ada** | File mutasi dari internet banking |
| **Hasil akhir** | Faktur yang sudah dibayar berstatus lunas, dan setiap mutasi punya penjelasan |

## 2. Skenario Lapangan

Pelanggan mentransfer hari Senin. Hari Kamis sistem masih menulis fakturnya belum dibayar, jadi pengingat tagihan tetap terkirim.

Pelanggan tersinggung karena merasa sudah membayar. Uangnya memang ada di rekening sejak Senin, hanya belum ada yang mencatatnya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Rekonsiliasi** dan pilih satu rekening rupiah.
2. Klik **Rekonsiliasi otomatis**. Yang muncul baru pratinjau, dan belum ada yang tersimpan.
3. Baca pasangannya, lalu tutup jendelanya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Impor Mutasi Bank**. Periksa **Jurnal**, karena yang terisi adalah rekening pertama dan belum tentu rekening Anda. Lalu pilih **File mutasi**.
2. Klik **Uji** dan gulir ke bawah jendela. Cocokkan jumlah baris dan **Selisih bersih** dengan file dari bank.
3. Klik **Impor**. Daftar hasilnya menampilkan tanggal, keterangan, dan jumlah tiap baris.
4. Buka **Rekonsiliasi**, pilih rekeningnya, lalu klik **Rekonsiliasi otomatis**. Transaksi yang nomor faktur dan jumlahnya sama sudah dicentang. Periksa, lalu klik tombol **Rekonsiliasi … transaksi**.
5. Untuk sisanya, klik **Rekonsiliasi** di barisnya. Saran yang namanya tertulis di keterangan transfer ada di paling atas beserta alasannya. Baca nomor dan namanya sebelum memilih.
6. Untuk biaya bank, isi akunnya di **Selisih / akun**, misalnya Biaya Administrasi Bank.
7. Setelah sisanya **0,00**, klik **Validasi**.

> **Estafet ke Penjualan:** bila pengirim uangnya tidak dikenali, kirim tanggal, jumlah, dan keterangannya ke Penjualan. Biarkan barisnya terbuka sampai ada jawaban.

## 5. Aturan & Guardrail di Balik Layar

- **Mutasi yang sama tidak masuk dua kali.** Baris yang sudah pernah diimpor dilewati, jadi file dengan tanggal yang tumpang tindih tetap aman.
- **Hanya nomor dan jumlah yang sama persis yang dicentang otomatis.** Calon lain bertanda **Perlu dicek** dan menunggu keputusan Anda.
- **Validasi menunggu sisa 0,00.** Selisih harus diberi akun, sehingga tidak ada uang tanpa penjelasan.
- **Rekening dan tagihan mata uang asing juga bisa dicocokkan.** Kurs dan selisih kursnya tampil sebelum **Validasi**.
- **Gabungan faktur hanya ditawarkan, tidak dibukukan sendiri.** Yang memutuskan tetap Anda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Setelah klik **Uji** seperti tidak terjadi apa-apa | Hasilnya ada di bagian paling bawah jendela | Gulir ke bawah |
| "Semua … transaksi sudah pernah diimpor (duplikat)" | File itu sudah pernah diunggah | Tidak perlu apa-apa. Unduh mutasi tanggal berikutnya |
| Mutasi masuk ke rekening yang salah | **Jurnal** tidak diperiksa sebelum impor | Jangan dicocokkan. Minta manajer akuntansi menghapusnya, lalu impor ulang |
| Dua saran bertulisan **Nama mirip dengan keterangan** | Ada dua pelanggan yang namanya hampir sama | Cocokkan nomor faktur dan jumlahnya. Bila ragu, tanyakan Penjualan |
| Satu transfer untuk banyak faktur, atau kurang karena dipotong PPh | Pelanggan membayar sekaligus | Klik **Pilih** pada gabungan yang ditawarkan, lalu cocokkan dengan rincian dari pelanggan. PPh yang dipotong tercatat dan bukti potongnya ditunggu di **Bukti Potong dari Pelanggan** |
| Uangnya melebihi fakturnya | Pelanggan membayar lebih | Pilih fakturnya, lalu klik **Lunasi, sisanya kredit**. Kelebihannya tersimpan atas nama pelanggan itu |
| Salah mencocokkan | Faktur lain yang terpilih | Klik **tampilkan semua**, cari barisnya, lalu **Batalkan**. Barisnya terbuka lagi untuk dicocokkan ulang |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah transaksi yang diimpor sama dengan di file dari bank.
- [ ] Faktur yang dibayar berstatus lunas.
- [ ] Setiap baris yang masih terbuka sudah ditanyakan ke seseorang.
