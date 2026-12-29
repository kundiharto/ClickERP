## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Manajer Penjualan | Menentukan alat apa yang dikalibrasi berkala, sekali saja |
| Sales | Menghubungi pelanggan dan membuat penawarannya |
| Teknisi atau Agen Layanan | Melengkapi nomor seri dan mencatat hasilnya |

**Dipakai saat** alat yang pernah dikirim mendekati jadwal kalibrasinya. **Hasil akhirnya** pelanggan dihubungi sebelum jatuh tempo, dan jadwal tahun berikutnya terhitung sendiri.

> Tidak ada pesan yang terkirim sendiri ke pelanggan. Sistem hanya mengingatkan salesnya.

## 2. Skenario Lapangan

Sebuah rumah sakit membeli empat alat ukur tahun lalu. Kalibrasi tahunannya jatuh bulan ini, tetapi tidak ada yang menghubungi. Mereka akhirnya memakai jasa lain.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penjualan ▸ Order ▸ Alat Pelanggan**. Hapus saringan **Perlu Ditawarkan** untuk melihat semua alat, termasuk barang yang terdaftar hanya karena garansinya.
2. Buka satu alat, lalu baca **Jatuh Tempo** dan tab **Ikut Ditawarkan**.
3. Klik **Buat Penawaran Kalibrasi**. Periksa isinya, lalu batalkan penawarannya. Alatnya kembali ke daftar.

Daftarnya masih kosong? Kerjakan persiapan di bawah lebih dulu dengan akun Manajer Penjualan.

## 4. Langkah Penyelesaian & Titik Estafet

**Persiapan sekali saja, oleh Manajer Penjualan**

- Buka **Penjualan ▸ Konfigurasi ▸ Kalibrasi Ulang**, lalu klik **Atur Kategori**. Isi jarak bulannya, misalnya 12. Kategori di bawahnya ikut. Centang **Tidak Dikalibrasi** untuk aksesori dan larutan.
- Kembali ke pengaturannya, pilih **Jasa Kalibrasi Bawaan**, lalu klik **Ambil dari Pengiriman**. Pengiriman dua tahun terakhir langsung masuk daftar.

**Setiap kali diingatkan**

1. **Sales:** buka barisnya di **Pekerjaan Saya**. Satu baris untuk satu pelanggan, berapa pun jumlah alatnya.
2. **Sales:** hubungi pelanggan. Tanyakan apakah alatnya masih dipakai, sekaligus nomor seri yang belum tercatat.
3. **Sales:** klik **Buat Penawaran Kalibrasi**. Alat lain milik pelanggan itu yang waktunya berdekatan ikut dalam draf yang sama.
4. **Sales:** periksa harga dan jumlahnya, kirim, lalu konfirmasi setelah pelanggan setuju. Statusnya menjadi **Sudah Dipesan**.

> **Estafet ke Teknisi:** alat yang sudah dipesan tampil di **Helpdesk ▸ Kalibrasi ▸ Alat Pelanggan** dengan saringan **Sudah Dipesan**.

5. **Teknisi:** setelah dikalibrasi, catat hasilnya. Dikerjakan sendiri: klik **Isi Hasil Kalibrasi** dan ikuti [panduan hasil kalibrasi](/help/QCK-L3-03). Dikerjakan laboratorium luar: klik **Catat Sertifikat**, lalu isi nomor dan berkasnya.
6. **Sales:** kirim hasil atau sertifikatnya ke pelanggan. Jatuh tempo berikutnya sudah bergeser sendiri.

**Pelanggan belum mau?** Klik **Tunda atau Hentikan**, lalu isi tanggal dan alasannya.

## 5. Aturan & Guardrail di Balik Layar

- **Daftarnya diperbarui setiap malam dari pengiriman.** Barang tanpa nomor seri ikut masuk, satu baris per pengiriman.
- **Barang yang diretur keluar dari daftar.** Bila nomor seri yang kembali tidak diketahui, barisnya bertanda **Periksa Retur**.
- **Jatuh tempo dihitung dari kalibrasi terakhir.** Selama belum ada, dihitung dari tanggal kirim.
- **Nomor seri boleh menyusul.** Tempel beberapa nomor sekaligus dipisahkan koma, dan barisnya dipecah sendiri. Muat ulang daftarnya untuk melihat baris barunya.
- **Menu di Penjualan langsung menampilkan pelanggan Anda.** Hapus saringan **Pelanggan Saya** untuk melihat semuanya.
- **Penawaran yang batal atau kedaluwarsa membuat alatnya diingatkan lagi.**
- **Pelanggan milik rekan tidak bisa Anda tawari.** Admin dan Manajer Penjualan bisa.
- **Pengingatnya bisa dimatikan** di pengaturan yang sama, begitu juga jumlah harinya. Bawaannya 60 hari.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Daftarnya kosong | Belum ada kategori yang punya jarak kalibrasi | Manajer Penjualan mengerjakan persiapannya |
| Aksesori ikut masuk daftar | Kategorinya ikut induknya | Centang **Tidak Dikalibrasi** pada kategori atau produknya |
| Penawaran ditolak karena jasanya belum dipilih | **Jasa Kalibrasi Bawaan** kosong | Manajer Penjualan memilihnya di **Kalibrasi Ulang** |
| Alat tidak punya jatuh tempo | Jaraknya belum diatur, atau tanggalnya tidak diketahui | Isi **Kalibrasi Terakhir** atau **Jarak Khusus (bulan)** |
| Pelanggan membawa alat yang dibeli di tempat lain | Tidak ada pengirimannya | Klik **Baru** di **Alat Pelanggan**, lalu isi pelanggan, alat, dan kalibrasi terakhirnya |
| Nomor seri ditolak | Sudah terdaftar atas nama pelanggan lain | Cocokkan dengan label di alatnya |

## 7. Checklist Selesai dengan Benar

- [ ] Setiap alat yang jatuh tempo sudah ditawarkan, atau ditunda dengan alasan.
- [ ] Hasil atau sertifikatnya tercatat, sehingga jatuh temponya bergeser.
- [ ] Baris bertanda **Periksa Retur** sudah diselesaikan.
