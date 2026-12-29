## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Markom | Mencatat alamat baru dan menarik halaman yang dilarang |
| Purchasing | Memberi tahu batasan dari prinsipal |
| Penanggung jawab website | Memasang pengalihannya di website |

**Dipakai saat** halaman pindah alamat, atau sebuah produk tidak boleh tampil di website tertentu. **Hasil akhirnya** pengunjung dan mesin pencari tidak menemui halaman mati, dan produknya tidak tayang di tempat yang salah.

## 2. Skenario Lapangan

Website dirapikan dan tiga puluh halaman berganti alamat. Alamat lamanya tidak dicatat, jadi tautan di email dan mesin pencari menuju halaman kosong.

Minggu yang sama, prinsipal menegur karena alatnya tampil di website yang tidak punya hak distribusinya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka satu publikasi yang sudah **Terbit** dan cari tombol **Ganti Alamat**.
2. Baca kedua sebabnya, lalu tutup tanpa menyimpan.
3. Buka **Riwayat Alamat** dan perhatikan kolom **Dialihkan Ke**.

## 4. Langkah Penyelesaian & Titik Estafet

**Halamannya pindah**

1. Pindahkan halamannya di website, lalu buka publikasinya dan klik **Ganti Alamat**.
2. Isi alamat barunya. Pilih *Halamannya dipindah*, atau *Alamatnya salah catat* bila hanya salah ketik.
3. Buka **Riwayat Alamat** dan saring calon pengalihan. Pasang pengalihannya di website.

**Produknya tidak boleh tampil**

4. Buka **Tetapkan Rencana Tampil**, lalu pilih produk dan websitenya.
5. Pilih **Jangan ditampilkan**, tulis alasannya, lalu klik **Tetapkan**.
6. Halamannya sudah tayang? Turunkan di website, lalu klik **Sudah Ditarik** di publikasinya.

> **Estafet ke penanggung jawab website:** halaman yang dilarang tetapi masih tayang langsung menjadi tugasnya.

## 5. Aturan & Guardrail di Balik Layar

- **Larangan tampil menahan semua jalan:** jadwal, salin paket, dan catat terbit.
- **Riwayat alamat tidak bisa diubah atau dihapus siapa pun.**
- **Halaman yang pindah beberapa kali diarahkan langsung ke alamat terakhirnya.** Alamat yang dipakai lagi tidak ikut dialihkan.
- **Alamat yang sedang dipakai halaman lain ditolak,** dan pesannya menyebut halamannya.
- **ClickERP tidak menyentuh website.** Menurunkan halaman dan memasang pengalihan dikerjakan orang.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Ganti Alamat** tidak tampil | Publikasinya belum terbit | Isi **URL**-nya langsung |
| Produknya ditahan padahal boleh | Rencananya masih **Jangan ditampilkan** | Kembalikan ke **Harus tampil**. Permintaan tariknya ikut batal |
| Ditandai dilarang, masih tayang | Alamatnya dicatat langsung, tanpa publikasi | Turunkan halamannya, lalu kosongkan alamatnya di daftar |
| Terbitnya tertahan karena angka | Websitenya menahan angka yang belum terverifikasi | Minta verifikasi, atau ubah menjadi *Peringatkan* di pengaturan websitenya |

## 7. Checklist Selesai dengan Benar

- [ ] Alamat lama sudah dialihkan di website.
- [ ] Alasan larangannya tertulis.
- [ ] Tidak ada baris di saringan **Dilarang, masih tayang**.
