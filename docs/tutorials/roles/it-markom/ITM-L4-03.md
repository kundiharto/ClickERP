---
id: ITM-L4-03
title: "Lihat halaman web mana yang berujung permintaan"
summary: "Hubungkan kunjungan situs dengan peluang di CRM, supaya terlihat artikel mana yang mendatangkan permintaan."
primary_role: it-markom
related_roles: [manajer-direksi, sales-b2b]
department: "Penjualan & Pemasaran"
level: L4
category: control_strategy
modules: [website, link_tracker, crm, clickerp_website_crm]
menu_paths:
  - "Website ▸ Laporan ▸ Halaman yang Berujung Permintaan"
  - "Website ▸ Laporan ▸ Pengunjung"
  - "Email Marketing ▸ Konfigurasi ▸ Pelacak Link"
  - "CRM ▸ Penjualan ▸ Pipeline Saya"
deep_links:
  - label: "Buka Pengunjung"
    url: "/odoo/visitors"
    required_permissions: [base.group_user_regular]
  - label: "Buka Pelacak Link"
    url: "/odoo/action-link_tracker.link_tracker_action"
    required_permissions: [mass_mailing.group_mass_mailing_user]
  - label: "Buka Pipeline Saya"
    url: "/odoo/crm"
    required_permissions: [clickerp_roles.group_business_view, sales_team.group_sale_manager, sales_team.group_sale_salesman]
tags: [website, pengunjung, sumber, peluang, kata kunci]
required_permissions: [sales_team.group_sale_salesman]
visibility: role_restricted
status: verified
sandbox_anchor: "Situs latihan hampir belum dikunjungi. Kirim satu formulir percobaan sendiri."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: []
evidence_files:
  - addons/clickerp_website_crm/models/website.py
  - addons/clickerp_website_crm/models/crm_lead.py
---

## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| IT & Markom | Menandai tautan, membaca kunjungan, dan membuat rekap bulanan |
| Sales | Menindaklanjuti permintaan dari web dan membuat Inquiry-nya |
| Manajer | Memutuskan artikel apa yang diteruskan |

**Dipakai saat** tim ingin tahu halaman mana yang mendatangkan permintaan. **Hasil akhirnya** daftar halaman dan sumber yang berujung peluang.

> Panduan ini hanya berlaku untuk situs yang dibuat di menu **Website**. Google Search Console tidak tersambung langsung; kata kuncinya masuk lewat berkas yang Anda ekspor.

## 2. Skenario Lapangan

Tim konten menulis dua puluh artikel setahun. Saat rapat, tidak ada yang bisa menunjukkan artikel mana yang menghasilkan penawaran. Akhirnya topik berikutnya dipilih berdasarkan selera.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Website ▸ Laporan ▸ Pengunjung**. Data latihan hampir kosong karena situsnya belum dipakai.
2. Buka situs latihan dari jendela penyamaran, kunjungi dua halaman, lalu segarkan daftar pengunjungnya.
3. Baca kolom halaman terakhir, jumlah halaman yang dikunjungi, dan jumlah lead atau peluangnya.

## 4. Langkah Penyelesaian & Titik Estafet

**Persiapan sekali saja**

- **IT & Markom:** tentukan penerima permintaannya di **Website ▸ Konfigurasi ▸ Pengaturan**, bagian **Permintaan dari Formulir Kontak**. Bila dikosongkan, permintaan masuk ke ketua tim penjualan pertama, atau ke Manajer Penjualan bila tidak ada ketua.
- **IT & Markom:** halaman Hubungi Kami bawaan sudah membuat peluang. Bila halaman itu pernah Anda sunting, lihat rekap halamannya: yang formulirnya masih mengirim email ditandai paling atas. Ganti tindakannya menjadi **Buat Peluang** di penyunting situs.
- **IT & Markom:** kirim satu formulir percobaan, lalu pastikan muncul di CRM.

**Setiap minggu**

