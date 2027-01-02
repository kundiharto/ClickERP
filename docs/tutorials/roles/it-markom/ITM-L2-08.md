---
id: ITM-L2-08
title: "Mengubah halaman situs perusahaan tanpa merusaknya"
summary: "Ganti alamat, jam buka, atau foto sendiri, periksa di HP, lalu simpan."
primary_role: it-markom
related_roles: [sales-b2b, manajer-direksi]
department: "Penjualan & Pemasaran"
level: L2
category: variation
modules: [website]
menu_paths:
  - "Website ▸ Situs ▸ Beranda"
  - "Website ▸ Situs ▸ Konten ▸ Halaman"
deep_links:
  - label: "Buka Situs"
    url: "/odoo/website"
    required_permissions: [base.group_user_regular]
  - label: "Buka daftar halaman"
    url: "/odoo/website-pages"
    required_permissions: [base.group_user_regular]
tags: [situs, website, halaman web, beranda, kontak kami, seo]
required_permissions: [base.group_system]
visibility: admin_only
status: verified
sandbox_anchor: "Halaman Beranda dan Hubungi Kami."
last_verified_at: "2027-01-02"
friction_level: smooth
current_step_count: 7
automation_potential: none
friction_refs: []
key_buttons: ["Edit"]
evidence_files:
  - docs/modul/penjualan-layanan.md
---

## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Administrator atau editor situs |
| **Dibantu oleh** | Penjualan, yang memeriksa isinya |
| **Dipakai saat** | Ada informasi yang berubah, atau halaman baru dibutuhkan |
| **Yang harus sudah ada** | Teks yang sudah disetujui, dan foto milik sendiri |
| **Hasil akhir** | Halamannya benar di komputer dan di HP |

## 2. Skenario Lapangan

Kantor pindah tiga bulan lalu. Alamat di situs masih yang lama.

Dua pelanggan datang ke gedung kosong. Pengubahannya menunggu pembuat situs yang sulit dihubungi.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Situs**, lalu klik **Edit**. Klik satu tulisan dan lihat pilihan yang muncul di samping.
2. Klik **Buang** untuk keluar tanpa menyimpan. **Simpan** langsung mengubah situs yang dilihat orang.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Situs**, lalu buka halaman yang akan diubah.
2. Klik **Edit** di kanan atas. Klik tulisannya, lalu ketik penggantinya. Untuk foto, klik fotonya lalu ganti.
3. Untuk bagian baru, seret bloknya dari panel samping. Pakai yang sudah ada gayanya, jangan mengatur warna dan huruf sendiri.
4. Klik ikon HP di atas untuk melihat tampilan di HP. Sebagian besar pengunjung membukanya dari sana.
5. Klik **Simpan**.
6. **Halaman baru:** klik **Baru**, pilih jenisnya, lalu isi. Biarkan **belum terpublikasi** sampai isinya diperiksa.

> **Estafet ke Penjualan:** kirim alamat halamannya. Minta mereka memeriksa nomor telepon, harga, dan klaim produknya.

7. Buka lagi dari HP dengan internet lain. Isi formulir **Hubungi Kami** sekali, lalu pastikan permintaannya masuk.

## 5. Aturan & Guardrail di Balik Layar

- **Simpan langsung tampil ke semua orang.** Tidak ada persetujuan di tengahnya.
- **Formulir Hubungi Kami menjadi peluang di CRM.** Jangan menghapusnya saat mengubah halaman.
- **Halaman produk dikerjakan lewat alur konten,** bukan di sini. Lihat [artikel produk](/help/ITM-L2-02).
- **Foto dari internet umumnya berhak cipta.** Pakai foto sendiri atau dari pemasok yang mengizinkan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tampilannya berantakan setelah diubah | Bloknya tidak cocok | Klik **Buang** bila belum disimpan. Bila sudah, hapus blok itu lalu ulangi |
| Tombol **Edit** tidak ada | Akunnya bukan editor situs | Minta administrator menambahkan haknya |
| Halaman lama masih muncul di pencarian | Mesin pencari butuh waktu | Tunggu beberapa minggu, dan jangan mengganti alamat halamannya |
| Halamannya harus dihapus | Sudah pernah dibagikan | Matikan publikasinya, lalu arahkan alamat lamanya ke halaman pengganti |

## 7. Checklist Selesai dengan Benar

- [ ] Halamannya sudah dilihat dari HP.
- [ ] Formulir Hubungi Kami masih berfungsi.
- [ ] Tidak ada halaman setengah jadi yang terpublikasi.
