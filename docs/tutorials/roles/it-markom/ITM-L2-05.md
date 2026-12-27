---
id: ITM-L2-05
title: "Lampiran faktur dan karyawan terkumpul sendiri di folder"
summary: "Lampiran faktur, pesanan, dan karyawan bisa masuk sendiri ke folder yang tepat. Salinannya hanya terbuka untuk orang yang boleh melihat data asalnya."
primary_role: it-markom
related_roles: [finance, hr-ga]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_documents]
menu_paths:
  - "Dokumen ▸ Konfigurasi ▸ Sentralisasi File"
  - "Dokumen ▸ Dokumen"
  - "Dokumen ▸ Konfigurasi ▸ Folder"
  - "Dokumen ▸ Minta File"
deep_links:
  - label: "Buka Sentralisasi File"
    url: "/odoo/action-clickerp_documents.action_central"
    required_permissions: [clickerp_documents.group_documents_manager]
  - label: "Buka Dokumen"
    url: "/odoo/action-clickerp_documents.action_document"
    required_permissions: [base.group_user]
  - label: "Buka Folder"
    url: "/odoo/action-clickerp_documents.action_folder"
    required_permissions: [base.group_user]
  - label: "Buka Minta File"
    url: "/odoo/action-clickerp_documents.action_request_wizard"
    required_permissions: [base.group_user]
tags: [lampiran, folder, arsip, dokumen, pemeriksaan, izin]
required_permissions: [clickerp_documents.group_documents_manager]
visibility: admin_only
status: verified
sandbox_anchor: "Dokumen ▸ Konfigurasi ▸ Sentralisasi File. Ada dua belas aturan. Folder Layanan Pelanggan sudah berisi lampiran tugas lapangan."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: [FRIC-DOC-03]
key_buttons: []
evidence_files:
  - addons/clickerp_documents/models/central.py
  - addons/clickerp_documents/models/document.py
  - addons/clickerp_documents/models/folder.py
  - addons/clickerp_documents/models/permission.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Administrator (tim IT) |
| **Dibantu oleh** | Keuangan dan SDM (menentukan siapa yang boleh membuka foldernya) |
| **Dipakai saat** | Berkas tersebar di tiap transaksi dan dicari satu per satu saat pemeriksaan |
| **Yang harus sudah ada** | Daftar orang yang berhak untuk setiap folder |
| **Hasil akhir** | Lampiran baru tersalin ke folder yang benar dan hanya terbuka untuk orang yang berhak |

## 2. Skenario Lapangan

Auditor meminta semua faktur pemasok bulan Maret. Berkasnya ada, tetapi menempel di 180 tagihan yang berbeda.

Dua orang menghabiskan dua hari untuk membuka dan mengunduhnya satu per satu.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Dokumen ▸ Konfigurasi ▸ Sentralisasi File** dan baca folder tujuan tiap aturan.
2. Buka **Dokumen ▸ Dokumen**, lalu folder **Layanan Pelanggan**. Buka satu berkas dan lihat dari tugas mana asalnya.
3. Buka **Konfigurasi ▸ Folder**, pilih satu folder, dan baca tab **Berbagi & Akses**. Jangan mengubahnya saat berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Dokumen ▸ Konfigurasi ▸ Sentralisasi File** dan periksa folder tujuan tiap aturan. Arsipkan aturan yang tidak dipakai.
2. Buka **Konfigurasi ▸ Folder** dan baca tab **Berbagi & Akses** pada **SDM**, **Keuangan**, dan **Legal**. Ketiganya sudah dibatasi lewat **Hanya untuk Peran**. Isi kolom yang sama untuk folder lain yang tidak untuk semua orang.
3. Untuk orang di luar peran itu, misalnya auditor atau staf legal, tambahkan namanya di **Izin** beserta tanggal **Kedaluwarsa**.
4. Coba dengan satu lampiran: unggah lewat ikon penjepit kertas di sebuah tagihan, lalu cari di folder tujuannya.
5. Minta seseorang yang tidak bisa membuka tagihan itu mencarinya di Dokumen. Berkasnya harus tidak terlihat.
6. Untuk berkas yang belum ada, gunakan **Minta File** dan pilih orang yang harus mengunggahnya.

> **Estafet ke Keuangan dan SDM:** kirim daftar siapa saja yang bisa membuka folder mereka, dan minta konfirmasi tertulis. Mereka yang menentukan orangnya, bukan IT.

## 5. Aturan & Guardrail di Balik Layar

- **Salinan lampiran mengikuti izin data asalnya.** Orang yang tidak bisa membuka slip gaji juga tidak bisa membuka salinannya, apa pun izin foldernya. Pengecualiannya hanya orang di daftar **Izin** dan Administrator Dokumen.
- **Berkas yang diunggah langsung ke folder** mengikuti izin foldernya. Karena itu batasi foldernya sebelum dipakai.
- **Akses folder hanya bisa diubah** oleh pemiliknya, editor di daftar **Izin**, atau Administrator Dokumen.
- **Subfolder mengikuti folder induknya**, kecuali diatur sendiri. Subfolder karyawan dan jurnal dibuat otomatis.
- **Hanya lampiran baru yang disalin.** Berkas yang diunggah sebelum aturannya ada tidak ikut.
- **Menghapus lampiran di transaksinya** memindahkan salinannya ke **Sampah**.
- **Satu jenis data hanya punya satu aturan.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Lampirannya tidak muncul di folder | Dikirim lewat **Kirim pesan** atau **Log catatan** | Unggah lewat ikon penjepit kertas di transaksinya |
| Berkas lama tidak ada | Diunggah sebelum aturannya dibuat | Unggah manual ke foldernya lewat **Dokumen ▸ Unggah** |
| Seseorang tidak melihat berkas yang ia butuhkan | Ia tidak boleh membuka data asalnya, atau perannya tidak termasuk di **Hanya untuk Peran** | Perbaiki perannya, atau tambahkan namanya di **Izin** |
| Orang yang tidak berhak masih bisa membuka | Berkasnya diunggah langsung ke folder yang belum dibatasi, atau namanya ada di **Izin** | Isi **Hanya untuk Peran** di foldernya, periksa **Izin**, lalu coba lagi dengan akun orang itu |
| Izin sementara lupa dicabut | Auditor hanya perlu seminggu | Isi **Kedaluwarsa** saat menambahkan izinnya |

## 7. Checklist Selesai dengan Benar

- [ ] Folder SDM, Keuangan, dan Legal sudah dicoba dengan akun yang tidak berhak.
- [ ] Satu lampiran percobaan masuk ke folder yang benar.
- [ ] Tim tahu lampiran harus diunggah lewat ikon penjepit kertas.
- [ ] Pemilik folder sudah menyetujui daftar orangnya.
