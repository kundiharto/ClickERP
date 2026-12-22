# Product Intelligence Fase 7 — Analitik & Bantuan AI (`clickerp_pi_analytics`)

Dasbor yang menjelaskan angkanya sendiri. Setiap metrik menampilkan definisi, rumus, sumber, dan penanggung jawab; metrik tanpa sumber data tampil **Tidak tersedia**; saran selalu menyebut alasan dan sumber. Seluruh modul hanya membaca data Product Intelligence.

## 1. Menu (Produk Intelijen ▸ Analitik)
Permintaan · Sourcing · Komersial · Konten · Kehadiran Digital · Katalog Metrik

Setiap dasbor berisi kartu angka (klik angka → daftar datanya; klik tanda tanya → arti angka), saran, grafik 12 bulan, dan tabel rincian. Periode 30/90/180/365 hari; angka dibandingkan dengan periode sebelumnya yang sama panjang.

Tambahan di Product 360°: tren harga pemasok (tab Pemasok & Biaya) dan permintaan beserta prakiraannya (tab Komersial).

## 2. Katalog metrik
45 metrik (Permintaan 6 · Sourcing 7 · Komersial 14 · Konten 9 · Kehadiran Digital 9). Definisinya dikunci karena menyatu dengan kode perhitungannya; Admin Tata Kelola dapat menetapkan penanggung jawab, urutan, dan menyembunyikan metrik.

Empat keadaan kartu:
| Keadaan | Arti |
|---|---|
| angka | dihitung saat layar dibuka, dengan hak akses pengguna |
| Belum ada data | sumbernya ada, tetapi belum ada kejadian (mis. persentase tanpa pembagi). Bukan nol |
| Terbatas | peran pengguna tidak boleh melihat biaya/margin |
| Tidak tersedia | sumber datanya memang belum ada |

Yang **tidak tersedia** saat ini:
| Bidang | Metrik | Alasan |
|---|---|---|
| Komersial | Lama pembaruan harga | Sistem belum mencatat kapan sebuah masa berlaku mulai berstatus Segera Berakhir, sehingga lamanya tidak bisa dihitung dengan benar. |
| Komersial | Pengecualian dipakai | Fitur pengecualian kelayakan belum dibangun, sehingga belum ada yang bisa dihitung. |
| Konten | Pembaca konten | Analitik website belum terhubung. Sambungan ke Google Search Console dan Google Analytics direncanakan pada Fase 8. |
| Kehadiran Digital | Kunjungan halaman produk | Analitik website belum terhubung. Sambungan ke Google Search Console dan Google Analytics direncanakan pada Fase 8. |
| Kehadiran Digital | Posisi di hasil pencarian | Analitik website belum terhubung. Sambungan ke Google Search Console dan Google Analytics direncanakan pada Fase 8. |
| Kehadiran Digital | Inquiry dari halaman | Inquiry belum mencatat halaman asalnya, sehingga tidak bisa dihubungkan dengan halaman tertentu. |

## 3. Siapa melihat apa
| Bidang | Peran |
|---|---|
| Permintaan | PI — Penjualan, Purchasing, Admin Produk |
| Sourcing | peran yang boleh melihat harga beli (Purchasing, Finance, Penyetuju Harga, Admin Produk) |
| Komersial, Konten, Kehadiran | semua pengguna PI; margin tampil "Terbatas" bagi yang tidak berhak |

Peran yang tidak boleh melihat sumber datanya ditolak dengan pesan, bukan diberi angka nol. Pengecualian: jumlah **persetujuan menunggu** dan jumlah **penerimaan per pemasok** dihitung lintas hak; hanya jumlahnya yang terbaca.

## 4. Saran
| Bidang | Muncul bila |
|---|---|
| Permintaan | hal yang sama diminta ≥ 3 kali dan belum ada Discovery; produk sering diminta tetapi diblokir/belum punya penawaran |
| Sourcing | harga pemasok naik ≥ 10% setelah harga jual disetujui; Discovery lewat tenggat |
| Komersial | harga jual berakhir ≤ 14 hari dan masih ada permintaan berjalan; margin turun dibanding versi sebelumnya |
| Konten | konten perlu diperbarui; produk sering diminta tanpa konten |
| Kehadiran | halaman harus ditarik; halaman rusak; produk sering diminta tidak ada di website |

Ambang dapat diubah lewat parameter sistem: `clickerp_pi_analytics.min_requests` (3), `clickerp_pi_analytics.price_rise_pct` (10), `clickerp_pi_analytics.dossier_target` (80).

