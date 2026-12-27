---
id: QCK-L3-03
title: "Buat laporan hasil kalibrasi per nomor seri untuk pelanggan"
summary: "Buka surat jalannya, isi hasil ukur setiap alat, lalu terbitkan laporan bernomor yang isinya terkunci."
primary_role: teknisi-qc
related_roles: [admin-sales-cs, sales-b2b]
department: "Teknik & Layanan"
level: L3
category: edge_case
modules: [clickerp_customer_calibration, stock, clickerp_helpdesk, clickerp_quality]
menu_paths:
  - "Helpdesk ▸ Kalibrasi ▸ Hasil Kalibrasi"
  - "Helpdesk ▸ Kalibrasi ▸ Alat Pelanggan"
  - "Mutu ▸ Kontrol ▸ Hasil Kalibrasi"
  - "Mutu ▸ Kontrol ▸ Alat Standar"
deep_links:
  - label: "Teknisi: Hasil Kalibrasi"
    url: "/odoo/action-clickerp_customer_calibration.action_result"
    required_permissions: [clickerp_helpdesk.group_helpdesk_user, clickerp_roles.group_business_view]
  - label: "Penerbit: Hasil Kalibrasi"
    url: "/odoo/action-clickerp_customer_calibration.action_result"
    required_permissions: [clickerp_quality.group_quality_user]
  - label: "Buka Alat Pelanggan"
    url: "/odoo/action-clickerp_customer_calibration.action_unit"
    required_permissions: [clickerp_helpdesk.group_helpdesk_user, clickerp_roles.group_business_view]
tags: [kalibrasi, laporan, nomor seri, ketidakpastian, titik ukur, koreksi]
required_permissions: [clickerp_helpdesk.group_helpdesk_user, clickerp_quality.group_quality_user, sales_team.group_sale_salesman, clickerp_roles.group_business_view]
visibility: role_restricted
status: verified
sandbox_anchor: "Buka satu alat di Alat Pelanggan, lalu klik Isi Hasil Kalibrasi. Alat standarnya dijadwalkan lebih dulu di Mutu ▸ Kontrol ▸ Alat Standar."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Isi Hasil Kalibrasi", "Ajukan", "Terbitkan", "Cetak Laporan", "Kembalikan ke Teknisi", "Tarik Kembali", "Buat Pengganti"]
evidence_files:
  - addons/clickerp_customer_calibration/models/result.py
  - addons/clickerp_customer_calibration/models/template.py
  - addons/clickerp_customer_calibration/report/report.xml
  - addons/clickerp_customer_calibration/views/result_views.xml
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Teknisi atau Agen Layanan | Mengisi hasil ukur, lalu mengajukannya |
| Manajer Mutu atau Manajer Layanan | Memeriksa angkanya dan menerbitkannya |
| Sales | Mengirim laporannya ke pelanggan |

**Dipakai saat** pelanggan meminta hasil kalibrasi untuk setiap unit. **Hasil akhirnya** satu laporan bernomor untuk satu nomor seri, dan isinya tidak bisa diubah lagi.

> Laporannya menyebut bahwa dokumen itu bukan sertifikat laboratorium terakreditasi, selama nomor akreditasi perusahaan belum diisi. Bila auditor pelanggan mensyaratkan sertifikat terakreditasi, kirim alatnya ke laboratorium, lalu klik **Catat Sertifikat** di **Alat Pelanggan**.

## 2. Skenario Lapangan

Pelanggan membeli enam termometer dan akan diaudit minggu depan. Auditor meminta nomor seri, titik ukur, koreksi, dan ketidakpastian setiap unit. Yang tersedia hanya satu lembar kerja berisi enam alat, tanpa nama pemeriksanya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Helpdesk ▸ Kalibrasi ▸ Alat Pelanggan**, pilih satu alat, lalu klik **Isi Hasil Kalibrasi**.
2. Isi nomor seri karangan, satu alat standar, dan dua titik ukur. Perhatikan **Koreksi** terisi sendiri.
3. Kosongkan satu **Pembacaan Alat**, lalu klik **Ajukan**. Baca pesannya.

