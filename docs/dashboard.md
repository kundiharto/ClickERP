# Dashboard Utama (`clickerp_dashboard`) dan Design System (`clickerp_theme`)

Halaman pertama setelah masuk (**Ringkasan**, `/odoo/ringkasan`), ditambah sidebar permanen untuk seluruh aplikasi. Modul ini **hanya lapisan tampilan**: tidak ada tabel baru, angka tersimpan, data contoh, atau rumus tandingan.

## Sudut pandang

| Sudut pandang | Tampil bila pengguna berhak atas |
|---|---|
| Perusahaan | semua dokumen penjualan **dan** akuntansi |
| Penjualan, Keuangan, Pembelian, Gudang, SDM | modul bidangnya |
| Ruang Kerja Saya | semua pengguna internal |

Daftarnya ada di `models/dashboard.py` (`VIEWS`). Sudut pandang yang tidak berhak tidak dikirim server, bukan disembunyikan di layar.

## Dari mana angkanya

- Pendapatan: `account.invoice.report` (nota kredit mengurangi). Penjualan: `sale.report`. Pembelian: `purchase.report`. Arus Pembayaran Bersih: `account.payment`. Lainnya: dokumen aslinya.
- Perlu Perhatian: `clickerp_insights`. Persetujuan: `clickerp_approvals`. Pengecualian dan rekomendasi tidak dihitung ulang di sini.
- Semua angka dihitung dengan hak akses pengguna, perusahaan aktif, dan zona waktu pengguna. `sudo` hanya dipakai untuk nama pada dokumen yang memang terbaca (mis. nama tim) dan hitungan pesan milik pengguna sendiri.
- Tiap angka membawa aksi dengan **domain yang sama**, jadi mengekliknya membuka laporan atau dokumen dengan jumlah yang sama. Ikon ⓘ menyebut sumbernya.
- Pembanding memakai jumlah hari yang sama: 1–22 Desember dibandingkan 1–22 November. Tanpa pembanding, persentase tidak ditampilkan.
- KPI posisi (mis. Operasi Aktif, Piutang) adalah keadaan saat ini. Garis kecilnya menunjukkan dokumen baru, bukan riwayat posisi, karena Odoo tidak menyimpan riwayat itu.

## Grafik

| Kartu | Isi | Sumber |
|---|---|---|
| Perkiraan Pendapatan | 12 bulan terakhir dan perkiraan 6 bulan ke depan | analisis faktur |
| Target Tahun Ini | penjualan bersih dibanding target tahun berjalan | Laporan Penjualan |
| Komposisi | bagian tiap kategori, tim, atau sumber pelanggan | analisis faktur, penjualan, pembelian |
| Inquiry sampai Lunas | Inquiry yang masuk pada rentang itu, diikuti sampai lunas | Inquiry, penawaran, pesanan, faktur |
| Pengiriman per Provinsi | jumlah pengiriman selesai menurut alamat kirimnya | transfer gudang |
| Pesanan Setahun, Jam Ramai Pesanan | kepadatan pesanan per hari dan per jam | pesanan penjualan |
| Alur Barang | dari pemasok, lewat gudang, ke pulau tujuan | transfer gudang |
| Nilai Tim | nilai periode terakhir dibanding sebelumnya | Kinerja Kerja |

- **Perkiraan bukan janji.** Garisnya mengikuti kecenderungan bulan-bulan lalu tanpa AI: satu bulan yang luar biasa tidak membelokkannya, dan rentang di sekitarnya melebar makin jauh ke depan. Pengaruh musim belum diperhitungkan. Kurang dari empat bulan data, perkiraannya tidak ditampilkan. Rumusnya di `models/forecast.py`.
- Kategori yang terlalu banyak dinaikkan ke induknya supaya pembagiannya terbaca. Kliknya tetap membuka semua dokumen di bawahnya.
- Setiap grafik punya tombol tabel untuk membaca angkanya.
- Grafik bergerak sekali saat pertama terlihat, sekitar dua detik. Geraknya dilewati bila perangkat diatur untuk mengurangi gerakan, atau bila terukur tersendat; yang terakhir berlaku sampai tab ditutup.

## Mengatur kartu

Klik **Atur kartu**, lalu seret kartunya, geser lewat panah, atau sembunyikan dengan silang. Susunannya tersimpan per orang dan per sudut pandang (`res.users.settings.dashboard_cards`). **Susunan bawaan** mengembalikannya. Kartu baru dari pembaruan muncul di belakang susunan yang tersimpan.

## Keadaan widget

| Status server | Tampilan |
|---|---|
| (belum ada) | kerangka memuat |
| `ok` | isi |
| `empty` | pesan kosong beserta saran |
| `error` | pesan singkat dan tombol **Coba lagi**; rincian teknis hanya di log server |
| `unavailable` | modul tidak terpasang atau pengguna tidak berhak; kartunya tidak ditampilkan |

Sapaan dan pencarian baru dipindahkan ke navbar setelah navbar mengabarkan dirinya siap (`CLICKERP:NAVBAR-READY`), karena sepulang dari layar penuh dashboard dipasang lebih dulu.

Tiap widget berjalan dalam savepoint sendiri, sehingga satu yang gagal tidak menjatuhkan yang lain.

## Menambah widget

1. Tulis fungsi `(env, ctx)` di `models/widgets_*.py` dengan dekorator `@widget(...)`: judul, sumber, dan model yang wajib dapat dibaca. Periode tersedia lewat `ctx.series()` dan `ctx.current()`.
2. Kembalikan aksi dari `act_list()` dengan domain yang sama seperti angkanya.
3. Masukkan kodenya ke `VIEWS`. Kartu bergambar juga butuh penggambarnya di `static/src/charts/visuals.js` (`build` dan `table`).
4. Menu aplikasi baru: tambah ikon dan kelompoknya di `static/src/sidebar/menu_map.js`. Menu yang tidak terdaftar tetap muncul di kelompok umum.

## Design system

- Token warna, jarak, dan radius `--ck-*` ada di `clickerp_theme/static/src/scss/tokens.scss`; pasangan gelapnya di `tokens_dark_values.scss`. **Pakai token, jangan menulis hex** di modul baru, supaya tema gelap ikut benar.
- Tema gelap: tombol bulan di bilah atas, atau menu profil ▸ **Tema gelap** (cookie `color_scheme`, per peramban).
- Ringkasan, Insights, dan Laporan Penjualan memakai latar dan kartu yang sama dengan layar lain. Yang khusus hanya warna grafiknya (`tokens_neu.scss`), yang dinyalakan layar lewat `useNeu()` dari `theme/neu.js`. Urutan lima warnanya sudah diperiksa untuk buta warna, jadi jangan diacak.
- Halaman masuk, daftar, dan atur ulang kata sandi (`login.scss`, `views/login_templates.xml`) mengikuti tema yang sama, termasuk gelap. Gayanya terkurung di `.ck-login`; halaman portal pelanggan tidak berubah.
- Huruf Inter dan ikon Lucide disimpan lokal, tanpa CDN.
- Grafik adalah SVG buatan sendiri di `static/src/charts`, dengan tooltip, navigasi panah, dan tabel data.

## Keterbatasan

- `clickerp_pi_dossier`, `clickerp_pi_analytics`, dan `clickerp_spreadsheet` masih memakai warna tetap, jadi sebagian bagiannya tetap terang di tema gelap.
- Bahasa antarmuka dashboard hanya Indonesia.
- Peta memakai nama provinsi di alamat kirim. Pengiriman tanpa provinsi Indonesia dihitung terpisah di tabelnya.
- Kinerja pada data besar belum diukur.
