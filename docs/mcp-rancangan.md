# Rancangan: Sambungan Aplikasi AI (`clickerp_mcp`)

Status: **disetujui dan dibangun**. Disusun 23 Desember 2026. Cara pakai: [mcp.md](mcp.md).

## Tujuan
Pengguna dapat bertanya dan meminta pekerjaan ClickERP dari aplikasi AI yang sudah mereka pakai, dengan hak akses mereka sendiri. Setiap perubahan tetap disetujui manusia di layar ClickERP.

**Gagal walau secara teknis jalan, bila:** AI bisa mengubah data tanpa persetujuan; modal, margin, gaji, atau rahasia bocor; pengguna tidak bisa mencabut akses sendiri; atau ada mesin alat, persetujuan, dan log kedua.

**Tidak dikerjakan:** hapus data, unggah berkas, kirim email/WhatsApp, memanggil metode bebas, dan mode otomatis tanpa persetujuan lewat MCP.

## Pilihan pendekatan
| Pilihan | Kelebihan | Kekurangan |
|---|---|---|
| **A. Modul di dalam ClickERP (disarankan)** | Memakai alat, usulan, dan log yang ada; hak pengguna berlaku langsung; satu pemasangan | Protokol dan masuk OAuth ditulis dan dirawat sendiri |
| B. Program perantara terpisah | Bisa memakai pustaka MCP resmi | Layanan tambahan, menyimpan kunci pengguna, dan pagar keamanan harus ditiru di luar |
| C. Memakai modul berbayar lalu menambalnya | Cepat mulai | Lisensi tidak cocok dengan repo publik; mesin alat dan log menjadi dua |

## Cara kerja
```
Aplikasi AI ──► /mcp ──► Koneksi (siapa, cakupan, masih berlaku?) ──► pagar kolom ──► alat clickerp_ai
                                                                          │
                     baca: hasil langsung ◄──────────────────────────────┤
                     ubah: usulan ──► pengguna menyetujui di ClickERP ──► dijalankan
```

## Bagian
### 1. Pintu `/mcp`
- Satu alamat, tanpa sesi. Mendukung revisi 2026-07-28 (`server/discover`, header wajib, kode galat baru) dan dua revisi sebelumnya (`initialize`) agar aplikasi lama tetap tersambung.
- Memeriksa asal peramban sejak awal, membatasi ukuran permintaan, dan tidak menerima cookie login atau kata sandi.
- Mati secara bawaan; Administrator menyalakannya.

### 2. Koneksi (`clickerp.mcp.connection`)
- Satu koneksi = satu pengguna + satu aplikasi + cakupan + masa berlaku. Kunci acak ditampilkan sekali; yang disimpan hanya sidiknya. Kunci ini tidak berlaku di pintu lain.
- Masa berlaku bawaan 90 hari. Pengguna mencabut koneksinya sendiri; Administrator mencabut milik siapa pun. Berlaku pada permintaan berikutnya, begitu pula bila pengguna dinonaktifkan atau grupnya dicabut.
- Grup baru **Pengguna Sambungan AI**. Tidak otomatis untuk siapa pun, termasuk Administrator.

### 3. Cakupan
| Pilihan di layar | Bawaan |
|---|---|
| Penjualan & pelanggan, Stok & pembelian, Keuangan, Produk, Layanan pelanggan | Dipilih pengguna; hanya yang memang boleh ia buka |
| Boleh mengusulkan perubahan | Mati |
| Tampilkan modal & margin (hanya untuk pemegang hak biaya) | Mati |
| Pencarian data bebas (alat tingkat lanjut) | Mati |

Gaji tidak pernah tersedia lewat pintu ini. Alat baru dari modul lain tidak otomatis terbuka; harus didaftarkan ke satu cakupan.

### 4. Pagar kolom (di `clickerp_ai`, berlaku juga untuk chat)
Nama kolom diperiksa di semua tempat: kolom, saringan, urutan, pengelompokan, jumlah, dan jalur bertitik. Rahasia dan model terblokir selalu ditolak. Kolom modal dan margin ditolak bagi yang tidak memegang hak biaya. Modul lain mendaftarkan kolom pekanya sendiri.

