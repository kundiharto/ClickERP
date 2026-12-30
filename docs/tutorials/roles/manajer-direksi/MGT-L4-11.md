---
id: MGT-L4-11
title: "Sales mana yang masih sanggup menerima prospek baru"
summary: "Baca beban, ketersediaan, dan indeks tiap sales di satu daftar sebelum menyerahkan prospek atau proyek."
primary_role: manajer-direksi
related_roles: [sales-b2b, sales-proyek]
department: "Manajemen"
level: L4
category: control_strategy
modules: [clickerp_sales_allocation, clickerp_sales_marketing_report]
menu_paths:
  - "Laporan Penjualan ▸ Performa dan Beban"
  - "CRM ▸ Konfigurasi ▸ Performa dan Beban Sales"
deep_links:
  - label: "Buka Performa dan Beban"
    url: "/odoo/action-clickerp_sales_allocation.action_capacity"
    required_permissions: [clickerp_sales_marketing_report.group_self]
tags: [beban kerja, kapasitas, indeks, performa, prospek, konversi, cuti]
required_permissions: [clickerp_sales_marketing_report.group_self]
visibility: role_restricted
status: verified
sandbox_anchor: "Laporan Penjualan ▸ Performa dan Beban. Sales yang datanya sedikit tampil tanpa indeks, dan itu wajar."
last_verified_at: "2026-12-29"
friction_level: smooth
current_step_count: 5
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_sales_allocation/models/measures.py
  - addons/clickerp_sales_allocation/models/workload.py
  - addons/clickerp_sales_allocation/models/capacity.py
  - addons/clickerp_sales_allocation/models/shortcuts.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Manajer Penjualan atau ketua tim | Membaca daftar, lalu memutuskan siapa yang menerima |
| Sales | Membaca angkanya sendiri, dan membereskan pekerjaan yang menggantung |

**Dipakai saat** ada prospek besar, proyek baru, atau pelanggan yang perlu PJ. **Hasil akhirnya** pekerjaan jatuh ke orang yang hadir dan masih sanggup.

## 2. Skenario Lapangan

Prospek besar masuk, lalu diserahkan ke sales yang omzetnya paling tinggi. Ia sedang memegang tiga ratus penawaran, dan prospek itu baru dibalas lima hari kemudian.

Rekan di sebelahnya sedang longgar dan konversinya sama baiknya, tetapi tidak ada yang melihatnya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Performa dan Beban**, lalu lihat siapa yang paling longgar di baris teratas.
2. Buka satu orang dan baca **Dari Mana Nilainya**.
3. Buka **Dari Mana Bebannya** dan cocokkan dengan jumlah peluangnya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Performa dan Beban**. Yang tersedia dan paling longgar ada di atas. Yang cuti, belum absen, atau akan keluar ada di bawah dan tidak perlu dipertimbangkan.
2. Lihat **Terpakai (%)** dan **Tingkat Beban**. Pilih yang masih **Normal** atau **Mulai Padat**.
3. Baru bandingkan **Indeks**, beserta **Keyakinan**-nya. Indeks dengan keyakinan **Rendah** belum cukup untuk memutuskan.
4. Serahkan prospeknya dengan mengganti penanggung jawabnya di peluang atau Inquiry. Bila pembagian prospeknya sudah **Dibantu**, cukup klik **Serahkan ke Usulannya** di Inquiry.
5. Ada yang merangkap tugas lain atau masih baru? Buka orangnya, lalu isi **Kapasitas Khusus** di tab **Kapasitas**. Untuk berhenti sementara, isi **Tidak Menerima Prospek Sampai** beserta sebabnya.

> **Estafet ke Sales:** sales yang bebannya **Kritis** melihat peringatan yang sama di layarnya, beserta cara menurunkannya.

## 5. Aturan & Guardrail di Balik Layar

- **Sales hanya melihat angkanya sendiri.** Ketua tim melihat timnya, dan Manajer Penjualan melihat semuanya.
- **Data kosong bukan nilai nol.** Bagian yang belum punya data tidak dihitung, dan alasannya tertulis di baris itu.
- **Konversi dibandingkan dengan prospek sejenis,** jadi sales yang memegang kanal sulit tidak langsung terlihat buruk.
- **Cuti dan prospek alihan diperhitungkan.** Targetnya dikurangi hari cuti, dan prospek yang dioper tetap menjadi hasil orang yang paling lama memegangnya.
- **Penawaran yang sudah lama mati tidak dihitung sebagai beban,** tetapi tampil di **Perlu Ditutup** supaya dibereskan.
- **Indeks ini tidak dipakai untuk gaji, komisi, dan penilaian karyawan,** dan tidak menugaskan prospek dengan sendirinya.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Indeks seseorang kosong | Terlalu banyak bagian tanpa data, biasanya targetnya belum diisi | Buka orangnya, lalu klik **Isi Target** di **Dari Mana Nilainya**. Nilainya ikut dihitung malam itu |
| Respons seseorang tidak dinilai | Balasannya lebih banyak diketik langsung di OmniCRM | Tidak perlu apa-apa. Bobotnya sudah dibagikan ke bagian lain |
| Semua orang terlihat penuh | Kapasitas penuhnya angka tetap yang terlalu kecil | Pilih **Dari beban tim yang biasa** di aturannya |
| Orangnya tidak ada di daftar | Belum menjadi anggota tim penjualan | Tambahkan di **CRM ▸ Konfigurasi ▸ Tim Penjualan** |
| Konversi turun karena banyak salah sambung | Alasan kalahnya belum ditandai | Tandai **Bukan Prospek** di **CRM ▸ Konfigurasi ▸ Alasan Gagal** |

## 7. Checklist Selesai dengan Benar

- [ ] Penerimanya tersedia dan bebannya belum penuh.
- [ ] Keputusannya tidak hanya melihat omzet.
- [ ] Yang merangkap tugas atau masih baru punya kapasitas khusus.
