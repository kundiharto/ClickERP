---
id: SLP-L4-01
title: "Prakiraan nilai proyek dari peluang yang belum diputuskan"
summary: "Isi nilai dan tanggal dari penawaran sekaligus, lalu koreksi tanggal proyek tender supaya prakiraan per bulan bisa dipercaya."
primary_role: sales-proyek
related_roles: [manajer-direksi]
department: "Penjualan & Pemasaran"
level: L4
category: control_strategy
modules: [crm]
menu_paths:
  - "CRM ▸ Laporan ▸ Prakiraan"
  - "CRM ▸ Penjualan ▸ Pipeline Saya"
deep_links:
  - label: "Buka Prakiraan"
    url: "/odoo/action-crm.crm_lead_action_forecast"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_salesman]
  - label: "Buka Pipeline Saya"
    url: "/odoo/crm"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_manager, sales_team.group_sale_salesman]
tags: [proyek, prakiraan, peluang, tender, pipeline]
required_permissions: [sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Peluang terbuka di kolom Tidak Ada pada Prakiraan, yaitu yang belum punya tanggal keputusan."
last_verified_at: "2026-12-31"
friction_level: smooth
current_step_count: 2
automation_potential: none
friction_refs: []
key_buttons: ["Isi dari Penawaran"]
evidence_files:
  - addons/clickerp_pi_inquiry/models/crm_lead.py
  - addons/clickerp_pi_inquiry/wizard/forecast_suggest.py
  - addons/clickerp_pi_inquiry/wizard/forecast_suggest_views.xml
  - addons/clickerp_roles/models/my_work_documents.py
  - docs/tutorials/_audit/ACTUAL_MENU_MAP.md
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales Proyek | Mengisi nilai dan tanggal dari penawaran, lalu mengoreksi tanggal tender |
| Manajer Penjualan | Membaca prakiraan seluruh tim dan menanyakan yang janggal |

**Dipakai saat** rapat penjualan mingguan atau menyusun rencana kas. **Hasil akhirnya** perkiraan nilai proyek per bulan yang tanggalnya masih masuk akal.

## 2. Skenario Lapangan

Lima proyek instansi diperkirakan selesai bulan November. Direksi menyiapkan pembelian barang impor berdasarkan angka itu.

Panitia ternyata mengundurkan tiga pengumuman ke tahun anggaran berikutnya. Sales sudah tahu sejak dua minggu sebelumnya, tetapi tanggalnya tidak pernah diubah.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **CRM ▸ Laporan ▸ Prakiraan**. Peluang yang belum punya tanggal berkumpul di kolom **Tidak Ada**.
2. Klik **Isi dari Penawaran**. Ubah **Penutupan** satu baris ke bulan depan.
3. Klik **Isi Peluang**. Kartu-kartunya pindah ke kolom bulannya masing-masing.

Latihan ini mengubah data peluang. Lakukan di server latihan.

## 4. Langkah Penyelesaian & Titik Estafet

**Sales Proyek**

1. Buka **CRM ▸ Laporan ▸ Prakiraan**, lalu klik **Isi dari Penawaran**. Nilai dan tanggal yang masih kosong sudah diusulkan dari penawaran terakhir setiap peluang.
2. Untuk proyek tender, ganti **Penutupan** dengan tanggal pengumuman pemenang atau tanda tangan kontrak. Usulannya hanya masa berlaku penawaran.
3. Isi tanggal pada baris yang kosong. Penawarannya sudah lewat masa berlaku, jadi tidak ada tanggal yang bisa diusulkan.
4. Klik **Isi Peluang**. Baris yang belum ingin diisi bisa dihapus dulu.
5. Ada **Probabilitas** yang tidak masuk akal? Ganti di peluangnya bila Anda punya alasan yang jelas, misalnya sudah lolos evaluasi teknis.
6. Peluang yang tanggalnya lewat muncul di **Pekerjaan Saya**. Klik **Kerjakan**, lalu perbarui tanggalnya atau tandai kalah.

> **Estafet ke Manajer Penjualan:** sebut proyek yang tanggalnya berpindah bulan dan sebabnya.

**Manajer Penjualan**

7. Buka **Prakiraan** dan hapus saringan **Peluang Saya**. Angka di atas setiap kolom adalah nilai yang sudah dikalikan peluang menangnya.
8. Bila beberapa proyek besar jatuh di bulan yang sama, tanyakan dasar tanggalnya satu per satu sebelum memakainya untuk rencana kas atau pembelian.

## 5. Aturan & Guardrail di Balik Layar

- **Nilai prakiraan = Perkiraan Pendapatan × Probabilitas.** Proyek 500 juta dengan peluang 40% dihitung 200 juta.
- **Probabilitas awal dihitung sistem** dari riwayat peluang serupa. Setelah Anda mengubahnya, angka Anda yang dipakai.
- **Prakiraan dimulai dari bulan berjalan.** Peluang yang tanggalnya di bulan lalu tidak tampil sampai tanggalnya diperbarui.
- **Angka yang diisi orang tidak ditimpa.** Yang diusulkan hanya nilai dan tanggal yang kosong, atau yang dulu diisi dari penawaran lalu penawarannya direvisi.
- **Penawaran yang dipakai** adalah yang terakhir dikirim. Bila belum ada yang dikirim, dipakai draf terakhir. Yang batal tidak dihitung.
- **Peluang yang sudah berhasil tanpa tanggal** tidak tampil di Prakiraan, supaya kolom **Tidak Ada** hanya berisi yang masih terbuka.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kartu tidak menampilkan nilai | **Perkiraan Pendapatan** masih nol | Klik **Isi dari Penawaran** |
| Nilai kosong dengan catatan kurs | Kurs mata uang penawarannya belum diisi | Minta Finance mengisi kursnya, atau ketik nilainya dalam rupiah |
| Proyek hilang dari Prakiraan | Tanggalnya sudah lewat | Buka dari **Pekerjaan Saya**, atau cari di Pipeline dengan saringan **Peluang yang Terlambat** |
| Tanggal pengumuman belum diketahui | Jadwal panitia belum keluar | Isi perkiraan paling lambat yang masuk akal, lalu tulis dasarnya di catatan |
| Dua peluang untuk satu proyek | Permintaannya dicatat dua kali | Gabungkan, supaya nilainya tidak dihitung dua kali. Kedua pencatatnya tetap tertulis di tab **Riwayat PJ** |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada proyek besar di kolom **Tidak Ada**.
- [ ] Tidak ada peluang terbuka dengan tanggal yang sudah lewat.
- [ ] Setiap proyek di bulan ini dan bulan depan punya alasan untuk tanggalnya.
