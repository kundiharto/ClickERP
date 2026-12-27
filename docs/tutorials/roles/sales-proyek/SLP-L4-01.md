---
id: SLP-L4-01
title: "Prakiraan nilai proyek dari peluang yang belum diputuskan"
summary: "Isi nilai, peluang menang, dan tanggal keputusan setiap proyek supaya prakiraan per bulan bisa dipercaya."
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
last_verified_at: "2026-12-27"
friction_level: high_friction
current_step_count: 7
automation_potential: partial
friction_refs: [FRIC-CRM-02]
key_buttons: []
evidence_files:
  - addons/clickerp_pi_inquiry/models/crm_lead.py
  - docs/tutorials/_audit/ACTUAL_MENU_MAP.md
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Sales Proyek | Mengisi nilai, peluang menang, dan tanggal keputusan |
| Manajer Penjualan | Membaca prakiraan seluruh tim dan menanyakan yang janggal |

**Dipakai saat** rapat penjualan mingguan atau menyusun rencana kas. **Hasil akhirnya** perkiraan nilai proyek per bulan yang tanggalnya masih masuk akal.

## 2. Skenario Lapangan

Lima proyek instansi diperkirakan selesai bulan November. Direksi menyiapkan pembelian barang impor berdasarkan angka itu.

Panitia ternyata mengundurkan tiga pengumuman ke tahun anggaran berikutnya. Sales sudah tahu sejak dua minggu sebelumnya, tetapi tanggalnya tidak pernah diubah.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **CRM ▸ Laporan ▸ Prakiraan**. Peluang yang belum punya tanggal berkumpul di kolom **Tidak Ada**.
2. Buka satu, isi **Perkiraan Penutupan** bulan depan, lalu simpan.
3. Kembali ke **Prakiraan**. Kartunya sudah pindah ke kolom bulan itu.

Latihan ini mengubah data peluang. Lakukan di server latihan.

## 4. Langkah Penyelesaian & Titik Estafet

**Sales Proyek**

1. Buka **CRM ▸ Laporan ▸ Prakiraan**. Mulai dari kolom **Tidak Ada**, karena peluang di sana belum masuk ke bulan mana pun.
2. Buka peluangnya, lalu isi **Perkiraan Pendapatan** dengan nilai penawaran terakhir sebelum pajak.
3. Periksa **Probabilitas**. Ganti bila Anda punya alasan yang jelas, misalnya sudah lolos evaluasi teknis.
4. Isi **Perkiraan Penutupan** dengan tanggal pengumuman pemenang atau tanda tangan kontrak, bukan tanggal penawaran.
5. Buka **CRM ▸ Penjualan ▸ Pipeline Saya** dengan saringan **Peluang yang Terlambat**. Perbarui tanggalnya, atau tandai kalah bila sudah diputuskan.

> **Estafet ke Manajer Penjualan:** sebut proyek yang tanggalnya berpindah bulan dan sebabnya.

**Manajer Penjualan**

6. Buka **Prakiraan** dan hapus saringan **Peluang Saya**. Angka di atas setiap kolom adalah nilai yang sudah dikalikan peluang menangnya.
7. Bila beberapa proyek besar jatuh di bulan yang sama, tanyakan dasar tanggalnya satu per satu sebelum memakainya untuk rencana kas atau pembelian.

## 5. Aturan & Guardrail di Balik Layar

- **Nilai prakiraan = Perkiraan Pendapatan × Probabilitas.** Proyek 500 juta dengan peluang 40% dihitung 200 juta.
- **Probabilitas awal dihitung sistem** dari riwayat peluang serupa. Setelah Anda mengubahnya, angka Anda yang dipakai.
- **Prakiraan dimulai dari bulan berjalan.** Peluang yang tanggalnya di bulan lalu tidak tampil sampai tanggalnya diperbarui.
- **Isi penawaran tidak mengubah peluangnya.** Setelah merevisi penawaran, perbarui juga nilai di peluangnya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Kartu tidak menampilkan nilai | **Perkiraan Pendapatan** masih nol | Isi dari penawaran terakhirnya |
| Proyek hilang dari Prakiraan | Tanggalnya sudah lewat | Cari di Pipeline dengan saringan **Peluang yang Terlambat** |
| Tanggal pengumuman belum diketahui | Jadwal panitia belum keluar | Isi perkiraan paling lambat yang masuk akal, lalu tulis dasarnya di catatan |
| Dua peluang untuk satu proyek | Permintaannya dicatat dua kali | Gabungkan, supaya nilainya tidak dihitung dua kali |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada proyek besar di kolom **Tidak Ada**.
- [ ] Tidak ada peluang terbuka dengan tanggal yang sudah lewat.
- [ ] Setiap proyek di bulan ini dan bulan depan punya alasan untuk tanggalnya.