### 5. Alat
- **Dipakai ulang:** laporan keuangan, prakiraan penjualan dan arus kas, jangkauan stok, kebiasaan bayar, anomali, alat Product Intelligence.
- **Baru:** `ringkasan_pelanggan`, `piutang_jatuh_tempo`, `cek_stok`, `ringkasan_penjualan`, `pekerjaan_hari_ini` (dari Insight), `usulkan_penawaran` (harga selalu dihitung ClickERP, bukan AI), `status_usulan`.
- **Tidak dibuka:** alat Studio, termasuk yang menulis langsung.
- Hasil terstruktur, menyebut sumber, dan memisahkan isi data dari keterangan sistem.

### 6. Usulan
Memakai `clickerp.ai.action` yang ada. AI menerima nomor dan tautan usulan; persetujuan hanya di layar ClickERP dan tidak tersedia sebagai alat. Usulan kedaluwarsa setelah 7 hari dan ditolak bila datanya sudah berubah. Percakapan dari luar ditandai agar tidak menyerobot jendela chat.

### 7. Log dan batas
- Memakai `clickerp.ai.log`, ditambah koneksi, alamat IP, dan lama proses. Tidak bisa dimatikan; disimpan 365 hari. Argumen dipangkas dan kolom peka disamarkan.
- Batas bawaan 60 permintaan per menit dan 2.000 per hari per koneksi, dihitung di database sehingga berlaku di semua proses.
- Pemilik diberi tahu saat ada koneksi baru, dan koneksi dijeda bila banyak permintaan ditolak berturut-turut.

### 8. Masuk lewat peramban (OAuth)
Untuk aplikasi AI di web. Pengguna masuk ke ClickERP, melihat layar izin dengan pilihan cakupan yang sama, lalu menyetujui. PKCE wajib, token 1 jam, token pembaru berputar. Aplikasi dikenali lewat dokumen identitas (cara yang dianjurkan) atau didaftarkan Administrator; pendaftaran bebas mati secara bawaan. Ditulis tanpa pustaka tambahan.

## Layar
```
AI ▸ Aplikasi Tersambung
┌──────────────────────────────────────────────────────────┐
│ [+ Sambungkan Aplikasi]                                  │
│ Aplikasi laptop   Baca + usulkan   dipakai 5 menit lalu  │
│                              [Riwayat] [Cabut Akses]     │
│ 2 usulan menunggu keputusan Anda             [Tinjau]    │
└──────────────────────────────────────────────────────────┘
Sambungkan: 1 Pilih aplikasi → 2 Pilih cakupan → 3 Salin pengaturan → 4 Uji
```
Isian wajib hanya nama dan cakupan. Panduan layar mengikuti `STANDAR_PANDUAN_PENGGUNA.md`.

## Tahapan
| Tahap | Isi | Selesai bila |
|---|---|---|
| 1. Fondasi baca | Pagar kolom, pintu, koneksi dengan kunci, cakupan, alat baca, log, batas, layar, cabut akses | Klien MCP lokal membaca data sesuai hak; tes boleh dan tidak boleh lulus |
| 2. Usulan | Mengusulkan perubahan dan penawaran, layar persetujuan, kedaluwarsa | Tidak ada data berubah sebelum disetujui |
| 3. Masuk lewat peramban | OAuth, layar izin, aplikasi terdaftar | Alur penuh lulus dengan klien uji lokal |
| 4. Penutup | Dokumentasi, pasang di database kosong, regresi modul terkait, uji peramban | Laporan akhir; pengguna memutuskan commit dan pemasangan |

## Batas yang diketahui
- Aplikasi AI berbasis web hanya bisa tersambung bila ClickERP punya alamat HTTPS publik. Server harian saat ini hanya terbuka di komputer sendiri, jadi sementara hanya aplikasi di komputer itu yang bisa dipakai.
- Data yang dibaca akan dikirim ke penyedia aplikasi AI milik pengguna. Layar sambungan menyatakannya dengan jelas.
- Perintah jahat di dalam data tidak bisa dicegah sepenuhnya. Karena itu akibatnya dibatasi: tidak ada tindakan keluar dan semua perubahan butuh persetujuan.
- `clickerp_roles/security/roles.xml` sedang dikerjakan sesi lain. Grup baru tidak dimasukkan ke paket peran sampai pekerjaan itu selesai.
