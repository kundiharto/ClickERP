---
id: MGT-L4-10
title: "Menyiapkan data untuk auditor atau pemeriksa pajak"
summary: "Kumpulkan laporan, dokumen, dan jejak perubahannya dalam satu folder, tanpa membuka gaji dan harga ke orang luar."
primary_role: manajer-direksi
related_roles: [finance, it-markom]
department: "Manajemen"
level: L4
category: control_strategy
modules: [clickerp_account_reports, account, clickerp_documents]
menu_paths:
  - "Keuangan & Akuntansi ▸ Laporan ▸ Laporan Statement ▸ Neraca Saldo"
  - "Keuangan & Akuntansi ▸ Laporan ▸ Laporan Statement ▸ Buku Besar"
  - "Keuangan & Akuntansi ▸ Tinjauan ▸ Kontrol ▸ Audit Trail"
  - "Dokumen"
deep_links:
  - label: "Buka Neraca Saldo"
    url: "/odoo/action-clickerp_account_reports.action_report_trial_balance"
    required_permissions: [account.group_account_basic, account.group_account_readonly]
  - label: "Buka Buku Besar"
    url: "/odoo/action-clickerp_account_reports.action_report_general_ledger"
    required_permissions: [account.group_account_basic, account.group_account_readonly]
  - label: "Buka Audit Trail"
    url: "/odoo/action-account.action_account_audit_trail_report"
    required_permissions: [account.group_account_readonly]
  - label: "Buka Dokumen"
    url: "/odoo/action-clickerp_documents.action_document"
    required_permissions: [base.group_user]
tags: [auditor, pemeriksaan pajak, sp2dk, audit laporan keuangan, jejak audit, buku besar]
required_permissions: [account.group_account_readonly]
visibility: role_restricted
status: verified
sandbox_anchor: "Laporan tahun lalu yang bukunya sudah dikunci."
last_verified_at: "2026-12-28"
friction_level: moderate
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-AUD-02]
key_buttons: ["Ekspor XLSX", "Cetak"]
evidence_files:
  - addons/clickerp_account_reports/__manifest__.py
  - addons/clickerp_roles/__manifest__.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Manajer Keuangan |
| **Dibantu oleh** | Direktur, yang menyetujui apa yang boleh diserahkan |
| **Dipakai saat** | Ada audit tahunan, permintaan bank, atau surat dari kantor pajak |
| **Yang harus sudah ada** | Surat permintaan yang menyebut periode dan data yang diminta |
| **Hasil akhir** | Satu folder berisi semua yang diminta, dan catatan apa yang sudah diserahkan |

## 2. Skenario Lapangan

Auditor datang dan meminta buku besar, faktur, dan kontrak. Setiap hari ada permintaan baru.

Supaya cepat, seseorang memberinya akun direksi. Auditor itu kini bisa membuka slip gaji semua orang.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Neraca Saldo**, pilih tahun lalu, lalu klik **Ekspor XLSX**.
2. Buka **Audit Trail** dan saring satu minggu. Lihat siapa mengubah apa. Keduanya tidak mengubah data.

## 4. Langkah Penyelesaian & Titik Estafet

1. Baca suratnya. Catat periode, jenis data, dan tenggatnya. Untuk surat dari kantor pajak, hubungi konsultan pajak Anda **sebelum** menjawab apa pun.
2. Minta persetujuan direktur tentang apa yang diserahkan.
3. Pastikan bukunya sudah dikunci, supaya angkanya tidak berubah selama diperiksa. Caranya ada di [tutup tahun buku](/help/FIN-L4-04).
4. Ambil laporannya untuk periode yang sama: Neraca Saldo, Buku Besar, Neraca, Laba Rugi, Umur Piutang, dan Umur Hutang. Pakai **Ekspor XLSX** untuk diolah auditor, dan **Cetak** untuk ditandatangani.
5. Buat satu folder khusus di **Dokumen**, lalu simpan semuanya di sana bersama faktur dan kontrak yang diminta.

> **Estafet ke bagian lain:** mintalah kontrak, sertifikat, dan bukti kirim dari pemiliknya, dengan tenggat dua hari lebih awal.

6. Bila ditanya siapa mengubah sebuah jurnal, jawab dari **Audit Trail**.
7. Catat setiap berkas yang diserahkan: tanggal, isinya, dan penerimanya.

## 5. Aturan & Guardrail di Balik Layar

- **Jangan memberi akun ke orang luar.** Peran yang bisa membaca seluruh pembukuan juga membuka penjualan dan pembelian, dan peran direksi membuka slip gaji. Serahkan berkas, bukan akses.
- **Audit Trail baru terkunci bila setelannya dinyalakan.** Bawaannya mati, sehingga catatannya masih bisa dihapus. Minta administrator menyalakan **Jejak Audit Terbatas** di pengaturan Akuntansi, jauh sebelum ada pemeriksaan.
- **Data karyawan dan pelanggan dilindungi undang-undang.** Serahkan hanya yang diminta secara tertulis.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Angkanya beda dengan laporan yang dulu dikirim | Ada dokumen lama yang diposting setelahnya | Cari di **Audit Trail** sejak tanggal laporan itu, lalu jelaskan dengan tertulis |
| Fakturnya ribuan | Auditor meminta semuanya | Tawarkan contoh acak dari Buku Besar. Auditor biasanya memilih sendiri sampelnya |
| Auditor tetap meminta masuk ke aplikasi | Ingin memeriksa sendiri | Dampingi di layar Anda, dengan Anda yang memegang tetikus |
| Dokumen aslinya hilang | Hanya ada di email orang yang sudah keluar | Minta salinannya ke pelanggan atau pemasok, dan catat bahwa itu salinan |

## 7. Checklist Selesai dengan Benar

- [ ] Setelan **Jejak Audit Terbatas** sudah menyala.
- [ ] Semua berkas ada di satu folder, dengan daftar serah terimanya.
- [ ] Tidak ada akun baru yang dibuat untuk orang luar.
- [ ] Laporan yang diserahkan sama dengan yang tersimpan setelah tutup tahun.
