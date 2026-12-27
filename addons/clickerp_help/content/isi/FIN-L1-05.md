## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan yang memegang pajak |
| **Dibantu oleh** | Staf SDM, untuk PPh 21 karyawan |
| **Dipakai saat** | Awal bulan, untuk pemotongan bulan sebelumnya |
| **Yang harus sudah ada** | Tagihan jasa dan sewa yang sudah dipotong PPh dan diposting |
| **Hasil akhir** | Rekap per jenis pajak yang siap disetor dan dilaporkan |

## 2. Skenario Lapangan

Bulan lalu ada tujuh tagihan jasa yang dipotong PPh. Dua di antaranya masih draf, dan satu dibuat di hari terakhir.

Yang disetor hanya lima. Dua pemasok menanyakan bukti potongnya, dan dendanya baru datang beberapa bulan kemudian.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Bukti Potong PPh**, lalu saring yang masih draf.
2. Buka **Laporan PPh**, isi **Dari** dan **Sampai** dengan bulan lalu, dan cetak **Rekap PPh per Jenis**. Mencetak tidak mengubah data apa pun.

## 4. Langkah Penyelesaian & Titik Estafet

1. Buka **Bukti Potong PPh** dan saring bulan lalu. Buka tiap yang masih draf, periksa pemasok, NPWP, dan objek pajaknya, lalu klik **Terbitkan**.
2. Buka **Laporan PPh**, isi **Dari** dan **Sampai**, lalu ambil **Rekap PPh per Jenis** dan **Daftar Bukti Potong**. Nyalakan **Sertakan Draf** sekali saja untuk memastikan tidak ada yang tertinggal.
3. Cocokkan totalnya dengan saldo utang PPh di pembukuan, lalu buat kode billing dan setor.
4. Laporkan di Coretax. Data mentahnya bisa diambil dengan **Ekspor XLSX** atau **Ekspor CSV** dari laporan yang sama.
5. Setelah nomor resminya terbit, isi lewat **Impor Nomor dari Coretax**, lalu kirim **Cetak PDF** ke tiap pemasok.

> **Estafet ke SDM:** PPh 21 karyawan dihitung di Payroll dan tidak masuk laporan ini. Minta angkanya di hari yang sama supaya disetor bersama.

## 5. Aturan & Guardrail di Balik Layar

- **Bukti potong lahir dari tagihannya.** Cara memotongnya ada di [bayar jasa dan potong PPh 23](/help/FIN-L2-02).
- **Yang masih draf tidak ikut dihitung** kecuali Anda memintanya.
- **Batas setor dan lapor tidak dijaga aplikasi.** Umumnya setor tanggal 15 dan lapor tanggal 20 bulan berikutnya. Pastikan ke konsultan pajak Anda, karena aturannya bisa berubah.
- **Nomor dari aplikasi bukan nomor resmi.** Yang sah untuk pemasok adalah nomor dari Coretax.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Totalnya beda dengan pembukuan | Ada bukti potong yang masih draf, atau jurnal yang dibuat manual | Cetak ulang dengan **Sertakan Draf**, lalu bandingkan barisnya |
| Tagihan bulan lalu baru datang sekarang | Pemasok terlambat mengirim | Tanyakan ke konsultan pajak, masuk masa mana. Jangan memundurkan tanggalnya sendiri |
| Pemasok tidak punya NPWP | Tarifnya bisa berbeda | Tanyakan dulu, lalu pilih objek pajak yang sesuai sebelum diterbitkan |
| Bukti potong terlanjur terbit dan salah | Objek pajak atau nilainya keliru | Klik **Batalkan**, lalu betulkan dari tagihannya |

## 7. Checklist Selesai dengan Benar

- [ ] Tidak ada bukti potong bulan lalu yang masih draf.
- [ ] Jumlah yang disetor sama dengan rekapnya.
- [ ] Bukti setor dan bukti lapor tersimpan di folder bulannya.
