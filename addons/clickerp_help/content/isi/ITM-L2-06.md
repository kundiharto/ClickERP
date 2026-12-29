## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Sales atau CS yang menerima permintaannya |
| **Dibantu oleh** | Pengelola WhatsApp, untuk larangan semua pesan |
| **Dipakai saat** | Pelanggan meminta tidak dikirimi pesan lagi |
| **Yang harus sudah ada** | Nomor WhatsApp pelanggannya, dan maksud permintaannya |
| **Hasil akhir** | Nomornya tercatat, dan pesan yang dilarang tidak bisa dikirim |

## 2. Skenario Lapangan

Seorang pelanggan menulis ke salesnya, "tolong jangan kirim promo lagi". Salesnya mengiakan.

Minggu depannya promosi tetap masuk. Pelanggan itu memblokir dan melaporkan nomornya. Beberapa laporan seperti itu bisa membuat nomor perusahaan dibatasi.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Permintaan STOP** dan baca kolom sumbernya: ada yang dari balasan pelanggan, ada yang dicatat staf.
2. Klik **Baru** untuk melihat isiannya, lalu keluar tanpa menyimpan.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Sales atau CS:** tanyakan maksudnya dengan sopan. Yang tidak diinginkan promosinya saja, atau semua pesan?
2. **Hanya promosi:** buka kontaknya, klik **Catat Permintaan Berhenti** di bawah nomor teleponnya, lalu konfirmasi. Selesai. Penawaran, tagihan, dan info pengiriman tetap bisa dikirim.

> **Estafet ke pengelola WhatsApp,** hanya bila pelanggan tidak mau dihubungi sama sekali: kirim nomornya hari itu juga.

3. **Pengelola:** buka **Permintaan STOP**, cari nomornya, lalu nyalakan **Jangan Hubungi Sama Sekali**. Setelah itu, pakai email atau telepon untuk urusan pesanannya.

## 5. Aturan & Guardrail di Balik Layar

- **Balasan STOP dari pelanggan tercatat sendiri** bila WhatsApp sudah tersambung ke OmniCRM.
- **Siapa pun yang bisa membuka kontaknya boleh mencatat, tetapi hanya pengelola WhatsApp yang bisa mencabut.** Nama pencatatnya tersimpan.
- **Larangannya berlaku untuk semua nomor kontak itu.** Kontak lain dengan nomor yang sama ikut tertanda.
- **Larangan yang dicatat staf tidak bisa dicabut dari luar aplikasi.**
- **Yang dijaga hanya pesan yang dikirim lewat aplikasi.** HP pribadi sales tetap bisa mengirim, jadi orangnya harus diberi tahu.
- **Setiap perubahan tercatat** beserta waktu dan orangnya, sebagai bukti bila ada keluhan.
- **Email diatur terpisah.** Berhenti di WhatsApp tidak menghentikan email promosi.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Pelanggan punya dua nomor | Hanya satu yang dicatat | Catat keduanya |
| Sales tidak bisa mengirim penawaran | Nomornya bertanda **Jangan Hubungi Sama Sekali** | Kirim lewat email. Jangan mematikan tandanya tanpa permintaan pelanggan |
| Pelanggan berubah pikiran | Ingin menerima info lagi | Minta pernyataannya secara tertulis. Pengelola WhatsApp mematikan tandanya dan tulis alasannya di catatan |
| Promosi sedang antre dikirim saat permintaannya datang | Belum semua terkirim | Catat nomornya segera, lalu periksa apakah promosinya masih menunggu persetujuan |

## 7. Checklist Selesai dengan Benar

- [ ] Nomornya tampil di **Permintaan STOP** dengan tanda yang benar.
- [ ] Salesnya sudah tahu dan tidak mengirim dari HP pribadi.
