# Analitik dan Fondasi

Bagian yang dipakai bersama oleh seluruh aplikasi. Asisten AI dibahas di [Penyedia AI](../penyedia-ai.md) dan [AI-Native](../ai-native.md).

[← Kembali ke README](../../README.md) · [Semua dokumen](../README.md)

| Modul | Kegunaan |
|---|---|
| [Rekomendasi proaktif](#rekomendasi-proaktif) | Menyaring hal penting dan menyarankan langkah berikutnya. |
| [Studio](#studio) | Membuat laporan dan otomasi tanpa menulis kode. |
| [Pemandu Persiapan](#pemandu-persiapan) | Memeriksa sendiri apa yang belum siap sebelum ClickERP dipakai. |
| [Panduan pengguna](#panduan-pengguna) | Petunjuk di layar: apa keadaan dokumen ini dan apa langkah berikutnya. |
| [Tautan dokumen](#tautan-dokumen) | Nomor dokumen di layar langsung membuka dokumennya. |
| [Pusat Panduan](#pusat-panduan) | Studi kasus per peran dan bantuan untuk layar yang sedang dibuka. |
| [Isian cepat](#isian-cepat) | Mengurangi ketikan: tempel, seret, atau terapkan preset. |
| [Peran dan integrasi](#peran-dan-integrasi) | Satu peran mengaktifkan seluruh hak yang dibutuhkan suatu jabatan. |
| [Pustaka sandi](#pustaka-sandi) | Sandi data pribadi yang dipakai bersama modul lain. |
| [Keamanan Masuk](#keamanan-masuk) | Memilih aturan kata sandi, kode masuk per peran, dan kunci layar. |
| [Log Perubahan](#log-perubahan) | Siapa mengubah atau menghapus data penting, kapan, dan nilai sebelumnya. |
| [Pencadangan](#pencadangan) | Mencadangkan data tiap malam, menguji pemulihannya, dan memperingatkan bila terlewat. |
| [Merek dan tema](#merek-dan-tema) | Identitas dan tampilan ClickERP (`clickerp_brand` dan `clickerp_theme`). |

## Rekomendasi proaktif

`clickerp_insights` — Menemukan masalah dan peluang di dokumen yang sedang berjalan, menjelaskan sebabnya, dan menyarankan satu tindakan.

**Letak:** ikon lampu di bilah atas · menu **Insights**

**Cara memakai**

1. Klik ikon lampu, atau buka **Insights ▸ Rekomendasi**.
2. Pilih satu rekomendasi untuk melihat alasan, data pendukung, dan dokumen terkaitnya.
3. Tekan tombol yang disarankan, **Tunda**, atau **Abaikan** dengan alasannya.

**Kemampuan**

- Saran berbeda untuk penanggung jawab, atasannya, dan bagian yang sedang ditunggu
- Mengikuti hak akses tiap pengguna, termasuk untuk data modal dan margin
- Tindakan langsung dari rekomendasi; yang sensitif menunggu persetujuan
- Aturan bisa dibuat tanpa kode, wajib lulus uji, dan punya riwayat versi
- Riwayat dan analitik: proses yang mandek dan aturan yang sering diabaikan
- Berjalan penuh tanpa AI

[Panduan lengkap](../insights/README.md)

## Studio

`clickerp_studio` — Membuat laporan dan otomasi tanpa menulis kode.

**Letak:** Studio ▸ Laporan · Studio ▸ Otomasi

**Cara memakai**

1. Klik **Laporan Baru** atau **Otomasi Baru**, atau minta lewat AI.
2. Tinjau ringkasan dan jumlah data yang cocok.
3. Simpan. Otomasi berjalan dengan hak pembuatnya dan dapat dijeda.
4. Bila lewat AI, laporan dan otomasi baru tersimpan, berubah, atau dijeda setelah Anda menekan **Setujui & Jalankan** di **AI ▸ Usulan Tindakan** (atau **Setujui** di jendela chat).

**Kemampuan**

- Tersedia lewat formulir, tanpa kunci AI
- Tabel dan grafik
- Otomasi berhenti dan memberi tahu bila galat

**Batasan saat ini**

- Kolom kustom hanya bisa ditambah administrator, dan tidak bisa dihapus dari Studio.

## Pemandu Persiapan

Satu halaman yang menjawab: **apa yang masih kurang sebelum perusahaan ini bisa memakai ClickERP?** Statusnya dibaca dari data, bukan dicentang orang. Bila rekening bank dihapus, langkahnya kembali merah.

| Status | Artinya |
|---|---|
| **Menghalangi** | Pekerjaan pertama akan salah atau berhenti tanpa ini. Tidak bisa dilewati |
| **Perlu dicek** | Boleh menyusul. Bisa dilewati dengan menulis alasannya |
| **Dilewati** | Sengaja dilewati; nama orang dan alasannya tampil |
| **Beres** | Datanya sudah ada dan cocok |

- Setiap langkah menyebut akibatnya bila dilewati, siapa yang mengerjakannya, dan tombol **Buka** ke halaman aslinya. Pemandu tidak menyimpan pengaturan sendiri.
- **Administrator dan Direktur** melihat semua bagian. **Manajer** hanya melihat bagiannya. Yang lain tidak melihat menunya.
- Yang diperiksa hanya ada atau tidaknya, bukan benar tidaknya keputusan Anda. Tarif pajak, batas diskon, dan saldo tetap harus dicek orang yang mengerti.
- Untuk pengembang: modul lain bisa mendaftarkan langkahnya lewat `clickerp_setup/registry.py`.

### Profil perusahaan

Satu berkas berisi pilihan sebuah perusahaan: identitas, pengguna dan perannya, rekening, termin, batas persetujuan, gudang, garansi, dan seterusnya. Dengan berkas ini, database kosong terisi dalam satu kali jalan.

1. Di **Pemandu Persiapan**, administrator menekan **Pilih berkas**. Belum punya? **Unduh contoh**, atau **Simpan yang sekarang** dari ClickERP yang sudah diatur.
2. Usulannya tampil sebagai **sekarang → menjadi**. Belum ada yang berubah.
3. Tekan **Terapkan** per bagian, atau **Terapkan semua**.
4. Bila keliru, tekan **Kembalikan**. Nilai sebelumnya ditulis lagi.

| Yang perlu diketahui | |
|---|---|
| Hak | Diterapkan dengan hak orang yang menekannya. Manajer hanya melihat dan menerapkan bagiannya |
| Rahasia | Berkas yang memuat kata sandi, token, atau kunci ditolak. Isi sendiri di halamannya |
| Pengguna baru | Dibuat dengan perannya, tanpa dikirimi undangan. Undang mereka dari halaman Pengguna saat siap |
| Diterapkan dua kali | Tidak menggandakan apa pun |
| Dikembalikan | Yang sudah diubah orang sesudahnya dibiarkan, dan disebutkan. Data yang dibuat profil diarsipkan, bukan dihapus |
| Setelah ada jurnal | Cara menilai persediaan tidak bisa lagi diganti dari profil |
| Tidak ikut | Penggajian, saldo awal, stok, pelanggan, dan daftar barang |

> [!WARNING]
> Berkas profil memuat nama orang, email, dan nomor rekening. Simpan seperti dokumen perusahaan lain, dan jangan menaruhnya di repositori publik.

Bentuknya JSON. Contoh lengkapnya, dengan perusahaan fiktif, ada di `clickerp_setup/profiles/`. Rujukan ditulis dengan nama yang dikenal orang: login pengguna, kode akun, atau nama tim. Bagian baru didaftarkan di `clickerp_setup/profile/parts.py`; isian halaman aturan terbaca sendiri dari modelnya.

### Pindah dari sistem lama

Di database baru, administrator langsung disambut halaman **Mulai memakai ClickERP**. Pilih pindah dari sistem lama, atau mulai dari kosong. Halaman yang sama ada di **Pemandu Persiapan ▸ Sambungan dan keamanan**.

| Langkah | Yang terjadi |
|---|---|
| 1. Administrator | Kata sandi bawaan harus diganti dulu. Langkah lain terkunci sampai selesai |
| 2. Sambungkan | Alamat, nama database, email, dan kunci API sistem lama dicoba. Yang gagal tidak disimpan |
| 3. Perusahaan | Identitasnya dibandingkan. Anda mencentang yang dipakai |
| 4. Pengguna | Peran diusulkan dari pekerjaan setahun terakhir, bukan dari hak lamanya. Anda mengesahkan |
| 5. Aturan dasar | Pilihan yang sulit diganti setelah ada data, disahkan dulu |
| 6. Ambil data | Pelanggan, vendor, riwayat sales, produk, harga pemasok, gudang, nomor seri, peluang, Inquiry, penawaran, pesanan, pembelian, kiriman, faktur, dan garansi diambil di belakang layar. Stoknya menjadi Lembar Hitung |

- **Terapkan [profil perusahaan](#profil-perusahaan) lebih dulu** bila ada. Peran, nama gudang, dan format nomor yang sudah ditetapkan tidak ditimpa.
- **Sistem lama hanya dibaca.** Alatnya tidak punya perintah untuk menulis ke sana.
- **Aman diulang.** Setiap data mengingat asalnya, jadi **Ambil perubahan terbaru** memperbarui dan tidak menggandakan. Isian yang sudah diubah orang di ClickERP tidak ditimpa.
- **Terputus di tengah?** Dilanjutkan dari titik terakhir.
- **Jumlahnya harus cocok.** Setiap bagian menyebut berapa yang ada di sana, yang masuk, yang digabung, dan yang tidak dibawa beserta sebabnya. Migrasi baru bisa disahkan setelah semuanya cocok.
- **Orang yang sudah keluar** dibuat sebagai akun terarsip, supaya namanya tetap terbaca di riwayat. Riwayat pergantian sales tampil di kontaknya, di tab **Riwayat PJ**, dengan tanggal aslinya.
- **Kontak yang belum pernah ditawari atau memesan** tetap masuk, tetapi disaring dari daftar utama. Lepas saringannya untuk melihat semuanya.
- **Email ke pelanggan dan vendor ditahan** sampai migrasi disahkan, karena sistem lama masih melayani mereka. Undangan untuk karyawan tetap terkirim.
- **Setelah disahkan,** pengambilan dikunci, kunci API dihapus, dan data pribadi di ruang antara dihapus.

**Meja Konfirmasi** menampung hal yang tidak bisa dipastikan sistem, misalnya dua perusahaan yang memakai email yang sama. Pertanyaannya dikirim ke sales yang melayaninya, atau ke penjawab cadangan bila orangnya sudah tidak bekerja. Satu layar berisi satu pertanyaan, beserta bukti dan usulan jawabannya. Yang tidak tahu bisa meneruskannya ke rekan. Menunya hanya tampil bagi yang punya pertanyaan. Administrator bisa membuka pertanyaan siapa pun lewat **Pertanyaan milik**, atau dengan mengklik jumlahnya di langkah 6; yang tercatat tetap nama penjawabnya.

**“Menunggu datanya dijawab”** tidak perlu dijawab sendiri. Peluang, Inquiry, atau pesanan itu masuk begitu pelanggan atau produknya dijawab.

**Produk disalin apa adanya,** termasuk tanda bisa dijual, tanda bisa dibeli, masa berlaku harga, harga terendah, merek, foto, dan garansinya. Yang harganya lewat masa berlaku tetap tidak bisa ditawarkan sampai [diperpanjang](penjualan-layanan.md#masa-berlaku-harga).

**Templat email tiap sales** yang namanya seperti “Sales Order: Dimas” masuk ke **Profil Sales** orangnya, jadi penawarannya terkirim dengan teks dan tanda tangannya sendiri. Yang isinya hanya tanda tangan diberi pembuka baku. Templat pengingat, templat yang susunannya rumit, dan templat WhatsApp ditulis ulang di Profil Sales.

**Harga pemasok** ikut beserta ongkir, kurir, alamat asal, garansi, dan bukti penawarannya, termasuk gambar yang ditempel di uraiannya. Ongkir di atas 5.000 pada harga bermata uang asing dianggap rupiah. [Cara memakainya](penjualan-layanan.md#harga-dan-bukti-pemasok).

**Lembar Hitung Stok** berisi barang yang tercatat di gudang sistem lama. Tidak ada yang menjadi stok sebelum dihitung orang:

1. Petugas gudang membuka **Lembar Hitung Stok**, lalu memindai nomor seri atau mengetik nama barangnya.
2. Barang bernomor seri dijawab **Ada** atau **Tidak ada**. Selebihnya diisi jumlahnya.
3. Setelah semua baris terisi, Manajer Gudang menekan **Pasang stok awal**.

Bila stok di sistem lama berubah setelah dihitung, baris itu minta dihitung lagi. Setelah dipasang, stok lama tidak diambil lagi. Barang yang ditemukan tetapi tidak ada di daftar ditambahkan di **Inventaris Fisik**.

**Riwayat transaksi** masuk sebagai dokumen sungguhan dengan nomor, tanggal, harga, pajak, dan sales aslinya, jadi membuka satu pelanggan memperlihatkan semuanya.

- **Tidak mengubah stok dan pembukuan.** Kiriman lama lewat lokasi riwayat. Faktur lama hanya untuk dilihat; keadaan bayarnya ikut tertulis, dan pelunasannya dicatat di sistem lama sampai saldonya dipindahkan.
- **Tidak bisa diubah.** Pesanan dan pembelian lama yang sudah selesai tidak bisa dibuka, dibatalkan, atau dihapus. Gandakan bila pelanggannya memesan lagi.
- **Retur tetap bisa** dari kiriman lama. Barangnya masuk ke gudang atau keluar dari gudang seperti biasa.
- **Peluang yang lebih dari 12 bulan** diarsipkan tanpa dianggap kalah. Penawaran lama yang masa berlakunya lewat disaring dari daftar umum; lepas saringannya untuk melihat semuanya. Dari halaman pelanggan, semuanya langsung tampil.
- **Brosur produk** masuk ke Pustaka Aset dengan keadaan disetujui, jadi ikut terlampir saat penawaran dikirim.
- **Perbaikan** masuk beserta nomor seri dan catatan pekerjaannya. Yang belum selesai dilanjutkan di ClickERP.
- **Nomor berikutnya** untuk penawaran, kiriman, dan order pembelian menyambung nomor lama bila formatnya dipertahankan, juga yang memuat bulan dan tahun.
- **Penawaran yang masih berlaku** diperlakukan sebagai sudah terkirim: pelanggan bisa langsung menyetujuinya, dan mengubahnya lewat revisi.
- **Uang muka yang sudah ditagih di sistem lama** dipotong otomatis saat sisanya ditagih di ClickERP.
- **Menggandakan dokumen lama** memakai pajak yang berlaku sekarang.

**Pekerjaan yang belum selesai** ditanyakan di **Meja Konfirmasi** ke sales atau pembelinya:

| Jawaban | Yang terjadi saat migrasi disahkan |
|---|---|
| **Sudah selesai** atau **Sudah diterima** | Sisanya dicatat sudah dikirim atau diterima, dan tidak ditagih lagi |
| **Sisanya batal** | Jumlahnya disamakan dengan yang sudah terjadi |
| **Masih berjalan** atau **Masih ditunggu** | Kiriman atau penerimaannya dibuat di ClickERP untuk sisanya |

Dokumen yang usulannya sama digabung menjadi satu pertanyaan; klik **Periksa satu per satu** bila ada yang berbeda.

**Batasan saat ini**

- Lampiran penawaran yang tidak jadi pesanan, lampiran penawaran pemasok, dan berkas di atas 20 MB tidak dibawa.
- Perpindahan barang di dalam gudang tidak dibawa; yang terlihat pelanggan dan pemasok dibawa semuanya.
- Saldo awal, piutang, dan utang diisi terpisah.
- Varian produk menjadi produk sendiri-sendiri.
- Huruf yang rusak di nama dan keterangan produk, misalnya “0.2Î¼M”, dipulihkan menjadi “0.2μM”.
- Alamat pribadi karyawan dan rekening bank mitra tidak dibawa.
- Hanya untuk database yang belum punya transaksi.

## Panduan pengguna

`clickerp_guide` — Petunjuk di layar: apa keadaan dokumen ini dan apa langkah berikutnya.

**Letak:** Pengaturan ▸ User & Perusahaan ▸ Panduan Pengguna

**Cara memakai**

1. Buka formulir apa pun; banner menampilkan langkah berikutnya dan menyorot tombolnya.
2. Administrator dapat menambah atau mengubah panduan per dokumen dan status.

**Kemampuan**

- Banner per status dan hak pengguna. Yang hanya boleh melihat membaca siapa yang mengerjakannya, misalnya "Dikerjakan oleh Akuntan"
- Bantuan pada layar kosong
- [Petunjuk yang bisa diklik](#petunjuk-yang-bisa-diklik) di pesan galat, banner, dan pemberitahuan
- [Standar penulisan panduan](../STANDAR_PANDUAN_PENGGUNA.md)

### Petunjuk yang bisa diklik

Pesan yang menyuruh Anda ke layar lain punya tombol menuju layar itu. Contohnya "Belum ada atribut bertanda Spesifikasi Inti" kini punya tombol **Buka Atribut Spesifikasi**, yang langsung menyaring atribut untuk kategori produk yang sedang Anda kerjakan.

| Keadaan Anda | Yang tampil |
|---|---|
| Berhak membereskannya | Tombol menuju layarnya. Bila tujuannya di Pengaturan, bagiannya tersorot |
| Tidak berhak | Peran yang mengerjakannya, misalnya "Bagian ini dikerjakan oleh Manajer Keuangan" |
| Tidak berhak, tetapi dokumennya boleh Anda baca | Ditambah tombol **Minta Bantuan** pada pesan yang menyangkut dokumen itu. Satu rekan yang berwenang mendapat aktivitas di sana, sekali saja |

- Isian yang belum disimpan tidak hilang: tujuannya dibuka di tab baru.
- Hak akses tidak berubah. Tombol hanya muncul bagi yang memang bisa membuka layarnya.
- Tooltip bantuan isian tidak bisa memuat tombol. Sebagian isian punya kalimat bertombol di bawahnya.

### Penjelasan sebelum menekan tombol

Arahkan kursor ke sebuah tombol untuk membaca gunanya dan cara mengoreksinya. Untuk tindakan yang berdampak besar, ClickERP bertanya dulu dan menyebut dokumennya. Contohnya sebelum memvalidasi pengiriman: "Stok berkurang: 1 Unit …", "Dari WH/Stok ke Customers", dan "Untuk mengembalikan barangnya, klik Retur".

| Tindakan | Yang terjadi |
|---|---|
| Membuka layar atau mencari | Langsung berjalan |
| Mudah dikoreksi | Langsung berjalan; penjelasannya di tooltip |
| Berdampak ke stok, uang, pesan keluar, atau orang lain | Ditanya dulu, dengan akibat dan angkanya |
| Tidak bisa dibatalkan | Ditanya dulu, dan tombol Enter jatuh di **Batal** |
| Banyak data sekaligus | Selalu ditanya, dengan jumlah dan nama datanya |

- **Terlalu sering ditanya?** Centang **Jangan tanya lagi untuk tindakan ini**. Pilihan itu hanya untuk Anda dan hanya untuk satu dokumen. Untuk mengembalikannya, buka Preferensi Anda, lalu klik **Tanyakan Lagi Semuanya**.
- **Administrator** bisa membatasi pertanyaannya hanya untuk yang tidak bisa dibatalkan, di Pengaturan ▸ Pengaturan Umum ▸ Konfirmasi Tindakan.
- Hak akses tidak berubah. Dialog hanya menjelaskan; yang tidak berhak tetap ditolak.
- Hapus dan Arsipkan menyebut data lain yang ikut terhapus dan apakah bisa dikembalikan.

## Tautan dokumen

`clickerp_doc_links` — Nomor dokumen yang tertulis di formulir dan daftar bisa diklik untuk membuka dokumennya.

**Letak:** di semua layar, misalnya **Dokumen Sumber** pada surat jalan dan faktur, **Sumber** pada order pembelian, serta **Memo** pada pembayaran.

**Cara memakai**

1. Klik nomornya untuk membuka dokumennya. Tombol kembali di atas membawa Anda ke dokumen semula.
2. Tahan **Ctrl** (atau **Cmd** di Mac) saat mengklik untuk membukanya di tab baru.
3. Satu kolom boleh memuat beberapa nomor. Masing-masing menjadi tautan sendiri.

**Tanda di sebelah nomornya**

| Tanda | Artinya |
|---|---|
| Gembok | Terkunci, karena ditulis sistem atau dokumennya sudah berjalan |
| Pensil | Masih boleh diubah. Klik pensilnya untuk mengetik |
| Tanpa tanda, berwarna | Tautan ke dokumen ClickERP |
| Teks biasa | Nomor dari luar ClickERP, atau dokumen yang tidak boleh Anda buka |

**Yang perlu diketahui**

- Nomor PO milik pelanggan dan nomor tagihan milik pemasok sengaja tidak ditautkan, karena bisa kebetulan sama dengan nomor ClickERP.
- Nomor yang diketik sendiri ikut menjadi tautan bila cocok persis.
- Asal faktur dan tagihan kini tampil di bagian atas formulirnya.
- Gudang dan Produksi bisa membuka pesanan dan order pembelian dari surat jalannya, tanpa melihat harganya.

**Batasan saat ini**

- Yang ditautkan hanya nomor yang sama persis. Nomor yang salah ketik tetap menjadi teks.
- Penguncian berlaku di layar. Impor data masih bisa mengisi kolomnya.

## Pusat Panduan

`clickerp_help` — Menjawab "saya sedang menghadapi masalah ini, apa yang harus saya lakukan?", tanpa AI.

**Letak:** tombol **?** di bilah atas · menu **Pusat Panduan**

**Cara memakai**

1. Klik **?** di layar mana pun. Panelnya menampilkan kasus untuk layar itu, lalu untuk dokumen dan modul yang sama.
2. Untuk mencari sendiri, buka **Pusat Panduan** dan pilih peran, level, modul, atau ketik masalahnya.
3. Bila ada langkah yang terasa ribet, klik **Usulkan Penyederhanaan / Laporkan Ribet** di bawah kasusnya.

**Kemampuan**

- Kasus dikelompokkan dari **L1** (rutin harian) sampai **L4** (kendali dan strategi), ditambah rantai kerja lintas peran
- Tautan ke layar hanya aktif bila Anda berhak membukanya
- 84 kasus punya tangkapan layar di bawah langkahnya. Klik gambarnya untuk melihat ukuran penuh
- 157 kasus juga bisa dibaca tanpa masuk aplikasi di [situs tutorial](https://kundiharto.github.io/ClickERP/panduan/)
- Tab **PR Otomasi & Friction** hanya untuk manajer dan administrator. Yang belum selesai tampil lebih dulu; saring menurut status, prioritas, aplikasi, atau ukuran pekerjaannya, lalu balik per halaman. Daftarnya dipasang terpisah; tanpa itu tab hanya berisi usulan pengguna
- Kasus yang belum ditulis tetap punya halaman yang menjelaskan masalah dan statusnya

**Batasan**

- Gambarnya memakai data perusahaan contoh, satu kasus tanpa gambar karena terjadi saat aplikasinya tidak bisa dibuka, dan satu kasus baru menunggu gambarnya.
- Semua 184 kasus sudah ditulis.
- Tautan ke layar yang dibuka di tab baru masih bisa memunculkan jendela konfirmasi berbahasa Inggris untuk beberapa layar. Klik biasa langsung membukanya.
- Laporan dari pengguna belum bisa diberi status atau dibalas dari aplikasi.

Isinya ditulis di [docs/tutorials](../tutorials/README.md).

## Isian cepat

`clickerp_smartfill` — Mengurangi ketikan: tempel, seret, atau terapkan preset.

**Letak:** Pengaturan ▸ ClickERP ▸ Isian Cepat · Pengaturan ▸ ClickERP ▸ Preset Isian

**Cara memakai**

1. Tempel teks atau seret berkas pada zona yang tersedia.
2. Periksa isian yang ditandai berkeyakinan rendah.
3. Simpan kombinasi yang sering dipakai sebagai preset.

**Kemampuan**

- Berjalan tanpa kunci AI
- Pelanggan yang hanya mirip ditandai **Baru dugaan** dan tidak dicentang; mencentangnya melepas **Nama Pelanggan Baru**, dan sebaliknya
- Preset tidak menimpa isian yang sudah ada
- [Standar Zero-Friction](../STANDAR_ZERO_FRICTION.md)

## Peran dan integrasi

`clickerp_roles` — Satu peran mengaktifkan seluruh hak yang dibutuhkan suatu jabatan.

**Letak:** Pengaturan ▸ ClickERP ▸ Pengguna & Peran

**Cara memakai**

1. Buka pengguna, lalu centang kartu perannya di **Hak Akses**. Tiap kartu menyebut yang boleh dan yang tidak; boleh lebih dari satu.
2. Hak pada semua aplikasi terkait ikut aktif; mencabut peran mencabut semuanya.

**Kemampuan**

- Enam belas templat peran, dari Staf Gudang sampai Direktur atau Pemilik
- Sales melihat semua dokumen tetapi hanya mengubah miliknya; gudang bekerja tanpa melihat harga beli
- Ringkasan seluruh perusahaan di Insights hanya dikirim ke bidang yang mengurusnya
- Penghubung antarmodul
- Pengayaan lead lewat layanan luar mati sampai Administrator menyalakannya
- [Rincian izin](../IZIN_DAN_PERAN.md) dan [konvensi integrasi](../KONVENSI_INTEGRASI.md)

## Pustaka sandi

`clickerp_vault` — Sandi AES-256-GCM dengan pergantian kunci, dipakai bersama oleh [SDM Terpadu](sdm.md#sdm-terpadu) dan [portal pengembalian dana](keuangan.md#portal-pengembalian-dana). Modul ini tidak punya layar.

- **Kunci setiap bidang berbeda:** `HCM_ENCRYPTION_KEY` untuk data karyawan dan `MONEY_ENCRYPTION_KEY` untuk data pelanggan di portal. Keduanya diisi di `.env`, tidak pernah di database.
- **Mengganti kunci:** tulis kunci baru di depan, misalnya `v2:…,v1:…`. Data baru memakai kunci pertama, dan data lama tetap terbaca selama kunci lamanya masih ada di belakangnya.

## Keamanan Masuk

`clickerp_login_security` — Kata sandi, kode masuk, dan kunci layar diatur di satu halaman. Setelah dipasang tidak ada yang berubah sampai administrator memilihnya.

**Letak:** Pengaturan ▸ User & Perusahaan ▸ Keamanan Masuk (administrator)

**Cara memulai**

1. Klik **Ingatkan Dulu**. Administrator, direktur, keuangan, dan SDM diingatkan menyiapkan kode dari ponsel. Tidak ada yang tertahan.
2. Buka **Belum Memakai Kode** untuk melihat siapa yang belum menyiapkannya.
3. Setelah semuanya siap, klik **Wajibkan**.

**Yang bisa dipilih**

| Pilihan | Isinya |
|---|---|
| Kode masuk, per peran | Tidak diminta, diingatkan, atau wajib |
| Kunci layar, per peran | Minta kata sandi lagi setelah sekian menit tidak dipakai |
| Keluar otomatis, per peran | Harus masuk lagi setiap sekian jam |
| Kata sandi | Panjang minimum, huruf dan angka, serta larangan memuat nama atau login |
| Kata sandi lama yang lemah | Dibiarkan, diingatkan, atau wajib diganti saat masuk |
| Salah kata sandi | Ditahan setelah berapa kali, dan berapa lama |
| Perangkat | Berapa hari perangkat diingat, dan berapa hari sesi yang tidak dipakai berakhir |

**Yang perlu diketahui**

- **Yang memegang beberapa peran** mengikuti pilihan yang paling ketat. Peran manajer membawa pilihan peran stafnya.
- **Yang wajib tetapi belum menyiapkan kodenya** dituntun memasang aplikasi autentikator sesudah kata sandinya benar. Sampai kodenya disiapkan, akun itu masih dilindungi kata sandi saja. Karena itu mulailah dengan **Ingatkan Dulu**.
- **Kode lewat email** mati dari awal. Nyalakan hanya setelah email percobaan dari **Pengaturan Umum** benar-benar sampai. Bila emailnya kemudian gagal terkirim, orang yang mengandalkannya tidak bisa masuk.
- **Ponsel hilang:** administrator membuka data penggunanya, lalu memilih **Nonaktifkan autentikasi dua-faktor**. Pemilik akun yang wajib memakai kode tidak bisa mematikannya sendiri.
- **Program lain** yang masuk dengan kata sandi milik pengguna yang wajib memakai kode akan ditolak. Pakai kunci API.
- **Kunci layar di gudang dan bengkel** menambah pekerjaan bagi pemakai pemindai, jadi susunan siap pakai tidak menyentuhnya.
- **Kata sandi lemah** diketahui saat orangnya masuk. Yang disimpan hanya tandanya, bukan kata sandinya.
- **Perubahan dari halaman ini** tercatat di riwayatnya. Perubahan lewat Pengaturan Umum atau data kelompok pengguna tidak tercatat di sini.
- **Bila modulnya dihapus**, batas waktu yang sudah dipilih tetap berlaku. Kosongkan dulu sebelum menghapusnya.

**Bila satu-satunya administrator kehilangan ponselnya**, jalankan perintah ini di komputer server, ganti `admin` dengan loginnya, lalu mulai ulang aplikasinya:

```bash
docker-compose exec db psql -U odoo -d clickerp -c "UPDATE res_users SET totp_secret = NULL WHERE login = 'admin'"
```

Bila yang macet adalah kode lewat email, matikan cara itu, lalu mulai ulang aplikasinya:

```bash
docker-compose exec db psql -U odoo -d clickerp -c "UPDATE ir_config_parameter SET value = 'False' WHERE key = 'clickerp_login.email_code'"
```

## Log Perubahan

`clickerp_change_log` — Siapa mengubah atau menghapus data penting, kapan, dan nilai sebelumnya. Berjalan sejak dipasang, tanpa menahan siapa pun.

**Letak:** Pengaturan ▸ User & Perusahaan ▸ Log Perubahan (administrator) · Penagihan ▸ Tinjauan ▸ Kontrol ▸ Log Perubahan (Direktur, Manajer Keuangan, dan Auditor)

**Cara memakai**

1. Pakai saringan **Dihapus**, **Rekening Bank**, **Hak Akses**, atau **Harga dan Produk**, atau ketik nama orang dan nama datanya.
2. Klik barisnya untuk melihat nilai sebelum dan sesudahnya.
3. Klik **Semua Perubahan Data Ini** untuk riwayat satu data dari awal.
4. Klik **Periksa Keutuhan** bila ingin memastikan catatannya tidak pernah diubah. Pemeriksaan yang sama berjalan sendiri tiap hari.

**Yang dicatat sejak awal**

| Data | Yang dicatat |
|---|---|
| Hak akses dan pengguna | Peran yang ditambah atau dicabut, akun yang dimatikan, penggantian kata sandi, dan kunci API |
| Rekening bank | Nomor, pemilik, dan tanda tepercaya |
| Harga dan produk | Harga jual, biaya, daftar harga, harga pemasok, pajak, dan kategori |
| Pelanggan dan pemasok | Nama, NPWP, batas kredit, termin, dan akun |
| Pembukuan | Akun, jurnal, pajak, dan tanggal penguncian |
| Pengaturan | Parameter sistem, tindakan otomatis beserta kodenya, pemasangan modul, Gerbang Persetujuan beserta penyetujunya, dan Kendali Penjualan |
| Penghapusan | Faktur, pembayaran, pesanan, pembelian, pengiriman, peluang, proyek, karyawan, slip gaji, dan pengeluaran |
| Ekspor | Siapa mengekspor data apa, berapa baris, dan kolom mana |

Administrator menambah atau mengurangi daftarnya di **Pengaturan ▸ User & Perusahaan ▸ Data yang Dicatat**. Hak akses, parameter sistem, tindakan otomatis, pemasangan modul, dan daftar itu sendiri selalu dicatat.

**Yang perlu diketahui**

- **Tidak ada layar yang bisa mengubahnya,** juga untuk administrator. Database menolak perubahan dan penghapusannya, dan modulnya tidak bisa dicopot dari aplikasi.
- **Disegel setiap 10 menit** dan disalin ke berkas di luar database. Berkas itu ikut dalam [pencadangan](#pencadangan) malam. Bila isi database diubah lewat jalan belakang, pemeriksaannya menunjukkan segel mana yang tidak cocok.
- **Auditor** membaca log ini tanpa catatan tentang karyawan. Di luar administrator, tiap orang hanya melihat catatan perusahaannya.
- **Yang disamarkan:** kata sandi, kunci, gaji, nomor rekening karyawan, serta nilai dan penerima jurnal gaji. Tercatat bahwa isinya berubah, tanpa menyebut isinya.
- **Beberapa kali simpan** dalam satu langkah menjadi satu catatan. Simpan tanpa perubahan tidak dicatat.
- **Hanya oleh Orang:** perubahan yang ikut terjadi karena fitur lain, misalnya biaya produk yang bergerak saat barang diterima, tidak dicatat supaya daftarnya tetap terbaca.

**Batasan saat ini**

- Pemilik server, dan administrator yang menulis kode sendiri di tindakan otomatis, tetap bisa mengubah database secara langsung. Kode itu sendiri tercatat, dan catatan yang diubah ketahuan dari salinannya di luar database.
- Perubahan lewat perintah langsung ke database tidak tercatat.
- Masuk yang gagal belum tercatat di sini.
- Perubahan yang terjadi saat modul dipasang atau diperbarui tidak dicatat.
- Catatannya tidak dihapus otomatis, jadi ukurannya terus bertambah.
- **Setelah memulihkan database dari cadangan,** pemeriksaannya menyebut salinan yang lebih baru. Pilih **Tindakan ▸ Mulai Salinan Baru** di Log Perubahan. Salinan lamanya tetap disimpan, dan kejadian itu ikut tercatat.

## Privasi Kontak

`clickerp_partner_privacy` — Nomor rekening dan NPWP pelanggan serta pemasok hanya terlihat lengkap oleh yang memerlukannya.

**Letak:** Pengaturan ▸ Privasi Kontak (administrator)

**Bawaannya:** peran Akuntan, Manajer Keuangan, Staf Pembelian, Manajer Pembelian & Gudang, Direktur, Auditor, dan administrator melihat nomor lengkap. Pengguna lain melihat empat angka terakhirnya, misalnya `••••1234`. Rekening dan NPWP punya daftar pembaca sendiri-sendiri, dan masing-masing bisa dimatikan.

**Yang ikut tersamar**

- Formulir, daftar, nama rekening di pilihan, hasil ekspor, dan jawaban asisten AI.
- Riwayat perubahan di kontaknya, bagi semua orang. Nomor lama yang sudah tercatat di sana ikut disamarkan saat modul ini dipasang. Perubahan lengkapnya ada di [Log Perubahan](#log-perubahan).

**Yang tetap jalan bagi yang melihat samarannya**

- Mengisi NPWP atau rekening baru, dan menggantinya dengan mengetik nomor lengkap.
- Mencari kontak dengan nomor lengkap. Sepotong nomor tidak menemukan apa-apa, supaya isinya tidak bisa ditebak.
- Membuat penawaran, faktur, dan cetakan. Dokumennya memakai nomor aslinya.

**Yang tidak disamarkan:** rekening dan NPWP perusahaan Anda sendiri, karena sales menyebutkannya ke pelanggan.

**Batasannya**

- NPWP pelanggan tetap tercetak di penawaran, surat jalan, dan fakturnya, jadi terbaca oleh yang membuka dokumennya.
- Nomornya disamarkan di layar, bukan disandikan di database. Rekening karyawan dan NIK punya pembatas sendiri di [SDM](sdm.md#sdm-terpadu).

## Pencadangan

`clickerp_backup` — Data dicadangkan tiap malam dan dibuktikan bisa dipulihkan, tanpa ada yang harus mengingatnya.

**Letak:** Pengaturan ▸ Pencadangan (administrator)

**Yang berjalan sendiri**

- Database dan lampirannya dicadangkan pada jam yang diatur. Bila servernya mati pada jam itu, pencadangannya menyusul.
- Setiap cadangan dibaca ulang seluruhnya sebelum dicatat berhasil.
- Sebulan sekali, cadangan terbaru dipulihkan ke database percobaan dan jumlah isinya dicocokkan.
- Yang lama dirapikan: bawaannya tujuh harian, empat mingguan, dan enam bulanan. Semua cadangan dua hari terakhir selalu disimpan, termasuk yang Anda buat sendiri sebelum pekerjaan besar.
- Administrator mendapat kartu di Insights bila cadangannya terlambat, gagal, atau layanannya tidak berjalan.

**Yang tetap Anda kerjakan:** memasang tempat kedua di luar komputer server, menyandikannya, dan menyimpan kunci pembukanya di luar server. Salinan kunci sandi di `.env` juga disimpan terpisah. Caranya di [petunjuk pemasangan](../INSTALASI.md#mencadangkan-dan-memulihkan).

**Batasannya:** cadangan di komputer server tidak bersandi. Kartu peringatannya hanya terlihat di dalam aplikasi, jadi server yang mati total tidak bisa memberi tahu siapa pun.

## Merek dan tema

`clickerp_brand` — Identitas dan tampilan ClickERP (`clickerp_brand` dan `clickerp_theme`).

**Letak:** Tombol matahari atau bulan di bilah atas, atau menu profil ▸ Tema gelap

**Cara memakai**

1. Klik tombol bulan di bilah atas untuk tema gelap, dan matahari untuk kembali terang. Pilihannya diingat di peramban itu.
2. Klik bilah **Pesan** di tepi kanan formulir untuk membuka percakapan, catatan, dan aktivitasnya. Klik panah ganda untuk melipatnya lagi.

**Kemampuan**

- Warna, huruf, dan ikon yang seragam
- Halaman masuk bertema
- Ikon dan warna ClickERP saat aplikasinya dipasang di layar utama ponsel (Android dan iOS) atau di komputer, juga di halaman saat internet terputus
- Email **Ringkasan Berkala** memakai nama perusahaan dan ClickERP, tanpa promosi aplikasi lain dan tanpa gambar dari server luar. Tips bawaannya tidak dikirim; tips yang Anda tulis sendiri tetap dikirim
- Channel di **Diskusi** yang bisa dibaca semua orang ditandai **Terbuka untuk semua karyawan**. Saat membuat channel, pilih siapa yang boleh bergabung. Channel lama tidak diubah
- Kotak pesan yang terlipat menampilkan jumlah pesan, aktivitas, dan lampiran. Angka aktivitasnya merah bila ada yang terlambat. Catatan otomatis dari sistem tidak ikut dihitung.
- Pilihan buka atau lipat diingat per jenis dokumen. Tiket pelanggan terbuka sejak awal, dan tautan dari notifikasi selalu membuka pesannya.
- [Design system](../dashboard.md)

**Batasan saat ini**

- Pilihan buka atau lipat tersimpan di peramban itu saja. Di layar sempit percakapannya tetap di bawah formulir.
- Ponsel yang sudah memasang ClickERP bisa masih menampilkan warna lama. Hapus, lalu pasang lagi dari peramban.
- Sebagian layar Product Intelligence dan Spreadsheet belum disesuaikan untuk tema gelap.
