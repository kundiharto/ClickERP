## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan |
| **Dibantu oleh** | Staf Pembelian, yang meminta DP dibayar dan mengirim dokumennya |
| **Dipakai saat** | Pemasok meminta uang muka sebelum barang dikirim |
| **Yang harus sudah ada** | Order pembelian yang sudah dikonfirmasi, dan permintaan DP dari pemasok |
| **Hasil akhir** | Tagihan akhir hanya menyisakan yang benar-benar belum dibayar |

## 2. Skenario Lapangan

Pemasok meminta DP untuk alat yang diindent. Uangnya ditransfer hari itu juga.

Dua bulan kemudian barangnya datang beserta tagihan penuh. Orang yang mentransfer DP sedang cuti, dan tagihannya dibayar penuh.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Pembayaran** vendor dan cari yang belum dikaitkan ke tagihan.
2. Buka satu **Tagihan** yang belum lunas dari pemasok yang sama. Bila ada DP yang menganggur, tampil tulisan **Debet belum lunas** di bawah totalnya.

## 4. Langkah Penyelesaian & Titik Estafet

1. Tanyakan ke pemasok: **apakah DP-nya disertai faktur dan Faktur Pajak?** Jawabannya menentukan jalurnya.

**Tanpa faktur DP**

2. Buka **Vendor ▸ Pembayaran ▸ Baru**. Pilih jenis **Kirim**, pemasoknya, jumlahnya, lalu tulis nomor order pembeliannya di memo. Klik **Konfirmasi**.
3. Saat tagihan akhirnya datang, catat dan konfirmasi penuh. Klik **Tambah** pada DP yang tampil di **Debet belum lunas**. Sisanya berkurang.

**Dengan faktur DP**

4. Catat fakturnya sebagai **Tagihan** satu baris, dengan akun **Uang Muka** dan PPN sesuai faktur pajaknya. Konfirmasi, lalu bayar.
5. Saat tagihan akhirnya datang, tambahkan satu baris **bernilai minus** sebesar DP-nya, dengan **akun dan PPN yang sama** seperti di langkah 4. Totalnya menjadi sisa yang harus dibayar.
6. Klik **Konfirmasi**, lalu bayar sisanya.

> **Estafet ke Pembelian:** kabari bahwa DP-nya sudah dibayar beserta tanggalnya, supaya pemasok mulai memproses.

## 5. Aturan & Guardrail di Balik Layar

- **DP bukan biaya dan bukan stok.** Nilainya duduk di Uang Muka sampai barangnya ditagih.
- **PPN DP dikreditkan dari faktur DP-nya.** Karena itu baris minusnya wajib memakai pajak yang sama, supaya tidak dikreditkan dua kali.
- **Mengaitkan faktur DP langsung ke order pembelian hanya bisa dilakukan peran Pembelian.** Akuntan memakai cara baris minus di atas.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| **Buat Tagihan** dari order menghasilkan nilai nol | Barangnya belum diterima | Itu wajar. Catat DP-nya dengan salah satu jalur di atas |
| DP tidak tampil di tagihan akhir | Pemasok di pembayarannya berbeda, atau sudah dikaitkan ke tagihan lain | Buka pembayarannya dan periksa pemasoknya |
| Total tagihan akhir selisih sebesar PPN | Baris minusnya tanpa pajak | Isi pajak yang sama dengan faktur DP-nya |
| Pesanannya dibatalkan setelah DP dibayar | Pemasok gagal memenuhi | Minta pengembalian. Catat uang masuknya atas nama pemasok itu, lalu cocokkan dengan DP-nya |

## 7. Checklist Selesai dengan Benar

- [ ] Nomor order pembelian tertulis di pembayaran DP-nya.
- [ ] Tagihan akhir hanya menyisakan yang belum dibayar.
- [ ] Tidak ada DP lama yang masih menganggur di pemasok itu.
