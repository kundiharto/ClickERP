## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Staf Gudang | Mencatat kerusakan dan memisahkan barangnya |
| Manajer Mutu | Memutuskan barang di karantina |
| Staf Pembelian | Mengajukan klaim ke pemasok |

**Dipakai saat** kardus dibuka dan alatnya pecah, penyok, atau tidak lengkap. **Hasil akhirnya** stok jual hanya berisi barang bagus, dan unit yang rusak punya tujuan yang jelas.

## 2. Skenario Lapangan

Dua puluh alat datang. Dua layarnya retak. Petugas memvalidasi semuanya supaya cepat, lalu menaruh yang retak di rak belakang.

Di sistem stoknya tetap dua puluh. Sales menjanjikan semuanya, dan kekurangannya baru ketahuan saat barang disiapkan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Inventaris ▸ Operasi ▸ Transfer ▸ Penerimaan**. Pilih satu yang belum divalidasi.
2. Catat stok tersedia produknya sebelum mulai.
3. Setelah langkah 4, stok jualnya harus bertambah hanya sebanyak barang yang bagus.

## 4. Langkah Penyelesaian & Titik Estafet

**Staf Gudang**

1. Foto kardus dan alatnya sebelum dipindahkan. Jangan validasi dulu.
2. Buka pemeriksaan mutu di penerimaan itu. Bila tidak ada, buat sendiri di **Mutu ▸ Kontrol ▸ Pemeriksaan Mutu** dan pilih transfernya.
3. Tulis kerusakannya di catatan, lalu klik **Gagal**.
4. Kembali ke penerimaan, klik **Validasi**. Di jendela **Barang Gagal Pemeriksaan**, isi jumlah yang gagal, lalu klik **Masukkan ke Karantina**.

> **Estafet ke Pembelian:** kirim nomor penerimaan, jumlah yang rusak, dan fotonya. Pembelian bisa membaca Peringatan Mutu, tetapi tidak mengubahnya.

**Staf Pembelian**

5. Ajukan klaim ke pemasok. Setelah ada jawaban tertulis, sampaikan ke Manajer Mutu: dikembalikan atau dibuang.

**Manajer Mutu**

6. Buka peringatannya, lalu klik **Lepas dari Karantina** dan tulis alasannya. Lakukan hanya saat Gudang siap mengerjakan langkah 7.

> **Estafet ke Gudang:** kerjakan langkah berikutnya pada hari yang sama. Selama jeda ini, barang rusak terhitung sebagai stok bagus.

**Staf Gudang**

7. **Dikembalikan:** buka penerimaan aslinya, klik **Retur**, isi hanya jumlah yang rusak, lalu validasi. **Dibuang:** buka **Pembuangan**, isi produk, jumlah, dan alasannya, lalu klik **Konfirmasi**.

## 5. Aturan & Guardrail di Balik Layar

- **Barang gagal ditahan di karantina**, jadi tidak ikut terhitung sebagai stok yang bisa dijual.
- **Retur dan pembuangan mengambil barang dari stok utama, bukan dari karantina.** Bila karantinanya belum dilepas, stok barang bagus yang berkurang, sedangkan unit rusaknya tetap tercatat. Karena itu langkah 6 tidak boleh dilewati.
- **Hak melepas karantina hanya ada pada peran Manajer Produksi.** Orang yang menerima barang tidak bisa meluluskannya sendiri.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Rusaknya baru ketahuan setelah divalidasi | Barang sudah masuk stok utama | Buat Peringatan Mutu, lalu klik **Retur** di penerimaannya atau catat di **Pembuangan** |
| Stok produk menjadi minus setelah retur | Retur dibuat sebelum karantina dilepas | Beri tahu Manajer Mutu supaya unit di karantina dilepas. Stoknya kembali cocok |
| Tidak ada pemeriksaan di penerimaan | Produknya tidak diatur wajib diperiksa | Buat pemeriksaannya sendiri sebelum memvalidasi |
| Pemasok meminta barangnya dimusnahkan di tempat | Tidak perlu dikirim balik | Lepas dari karantina, lalu catat di **Pembuangan** dengan bukti dari pemasok |

## 7. Checklist Selesai dengan Benar

- [ ] Stok jual bertambah hanya sebanyak barang yang bagus.
- [ ] Setelah retur atau pembuangan, tidak ada sisa unit itu di karantina.
- [ ] Klaim ke pemasok punya foto dan nomor penerimaan.
