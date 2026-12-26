## 1. Kartu Identitas

| Peran | Tugasnya di alur ini |
|---|---|
| Teknisi | Mengukur dan mencatat hasilnya |
| Staf Gudang | Memvalidasi penerimaan dan memindahkan barangnya |
| Manajer Mutu | Mencatat penyebab dan memutuskan nasib barangnya |
| Staf Pembelian | Menagih tindakan dari pemasok |

**Dipakai saat** barang impor datang dan hasil ukurnya di luar batas. **Hasil akhirnya** barang tidak tercampur, dan pemasok menerima bukti yang tidak bisa dibantah.

## 2. Skenario Lapangan

Lima alat ukur impor tiba. Tiga di antaranya menyimpang melebihi toleransi. Teknisi memberi tahu gudang secara lisan, lalu pergi ke pelanggan.

Gudang tidak yakin mana yang dimaksud. Semuanya masuk rak siap jual, dan satu yang menyimpang terkirim dua hari kemudian.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Mutu ▸ Kontrol ▸ Pemeriksaan Mutu**. Pilih satu pemeriksaan berjenis ukur yang masih menunggu.
2. Lihat batas bawah dan batas atasnya, lalu isi angka di luar batas itu.
3. Klik **Konfirmasi Hasil Ukur** dan perhatikan hasilnya. Untuk mengulang, klik **Periksa Ulang**.

## 4. Langkah Penyelesaian & Titik Estafet

**Teknisi**

1. Pastikan alat standar yang dipakai masih berlaku kalibrasinya.
2. Buka pemeriksaannya, isi **Hasil Ukur** apa adanya, lalu klik **Konfirmasi Hasil Ukur**. Angka di luar batas langsung menjadi gagal.
3. Tulis kondisi pengujian, alat standar, dan unit mana yang gagal di catatannya. Tempelkan tanda di barangnya.

> **Estafet ke Gudang:** sebutkan jumlah yang gagal. Teknisi dengan peran Supervisor Produksi tidak bisa memvalidasi penerimaan.

**Staf Gudang**

4. Buka penerimaannya, klik **Validasi**. Di jendela **Barang Gagal Pemeriksaan**, isi jumlah yang gagal, lalu klik **Masukkan ke Karantina**.

> **Estafet ke Manajer Mutu dan Pembelian:** Peringatan Mutu sudah dibuat otomatis. Kirimkan nomornya.

**Staf Pembelian**

5. Kirim hasil ukurnya ke pemasok. Minta jawaban tertulis: ganti, perbaikan, atau pengembalian uang.

**Manajer Mutu**

6. Tulis penyebab dan tindakannya di Peringatan Mutu.
7. Setelah pemasok menjawab, putuskan. **Dikembalikan atau dibuang:** minta Gudang mengerjakannya; barangnya tetap di karantina. **Boleh dipakai:** klik **Lepas dari Karantina** dan tulis alasannya.

> **Estafet ke Gudang:** klik **Retur** di penerimaan aslinya. Yang di karantina diambil lebih dulu. Urutannya ada di [alat rusak saat kardusnya dibuka](/help/GDG-L3-01).

## 5. Aturan & Guardrail di Balik Layar

- **Hasil ukur di luar toleransi tidak bisa diluluskan.** Batasnya ditentukan di titik kontrol, bukan oleh orang yang mengukur.
- **Penerimaan tidak bisa divalidasi sebelum hasilnya dicatat.** Ini berlaku untuk produk yang diatur wajib diperiksa.
- **Hanya Manajer Mutu yang melepas karantina ke stok jual, dan alasannya wajib.** Haknya ikut peran Manajer Produksi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Salah ketik angka | Hasilnya langsung menjadi gagal | Klik **Periksa Ulang** sebelum penerimaannya divalidasi |
| Tidak ada pemeriksaan untuk produk ini | Titik kontrolnya belum dibuat | Buat pemeriksaan sendiri, lalu minta Manajer Produksi menambah titik kontrolnya |
| Penyimpangannya kecil dan pelanggan bersedia menerima | Batasnya lebih ketat dari kebutuhan | Jangan ubah angkanya. Manajer Mutu yang memutuskan, dengan persetujuan tertulis pelanggan |
| Pemasok tidak menjawab | Klaimnya tidak punya batas waktu | Pembelian menetapkan tanggal jawab, lalu menaikkannya ke manajer |

## 7. Checklist Selesai dengan Benar

- [ ] Hasil ukur, alat standar, dan unit yang gagal tercatat.
- [ ] Barang gagal ada di karantina, bukan di stok jual.
- [ ] Peringatan Mutu memuat jawaban pemasok sebelum ditutup.