## 5. Prakiraan permintaan
Sumber: jumlah unit yang **diminta pelanggan lewat inquiry** (bukan penjualan), per bulan lengkap, paling jauh 24 bulan, dikonversi ke satuan produk. Bulan berjalan, inisiatif internal, dan inquiry batal tidak dihitung. Metode: tren linear, ditambah pola musiman bila ada dua tahun data (`clickerp_ai_native`).
- Kurang dari 3 bulan → "Data belum cukup", tanpa angka.
- Keyakinan *Tinggi* butuh ≥ 12 bulan dan galat ≤ 20%; lebih dari sepertiga bulan kosong → selalu *Rendah*.

## 6. Anomali
Dua pendeteksi baru pada mesin anomali yang ada (ambang belajar, umpan balik, pembisuan): **kutipan pemasok naik tak wajar** dan **margin penawaran janggal rendah**. Harga beli pesanan dan diskon penjualan sudah dideteksi `clickerp_ai_native`. Kedua jenis baru tersembunyi dari analis yang tidak boleh melihat biaya.

## 7. Alat AI (baca-saja)
`pi_search_products`, `pi_compare_specs`, `pi_supplier_summary` (perlu hak biaya), `pi_content_ideas`, `pi_metrics`, `pi_demand_forecast`. Berjalan dengan hak pengguna, menyertakan sumber, dan menyuruh asisten menyampaikan "tidak ada data" apa adanya. Tes menjalankan semuanya sambil menggagalkan setiap upaya menulis ke versi penawaran, masa berlaku, persetujuan, konten, dan produk.

## 8. Keputusan yang diambil saat membangun (koreksi bila keliru)
| # | Hal | Keputusan |
|---|---|---|
| 1 | Angka mengikuti hak akses | Dua orang dapat melihat angka berbeda; tertulis di layar |
| 2 | Pelanggaran kelayakan | Menghitung pemeriksaan "akan diblokir", termasuk saat mode amati |
| 3 | Perubahan harga pemasok | Hanya dibandingkan untuk pemasok, produk, mata uang, dan tingkat jumlah yang sama; kurs tidak ikut |
| 4 | Penurunan margin | Dibanding versi terakhir yang disetujui pada penawaran yang sama |
| 5 | Margin | Hanya versi yang disetujui; versi otomatis dari data lama dilewati dan jumlahnya disebutkan |
| 6 | Produk tampil | Ada URL halaman yang tidak rusak, atau publikasi yang masih tayang |
| 7 | Dependensi | `clickerp_studio` (Integration Matrix) tidak dipakai; dasbor memakai layar sendiri agar definisi dan status "tidak tersedia" selalu tampil |
| 8 | Bantuan AI menulis | Hanya ide konten; asisten tidak menyusun atau menyimpan tulisan |

## 9. Belum dibangun / keterbatasan
- Sambungan Google Search Console dan Google Analytics (Fase 8).
- Prakiraan dari data penjualan, promosi, dan proyek khusus.
- Ekspor dasbor dan pengiriman berkala lewat email.
- Permintaan tak terpenuhi digabung hanya bila tulisannya sama setelah dinormalkan; "pompa asam" dan "acid pump" terhitung terpisah.
- Angka dihitung langsung setiap kali layar dibuka; **kinerja pada data besar belum diukur**.
- Kualitas jawaban asisten dengan penyedia AI sungguhan belum diuji.

## 10. Uji di peramban
Dijalankan pada 2026-12-22 di salinan terpisah dengan data contoh, sebagai Administrator, ukuran layar desktop.

| Langkah | Hasil |
|---|---|
| Kelima dasbor dibuka dan berpindah lewat tab | tampil; judul ikut berganti |
| Tanda tanya pada kartu | definisi, rumus, sumber, penanggung jawab tampil |
| Klik angka "Permintaan tak terpenuhi" (3) | terbuka daftar berisi 3 baris yang sama, dengan tombol Minta Discovery |
| Saran, grafik, tabel perubahan harga, prakiraan | tampil sesuai data contoh |
| Katalog Metrik | 45 metrik, dikelompokkan per bidang |

Belum dicoba di peramban: peran selain Administrator, tab Product 360°, mengganti periode, tombol **Buka** pada saran, tampilan ponsel, tema gelap, dan percakapan asisten AI dengan penyedia sungguhan.

## 11. Hasil uji otomatis (2026-12-22)
`0 failed, 0 error(s)` dari **1.154 tes** (421 + 733): regresi penuh seluruh modul ClickERP pada pemasangan bersih, bahasa Indonesia, dijalankan dalam dua bagian bersamaan. Modul ini: 31 tes, ditambah 2 tes ujung ke ujung di `clickerp_roles`. Setelah itu metrik margin diperbaiki (+1 tes); yang diulang hanya tes modul ini, tes ujung ke ujungnya, dan uji asap tampilan: 38 tes, semua lulus.
