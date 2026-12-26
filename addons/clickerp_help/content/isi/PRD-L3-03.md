## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Supervisor Produksi atau Manajer Produksi |
| **Dibantu oleh** | Teknisi untuk memeriksa komponen, Staf Gudang untuk menyimpannya |
| **Dipakai saat** | Unit demo ditarik, pesanan batal setelah dirakit, atau komponennya lebih dibutuhkan |
| **Yang harus sudah ada** | Unitnya ada di stok |
| **Hasil akhir** | Unit jadi berkurang, komponen bagus kembali ke stok, dan yang rusak tercatat dibuang |

## 2. Skenario Lapangan

Unit demo sudah dua tahun dipakai pameran. Teknisi membongkarnya, mengambil sensor dan layarnya, lalu membuang sisanya.

Di sistem, unit demonya masih ada dan sensornya tidak bertambah. Saat dihitung ulang, dua angka meleset sekaligus.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Manufaktur ▸ Operasi ▸ Order Produksi** dan cari satu yang sudah selesai.
2. Pastikan produk jadinya masih ada di stok. Catat stok produk itu dan komponennya.
3. Bongkar satu unit, lalu bandingkan angkanya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Manufaktur ▸ Operasi ▸ Order Pembongkaran**, lalu buat baru.
2. Pilih **Produk**, isi **Kuantitas**, dan pilih **Order Produksi** asalnya bila diketahui. Dengan begitu komponen yang kembali sama dengan yang dulu dipakai.
3. Klik **Bongkar**. Stok unit jadi berkurang, dan semua komponennya bertambah.
4. Klik **Pergerakan Produk** untuk melihat komponen yang kembali.

> **Estafet ke Teknisi:** periksa komponennya satu per satu. Pisahkan yang layak dari yang rusak.

5. Untuk yang rusak, buka **Manufaktur ▸ Operasi ▸ Pembuangan**, lalu buat baru. Isi produk, jumlah, dan alasannya, lalu klik **Konfirmasi**.

> **Estafet ke Gudang:** serahkan komponen yang layak beserta daftarnya, supaya disimpan di raknya.

## 5. Aturan & Guardrail di Balik Layar

- **Semua komponen dianggap bagus saat dibongkar.** Sistem tidak menanyakan kondisinya, jadi langkah 5 tidak boleh ditunda.
- **Tanpa order asal, komponennya mengikuti resep yang berlaku sekarang.** Untuk unit lama, resep itu bisa berbeda dari isi sebenarnya.
- **Staf Gudang tidak bisa membongkar unit**, tetapi bisa mencatat pembuangan.
- **Pembongkaran yang selesai tidak bisa dibatalkan.** Untuk mengembalikannya, unitnya harus dirakit lagi lewat order produksi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Kuantitas Tidak Mencukupi Untuk Dibongkar" | Unitnya tidak ada di stok, misalnya masih tercatat dipinjam pelanggan | Batalkan jendelanya. Catat dulu pengembaliannya, baru bongkar |
| Komponen yang kembali tidak sesuai isinya | Order asalnya tidak dipilih | Betulkan selisihnya lewat penyesuaian stok bersama Gudang |
| Ada bagian yang tidak bisa dipakai lagi, misalnya segel atau baut | Ikut dihitung kembali ke stok | Catat di **Pembuangan** pada hari yang sama |
| Unitnya pernah dijual atau disewakan | Riwayatnya masih dibutuhkan | Tulis nomor serinya di catatan sebelum dibongkar |

## 7. Checklist Selesai dengan Benar

- [ ] Stok unit jadi berkurang sebanyak yang dibongkar.
- [ ] Komponen di rak sama dengan yang bertambah di sistem, setelah dikurangi yang dibuang.
- [ ] Setiap pembuangan punya alasan.
