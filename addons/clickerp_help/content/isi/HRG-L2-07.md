## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Staf HR |
| **Dibantu oleh** | Setiap karyawan untuk slipnya sendiri |
| **Dipakai saat** | Setelah pay run disahkan |
| **Yang harus sudah ada** | Setiap karyawan punya akun |
| **Hasil akhir** | Semua karyawan memegang slipnya, dan tidak ada slip yang salah kirim |

## 2. Skenario Lapangan

Setiap akhir bulan HR mencetak 24 slip, mengganti nama berkasnya, lalu mengirimnya satu per satu. Sekali waktu slip seseorang terkirim ke rekan kerjanya.

## 3. Latihan Langsung di Data Sandbox 2026

1. Buka **Kepegawaian Saya**, lalu cari kartu **Slip Gaji**.
2. Klik salah satu periodenya dan lihat rinciannya.
3. Klik **Semua Slip** untuk melihat bulan-bulan sebelumnya.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Staf HR** memastikan pay run bulan itu sudah **Divalidasi**. Sejak saat itu slipnya bisa dibuka pemiliknya.

> **Estafet ke karyawan:** umumkan sekali bahwa slip bulan ini ada di **Kepegawaian Saya**.

2. **Karyawan** membuka **Kepegawaian Saya** dan mengklik periodenya di kartu **Slip Gaji**. Slipnya bisa dicetak sendiri.
3. **Staf HR** mengklik **Kirim Slip lewat Email** di pay run bila ada yang membutuhkan berkasnya. Pesan yang muncul menyebut siapa yang belum bisa dikirimi, beserta sebabnya.

## 5. Aturan & Guardrail di Balik Layar

- **Karyawan hanya melihat slipnya sendiri**, dan hanya yang sudah disahkan. Slip draf tidak tampil.
- **Berkas di email terkunci sandi.** Bawaannya tanggal lahir penerima, delapan angka tanpa spasi. Petunjuknya ada di emailnya.
- **Isi email tidak menyebut jumlah gaji.**
- **Kabar “Slip gaji sudah tersedia”** sampai ke pemiliknya di ClickERP bila aturan pengingatnya menyala.
- **Slip lama tetap bisa dibuka**, jadi karyawan tidak perlu meminta salinan ke HR.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| “…tanggal lahirnya belum diisi” | Sandi berkasnya tidak bisa dibuat | Isi tanggal lahirnya di data karyawan, lalu kirim lagi |
| Slip bulan ini belum tampil | Pay run-nya masih draf | Tunggu sampai disahkan |
| Karyawan tidak punya akun | Belum pernah diundang | Kirim lewat email dari pay run, atau undang akunnya dari data karyawan |

## 7. Checklist Selesai dengan Benar

- [ ] Pay run bulan itu sudah **Divalidasi**.
- [ ] Setiap karyawan bisa membuka slipnya sendiri.
- [ ] Nama yang disebut belum bisa dikirimi sudah ditindaklanjuti.
