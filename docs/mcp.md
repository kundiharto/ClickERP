# Sambungan Aplikasi AI (`clickerp_mcp`)

[← Pusat Dokumentasi](README.md)

Menyambungkan aplikasi AI yang sudah Anda pakai (terminal, desktop, editor kode, atau web) ke ClickERP lewat Model Context Protocol (MCP). Aplikasi itu bekerja dengan **hak akses Anda sendiri**, hanya membaca, dan setiap perubahan menunggu persetujuan Anda di ClickERP.

> **Sebelum mulai:** data yang dibaca aplikasi AI terkirim ke penyedia aplikasi tersebut. Buka hanya bidang yang Anda perlukan.

## Menyalakan (Administrator)

1. Buka **AI ▸ Pengaturan Sambungan**, isi **Alamat ClickERP**, lalu nyalakan sambungan. Alamat wajib HTTPS, kecuali `http://localhost` untuk pemakaian di komputer server saja.
2. Beri grup **Pengguna Sambungan AI** kepada orang yang boleh menyambungkan aplikasi. Grup ini sengaja tidak dimiliki siapa pun secara otomatis, termasuk Administrator dan paket peran.
3. Untuk aplikasi AI di web, nyalakan juga **Izinkan masuk lewat peramban**. ClickERP harus punya alamat HTTPS publik.

## Menyambungkan (pengguna)

1. Buka **AI ▸ Aplikasi Tersambung ▸ Sambungkan Aplikasi**.
2. Pilih jenis aplikasi dan bidang data yang boleh dibaca.
3. Salin pengaturan siap tempel ke aplikasi AI Anda. Kunci hanya tampil sekali.
4. Coba tanyakan: “Apa yang harus saya kerjakan hari ini di ClickERP?”

Aplikasi AI di web tidak memakai kunci: tempel **Alamat Sambungan** di aplikasinya, lalu setujui di layar ClickERP yang muncul.

## Yang bisa dibuka

| Bidang | Alat |
|---|---|
| Penjualan & pelanggan (bawaan) | Ringkasan pelanggan, ringkasan penjualan, usulan draf penawaran |
| Stok & pembelian | Cek stok, perkiraan stok habis |
| Keuangan | Piutang jatuh tempo, laporan keuangan, prakiraan arus kas, kebiasaan bayar, anomali |
| Produk | Pencarian, perbandingan, ide konten, permintaan, dan angka Product Intelligence |
| Layanan pelanggan | Tiket terbuka |
| Selalu ada | Pekerjaan hari ini |

Tambahan yang mati secara bawaan: **Boleh mengusulkan perubahan**, **Tampilkan modal & margin**, dan **Pencarian data bebas**. Alat hanya muncul bila modulnya terpasang dan pengguna memang berhak membuka datanya. Alat baru dari modul lain tidak otomatis terbuka; harus didaftarkan di `models/catalog.py`.

## Perubahan data

AI tidak punya alat untuk mengubah data. Alat “usulkan” hanya membuat usulan di **AI ▸ Usulan Tindakan**, yang dijalankan dengan hak pengguna setelah ia menekan **Setujui**. Usulan ditutup bila datanya sudah berubah sejak diusulkan atau lebih tua dari 7 hari. Harga pada draf penawaran selalu dihitung ClickERP, bukan ditentukan AI. Menghapus data dan mengirim email atau WhatsApp tidak tersedia.

## Mengawasi dan mencabut

- **Riwayat** mencatat setiap permintaan: alat, isi, hasil, alamat IP, dan lamanya. Kata sandi dan kunci disamarkan. Hanya terbaca pemilik dan Administrator, disimpan 365 hari.
- **Cabut Akses** berlaku seketika dan menutup usulan yang belum diputuskan. Administrator dapat mencabut koneksi siapa pun.
- Koneksi berakhir setelah 90 hari (paling lama 365), dan dijeda otomatis setelah 20 permintaan berturut-turut ditolak.
- Batas bawaan 60 permintaan per menit dan 2.000 per hari untuk tiap koneksi.

## Yang selalu tertutup

Data karyawan, slip gaji, jurnal gaji, dan pembayaran ke karyawan; pengguna, hak akses, dan pengaturan sistem; kolom kata sandi, kunci, dan token. Pada laporan per mitra, baris karyawan dan jumlah totalnya disamarkan. Modal dan margin hanya terbuka bila penggunanya berhak **dan** pilihannya dicentang; tanpa itu, pembelian, tagihan pemasok, dan jurnal persediaan juga tertutup.

**Pencarian data bebas** hanya membuka jenis data yang sudah diperiksa (kontak, produk, penjualan, faktur, stok, proyek, dan tiket), bukan semua tabel. Kolom tertutup juga tidak bisa dipakai menyaring, mengurutkan, atau menghitung, sehingga isinya tidak bisa ditebak.

Pagar kolom ini berada di `clickerp_ai`, jadi berlaku juga untuk chat AI dan Studio. Akibatnya, Administrator tanpa grup **PI — Boleh Melihat Harga Beli & Margin** tidak lagi melihat modal dan margin di sana.

## Batas yang perlu diketahui

- Laporan laba rugi memuat laba perusahaan secara keseluruhan, dan total beban gaji terlihat pada akunnya. Jangan centang **Keuangan** bila ini tidak boleh keluar.
- Data yang dibaca adalah milik perusahaan bawaan pengguna.
- Teks di dalam data (catatan pelanggan, isi tiket) dapat memuat kalimat yang mencoba memerintah AI. ClickERP membatasi akibatnya lewat cakupan dan persetujuan, tetapi tidak dapat mencegah AI terpengaruh. Baca isi usulan sebelum menyetujui.
- Data yang sudah terkirim ke penyedia AI tidak dapat ditarik kembali dengan mencabut akses.

## Untuk pengembang

- Satu alamat `POST /mcp`, tanpa sesi. Mendukung revisi MCP 2026-07-28 dan revisi lama yang memakai `initialize`.
- Masuk lewat peramban: OAuth 2.1 dengan PKCE S256, kode sekali pakai 2 menit, token akses 1 jam, token pembaruan berputar dengan deteksi pakai ulang, metadata RFC 9728 dan RFC 8414, dan dokumen identitas aplikasi. Pendaftaran mandiri aplikasi mati secara bawaan.
- Kunci disimpan hanya sebagai sidik SHA-256 dan tidak berlaku untuk pintu API lain.
- Menambah alat: daftarkan dengan `register_tool`, lalu tulis nama, bidang, dan model yang dibutuhkan di `CATALOG`. Bila memakai proxy, pastikan header `Authorization` diteruskan.
- Membuka model untuk pencarian bebas: tambahkan ke `EXTERNAL_MODELS` di `clickerp_ai/models/ai_tools.py` setelah memeriksa kolomnya. Rekomendasi Insight yang boleh keluar ada di `OPEN_INSIGHTS`.
- Tes: `--test-tags clickerp_mcp`. Rancangan: [mcp-rancangan.md](mcp-rancangan.md).
