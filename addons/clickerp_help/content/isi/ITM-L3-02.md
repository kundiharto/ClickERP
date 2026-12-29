## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Staf Konten & Web | Memperbaiki halaman dan mencatat hasilnya |
| Teknisi | Memastikan spesifikasi yang benar |
| Staf Pembelian | Mengabari perubahan dari pemasok |

**Dipakai saat** tautan produk mati, atau spesifikasinya berubah setelah halamannya terbit. **Hasil akhirnya** pelanggan membaca halaman yang hidup dan isinya benar.

## 2. Skenario Lapangan

Sales mengirim tautan produk ke calon pelanggan. Halamannya tidak ditemukan karena alamatnya diganti bulan lalu.

Halaman lain masih hidup, tetapi ketelitiannya memakai angka lama. Pelanggan membeli berdasarkan angka itu, lalu mengembalikan alatnya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Produk Intelijen ▸ Kehadiran Digital ▸ Publikasi**. Pilih satu yang berstatus terbit.
2. Coba **Minta Ditarik**, lalu **Sudah Ditarik**. Keduanya hanya mengubah catatan di sini, bukan websitenya.
3. **Periksa Sekarang** membuka alamat aslinya lewat internet. Di data latihan, lewati tombol itu.

## 4. Langkah Penyelesaian & Titik Estafet

**Bila tautannya rusak**

1. Buka **Halaman Produk per Website** dan saring **Tautan rusak**. Untuk artikel, lihat **Publikasi** yang berstatus rusak. Pembuatnya juga mendapat tugas perbaikan.
2. Baca **Status HTTP** dan **Hasil Pemeriksaan**. Buka alamatnya di peramban untuk memastikan.
3. Perbaiki halamannya di website, atau catat alamat barunya bila halamannya pindah: di **Halaman Produk per Website** langsung di daftarnya, di **Publikasi** lewat **Ganti Alamat**. Lalu klik **Periksa Sekarang**.

**Bila spesifikasinya berubah**

4. Buka **Dampak Perubahan Spesifikasi**. Daftarnya memuat penawaran dan konten yang masih memakai data lama.

> **Estafet ke Teknisi:** bila angkanya diragukan, minta kepastian sebelum menulis ulang.

5. Buka kontennya, klik **Buat Versi Baru**, perbarui isinya, lalu klik **Ajukan**.
6. Setelah disetujui, klik **Salin Paket Terbit** dan perbarui halaman di website. Buka publikasinya, lalu klik **Terbitkan Versi Terbaru**.
7. Kembali ke daftar dampak, lalu klik **Tandai Sudah Diperiksa**.

**Bila halamannya harus turun**

8. Klik **Minta Ditarik** di publikasinya. Setelah halamannya benar-benar dihapus dari website, klik **Sudah Ditarik**.

> **Estafet ke Sales:** kabari tautan penggantinya, atau bahwa halamannya sudah tidak ada.

## 5. Aturan & Guardrail di Balik Layar

- **Sistem mencatat, website yang menampilkan.** Mengubah status di sini tidak mengubah halaman di internet. Perbaikannya tetap dikerjakan di website.
- **Isi yang sudah disetujui tidak bisa diubah langsung.** Perubahannya lewat versi baru, supaya selalu jelas versi mana yang pernah tayang.
- **Halaman lama tetap tercatat terbit selama versi barunya ditulis.** Bila isinya menyesatkan, tarik dulu halamannya.
- **Tanda dampak hanya dibuat saat spesifikasi resmi produknya direvisi.** Kabar lisan dari pemasok tidak menandai apa pun.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tautan ditandai rusak, tetapi bisa dibuka | Website sedang mati saat diperiksa | Klik **Periksa Sekarang** lagi |
| URL baru ditolak | Alamatnya di luar domain website yang dipilih | Pilih website yang benar, atau perbaiki alamatnya |
| "Masih ada versi yang belum selesai" | Versi sebelumnya masih draf atau ditinjau | Selesaikan versi itu dulu |
| Dampaknya menunjuk penawaran milik sales | Tim konten tidak bisa mengubah penawaran | Kabari sales pemiliknya, lalu tandai setelah ia menjawab |

## 7. Checklist Selesai dengan Benar

- [ ] Alamatnya dibuka sendiri di peramban, dan isinya benar.
- [ ] Tidak ada tautan rusak atau dampak terbuka untuk produk itu.
- [ ] Halaman yang ditarik memang sudah tidak bisa dibuka.
