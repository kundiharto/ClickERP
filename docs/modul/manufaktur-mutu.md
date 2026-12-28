# Manufaktur dan Mutu

Merencanakan, mengerjakan, dan mengawasi produksi. Untuk pemindaian stok, lihat [Barcode](../barcode.md).

[← Kembali ke README](../../README.md) · [Semua dokumen](../README.md) · [Tutorial langkah demi langkah](../../tutorial/README.md)

| Modul | Kegunaan |
|---|---|
| [Shop Floor](#shop-floor) | Layar kerja untuk operator produksi. |
| [Jadwal produksi](#jadwal-produksi) | Jadwal work order per work center dalam tampilan Gantt. |
| [Jadwal induk produksi](#jadwal-induk-produksi) | Merencanakan pasokan per periode dari ramalan dan kebutuhan nyata. |
| [Panel kontrol manufaktur](#panel-kontrol-manufaktur) | Keadaan produksi dalam satu layar. |
| [Perubahan teknik (PLM)](#perubahan-teknik-plm) | Mengubah BoM lewat perubahan teknik (ECO) yang disetujui. |
| [Mutu](#mutu) | Pemeriksaan mutu saat penerimaan dan produksi. |
| [Nomor seri](#nomor-seri) | Memilih kapan nomor seri diminta, dan untuk barang apa. |

## Shop Floor

`clickerp_mrp_shopfloor` — Layar kerja untuk operator produksi.

**Letak:** Manufaktur ▸ Operasi ▸ Shop Floor

**Cara memakai**

1. Operator masuk dengan PIN dan memilih work center.
2. Buka work order, ikuti langkahnya, dan jalankan timer.
3. Catat hasil atau hambatan, lalu selesaikan.

**Kemampuan**

- Instruksi kerja bertahap
- Timer dan pencatatan hasil
- Langkah dapat disalin dari operasi lain
- **Minta Perawatan** dari kartu pekerjaan: pilih alatnya, lampirkan foto, dan blokir pusat kerjanya dalam satu simpan. Permintaan yang masih terbuka untuk alat yang sama tidak digandakan
- **Catat Lot** untuk komponen bernomor seri atau lot: nomor yang dipasang menggantikan nomor yang dipesankan, jadi stok berkurang tepat sebanyak yang dipakai. Nomor yang keliru bisa dilepas selama produksi belum ditutup
- Nomor komponen yang tidak ada di stok ditolak, dan nomor tersedia yang mirip ditawarkan. Manajer Produksi bisa tetap mencatatnya dengan alasan. Supaya semua operator boleh, nyalakan **Buat Nomor Seri/Lot Baru untuk Komponen** di tipe operasi manufaktur

**Batasan saat ini**

- Pemindaian memakai alat pemindai, belum kamera ponsel.
- Daftar alat di **Minta Perawatan** terisi setelah **Pusat Kerja** diisi di data peralatannya.
- Menyelesaikan permintaan perawatan tidak membuka blokirnya. Klik **Buka blokir** di kartunya.
- Catat Lot baru diuji dengan data contoh, belum dengan produksi nyata.

## Jadwal produksi

`clickerp_mrp_planning` — Jadwal work order per work center dalam tampilan Gantt.

**Letak:** Manufaktur ▸ Perencanaan ▸ Jadwal Produksi (Gantt)

**Cara memakai**

1. Pilih rentang hari, minggu, atau bulan.
2. Seret work order ke waktu atau work center lain.
3. Pakai penjadwalan otomatis atau **Selesaikan Bentrok**.

**Kemampuan**

- Deteksi bentrok dan keterlambatan
- Penjadwalan maju dan mundur dari tenggat
- Beban work center

**Batasan saat ini**

- Garis ketergantungan antarpekerjaan belum ditampilkan.

## Jadwal induk produksi

`clickerp_mrp_mps` — Merencanakan pasokan per periode dari ramalan dan kebutuhan nyata.

**Letak:** Manufaktur ▸ Perencanaan ▸ Jadwal Induk Produksi (MPS) · Manufaktur ▸ Konfigurasi ▸ Produk Jadwal Induk

**Cara memakai**

1. Daftarkan produk dan stok pengamannya.
2. Klik **Isi Usulan** untuk mengisi ramalan dari rata-rata penjualan, lalu ketik sendiri angka yang menurut Anda akan berbeda.
3. Klik **Replenish Semua**, atau **Replenish** pada satu produk. Daftar pasokannya tampil lebih dulu; belum ada yang dibuat.
4. Centang yang disetujui, lalu klik **Buat Pasokan**. Dari awal yang tercentang adalah periode terdekat dan yang harus dipesan sebelum periode berjalan berakhir.
5. Salah buat? Buka **Riwayat Replenish**, pilih nomornya, lalu klik **Batalkan yang Belum Berjalan**. Jumlahnya kembali muncul di jadwal induk.

**Kemampuan**

- **Isi Usulan** merata-rata barang yang terkirim ke pelanggan, dikurangi retur, selama rentang yang Anda pilih. Angkanya ditinjau dulu, angka yang diketik orang tidak ditimpa, dan hasilnya bisa diurungkan
- **Pesan Paling Lambat** di pratinjau, dihitung dari waktu kirim pemasok atau waktu produksi, dengan tanda merah bila sudah lewat. Ketepatannya bergantung pada waktu kirim yang diisi di produk
- Order yang dibuat setelah tenggatnya memakai tanggal datang yang masuk akal: hari ini ditambah waktu kirim. **Stok akhir** tetap merah sampai barangnya datang
- Pratinjau dengan jenis pasokan dan pemasoknya. Produk tanpa rute, daftar bahan, atau pemasok disebutkan dan tidak bisa dicentang
- Setiap pembuatan bernomor dan mencatat pembuatnya. Nomornya tertulis di **Sumber** order produksi dan permintaan pembelian
- Klik dua kali tidak menggandakan. Bila angkanya berubah sejak pratinjau dibuka, tidak ada yang dibuat sampai ditinjau lagi
- Pasokan yang sudah dibuat dihitung sekali, sejak masih draf. Bila kebutuhannya bertambah, hanya tambahannya yang ditawarkan
- Pengiriman dan penerimaan yang lewat tanggal dihitung di periode berjalan. Tandanya bisa diklik untuk membuka daftarnya
- Pratinjau menyebut barang yang sudah dipesan dan datang sesudahnya, dan tidak mencentangnya bila kekurangannya sudah tertutup

- Kebutuhan tidak langsung dari BoM bertingkat
- Usulan dengan batas minimum dan maksimum

**Batasan saat ini**

- Usulan ramalan berupa rata-rata, jadi belum mengenal musim, promosi, atau pesanan besar yang tidak berulang.
- Order produksi yang sudah dikerjakan dan permintaan pembelian yang sudah dikirim ke pemasok dibatalkan dari dokumennya, bukan dari Riwayat Replenish.

## Panel kontrol manufaktur

`clickerp_mrp_panel` — Keadaan produksi dalam satu layar.

**Letak:** Manufaktur ▸ Laporan ▸ Panel Kontrol

**Cara memakai**

1. Periksa pesanan terlambat dan bahan yang kurang.
2. Telusuri work center dengan OEE rendah atau waktu henti tinggi.

**Kemampuan**

- OEE, throughput, dan waktu henti per alasan
- Rekomendasi proaktif khusus manufaktur
- Analisis dengan bantuan AI

## Perubahan teknik (PLM)

`clickerp_plm` — Mengubah BoM lewat perubahan teknik (ECO) yang disetujui.

**Letak:** Manufaktur ▸ Produk ▸ Perubahan Teknik (ECO) · Manufaktur ▸ Konfigurasi ▸ PLM

**Cara memakai**

1. Klik **Ajukan ECO** dari BoM.
2. Buat revisi BoM dan bandingkan perubahannya.
3. Pindahkan ke tahap berikutnya dengan **Tahap Berikutnya** atau geser kartunya. Penyetujunya mendapat aktivitas.
4. Setelah disetujui, terapkan sekarang atau sesuai jadwal.
5. Bila masih ada order terbuka yang terkena, putuskan dulu satu per satu atau sekaligus: **Lanjut resep lama** atau **Perbarui**.

**Order terdampak**

| Order | Bila dipilih Perbarui |
|---|---|
| Produksi yang belum mulai | Bahan dan operasinya diganti mengikuti resep baru |
| Produksi yang sudah mulai | Tidak diubah. Penanggung jawabnya mendapat tugas |
| Pembelian komponen yang dihapus | Tidak diubah. Pembelinya mendapat tugas |

Perubahan tidak diterapkan sebelum semuanya diputuskan, termasuk yang berjadwal. Keputusan, hasil, dan nama pemutusnya tersimpan di tab **Order Terdampak** dan riwayat ECO. Pengusul tidak bisa menyetujui ECO-nya sendiri selama ada penyetuju lain.

Tahap yang punya persetujuan wajib tidak bisa dilewati. ECO yang dimundurkan, atau dibatalkan lalu dikembalikan ke draf, harus disetujui ulang. Bila penyetujunya tidak ditentukan di **Konfigurasi ▸ PLM**, semua Manajer Manufaktur dikabari dan satu keputusan sudah cukup. Yang bisa dipilih hanya orang yang punya hak membuka ECO. Bila haknya dicabut kemudian, ECO menyebutkannya sejak masih draf.

**Kemampuan**

- Revisi BoM berversi
- Tahap dan persetujuan
- Perbandingan komponen dan operasi
- Daftar order produksi dan pembelian yang terkena perubahan

**Batasan saat ini**

- Belum mengelola gambar teknik/CAD.

## Mutu

`clickerp_quality` — Pemeriksaan mutu saat penerimaan dan produksi.

**Letak:** Mutu ▸ Kontrol · Mutu ▸ Konfigurasi ▸ Titik Kontrol

**Cara memakai**

1. Buat titik kontrol untuk produk, kategori, atau operasi tertentu. Memilih kategori induk sudah mencakup semua kategori di bawahnya, dan tombol **Produk Diperiksa** menampilkan daftarnya.
2. Pemeriksaan muncul otomatis; isi hasil ukur atau klik **Lulus** / **Gagal**.
3. Ada yang gagal? Saat transfer divalidasi atau order produksi diselesaikan, isi jumlah yang gagal, lalu klik **Masukkan ke Karantina**. Sisanya masuk stok seperti biasa.
4. Tindak lanjuti yang gagal lewat Peringatan Mutu.

Petugas gudang bisa mengisi pemeriksaannya langsung di layar pindai. Lihat [Pemeriksaan mutu di Barcode](../barcode.md#pemeriksaan-mutu).

**Barang yang gagal**

Berlaku untuk pemeriksaan yang ditandai **Wajib**. Pemeriksaan yang tidak wajib hanya membuat peringatan.

| Keadaan | Yang terjadi |
|---|---|
| Penerimaan, pindah gudang, hasil produksi | Jumlah yang gagal masuk karantina dan tidak terhitung siap jual. Nilainya tetap tercatat sebagai persediaan |
| Pengiriman ke pelanggan | Ditahan sampai barangnya diganti dan diperiksa ulang, atau dilepas Manajer Mutu |
| Retur ke pemasok dan barang rusak | Tidak ditahan |

- **Lepas walau gagal** hanya bisa dilakukan Manajer Mutu, dan alasannya wajib ditulis. Barang yang sudah di karantina dilepas dari Peringatan Mutu lewat **Lepas dari Karantina**.
- **Lokasi karantina** dibuat sendiri untuk tiap gudang saat pertama kali dipakai. Lokasi lain bisa dipilih di pengaturan gudang, asalkan di luar gudang itu. Lokasi karantina buatan sendiri yang berada di dalam stok tetap terhitung siap jual, jadi pindahkan isinya.
- **Mengembalikan ke pemasok:** buka penerimaannya, klik **Retur**, isi jumlahnya, lalu validasi. Yang di karantina diambil lebih dulu, sisanya dari stok. Tidak perlu dilepas dulu. Untuk barang yang masuk karantina saat kembali dari pelanggan, klik **Retur ke Pemasok** di halaman **Klaim** kasusnya.
- **Membuangnya:** buka penerimaan atau order produksinya, klik tanda titik tiga di samping nomornya, lalu pilih **Pembuangan**. Aturannya sama. Jumlah yang keluar tercatat di Peringatan Mutu.

### Uji per nomor seri

Untuk kiriman berisi banyak unit yang masing-masing harus punya hasil sendiri.

1. Di titik kontrol, pilih **Cara Memeriksa**: **Setiap Nomor Seri atau Lot**, atau **Sebagian Nomor Seri atau Lot** dengan **Jumlah Sampel (%)**.
2. Isi nomor seri di penerimaannya, lalu klik **Mutu Tertunda**. Semua unit tampil dalam satu tabel.
3. Pindai atau ketik nomor serinya, ketik hasilnya, lalu tekan Enter. Kursor kembali ke kotak pindai untuk unit berikutnya.
4. Klik **Gagal** pada unit yang di luar batas, lalu **Konfirmasi Semua yang Lulus**.

- **Konfirmasi Semua yang Lulus** menampilkan dulu unit mana saja yang diluluskan. Unit yang belum diukur dan yang di luar batas tidak ikut.
- Penerimaan ditahan sampai semua unit yang harus diperiksa punya hasil. Pesannya menyebut nomor serinya.
- Sampelnya dipilih acak oleh sistem dan tidak berganti setiap kali layarnya dibuka.
- Berlaku pada transfer stok, untuk produk yang dilacak dengan nomor seri atau lot. Titik kontrol yang sudah ada tetap sekali per produk sampai diubah.

### Kalibrasi alat standar

`clickerp_calibration` — Alat acuan milik sendiri diingatkan sebelum jadwal kalibrasinya lewat.

**Letak:** Mutu ▸ Kontrol ▸ Alat Standar · Mutu ▸ Konfigurasi ▸ Aturan Kalibrasi

1. Di **Aturan Kalibrasi**, nyalakan **Ingatkan Kalibrasi** untuk kategori alat standar, lalu isi jarak kalibrasi dan berapa hari sebelumnya diingatkan. Bawaannya 12 bulan, 30 hari, dan 7 hari.
2. Buka **Alat Standar**. Yang berstatus **Belum Dijadwalkan** diselesaikan dengan **Jadwalkan**; tanggal, petugas, dan pengulangannya sudah terisi, tinggal diperiksa.
3. Petugasnya melihat jadwal itu di **Pekerjaan Saya**. Setelah kalibrasinya ditandai selesai, jadwal berikutnya terbentuk sendiri.

- Manajer Mutu, pengelola perawatan, dan teknisi alatnya diingatkan di Insights.
- Titik kontrol dan pemeriksaan punya isian **Alat Standar**. Alat yang lewat jadwal memunculkan peringatan saat dipakai menguji, dan keadaannya ikut tercatat di hasilnya. Ujinya tidak ditahan.
- Kategori yang namanya memuat "alat standar", "alat ukur", "kalibrasi", atau "kalibrator" dinyalakan sendiri saat modulnya dipasang. Periksa daftarnya.
- Tanggalnya diambil dari permintaan perawatan, bukan dari sertifikat. Cocokkan keduanya setiap kali alatnya kembali.
- Alat milik pelanggan ada di daftar lain; lihat [Kalibrasi alat pelanggan](penjualan-layanan.md#kalibrasi-alat-pelanggan).

### Retur dan klaim pemasok

`clickerp_return_claim` — Satu kasus dari keluhan pelanggan sampai jawaban pemasok, di halaman **Klaim** pada Peringatan Mutu.

**Letak:** tombol **Buka Kasus Retur** di tiket · halaman **Klaim** di Peringatan Mutu · Pembelian ▸ Order ▸ Klaim Pemasok

Kasusnya menemukan sendiri pengiriman ke pelanggan dan penerimaan dari pemasoknya. Yang belum ketemu bisa dipilih. Setiap peran lalu mengerjakan bagiannya:

| Peran | Yang dikerjakan |
|---|---|
| Layanan | **Buka Kasus Retur** dari tiket, lalu mengikuti langkahnya dari tiket itu |
| Gudang | **Retur dari Pelanggan** dan **Retur ke Pemasok** |
| Keuangan | **Nota Kredit Pelanggan** dan **Nota Kredit Pemasok** |
| Pembelian | **Tulis Email Klaim**, lalu mencatat jawaban pemasok |

- Setiap tombol menyiapkan dokumen dengan jumlah kasusnya. Tidak ada yang divalidasi, diposting, atau dikirim sendiri. Dokumen yang sudah ada dibuka, bukan dibuat dua kali.
- Klaim yang belum dijawab setelah 7 hari muncul di Insights bagian Pembelian. Harinya diubah di **Pengaturan ▸ Pembelian ▸ Klaim Pemasok**.
- Nota kredit pelanggan tidak menunggu jawaban pemasok.
- **Retur sebagian:** isi jumlah yang kembali saja. Barang yang jumlahnya nol dibuang sendiri, dan **Kirim Pengganti** hanya memuat barang yang kembali.

**Kemampuan**

- Ukur dengan toleransi, foto, atau lulus/gagal
- Transfer ditahan sampai pemeriksaan wajib selesai
- Barang gagal masuk karantina, per lot atau nomor seri
- Tampil sebagai langkah di Shop Floor

**Batasan saat ini**

- Sampel ditentukan dengan persentase. Tabel sampling baku dan SPC belum tersedia.
- Karantina hanya dikenali dari dokumen tempat barangnya gagal. Untuk barang yang dikarantina saat kembali dari pelanggan, tombol **Retur** di penerimaan pemasok mengambil dari stok utama; pakai **Retur ke Pemasok** di kasusnya, seperti di [kasus alat cacat](../tutorials/end-to-end/E2E-L3-04.md). **Pembuangan** yang dibuat dari menu Inventaris mengambil dari stok utama.
- Produk sampingan produksi tidak ikut dikarantina.

## Nomor seri

`clickerp_serial` — Mencatat nomor seri tiap alat, pada saat yang dipilih perusahaan.

**Letak:** Inventaris ▸ Konfigurasi ▸ Nomor Seri

Bawaannya mati. Selama belum dimulai, tidak ada yang berubah di gudang.

**Memulai**

1. Klik **Pilih Barang**, lalu tandai kategori alat sebagai **Dilacak**. Kategori di bawahnya ikut. Aksesori bisa ditandai **Tidak dilacak**.
2. Pilih kapan nomornya diminta: **Saat Dikirim Saja**, **Sejak Diterima**, atau atur sendiri di tabelnya.
3. Klik **Mulai**.

| Pilihan per operasi | Artinya |
|---|---|
| **Tidak diminta** | Tidak ada pertanyaan |
| **Ditawarkan** | Jendelanya muncul, dan boleh dilewati |
| **Diminta, boleh dilewati dengan alasan** | Yang tanpa nomor diberi alasan |
| **Wajib** | Tidak bisa selesai tanpa nomor |

**Di gudang**

1. Klik **Validasi** seperti biasa. Bila ada barang yang belum bernomor, jendela **Isi Nomor Seri** terbuka.
2. Pindai atau tempel nomornya, satu per baris. Nomor yang sudah terisi dipilihkan dari stok; cocokkan dengan barangnya, dan ganti bila berbeda.
3. Klik **Simpan dan Validasi**.

Salah ketik? Selama belum divalidasi, klik **Periksa atau Ganti** di atas pengirimannya.

Di layar **Barcode**, pindai barangnya, lalu nomornya. Bila memang tidak ada, klik **Tidak Ada Nomor**.

**Yang perlu diketahui**

- Stok lama tidak perlu dihitung ulang. Nomornya dicatat saat barangnya diproses, dan nilai persediaannya tidak berubah.
- Begitu dimulai, dokumen yang belum selesai ikut diminta nomornya. Jumlahnya tampil sebelum Anda mengklik **Mulai**.
- Bila nomornya baru dicatat saat dikirim, unit itu tidak bisa ditelusuri ke penerimaan dan pemasoknya.
- Nomor yang sudah dikirim tidak bisa dipakai lagi untuk barang yang sama, kecuali barangnya sudah kembali.
- **Hentikan** membuat aplikasi berhenti meminta nomor. Yang sudah tercatat tidak hilang.
- Barang yang dilewati tampil di **Inventaris ▸ Laporan ▸ Barang Tanpa Nomor Seri**, beserta alasan dan petugasnya.
- Tiket layanan menemukan pelanggan dan garansi dari nomor serinya, termasuk nomor yang diketik di Alat Pelanggan.

**Batasan saat ini**

- Untuk produksi dan perbaikan, pilihannya hanya **Tidak diminta** atau **Wajib**.
- Nomor lot dan tanggal kedaluwarsa belum diatur dari menu ini.
- Pilihan barangnya berlaku untuk semua perusahaan. Kapan nomornya diminta diatur per perusahaan.
