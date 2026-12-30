---
id: FIN-L4-04
title: "Tutup tahun buku tanpa ada yang tertinggal di draf"
summary: "Periksa sepuluh hal sekaligus, bereskan yang merah, lalu kunci tahunnya supaya angkanya tidak berubah lagi."
primary_role: finance
related_roles: [manajer-direksi, hr-ga]
department: "Keuangan"
level: L4
category: control_strategy
modules: [clickerp_account_closing, clickerp_account_asset, clickerp_account_deferred]
menu_paths:
  - "Keuangan & Akuntansi ▸ Tinjauan ▸ Penutupan Buku"
deep_links:
  - label: "Buka Penutupan Buku"
    url: "/odoo/action-clickerp_account_closing.action_closing"
    required_permissions: [account.group_account_manager, account.group_account_user, clickerp_roles.role_auditor]
tags: [tutup tahun, tutup buku, entri penutup, kunci buku, akhir tahun, laba ditahan]
required_permissions: [account.group_account_user]
visibility: role_restricted
status: verified
sandbox_anchor: "Penutupan untuk tahun berjalan. Hasil periksanya tampil setelah mengklik Tinjau."
last_verified_at: "2026-12-30"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Tinjau", "Periksa Ulang", "Validasi", "Buat Entri Penutup", "Kunci Tahun Buku", "Buka Kembali"]
evidence_files:
  - addons/clickerp_account_closing/models/closing.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan yang menyiapkan |
| **Dibantu oleh** | Manajer Keuangan, yang mengesahkan dan mengunci |
| **Dipakai saat** | Januari, setelah tutup bulan Desember |
| **Yang harus sudah ada** | Mutasi bank, stok, dan tagihan Desember yang sudah beres |
| **Hasil akhir** | Tahun bukunya terkunci, dan labanya berpindah ke laba ditahan |

## 2. Skenario Lapangan

Laporan setahun sudah dikirim ke direksi. Seminggu kemudian, seseorang memposting tagihan lama bertanggal November.

Labanya berubah, dan tidak ada yang tahu angka mana yang benar saat SPT Tahunan diisi.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penutupan Buku ▸ Baru**, pilih tahun berjalan, lalu klik **Tinjau**.
2. Baca daftar pemeriksaannya. Yang bertanda galat harus dibereskan, yang bertanda peringatan cukup ditinjau.
3. Berhenti di situ. Meninjau tidak mengubah pembukuan.

## 4. Langkah Penyelesaian & Titik Estafet

1. Selesaikan dulu [tutup bulan Desember](/help/E2E-L4-01).
2. Buka **Penutupan Buku ▸ Baru**, pilih tahunnya, lalu klik **Tinjau**.
3. Bereskan semua galat. Tiga yang paling sering:
   - **Entri masih draf:** posting atau hapus.
   - **Penyusutan belum diposting:** lihat [aset tetap](/help/FIN-L2-04).
   - **Biaya dibayar di muka belum berjalan:** lihat [biaya dibayar di muka](/help/FIN-L2-05).
4. Baca juga peringatannya, misalnya piutang dan utang yang sudah sangat lama. Klik **Periksa Ulang** sampai galatnya habis.

> **Estafet ke Manajer Keuangan:** dari sini hanya Administrator Akuntansi yang bisa melanjutkan.

5. Klik **Validasi**, lalu **Buat Entri Penutup**. Entrinya bertanggal 31 Desember dan **masih draf**.
6. Buka entri itu, periksa akun laba ditahannya, lalu **posting sendiri**. Langkah ini paling sering terlupa.
7. Cetak Neraca dan Laba Rugi, simpan, lalu klik **Kunci Tahun Buku**.

## 5. Aturan & Guardrail di Balik Layar

- **Validasi ditolak selama masih ada galat.** Peringatan tidak menahan.
- **Tahun yang terkunci menolak dokumen bertanggal lama.** Tagihan yang terlambat datang dicatat di tahun berikutnya.
- **Buka Kembali tersedia untuk Administrator Akuntansi,** dan jejaknya tersimpan. Pakai hanya bila laporannya memang harus dikoreksi.
- **Koreksi fiskal untuk SPT Tahunan tidak dihitung di sini.** Serahkan ke konsultan pajak Anda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol **Validasi** tidak tampak | Peran Anda bukan Administrator Akuntansi | Serahkan ke Manajer Keuangan |
| **Kunci Tahun Buku** ditolak | Entri penutup atau entri lain di tahun itu masih draf | Posting atau hapus entrinya, lalu kunci lagi |
| Laba tahun lalu masih tampil sebagai laba berjalan | Entri penutupnya masih draf | Buka entrinya dan posting |
| Auditor meminta koreksi setelah dikunci | Ada yang ditemukan belakangan | Manajer Keuangan mengklik **Buka Kembali**, mencatat koreksinya, lalu mengunci lagi |
| Stok akhir tahun belum dihitung | Opname terlambat | Selesaikan opnamenya sebelum **Validasi**, karena nilainya ikut masuk laporan |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada pemeriksaan yang masih berstatus galat.
- [ ] Entri penutup bertanggal 31 Desember sudah diposting.
- [ ] Neraca dan Laba Rugi final tersimpan sebelum tahunnya dikunci.
