## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf Penjualan |
| **Dibantu oleh** | Penyetuju syarat penjualan dan Pembelian |
| **Dipakai saat** | Pelanggan memesan lebih sedikit dari jumlah terkecil yang dilayani pemasok |
| **Yang harus sudah ada** | **Minimum Pesanan** di produknya, yang diisi Manajer Pembelian & Gudang |
| **Hasil akhir** | Jumlahnya dinaikkan, atau pengecualiannya disetujui lebih dulu |

## 2. Skenario Lapangan

Pelanggan butuh 2 sensor. Sales menawarkan dan pesanannya dikonfirmasi. Ketika Pembelian memesan, pemasok menjawab, "Minimal 5 unit."

Perusahaan harus memilih: membeli 5 dan menyimpan 3 yang belum tentu laku, atau membatalkan pesanan yang sudah dijanjikan.

## 3. Latihan Langsung di Data Sandbox 2026

1. Minta Manajer Pembelian & Gudang mengisi **Minimum Pesanan** 5 di tab **Penjualan** satu produk latihan.
2. Buat penawaran draf untuk produk itu dengan jumlah 2, lalu simpan. Pitanya menyebut minimum dan jumlah yang diminta.
3. Naikkan jumlahnya menjadi 5. Pitanya hilang.
4. Setelah selesai, minta angka minimumnya dikosongkan lagi.

## 4. Langkah Penyelesaian & Titik Estafet

1. Isi jumlah sesuai permintaan pelanggan, lalu simpan.
2. Baca pitanya. Bila tertulis minimum pesanan, jangan kirim dulu.
3. Tawarkan ke pelanggan untuk menaikkan jumlahnya sampai minimum. Sering kali harga satuannya juga lebih baik. Bila setuju, ubah jumlahnya dan langsung kirim.
4. Bila pelanggan tetap minta jumlah kecil, tanya Pembelian: apakah pemasok mau mengecualikan, atau sisanya bisa dipakai pesanan lain?
5. Bila ada jalan, klik **Ajukan Persetujuan**, tulis jawaban Pembelian di **Alasan**, lalu klik **Ajukan**. Kirim setelah disetujui.

> **Estafet ke Penyetuju:** daftar produk, minimum, dan jumlah yang diminta tampil di **Penjualan ▸ Order ▸ Pengajuan Syarat Khusus**. Pertimbangkan siapa yang menanggung sisa barangnya. **Minimum Disetujui** boleh dinaikkan dulu, misalnya diminta 2 dan disetujui 3, lalu pilih **Setujui**.

> **Estafet ke Pembelian:** setelah pesanannya dikonfirmasi, beri tahu bahwa jumlah ini pengecualian, supaya mereka tidak memesan dengan jumlah biasa.

## 5. Aturan & Guardrail di Balik Layar

- **Penawaran di bawah minimum tidak bisa dikirim atau dikonfirmasi** sebelum disetujui.
- **Yang bisa mengisi Minimum Pesanan hanya Manajer Pembelian & Gudang.**
- **Produk tanpa angka minimum tidak pernah tertahan.** Bila Anda tahu pemasoknya punya minimum, minta angkanya diisi.
- **Persetujuan berlaku mulai jumlah yang disetujui.** Bila penyetuju menaikkannya, naikkan juga jumlah di penawarannya. Jumlah yang lebih kecil harus diajukan lagi. Bila sudah mencapai minimum produknya, persetujuan tidak diperlukan.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Tidak ada pita, tetapi pemasok menolak jumlahnya | Minimum belum diisi di produk | Minta Manajer Pembelian & Gudang mengisinya supaya tidak terulang |
| Pitanya muncul padahal stok ada | Minimumnya berlaku untuk semua pesanan | Ajukan dengan alasan "diambil dari stok" |
| Pengajuan gugur sendiri | Jumlahnya dikurangi setelah disetujui | Ajukan lagi dengan jumlah terakhir |
| Pelanggan tidak mau menunggu keputusan | Penyetuju belum membuka permintaannya | Hubungi penyetujunya. Jangan menjanjikan jumlahnya dulu |

## 7. Checklist Selesai dengan Benar

- [ ] Pelanggan sudah ditawari jumlah minimumnya.
- [ ] Pembelian sudah menjawab soal sisa barang.
- [ ] Tidak ada pita "Perlu persetujuan" saat penawaran dikirim.