1. **IT & Markom:** untuk setiap tautan yang dibagikan, buat tautan pendek di **Email Marketing ▸ Konfigurasi ▸ Pelacak Link**. Isi sumbernya, misalnya nama media sosial atau judul artikel.
2. **Sales:** periksa peluang baru dari web. Penanggung jawabnya sudah terisi. Bila orangnya kurang tepat, ganti hari itu juga.
3. **Sales:** buka peluangnya dan klik **Page views** untuk melihat halaman yang dibaca sebelum mengisi formulir. Pakai itu untuk membuka percakapan.
4. **Sales:** klik **Buat Inquiry** bila alatnya perlu dicek. Pilih kanal **Formulir web**.

> **Estafet ke IT & Markom:** beri tahu permintaan mana yang serius dan mana yang iklan, supaya rekapnya tidak menyesatkan.

**Setiap bulan**

5. **IT & Markom:** buka **Website ▸ Laporan ▸ Halaman yang Berujung Permintaan**. Baca permintaan, penawaran, dan pesanan tiap halaman, lalu tab **Menurut Sumber**.
6. **IT & Markom:** untuk kata kuncinya, ekspor laporan **Performa** dari Google Search Console. Klik **Impor dari Search Console** dan pilih berkasnya.

> **Estafet ke Manajer:** serahkan tiga halaman terbaik dan tiga halaman yang ramai tetapi tidak menghasilkan permintaan.

## 5. Aturan & Guardrail di Balik Layar

- **Setiap permintaan dari formulir punya penanggung jawab,** walau penerimanya belum diatur.
- **Riwayat halaman terhubung ke peluang** saat pengunjung mengisi formulir di peramban yang sama.
- **Sumber ikut tercatat di peluang** bila tautannya diberi penanda sumber. Tanpa penanda, yang tercatat hanya bahwa asalnya dari situs.
- **Pengunjung yang menelepon atau mengirim WhatsApp tidak terhubung** ke halaman yang dibacanya. Tanyakan langsung, lalu catat di Inquiry.
- **Dua kolom permintaan tidak boleh dijumlahkan.** Yang satu menghitung halaman tempat formulirnya dikirim, yang lain halaman yang dibaca sebelumnya.
- **Rekapnya hanya berisi jumlah,** tanpa nama pengunjung. Nilai pesanan hanya tampil untuk yang boleh melihat penjualan.
- **Pengunjung tanpa permintaan dihapus setelah 60 hari,** jadi rentang lama terlihat lebih sepi.
- **Halaman harus dilacak** supaya muncul di riwayat. Pengaturannya ada di halaman itu.
- **Riwayat kunjungan adalah data pribadi.** Pakai untuk melayani, dan jangan membacakannya kepada pelanggan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Formulir terkirim, tetapi tidak ada peluang | Halamannya pernah disunting dan formulirnya masih mengirim email | Ubah tindakannya menjadi **Buat Peluang** |
| Semua permintaan masuk ke satu orang | Penerimanya belum diatur, jadi jatuh ke ketua tim | Isi **Permintaan dari Formulir Kontak** di pengaturan situs |
| Banyak “Halaman tidak diketahui” | Permintaannya masuk sebelum halaman formulir dicatat | Wajar untuk data lama. Yang baru tercatat sendiri |
| Impor Search Console ditolak | Berkasnya bukan ekspor asli, atau lebih dari 2 MB | Unduh lagi lewat **Ekspor**, lalu unggah ZIP-nya tanpa diubah |
| Tombol **Page views** tidak ada | Tidak ada halaman terlacak yang dibaca pengunjung itu | Periksa apakah halamannya dilacak |
| Sumber kosong di hampir semua peluang | Tautannya dibagikan tanpa penanda | Mulai pakai **Pelacak Link** untuk tautan baru |
| Angka kunjungan berbeda dengan Google Analytics | Cara menghitungnya berbeda | Pakai satu alat untuk membandingkan antarbulan |
| Situs utama tidak dibuat di ClickERP | Kunjungannya tidak tercatat di sini | Pakai Google Analytics, dan minta Sales memilih kanal **Formulir web** di Inquiry |

## 7. Checklist Selesai dengan Benar

- [ ] Formulir percobaan masuk ke CRM sebagai peluang.
- [ ] Setiap peluang dari web punya penanggung jawab.
- [ ] Rekap bulanan memuat jumlah peluang per halaman, bukan hanya kunjungan.
- [ ] Kata kunci diambil dari Search Console dan diberi keterangan tanggalnya.
