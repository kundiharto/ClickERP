## 1. Kartu Identitas

| | |
|---|---|
| **Dikerjakan oleh** | Akuntan atau staf keuangan |
| **Dibantu oleh** | Administrator, yang menyalakannya sekali |
| **Dipakai saat** | Tagihan pemasok datang sebagai PDF |
| **Yang harus sudah ada** | **Digitalisasi Dokumen** di pengaturan Akuntansi tidak dimatikan |
| **Hasil akhir** | Tagihan draf yang sebagian isinya sudah terisi dan sudah diperiksa |

## 2. Skenario Lapangan

Tiap minggu ada puluhan PDF tagihan di kotak masuk. Semuanya diketik ulang satu per satu.

Satu nomor faktur tertukar angkanya. Pemasok menagih lagi, dan tidak ada yang bisa menemukannya di sistem.

## 3. Latihan Langsung di Data Sandbox 2026

1. Ambil satu PDF tagihan yang teksnya bisa disorot dan disalin.
2. Buka **Tagihan**, seret PDF itu ke daftarnya. Terbentuk satu tagihan draf dengan PDF di sampingnya.
3. Hapus drafnya setelah selesai mencoba.

## 4. Langkah Penyelesaian & Titik Estafet

1. **Sekali di awal:** administrator membuka pengaturan Akuntansi dan memeriksa **Digitalisasi Dokumen**. Pilih **Digitalisasi manual (atas permintaan)**, supaya Anda yang menentukan kapan dibaca.
2. Seret PDF-nya ke daftar **Tagihan**, atau klik **Unggah**.
3. Buka drafnya, lalu klik **Digitalisasi Dokumen**. Nomor, tanggal, dan jatuh tempo yang ditemukan langsung terisi.
4. **Bandingkan dengan PDF di sampingnya.** Isi sendiri yang masih kosong, terutama pemasok yang belum terdaftar dan rincian barangnya.
5. Lanjutkan seperti biasa: kaitkan dengan order pembeliannya, lalu ikuti [mencocokkan tagihan dengan barang yang datang](/help/FIN-L1-01).

## 5. Aturan & Guardrail di Balik Layar

- **Hasil bacanya hanya mengisi draf,** dan layarnya menyebut isian mana yang harus dicocokkan sebelum diposting.
- **Bila penyedia AI perusahaan aktif, dokumennya dikirim ke sana.** Tanpa itu, PDF berteks dibaca di server sendiri.
- **Foto dan hasil pindai hanya bisa dibaca dengan AI.** Bila belum disetel, ketik sendiri.
- **Tagihan kembar tetap diperingatkan** dari pemasok dan nomornya, jadi pastikan nomornya benar.

## 6. Jebakan Umum & Rencana Darurat (Fallback)

| Yang terjadi | Penyebab | Yang dilakukan |
|---|---|---|
| Muncul pesan dinonaktifkan di Pengaturan Akuntansi | Pilihannya **Jangan digitalisasi** | Minta administrator menyalakannya, seperti di langkah 1 |
| Pemasoknya tetap kosong | Namanya di PDF belum ada di kontak | Pilih sendiri, atau buat kontaknya dulu |
| Muncul pesan tidak punya teks yang bisa dibaca | PDF-nya hasil pindai, dan AI belum disetel | Ketik sendiri, atau minta pemasok mengirim PDF aslinya |
| Barisnya kosong atau hanya satu | Tabel di PDF-nya tidak terbaca | Ambil barangnya dari order pembelian, bukan dari PDF |
| Tanggalnya tertukar bulan dan hari | Pemasok luar menulis bulan lebih dulu | Betulkan sendiri. Selalu periksa tanggal dari pemasok luar negeri |

## 7. Checklist Selesai dengan Benar

- [ ] Nomor tagihan di layar sama persis dengan di PDF.
- [ ] Tanggal jatuh temponya sudah diperiksa.
- [ ] PDF aslinya terlampir di tagihannya.
