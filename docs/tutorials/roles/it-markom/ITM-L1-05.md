---
id: ITM-L1-05
title: "Menyimpan SOP supaya orang baru tidak bertanya hal yang sama"
summary: "Tulis sekali di Knowledge, tentukan siapa yang boleh mengubah, dan tinjau secara berkala."
primary_role: it-markom
related_roles: [sales-b2b, admin-sales-cs, finance, purchasing, gudang, teknisi-qc, produksi, hr-ga, manajer-direksi]
department: "Penjualan & Pemasaran"
level: L1
category: daily_ops
modules: [clickerp_knowledge]
menu_paths:
  - "Knowledge ▸ Artikel"
  - "Knowledge ▸ Templat"
deep_links:
  - label: "Buka Knowledge"
    url: "/odoo/action-clickerp_knowledge.action_article"
    required_permissions: [base.group_user]
  - label: "Buka Templat"
    url: "/odoo/action-clickerp_knowledge.action_template"
    required_permissions: [base.group_user]
tags: [sop, prosedur, dokumentasi, knowledge, petunjuk kerja, serah terima]
required_permissions: [base.group_user]
visibility: all_internal
status: verified
sandbox_anchor: "Artikel Prosedur Kerja Perusahaan."
last_verified_at: "2026-12-28"
friction_level: smooth
current_step_count: 6
automation_potential: partial
friction_refs: []
key_buttons: ["Gunakan Templat", "Artikel Anak Baru", "Simpan Versi"]
evidence_files:
  - addons/clickerp_knowledge/models/article.py
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Orang yang paling sering mengerjakannya |
| **Dibantu oleh** | Atasannya, yang menyetujui isinya |
| **Dipakai saat** | Pertanyaan yang sama muncul tiga kali, atau ada yang akan pindah tugas |
| **Yang harus sudah ada** | Cara kerja yang sudah disepakati |
| **Hasil akhir** | Orang lain bisa mengerjakannya hanya dengan membaca |

## 2. Skenario Lapangan

Cara mengemas alat laboratorium untuk dikirim ke luar pulau hanya diketahui satu orang di gudang.

Saat ia cuti, satu alat dikirim tanpa pelindung, dan tiba dalam keadaan retak.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Knowledge**, lalu baca salah satu artikel di bawah **Prosedur Kerja Perusahaan**.
2. Buka **Templat** dan lihat templat **Prosedur Operasional Standar (SOP)**. Cukup dibaca.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Knowledge**, lalu cari dulu. Mungkin sudah ada dan hanya perlu diperbarui.
2. Buka **Templat**, pilih **Prosedur Operasional Standar (SOP)**, lalu klik **Gunakan Templat**.
3. Tulis langkahnya satu per satu, dengan nama tombol yang persis. Sertakan foto untuk hal yang sulit dijelaskan.
4. Tulis juga **mengapa** langkah penting itu ada, dan apa yang dilakukan bila gagal.
5. Minta satu orang yang belum pernah mengerjakannya untuk mencoba hanya dengan membaca. Betulkan bagian yang membuatnya berhenti.

> **Estafet ke atasan:** kirim artikelnya untuk disetujui, lalu bagikan alamatnya di channel tim.

6. Klik **Simpan Versi** setiap ada perubahan penting. Tinjau setahun sekali.

## 5. Aturan & Guardrail di Balik Layar

- **SOP dari templat hanya bisa diubah pemiliknya.** Orang lain langsung **Bisa Membaca**. Tambahkan rekan yang boleh mengubah sebagai anggota.
- **Artikel biasa mengikuti bawaan perusahaan,** yang awalnya masih bisa diubah semua orang. Administrator menggantinya di **Knowledge ▸ Pengaturan**.
- **SOP yang sudah ada sebelumnya tidak berubah sendiri.** Pemiliknya mengganti **Akses Umum** menjadi **Bisa Membaca**.
- **Versi lama bisa dilihat dan dikembalikan,** selama pernah disimpan.
- **Jangan menaruh kata sandi, gaji, atau data pelanggan** di artikel.
- **Cara memakai aplikasi sudah ada di Pusat Panduan.** Knowledge untuk kebiasaan khusus perusahaan Anda.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Isinya diubah orang lain | Artikelnya lama atau bukan dari templat SOP, jadi aksesnya masih terbuka | Kembalikan versinya, lalu ubah **Akses Umum** menjadi **Bisa Membaca** |
| Tidak ada yang membacanya | Terlalu panjang atau sulit ditemukan | Jadikan satu halaman, dan tautkan dari tempat kerjanya |
| Dua artikel isinya bertentangan | Ditulis dua bagian | Pilih satu pemilik, lalu arsipkan yang lain |
| Terhapus | Masuk ke Sampah | Buka **Sampah**, lalu pulihkan sebelum dihapus permanen |

## 7. Checklist Selesai dengan Benar

- [ ] Orang lain sudah berhasil mengerjakannya hanya dengan membaca.
- [ ] Akses umumnya **Bisa Membaca**.
- [ ] Artikelnya punya pemilik yang jelas.
