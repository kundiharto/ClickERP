## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Admin Penjualan atau Staf Penjualan |
| **Dipakai saat** | PO pelanggan datang lebih dari sekali, lewat jalur yang berbeda |
| **Yang harus sudah ada** | Nomor PO pelanggan yang diketik persis seperti di dokumennya |
| **Hasil akhir** | Satu PO menjadi satu pesanan, dan barang terkirim sekali |

## 2. Skenario Lapangan

Pelanggan mengirim PO lewat email pagi hari. Siangnya bagian pembeliannya mengirim foto PO yang sama lewat chat.

Dua admin mencatatnya. Gudang menyiapkan dua kiriman, dan kelebihannya baru ketahuan saat pelanggan menolak barang kedua.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Penjualan ▸ Order ▸ Order**. Pilih satu pesanan yang nomor PO pelanggannya terisi.
2. Buat penawaran baru untuk pelanggan, barang, jumlah, dan nomor PO yang sama.
3. Klik **Konfirmasi** dan baca pesannya. Setelah latihan, klik **Batal** di penawaran salinan itu.

## 4. Langkah Penyelesaian & Titik Estafet

1. Sebelum mencatat, ketik nomor PO-nya di kotak pencarian **Order**. Pencariannya juga memeriksa nomor PO pelanggan.
2. Bila belum ada, buat penawarannya dan isi nomor PO persis seperti di dokumen.
3. Bila muncul pita peringatan, buka pesanan yang disebut dan bandingkan barang serta jumlahnya.
4. **Bila PO-nya memang sama:** klik **Batal** di dokumen yang baru.
5. **Bila memang kiriman kedua:** bedakan nomornya, misalnya dengan menambahkan "kiriman 2", lalu klik **Konfirmasi**. Bila **Konfirmasi Order** diaktifkan, tombol itu baru tampil setelah Anda mengklik **Minta Penagihan** dan pelanggan menyetujui datanya.
6. Bila keduanya terlanjur dikonfirmasi dan belum terkirim, klik **Batal** di pesanan yang lebih baru. Surat jalannya ikut batal.

> **Estafet ke Gudang:** sebutkan nomor surat jalan yang dibatalkan, terutama bila barangnya sudah disiapkan.

## 5. Aturan & Guardrail di Balik Layar

- **PO, barang, dan jumlah yang sama tidak bisa dikonfirmasi dua kali.** Penawarannya masih bisa disimpan, supaya Anda sempat membandingkan.
- **Nomor sama tetapi jumlahnya beda hanya diperingatkan.** Pelanggan memang kadang merevisi PO.
- **Tanda baca dan spasi tidak membedakan nomor.** "PO-15" dan "PO/15" dianggap satu nomor, jadi ikut ditahan bila barang dan jumlahnya juga sama.
- **Isi PO dibandingkan lewat Cocokkan PO.** Tombolnya ada di penawaran yang sudah dikirim, dan nomor PO-nya ikut terisi.
- **Tanpa nomor PO, tidak ada yang diperiksa.** Isian seperti "via WhatsApp" juga tidak dihitung sebagai nomor.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| "Data ini sudah ada: … Tidak bisa dikonfirmasi" | PO yang sama sudah menjadi pesanan | Buka pesanan yang disebut, lalu batalkan salinannya |
| Pitanya hanya memperingatkan, dan pesanannya terlanjur ganda | Barang atau jumlahnya ditulis berbeda | Batalkan yang belum terkirim, lalu bandingkan isinya dengan PO |
| Satu dari dua kiriman sudah berangkat | Terlambat diketahui | Hubungi pelanggan. Barang yang kembali dicatat lewat retur di surat jalannya |
| Keduanya sudah difakturkan | Fakturnya juga ganda | Minta Keuangan membuat nota kredit |

## 7. Checklist Selesai dengan Benar

- [ ] Mencari nomor PO itu hanya menghasilkan satu pesanan aktif, atau kiriman yang memang dibedakan.
- [ ] Salinannya berstatus batal, dan surat jalannya juga.
- [ ] Gudang tidak lagi menyiapkan kiriman kedua.
