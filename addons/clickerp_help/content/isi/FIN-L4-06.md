## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan atau Manajer Keuangan |
| **Dibantu oleh** | Direktur, yang memutuskan prioritasnya |
| **Dipakai saat** | Tiap Senin pagi, dan sebelum pembelian besar |
| **Yang harus sudah ada** | Mutasi bank yang sudah dicocokkan sampai kemarin |
| **Hasil akhir** | Satu lembar berisi perkiraan saldo empat minggu ke depan |

## 2. Skenario Lapangan

Penjualan bulan ini tertinggi sepanjang tahun. Tiga hari sebelum gajian, saldo bank ternyata tidak cukup.

Uangnya ada, tetapi masih berupa piutang. Dua tagihan pemasok baru saja dibayar lebih awal dari jatuh temponya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Analisis Arus Kas**, lalu lihat uang masuk dan keluar dua belas bulan terakhir.
2. Buka **Umur Hutang** dan jumlahkan yang jatuh tempo dalam 30 hari. Tidak ada data yang berubah.

## 4. Langkah Penyelesaian & Titik Estafet

1. Catat saldo semua rekening hari ini dari **Dashboard** akuntansi.
2. Buka **Umur Piutang**, lalu **Ekspor XLSX**. Bagi ke empat minggu menurut jatuh temponya.
3. **Kurangi dengan kebiasaan nyata.** Pelanggan yang biasanya terlambat dua minggu dipindahkan dua minggu ke belakang. Yang sudah macet tidak dihitung.
4. Buka **Umur Hutang**, lalu bagi dengan cara yang sama.
5. Tambahkan yang tidak ada di laporan: gaji, BPJS, pajak, angsuran, sewa, dan DP ke pemasok yang sudah dijanjikan.
6. Hitung saldo akhir tiap minggu. Tandai minggu yang di bawah batas aman, misalnya satu kali gaji sebulan.
7. Bila ada yang merah, putuskan hari itu: tagih lebih awal, minta DP, geser pembayaran, atau tunda pembelian.

> **Estafet ke Penjualan dan Pembelian:** beri nama pelanggan yang harus ditagih dan pembelian yang ditunda, bukan hanya angkanya.

## 5. Aturan & Guardrail di Balik Layar

- **Aplikasi belum membuat prakiraannya sendiri.** Laporan arus kas dan analisisnya hanya memperlihatkan yang sudah terjadi.
- **Laba bukan uang.** Faktur menambah laba saat diterbitkan, sedangkan uangnya datang saat dibayar.
- **Bayar pada jatuh temponya,** bukan saat tagihannya datang, kecuali ada potongan.
- **Angkanya hanya sebaik pencocokan banknya.** Mutasi yang belum dicocokkan membuat piutang tampak lebih besar.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Perkiraannya selalu terlalu bagus | Piutang dianggap masuk tepat waktu | Pakai rata-rata keterlambatan tiap pelanggan |
| Satu pelanggan menentukan semuanya | Piutangnya terlalu besar di satu tempat | Buat dua versi: bila ia membayar, dan bila tidak |
| THR atau pajak tahunan terlupa | Tidak muncul di Umur Hutang | Simpan daftar kewajiban tahunan dan salin tiap menyusun |
| Harus meminjam | Kekurangannya lebih dari sebulan | Siapkan dari sekarang. Bank butuh waktu, dan meminta [data yang sama dengan auditor](/help/MGT-L4-10) |

## 7. Checklist Selesai dengan Benar

- [ ] Ada satu angka saldo perkiraan untuk tiap minggu.
- [ ] Minggu yang kurang sudah punya keputusan dan penanggung jawab.
- [ ] Perkiraan minggu lalu dibandingkan dengan kenyataannya.
