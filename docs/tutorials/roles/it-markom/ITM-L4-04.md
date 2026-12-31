---
id: ITM-L4-04
title: "Mencadangkan data dan membuktikan cadangannya bisa dipulihkan"
summary: "Cadangan dan uji pemulihannya berjalan sendiri. Tugas Anda memastikan salinan keduanya ada, dan ada orang yang bisa memulihkan."
primary_role: it-markom
related_roles: [manajer-direksi, finance]
department: "Penjualan & Pemasaran"
level: L4
category: control_strategy
modules: [clickerp_backup]
menu_paths:
  - "Pengaturan ▸ Pencadangan"
deep_links:
  - label: "Buka Pencadangan"
    url: "/odoo/pencadangan"
    required_permissions: [base.group_system]
tags: [cadangan, backup, pemulihan, restore, bencana, server rusak]
required_permissions: [base.group_system]
visibility: admin_only
status: verified
sandbox_anchor: null
last_verified_at: "2026-12-31"
friction_level: smooth
current_step_count: 1
automation_potential: full_with_permission
friction_refs: [FRIC-BAK-01]
key_buttons: ["Cadangkan Sekarang", "Uji Pemulihan"]
evidence_files:
  - addons/clickerp_backup/models/backup.py
  - docs/INSTALASI.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Pengelola server |
| **Dibantu oleh** | Pimpinan, yang menentukan berapa jam data yang boleh hilang |
| **Dipakai saat** | Sejak hari pertama dipakai, lalu setiap malam |
| **Yang harus sudah ada** | Tempat penyimpanan kedua di luar komputer server |
| **Hasil akhir** | Data bisa dikembalikan dalam hitungan jam, dan itu sudah pernah dibuktikan |

## 2. Skenario Lapangan

Komputer server rusak di hari Jumat. Cadangannya ada, di folder sebelah, di komputer yang sama.

Data enam bulan harus dimasukkan ulang dari kertas dan ingatan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pengaturan ▸ Pencadangan**. Baca keadaannya, cadangan terakhir, dan sisa ruang disknya.
2. Buka tab **Riwayat**, lalu cari baris **Uji pemulihan** yang terakhir. Cukup dibaca.

## 4. Langkah Penyelesaian & Titik Estafet

**Sehari-hari tidak ada yang perlu dikerjakan.** Bila cadangannya terlambat atau gagal, administrator melihat kartunya di Insights. Klik kartu itu, lalu baca sebabnya.

**Sekali saja, saat memulai:**

- Tanyakan ke pimpinan berapa jam data yang boleh hilang. Untuk kebanyakan perusahaan, satu malam sekali sudah cukup.
- Atur jam dan berapa cadangan yang disimpan di **Pengaturan ▸ Pencadangan**, lalu klik **Cadangkan Sekarang**.
- Pasang **tempat kedua** di luar komputer server. Caranya ada di petunjuk pemasangan, bagian **Mencadangkan dan memulihkan**.
- **Sandikan tempat kedua itu.** Kunci pembukanya Anda simpan di dua tempat di luar server, lalu buktikan sekali bahwa kuncinya bisa membuka. Langkahnya di bagian **Menyandikan tempat kedua**.
- Simpan salinan kunci sandi di berkas `.env` terpisah dari cadangannya.

**Sebelum pekerjaan besar,** misalnya impor ribuan data atau pembaruan aplikasi, klik **Cadangkan Sekarang** dan tunggu hasilnya.

> **Estafet ke orang kedua:** minta satu rekan memulihkan cadangan ke database percobaan dengan mengikuti petunjuknya, tanpa dibantu. Catat berapa lama.

> **Estafet ke pimpinan:** laporkan tiap bulan: cadangan terakhir, uji pemulihan terakhir, dan keadaan tempat kedua. Ketiganya ada di satu layar.

## 5. Aturan & Guardrail di Balik Layar

- **Cadangan baru dicatat berhasil setelah dibaca ulang seluruhnya.** Yang setengah jadi tidak pernah masuk daftar.
- **Uji pemulihan tidak menyentuh data yang dipakai.** Cadangannya dibuka di database percobaan, jumlah isinya dicocokkan, lalu percobaannya dibuang.
- **Lampiran disimpan sekali saja,** jadi cadangan harian tidak menggandakan foto dan PDF yang sama.
- **Yang lama dihapus sendiri** menurut jumlah harian, mingguan, dan bulanan. Semua yang dua hari terakhir selalu disimpan. Cadangan yang Anda buat sendiri di folder yang sama tidak disentuh.
- **Disk luar yang tercabut dilaporkan,** bukan diam-diam ditulis ke komputer yang sama.
- **Cadangan di komputer server tidak bersandi.** Simpan di disk yang bersandi, karena isinya termasuk gaji.
- **Tempat kedua bersandi setelah kuncinya dipasang.** Server hanya bisa mengunci. Bila kunci pembukanya hilang, tidak ada yang bisa membuka salinan di sana.
- **Kunci yang salah menghentikan penyalinan,** bukan menyalin tanpa sandi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Keadaannya **Layanan tidak berjalan** | Layanannya belum dinyalakan, atau Docker baru dipasang ulang | Jalankan `docker-compose up -d cadangan` di komputer server |
| Gagal karena ruang disk | Disknya hampir penuh | Kosongkan disknya, atau kurangi jumlah yang disimpan. Pencadangan dicoba lagi sejam kemudian |
| Tempat kedua **Tidak tersambung** | Disk luarnya tercabut, atau tandanya belum dibuat | Sambungkan, lalu klik **Cadangkan Sekarang** |
| Tempat kedua **Kunci sandinya salah** | `BACKUP_SEAL_KEY` di `.env` salah tulis atau terhapus | Betulkan dari catatan Anda, lalu jalankan ulang layanannya |
| Tempat kedua **Salinan lama belum bersandi** | Ada salinan dari sebelum kuncinya dipasang | Uji dulu salinan yang bersandi, lalu hapus yang lama di sana |
| Ada **Lampiran Rusak** | Berkasnya rusak di disk server | Cari di cadangan lama, dan periksa kesehatan disknya |
| Data terhapus tidak sengaja, tetapi servernya baik | Hanya satu dokumen | Pulihkan ke database percobaan, lalu salin yang hilang saja |
| Aplikasinya tidak bisa dibuka | Server bermasalah | Cadangan tetap bisa dibuat dan diuji dari komputer server. Lihat bagian **Tanpa aplikasi** di petunjuk pemasangan |

## 7. Checklist Selesai dengan Benar

- [ ] Keadaannya **Berjalan baik**.
- [ ] Tempat kedua **Tersimpan dan bersandi**, dan letaknya bukan di komputer server.
- [ ] Kunci pembukanya ada di dua tempat di luar server, dan sudah pernah dicoba.
- [ ] Ada dua orang yang pernah memulihkannya sendiri.
