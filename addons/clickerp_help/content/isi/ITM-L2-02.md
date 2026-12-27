## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Tim IT, Digital & Markom |
| **Dibantu oleh** | Teknisi QC (memastikan isinya benar) dan Sales (memakai tautannya) |
| **Dipakai saat** | Artikel sudah disetujui dan siap tayang di website |
| **Yang harus sudah ada** | Versi artikel yang disetujui, dan akun untuk masuk ke website |
| **Hasil akhir** | Halamannya tayang, dan alamatnya tercatat di ClickERP |

## 2. Skenario Lapangan

Artikel "Cara merawat tachometer" sudah disetujui sejak Selasa. Hari Jumat, Sales bertanya mana tautannya.

Ternyata artikelnya sudah tayang di website, tetapi tidak ada yang mencatatnya. Sistem mengira artikel itu belum terbit, jadi tidak ada yang tahu saat halamannya rusak dua bulan kemudian.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kehadiran Digital ▸ Publikasi** dan cari satu yang berstatus **Terjadwal**.
2. Buka kontennya. Bandingkan judul, isi, dan data SEO di versinya.
3. Buka satu publikasi yang sudah terbit dan baca **URL** serta hasil pemeriksaan tautannya. Jangan mencatat terbit saat berlatih.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka kontennya dan pastikan **Website Tujuan** terisi, lalu klik **Jadwalkan**.
2. Buka versi yang disetujui, lalu salin **Judul Terbit** dan **Isi** ke website.
3. Salin juga **Judul SEO**, **Deskripsi SEO**, dan **Slug**. Jangan mengubah kalimatnya di website.
4. Tayangkan halamannya, lalu buka alamatnya di jendela penyamaran untuk memastikan pengunjung bisa membacanya.
5. Kembali ke kontennya dan klik **Buka Publikasi**.
6. Tempel alamat lengkapnya di **URL**, lalu klik **Catat Terbit**.
7. Klik **Periksa Sekarang** untuk memastikan ClickERP bisa membuka halamannya.
8. Bila websitenya lebih dari satu, ulangi untuk tiap publikasi.

> **Estafet ke Teknisi QC:** bila spesifikasinya berubah sebelum terbit, sistem menolak pencatatannya. Minta ia memastikan angka yang baru sebelum Anda menulis versi berikutnya.

> **Estafet ke Sales:** kirim tautannya setelah statusnya **Tayang**, bukan setelah artikelnya disetujui.

## 5. Aturan & Guardrail di Balik Layar

- **ClickERP tidak mengirim artikel ke website.** Menyalin dan menayangkannya tetap pekerjaan Anda.
- **Sumbernya diperiksa ulang saat dicatat.** Produk yang diblokir, spesifikasi yang berubah, atau harga yang berakhir membuat pencatatannya ditolak.
- **Alamatnya harus berada di situs yang dipilih.** Tautan ke situs lain ditolak.
- **Halaman lama digantikan otomatis.** Saat versi baru dicatat di website yang sama, publikasi sebelumnya ditutup.
- **Publikasi yang pernah tayang tidak bisa dihapus.** Riwayatnya dipertahankan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Catat Terbit** meminta URL | Kolomnya masih kosong | Tayangkan dulu halamannya, lalu tempel alamatnya |
| Publikasi ditolak karena sumber berubah | Spesifikasi atau harganya berganti setelah disetujui | Klik **Buat Versi Baru**, perbaiki, lalu ajukan lagi. Turunkan dulu halamannya bila sudah tayang |
| Alamatnya bukan bagian dari website | Situs yang dipilih berbeda, atau salah tempel | Periksa **Website** di publikasinya |
| Status halamannya **Tautan Rusak** | Halamannya pindah atau terhapus | Perbaiki alamatnya. Lihat [Halaman produk rusak atau memuat spesifikasi lama](/help/ITM-L3-02) |
| Isi di website berbeda dari yang disetujui | Diedit langsung di website | Samakan kembali. ClickERP tidak membaca isi halaman Anda |
| Artikelnya harus diturunkan | Produknya ditarik atau isinya salah | Klik **Minta Ditarik**, turunkan halamannya, lalu klik **Sudah Ditarik** |

## 7. Checklist Selesai dengan Benar

- [ ] Halamannya terbuka tanpa masuk akun.
- [ ] **URL** di publikasi sama dengan alamat di peramban.
- [ ] Pemeriksaan tautannya berhasil.
- [ ] Sales sudah menerima tautannya.