## 4. Langkah Penyelesaian & Titik Estafet

**Persiapan sekali per jenis alat, oleh Manajer Mutu atau Manajer Layanan**

- Buka **Templat Titik Ukur** di menu Konfigurasi Mutu atau Helpdesk. Isi titik ukur dan batasnya, lalu pilih kategorinya. Tanpa templat, titik ukurnya mengikuti hasil terakhir untuk produk yang sama.

**Setiap ada permintaan**

1. **Teknisi:** buka surat jalannya atau **Alat Pelanggan**, lalu klik **Isi Hasil Kalibrasi**. Enam alat menjadi enam lembar, dengan nomor seri yang sudah dikenal terisi sendiri.
2. **Teknisi:** pilih **Alat Standar** dan isi **Kondisi Ruang**. Untuk banyak lembar, centang semuanya di daftar, lalu ubah sekaligus.
3. **Teknisi:** ketik **Pembacaan Alat** di setiap titik ukur, juga **Ketidakpastian** bila diminta. Koreksinya dihitung sendiri.
4. **Teknisi:** klik **Ajukan**.

> **Estafet ke Manajer Mutu:** hasilnya muncul di **Pekerjaan Saya** milik penerbit.

5. **Manajer Mutu:** cocokkan nomor seri dan angkanya, lalu klik **Terbitkan**. Bila ada yang salah, isi **Yang Perlu Diperbaiki** dan klik **Kembalikan ke Teknisi**.
6. **Sales:** buka hasilnya dari **Riwayat Kalibrasi** di alat pelanggannya, klik **Cetak Laporan**, lalu kirim. Beberapa hasil bisa dicetak sekaligus dari daftarnya.

## 5. Aturan & Guardrail di Balik Layar

- **Yang mengukur tidak bisa menerbitkan hasilnya sendiri,** kecuali diizinkan di pengaturan **Kalibrasi Ulang**.
- **Alat standar yang masa berlakunya tidak mencakup tanggal pengukuran ditolak.** Lihat [panduan jadwal alat standar](/help/QCK-L4-01).
- **Hasil yang sudah terbit terkunci.** Bila salah, klik **Buat Pengganti**. Yang lama tetap tersimpan dan disebut di laporan barunya.
- **Koreksi adalah pembacaan standar dikurangi pembacaan alat.** Ketidakpastian tetap berasal dari perhitungan teknisi.
- **Angka nol harus dicentang.** Kolom **Diukur** membedakan hasil nol dari yang belum diukur.
- **Nomor laporannya berurutan per tahun,** dan baru keluar saat diterbitkan.
- **Jatuh tempo alatnya bergeser saat hasilnya terbit,** dan pesanan jasanya mendapat catatan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tombol **Isi Hasil Kalibrasi** tidak ada di surat jalan | Barangnya belum punya jarak kalibrasi, atau stoknya belum siap | Minta Manajer Penjualan mengatur kategorinya |
| Pengajuan ditolak | Ada yang belum lengkap | Isi yang disebut di pesannya. Jangan mengisi nol untuk melewatinya |
| Angkanya salah ketik setelah diajukan | Lembarnya sedang diperiksa | Klik **Tarik Kembali**, perbaiki, lalu ajukan lagi |
| Angkanya salah setelah terbit | Isinya terkunci | Klik **Buat Pengganti** |
| Hasilnya di luar batas | Alatnya perlu disetel atau diperbaiki | Tetap terbitkan apa adanya, lalu tawarkan perbaikannya |
| Pelanggan menolak laporannya | Yang diminta sertifikat terakreditasi | Kirim ke laboratorium, lalu klik **Catat Sertifikat** |

## 7. Checklist Selesai dengan Benar

- [ ] Jumlah laporan sama dengan jumlah nomor seri yang dikirim.
- [ ] Nomor seri di laporan cocok dengan label alatnya.
- [ ] Hasilnya diterbitkan orang kedua.
- [ ] Pelanggan tahu bila dokumennya bukan sertifikat terakreditasi.
