# Penjualan, Pemasaran, dan Layanan

Mengelola hubungan pelanggan setelah kontak pertama: langganan, kampanye, tiket, janji temu, dan pekerjaan lapangan.

[← Kembali ke README](../../README.md) · [Semua dokumen](../README.md) · [Tutorial langkah demi langkah](../../tutorial/README.md)

| Modul | Kegunaan |
|---|---|
| [Tutup Peluang](#tutup-peluang) | Penawaran, peluang, dan Inquiry yang kalah ditutup sekaligus beserta alasannya. |
| [Prakiraan penjualan](#prakiraan-penjualan) | Nilai dan tanggal peluang diisi sekaligus dari penawarannya. |
| [Permintaan dari situs](#permintaan-dari-situs) | Formulir kontak di situs langsung menjadi peluang di CRM. |
| [Penawaran](#penawaran) | Surat penawaran bermerek perusahaan dengan identitas salesperson. |
| [Kendali Penjualan](#kendali-penjualan) | Termin, uang muka, dan minimum pesanan di luar standar menunggu persetujuan. |
| [Termin Bertahap](#termin-bertahap) | Pembayaran menurut kejadian: saat dikonfirmasi, saat barang siap, sebelum kirim, atau setelah berita acara. |
| [Konfirmasi Order](#konfirmasi-order) | Data pesanan dicocokkan dan disetujui pelanggan sebelum pesanan dikonfirmasi. |
| [Pasokan Pesanan](#pasokan-pesanan) | Status tiap barang di pesanan, dan PO yang dibuat langsung dari kebutuhannya. |
| [Kirim Langsung](#kirim-langsung) | Pemasok mengirim langsung ke pelanggan, tanpa lewat gudang. |
| [Pinjaman Demo](#pinjaman-demo) | Unit contoh yang dipinjam pelanggan, dan kapan kembalinya. |
| [Kartu Garansi](#kartu-garansi) | Garansi tiap barang, perpanjangannya, riwayat klaim, dan biayanya. |
| [Cocokkan PO](#cocokkan-po-pelanggan) | PO pelanggan dibandingkan dengan penawaran sebelum pesanan dikonfirmasi. |
| [Laporan Penjualan](#laporan-penjualan) | Target, hasil per sales, dan laporan bulanan dari dokumen yang sudah ada. |
| [Performa dan Beban Sales](#performa-dan-beban-sales) | Indeks tiap sales, bebannya sekarang, dan apakah ia masih sanggup menerima prospek. |
| [Kontribusi Penjualan](#kontribusi-penjualan) | Siapa saja yang ikut menghasilkan sebuah pesanan, dan usulan pembagian komisinya. |
| [Pembagian Prospek](#pembagian-prospek) | Usulan sales untuk tiap Inquiry baru beserta sebabnya, dalam mode bayangan. |
| [Langganan](#langganan) | Penjualan berulang dengan penagihan otomatis. |
| [Otomasi pemasaran](#otomasi-pemasaran) | Kampanye bercabang yang berjalan sendiri menurut perilaku pelanggan. |
| [WhatsApp](#whatsapp) | Kirim penawaran dan faktur dari dokumennya, dengan status kembali ke sana. |
| [Riwayat PJ](#riwayat-pj) | Siapa penanggung jawab pelanggan, sejak kapan, dan mengapa berganti. |
| [Profil Kontak](#profil-kontak) | Hubungan antarperusahaan, peran orangnya, beberapa industri, dan media sosial. |
| [Perlindungan Pelanggan](#perlindungan-pelanggan) | Pelanggan terlindungi setelah ditawari atau membeli, dan pergantian PJ-nya disetujui. |
| [Proyek Pasar](#proyek-pasar) | Tender dan proyek yang ditemukan sales sebelum pembelinya diketahui. |
| [Jaminan Tender](#jaminan-tender) | Jaminan diingatkan sebelum habis, dan uangnya terlihat sampai kembali. |
| [Titip Jual](#titip-jual) | Barang titipan pemasok, dan barang yang dititipkan ke toko. |
| [Helpdesk](#helpdesk) | Tiket dukungan dengan target layanan (SLA), barang, dan garansinya. |
| [Kalibrasi alat pelanggan](#kalibrasi-alat-pelanggan) | Alat yang pernah dikirim diingatkan, ditawarkan, dan dicatat hasil kalibrasinya. |
| [Layanan lapangan](#layanan-lapangan) | Pekerjaan di lokasi pelanggan, dari jadwal sampai tagihan. |
| [Janji temu](#janji-temu) | Halaman publik untuk memesan waktu bertemu. |

## Tutup Peluang

`clickerp_pi_inquiry` — Penawaran, peluang, dan Inquiry yang kalah ditutup sekaligus dengan satu alasan.

**Letak:** tombol **Tandai Kalah** di penawaran dan Inquiry · tombol **Gagal** di peluang

1. Klik tombolnya, lalu pilih alasannya. **Pesaing** dan **Harga Pesaing** boleh dikosongkan.
2. Lepas centang dokumen yang tidak ikut ditutup, lalu klik **Tutup**.

- Yang masih punya penawaran aktif atau pesanan tetap terbuka, dan sebabnya disebutkan.
- **Batal** di penawaran tetap tanpa alasan, untuk salah ketik atau penawaran dobel.
- Pesanan yang batal mengembalikan Inquiry ke status sebelum Menang.
- Alasan dan pesaingnya terbaca di **Alasan Kalah** pada Laporan Tim. Alasannya terhapus bila dokumennya dibuka lagi.

## Prakiraan penjualan

`clickerp_pi_inquiry` — Nilai dan Perkiraan Penutupan peluang diusulkan dari penawarannya, lalu diisi sekaligus.

**Letak:** CRM ▸ Laporan ▸ Prakiraan, tombol **Isi dari Penawaran**

**Cara memakai**

1. Klik **Isi dari Penawaran**. Yang tampil adalah peluang di layar yang nilai atau tanggalnya kosong, atau tanggalnya sudah lewat.
2. Ubah yang tidak cocok. Untuk tender, ganti tanggalnya dengan perkiraan pengumuman pemenang.
3. Klik **Isi Peluang**.

**Aturannya**

- Nilainya dari penawaran terakhir yang dikirim, sebelum pajak. Tanggalnya dari masa berlaku penawaran itu.
- Angka yang diisi orang tidak ditimpa. Hasil isian dari sini diusulkan lagi bila penawarannya direvisi.
- Penawaran yang lewat masa berlaku tidak memberi tanggal, dan mata uang tanpa kurs tidak memberi nilai. Alasannya tertulis di kolom Catatan.
- Peluang yang lewat Perkiraan Penutupan tampil sebagai satu baris di **Pekerjaan Saya** milik salesnya.
- Peluang yang sudah berhasil tanpa tanggal tidak tampil di Prakiraan. Datanya tidak diubah.

**Batasan saat ini**

- Beberapa penawaran untuk satu peluang tidak dijumlahkan. Yang dipakai hanya yang terakhir, dan jumlahnya disebut di Catatan.

## Permintaan dari situs

`clickerp_website_crm` — Formulir di halaman Hubungi Kami langsung menjadi peluang di CRM, lengkap dengan penanggung jawabnya. Terpasang sendiri bila Situs Web dan CRM ada.

**Letak:** Website ▸ Konfigurasi ▸ Pengaturan, bagian **Permintaan dari Formulir Kontak** · Website ▸ Laporan ▸ Halaman yang Berujung Permintaan

**Cara memakai**

1. Pilih **Salesperson** dan **Tim Penjualan** yang menerima permintaan. Boleh dikosongkan.
2. Kirim satu formulir percobaan dari situs, lalu periksa peluangnya di CRM.

**Aturannya**

- Bila kosong, permintaan masuk ke ketua tim penjualan pertama, atau ke Manajer Penjualan bila tidak ada ketua.
- Subjek menjadi judul peluang; nama, perusahaan, telepon, email, dan pesannya masuk ke kolomnya masing-masing.
- Halaman kontak yang sudah pernah disunting tidak diubah. Bila formulirnya masih mengirim email, ganti tindakannya menjadi **Buat Peluang** di penyunting situs.
- Ingin tetap menerima lewat email? Sunting formulirnya di penyunting situs; pilihan itu tidak ditimpa pembaruan.

**Halaman yang berujung permintaan**

Buka **Website ▸ Laporan ▸ Halaman yang Berujung Permintaan**. Tiap halaman menampilkan pengunjung, permintaan, penawaran, dan pesanannya, juga menurut sumber tautannya.

- Kata kunci masuk lewat **Impor dari Search Console** (ZIP atau CSV ekspornya). Rentang yang sama diganti, bukan ditambah.
- Halaman yang formulirnya masih mengirim email ditandai paling atas.
- Isinya hanya jumlah, tanpa data pengunjung. Nilai pesanan hanya untuk yang boleh melihat penjualan.

**Batasan saat ini**

- Impor Search Console belum dicoba dengan ekspor asli.
- Alamat email perusahaan tidak lagi menerima salinannya. Yang diberi tahu adalah penanggung jawabnya.
- Berlaku untuk halaman kontak bawaan. Formulir lain yang dibuat sendiri mengikuti tindakan yang dipilih di penyuntingnya.

## Penawaran

`clickerp_quotation` — Surat penawaran bermerek perusahaan dengan identitas salesperson.

**Letak:** Penjualan ▸ Konfigurasi ▸ Format Penawaran · Penjualan ▸ Konfigurasi ▸ Profil Sales · Penjualan ▸ Pesanan ▸ Profil Sales Saya

**Cara memakai**

1. Manajer Penjualan membuka **Format Penawaran**: unggah logo atas dan bawah, lalu isi slogan, Catatan, rekening, serta Syarat dan Ketentuan. Isi ini sama untuk semua orang.
2. Setiap sales mengisi **Profil Sales Saya**: nama, email, telepon, dan website yang tercetak di penawarannya.
3. Buat penawaran seperti biasa. **Stock Status** dan **WTY** terisi sendiri dan dapat diubah per baris.

**Bahasa surat**

Judul, label, tanggal, dan terbilangnya mengikuti **Bahasa** di kontak pelanggan: Indonesia, atau Inggris untuk bahasa lain. Sales tidak perlu memilih apa pun.

- Pelanggan yang bahasanya belum diisi mendapat surat berbahasa Indonesia. Bahasa Inggris tampil sebagai pilihan di kontak setelah diaktifkan di **Pengaturan**, bagian **Bahasa**.
- Ingin satu bahasa untuk semua? Pilih di **Format Penawaran ▸ Bahasa Surat**.
- **Syarat dan Ketentuan** punya isian Inggris sendiri. Untuk **Catatan**, tampilkan kolom **Judul (Inggris)** dan **Isi (Inggris)** lewat pilihan kolom. Yang kosong memakai teks Indonesianya.
- **Stock Status** dan **WTY** tercetak sebagai "Status Stok" dan "Garansi" di surat Indonesia. Di surat Inggris, `Indent 45 hari` menjadi "Indent 45 days" dan `12 bln` menjadi "12 months". Kalimat yang diketik sales sendiri tidak diterjemahkan, begitu juga nama barang dan **Keterangan**.
- Judul email umum ikut berbahasa Indonesia, misalnya "Penawaran S00012 dari PT Contoh". Judul yang sudah Anda ubah sendiri tidak disentuh.

**Stock Status**

| Stok di lokasi siap jual yang belum dipesan pelanggan lain | Yang tertulis |
|---|---|
| Cukup | `Ready` |
| Ada sebagian | `Ready 2, sisanya Indent 45 hari` |
| Kosong | `Indent 45 hari` |

- **Yang dihitung hanya lokasi Siap Jual.** Tandanya ada di Inventaris ▸ Konfigurasi ▸ Lokasi, atau di gudangnya untuk satu gudang sekaligus. Stok utama menyala dari awal, sedangkan penerimaan, pemeriksaan mutu, pengemasan, keluaran, dan karantina mati. Matikan juga untuk retur, unit demo, atau barang rusak; sublokasinya ikut.
- Pengiriman pelanggan hanya mengambil barang dari lokasi siap jual, dan Pembelian tetap melihatnya sebagai kurang bila yang ada hanya di lokasi lain. Produksi dan mutasi antar lokasi tidak berubah.
- **Lama indent** diambil dari versi penawaran produk. Bila kosong, dari Lama Waktu produk, lalu dari lama kirim pemasok utamanya. Bila semuanya kosong, atau pemasoknya masih berisi bawaan 1 hari, hanya tertulis `Indent`.
- **Selama draf** isinya selalu mengikuti stok, juga saat dicetak dan dikirim. **Setelah terkirim** isinya tetap. Bila barang yang dijanjikan `Ready` ternyata habis, pita kuning muncul di atas penawaran.
- **Teks yang Anda ketik sendiri** tidak ditimpa, misalnya "Indent 10 hari" atau "Ready di gudang pemasok". Kosongkan untuk kembali otomatis.
- **Tanggal kirim mengikuti hari indent** saat pesanan dikonfirmasi, dan barang yang `Ready` dijadwalkan hari itu juga walau Lama Waktu produknya terisi. Teks yang Anda ketik sendiri dalam hari, minggu, atau bulan juga terbaca. Janji Pengiriman di pesanan dan Lama Waktu baris yang Anda ubah tetap didahulukan. Satu baris punya satu tanggal, jadi barang yang siap sebagian tetap dijadwalkan pada tanggal sisanya; Gudang boleh mengirimnya lebih dulu.
- Penyebutan stok sebagian dan pemakaian lama kirim pemasok bisa dimatikan Manajer Penjualan di **Format Penawaran**.

**Harga Terakhir**

Kolom **Harga Terakhir** di baris penawaran menunjukkan harga bersih dan tanggal penjualan terakhir produk itu ke pelanggan yang sama, termasuk cabangnya. Klik ikon riwayat di sebelahnya untuk melihat semua penjualannya.

- Yang dibaca hanya pesanan yang sudah dikonfirmasi dan yang memang boleh Anda buka. Barang gratis dilewati. Harganya setelah diskon, dalam satuan dan mata uang pesanan itu.
- Kolomnya bisa disembunyikan lewat pilihan kolom. Biaya dan laba tidak pernah ditampilkan.

### Barang mundur dan modal naik

| Yang terjadi | Yang diterima |
|---|---|
| Barang pesanan baru tersedia sesudah jadwal kirimnya | Sales pemiliknya mendapat saran di **Insights** berisi tanggal lama, tanggal baru, dan nama barangnya, beserta draf pesan untuk pelanggan. Atasannya ikut dikabari; bila atasannya belum diisi di data karyawan, pemimpin tim penjualannya |
| Modal naik saat penawarannya masih terbuka: harga di kutipan pemasok, biaya mendarat, atau kurs | Sales pemiliknya melihat pita kuning di penawaran dan mendapat saran untuk meninjau harganya |

- **Kolom Perkiraan Lengkap** di daftar pesanan menampilkan kapan semua barangnya tersedia: tanggal, **Siap**, **Disiapkan Pembelian**, atau **Belum dipesan**. Saringan **Barang Mundur** mengumpulkan yang melewati jadwal kirim dan yang belum datang padahal tanggalnya sudah lewat.
- Satu saran untuk setiap perubahan. Tanggal yang mundur lagi, atau harga yang naik lagi, memunculkan saran baru.
- Saran barang mundur selesai setelah pelanggan dikirimi pesan dari pesanan itu, atau **Janji Pengiriman** diperbarui. Pesannya tetap Anda yang mengirim.
- Tanda modal naik hilang setelah harganya diubah atau **Harga Tetap** diklik. Pesanan yang sudah dikonfirmasi tidak ikut ditandai.
- Bawaannya setiap kenaikan modal dikabarkan. Finance bisa menaikkan batasnya di **Pengaturan Sourcing**, misalnya hanya di atas 5%.
- Harga beli, nama pemasok, dan besar kenaikannya tidak pernah ditampilkan ke sales.

**Batasan saat ini**

- Tanggalnya berasal dari **Perkiraan Kedatangan** di order pembelian. Bila tanggal itu sudah lewat dan barangnya belum tiba, daftarnya bertulis "belum datang". Sales baru dikabari setelah Pembelian mengisi tanggal barunya.
- Kenaikan ongkos kirim dan bea terbaca setelah analisis biaya barunya disetujui. Kenaikan kurs terbaca setelah melewati **Ambang selisih kurs**; bila ambangnya 0, kurs tidak diperiksa.
- Harga beli yang diubah langsung di data produk, atau order tanpa kutipan, belum terbaca.
- Kabar lewat telepon tidak terbaca. Ubah **Janji Pengiriman** atau abaikan sarannya.

**Siapa salesperson-nya**

| Pengguna | Yang terjadi |
|---|---|
| Sales biasa | Selalu dirinya sendiri dan tidak dapat diganti. |
| Punya hak **Pilih Salesperson** | Boleh memilih sales lain; identitas di surat ikut berganti. Pembuat aslinya tetap tercatat. |

Manajer Penjualan otomatis punya hak itu. Untuk pengguna lain, aktifkan di **Pengaturan ▸ ClickERP ▸ Pengguna & Peran**.

**Alamat tujuan untuk pelanggan dengan beberapa proyek**

Bila pelanggan punya dua alamat pengiriman atau lebih, isian **Alamat Tujuan** tampil di penawaran dan pesanan. Selama alamatnya masih pilihan otomatis, ada pengingat di bawahnya. Pelanggan dengan satu alamat tidak mendapat isian tambahan. Alamat proyek ditambahkan di kontak pelanggan, tab **Kontak**, dengan tipe **Pengiriman**; yang ditulis di tab **Alamat Lain** belum ikut ditawarkan.

**Templat email dan WhatsApp per sales**

Di Profil Sales ada tab **Templat Email** dan **Templat WhatsApp**. Teks awal sudah tersedia dan contoh hasilnya langsung terlihat.

- Saat **Kirim** atau **Kirim WA** diklik, templat teratas milik salesperson penawaran itu terisi sendiri. Yang lain dapat dipilih di layar kirim.
- Sales biasa hanya mendapat templatnya sendiri dan templat umum. Pemegang hak **Pilih Salesperson** mendapat templat sales yang dipilih.
- Tanpa templat pribadi, untuk Pro Forma, dan setelah pesanan dikonfirmasi, yang dipakai adalah templat umum.
- Penerima, lampiran PDF, izin nomor, dan aturan STOP tetap sama.

**Bila emailnya gagal keluar**

Status **Penawaran Terkirim** berarti sudah dikirim, belum tentu sampai. Bila emailnya gagal keluar, pita merah di atas penawaran menyebut penerima dan sebabnya. Benahi sebabnya, lalu klik **Kirim Ulang**. Pitanya hilang setelah kiriman itu berhasil.

**Brosur ikut terkirim**

Brosur produk di penawaran otomatis ikut saat **Kirim** dan **Kirim WA**.

- **Email:** brosur menjadi lampiran sesudah PDF penawaran. Hapus lampirannya bila tidak perlu.
- **WhatsApp:** tiap brosur menjadi pesan sendiri sesudah pesan penawaran. Matikan **Kirim** pada brosur yang tidak perlu. Brosur batal terkirim bila pesan penawarannya gagal.
- Yang ikut hanya brosur berstatus **Disetujui** dan masih berlaku di **Product Intelligence ▸ Kreatif**, satu brosur terbaru untuk tiap produk. Satu brosur untuk beberapa produk cukup terkirim sekali.
- Produk tanpa brosur disebutkan di layar kirim beserta alasannya. Penawaran tetap dapat dikirim. Jasa tidak diperiksa.

**Ajukan Diskon**

Bila pelanggan meminta diskon, klik **Ajukan Diskon** di penawaran, lalu isi **Disc.%** atau **Harga Baru**. Status tiap baris langsung terlihat.

- **Masih di atas batas:** diskon langsung berlaku tanpa persetujuan.
- **Di bawah batas:** pilih alasannya, lalu klik **Ajukan**. Yang memutuskan hanya orang yang diberi peran **Penyetuju Diskon**, berapa pun besarnya.
- **Anda sendiri Penyetuju Diskon dan punya atasan yang juga Penyetuju Diskon:** klik **Ajukan**. Atasan itu yang memutuskan, dan namanya tertulis di jendela pengajuan. Atasan dibaca dari data karyawan; yang tidak memegang peran ini dilewati, lalu naik ke atasan berikutnya.
- **Anda sendiri Penyetuju Diskon dan tidak punya atasan seperti itu:** klik **Ajukan & Setujui**. Diskon langsung berlaku, dan riwayatnya mencatat pemohon, penyetuju, alasan, harga lama, dan harga baru dengan tanda **Disetujui Sendiri**. Bila harganya rugi atau biayanya belum diisi, muncul peringatan dulu. Ingin diputuskan penyetuju lain? Klik **Ajukan Saja**.
- **Selama menunggu:** layar kirim email dan WhatsApp mengingatkan bahwa pesannya masih memakai harga lama. Mengirimnya tetap boleh.
- **Setelah disetujui:** harga baru masuk ke penawaran dan pemohon diberi tahu. Penawaran yang sudah terkirim menjadi **Revisi 1**, **Revisi 2**, dan seterusnya dengan nomor yang sama, seperti saat Anda mengklik **Buat Revisi**, lalu siap dikirim ulang. PDF mencantumkan "Rev. 1".
- **Setelah ditolak:** harga tidak berubah dan alasannya tercatat. Sales boleh mengajukan lagi.
- Mengubah produk, jumlah, harga, atau pelanggan selagi menunggu membatalkan pengajuan.

Harga di bawah batas yang diketik langsung di penawaran juga ditahan: **Kirim**, **Kirim WA**, dan **Konfirmasi** menunggu persetujuan. Harga yang sudah lolos saat dikirim tidak ditahan lagi saat dikonfirmasi, meskipun biaya naik sesudahnya. Penahan dapat dimatikan di **Format Penawaran ▸ Tahan Harga di Bawah Batas**.

**Penyetuju boleh mengubah angkanya.** Di baris pengajuan ia mengisi **Disc.%** atau harga **Disetujui**, **Min. Jumlah**, dan bila perlu **Maks. Jumlah**, lalu klik **Setujui**. Yang diminta tetap terbaca di sebelahnya.

- Angka itu yang mengikat. Sales boleh menaikkan harga atau jumlahnya, tetapi yang lebih rendah harus diajukan lagi, juga setelah pesanan dikonfirmasi dan saat pelanggan mengubah jumlah di portal.
- Disetujui untuk jumlah yang lebih banyak, misalnya diminta 5 dan disetujui minimal 10? Harga lama tetap berlaku sampai sales mengklik **Pakai Harga Disetujui**, yang menyesuaikan jumlah dan harganya sekaligus.
- Harga di atas batas memang bebas dipakai sales tanpa pengajuan, jadi **Min. Jumlah** hanya mengikat harga yang di bawah batas.
- **Min. Jumlah** terisi jumlah yang diminta. **Maks. Jumlah** kosong berarti tanpa batas, dan terisi sendiri bila barangnya dijual rugi, supaya kerugiannya tidak membesar.

**Setelah pesanan dikonfirmasi,** harga di bawah batas tidak bisa disimpan langsung. Klik **Ajukan Diskon** di pesanan yang sama; begitu disetujui, harga barunya langsung berlaku. Kenaikan harga dan perubahan yang tidak menambah risiko langsung tersimpan. Setiap perubahan harga tercatat di riwayat beserta harga lamanya.

Batasnya sama dengan **Batas Bawah** di Rincian Harga pada Inquiry. Bila biaya produk belum diketahui, pembandingnya daftar harga.

**Yang perlu disiapkan:** beri peran **Penyetuju Diskon** kepada orang yang ditunjuk di Pengaturan ▸ Pengguna. Peran ini tidak didapat otomatis, termasuk oleh Manajer Penjualan dan Administrator. Tanpa penyetuju, diskon di bawah batas tidak dapat diajukan.

**Merevisi penawaran**

Satu penawaran dapat direvisi berkali-kali tanpa membuat penawaran baru. Nomornya tetap; PDF mencantumkan "Rev. 1", "Rev. 2", dan seterusnya.

1. Di penawaran yang sudah terkirim, klik **Buat Revisi**. Penawaran kembali menjadi draf dan dapat diubah.
2. Ubah isinya. Klik **Lihat Perubahan** untuk membandingkannya dengan versi yang dipegang pelanggan.
3. Klik **Kirim** atau **Kirim WA**. Isi yang terkirim tersimpan sebagai versi baru.

- **Terkunci setelah terkirim:** pelanggan, produk, jumlah, harga, diskon, pajak, termin, DP, dan keterangan. Masa berlaku, salesperson, dan nomor PO tetap dapat diubah.
- **Semua versi** ada di tombol **Versi**. Versi terkirim tidak dapat diubah atau dihapus, dan tidak memuat harga beli atau margin.
- **Bandingkan** dua versi mana pun: harga, jumlah, baris yang ditambah atau dihapus, termin, dan DP.
- **Batalkan Revisi** mengembalikan versi sebelumnya selama isinya belum berubah.
- **Pelanggan di portal** hanya dapat menyetujui atau membayar versi terbaru. Selama revisi disusun, ia melihat pemberitahuan bahwa penawaran sedang diperbarui, bukan isi drafnya.
- Pembayaran yang masuk untuk versi lama tetap tercatat, tetapi tidak mengonfirmasi pesanan. Salesperson diberi tahu.

**Nomor penawaran:** isi **Format Nomor**, misalnya `Q.{nomor}/QUO/{bulan}/{tahun}`. Kosong berarti nomor tetap seperti sebelumnya.

**Batasan saat ini**

- Di surat berbahasa Inggris, nama barang, **Keterangan**, dan kalimat yang diketik sales sendiri tidak ikut diterjemahkan.
- Kolom Disc.% hanya muncul bila ada baris yang berdiskon.
- Penawaran lama tidak mendapat Format Nomor baru.
- Nomor WhatsApp jalur resmi di luar 24 jam tetap memakai template resmi, bukan templat pribadi.
- Brosur harus PDF, PNG, JPG, atau WebP, paling besar 25 MB. Lewat WhatsApp, brosur perlu alamat publik ClickERP dan tidak dapat dikirim di jalur resmi di luar 24 jam.
- Penahan harga tidak mencegah sales mengunduh PDF atau membuka pratinjau. Bagian paket, hadiah promo, dan ongkos kirim tidak diperiksa.
- Riwayat menyimpan isi tiap versi, bukan berkas PDF-nya. Perubahan yang terjadi sebelum pembaruan 24 Desember 2026 tidak dapat dipulihkan; penawaran yang saat itu sedang terkirim menjadi versi pertamanya.
- Peringatan yang ditulis di produk tampil di penawaran begitu barangnya dimasukkan, misalnya “butuh kabel tambahan”. Peringatan untuk pembelian ditulis terpisah dan tampil di PO.
- Penawaran yang pernah terkirim tidak dapat dihapus, hanya dibatalkan.
- Email dikirim dari alamat akun salesperson, bukan dari email di Profil Sales.

## Kendali Penjualan

`clickerp_sale_control` — Termin, uang muka, minimum pesanan, tunggakan, dan batas kredit di luar standar menunggu persetujuan.

**Letak:** Penjualan ▸ Konfigurasi ▸ Kendali Penjualan · Penjualan ▸ Pesanan ▸ Pengajuan Syarat Khusus

**Yang perlu disiapkan**

1. Administrator membuka **Kendali Penjualan** dan memilih **Penyetuju**. Boleh lebih dari satu; cukup satu yang menyetujui.
2. Isi **Termin Standar** dan **DP Standar**. Ini dipakai untuk semua pelanggan yang belum punya standar sendiri.
3. Pelanggan yang perlakuannya berbeda: penyetuju mengisi termin dan DP-nya di kontak, tab **Sales & Purchase**.
4. Produk yang punya minimum: isi **Minimum Pesanan** di produk, tab **Penjualan**, dalam satuan dasarnya.
5. Bila pelanggan yang menunggak perlu ditahan, nyalakan **Tahan penawarannya** di **Kendali Penjualan**, lalu isi batas hari dan nilainya. Bawaannya mati.
6. Bila piutang pelanggan perlu dibatasi, pilih **Beri peringatan** atau **Tahan sampai disetujui** di bagian **Batas Kredit**. **Batas Kredit Umum** berlaku untuk pelanggan tanpa batas sendiri; batas khusus diisi di kontak, tab **Penagihan**. `0` berarti tidak dibatasi.

**Cara memakai**

Penawaran baru langsung terisi termin dan DP standar, jadi penawaran biasa tidak perlu langkah tambahan. Draf dengan syarat lain tetap dapat disimpan, tetapi **Kirim**, **Kirim WA**, dan **Konfirmasi** ditahan bila:

| Keadaan | Contoh |
|---|---|
| Pelunasan lebih lama dari standar | 60 hari, padahal standarnya 30 hari |
| DP lebih kecil dari standar | DP 10%, padahal standarnya 20% |
| Jumlah di bawah minimum | Diminta 12, minimumnya 24 |
| Pelanggan menunggak, bila penahannya dinyalakan | Tagihan Rp 40 juta lewat jatuh tempo 45 hari, batasnya 30 hari dan Rp 10 juta |
| Piutang melewati batas kredit, bila penahannya dipilih | Batas Rp 100 juta, piutang Rp 90 juta, penawaran ini menambah Rp 20 juta |

1. Klik **Ajukan Persetujuan**, tulis alasannya, lalu klik **Ajukan**. Satu pengajuan mencakup termin, DP, minimum, tunggakan, dan batas kredit sekaligus.
2. Penyetuju melihat yang diminta, standarnya, dan piutang pelanggan. Di bagian **Yang Disetujui** ia boleh mengubah termin, DP, minimum pesanan, dan batas nilainya, lalu klik **Setujui**, atau **Tolak** dengan alasan.
3. Setelah disetujui, penawaran dapat dikirim seperti biasa.
4. Termin pesanan yang sudah dikonfirmasi: klik **Ajukan Termin**, pilih termin barunya, lalu tulis alasannya. Termin berganti sendiri setelah disetujui. Termin yang lebih aman bisa langsung diganti.

**Aturannya**

- Harganya juga tertahan? Jendelanya memuat harga dan syarat sekaligus dengan satu catatan. Penyetuju Diskon dan penyetuju syarat tetap memutuskan bagiannya sendiri, dan yang memegang kedua hak memutuskan dari satu layar. Bila ia sendiri yang mengajukan, **Ajukan & Setujui** memutuskan keduanya sekaligus.
- **Penyetuju yang mengajukan sendiri:** sama seperti diskon. Bila atasannya juga penyetuju, atasan itu yang memutuskan dan namanya tertulis di jendela pengajuan. Bila tidak, misalnya Direktur, ia mengklik **Ajukan & Setujui** dan tidak menunggu bawahannya. Riwayatnya ditandai **Disetujui Sendiri**. Atasan dibaca dari data karyawan.
- Selain itu, pemohon tidak dapat menyetujui pengajuannya sendiri. Persetujuan paksa juga tidak berlaku.
- Persetujuan gugur bila pelanggan berganti, total naik melewati **Berlaku Sampai Nilai**, atau syaratnya menjadi lebih berisiko. Total yang turun tetap sah.
- Termin atau DP yang diubah penyetuju langsung masuk ke penawarannya dan mengikat seluruh persetujuan itu, juga bila yang diminta sebenarnya hal lain. Contoh: boleh di bawah minimum, asal DP 50%.
- Syarat yang ditetapkan penyetuju tetap mengikat setelah pesanan dikonfirmasi, walau standarnya lebih longgar. Terminnya hanya berubah lewat **Ajukan Termin**, dan jumlah di bawah minimum hanya bisa dikurangi lagi oleh penyetuju.
- Persetujuan termin yang lebih baru menggantikan yang lama.
- Minimum yang dinaikkan penyetuju, misalnya diminta 5 dan disetujui 8, menahan penawaran sampai jumlahnya mencapai 8. Kenaikan nilainya sudah termasuk persetujuan itu.
- Termin seperti "30% sekarang, sisanya 60 hari" dibaca sebagai DP 30%. Termin yang lunas sebelum barang berangkat dibaca sebagai 0 hari.
- Minimum dihitung per varian. Satuan jual dikonversi, dan baris dengan produk yang sama dijumlahkan.
- Pemeriksaan berlaku untuk penawaran dari formulir, Inquiry, impor, dan AI. Pelanggan yang mengurangi produk opsional di portal juga tidak dapat menyetujui jumlah di bawah minimum.
- Setelah ada penyetuju, hanya mereka yang dapat mengubah termin dan DP standar pelanggan. Nilai lama, nilai baru, dan pengubahnya tercatat di riwayat kontaknya.
- Penawaran yang sudah terkirim tidak dinilai ulang ketika standarnya berubah.
- Batas kredit menghitung piutang yang belum dibayar, pesanan yang belum ditagih, dan bagian penawaran ini yang tidak dibayar di muka. Penawaran dengan DP 100% tidak ditahan. Termin tunai tanpa DP tetap dihitung, karena fakturnya piutang sampai dibayar.
- Uang muka pesanan yang sudah dikonfirmasi tidak bisa diturunkan selama piutang pelanggannya melewati batas.
- Selama batas kredit menahan penawaran, yang boleh mengubah batas pelanggan hanya penyetuju, Manajer Keuangan, dan Administrator. Perubahannya tercatat di riwayat kontak.
- Penahan karena tunggakan atau batas kredit lepas sendiri begitu tagihannya dibayar, dan pengajuan yang masih menunggu ikut ditutup. Pembayaran yang belum dipasangkan ke faktur sudah dihitung.
- Sales hanya melihat bahwa pelanggannya menunggak atau melewati batas. Nilainya tampil untuk penyetuju dan Keuangan.

**Kode pelanggan**

Kode berurutan seperti `PLG-00125` tersimpan di **Referensi** kontak. Pilih kapan diberikan di bagian **Kode Pelanggan**:

| Pilihan | Yang terjadi |
|---|---|
| Diisi sendiri | Tidak ada yang otomatis. Ini bawaannya |
| Saat penawaran pertamanya dibuat | Kontak yang belum pernah ditawari tidak ikut menghabiskan nomor |
| Saat dicatat sebagai pelanggan | Begitu dibuat dari menu Pelanggan, atau paling lambat saat penawaran pertamanya |

- Awalan dan nomor berikutnya terisi dari kode yang sudah Anda pakai, jadi penomoran lama berlanjut.
- Kode yang sudah ada tidak pernah diganti. Cabang dan orang-orangnya mengikuti kode perusahaannya.
- Selama diberikan otomatis, dua pelanggan tidak bisa memakai kode yang sama.
- **Beri Kode Sekarang** mengisi pelanggan lama yang belum punya kode, 1.000 sekali klik.
- Saat dua kontak digabung, kode yang tersisa tetap dipakai atau tetap bisa dicari.

**Status uang muka**

Pesanan yang terminnya meminta uang muka menampilkan statusnya sendiri: **Belum ditagih**, **Menunggu pembayaran**, atau **Diterima**. Statusnya mengikuti faktur dan pembayaran yang sudah dicocokkan, jadi tidak perlu diubah dengan tangan.

- **Buat Faktur** langsung terisi persen uang mukanya, dan faktur uang muka jatuh tempo hari itu juga, tidak mengikuti termin pesanan.
- Daftar pesanan punya saringan **Uang Muka Belum Ditagih** dan **Uang Muka Menunggu Pembayaran**.
- Order pembelian untuk pesanan yang uang mukanya belum masuk menampilkan peringatan. Pesanan dikenali dari kaitan sistem atau dari nomornya di **Sumber**.
- Pengiriman yang uang mukanya belum masuk juga menampilkan peringatan, jadi Gudang tahu sebelum barangnya berangkat.
- Perusahaan yang ingin lebih ketat menyalakan **Tahan Pembelian Sampai Uang Muka Diterima** atau **Tahan Pengiriman Sampai Uang Muka Diterima** di **Kendali Penjualan**. Jalan keluarnya **Pesan Tanpa DP** dan **Kirim Tanpa DP**, dengan alasan yang tercatat. Bawaannya mati.

**Pesanan yang batal setelah ditagih**

Tombol **Batal** menyebut uang yang sudah diterima, lalu sales memilih: dikembalikan, dipakai untuk pesanan lain, atau ditahan sesuai perjanjian. Pesanannya tampil di **Pekerjaan Saya** milik Keuangan sampai uangnya benar-benar selesai. **Buat Nota Kredit** menyiapkan nota kreditnya. [Panduan](../tutorials/roles/finance/FIN-L3-04.md)

**Batasan saat ini**

- Batas kredit diperiksa sebelum penawaran dikirim atau dikonfirmasi, bukan saat barangnya dikirim.
- Selama **Termin Standar** kosong, pelanggan tanpa termin sendiri belum diperiksa termin dan DP-nya.
- Uang muka yang belum diterima tidak menahan konfirmasi pesanan oleh sales. Yang dapat ditahan adalah order pembelian dan pengirimannya.
- Layar Barcode belum menampilkan peringatan uang mukanya. Penahannya tetap berlaku di sana.
- Pesanan yang dibatalkan sebelum pembaruan ini tidak ikut tampil.
- Status uang muka baru menjadi **Diterima** setelah pembayarannya dicocokkan ke faktur.
- Penawaran ber-DP yang ditandatangani pelanggan di portal menunggu pembayaran, jadi sales yang mengonfirmasinya bila DP ditransfer langsung.
- Tagihan pekerjaan lapangan yang sudah selesai, bagian paket, hadiah promo, dan ongkos kirim tidak diperiksa.
- Daftar penyetuju berlaku di semua perusahaan yang dapat dibuka orang itu.

### Masa berlaku harga

Setiap produk boleh punya tanggal **Harga Berlaku Sampai**. Kosong berarti tidak dibatasi.

**Memperpanjang banyak produk sekaligus**

1. Buka **Kendali Penjualan**, lalu klik **Produk yang Harganya Lewat Masa Berlaku**. Saringan yang sama ada di daftar Produk.
2. Saring merek atau pemasoknya, lalu centang produknya.
3. Pilih **Perpanjang Masa Berlaku Harga** di menu tindakan, periksa tanggalnya, lalu klik **Perpanjang**.

Yang tadinya berhenti dijual langsung bisa ditawarkan lagi. Harga jualnya tidak berubah, jadi sesuaikan dulu bila modalnya naik. Produk yang diarsipkan, diblokir, atau masih ditinjau dilewati.

Barang yang **Pembelian**-nya tidak dicentang dianggap tidak bisa dibeli lagi. Bila stoknya juga habis, barang itu tidak ikut diperpanjang dan jumlahnya disebutkan. Centang **Ikutkan yang tidak bisa dibeli lagi** bila memang tetap ditawarkan. Saringan **Tidak Bisa Dibeli Lagi** ada di daftar Produk. Satu produk bisa diperpanjang dari formulirnya.

- **Berhenti dijual saat habis** di **Kendali Penjualan** membuat produk tidak bisa ditawarkan begitu tanggalnya lewat. Bawaannya mati: hanya ditandai.
- **Barang yang sudah berhenti dijual karena harganya lewat** tidak bisa dikirim atau dikonfirmasi dari draf, juga bila masuk lewat pesanan lama yang digandakan. Penawaran yang sudah terkirim tidak ditahan.
- **Lama Perpanjangan** mengisi usulan tanggalnya, bawaannya 90 hari.
- **Harga Terendah** di produk menjadi batas harga penawaran selama batas dari biayanya belum bisa dihitung. Di bawah itu perlu persetujuan.
- Yang boleh memperpanjang: Manajer Penjualan dan Admin Produk.

## Termin Bertahap

`clickerp_payment_stage` — Pembayaran mengikuti kejadian di pesanan, misalnya 50% saat dikonfirmasi dan 50% saat barang siap.

**Letak:** Penjualan ▸ Konfigurasi ▸ Termin Bertahap · Penjualan ▸ Konfigurasi ▸ Kendali Penjualan · Akuntansi ▸ Pelanggan ▸ Tahap Pembayaran

**Yang perlu disiapkan**

1. Tiga termin sudah tersedia: **DP 50%, lunas saat barang siap**, **DP 30%, lunas sebelum dikirim**, dan **DP 50%, 40% barang siap, 10% setelah berita acara**. Manajer Keuangan bisa menambah yang lain: isi persennya, lalu pilih **Ditagih Saat**.
2. Di **Kendali Penjualan**, sesuaikan dengan cara kerja perusahaan:

| Pengaturan | Pilihannya | Bawaan |
|---|---|---|
| Barang Dianggap Siap | Sudah disisihkan di lokasi siap jual · juga lolos pemeriksaan mutu · sudah selesai dikemas | Sudah disisihkan |
| Tahan Pengiriman Sampai Pelunasan Diterima | Hanya diperingatkan, atau ditahan | Diperingatkan |
| Kabari Pelanggan Saat Barang Siap | Tidak dikabari · ditulis dulu dan petugas yang mengirim · terkirim sendiri lewat email | Petugas yang mengirim |
| Hari Indent Dihitung Sejak | Pesanan dikonfirmasi, atau uang muka diterima | Pesanan dikonfirmasi |
| Ingatkan Pembelian Sebelum Janji Kirim | Jumlah hari; 0 berarti mati | 3 hari |

**Yang terjadi pada satu pesanan**

1. Sales memilih terminnya di penawaran. Jadwalnya langsung terbaca, tercetak di surat, dan tampil di portal pelanggan.
2. Saat dikonfirmasi, tahapnya terkunci di tab **Tahap Pembayaran** dan Keuangan mendapat tugas menagih uang mukanya.
3. Saat semua barangnya siap, Keuangan mendapat tugas menagih pelunasannya dan sales diingatkan mengabari pelanggan. **Kabari Barang Siap** membuka email yang sudah terisi beserta sisa yang perlu dibayar; tombol WhatsApp memakai pesan yang sama.
4. Keuangan klik **Buat Faktur Tahap**. Nilai, potongan uang muka, dan jatuh temponya terisi sendiri. Fakturnya tetap disahkan orang.
5. Begitu lunas, sales dikabari bahwa barangnya boleh dikirim. Catatannya juga masuk ke pengirimannya dan peringatan di layar Gudang hilang.

**Kapan tiap tahap tercapai**

| Ditagih Saat | Tercapai bila |
|---|---|
| Pesanan dikonfirmasi | Saat itu juga |
| Barang siap | Semua barang yang belum terkirim siap, menurut arti yang dipilih |
| Sebelum dikirim | Sama seperti barang siap, tetapi pengirimannya **selalu** ditahan sampai lunas |
| Setelah terkirim | Semua barangnya sudah terkirim. Ongkos kirim dan jasa tidak ditunggu |
| Setelah berita acara | Berita acara diunggah di proyek instalasinya |

- Tahap boleh diberi tempo, misalnya 14 hari setelah terkirim. Tahap "Barang siap" yang bertempo tidak menahan pengiriman.
- DP di penawaran yang lebih besar daripada DP terminnya memotong tahap berikutnya secara sebanding. Termin yang memuat **Sebelum dikirim** tetap menahan pengiriman walau DP-nya dinaikkan sampai 100%.
- Mengganti termin ke yang lebih sedikit dilunasi sebelum barang berangkat dihitung lebih berisiko, walau DP dan harinya sama.
- Pembayaran menutup tahap paling awal dulu. Satu faktur boleh melunasi beberapa tahap. Tahap yang sudah lunas tidak terbuka lagi karena nota kredit untuk barang yang diretur.
- Tahapnya tidak bisa diubah dengan tangan. Termin baru lewat **Ajukan Termin** menyusunnya ulang, dan yang sudah tercapai tetap tercapai.
- **Kirim Tanpa Menunggu Bayar** membuka penahan pengiriman, dengan nama dan alasan yang tercatat. Gudang tidak melihat nilainya.
- Jasa dan pesanan tanpa barang stok tidak punya tanda "siap". Manajer Penjualan atau Keuangan mengklik **Tandai Tercapai**.
- Bila hari indent dihitung sejak uang muka diterima, jadwal kirimnya bergeser sendiri begitu uangnya masuk, dan suratnya menyebutkan hal itu. **Janji Pengiriman** yang diisi sales tidak diubah.
- Pembeli mendapat satu tugas per pesanan bila barangnya belum siap menjelang janji kirim. Tanggal janji yang berubah diingatkan lagi. Pesanan yang hari indentnya masih menunggu uang muka belum diingatkan, dan janji yang sudah lewat dikabarkan lewat **Insights**.

**Batasan saat ini**

- Barang dianggap siap untuk seluruh pesanan sekaligus. Pesanan yang dikirim bertahap tetap ditagih setelah semuanya siap.
- Barang yang sudah dinyatakan siap lalu dipindahkan ke pesanan lain tidak membatalkan tahapnya.
- WhatsApp selalu dikirim dari tombolnya dan memerlukan sambungan WhatsApp yang menyala.
- Tahap diperiksa saat stok atau pengirimannya berubah, dan paling lambat tiap jam.
- Pesanan yang sudah dikonfirmasi sebelum fitur ini dipasang tetap memakai termin lamanya. Ganti terminnya bila ingin bertahap.

## Konfirmasi Order

`clickerp_order_confirm` — Data pesanan dicocokkan dan disetujui pelanggan sebelum pesanan dikonfirmasi.

**Letak:** Penjualan ▸ Pesanan ▸ Konfirmasi Order · Akuntansi ▸ Pelanggan ▸ Konfirmasi Order · aturannya di Penjualan ▸ Konfigurasi ▸ Kendali Penjualan

**Yang perlu disiapkan**

Bawaannya mati. Di **Kendali Penjualan**, bagian **Konfirmasi Order**, pilih pesanan mana yang wajib: semua, atau hanya di atas nilai tertentu. Sisanya boleh dibiarkan:

| Pengaturan | Kegunaan |
|---|---|
| Petugas | Yang mencocokkan, mengirim, dan mencatat jawaban. Kosong berarti semua staf Keuangan. |
| Kirim Lewat | WhatsApp, email, atau keduanya. Petugas tetap bisa menggantinya setiap kali mengirim. |
| Pelanggan Menyetujui di Portal | Setelah petugas memeriksa, atau kapan saja. |
| Langsung Konfirmasi Pesanan | Pesanan langsung terkonfirmasi begitu petugas mencatat “Pelanggan Setuju”. |
| Ingatkan Setelah | Berapa hari menunggu jawaban sebelum petugas diingatkan. 0 berarti tidak diingatkan. |
| Boleh Melewati | Orang yang dapat mengonfirmasi tanpa jawaban pelanggan, dengan alasan. |

Pelanggan yang tidak memerlukannya dikecualikan lewat **Tanpa Konfirmasi Order** di kontaknya. Pesanan yang sudah punya nomor PO pelanggan juga dapat dikecualikan.

**Cara memakai**

1. **Sales** memilih ekspedisi, lalu mengklik **Minta Penagihan** di penawarannya. Isinya terkunci dan petugas mendapat tugas.
2. **Petugas** mencocokkan barang, harga, dan alamat kirim, lalu mengklik **Kirim Konfirmasi Order**. Pesannya sudah tersusun dari pesanan itu: barang dan jumlah, Ready atau Indent, total, ekspedisi, dan alamat. Yang belum lengkap disebutkan sebelum dikirim.
3. Petugas memilih **WhatsApp**, **email**, atau **keduanya**. Bila WhatsApp dan email tidak dapat dipakai, pilih **Disampaikan sendiri**, salin teksnya, dan kirim dari ponsel.
4. Setelah pelanggan menjawab, petugas mengklik **Pelanggan Setuju** atau **Perlu Direvisi**. Tombol **Konfirmasi** baru tampil setelah pelanggan setuju.

Pelanggan yang menandatangani di portal tidak perlu dicatat lagi: pesanannya langsung terkonfirmasi.

**Daftar kurir dan ekspedisi**

Penawaran, harga pemasok, dan packing list hanya bisa memilih kurir dari satu daftar, supaya namanya seragam. Daftarnya di **Penjualan ▸ Konfigurasi ▸ Kurir dan Ekspedisi** dan **Pembelian ▸ Konfigurasi ▸ Kurir dan Ekspedisi**. Yang boleh menambah atau mengubahnya hanya Manajer Penjualan, Manajer Pembelian, dan Administrator.

- **Kode Kurir** dan **Layanan** terisi sendiri untuk kurir yang dikenal, misalnya "JNE - REG" menjadi `jne` dan `REG`. Kode ini disiapkan untuk sambungan cek ongkir; sambungannya sendiri belum ada.
- Kurir yang tidak dipakai lagi cukup dimatikan. Dokumen lamanya tidak berubah.

**Ekspedisi sampai ke Gudang**

Ekspedisi yang disetujui pelanggan tampil di pengiriman dan surat jalan. Gudang mengisi **Nomor Resi**, dan sales membacanya di pesanan. Tombol **Cetak** pada pengiriman langsung mencetak surat jalan.

**Aturannya**

- Yang disetujui adalah isi yang dikirim. Bila barang, harga, ekspedisi, atau alamat kirimnya berubah sesudah itu, konfirmasinya gugur dan harus dikirim ulang.
- Petugas dapat mengirim WhatsApp dari nomor Keuangan untuk pesanan yang sedang ia konfirmasi saja, walaupun pelanggannya dipegang sales lain.
- Mode **Uji Coba** WhatsApp tidak pernah dihitung sebagai terkirim.
- Hanya administrator yang dapat menentukan petugas dan siapa yang boleh melewati.

**Batasan saat ini**

- Jawaban YA atau TIDAK tidak ditafsirkan otomatis. Petugas diberi tahu ada balasan, membacanya, lalu mencatatnya.
- Tautan portal baru ikut terkirim setelah ClickERP punya alamat publik. Sebelum itu, pesannya tetap lengkap tanpa tautan.
- Belum dicoba dengan nomor WhatsApp dan server email sungguhan.
- Pesanan yang dikonfirmasi sistem, misalnya dari langganan atau toko online, tidak ditahan.

## Mencari Produk

**Letak:** kotak pencarian daftar Produk, pemilih produk di penawaran dan pembelian, katalog, pencarian di Ringkasan, dan Tanya AI · Produk Intelijen ▸ Konfigurasi ▸ Sebutan Pencarian

Penulisannya tidak perlu sama persis:

| Yang diketik | Yang ditemukan |
|---|---|
| `ab1234g`, `ab 1234 g`, atau `AB-1234G` | AB-1234G paling atas, lalu serinya yang lain |
| `moisture testo` atau `testo moisture` | Semua moisture meter merek itu, walau nama barangnya hanya nomor seri |
| `timbangan digital` | Juga yang bernama *balance* atau *scale* |
| `thermometr` | Thermometer, bila tidak ada yang cocok persis |

- **Yang ikut dicari:** nama, merek dan nama lainnya, model, nomor part, kode, barcode, keterangan penjualan, dan tag.
- **Menambah sebutan:** di **Sebutan Pencarian**, tulis sebutan yang artinya sama dalam satu baris, dipisahkan koma. Empat puluh sebutan alat ukur sudah terisi. Yang boleh mengubahnya Admin Produk dan Administrator.
- **Barang yang harganya lewat masa berlaku** tetap tampil di daftar Produk dengan tanda **Harga lewat masa berlaku**. Di draf penawaran ia bisa dipilih, tetapi penawarannya baru bisa dikirim setelah harganya dicek.
- Mencari dokumen lewat barangnya, misalnya pesanan yang memuat suatu alat, memakai cara yang sama, kecuali salah ketik.

## Cek Harga

**Letak:** tombol **Cek Harga** di Inquiry, penawaran, dan produk · Pembelian ▸ Order ▸ Cek Harga · Penjualan ▸ Order ▸ Cek Harga · Penjualan ▸ Order ▸ Harga Jual yang Perlu Ditetapkan

Untuk barang yang harganya lewat masa berlaku. Barang yang sama hanya ditanyakan sekali walau beberapa sales membutuhkannya, dan semuanya dikabari begitu dijawab.

**Sales**

1. Klik **Cek Harga** di Inquiry atau penawaran. Semua barang yang harganya lewat ikut ditanyakan. Dari daftar Produk, centang barangnya, lalu pilih **Cek Harga** di menu tindakan.
2. Lanjutkan pekerjaan lain. Sampai mana pertanyaannya terlihat di dokumen itu juga.
3. Setelah dijawab, buat **Penawaran Cepat** dari Inquiry, atau kirim drafnya.

**Pembelian** membuka **Cek Harga**, yang sudah dikelompokkan per merek, lalu mencentang satu atau banyak barang sekaligus:

| Jawaban | Yang terjadi |
|---|---|
| **Harga Tetap** | Masa berlakunya diperpanjang dan barangnya langsung bisa ditawarkan |
| **Harga Berubah**, setelah **Beli Baru** diisi | Harga beli baru tersimpan, yang lama menjadi riwayat, dan harga jualnya menunggu ditetapkan |
| **Menunggu Pemasok** | Sales tahu sampai kapan. Lewat tanggalnya, barang kembali ke antrean |
| **Tidak Bisa** | Alasannya dipilih, dan penggantinya bisa disebutkan |

Bukti dari pemasok cukup ditempel dengan Ctrl+V di dalam barangnya.

**Manajer Penjualan atau Admin Produk** menetapkan harga jual yang berubah. Usulannya memakai perbandingan harga jual dan harga beli yang sama seperti sebelumnya, dan boleh diganti.

**Aturannya**

- Harga di draf penawaran yang bertanya ikut berubah hanya bila belum diubah orang dan tidak didiskon. Penawaran yang sudah terkirim tidak berubah.
- Harga yang diperpanjang dari layar lain, misalnya **Perpanjang Masa Berlaku Harga**, sekaligus menjawab pertanyaannya.
- Harga beli dan buktinya tidak terlihat oleh sales.
- **Harga Tetap Langsung Selesai** dan **Tenggat Cek Harga** (bawaannya 3 hari) diatur di Pembelian ▸ Konfigurasi ▸ Pengaturan.
- Lamanya menjawab tercatat: tampilkan kolom **Jam Sampai Dijawab** dan **Jam Sampai Selesai**.

## Harga dan Bukti Pemasok

**Letak:** Produk ▸ tab Pembelian · Pembelian ▸ Konfigurasi ▸ Daftar Harga Vendor

Klik satu baris vendor untuk membuka seluruh dasar pembeliannya, yang biasanya menjadi patokan harga jual:

| Tab | Isi |
|---|---|
| Atas | Nama dan kode barang di pemasok, harga, jumlah, masa berlaku, dan keadaannya |
| **Pengiriman** | Ongkos kirim beserta mata uangnya sendiri, kurir dari daftar, lama kirim, serta alamat asal dengan isian yang sama seperti di kontak |
| **Garansi** | Garansi servis dan garansi ganti baru dari pemasok |
| **Bukti Penawaran** | Tangkapan layar, PDF, atau Excel dari pemasok, dan catatannya |
| **Riwayat Pembelian** | Sampai 15 pembelian terakhir barang itu dari pemasok yang sama |

- **Menambah bukti:** buka tab Bukti Penawaran, lalu tempel tangkapan layarnya dengan Ctrl+V. Berkas bisa dipilih atau diseret. Paling besar 25 MB per berkas.
- **Keadaan** terisi sendiri dari tanggalnya: Berlaku, Segera berakhir (30 hari lagi), atau Lewat.
- **Harga dari Kutipan Pemasok** ditandai. Harga, jumlah, dan masa berlakunya diubah di kutipannya; ongkir, garansi, dan bukti tambahannya bisa dilengkapi di sini.
- **Siapa yang melihat:** harga, ongkir, bukti, dan catatannya hanya untuk yang berhak melihat harga beli. Sales hanya melihat bahwa buktinya ada.
- **Siapa yang mengubah:** Pembelian dan Admin Produk. Perubahan harganya tercatat di Log Perubahan.

**Batasan:** ongkir belum ikut dihitung ke modal pada rekomendasi harga jual.

## Pasokan Pesanan

`clickerp_order_supply` — Status tiap barang di pesanan pelanggan, PO yang dibuat langsung dari kebutuhannya, dan packing list yang memuat beberapa PO.

**Letak:** Penjualan ▸ Order ▸ Barang Pesanan · Pembelian ▸ Order ▸ Kebutuhan Pesanan · Pembelian ▸ Order ▸ Packing List · Inventaris ▸ Operasi ▸ Transfer ▸ Packing List · Pembelian ▸ Order ▸ Stok Sudah Ada · Pembelian ▸ Konfigurasi ▸ Kaitkan PO Berjalan

**Yang dilihat sales**

Kolom **Pasokan** di pesanan menyebut keadaan setiap barang, misalnya "4 siap, 6 dipesan · tiba 8 Jan".

| Status | Artinya |
|---|---|
| Belum diproses | Belum ada stok maupun PO |
| Disiapkan Pembelian | PO-nya masih draf atau menunggu persetujuan |
| Dipesan | PO sudah dikonfirmasi |
| Dalam pengiriman | Sudah berangkat dari pemasok, menuju gudang kita |
| Menunggu stok masuk | Cukup dari barang yang akan datang, tetapi belum disisihkan untuk pesanan ini |
| Diproduksi | Dibuat sendiri |
| Siap dikirim | Sudah ada di gudang untuk pesanan ini |
| Terkirim | Sudah keluar. Bila sisanya tidak dikirim, tertulis misalnya "6 dari 10 terkirim" |

**Cara memakai (Pembelian)**

1. Buka **Kebutuhan Pesanan** dan centang barangnya.
2. Klik **Buat Permintaan Pembelian**. Sistem membuat satu draf per pemasok, dan barang yang sama digabung menjadi satu baris. Barang tanpa harga pemasok yang berlaku ditanyakan dulu; pemasok terakhirnya sudah terisi beserta harga terakhirnya.
3. Periksa draf itu, lalu konfirmasi seperti biasa. Kolom **Untuk Pesanan** menyebut pesanan yang dilayani tiap barisnya.
4. Pembagiannya perlu diubah? Klik **Atur Alokasi** di PO.
5. Buka **Stok Sudah Ada** untuk pesanan yang masih menunggu PO, padahal stok lain sudah cukup. Klik **Ambil dari Stok** supaya bisa dikirim sekarang.

**Saat pemasok mengirim barangnya: packing list**

1. Centang PO-nya di daftar order pembelian, lalu pilih **Tindakan ▸ Buat Packing List**. Untuk satu PO, tombolnya juga ada di PO itu.
2. Isi nomor packing list, resi, tanggal berangkat, dan perkiraan tibanya. Semuanya boleh menyusul. Untuk impor, isi juga **Forwarder** dan perbarui **Posisi Terakhir**: tiba di pelabuhan, proses bea cukai, atau menuju gudang.
3. Kolom **Dikirim** sudah terisi semua sisa. Ubah hanya yang jumlahnya berbeda, lalu klik **Simpan**. Sisanya tetap menunggu di PO masing-masing.
4. Jadwalnya mundur? Ubah **Perkiraan Tiba**. Pesanan yang menunggunya langsung ikut, dan salesnya dikabari bila barangnya jadi terlambat.
5. **Gudang** membuka packing list itu dan mengklik **Terima Barang**, atau memindai nomor packing list atau resinya di aplikasi Barcode. Yang kurang kembali menunggu di PO.
6. Setelah diterima, klik **Biaya Impor** untuk membagi ongkos seluruh kiriman dalam satu dokumen.

**Setelah dipasang, sekali saja:** Administrator membuka **Kaitkan PO Berjalan**, memeriksa usulannya, lalu mengklik **Kaitkan**. Usulannya berasal dari PO yang barangnya belum datang dan menyebut nomor pesanan.

**Yang perlu diketahui**

- PO yang diketik sendiri ikut terkait sejak draf, asal nomor pesanannya ada di **Dokumen Sumber**. Beberapa nomor dipisahkan dengan koma.
- Bila barangnya kurang atau datang sebagian, kiriman bertanda mendesak didahulukan, lalu yang jadwal kirimnya terdekat.
- PO yang dibatalkan tidak membatalkan pengiriman pelanggan. Barangnya kembali ke **Kebutuhan Pesanan**. Bila PO-nya sudah dikonfirmasi, pembelinya juga mendapat tugas untuk memesan ulang.
- Mengubah jumlah pesanan atau PO menyesuaikan pembagiannya. Pesanan yang batal melepaskan barangnya menjadi stok biasa, dan pembelinya dikabari.
- PO hanya terkait ke pesanan yang dikirim dari gudang tujuannya.
- Satu PO boleh tiba dalam beberapa kiriman dengan tanggal berbeda. Mengubah tanggal PO tidak mengubah barang yang sudah punya perkiraan tiba, dan janji pemasok di PO tidak ikut berubah.
- Isi packing list diperbaiki lewat **Ubah Isi**, dan setiap perubahannya tercatat. **Batalkan** mengembalikan barangnya ke PO.
- Satu packing list untuk satu gudang.
- Nama pemasok, nomor PO, nomor packing list, resi, dan harga beli tidak tampil ke sales. Harga jual tidak tampil di daftar Pembelian.

| Peran | Status per barang | Kebutuhan Pesanan | Atur Alokasi | Packing List |
|---|---|---|---|---|
| Staf, Admin, dan Manajer Penjualan | Lihat | – | – | – |
| Staf Pembelian, Manajer Pembelian & Gudang | – | Kerjakan | Kerjakan | Susun |
| Staf Gudang | Lihat, di pesanannya | – | Lihat | Terima barangnya |
| Direktur | Lihat | Lihat | Lihat | Lihat |

**Pengaturan** di Pembelian ▸ Konfigurasi ▸ Pengaturan, bagian **Pasokan Pesanan**

| Pengaturan | Bawaan |
|---|---|
| Kaitkan PO dengan Pesanan di Dokumen Sumber | Menyala |
| Kaitkan ke Pesanan yang Menunggu, untuk PO tanpa Dokumen Sumber | Mati |
| Lepaskan Kaitan Bila Stok Sudah Cukup | Mati |
| Gudang Mengatur Alokasi | Mati |

**Batasan saat ini**

- Mengurangi jumlah PO yang harganya ikut berubah bisa memunculkan retur ke pemasok yang menunggu, seperti tanpa packing list. Batalkan retur itu bila barangnya memang tidak pernah datang.
- Barang yang dikirim langsung dari pemasok ke pelanggan belum punya status pasokan.
- Perubahan stok di luar pesanan dan PO terbaca paling lambat satu jam.
- Baru diuji dengan data simulasi.

## Sewa Alat

`clickerp_rental` — Jadwal sewa per unit alat, dari penawaran sampai alatnya kembali.

**Letak:** Penjualan ▸ Sewa Alat · Inventaris ▸ Operasi ▸ Sewa Alat

**Cara memakai**

1. Isi tarif alatnya sekali di **Sewa Alat ▸ Alat dan Tarif**: per hari, per minggu bila ada, dan deposit. Alat yang tarifnya terisi langsung bisa disewakan.
2. Di penawaran, klik **Tambah Sewa** di bawah daftar barang. Pilih alat, tanggal keluar, dan tanggal kembali. Harga dan depositnya terisi sendiri, dan tanggal yang bentrok langsung terlihat.
3. Konfirmasi pesanannya. Alatnya dipesan pada tanggal itu dan tidak bisa dijanjikan ke penyewa lain.
4. Gudang mengklik **Serahkan** saat alat keluar dan **Terima Kembali** saat alat datang, masing-masing dengan foto dan catatan.
5. Sales diingatkan sehari sebelum tanggal kembali dan setiap hari bila lewat. Biaya hari tambahan diusulkan, lalu sales memilih menagih atau tidak.

**Deposit**

- Keuangan mengklik **Catat Deposit Masuk** di sewanya. Uangnya dicatat sebagai titipan, jadi tidak masuk omzet, komisi, atau laporan penjualan.
- Setelah alatnya kembali, **Kembalikan Deposit** membuka [pengajuan pengembalian](keuangan.md#uang-masuk-dan-pengembalian). Deposit tunai langsung dibuatkan pembayaran keluarnya.

**Yang perlu diatur sekali**

- **Penjualan ▸ Konfigurasi ▸ Aturan Sewa**: cara menghitung hari, biaya per hari terlambat, kelonggaran, jeda antar sewa, wajib foto, dan apakah alat ditahan sebelum depositnya masuk.
- Akun titipan di **Uang Masuk & Pengembalian ▸ Pengaturan**, bila memakai deposit.

**Batasan saat ini**

- **Baru diuji dengan data contoh.** Mulailah dengan satu alat.
- Jadwalnya per unit di Peralatan, bukan stok gudang. Barang yang juga dijual tidak berkurang stoknya saat disewa.
- Sewa per jam, pemesanan sendiri di situs, dan pembayaran online belum ada.
- Kerusakan dicatat dan dikabarkan ke sales, tetapi biayanya ditagih sendiri.

## Cocokkan PO pelanggan

`clickerp_po_match` — Isi PO pelanggan dibandingkan dengan penawaran, dan selisihnya diputuskan sebelum pesanan dikonfirmasi.

**Letak:** tombol **Cocokkan PO** di penawaran yang sudah dikirim

**Cara memakai**

1. Di penawarannya, klik **Cocokkan PO**. Lampirkan berkas PO (Excel, CSV, atau PDF berteks), atau tempel isinya, lalu klik **Baca PO**.
2. Periksa **Perbedaan** di bagian atas: barang, jumlah, atau harga yang tidak sama dengan penawaran. Barang yang tidak dikenali dipilih di kolom **Baris Penawaran**.
3. Semuanya sama? Klik **Simpan, PO Sesuai**. Nomor PO dan berkasnya masuk ke penawaran.
4. Ada perbedaan? Klik **Revisi, Isi dari PO**, periksa **Lihat Perubahan**, lalu kirim ulang. Bila kesepakatannya tidak berubah, tulis alasannya lalu klik **Terima Perbedaan**.

**Aturannya**

- Yang dibandingkan adalah penawaran yang terakhir dikirim ke pelanggan. Isinya baru berubah bila Anda memilih merevisinya.
- **Revisi, Isi dari PO** menyalin jumlah dan harga yang jelas saja. Angka yang tidak terbaca, satuan yang tidak sejenis, barang tanpa pasangan, dan harga yang sudah termasuk pajak dibiarkan, lalu disebutkan.
- Harga dari PO tetap diperiksa. Yang di bawah batas harga atau jumlah minimum ditahan saat revisinya dikirim.
- Harga satuan dibandingkan sesudah diskon dan sebelum PPN. Satuan yang sejenis disamakan dulu, jadi 2 lusin sama dengan 24 unit.
- Hasil yang sudah disimpan tidak dapat diubah, dan tercatat di riwayat penawaran.
- PO hasil pindai tidak terbaca. Klik **Ketik Sendiri**, lalu isi jumlah dan harganya.

**Batasan saat ini**

- Belum dicoba dengan PO pelanggan sungguhan. Bentuk tabel yang tidak lazim mungkin perlu dipasangkan sendiri.
- Termin, alamat kirim, dan tanggal minta di PO masih dibaca orang.
- Harga dari PO ditulis sebagai harga bersih, jadi kolom diskon di baris itu menjadi nol.

## Laporan Penjualan

`clickerp_sales_marketing_report` — Target, hasil per sales, dan laporan bulanan yang dihitung dari dokumen yang sudah ada.

**Letak:** Laporan Penjualan ▸ Dasbor Eksekutif · Laporan Tim · Scorecard Sales · Target · Laporan Terkunci

**Cara memakai**

1. Buka **Laporan Tim** atau **Scorecard Sales**. Angkanya langsung terisi dari penawaran, pesanan, faktur, dan pembayaran.
2. Klik angka di tabel **Semua Metrik** untuk melihat dokumen pembentuknya.
3. Isi **Target**: pilih salesnya, lalu isi angkanya. Metrik dan bobotnya sudah disusun menurut perannya. Bulan berikutnya cukup **Salin dari Periode Lalu**; tujuannya sudah bulan depan bila bulan ini sudah punya target.
4. Setelah bulannya berakhir, buka **Laporan Tim**, pilih bulannya, lalu klik **Kunci Periode**. Angkanya tersimpan permanen dan mendapat nomor.
5. Klik **Minta Tanda Tangan** di laporan terkunci bila perlu disahkan Manajer dan Direktur.

**Kemampuan**

- Dibandingkan dengan target, periode lalu, dan tahun lalu
- Dasbor Eksekutif menampilkan hal yang perlu diputuskan beserta langkahnya
- Scorecard Sales menampilkan sisa target dan **Penawaran untuk Dikejar**, dengan tombol **Jadwalkan Tindak Lanjut** di tiap barisnya
- Mulai tanggal 25, Manajer Penjualan melihat pengingat di **Pekerjaan Saya** selama target bulan depan masih kosong. Tanggalnya diatur di **Pengaturan Laporan**
- Sales melihat hasilnya sendiri, ketua tim dan atasan melihat timnya, dan pimpinan melihat semuanya
- Laba kotor hanya tampil bagi yang berhak melihat biaya
- PDF, XLSX, dan CSV memakai rumus yang sama dengan layar, dihitung saat diunduh
- Laporan sudah disiapkan sistem, jadi langsung tampil beserta jamnya, termasuk saat pertama kali dibuka. Bila ada transaksi baru, angkanya berganti sendiri begitu hitungan baru selesai. Klik **Perbarui** bila perlu angka saat itu juga
- Koreksi laporan terkunci dibuat sebagai revisi dengan alasan; versi lamanya tetap ada

**Batasan saat ini**

- Pesaing tercatat bila diisi saat menutup peluang, atau disebut di pengajuan harga.
- Cross-sell perlu kategori aksesori atau jasa kalibrasi dipilih dulu di **Konfigurasi ▸ Pengaturan Laporan**.
- Kepuasan pelanggan hanya tersedia untuk seluruh perusahaan.

Rumus, aturan skor, dan izin: [Laporan Penjualan & Pemasaran](../laporan-penjualan.md).

## Performa dan Beban Sales

`clickerp_sales_allocation` — Seberapa baik tiap sales menangani prospek, dan seberapa penuh pekerjaannya sekarang.

**Letak:** Laporan Penjualan ▸ Performa dan Beban · aturannya di CRM ▸ Konfigurasi ▸ Performa dan Beban Sales

Layar ini hanya mengukur. Angkanya menjadi bahan [Pembagian Prospek](#pembagian-prospek), dan tidak dipakai untuk gaji, komisi, atau penilaian karyawan.

**Indeks performa, 0 sampai 100**

| Bagian | Bobot | Dihitung dari |
|---|---|---|
| Konversi Prospek | 25% | Prospek yang sudah berumur 30 hari, dibandingkan dengan prospek sejenis: kanalnya sama, dan sama-sama pelanggan baru atau lama. Menang berarti ada pesanannya. Sama dengan rata-rata tim bernilai 70 |
| Omzet terhadap Target | 20% | Penjualan bersih dan target di Laporan Penjualan |
| Respons Pertama | 15% | Pesan atau penawaran yang benar-benar terkirim, dalam jam kerja, sebelum batas SLA Inquiry |
| Tindak Lanjut | 15% | Aktivitas ke pelanggan yang selesai sebelum tenggatnya. Menggeser tenggat yang sudah lewat tidak menghapus keterlambatannya |
| Kepuasan Pelanggan | 15% | Nilai tiket pelanggan, dan pelanggan yang minta ganti PJ |
| Kepatuhan Proses | 10% | Alasan kalah terisi, dan tidak menawari pelanggan terlindungi milik sales lain tanpa izin |

- Indeksnya gabungan 30 hari terakhir (60%) dan 90 hari terakhir (40%). Dihitung setiap malam.
- **Data kosong bukan nilai nol.** Bobotnya dibagikan ke bagian lain. Bila yang bisa dinilai kurang dari 60%, indeksnya tidak ditampilkan.
- Bila omzetnya kosong karena target bulan ini belum diisi, yang berhak mengatur target mengisinya lewat **Isi Target** di layar orangnya. Nilainya ikut dihitung malam itu.
- **Sedikit prospek tidak langsung melambung atau jatuh.** Hasilnya ditarik ke rata-rata tim sampai datanya cukup, dan kolom **Keyakinan** menyebut seberapa bisa dipercaya.
- **Balasan yang diketik langsung di OmniCRM tidak terbaca, dan tidak dianggap gagal.** Sales yang balasannya kurang dari 30% tercatat di ClickERP tidak dinilai responsnya.
- **Cuti tidak menurunkan nilai.** Targetnya dikurangi hari cuti, dan permintaan atau tenggat yang jatuh saat cuti tidak dihitung.
- **Prospek yang dialihkan tetap menjadi hasil orang yang paling lama memegangnya.** Yang menang menjadi milik pemegangnya saat ditutup.
- Alasan kalah seperti salah sambung ditandai **Bukan Prospek** di CRM ▸ Konfigurasi ▸ Alasan Kalah, supaya tidak menurunkan konversi.
- Tiap hasil menyimpan versi dan isi rumus yang dipakainya.

**Beban sekarang**

| Tahap urusan | Poin |
|---|---|
| Prospek baru | 1 |
| Penawaran yang baru lewat masa berlaku | 1 |
| Sedang dikerjakan, atau penawarannya masih draf | 2 |
| Sudah ditawari | 3 |
| Negosiasi: penawarannya direvisi, atau diskonnya sedang diajukan | 5 |
| Proyek Pasar, atau nilainya di atas batas yang Anda tetapkan | 8 |

- Peluang, Inquiry, dan penawaran dalam satu urusan dihitung sekali, menurut tahapnya yang paling jauh.
- Penawaran yang lewat masa berlaku lebih dari 30 hari tidak lagi menjadi beban, tetapi tampil di **Perlu Ditutup**.
- Kapasitas penuh mengikuti beban tim yang biasa, atau angka yang Anda tetapkan. Perubahannya paling banyak 5% per malam, supaya lonjakan beban seluruh tim tetap terlihat. Kapasitas tiap orang dikurangi cuti dan jam kerjanya tujuh hari ke depan, dan bisa diatur khusus oleh Manajer Penjualan.
- Daftarnya dibuka dengan yang tersedia dan paling longgar di atas. Yang cuti atau tidak menerima prospek ada di bawah.
- **Ketersediaan** membaca cuti, absen, dan tanggal keluar. Akun yang sedang daring tidak dianggap bukti hadir.

**Siapa yang melihat**

- Sales hanya melihat miliknya, beserta hal yang paling menaikkan nilainya.
- Ketua tim melihat timnya. Manajer Penjualan melihat semuanya, termasuk pola yang perlu diperiksa. Pola itu tidak mengurangi nilai.
- Tidak ada yang bisa mengubah hasilnya. Bila keliru, yang dibetulkan dokumennya.

## Pembagian Prospek

`clickerp_sales_allocation` — Setiap ada Inquiry baru, sistem mencatat sales yang akan dipilihnya beserta sebabnya.

**Letak:** CRM ▸ Laporan ▸ Usulan Pembagian, Perbandingan Pembagian, dan Simulasi Pembagian · aturannya di CRM ▸ Konfigurasi ▸ Performa dan Beban Sales, tab **Pembagian Prospek**

**Bawaannya mode bayangan.** Penanggung jawab Inquiry tidak berubah, sales tidak menerima kabar, dan tidak ada langkah tambahan bagi siapa pun. Setelah 14 hari, Manajer Penjualan diingatkan untuk membandingkan hasilnya.

**Cara memakai**

1. Buka **Perbandingan Pembagian**. Grafiknya menyandingkan jumlah prospek tiap sales menurut kenyataan dan menurut usulan sistem.
2. Ada yang janggal? Buka **Usulan Pembagian**, lalu klik Inquiry-nya. Semua calon tampil, lengkap dengan sebab yang tidak dipilih.
3. Ingin mencoba aturan lain? Buka **Simulasi Pembagian**, ubah angkanya, lalu klik **Jalankan**. Prospek yang sudah lewat dibagi ulang di layar itu saja.
4. Tidak yakin angkanya? Klik **Bandingkan Beberapa Susunan**. Aturan yang berlaku disandingkan dengan beberapa susunan lain: bagian terbesar, puncak beban, dan prospek yang tidak kebagian. Yang paling merata ditandai, dan **Pakai** mengisikannya ke simulasi.
5. Hasilnya cocok? Klik **Jadikan Aturan yang Berlaku**.

**Mode Dibantu**

Setelah hasil bayangannya Anda setujui, pilih **Dibantu** di tab **Pembagian Prospek**. Usulannya lalu tampil di Inquiry yang penanganannya berbeda:

- **Serahkan ke Usulannya** memindahkan Inquiry dan peluangnya, dan penerimanya mendapat aktivitas.
- **Pilih yang Lain** membuka semua calonnya, lalu klik **Serahkan** di baris orangnya. Giliran yang terpakai ikut berpindah ke orang itu.
- **Biarkan** mencatat bahwa penanganannya sudah benar.

Manajer Penjualan memutuskan untuk semua orang, dan ketua tim untuk anggotanya. Sales tidak melihat usulannya. Yang menunggu bisa diselesaikan sekaligus di **Usulan Pembagian**, saringan **Menunggu Keputusan**. PJ kontak pelanggannya tidak ikut berganti, karena punya persetujuannya sendiri. Usulan dari masa bayangan tidak ikut menunggu.

**Yang tidak dibagi**

| Keadaan | Diusulkan ke |
|---|---|
| Pelanggan yang masih terlindungi | PJ-nya |
| Pelanggan yang permintaan lainnya masih dikerjakan, termasuk yang baru dikenali dari email atau nomornya | Sales yang sedang melayaninya |
| Permintaan yang ditautkan ke Proyek Pasar, atau sangat mungkin termasuk proyek yang sudah terverifikasi | PJ proyeknya |
| Peluangnya sudah dikerjakan seseorang sebelum Inquiry-nya dibuat | Sales yang mengerjakannya |

**Cara memilih**

- **Syarat diperiksa dulu.** Yang cuti, belum absen, penuh, mencapai batas harian, bukan pemegang bidangnya, atau ditolak pelanggannya tidak ikut. Indeks rendah tidak pernah menjadi sebab ditolak.
- **Bagian tiap orang** dihitung dari indeksnya, ruang kerjanya, dan bidangnya. Bawaannya paling sedikit 5% dan paling banyak 35%.
- **Bergiliran menurut bagian, tanpa acakan.** Tiap giliran jatah setiap calon bertambah sebesar bagiannya, dan yang terbanyak dipilih. Yang sedang cuti atau penuh tidak kehilangan jatahnya.
- Bila bagiannya sama, yang paling lama belum terpilih didahulukan.
- Beban dihitung seandainya semua usulan sebelumnya memang dijalankan.
- **Yang Menangani** selalu pemegangnya sekarang, juga bila peluang atau Inquiry-nya sudah dialihkan.
- Tiap usulan menyimpan isi aturan yang dipakainya, dan tidak bisa diubah orang.

**Yang bisa diatur**

- **Aturan Khusus Pembagian** di menu Konfigurasi: bidang, kota, atau kanal yang hanya boleh dipegang orang tertentu, atau yang didahulukan untuk mereka. Usulan yang keliru bisa langsung dijadikan aturan lewat **Buat Aturan Khusus** di layarnya; kebutuhan dan salesnya sudah terisi.
- **Per orang** di Performa dan Beban, tab **Kapasitas**: ikut menerima prospek atau tidak, dan batas hariannya. Ketua tim bawaannya tidak ikut.
- **Pembagian Prospek** bisa dimatikan kapan saja. Inquiry tetap berjalan seperti biasa.

**Batasan saat ini**

- Belum menugaskan otomatis. Dalam mode Dibantu pun, penanggung jawab baru berganti setelah seseorang menyetujuinya.
- Simulasi memakai indeks, kapasitas, dan aturan perlindungan hari ini, dan memperkirakan beban dari jumlah peluang yang terbuka saat itu. Menang atau kalahnya tidak diperkirakan.

## Kontribusi Penjualan

`clickerp_sales_attribution` — Siapa saja yang ikut menghasilkan sebuah pesanan, beserta buktinya, dan usulan pembagian komisinya.

**Letak:** Laporan Penjualan ▸ Kontribusi · tombol **Kontribusi** di pesanan · aturannya di CRM ▸ Konfigurasi ▸ Kontribusi Penjualan

Pencatatannya berjalan sendiri setelah pesanan dikonfirmasi. **Tanpa persetujuan, komisi tetap untuk penjualnya seperti biasa.**

| Kontribusi | Bobot | Dibaca dari |
|---|---|---|
| Menemukan prospek | 10% | Pencatat pertama peluangnya |
| Menggali kebutuhan | 10% | PIC Inquiry-nya |
| Konsultasi teknis | 10% | Dicatat orang, lalu diperiksa orang lain |
| Demo produk | 5% | Yang meminjamkan unit demo |
| Mengembangkan peluang | 15% | Pemegang peluangnya, menurut lamanya memegang |
| Penawaran dan negosiasi | 20% | Pengirim penawarannya |
| Menutup penjualan | 25% | Penjual di pesanannya |
| Hubungan pelanggan | 5% | PJ pelanggannya saat itu |
| Menemukan proyek | 0% | Penemu Proyek Pasar. Diakui saja, tanpa bagian komisi |

**Cara memakai**

1. Buka **Per Pesanan**. Yang tampil lebih dulu adalah pesanan yang dikerjakan beberapa orang.
2. Penyetuju membuka yang **Menunggu Persetujuan**, membaca buktinya, lalu mengubah persennya bila perlu.
3. Klik **Setujui**. Komisi faktur pesanan itu, juga faktur berikutnya, dibagi menurut persen tersebut.
4. Ada bantuan yang belum tertulis, misalnya kunjungan teknis? Klik **Catat Kontribusi** dan tulis buktinya.

**Aturannya**

- **Mengalihkan peluang atau pelanggan tidak menghapus kontribusi orang sebelumnya.**
- Bobot yang tidak ada buktinya menjadi milik penjualnya. Bisa diubah menjadi disebar ke yang ikut.
- Pembagian diusulkan bila bagian orang lain paling sedikit 10%. Di bawah itu cukup dicatat.
- Yang ikut menerima bagian tidak bisa menyetujuinya. Hal yang sama kini berlaku untuk **Pembagian Komisi** yang diisi tangan.
- Admin yang hanya mencatat peluang atau mengirimkan penawaran tidak dihitung ikut menjual. Ini bisa diubah.
- Mengubah pembagian yang sudah disetujui melewati persetujuan lagi. Yang lama berlaku sampai ada keputusan baru.
- Komisi yang sudah diperiksa atau terkunci, dan pembagian yang diisi tangan, tidak disentuh.
- Sales hanya melihat pesanan yang ikut ia kerjakan.

**Batasan saat ini**

- Komisi per karyawan dihitung sesudahnya di [Komisi Penjualan](sdm.md#komisi-penjualan). Orang tanpa data karyawan tidak bisa menerima bagian.
- Kontribusi menghitung peran yang berbukti, bukan banyaknya aktivitas.

## Langganan

`clickerp_subscriptions` — Penjualan berulang dengan penagihan otomatis.

**Letak:** Langganan ▸ Langganan · Langganan ▸ Laporan

**Cara memakai**

1. Buat penawaran dan pilih plan berulangnya.
2. Konfirmasi; langganan mulai berjalan dan ditagih tiap periode.
3. Gunakan **Perpanjang**, **Upsell**, **Jeda**, atau **Tutup Langganan** sesuai kebutuhan.
4. **Tagih Sekarang** tidak wajib, karena penagihannya otomatis. Bila periode berikutnya belum dimulai, periode dan jumlahnya ditampilkan dulu sebelum fakturnya terbit.
5. Saat kontrak yang dijeda dilanjutkan dan ada periode yang terlewat, pilih penagihan mulai tanggal baru (bawaan) atau menagih juga masa jeda.
6. Bila penagihannya terhenti, penjual mendapat aktivitas berisi penyebabnya. Perbaiki, lalu klik **Keluarkan dari Pengecualian**. Tombol ini hanya untuk Administrator Langganan, jadi satu di antaranya ikut dikabari bila penjualnya tidak berhak.

**Kemampuan**

- Penagihan dan penutupan otomatis
- Kontrak yang hampir berakhir muncul di **Pekerjaan Saya** milik salesnya, bawaannya 60 hari sebelumnya, lalu hilang setelah penawaran perpanjangannya dibuat. Yang tidak punya sales tampil di Manajer Penjualan. Pelanggan tidak dikirimi apa pun
- Jumlah hari dan masa kontraknya diatur di **Langganan ▸ Konfigurasi ▸ Pengaturan**. Kontrak yang ditagih bulanan diingatkan setahun sekali
- Kontrak yang dijadwalkan berhenti tidak ditagih untuk periode sesudahnya
- Perpanjangan membawa jasa berulang saja; biaya sekali bayar ditinggalkan dan disebutkan di catatan pesanan
- Alasan berhenti berlangganan
- Laporan MRR, ARR, retensi, dan churn

**Batasan saat ini**

- Sisa periode yang sudah dibayar sebelum jeda tidak dihitung otomatis. Bila perlu diganti, geser **Mulai Ditagih** saat melanjutkan.
- Pembayaran otomatis dengan kartu tersimpan dan layanan mandiri penuh di portal belum tersedia.

## Otomasi pemasaran

`clickerp_marketing_automation` — Kampanye bercabang yang berjalan sendiri menurut perilaku pelanggan.

**Letak:** Otomasi Pemasaran ▸ Kampanye · Otomasi Pemasaran ▸ Pelaporan

**Cara memakai**

1. Mulai dari **Muat Templat**, atau rancang alur sendiri.
2. Klik **Tes** untuk mencoba pada satu peserta.
3. Klik **Mulai**, lalu pantau peserta dan statistiknya.

**Kemampuan**

- Pemicu filter, tanggal, hari jadi, manual, webhook, dan peristiwa
- Email, SMS, kupon, dan percabangan If/Else
- Pelacakan buka, klik, dan balasan
- Langkah **Kirim WhatsApp** (`clickerp_wa_marketing`), terpasang sendiri bila WhatsApp ada

**Kampanye WhatsApp**

1. Klik **Muat Templat**: Pengingat Faktur, Tindak Lanjut Penawaran, atau Promosi. Untuk promosi, ganti `[isi]` di templat pesannya lebih dulu.
2. Klik **Tes** untuk melihat pesannya pada satu dokumen. Tidak ada yang terkirim.
3. Klik **Aktifkan Kirim WhatsApp**. Kotak kuning menyebutkan apa yang masih kurang.
4. Promosi menunggu Pengelola WhatsApp di **WhatsApp ▸ Persetujuan Promosi**.
5. Klik **Mulai**.

Pengelola WhatsApp bisa menghentikan semuanya di **WhatsApp ▸ Kendali Kirim Otomatis**.

Pengingat Faktur mendaftarkan faktur tepat 3 hari sebelum jatuh tempo, sejak kampanye dimulai. Faktur yang sudah lebih dekat dari itu tidak ikut; pakai **Daftarkan Peserta** atau kirim manual.

**Batasan saat ini**

- Pemicu kunjungan halaman belum tersedia.
- Templat berkupon membutuhkan hak Penjualan.

## WhatsApp

`clickerp_wa_hub` — Kirim penawaran dan faktur dari dokumennya, dengan status kembali ke sana.

**Letak:** tombol **Kirim WA** pada Penawaran dan Faktur · WhatsApp ▸ Konfigurasi (admin)

**Cara memakai**

1. Buka penawaran atau faktur, lalu klik **Kirim WA**. Nomor, templat, dan pesan sudah terisi.
2. Periksa pratinjau. Ubah teksnya bila perlu, lalu klik **Kirim**.
3. Klik lencana **WA (N)** untuk melihat status, balasan, dan **Buka Thread di OmniCRM**.

**Menyiapkan (admin, sekali saja)**

1. Isi alamat dan rahasia di `.env` ([daftarnya](../smart-whatsapp/11-KONTRAK-OMNICRM.md#1-environment-server)).
2. Di **Nomor WhatsApp**, sinkronkan nomor dan pengguna. Tetapkan jenis tiap nomor, lalu aktifkan.
3. Di **Pasangan Pengguna**, periksa dan setujui pasangannya.
4. Di **Izin Nomor**, tentukan siapa boleh memakai nomor mana.
5. Coba dulu dengan **Uji Coba**, mode bawaan. Setelah yakin, ubah menjadi **Kirim Manual** di **Mode Kirim per Dokumen**.

**Saat sales cuti:** Manajer Penjualan membuka **WhatsApp ▸ Delegasi** dan mengisi pengganti serta tanggalnya. Hak itu berakhir sendiri.

**Kemampuan**

- Hak kirim diperiksa dari dokumen, izin nomor, dan cakupan nomor
- STOP dua tingkat: promosi saja, atau semua pesan
- Permintaan lisan dicatat siapa pun lewat **Catat Permintaan Berhenti** di kontaknya. Promosi berhenti ke nomor itu; penawaran dan tagihan tetap jalan. Hanya pengelola WhatsApp yang bisa mencabutnya
- Tautan aman yang menghitung kapan pelanggan membukanya
- CS Ringkasan Terbatas untuk melihat status tagihan tanpa membuka dokumennya
- Dokumen lain yang punya kontak bisa ditambah admin di **Konfigurasi ▸ Mode Kirim per Dokumen ▸ Baru**, tanpa kode
- Penawaran pemasok (Sourcing), tanpa harga dan nama pemasok lain

### Mengambil Inquiry dari WhatsApp

`clickerp_inquiry_chat` — Pesan pelanggan yang dipilih menjadi Inquiry, tanpa disalin.

Bawaannya mati. Administrator menyalakannya di **Pengaturan ▸ CRM ▸ Ambil Inquiry dari WhatsApp**.

1. Di daftar Inquiry, klik **Ambil dari WhatsApp**, lalu pilih percakapannya. Tautan percakapan dari OmniCRM juga bisa ditempel.
2. Centang pesan yang berisi permintaan. Barang dan jumlah yang terbaca langsung tampil di samping.
3. Klik **Buat Inquiry**. Kontak, kebutuhan, dan tautan percakapannya sudah terisi.

- Hanya pesan yang dicentang yang tersimpan. Sisanya tetap di OmniCRM.
- Yang tampil hanya percakapan dari nomor sendiri, nomor yang didelegasikan, dan nomor CS bersama, sepanjang akun OmniCRM Anda juga boleh membukanya. Percakapan nomor Keuangan dan SDM tidak pernah tampil.
- Percakapan yang masih punya Inquiry berjalan ditandai, supaya satu permintaan tidak dikerjakan dua orang.
- Yang dimuat 50 percakapan dan 50 pesan terbaru. Foto dan berkas dibuka di OmniCRM.

**Batasan saat ini**

- Belum dicoba dengan nomor WhatsApp nyata, termasuk **Ambil dari WhatsApp**.
- Kirim langsung ke banyak penerima dari daftar belum tersedia; pakai [kampanye](#otomasi-pemasaran).
- Promosi rutin sebaiknya lewat WhatsApp Resmi. WhatsApp Biasa dibatasi per hari karena nomornya bisa diblokir.
- Lampiran PDF aktif setelah `PUBLIC_BASE_URL` diisi, karena OmniCRM mengambil berkasnya lewat alamat itu.

## Riwayat PJ

`clickerp_ownership` — Siapa penanggung jawab pelanggan, sejak kapan, dan mengapa berganti.

**Letak:** tab **Riwayat PJ** pada Kontak, Prospek, dan Penawaran

**Cara memakai**

1. Ganti penanggung jawab prospek atau penawaran seperti biasa. Riwayatnya tercatat sendiri. Untuk pelanggan, pakai [Ganti PJ](#perlindungan-pelanggan).
2. Untuk memperbaiki pencatat pertama atau sumber lead, Manajer Penjualan mengklik **Koreksi Atribusi** dan mengisi alasannya.

**Batasan saat ini**

- Dokumen lama diisi dari pembuat catatannya, sehingga riwayat sebelum pemasangan tidak ada.
- Saat dua peluang digabung, pencatat dan PJ keduanya tetap tertulis. Pencatat pertamanya adalah yang lebih dulu mencatat.

## Kirim Langsung

`clickerp_dropship` — Barang dikirim pemasok langsung ke pelanggan, tanpa masuk gudang.

**Letak:** tombol **Kirim Langsung** di bawah daftar barang penawaran · tombol **Kiriman ke Pelanggan** di order pembelian

**Cara memakai**

1. Bila ada barang yang punya pemasok dan stoknya kurang, sales mengklik **Kirim Langsung** di bawah daftar barang. Semua barang itu ditandai sekaligus, dan bisa dilepas lagi per baris. Untuk barang lain, kolomnya ditampilkan lewat tombol kolom di kanan daftar barang. Status stoknya mengikuti lama kirim pemasok, bukan stok gudang.
2. Saat pesanan dikonfirmasi, draf PO ke pemasoknya sudah siap dengan alamat pelanggan. Pembelian memeriksa dan mengonfirmasinya.
3. Setelah pemasok berangkat, Pembelian mengklik **Kiriman ke Pelanggan** di PO itu, mengisi nomor resinya, lalu mengklik **Baru Dikirim**.
4. Setelah pelanggan menerima, isi tanggal terima, nama penerima, nomor seri, dan bukti terimanya, lalu klik **Sudah Diterima Pelanggan**.

**Aturannya**

- Barangnya tidak pernah tercatat masuk stok gudang. Nilai pokoknya tetap terhitung.
- Sales melihat posisi dan resinya di pesanan, tanpa nama pemasok dan harga beli.
- Yang datang sebagian dicatat sebagian. Sisanya tetap ditunggu.
- Bila pelanggan belum membayar DP atau pelunasan yang disyaratkan, Pembelian melihat peringatannya di PO. Barang yang telanjur berangkat tetap bisa dicatat, dengan alasan yang terbaca oleh sales.
- Bukti terima disimpan Pembelian. Centang **Bukti Boleh Dilihat Sales** hanya bila tidak memuat nama pemasok.
- Garansinya mulai dari tanggal diterima pelanggan.
- Produk tanpa pemasok ditolak saat dikonfirmasi, supaya tidak ada pesanan yang tidak dibelikan.

## Pinjaman Demo

`clickerp_demo_loan` — Unit yang dipinjam pelanggan untuk dicoba tetap tercatat milik perusahaan.

**Letak:** Penjualan ▸ Order ▸ Pinjaman Demo · Inventaris ▸ Operasi ▸ Transfer ▸ Pinjaman Demo · aturannya di Penjualan ▸ Konfigurasi ▸ Pinjaman Demo

**Cara memakai**

1. Sales memilih pelanggan dan unitnya, lalu mengklik **Siapkan**. Tanggal kembalinya terisi 14 hari.
2. Gudang memvalidasi transfernya. Tanda terimanya dicetak dari pinjaman itu.
3. Sales diingatkan dua hari sebelum tanggal kembali, dan lagi bila sudah lewat.
4. Bila unitnya kembali, klik **Unit Kembali**. Gudang memeriksa lalu memvalidasi transfernya.
5. Bila pelanggannya jadi membeli, klik **Jadi Dibeli**. Penawarannya memakai unit yang sudah ada di pelanggan, jadi tidak perlu dikirim ulang.

**Aturannya**

- Unit yang dipinjam tidak terhitung siap jual, dan tidak bisa dipinjamkan dua kali.
- Lebih dari 30 hari, atau diperpanjang melewatinya, hanya oleh Manajer Penjualan. Lama bawaan, batas, dan pengingatnya bisa diubah.
- Lokasi asal unit demo bisa dipilih. Bila kosong, diambil dari stok gudang utama.

## Profil Kontak

`clickerp_contact_profile` — Hubungan antarperusahaan, beberapa industri, peran orang di perusahaan pelanggan, dan tautan media sosialnya.

**Letak:** Kontak ▸ buka kontaknya ▸ tab **Profil** · Kontak ▸ Pengaturan Profil

**Cara memakai**

1. **Hubungan:** di tab **Profil**, pilih sebutannya, misalnya "Kontraktor untuk", lalu kontak satunya. Di kontak satunya langsung terbaca "Pengguna akhir dari". Isi **Sejak** dan **Sampai** bila tahu.
2. **Industri lain:** di tab Penjualan & Pembelian, isi **Industri Tambahan** di bawah industri utamanya.
3. **Peran:** buka kartu orangnya di tab Kontak, lalu pilih perannya, misalnya Pembelian atau Keuangan / Penagihan. Satu orang boleh punya beberapa peran.
4. **Media sosial:** di tab **Profil**, tempel tautannya. Medianya terisi sendiri. Bila hanya tahu namanya, pilih medianya dulu, lalu tulis @nama. Tautannya tampil di bawah Situs Web dan terbuka dengan satu klik.
5. **Mencari:** di daftar Kontak, ketik di pencarian lalu pilih **Punya Hubungan**, **Peran Kontak**, atau **Industri**. Daftarnya juga bisa dikelompokkan menurut industri dan peran.

**Mengirim dokumen ke orang yang tepat**

Bawaannya mati. Manajer Penjualan menyalakannya di Kontak ▸ Pengaturan Profil ▸ **Penerima Dokumen**, per perusahaan:

| Dokumen | Peran yang didahulukan (bawaan) | Berlaku di |
|---|---|---|
| Penawaran | Pembelian | Email dan WhatsApp |
| Faktur pelanggan | Keuangan / Penagihan | Email dan WhatsApp |
| Pemberitahuan pengiriman | Penerima Barang | Email |

- Orangnya menggantikan alamat umum perusahaan. Orang lain yang memang tertulis di dokumennya tetap ikut dikirimi email.
- Bila yang tertulis di dokumen sudah punya peran itu, hanya dia yang diusulkan. Sesudahnya dicari orang di alamat atau cabang itu, baru seluruh perusahaannya.
- Yang tidak punya email atau nomor dilewati. Bila tidak ada yang cocok, penerimanya seperti biasa.
- Usulan penawaran dan faktur masih bisa diganti sebelum dikirim. Pemberitahuan pengiriman dikirim sendiri, jadi langsung memakai aturan ini.

**Aturannya**

- Hubungan yang sama tidak tercatat dua kali untuk masa yang sama, juga bila ditulis dari kontak satunya. Yang sudah berakhir boleh dicatat lagi.
- Hubungan hanya informasi. Penanggung jawab, perlindungan pelanggan, piutang, dan perusahaan induknya tidak berubah.
- Laporan penjualan tetap memakai industri utama. Industri tambahan hanya dipakai di daftar Kontak, dan diikuti semua orang di perusahaan itu.
- Saat kontak digabung, hubungan, industri, peran, dan tautannya ikut pindah. Hubungan yang menjadi dobel disatukan beserta masa berlaku dan catatannya.
- Hanya tautan web (http atau https) yang diterima.
- Sales mengisi semuanya di kontak yang boleh ia ubah. Jenis hubungan, daftar peran, dan penerima dokumen diatur Manajer Penjualan.
- Pihak di Proyek Pasar tampil di tab Profil sebagai bacaan, menurut hak pembacanya. Isinya tetap diubah di proyeknya.

**Batasan saat ini**

- Mengirim beberapa penawaran sekaligus dari daftar masih memakai penerima biasa.
- Konfirmasi pesanan, surat tagihan jatuh tempo, dan SMS pengiriman belum mengikuti peran.
- Arah jenis hubungan ("Sama di Kedua Sisi") terkunci setelah jenisnya dipakai. Buat jenis baru bila perlu.
- Tautan media sosial dirapikan bentuknya, tetapi tidak diperiksa apakah halamannya benar ada.

## Perlindungan Pelanggan

`clickerp_customer_protection` — Pelanggan tetap dipegang PJ-nya selama masa tertentu, dan mengganti PJ perlu keputusan orang yang tidak berkepentingan.

**Letak:** CRM ▸ Penjualan ▸ PJ Pelanggan · kontak pelanggan, tab **Riwayat PJ** · aturannya di Penjualan ▸ Konfigurasi ▸ Kendali Penjualan

**Kapan pelanggan terlindungi**

| Dasar | Mulai | Lamanya |
|---|---|---|
| Penawaran | Pertama kali dikirim | 14 hari. Merevisinya tidak mengulang hitungan |
| Pembelian | Tanggal faktur terakhir | 12 bulan |
| Pesanan berjalan | Tanggal pesanan | Sampai ditagih, paling lama 12 bulan |

Bila lebih dari satu berlaku, yang dipakai yang paling lama. Penawaran yang disusulkan terus-menerus melindungi paling lama 42 hari berturut-turut, kecuali pelanggannya membeli.

**Yang terjadi bila sales lain menawari pelanggan itu**

| Pilihan | Akibatnya |
|---|---|
| Mati | Tidak ada perlindungan |
| Catat saja | Tercatat di **Penawaran ke Pelanggan Sales Lain** |
| Peringatkan (bawaan) | Pita di penawaran dan Inquiry menyebut PJ-nya. Tetap bisa dikirim |
| Tahan sampai disetujui | Penawaran menunggu lewat **Ajukan Persetujuan** |

PJ-nya sendiri tidak melihat pita atau langkah tambahan apa pun.

**Mengganti PJ**

1. Di kontak pelanggan, klik **Ganti PJ**. Pilih PJ barunya, sebabnya, lalu tulis penjelasannya.
2. Penyetuju melihat keadaan pelanggannya: perlindungan, penawaran dan peluang terbuka, faktur terakhir, dan jumlah pelanggan calon PJ-nya.
3. Penyetuju boleh memilih orang lain di **PJ yang Ditetapkan**, lalu mengklik **Setujui** atau **Tolak** dengan alasan.

Manajer Penjualan yang tidak berkepentingan langsung menggantinya dari layar yang sama, tetap dengan alasan. Beberapa pelanggan sekaligus: centang di daftar **Kontak**, lalu pilih **Tindakan ▸ Ganti PJ**.

**Pendamping sementara.** PJ atau penyetuju menunjuk sales lain di **Pendampingan**, paling lama 90 hari. PJ-nya tidak berubah, dan pendampingannya berakhir bila PJ-nya berganti.

**Saat PJ-nya keluar kerja.** Penerusnya langsung melayani, dan pelanggannya tampil di **PJ Perlu Ditinjau**. Klik **Pertahankan PJ** atau **Ganti PJ**. Pilihan lain ada di Kendali Penjualan.

**Aturannya**

- Pengaju, PJ lama, dan calon PJ tidak bisa memutuskan. Bila tim PJ lama punya ketua yang termasuk penyetuju, ia yang memutuskan lebih dulu.
- Yang ikut pindah hanya peluang, Inquiry, dan penawaran yang belum selesai. Pesanan, faktur, dan komisi lama tetap atas nama PJ sebelumnya.
- Pelanggan yang meminta tidak dilayani seseorang ditandai saat itu juga. Tandanya hilang bila pengajuannya ditolak atau ditarik, dan penyetuju bisa mencabutnya.
- Yang melindungi hanya penawaran dari PJ atau pendampingnya. Penawaran sales lain tidak memperpanjang apa pun.
- Calon pelanggan yang sudah punya peluang, Inquiry, atau penawaran diperlakukan sama. Kontak yang belum digarap siapa pun bebas diganti PJ-nya.
- Mengganti induk perusahaan dan menggabungkan kontak mengikuti aturan yang sama, supaya tidak menjadi jalan pintas.
- Kontak yang pindah perusahaan tidak membawa pelanggannya. Kepindahannya tercatat di tab **Riwayat PJ**.
- Pelanggan yang belum punya PJ bebas diisi. Faktur uang muka dan faktur yang seluruhnya dikembalikan tidak melindungi.
- Perusahaan induk dan anak di bawahnya dihitung sebagai satu pelanggan.
- Perlindungan yang berakhir tetap tersimpan beserta sebabnya.

## Proyek Pasar

`clickerp_market_project` — Proyek dan tender dicatat begitu sales mengetahuinya, walau pembelinya belum jelas. Bila pemenangnya nanti menghubungi sales lain, penemunya tetap tercatat.

**Letak:** CRM ▸ Penjualan ▸ Proyek Pasar · aturannya di CRM ▸ Konfigurasi ▸ Proyek Pasar

**Mendaftarkan proyek**

1. Klik **Baru**, lalu isi nama proyek, pengguna akhir atau kotanya, dan kebutuhannya. Dari peluang yang sudah ada, klik **Jadikan Proyek** dan isiannya terbawa.
2. Tambahkan bukti: satu pengumuman resmi beserta tautan atau nomornya, atau dua catatan kegiatan Anda.
3. Klik **Ajukan Pemeriksaan**. Manajer Penjualan yang bukan penemu, PJ, atau pengajunya mengklik **Verifikasi**, **Perlu Bukti Tambahan**, atau **Tolak**.

**Bila permintaannya masuk ke sales lain**

- Inquiry dan peluang baru dicocokkan sendiri dengan proyek yang terdaftar: nomor pengadaan, pengguna akhir, kebutuhan, kota, dan tahunnya. Instansi, kota, atau nomor lot yang jelas berbeda berarti proyek lain.
- Penerimanya melihat pita berisi nama proyek, PJ-nya, dan sebabnya. Ia mengklik **Termasuk Proyek Itu** atau **Bukan**. Yang sudah dijawab tidak ditanyakan lagi.
- Menautkannya tidak mengganti siapa yang melayani pelanggan itu. PJ proyek dikabari, dan nama penemunya tidak berubah.

**Yang dijaga di tiap tahap**

| Tahap | Perlindungannya |
|---|---|
| Terdaftar | Tanggal pencatatannya |
| Diperiksa | Sementara |
| Layak, Pengembangan, Pengadaan, Ada Pemenang, Pelaksanaan | Penuh |
| Terpenuhi, Ditutup, Batal | Pengakuan penemunya |

**Aturannya**

- Satu proyek bisa punya beberapa paket, dan tiap paket punya PJ dan nilainya sendiri. Nilai proyeknya dihitung dari paketnya.
- Satu proyek bisa punya banyak peserta, kontraktor, dan distributor. Itu wajar, dan bukan data ganda.
- Dugaan proyek ganda diputuskan Manajer Penjualan yang tidak terlibat, dan verifikasinya menunggu keputusan itu. Yang sudah terverifikasi dipertahankan; bila sama, yang lebih dulu dicatat.
- Permintaan yang masuk sebelum proyeknya didaftarkan ikut diperiksa, sampai enam bulan ke belakang.
- Setelah terverifikasi, pengguna akhir dan jenisnya hanya diubah Manajer Penjualan.
- Mengganti PJ proyek perlu persetujuan. Penemunya tetap, dan PJ lama menjadi anggota.
- Penjual yang memegang proyek terverifikasi boleh menawari pelanggan sales lain untuk proyek itu, bila pelanggan itu termasuk pihak yang disetujui manajer. PJ pelanggannya tidak berubah, dan penawarannya tetap tercatat.
- Proyek yang 90 hari tanpa kegiatan masuk tahap Tidur dan ditinjau atasannya. Yang menunggu tonggak tertentu tidak ikut tidur.
- Dokumen pengadaan yang belum diumumkan dan penawaran pesaing tidak boleh disimpan di sini.
- Penemu dan PJ hanya mengatur koordinasi dan pengakuan di dalam perusahaan, bukan hak atas proyek atau pengadaannya. Pembagian komisinya belum dihitung dari sini.

| Yang bisa diatur | Pilihan | Bawaan |
|---|---|---|
| Terlihat oleh Sales Lain | Hanya anggota, nama dan pemegangnya, atau seluruh isinya | Nama dan pemegangnya |
| Syarat Terverifikasi | Satu rujukan resmi cukup atau tidak, dan jumlah bukti lainnya | Satu resmi, atau dua bukti lain |
| Dua Orang Mendaftarkan Proyek yang Sama | Yang lebih dulu, atau keduanya | Yang lebih dulu |
| Mengganti PJ Proyek | Perlu disetujui, atau bebas | Perlu disetujui |
| Ditinjau Lagi Setelah | Jumlah hari tiap tahap | 30, 30, dan 45 hari |
| Menjadi Tidur Setelah | Jumlah hari | 90 hari |

## Jaminan Tender

`clickerp_tender_bond` — Jaminan penawaran, pelaksanaan, uang muka, dan pemeliharaan diingatkan sebelum habis, dan uangnya terlihat sampai kembali.

**Letak:** CRM ▸ Penjualan ▸ Proyek Pasar ▸ Jaminan Tender · Akuntansi ▸ Transaksi ▸ Jaminan Tender dan Uang Jaminan Belum Kembali · aturannya di CRM ▸ Konfigurasi atau Akuntansi ▸ Konfigurasi ▸ Jaminan Tender

**Cara memakai**

1. Buka proyek pasarnya, lalu klik **Jaminan**. Di peluang atau pesanan yang belum terhubung ke proyek pasar, klik **⋮** di samping namanya, lalu pilih **Catat Jaminan Tender**. Pemilik pekerjaan dan nilai pekerjaannya terisi sendiri.
2. Pilih jenis dan bentuknya, lalu isi nilai, penerbit, nomor, dan masa berlakunya. Nilainya bisa dihitung dari persentase. Lampirkan pindaiannya bila ada.
3. Klik **Nyatakan Berlaku**. Penanggung jawab dan Keuangan diingatkan 30 hari dan 7 hari sebelum masa berlakunya habis.
4. Bila pekerjaannya mundur, klik **Perpanjang**. Tanggal, nomor, dan biaya lamanya tetap tersimpan di riwayat.
5. Setelah jaminannya boleh ditarik, minta aslinya kembali, lalu klik **Sudah Dikembalikan**.

**Uangnya**

- Isi **Biaya Provisi** dan **Uang yang Ditahan**. Untuk jaminan tunai, seluruh nilainya dianggap ditahan.
- Keuangan mengklik **Siapkan Jurnal Setoran**. Yang dibuat adalah draf jurnal biasa untuk diperiksa. Setelah uangnya kembali, klik **Siapkan Jurnal Uang Kembali**.
- **Uang Jaminan Belum Kembali** menampilkan semua uang yang masih di luar beserta jumlahnya, juga yang belum dibukukan dan tambahan setoran saat diperpanjang.
- Tambahan setoran dibukukan dulu sebelum jurnal uang kembali disiapkan, supaya yang kembali dicatat seluruhnya.
- Biaya dan setoran yang belum dibukukan masih bisa disiapkan jurnalnya setelah jaminannya dikembalikan atau dicairkan. Keuangan diingatkan sampai selesai.
- Jurnal yang dibalik dianggap belum pernah dibukukan.
- **Uang Sudah Kembali** dipakai bila uangnya tidak dibukukan lewat sini. Draf jurnal setorannya ikut dibatalkan.
- Draf setoran ikut dihitung di Prakiraan Arus Kas. Uang yang ditunggu kembali hanya disebut, karena tanggalnya belum pasti.

**Aturannya**

- Jaminan penawaran ditandai boleh ditarik setelah tendernya diputuskan. Jaminan pelaksanaan dan uang muka ditandai setelah semua barang terkirim atau proyeknya selesai. Jaminan pemeliharaan ditandai sendiri.
- Bila proyek atau pesanannya batal, atau peluangnya tidak didapat, jaminannya selalu ditandai boleh ditarik.
- Bila tandanya keliru, Manajer Penjualan atau Keuangan mengklik **Kembalikan Status**. Statusnya mundur satu langkah, dan sebab yang sudah dibantah tidak menandainya lagi.
- Pengingat yang sudah ditutup muncul lagi setiap 14 hari selama jaminan atau uangnya belum kembali.
- Setelah berlaku, nilai dan tanggalnya hanya dibetulkan Keuangan atau Manajer Penjualan.
- Sales hanya melihat jaminan yang menjadi tanggung jawabnya.

**Yang perlu diatur sekali**

- Jurnal, akun uang jaminan, akun biaya provisi, akun pembayaran, dan akun jaminan yang dicairkan, oleh Manajer Keuangan. Sebelum terisi, tombol jurnalnya menyebutkan apa yang kurang.
- **Jenis Jaminan**: persentase biasanya dan kapan boleh ditarik. Bawaannya 5% untuk pelaksanaan dan pemeliharaan.

**Batasan saat ini**

- **Baru diuji dengan data contoh.**
- Proyek, peluang, dan pesanannya diperiksa sekali sehari.
- Bila jaminan bank dicairkan, yang disiapkan hanya kerugian sebesar uang yang ditahan. Tagihan bank di atas itu dicatat Keuangan sendiri.
- Untuk jaminan bermata uang asing, uang yang kembali dicatat senilai saat disetor. Selisih kursnya dicatat Keuangan sendiri.
- Berkasnya tidak disalin ke Dokumen, karena folder di sana bisa dibaca lebih banyak orang.

## Titip Jual

`clickerp_consignment` — Barang titipan pemasok ditagihkan setelah laku, dan barang yang dititipkan ke toko tetap tercatat sampai terjual.

**Letak:** Pembelian ▸ Order ▸ Titipan Pemasok · Penjualan ▸ Order ▸ Titipan ke Pelanggan · Inventaris ▸ Operasi ▸ Transfer ▸ Titipan ke Pelanggan

Kedua arahnya mati sejak awal dan dinyalakan sendiri-sendiri di **Pengaturan ▸ Inventaris ▸ Titip Jual**. Menunya baru tampil setelah dinyalakan.

**Pemasok menitip ke kita**

1. Pembelian mendaftarkan pemasoknya di **Pemasok Penitip**, lalu mengisi harga titip tiap barang.
2. Barangnya diterima lewat penerimaan biasa tanpa PO. **Barang Titipan** tercentang sendiri begitu pemasoknya dipilih. Barangnya boleh dijual, tetapi tidak masuk nilai persediaan.
3. Setelah terkirim ke pelanggan, barangnya terkumpul di **Barang Laku**. Retur pelanggan mengurangi jumlahnya.
4. Klik **Tagihkan yang Laku**. Draf tagihannya dibuat senilai harga titip, dan laporannya bisa dicetak untuk pemasok.

**Kita menitip ke pelanggan atau toko**

1. Sales mendaftarkan tokonya di **Penerima Titipan**, beserta komisinya bila ada.
2. Klik **Kirim Barang**, isi barangnya, lalu klik **Siapkan Transfer**. Gudang memvalidasinya.
3. Saat toko melapor, klik **Catat yang Laku**. Isi jumlah yang laku, atau sisa yang dihitung di sana.
4. Klik **Buat Pesanan**. Pesanan dan pengeluarannya langsung dari stok di toko itu, dengan harga pelanggan dikurangi komisinya.
5. Sisa barangnya bisa diambil lagi dengan **Tarik Kembali**.

**Aturannya**

- Tiap pengiriman dan retur ditagihkan tepat satu kali. Bila tagihannya dibatalkan, barangnya bisa ditagihkan lagi.
- Bila returnya lebih besar dari yang laku, yang dibuat adalah nota kredit.
- Tagihan yang dibalik penuh dengan nota kredit juga membuat barangnya bisa ditagihkan lagi. Salinan tagihannya tidak bisa dikonfirmasi.
- Bila isi draf tagihan atau PO-nya diubah, selisihnya ditunjukkan dan tidak ditagihkan lagi.
- PO barang laku berdiri sendiri. Tidak bisa digabung atau ditambahi barang lain.
- Barang dari PO tidak bisa ditandai titipan, dan pemiliknya tidak bisa pemasok penitip.
- Titip jual tidak bisa dimatikan selama masih ada barang titipan, barang laku yang belum ditagihkan, atau catatan yang belum selesai.
- Barang yang kita titipkan tetap milik dan nilai perusahaan, tetapi tidak terhitung siap jual untuk pelanggan lain.
- Pesanan dari barang yang dilaporkan laku tidak perlu Konfirmasi Order, karena tokonya sendiri yang melapor. Bila jumlahnya dinaikkan atau ditambah barang lain, konfirmasinya diminta lagi.
- Komisinya tetap sama walau jumlah di pesanan diubah.
- Batas harga, batas kredit, dan persetujuan lain tetap berlaku. Bila ada yang menahan, pesanannya tetap draf dan sebabnya tertulis di catatan titipannya. Bila komisinya sering tertahan batas harga, pakai daftar harga khusus untuk penerimanya.
- Nomor seri atau lot yang dilaporkan laku disisihkan untuk pengeluarannya. Gudang masih bisa menggantinya saat memvalidasi.
- Barang yang diretur dari penjualan titipan kembali menjadi titipan di toko itu. Bila barangnya dibawa ke gudang, ganti tujuannya di dokumen returnya.
- Tanggal hitungan paling lambat hari ini.
- Sales diingatkan menghitung stok tiap 30 hari sejak kiriman pertama atau hitungan terakhir. Barang yang sudah lebih dari 90 hari di toko ditandai. Keduanya bisa diubah.
- Gudang tidak melihat harga dan komisi. Sales hanya melihat penerima titipannya sendiri.

**Yang perlu diputuskan sekali**

- **Barang Laku Dibuatkan**: draf tagihan (bawaan) atau draf order pembelian. Order pembeliannya tidak membuat penerimaan baru.
- **Akun Pokok Barang Titipan**: kosong berarti akun biaya produknya.
- **Pengeluaran Barang Laku Divalidasi Sendiri**: mati, jadi Gudang yang memvalidasi.

**Batasan saat ini**

- **Baru diuji dengan data contoh.**
- Pokok penjualan barang titipan pemasok tercatat saat tagihannya dikonfirmasi, bukan saat barangnya terkirim. Tagihkan sebelum tutup bulan supaya bulannya sama.
- Faktur pelanggan yang terbit sebelum barangnya terkirim memakai harga pokok produk dulu, lalu dikoreksi sendiri saat barang milik pemasok keluar. Bila periodenya sudah ditutup, koreksinya bertanggal hari pengirimannya.
- Margin di pesanan masih memakai harga pokok produk, bukan harga titip.
- Bila barang yang sama ada yang milik sendiri dan ada yang titipan, yang datang lebih dulu dikirim lebih dulu.
- Barang titipan pemasok yang hilang, rusak, atau dipakai produksi tidak ikut ditagihkan.
- Harga titip yang diubah berlaku untuk semua yang belum ditagihkan.
- Pendapatannya dicatat penuh. Bila perusahaan hanya bertindak sebagai perantara, bicarakan pencatatannya dengan akuntan.

## Helpdesk

`clickerp_helpdesk` — Tiket dukungan dengan target layanan (SLA).

**Letak:** Helpdesk ▸ Tiket · Helpdesk ▸ Konfigurasi

**Cara memakai**

1. Buat tim, tahap, dan kebijakan SLA.
2. Tiket masuk lewat email, formulir web, portal, atau dibuat manual.
3. Tangani, balas dari catatan tiket, lalu klik **Tutup Tiket**.

**Kemampuan**

- Penugasan bergiliran, seimbang, atau menurut keahlian
- Rating pelanggan dan penggabungan tiket
- Lamanya penyelesaian tercatat juga untuk tiket yang melewati target
- Klasifikasi tiket dan draf balasan dengan bantuan AI
- Pelanggan di portal hanya membaca percakapannya. Log catatan agen dan draf balasan AI tidak tampil di sana.

**Hasil target waktu**

- **Respons Pertama** dihitung dari balasan yang sampai ke pelanggan. **Log catatan** tidak dihitung. Tiket lama yang waktunya sudah tercatat tidak diubah.
- Target yang terlewat tetap **Gagal**, tetapi jam selesainya ikut dicatat, jadi rata-rata di **Analisis Status SLA** tidak lagi terlihat terlalu bagus. Target yang belum tercapai tidak ikut dirata-rata.
- Tiket yang masuk tahap pembatalan ditulis **Tiket Dibatalkan**, bukan berhasil. Tahapnya ditandai di **Helpdesk ▸ Konfigurasi ▸ Tahap**.
- Hasilnya hanya ditulis sistem. Agen dan manajer bisa membacanya, tidak bisa mengubahnya.
- **Analisis Tiket** menampilkan jumlah tiket, persentase SLA gagal, dan rata-rata jamnya sejak dibuka. Favorit **Penyebab Terlambat** langsung membaginya menurut tipe tiket dan tim. Tiket yang belum selesai atau tidak punya target tidak ikut rata-ratanya.

### Barang dan garansi

`clickerp_helpdesk_stock` — Tiket menyimpan barang, nomor seri, pesanan asal, dan sisa garansinya.

1. Ketik atau pindai **Nomor Seri**. Barang, pelanggan, pesanan, dan garansinya terisi sendiri.
2. Nomor serinya tidak ada? Isi pelanggannya, klik **Pilih dari Pengiriman**, lalu pilih barangnya.

- Garansi dihitung dari tanggal kirim dan masa garansi yang tertulis di pesanan. Bila datanya kurang, tiket menulis sebabnya, bukan menebak.
- Alat yang dikirim kembali setelah diservis tetap memakai garansi penjualannya. Bila alatnya dijual ke pelanggan lain, garansinya mulai dari penjualan baru itu. Unit pengganti dengan nomor seri baru dihitung dari tanggal kirimnya sendiri; koreksi **Garansi Mulai** bila mengikuti unit lamanya.
- Untuk alat yang dipasang lewat proyek instalasi, garansinya bisa dimulai dari berita acara. Pilih di Inventaris ▸ Konfigurasi ▸ Pengaturan, bagian **Garansi**.
- **Garansi Mulai** tampil bila berbeda dari tanggal kirimnya, dan boleh dikoreksi. Perubahannya tercatat di tiket.
- Agen Layanan melihat ringkasan pengiriman tanpa harga. Pesanannya hanya bisa dibuka oleh yang berhak.
- Barang yang harus kembali diteruskan lewat **Buka Kasus Retur**; lihat [Retur dan klaim pemasok](manufaktur-mutu.md#retur-dan-klaim-pemasok).
- Begitu nomor serinya diisi, tiket memberi tahu bila alat itu pernah dikeluhkan: kapan, tiket mana, dan hasilnya. Klik **Lihat Riwayat** untuk membukanya. Tiket tim tertutup tidak ikut disebut.
- Ketentuan garansi barangnya terbaca di tab **Ketentuan Garansi**. Aturannya di [Kartu Garansi](#kartu-garansi).
- Nomor lot yang terkirim ke beberapa pelanggan memakai pengiriman pelanggan di tiketnya. Bila pelanggannya belum diisi, sistem tidak menebak.
- Formulir web punya kolom **Nomor Seri Alat** yang boleh dikosongkan. Bila nomornya milik pelanggan lain, hanya agen yang diberi tahu; pengirimnya mendapat jawaban yang sama seperti biasa.

### Perbaikan dari tiket

`clickerp_helpdesk_repair` — Order perbaikan dibuat dari tiketnya, dan garansinya mengikuti tanggal kirim.

1. Di tiket yang sudah punya barang, klik **Minta Perbaikan**.
2. Periksa alat, garansi, dan keluhannya, lalu klik **Kirim ke Gudang**. Keluhan dan lampirannya ikut terbawa.
3. Untuk perbaikan berbayar, Gudang mengklik **Minta Penawaran** di ordernya. Draf berisi suku cadang dan jasanya masuk ke sales pelanggan sebagai aktivitas; harganya diperiksa Penjualan.
4. Gudang mengerjakannya seperti biasa di **Perbaikan ▸ Order**. Saat selesai, agen mendapat aktivitas untuk mengabari pelanggan.

- Perbaikan menjadi **ditanggung garansi** hanya bila tiketnya **Masih Garansi**. Selain itu dibuat berbayar, dan agen diingatkan memberi tahu pelanggan lebih dulu.
- Garansinya tidak bisa diganti di order perbaikan. Hanya Manajer Layanan yang mengubahnya, lewat **Ubah Garansi Perbaikan** di tiket. Untuk menolak, pilih alasannya dari daftar; penjelasannya boleh ditambahkan. Untuk mengembalikannya menjadi garansi, tulis alasannya. Mengganti alasannya pun tercatat di tiket dan di order perbaikannya.
- Bila garansinya baru diketahui setelah perbaikan berbayarnya dibuat, tiketnya bertanda **Perlu Diputuskan**. Itu belum berarti ditolak; Manajer Layanan yang menentukan.
- Selama perbaikannya belum selesai, tiket yang sama tidak membuat order kedua untuk barang itu.
- Order perbaikan yang dibuat langsung oleh Gudang, tanpa tiket, tetap diisi seperti biasa.
- Pelanggan yang belum punya sales diteruskan ke Admin Penjualan. Selama penawarannya belum disetujui, suku cadang yang ditambah Gudang ikut masuk. Setelah disetujui, pesanannya dibiarkan dan sales mendapat aktivitas berisi selisihnya.

**Batasan saat ini**

- Cuti petugas belum diperhitungkan saat penugasan.
- Tautan penilaian menampilkan formulir; nilai baru tersimpan setelah pelanggan menekan tombolnya.
- Live chat dan pemisahan tiket belum tersedia.

## Kartu Garansi

`clickerp_warranty` — Garansi tiap barang yang pernah dikirim tercatat sendiri, dan sales mengetahuinya sebelum habis.

**Letak:** Penjualan ▸ Order ▸ Kartu Garansi · Helpdesk ▸ Kartu Garansi · aturannya di Penjualan ▸ Konfigurasi ▸ Aturan Garansi

**Yang berjalan sendiri**

- Setiap malam, barang bergaransi yang sudah dikirim masuk ke daftar. Masa garansinya dari pesanan, atau dari produknya bila di pesanan tidak tertulis.
- Sales diingatkan 30 hari sebelum garansi habis. Klik **Tawarkan Perpanjangan**, dan barang lain milik pelanggan itu yang juga segera habis ikut masuk ke satu penawaran.
- Setelah perpanjangannya dibeli, masa garansinya bertambah tanpa diketik.
- Tiket membaca garansi dari kartu ini, termasuk yang sudah diperpanjang.

**Bila garansi di tiket diketik sendiri.** Berbeda dari data pengirimannya berarti menunggu keputusan Manajer Layanan. Sebelum diputuskan, perbaikannya tercatat berbayar, dan alasannya tersimpan.

**Mengirim unit pengganti.** Di Klaim, klik **Kirim Pengganti**. Gudang menerima tugas kirimnya, dan unit baru mewarisi sisa garansi unit lama. Jumlahnya tidak bisa melebihi yang dulu dikirim.

**Ketentuan garansi.** Tulis yang ditanggung dan yang tidak di Aturan Garansi, satu hal per baris.

- Kategori atau merek tertentu boleh berbeda. Tambahkan barisnya di tabel yang sama. Yang dipakai adalah yang paling khusus: merek lebih dulu, lalu kategori terdalam. Bagian yang dikosongkan mengikuti ketentuan umum.
- Kolom **Produk** menunjukkan berapa produk yang cocok. Angka 0 biasanya berarti mereknya salah ketik.
- Ketentuan untuk satu produk ditulis di versi penawarannya, bagian **Ketentuan Garansi**, dan mengalahkan yang lain.
- Aksesori yang masa garansinya berbeda cukup diisi di produknya atau di baris penawarannya. Tiap barang punya kartu sendiri.
- Ketentuannya bisa ikut tercetak di penawaran, ringkas atau lengkap. Bawaannya tidak dicetak. Setelah penawarannya dikirim, ketentuannya tidak berubah lagi walau Aturan Garansi diganti; revisinya memakai yang terbaru.

**Riwayat klaim.** Kartu alat menampilkan jumlah tiket, perbaikan, dan klaimnya. Riwayat alat yang kembali dari servis dan unit penggantinya disambung.

- Alat dengan dua klaim dalam 12 bulan ditandai **Kerusakan Berulang**, di kartunya dan di tiket barunya. Klaim yang ditolak tidak dihitung. Angkanya sama di kedua tempat.
- Penandanya hanya untuk satu alat yang jelas. Sepuluh barang tanpa nomor seri di satu kartu tidak ditandai, karena yang rusak belum tentu barang yang sama. Alat tanpa kartu juga tidak ditandai.
- Nomor seri yang belum punya kartu hanya disambungkan dengan keluhan lama pelanggan yang sama.
- Semua klaim ada di Helpdesk ▸ Pelaporan ▸ **Riwayat Klaim Garansi**, bisa dikelompokkan menurut pelanggan, produk, hasil, dan alasan penolakannya. Formulir pelanggan dan produk juga punya tombolnya.

**Biaya garansi.** Helpdesk ▸ Pelaporan ▸ **Biaya Garansi**, Penjualan ▸ Pelaporan ▸ **Biaya Garansi**, atau Pembelian ▸ Pelaporan ▸ **Biaya Garansi**. Hanya untuk yang berhak melihat harga pokok.

- Isinya suku cadang, jasa, dan unit pengganti tiap klaim, dikurangi penggantian dari pemasok: nota kredit yang sudah diposting, atau barang pengganti yang sudah diterima lewat retur ke pemasoknya. Bila dokumennya memuat barang lain juga, yang dihitung hanya sebanyak **Jumlah Bermasalah** di kasusnya. Angkanya dibaca dari stok dan pembukuan yang sudah ada; tidak ada jurnal baru.
- Biaya yang tidak tercatat ditulis **Belum diketahui**, bukan nol. Kolom **Klaim Belum Lengkap** menunjukkan berapa klaim yang angkanya masih kurang.
- Ongkos yang tidak lewat stok, seperti ongkos kirim atau bengkel luar, dicatat dengan **Catat Ongkos** di baris klaimnya, atau **Catat Ongkos Garansi** di tiketnya. Klaim yang seluruhnya dikerjakan bengkel luar muncul di laporan setelah ongkosnya dicatat, dan ongkos tetap dihitung walau garansinya kemudian ditolak. Isi 0 bila klaimnya memang tidak berbiaya. Salah catat? Matikan **Dihitung**; perubahannya tersimpan di riwayat ongkosnya.
- **Agen Layanan mencatat ongkos yang ia bayar sendiri** langsung dari tiketnya, bila garansinya berlaku atau sedang ditangani. Ia hanya melihat catatannya sendiri, tanpa harga pokok dan laporan Biaya Garansi. Bisa dimatikan di Aturan Garansi.
- **Penggantian Belum Tercatat** berarti pemasok sudah setuju tetapi nota kredit atau barangnya belum masuk. Tandanya hilang setelah salah satunya tercatat, atau setelah kasusnya dipindahkan ke tahap selesai.
- Dibandingkan dengan **Cadangan Garansi** di Lembar Biaya, memakai lembar yang berlaku saat barangnya dikirim. Produk tanpa lembar biaya kolom cadangannya kosong.

**Alat Saya di portal.** Pelanggan melihat alatnya, tanggal beli, sisa garansi, dan kalibrasi berikutnya, lalu mengajukan keluhan langsung dari alat itu. Di tiketnya tampil barang, garansi, dan kemajuan perbaikannya.

- **Bawaannya mati**, karena tanggal di Kartu Garansi akan dibaca pelanggan. Periksa dulu isinya, lalu nyalakan **Garansi Tampil di Portal Pelanggan** di Aturan Garansi, untuk tiap perusahaan.
- Pelanggan hanya melihat alat perusahaannya sendiri. Biaya, catatan internal, dan alasan penolakan tidak pernah tampil; yang ditolak ditulis "Keputusannya disampaikan oleh tim kami". Nomor seri yang diketik agen dan bukan milik pelanggan itu juga tidak tampil.
- Tombol **Ajukan Keluhan** tampil bila ada tim Helpdesk yang formulir webnya menyala dan terlihat di portal.

**Yang dijaga**

- Masa garansi di pesanan yang barangnya sudah dikirim hanya diubah Manajer Penjualan atau Manajer Layanan.
- Perpanjangan ikut ke semua nomor seri saat barisnya dipecah, dan tetap berlaku setelah alatnya kembali dari servis.
- Bila pelanggan hanya memperpanjang sebagian alatnya, batalkan penawarannya, lalu pilih alatnya di Kartu Garansi dan tawarkan lagi.

| Yang bisa diatur | Pilihan | Bawaan |
|---|---|---|
| Yang Didaftarkan | Semua barang bergaransi, hanya yang bernomor seri, atau tidak dicatat | Semua |
| Garansi yang Diketik Sendiri | Diputuskan Manajer Layanan, atau langsung berlaku | Diputuskan manajer |
| Garansi Perbaikan Tanpa Tiket | Hanya manajer, atau siapa pun yang membuat perbaikan | Hanya manajer |
| Garansi Unit Pengganti | Sisa garansi unit lama, atau garansi baru | Sisa garansi |
| Pengingat | Mati atau menyala, jumlah hari, dan harga barang paling rendah | 30 hari, semua harga |
| Ketentuan di Penawaran | Tidak dicetak, ringkas (hanya yang tidak ditanggung), atau lengkap | Tidak dicetak |
| Kerusakan Berulang | Jumlah klaim dan masanya; 0 berarti tidak ditandai | 2 klaim dalam 12 bulan |
| Garansi Tampil di Portal Pelanggan | Mati atau menyala | Mati |
| Alasan Penolakan Garansi | Daftar bebas di Helpdesk ▸ Konfigurasi | Salah pakai, segel rusak, aksesori atau barang habis pakai, masa garansi lewat, kerusakan fisik |

**Batasan saat ini**

- Biaya jasa dihitung dari harga pokok jasanya sekarang, bukan saat dikerjakan.
- Biaya kunjungan teknisi di Layanan Lapangan belum ikut. Catat sebagai ongkos.
- Unit yang ditukar lewat retur biasa, bukan lewat **Kirim Pengganti**, tidak terhitung sebagai unit pengganti.
- Unit rusak yang kembali dan masuk lagi ke stok tidak mengurangi biaya klaimnya, walau masih bernilai.
- Barang terjual dihitung dari Kartu Garansi yang masih aktif. Kartu yang dihentikan dengan **Tunda atau Hentikan** dan barang yang diretur tidak ikut, jadi cadangannya bisa lebih kecil daripada yang sebenarnya.
- Penawaran yang sudah dikirim sebelum pengaturan ketentuannya dinyalakan tetap tercetak tanpa ketentuan.

## Kalibrasi alat pelanggan

`clickerp_customer_calibration` — Alat yang pernah dikirim terdaftar sendiri, ditawarkan sebelum jatuh tempo, dan hasil kalibrasinya terbit per nomor seri.

**Letak:** Penjualan ▸ Order ▸ Alat Pelanggan · Helpdesk ▸ Kalibrasi · Mutu ▸ Kontrol ▸ Hasil Kalibrasi · Penjualan ▸ Konfigurasi ▸ Kalibrasi Ulang

**Menyiapkan, sekali saja**

1. Manajer Penjualan membuka **Kalibrasi Ulang**, mengklik **Atur Kategori**, lalu mengisi jarak bulannya. Kategori di bawahnya ikut, dan satu produk boleh berbeda.
2. Pilih **Jasa Kalibrasi Bawaan**, lalu klik **Ambil dari Pengiriman**. Sesudah itu daftarnya diperbarui setiap malam.

**Cara memakai**

1. Sales diingatkan 60 hari sebelumnya di **Pekerjaan Saya**, satu baris untuk satu pelanggan. Klik **Buat Penawaran Kalibrasi**; semua alatnya yang waktunya berdekatan masuk ke satu draf.
2. Setelah dikerjakan, teknisi mengklik **Isi Hasil Kalibrasi** dari alat atau surat jalannya. Titik ukur terisi dari templat, dan koreksinya dihitung.
3. Manajer Mutu atau Manajer Layanan mengklik **Terbitkan**. Laporannya bernomor dan terkunci, dan jatuh tempo berikutnya bergeser.
4. Dikerjakan laboratorium luar? Klik **Catat Sertifikat**, lalu isi nomor dan berkasnya. Beberapa alat bisa sekaligus.

**Yang perlu diketahui**

- Daftarnya kosong sampai jarak kalibrasi satu kategori diisi. Barang tanpa nomor seri tetap masuk, dan nomornya boleh menyusul.
- Barang yang diretur keluar dari daftar. Penawaran yang batal atau kedaluwarsa membuat alatnya diingatkan lagi.
- Yang mengukur tidak bisa menerbitkan hasilnya sendiri, dan alat standar yang masa berlakunya habis ditolak. Yang pertama bisa diubah di pengaturannya.
- Laporannya menyebut bahwa dokumen itu bukan sertifikat laboratorium terakreditasi, sampai nomor akreditasi perusahaan diisi.
- Staf Penjualan hanya menawari pelanggannya sendiri. Admin dan Manajer Penjualan bisa menawari semuanya.

**Batasan saat ini**

- Tidak ada pesan yang terkirim sendiri ke pelanggan.
- Ketidakpastian pengukuran diketik teknisi, tidak dihitung.
- Baru diuji dengan data contoh, belum dengan hasil ukur sungguhan.

## Layanan lapangan

`clickerp_field_service` — Pekerjaan di lokasi pelanggan, dari jadwal sampai tagihan.

**Letak:** Layanan Lapangan ▸ Tugas · Layanan Lapangan ▸ Rute Hari Ini

**Cara memakai**

1. Buat tugas, atau klik **Buat Tugas Lapangan** di tiket Helpdesk. Teknisi terakhir untuk pelanggan itu sudah terpilih; isi jadwalnya, dan teknisinya mendapat satu aktivitas.
2. Di lokasi: **Mulai Timer**, catat material, dan isi lembar kerja.
3. Minta tanda tangan pelanggan, lalu klik **Tandai Selesai** dan **Buat Pesanan/Faktur**.
4. Untuk tugas dari tiket, agennya membuka tiket itu, mengklik **Kirim Laporan Kerja**, lalu **Tutup Tiket**.

**Kemampuan**

- Lembar kerja bertemplat, dengan isian teks, angka, ya/tidak, pilihan, dan tanggal. Pilihan tinggal diketuk, dan isian yang keliru ditandai sebelum tugasnya diselesaikan
- Laporan kerja PDF, terlampir sendiri di tiket saat tugasnya selesai
- Material dan jam kerja menjadi pesanan
- Tautan navigasi dan rute harian

**Batasan saat ini**

- Rute ditampilkan sebagai daftar, belum di atas peta.
- Lembar kerja terkunci setelah tugasnya selesai. Buka lagi tugasnya bila ada yang perlu diperbaiki; laporannya diperbarui saat diselesaikan lagi.
- Laporan kerja tidak dikirim sendiri. Agen memeriksa draf emailnya, lalu mengirim.

## Janji temu

`clickerp_appointment` — Halaman publik untuk memesan waktu bertemu.

**Letak:** Janji Temu ▸ Janji Temu · Janji Temu ▸ Pemesanan

**Cara memakai**

1. Buat jenis janji temu: jadwal, durasi, dan kapasitasnya.
2. Klik **Publikasikan**, lalu bagikan tautannya.
3. Konfirmasi pesanan yang masuk; acara kalender dibuat otomatis.

**Kemampuan**

- Pengguna atau sumber daya dengan kapasitas
- Janji yang dicatat staf diperiksa seperti halaman tamu. Bila bentrok, janji yang sudah ada dan tiga waktu kosong terdekat ditampilkan, dan janjinya tetap bisa disimpan
- Pertanyaan untuk pemesan dan pengingat email
- Peluang CRM dari pemesanan

**Batasan saat ini**

- Pembayaran di muka, SMS, dan sinkronisasi kalender luar belum tersedia.
