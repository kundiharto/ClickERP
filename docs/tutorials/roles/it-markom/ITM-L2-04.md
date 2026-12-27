---
id: ITM-L2-04
title: "Menyambungkan aplikasi AI luar dengan data yang dibatasi"
summary: "Karyawan ingin memakai aplikasi AI sendiri. Nyalakan sambungannya, batasi bidang datanya, dan cabut dalam satu klik."
primary_role: it-markom
related_roles: [manajer-direksi]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [clickerp_mcp]
menu_paths:
  - "AI ▸ Pengaturan Sambungan"
  - "AI ▸ Aplikasi Tersambung"
  - "AI ▸ Aplikasi Terdaftar"
deep_links:
  - label: "Buka Pengaturan Sambungan"
    url: "/odoo/action-clickerp_mcp.action_mcp_settings"
    required_permissions: [base.group_system]
  - label: "Buka Aplikasi Tersambung"
    url: "/odoo/action-clickerp_mcp.action_connection"
    required_permissions: [base.group_system, clickerp_mcp.group_mcp_user]
  - label: "Buka Aplikasi Terdaftar"
    url: "/odoo/action-clickerp_mcp.action_client"
    required_permissions: [base.group_system]
tags: [ai, sambungan, kunci, batas data, cabut akses, keamanan]
required_permissions: [base.group_system]
visibility: admin_only
status: verified
sandbox_anchor: "AI ▸ Pengaturan Sambungan. Sambungannya masih mati. Baca pilihannya tanpa menyalakannya."
last_verified_at: "2026-12-27"
friction_level: smooth
current_step_count: 7
automation_potential: partial
friction_refs: []
key_buttons: ["Sambungkan Aplikasi", "Jeda", "Lanjutkan", "Cabut Akses", "Riwayat"]
evidence_files:
  - addons/clickerp_mcp/models/connection.py
  - addons/clickerp_mcp/models/scope.py
  - addons/clickerp_mcp/models/res_config_settings.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Administrator (tim IT) |
| **Dibantu oleh** | Direktur (menyetujui kebijakannya) dan karyawan yang menyambungkan aplikasinya |
| **Dipakai saat** | Karyawan ingin bertanya tentang data ClickERP lewat aplikasi AI miliknya |
| **Yang harus sudah ada** | Alamat ClickERP berawalan `https://`, dan persetujuan tentang data apa yang boleh keluar |
| **Hasil akhir** | Aplikasinya hanya membaca bidang yang dipilih, dan bisa dicabut kapan saja |

## 2. Skenario Lapangan

Seorang sales mengunduh daftar pelanggan ke Excel, lalu mengunggahnya ke aplikasi AI supaya bisa bertanya. Berkas itu kini berada di luar perusahaan dan tidak bisa ditarik.

Sambungan resmi lebih aman. Aplikasinya membaca data seperlunya, dengan hak akses orang itu, dan setiap permintaannya tercatat.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **AI ▸ Pengaturan Sambungan**. Perhatikan bahwa sambungannya mati.
2. Baca batas per menit dan per hari, serta pilihan di bagian **Tingkat lanjut**.
3. Buka **AI ▸ Aplikasi Tersambung**. Daftarnya kosong. Tutup tanpa menyimpan apa pun.

## 4. Langkah Penyelesaian & Titik Estafet

1. Sepakati dulu dengan Direktur bidang data mana yang boleh dibaca aplikasi luar.
2. Buka **Pengaturan Sambungan**, isi **Alamat ClickERP**, centang **Nyalakan sambungan aplikasi AI**, lalu klik **Simpan**.
3. Beri hak **Pengguna Sambungan AI** hanya kepada orang yang memerlukannya, lewat formulir akunnya.
4. Minta orang itu membuka **Aplikasi Tersambung** dan mengklik **Sambungkan Aplikasi**.
5. Ia memilih **Bidang yang boleh dibaca** sesedikit mungkin dan mengisi **Berlaku (hari)**, lalu mengklik **Buat Sambungan**.
6. Ia menyalin pengaturannya saat itu juga, karena kuncinya hanya tampil sekali, lalu mengklik **Sudah Saya Salin**.
7. Setelah seminggu, buka **Riwayat** di sambungan itu dan periksa apa saja yang ditanyakan.

> **Estafet ke karyawan:** jelaskan bahwa jawaban aplikasi AI harus dicocokkan dengan ClickERP sebelum dikirim ke pelanggan, dan kuncinya tidak boleh dibagikan.

> **Estafet ke Direktur:** laporkan siapa yang tersambung, bidang apa yang dibuka, dan kapan berakhirnya.

## 5. Aturan & Guardrail di Balik Layar

- **Aplikasi AI memakai hak pemiliknya, tidak lebih.** Data yang tidak bisa dibuka orang itu juga tidak bisa dibaca aplikasinya.
- **Bidang yang tidak dipilih tetap tertutup**, walau pemiliknya berhak. Cakupannya tidak bisa diperluas setelah tersambung.
- **Usulan bukan perubahan.** Bila diizinkan mengusulkan, datanya baru berubah setelah orangnya menyetujui di ClickERP.
- **Alamatnya wajib `https://`**, kecuali untuk komputer yang sama.
- **Sambungan yang berkali-kali ditolak dijeda sendiri**, dan pemiliknya diberi tahu.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pesan sambungan belum dinyalakan | Pengaturannya masih mati | Nyalakan di **Pengaturan Sambungan** |
| Pesan belum mendapat izin | Akunnya belum punya hak **Pengguna Sambungan AI** | Tambahkan haknya di akun itu |
| Alamatnya ditolak | Masih berawalan `http://` | Pasang alamat `https://` dulu |
| Kuncinya hilang | Kunci hanya tampil sekali | Klik **Cabut Akses**, lalu buat sambungan baru |
| Ponsel atau laptopnya hilang | Kuncinya bisa dipakai orang lain | Buka **Aplikasi Tersambung** dan klik **Cabut Akses** saat itu juga |
| Perlu lebih banyak bidang | Cakupannya tetap | Cabut, lalu sambungkan ulang dengan bidang yang baru |
| Karyawannya keluar | Sambungannya masih terdaftar | Ikuti [Mencabut akses karyawan pada hari terakhirnya](/help/ITM-L3-03) |

## 7. Checklist Selesai dengan Benar

- [ ] Hanya orang yang memerlukannya yang punya haknya.
- [ ] Setiap sambungan membuka bidang sesedikit mungkin.
- [ ] Tanggal berakhirnya tercatat.
- [ ] Riwayatnya sudah diperiksa sekali setelah seminggu.
