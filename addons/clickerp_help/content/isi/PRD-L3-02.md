## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Manajer Produksi | Membuat ECO, merevisi resep, dan menerapkannya |
| Penyetuju teknik | Memeriksa perubahannya |
| Supervisor Produksi | Menyelesaikan order yang sudah berjalan |
| Staf Pembelian | Menghentikan pembelian komponen lama |

**Dipakai saat** sebuah komponen tidak diproduksi lagi atau harus diganti. **Hasil akhirnya** order baru memakai komponen baru, dan setiap order lama punya keputusan.

## 2. Skenario Lapangan

Pemasok menghentikan produksi sebuah sensor. Resepnya langsung diganti, padahal tiga order masih berjalan dengan sensor lama.

Operator bingung karena bahan di meja berbeda dengan daftar terbaru. Pembelian juga masih memesan sensor lama.

## 3. Latihan Langsung di Data Sandbox 2026

1. Pilih produk rakitan yang punya resep. Buat satu order produksi kecil dan konfirmasi.
2. Buat ECO untuk produk itu, lalu ganti satu komponennya.
3. Setelah diterapkan, buat order kedua. Bandingkan komponen keduanya.

## 4. Langkah Penyelesaian & Titik Estafet

**Manajer Produksi**

1. Buka **Manufaktur ▸ Produk ▸ Perubahan Teknik (ECO)**, lalu buat baru. Isi judul, produk, resepnya, dan alasannya.
2. Klik **Buat / Buka Revisi BoM**. Ganti komponennya di resep revisi itu. Resep yang dipakai sekarang belum berubah.
3. Kembali ke ECO, klik **Bandingkan Perubahan**. Pastikan hanya komponen yang dimaksud yang berubah.
4. Klik **Tahap Berikutnya** sampai tahap persetujuan.

> **Estafet ke penyetuju teknik:** ia mendapat aktivitas untuk meninjau. Lampirkan alasan teknis dan hasil ujinya.

**Penyetuju teknik**

5. Buka ECO-nya, periksa perbandingannya, lalu setujui.

**Manajer Produksi**

6. Klik **Terapkan Perubahan**. Bila masih ada order terbuka yang terkena, jendela **Order Terdampak** tampil lebih dulu. Isi **Keputusan** tiap baris: **Lanjut resep lama** atau **Perbarui**. Untuk yang keputusannya sama, klik **Sisanya: Lanjut Resep Lama** atau **Sisanya: Perbarui**.
7. Baca kolom **Yang Terjadi**, lalu klik **Terapkan Perubahan**. Resep lama diarsipkan dan resep baru berlaku.

> **Estafet ke Supervisor:** order yang sudah mulai tidak diubah. Bila Anda memilih **Perbarui**, penanggung jawabnya mendapat tugas untuk menyesuaikan bahan yang belum dipakai.

> **Estafet ke Pembelian:** pembelian komponen lama juga tidak diubah. Pembelinya mendapat tugas yang menyebut komponen lama dan penggantinya.

## 5. Aturan & Guardrail di Balik Layar

- **ECO tidak diterapkan selama masih ada order yang belum diputuskan.** Yang berjadwal pun menunggu, dan penanggung jawabnya mendapat aktivitas.
- **Perbarui hanya mengganti bahan order yang belum mulai.** Order yang sudah mulai dan pembelian tidak pernah diubah sendiri.
- **Setiap keputusan tercatat** di tab **Order Terdampak** beserta hasilnya, dan di riwayat ECO dengan nama pemutusnya. Hanya Manajer Produksi yang bisa memutuskan.
- **Order baru langsung memakai resep baru.**
- **Pengusul tidak menyetujui ECO-nya sendiri** selama ada penyetuju lain. Bila ia satu-satunya penyetuju, ia tetap bisa.
- **ECO tidak bisa diterapkan sebelum semua persetujuan wajibnya selesai.** Hanya orang yang ditunjuk yang bisa menyetujui.
- **Supervisor boleh mengusulkan ECO, tetapi resep revisinya dibuat Manajer Produksi.**

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Anda tidak termasuk penyetuju" | Persetujuannya ditunjuk ke orang lain | Hubungi nama yang tertera di aktivitas ECO |
| ECO menampilkan peringatan bahwa penyetujunya tidak punya hak Manufaktur | Perannya berubah setelah ia ditunjuk | Minta Administrator memberi hak Manufaktur, atau ganti penyetujunya di **Konfigurasi ▸ PLM** sebelum ECO sampai di tahap itu |
| "ECO belum dapat diterapkan" | Tahap atau persetujuannya belum selesai | Lihat persetujuan yang masih tertunda di ECO itu |
| Komponen lama habis sebelum order lama selesai | Ordernya diputuskan **Lanjut resep lama** | Batalkan yang belum mulai, lalu buat ulang supaya memakai resep baru |
| Ada order baru setelah semuanya diputuskan | Daftarnya diperiksa lagi saat ECO diterapkan | Putuskan baris barunya di jendela yang tampil |

## 7. Checklist Selesai dengan Benar

- [ ] Order baru memuat komponen pengganti.
- [ ] Setiap baris di tab **Order Terdampak** punya hasil di **Yang Terjadi**.
- [ ] Tugas untuk Pembelian dan pemegang order yang sudah mulai sudah diselesaikan.
