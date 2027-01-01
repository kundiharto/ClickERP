# Keuangan dan Akuntansi

Dari mutasi bank sampai penutupan tahun buku. Semua menu berada di aplikasi **Penagihan** dan hanya tampil sesuai hak akses pengguna; paket peran **Akuntan** mengaktifkannya sekaligus.

[← Kembali ke README](../../README.md) · [Semua dokumen](../README.md) · [Tutorial langkah demi langkah](../../tutorial/README.md)

| Modul | Kegunaan |
|---|---|
| [Laporan keuangan](#laporan-keuangan) | Neraca, Laba Rugi, Neraca Saldo, Buku Besar, Buku Besar Mitra, Umur Piutang, Umur Hutang, dan Ringkasan Eksekutif. |
| [Arus kas dan laporan pajak](#arus-kas-dan-laporan-pajak) | Laporan Arus Kas metode langsung (operasi, investasi, pendanaan) dan Laporan Pajak per kode pajak. |
| [Prakiraan arus kas](#prakiraan-arus-kas) | Perkiraan saldo 13 minggu ke depan, dengan batas aman dan pengingat. |
| [Jadwal pembayaran](#jadwal-pembayaran) | Tagihan mana dibayar kapan, per minggu, dan tagihan rutin yang disiapkan sendiri. |
| [Bukti jurnal dan kwitansi](#bukti-jurnal-dan-kwitansi) | Cetakan jurnal dengan kolom tanda tangan, dan jumlah yang ditulis dengan huruf. |
| [Aset tetap dan penyusutan](#aset-tetap-dan-penyusutan) | Mencatat aset, menghitung penyusutannya, dan menjurnalnya sesuai jadwal. |
| [Anggaran analitik](#anggaran-analitik) | Membandingkan anggaran dengan realisasi per akun analitik. |
| [Penutupan tahun buku](#penutupan-tahun-buku) | Daftar periksa, entri penutup, dan penguncian periode. |
| [Pendapatan dan beban ditangguhkan](#pendapatan-dan-beban-ditangguhkan) | Mengakui pendapatan diterima di muka dan beban dibayar di muka sesuai masa manfaatnya. |
| [Tindak lanjut piutang](#tindak-lanjut-piutang) | Pengingat bertingkat untuk faktur yang lewat jatuh tempo. |
| [Piutang tak tertagih](#piutang-tak-tertagih) | Menghapus sisa faktur yang tidak akan dibayar, dengan persetujuan. |
| [Pinjaman](#pinjaman) | Jadwal angsuran, jurnal otomatis, dan analisis pinjaman. |
| [Impor mutasi bank](#impor-mutasi-bank) | Memasukkan mutasi bank dari berkas dan menandai yang ganda. |
| [Kas kecil](#kas-kecil) | Mencatat pengeluaran tunai beserta bonnya, mengisi ulang laci, dan menghitungnya. |
| [Rekonsiliasi bank](#rekonsiliasi-bank) | Mencocokkan transaksi bank dengan faktur, tagihan, dan pembayaran. |
| [Uang masuk dan pengembalian](#uang-masuk-dan-pengembalian) | Mencari pemilik uang masuk yang belum dikenal, dengan penanggung jawab, tenggat, dan jejaknya. |
| [Portal pengembalian dana](#portal-pengembalian-dana) | Pengajuan, persetujuan, sampai pembayaran dan pencocokannya dengan mutasi bank. |
| [Biaya impor ke nilai stok](#biaya-impor-ke-nilai-stok) | Membagi ongkos kirim, bea masuk, dan biaya lokal ke nilai barang yang diterima. |
| [Pembayaran batch](#pembayaran-batch) | Mengelompokkan pembayaran dan membuat berkas untuk bank. |
| [Kendali Keuangan](#kendali-keuangan) | Persetujuan pembayaran keluar, jurnal manual, dan nota kredit, serta jejak audit, dalam satu halaman. |
| [Pencocokan tagihan vendor](#pencocokan-tagihan-vendor) | Membandingkan tagihan dengan order dan barang yang diterima, lalu menandai atau menahan pembayarannya. |
| [Kurs otomatis](#kurs-otomatis) | Mengisi tabel kurs setiap hari dari sumber resmi dan memberi tahu bila gagal. |
| [Digitalisasi faktur](#digitalisasi-faktur) | Membaca tagihan vendor dari PDF atau gambar menjadi draf tagihan. |
| [Baca struk pengeluaran](#baca-struk-pengeluaran) | Membaca foto struk karyawan menjadi draf pengeluaran. |

## Laporan keuangan

`clickerp_account_reports` — Neraca, Laba Rugi, Neraca Saldo, Buku Besar, Buku Besar Mitra, Umur Piutang, Umur Hutang, dan Ringkasan Eksekutif.

**Letak:** Penagihan ▸ Laporan

**Cara memakai**

1. Buka laporan yang dibutuhkan dari menu Laporan.
2. Atur periode dan, bila perlu, periode pembanding.
3. Klik angka untuk menelusuri jurnal pembentuknya, atau ekspor ke XLSX.

**Kemampuan**

- Perbandingan antarperiode
- Penelusuran dari angka laporan ke jurnal
- Ekspor XLSX

**Batasan saat ini**

- Ringkasan Eksekutif belum memuat ROI, DSO, DPO, dan prakiraan kas.

## Arus kas dan laporan pajak

`clickerp_account_reports_extra` — Laporan Arus Kas metode langsung (operasi, investasi, pendanaan) dan Laporan Pajak per kode pajak.

**Letak:** Penagihan ▸ Laporan ▸ Laporan Statement ▸ Laporan Arus Kas · Penagihan ▸ Laporan ▸ Laporan Statement ▸ Laporan Pajak

**Cara memakai**

1. Pilih laporan dan periodenya.
2. Telusuri kelompok yang nilainya perlu diperiksa.

**Kemampuan**

- Pengelompokan arus kas otomatis
- Rekap pajak per kode

**Batasan saat ini**

- Pelunasan lewat akun transit diklasifikasikan sebagai Operasi.
- Untuk PPN dan PPh Indonesia, pakai [Pajak Indonesia](../pajak-indonesia.md).

## Prakiraan arus kas

`clickerp_cash_forecast` — Cukupkah uangnya beberapa minggu ke depan, tanpa menyusun Excel.

**Letak:** Penagihan ▸ Laporan ▸ Manajemen ▸ Prakiraan Arus Kas · Penagihan ▸ Akuntansi ▸ Transaksi ▸ Pengeluaran Rutin · Penagihan ▸ Vendor ▸ Jadwal Pembayaran

**Cara memakai**

1. Baca kalimat di atas layar. Ia menyebut apakah saldonya cukup, dan mulai minggu mana kurangnya.
2. Klik angka **Masuk** atau **Keluar** untuk melihat dokumen di baliknya.
3. **Geser** dokumen ke tanggal yang lebih pasti, atau **Keluarkan** yang tidak akan terjadi. Dokumennya sendiri tidak berubah.
4. Isi **Pengeluaran Rutin** sekali saja untuk yang belum ada tagihannya, misalnya sewa kantor atau THR.

**Dari mana angkanya**

| Angka | Asalnya |
|---|---|
| Saldo hari ini | Semua rekening bank dan kas |
| Masuk | Faktur terbuka, digeser menurut kebiasaan bayar tiap pelanggan |
| Keluar | Tagihan terbuka, order pembelian yang belum ditagih, gaji, pesangon yang sudah disetujui, BPJS, PPh 21, PPN, PPh yang dipotong, angsuran pinjaman, dan pengeluaran rutin |
| Hati-hati | Sama, tetapi pelanggan membayar selambat kebiasaan terlambatnya |

Gaji bulan berikutnya diperkirakan dari nilai tengah tiga bulan terakhir, dan hanya jumlah semua orang yang tampil. Uang muka pelanggan atau pemasok mengurangi tagihan orang yang sama.

**Yang bisa diatur** (tombol **Pengaturan**, untuk Manajer Keuangan): batas aman, penerima dan jarak pengingat, jumlah minggu, dan berapa hari keterlambatan yang masih dihitung.

**Batasan**

- Penjualan yang belum terjadi tidak ditebak, jadi minggu-minggu terakhir tampak lebih rendah dari kenyataannya.
- Pesanan pelanggan yang belum difakturkan hanya disebut sebagai catatan.
- THR dan pajak tahunan tidak muncul sendiri. Isi di Pengeluaran Rutin.
- Auditor tidak melihat layar ini, karena isinya rencana dan bukan pembukuan.
- Belum dibandingkan dengan arus kas nyata perusahaan; yang sudah diuji baru data contoh.

## Jadwal pembayaran

`clickerp_cash_forecast` — Tagihan mana dibayar kapan, dan berapa totalnya tiap minggu.

**Letak:** Penagihan ▸ Vendor ▸ Jadwal Pembayaran

**Cara memakai**

1. Tagihan yang belum lunas sudah berkelompok menurut minggunya, lengkap dengan totalnya. Tanggalnya mengikuti jatuh tempo.
2. Klik **Rencana Bayar** bila ingin membayarnya di hari lain. Untuk memindahkan beberapa sekaligus, centang dulu, lalu ubah salah satunya.
3. Buka **Prakiraan Arus Kas** untuk melihat apakah saldonya cukup. Tanggal yang dipindahkan di satu layar langsung berlaku di layar satunya.
4. Pada harinya, centang yang akan dibayar, lalu klik **Bayar**.

Rencana bayar satu tagihan juga bisa diubah di formulirnya. Kosongkan untuk kembali ke jatuh tempo.

**Tagihan rutin yang disiapkan sendiri**

Di **Pengeluaran Rutin**, isi **Dibayar ke**, lalu nyalakan **Siapkan Tagihan**. Draf tagihannya dibuat tujuh hari sebelum tanggalnya, atau sesuai yang Anda isi. Penanggung jawabnya diingatkan di **Pekerjaan Saya** untuk mencocokkan jumlah dan nomornya, lalu mengonfirmasi.

- Draf berikutnya meniru tagihan terakhir yang sudah dikonfirmasi: akun, pajak, dan jumlahnya. Setelah **Jumlah**, **Akun Biaya**, atau **Dibayar ke** diubah, draf berikutnya memakai isi baris itu, tanpa pajak.
- Yang disiapkan hanya sejak sakelarnya dinyalakan, bukan bulan-bulan sebelumnya.
- Bila tagihannya sudah dicatat orang, dengan akun yang sama atau nilai yang berdekatan, tagihan itu ditautkan dan drafnya tidak dibuat lagi. Tautannya tertulis di riwayat tagihan.
- **Buat Sekarang** menyiapkan putaran terdekat tanpa menunggu tanggalnya, juga bila drafnya pernah dihapus.
- Bila satu tagihan gagal disiapkan, penanggung jawabnya mendapat tugas dan yang lain tetap berjalan.
- Tagihan yang memakai pengulangan bawaan bisa dicari dengan saringan **Berulang Sendiri** di daftar tagihan.

**Batasan**

- Rencana bayar tidak menahan siapa pun membayar lebih awal atau terlambat.
- Tagihan yang dibayar bertahap diatur tiap tahapnya di layar ini, bukan di formulirnya.
- Gaji dan hak akhir karyawan tidak tampil di sini. Keduanya dibayar dari dokumennya sendiri.
- Totalnya bisa berbeda dari Prakiraan Arus Kas, karena jadwal ini tidak dikurangi uang muka atau nota kredit pemasok yang belum dicocokkan. Yang dikeluarkan dari prakiraan juga tetap tampil di sini.

## Bukti jurnal dan kwitansi

`clickerp_account_reports` — Cetakan untuk arsip dan pelanggan.

- **Bukti Jurnal:** buka jurnalnya, lalu **Cetak ▸ Bukti Jurnal**. Isinya akun, debit, kredit, jumlah dengan huruf, dan kolom Dibuat, Diperiksa, serta Disetujui. Nama penyetujunya terisi bila jurnalnya disetujui lewat Persetujuan. Bisa dicetak beberapa sekaligus dari daftar.
- **Bukti pembayaran** dari pelanggan punya kolom tanda tangan perusahaan.
- **Jumlah dengan huruf** di faktur, bukti pembayaran, dan order pembelian dinyalakan sekali di **Pengaturan ▸ Penagihan ▸ Tulis Jumlah dengan Huruf**. Bawaannya mati. Bukti pembayaran dan order pembelian dalam mata uang asing tidak memuatnya.

## Aset tetap dan penyusutan

`clickerp_account_asset` — Mencatat aset, menghitung penyusutannya, dan menjurnalnya sesuai jadwal.

**Letak:** Penagihan ▸ Akuntansi ▸ Aset · Penagihan ▸ Konfigurasi ▸ Akuntansi ▸ Model Penyusutan

**Cara memakai**

1. Di **Item Jurnal**, centang baris tagihannya, lalu pilih **Tindakan ▸ Buat Aset**. Modelnya terpilih dari akunnya.
2. Klik **Hitung Penyusutan** untuk melihat papan penyusutan.
3. Klik **Konfirmasi**; entri diposting sesuai jadwal.
4. Saat aset dilepas, klik **Jual / Lepas**.

**Kemampuan**

- Tiga belas **Model Penyusutan** bawaan untuk bagan akun Indonesia, lengkap dengan akunnya. Yang sudah diubah atau dihapus tidak dikembalikan
- Garis lurus, saldo menurun, dan menurun lalu garis lurus
- Jeda, lanjutkan, dan ubah penyusutan
- Posting otomatis entri yang jatuh tempo

**Batasan saat ini**

- Masa manfaat di model bawaan adalah usulan umum. Pastikan ke konsultan pajak sebelum dipakai.
- Tanah, software, dan alat berat besar tidak dibuatkan model.

## Anggaran analitik

`clickerp_account_budget` — Membandingkan anggaran dengan realisasi per akun analitik.

**Letak:** Penagihan ▸ Akuntansi ▸ Anggaran Analitik · Penagihan ▸ Laporan ▸ Manajemen ▸ Laporan Anggaran

**Cara memakai**

1. Buat anggaran dan isi barisnya, atau klik **Hasilkan** untuk membuat periode sekaligus.
2. Klik **Buka** agar anggaran berlaku.
3. Perlu mengubah angka? Klik **Revisi**; versi lama tetap tersimpan.

**Kemampuan**

- Dianggarkan, tercapai, dan teoritis
- Revisi berversi
- Laporan anggaran

**Batasan saat ini**

- Komitmen hanya dihitung dari pesanan pembelian yang belum ditagih.

## Penutupan tahun buku

`clickerp_account_closing` — Daftar periksa, entri penutup, dan penguncian per tahun atau per bulan.

**Letak:** Penagihan ▸ Tinjauan ▸ Penutupan Buku

**Menutup tahun**

1. Klik **Baru**, lalu **Tinjau** agar sistem memeriksa hal yang sering terlewat.
2. Perbaiki temuan, lalu klik **Periksa Ulang**.
3. Klik **Validasi**. Bila memakai entri penutup, klik **Buat Entri Penutup** lalu posting.
4. Klik **Kunci Tahun Buku**. Pemeriksaannya diulang, dan tahun tidak terkunci selama entri penutup atau entri lain di tahun itu masih draf. Tanpa entri penutup, jendelanya menyebut hal itu dulu dan pilihannya tercatat di riwayat.

**Menutup bulan**

Bawaannya mati. Administrator menyalakan **Tutup Bulan** di **Pengaturan ▸ Penagihan ▸ Tutup Buku**.

1. Akuntan mengklik **Baru**. Bulan berikutnya yang belum terkunci sudah terisi.
2. Klik **Tinjau**. Mutasi bank yang belum dicocokkan, entri draf, dan penyusutan yang belum diposting harus diselesaikan dulu.
3. Administrator Akuntansi mengklik **Kunci Bulan Ini**, membaca ringkasannya, lalu mengklik **Kunci**.

**Aturannya**

- Tanggal kuncinya satu untuk perusahaan. Mengunci satu bulan ikut mengunci semua tanggal sebelumnya, jadi sisa bulan lama ikut diperiksa.
- Dokumen di periode terkunci tidak dapat diubah. Dokumen susulan dicatat ke bulan yang masih terbuka.
- Akuntan menyiapkan. Yang mengunci dan membuka hanya Administrator Akuntansi, hak yang dimiliki peran Manajer Keuangan.
- **Buka Kembali** wajib beralasan, dan alasannya tersimpan di riwayat. Yang terbuka hanya periode itu; buka dari yang terbaru dulu.
- **Buku Terkunci Sampai** tampil di layar yang sama.
- Draf tagihan atau faktur yang akan masuk ke bulan lalu diberi peringatan, walau **Tutup Bulan** mati. Tombol **Catat di** bulan berjalan hanya memindahkan tanggal akuntansinya; tanggal dokumennya tetap.

**Batasan saat ini**

- Bila memakai entri penutup tahunan, posting dulu sebelum bulan terakhir tahun itu dikunci.
- Barang yang sudah diterima tetapi belum ditagih tidak diperiksa di sini. Periksa dari daftar order pembelian.

## Pendapatan dan beban ditangguhkan

`clickerp_account_deferred` — Mengakui pendapatan diterima di muka dan beban dibayar di muka sesuai masa manfaatnya.

**Letak:** Penagihan ▸ Laporan ▸ Manajemen ▸ Pendapatan Diterima di Muka · Penagihan ▸ Laporan ▸ Manajemen ▸ Beban Dibayar di Muka

**Cara memakai**

1. Isi tanggal mulai dan selesai pada baris faktur atau tagihan.
2. Posting dokumennya; entri bulanan dibuat otomatis atau dikelompokkan manual.
3. Pantau sisanya di laporan.

**Kemampuan**

- Tanggal penangguhan per baris
- Entri bulanan otomatis
- Dua laporan pemantauan

## Tindak lanjut piutang

`clickerp_account_followup` — Pengingat bertingkat untuk faktur yang lewat jatuh tempo.

**Letak:** Penagihan ▸ Pelanggan ▸ Tindak Lanjut · Penagihan ▸ Laporan ▸ Laporan Partner ▸ Laporan Tindak Lanjut

**Cara memakai**

1. Atur tingkat pengingatnya.
2. Buka **Tindak Lanjut**. Tiap pelanggan satu baris, lengkap dengan lama terlambat, totalnya, dan pengingat terakhirnya. Yang paling lama ada di atas.
3. Centang pelanggannya, lalu klik **Proses Tindak Lanjut**. Untuk satu pelanggan, klik **Kirim Pengingat** di barisnya.
4. Faktur yang sedang dipersoalkan: buka fakturnya, lalu klik **Tunda Penagihan**.

**Kemampuan**

- Email dan aktivitas per tingkat
- Proses massal
- Tunda satu faktur sampai tanggal tertentu, dengan alasan. Email, WhatsApp, dan saran Insights melewatinya, sedangkan faktur lain milik pelanggan itu tetap ditagih. Lihat semuanya dengan saringan **Penagihan Ditunda** di daftar faktur. Hanya Akuntan yang bisa menundanya.
- **Kirim Pengingat** dihitung sebagai tingkatnya, jadi tingkat yang sama tidak terkirim lagi. Tanggal janji yang sudah diisi tidak berubah.
- Penjadwalan otomatis. Tiap tingkat dikirim sekali. Setelah tingkat terakhir, pelanggannya tetap di daftar **Memerlukan Tindak Lanjut** untuk ditindak orang; isi **Pengingat Berikutnya** bila ingin mengirimnya lagi.
- Beberapa perusahaan. Tiap perusahaan menagih fakturnya sendiri, dengan tingkat, jadwal, dan surat masing-masing. Daftar **Memerlukan Tindak Lanjut** mengikuti perusahaan yang sedang aktif. Faktur cabang ditagih induknya, kecuali pengingatnya dinyalakan di cabang itu.

**Batasan saat ini**

- Pengiriman lewat WhatsApp belum tersedia.

## Piutang tak tertagih

`clickerp_account_followup` — Sisa faktur yang tidak akan dibayar dihapus dari fakturnya, setelah disetujui.

**Letak:** tombol **Hapus Piutang** di faktur yang lewat jatuh tempo · Penagihan ▸ Pelanggan ▸ Piutang Dihapus

1. Sekali saja: pilih akun bebannya di Pengaturan, bagian **Piutang Tak Tertagih**.
2. Klik **Hapus Piutang**, pilih alasannya, unggah buktinya, lalu klik **Minta Persetujuan**.
3. Setelah disetujui, jurnalnya dibuat sendiri dan fakturnya berpita **Piutang Dihapus**.

- Fakturnya tidak dianggap dibayar: tidak ada komisi, dan tidak terhitung uang masuk.
- Ternyata dibayar juga? Klik **Pulihkan**, lalu catat pembayarannya seperti biasa.
- Penyetujunya diatur di kategori persetujuan **Penghapusan Piutang**. Bila kosong, atasan pengajunya yang memutuskan.
- PPN Keluaran tidak dibalik. Pastikan perlakuan pajaknya ke konsultan pajak.
- Pelanggannya tidak lagi terhitung menunggak, jadi beri tahu Penjualan.

## Pinjaman

`clickerp_account_loan` — Jadwal angsuran, jurnal otomatis, dan analisis pinjaman.

**Letak:** Penagihan ▸ Akuntansi ▸ Pinjaman · Penagihan ▸ Laporan ▸ Manajemen ▸ Analisis Pinjaman

**Cara memakai**

1. Isi data pinjaman, atau terapkan preset.
2. Klik **Hitung** untuk membuat jadwal angsuran.
3. Klik **Validasi**. Setelah mutasi banknya diimpor, klik **Cocokkan** untuk pencairan dan tiap angsurannya.
4. Bila lunas lebih awal, klik **Tutup**.

**Kemampuan**

- Anuitas dan pokok tetap
- Pencairan dan angsurannya dicatat satu kali. Rekening yang memakai mutasi menunggu mutasinya, lalu **Cocokkan** membukukan pokok dan bunganya sekaligus; kas dan akun lain dibukukan sendiri.
- Angsuran yang menunggu lebih dari tiga hari diingatkan. Harinya diatur di Pengaturan Akuntansi
- Pinjaman lama ditandai **Sudah Dicatat Sebelumnya**
- Posting angsuran jatuh tempo
- Preset isian

## Impor mutasi bank

`clickerp_bank_import` — Memasukkan mutasi bank dari berkas dan menandai yang ganda.

**Letak:** Penagihan ▸ Akuntansi ▸ Transaksi ▸ Impor Mutasi Bank · Temukan Transaksi Duplikat · Riwayat Impor Mutasi

**Cara memakai**

1. Pilih berkas mutasi dan jurnal banknya.
2. Klik **Uji** untuk melihat hasil bacaannya.
3. Klik **Impor**. Daftarnya menampilkan tanggal, keterangan, dan jumlah tiap baris. Lalu lanjutkan ke [Rekonsiliasi bank](#rekonsiliasi-bank).

**Kemampuan**

- CAMT.053, CSV, XLSX, OFX, dan QIF
- Deteksi transaksi ganda. Dua orang yang mengimpor berkas sama bersamaan pun tidak menggandakan mutasi
- **Data asal tersimpan:** nomor rekening pengirim, referensi bank, tanggal valuta, dan baris aslinya. Kolomnya bisa dimunculkan di daftar hasil impor. Yang tidak ada di berkas dibiarkan kosong, dan data asal tidak bisa diubah setelah diimpor
- **Rekening sendiri tidak dianggap pengirim.** Banyak bank menulis nomor rekening Anda di setiap baris. Isi nomor rekening di jurnal banknya supaya dikenali dengan pasti
- **Riwayat Impor Mutasi** mencatat setiap berkas: siapa yang mengimpor, kapan, berapa baris yang masuk dan dilewati, serta sidik berkasnya. Klik barisnya untuk melihat mutasinya

**Batasan saat ini**

- Sinkronisasi langsung ke bank dan format CODA belum tersedia.
- Mutasi yang diimpor sebelum 28 Desember 2026 tidak punya nomor rekening dan data asal.
- Satu baris CAMT yang menggabungkan beberapa pengirim tidak diisi nama dan rekeningnya; rinciannya ada di baris asli.

## Kas kecil

`clickerp_petty_cash` — Satu layar untuk laci kas, tanpa menulis debit dan kredit.

**Letak:** Penagihan ▸ Akuntansi ▸ Kas Kecil. Tombol **Transaksi** di kartu kas pada Dashboard membuka layar yang sama.

**Cara memakai**

1. **Catat Pengeluaran:** isi untuk apa dan jumlahnya, lalu lampirkan foto bonnya. Jenis biayanya diingat dari keperluan yang sama.
2. **Isi Ulang:** jumlahnya terisi sebesar yang terpakai. Saat penarikannya muncul di mutasi bank, pasangannya ditawarkan di Rekonsiliasi.
3. **Hitung Laci:** isi uang yang ada. Selisihnya diberi penyebab, lalu diputuskan Manajer Keuangan lain.

**Yang bisa diatur** (tombol **Atur Laci**, untuk Manajer Keuangan): isi laci penuh, seberapa sering laci dihitung, selisih yang boleh langsung dibukukan, penyetujunya, dan akun selisihnya.

**Aturannya**

- Saldonya diambil dari akun kas, jadi pembayaran tunai dan entri lain ikut terhitung.
- Tagihan dan faktur yang dibayar dengan jurnal kas langsung mengubah saldonya, tidak menunggu di Pembayaran Dalam Proses. Ini berlaku untuk pembayaran baru. Matikan **Bayar Tunai Langsung Mengurangi Kas** bila perusahaan Anda mencatatnya dengan cara lain.
- Yang menghitung tidak menyetujui selisihnya sendiri, kecuali tidak ada Manajer Keuangan lain. Akun administrator sistem tidak dihitung sebagai manajer lain.
- Selisih tidak bisa disetujui bila saldonya sudah berubah sejak dihitung.

**Batasannya:** satu pengeluaran untuk satu jenis biaya, dan pajaknya tidak dipisahkan. Belanja yang PPN-nya mau dikreditkan dicatat sebagai tagihan pemasok, lalu dibayar dengan jurnal kas.

## Rekonsiliasi bank

`clickerp_bank_reconcile` — Mencocokkan transaksi bank dengan faktur, tagihan, dan pembayaran.

**Letak:** Penagihan ▸ Akuntansi ▸ Transaksi ▸ Rekonsiliasi

**Cara memakai**

1. Pilih transaksi bank di layar pencocokan.
2. Terima pasangan yang disarankan atau pilih sendiri.
3. Periksa tabel di bawah pilihan: berapa yang dilunasi, kursnya, dan selisih kursnya. Lalu klik **Validasi**.
4. Rekonsiliasi otomatis menampilkan pratinjau dulu; tekan sekali lagi untuk membukukan.

Nama pelanggan atau pemasok yang tertulis di keterangan bank mendahulukan tagihannya, dan alasannya tampil di baris saran. Kata umum seperti PT, CV, dan TRF diabaikan. Bila dua nama sama miripnya, keduanya bertanda **Perlu dicek** dan Anda yang memilih.

Yang disarankan hanya piutang, utang, pembayaran, dan saldo terbuka seperti utang gaji. Baris pendapatan atau biaya yang jumlahnya kebetulan sama tidak ditawarkan, tetapi tetap bisa dicari.

**Mata uang asing**

Rekening dolar maupun tagihan dolar yang dibayar dari rekening rupiah dapat dicocokkan. Kursnya dihitung dari uang yang benar-benar keluar atau masuk, dan selisihnya masuk ke akun laba atau rugi selisih kurs perusahaan. Bila kurs itu berbeda jauh dari tabel kurs, pasangannya bertanda **Perlu dicek**. Batasnya 5% dan dapat diubah.

**Satu transfer untuk banyak faktur**

Bila jumlah transfer tidak sama dengan satu faktur mana pun, layar mencari gabungan faktur pelanggan itu yang jumlahnya pas. Potongan yang wajar ikut diperhitungkan:

- PPh 23 atas jasa dan PPh 22 oleh pemungut, dihitung dari DPP fakturnya. Setelah divalidasi, potongannya tercatat di [Bukti Potong dari Pelanggan](../pajak-indonesia.md#pph-yang-dipotong-pelanggan).
- Biaya transfer, bila batasnya sudah diisi.

Mengklik **Pilih** hanya mengisi pilihan. Tidak ada yang dibukukan sebelum **Validasi**. Bila ada beberapa gabungan yang sama kuatnya, layar mengatakannya supaya Anda bertanya ke pelanggan.

**Uang yang melebihi tagihannya**

Pilih fakturnya, lalu klik **Lunasi, sisanya kredit** yang diikuti nama pelanggannya. Kelebihannya tampil di faktur berikutnya, dan bisa dicocokkan dengan mutasi pengembaliannya. Sisa di akun piutang atau utang tanpa nama ditolak.

**Pengaturan** di **Pengaturan ▸ Penagihan ▸ Rekonsiliasi Bank**

- **Batas beda kurs (%)**
- **Biaya Transfer**: jumlah paling besar yang dianggap biaya transfer, dan akunnya. Selama kosong, kekurangan kecil tidak ditebak sebagai biaya transfer.

**Kemampuan**

- Saran pencocokan
- Model rekonsiliasi dan selisih
- Pratinjau sebelum membukukan
- Rekening dan dokumen mata uang asing, dengan selisih kurs
- Transfer gabungan, potongan PPh, dan biaya transfer

**Batasan saat ini**

- Akun selisih dan model rekonsiliasi belum bisa digabung dengan dokumen yang mata uangnya berbeda dari rekeningnya. Catat biayanya sebagai transaksi terpisah.
- Pencarian gabungan mencakup 40 dokumen terbuka per mitra dan paling banyak 8 dokumen per transfer. Di luar itu, pilih sendiri.
- Baru diuji dengan data contoh, belum dengan mutasi rekening dolar sungguhan.

## Uang masuk dan pengembalian

`clickerp_money_control` — Uang masuk yang tidak selesai lewat pencocokan biasa punya penanggung jawab, tenggat, kandidat pemilik, dan jejak yang bisa diperiksa. Pengajuan dari pelanggan ada di [Portal pengembalian dana](#portal-pengembalian-dana).

**Letak:** Penagihan ▸ Uang Masuk & Pengembalian ▸ Ringkasan · Dana Belum Dikenal · Kelebihan Bayar · Jejak Kejadian · Pengaturan

**Persiapan (Manajer Keuangan)**

1. Buka **Pengaturan**. Pilih penanggung jawab, akun titipan, dan akun dana belum teridentifikasi, lalu klik **Simpan Pengaturan**.
2. Selesaikan yang masih bertanda ○ di bagian **Kesiapan**.

**Cara memakai**

1. Uang masuk yang belum cocok muncul setiap pagi di **Dana Belum Dikenal**. Tidak ingin menunggu? Klik **Kumpulkan Sekarang**, atau **Selidiki** di layar Rekonsiliasi.
2. Buka kasusnya dan lihat tabel **Kandidat**. Bila kandidatnya kuat, klik **Cocokkan**.
3. Masih ragu? Klik **Tanyakan ke Penjualan**. Pertanyaannya tampil di Pekerjaan Saya orang itu, dan jawabannya kembali ke kasus.
4. Sudah ada bukti? Klik **Konfirmasi Pemilik**, lalu pilih uangnya menjadi kredit pelanggan, titipan yang harus dikembalikan, atau dicatat pemiliknya saja.

**Tingkat kecocokan**

| Tingkat | Artinya |
|---|---|
| Persis | Nomor dokumen dan jumlahnya sama, dan tidak ada data yang bertentangan |
| Kuat | Dua bukti kuat, misalnya rekening terdaftar dan jumlah sama, untuk satu dokumen saja |
| Mungkin | Satu bukti kuat, atau beberapa dokumen yang sama cocoknya |
| Lemah | Hanya nama atau tanggalnya |
| Tidak Ada | Belum ada dokumen yang cocok |

Data yang bertentangan menurunkan tingkatnya dan selalu ditampilkan, misalnya rekening pengirimnya terdaftar atas nama pelanggan lain. Tingkatnya ditentukan aturan tertulis, bukan AI, dan yang membukukan selalu orang.

**Kemampuan**

- **Bayar ganda dan faktur yang sudah lunas** ditandai, dan tombol **Cocokkan** disembunyikan sampai diperiksa.
- **Kelebihan Bayar** menampilkan uang pelanggan yang belum dipakai beserta tagihan lainnya yang masih terbuka, supaya ditawarkan dulu sebelum dikembalikan.
- **Salah transfer** disimpan sebagai titipan atas nama pemiliknya, tanpa nota kredit dan tanpa pajak. Kasusnya selesai setelah uangnya benar-benar keluar.
- **Pindahkan untuk Tutup Buku** memindahkan uang yang belum dikenal ke liabilitas, supaya tidak tampil sebagai aset negatif. Kasusnya tetap terbuka, dan setelah pemiliknya ketemu jurnalnya bertanggal hari itu.
- **Uang masuk tanpa faktur yang dijadikan pendapatan** wajib diberi alasan di kolom Label. Aturan rekonsiliasi, misalnya bunga bank, tidak ditanya.
- **Jejak Kejadian** mencatat setiap keputusan: siapa, kapan, dan dasarnya. Catatannya tidak bisa diubah dari aplikasi. Klik **Periksa Keutuhan** untuk memastikan tidak ada yang diubah dari database.

**Membaca Ringkasan**

- Buka **Ringkasan** untuk melihat uang masuk, yang belum dikenal, kelebihan bayar, dan pengembalian dana dalam satu layar. Klik angkanya untuk membuka daftar yang dihitung.
- Saring menurut periode, perusahaan, rekening, pelanggan, mata uang, petugas, jenis, atau status. Saringan yang hanya punya satu pilihan tidak ditampilkan.
- Mata uang yang berbeda tidak pernah dijumlahkan.
- **Penyebab pengembalian** menunjukkan jenis yang paling sering diajukan dan lamanya sampai dibayar.
- **Pola yang perlu ditanyakan** tampil untuk Manajer Keuangan dan Direktur: satu rekening untuk beberapa pelanggan, rekening milik karyawan, pengembalian berulang, dan nominal tepat di bawah batas persetujuan. Pola bukan bukti kesalahan.

**Yang bisa dilihat siapa**

- Akuntan mengerjakan kasusnya, Direktur membaca, dan Manajer Keuangan mengatur.
- Orang yang ditanya hanya melihat kasus itu: tanggal, jumlah, dan keterangan bank. Nomor rekening tidak ditampilkan.

**Batasan saat ini**

- Jejaknya mendeteksi perubahan, bukan membuatnya mustahil: pemilik database tetap bisa mengubah isinya. Isi **Kirim hash harian ke** dengan alamat di luar sistem supaya perubahan seperti itu ketahuan.
- Rekening pengirim hanya ada pada mutasi yang diimpor sejak 28 Desember 2026, dan hanya bila banknya menuliskannya di berkas.
- Uang masuk ke kas tidak ikut, hanya rekening bank.

## Portal pengembalian dana

`clickerp_money_control` — Pelanggan mengajukan pengembalian dana sendiri: kelebihan bayar, bayar dua kali, pesanan batal, uang muka, deposit, atau salah transfer. Keuangan menerima pengajuan yang identitasnya sudah diverifikasi dan uangnya sudah ditelusuri.

Portalnya tertutup sejak awal, dan hanya pelanggan yang diundang yang bisa masuk. Pilih **Uji coba** dulu, lalu **Dibuka** setelah satu pengembalian berhasil dari awal sampai akhir.

**Letak:** Penagihan ▸ Uang Masuk & Pengembalian ▸ Pengajuan Pengembalian · Kontak Portal · Di Luar Pengajuan · Aturan Persetujuan · Jenis Pengembalian · Pengaturan

**Persiapan**

1. Pengelola server mengisi `MONEY_ENCRYPTION_KEY` di `.env` mengikuti contoh di `.env.example`, lalu menjalankan `docker-compose up -d web`; menyalakan ulang server saja tidak cukup. Simpan salinan kuncinya di tempat lain: tanpa kunci itu, nomor rekening dan berkas yang tersimpan tidak bisa dibaca lagi. Bila servernya berada di belakang proxy, nyalakan juga `proxy_mode`.
2. Administrator memasang server email keluar dan mengisi email perusahaan.
3. Manajer Keuangan membuka **Pengaturan**, memilih **Uji coba** di Portal Pengembalian, lalu mengeklik **Simpan Pengaturan**. Bila ada yang kurang, layarnya menyebutkan apa.
4. Manajer Keuangan membuka **Aturan Persetujuan** dan mengeklik **Isi Penyetuju** di setiap baris. Baris merah belum punya penyetuju, jadi pengajuannya belum bisa disetujui.
5. Administrator memberi kelompok **Pemeriksa Rekening** dan **Pelaksana Bayar** kepada orang yang ditunjuk, di Pengaturan ▸ Pengguna. Pelaksana Bayar sebaiknya bukan penyetuju.
6. Akuntan membuka **Kontak Portal**, mengeklik **Undang Pelanggan**, dan memilih orangnya. Orang itu mendapat akun portal lewat email.

**Yang dilakukan pelanggan**

1. Masuk ke portal, buka **Pengembalian Dana**, lalu klik **Ajukan Pengembalian**.
2. Pilih uangnya. Jenis, nominal, dan rekening asalnya terisi; ia cukup menulis alasan. Untuk salah transfer, pilih **Transfer saya tidak ada di daftar**; nomor pesanan tidak ditanyakan.
3. Unggah berkas bila diminta, klik **Kirim Kode**, lalu masukkan kode dari emailnya.

**Yang dilakukan Keuangan**

1. Buka pengajuannya dari Pekerjaan Saya. Panduan di atasnya menyebut langkah berikutnya.
2. Salah transfer? Klik **Hubungkan Uangnya** dan bandingkan dengan bukti transfernya, lalu lanjutkan di kasusnya lewat **Konfirmasi Pemilik**.
3. Ada berkas? Klik **Buka**, lalu **Terima** atau **Tolak**. Ada yang kurang? Klik **Minta Dilengkapi**.
4. Sudah beres? Kurangi **Akan Dikembalikan** bila hanya sebagian, lalu klik **Minta Persetujuan**.
5. Tidak bisa diproses? Klik **Tolak**. Alasan internal dan pesan untuk pelanggan ditulis terpisah.

**Pelanggan tidak memakai portal?** Klik **Buatkan untuk Pelanggan** di daftar pengajuan. Rekan lain menghubungi pelanggannya, lalu mengeklik **Pastikan Pelanggannya**.

**Persetujuan**

- **Aturan dibaca dari atas.** Baris pertama yang cocok menentukan penyetujunya, dan baris bertanda **Tambahan** menambah penyetuju. Tidak ada baris yang cocok berarti uangnya tidak bisa dikembalikan. Isi awalnya: sampai Rp5 juta, sampai Rp50 juta, di atasnya, dan tambahan untuk risiko tinggi. Semuanya bisa diubah.
- **Penyetuju memutuskan dari satu layar:** uang yang diterima di bank, sisanya, rekening tujuan, risiko beserta sebabnya, dan siapa yang menyiapkannya.
- **Yang menyiapkan tidak bisa menyetujui, dan yang menyetujui tidak bisa membayar.** Itu berlaku untuk yang meminta persetujuan, yang membuatkan pengajuan, dan pemeriksa rekeningnya, juga bila ia administrator. Pelaksana bayar harus orang lain lagi. Setujui paksa tidak tersedia. Bila orangnya terbatas, nyalakan **Pemeriksa rekening boleh menyetujui** di Pengaturan.
- **Uangnya dipesan saat persetujuan diminta.** Faktur dan nota kreditnya dihitung sebagai uang yang sama, jadi tidak bisa dijanjikan dua kali.
- **Isinya terkunci untuk Keuangan.** Mengubah nominal, walaupun turun, berarti persetujuannya diminta lagi. Klik **Tarik Kembali** untuk mengubahnya.
- **Penyetuju boleh mengurangi nominalnya** di permintaannya, lalu klik **Setujui dengan Perubahan**. Sisanya tetap uang pelanggan dan bisa diajukan lagi. Rekening tujuannya tidak bisa ia ubah.
- **Penyetuju menolak?** Pengajuannya kembali ke Keuangan, bukan langsung ke pelanggan.
- **Penyetuju terlambat** diingatkan setelah dua hari, lalu permintaannya diteruskan ke atasannya setelah empat hari.

**Pembayaran**

1. Pelaksana Bayar membuka pengajuan yang **Disetujui**, lalu klik **Bayar**. Nomor rekening, nominal, dan berita transfernya tampil. Sejak saat itu orang lain tidak bisa membayarnya.
2. Transfer di bank dengan berita transfer itu, lalu isi nomor referensi, unggah buktinya, dan klik **Konfirmasi Pembayaran**. Jurnalnya dibuat dan sumbernya langsung lunas.
3. Impor mutasi bank dan cocokkan di **Rekonsiliasi**. Pengajuannya selesai sendiri.

- **Banyak pembayaran sekaligus?** Klik **Bayar lewat Berkas Bank**, masukkan pembayarannya ke [Pembayaran Batch](#pembayaran-batch), lalu klik **Konfirmasi Pengembalian** di batch itu. Satu bukti berlaku untuk semuanya.
- **Ditolak bank?** Klik **Pembayaran Gagal** dan tulis sebabnya. Setelah dibukukan, hanya Manajer Keuangan yang bisa melakukannya, dan hanya selama uangnya belum terlihat keluar di mutasi bank.
- **Selisih** berarti nominal atau rekening di mutasi bank berbeda dari yang disetujui. Pengajuannya tidak selesai sampai bedanya beres.
- **Cetak Paket Bukti** merangkum pengajuan, persetujuan, pembayaran, dan jejaknya dalam satu PDF, tanpa identitas dan nomor rekening lengkap.
- **Salah transfer dari orang yang bukan pelanggan** tidak ditransfer balik. Di kasusnya, Manajer Keuangan klik **Kembalikan lewat Bank** setelah ada permintaan resmi dari bank pengirim.

**Pengembalian di luar pengajuan** dicatat di menu **Di Luar Pengajuan**, termasuk lewat gateway. Di Pengaturan, Manajer Keuangan bisa membiarkannya atau menolaknya. Uang yang sudah keluar menurut mutasi bank tetap bisa dibukukan, supaya pembukuannya benar.

**Tenggat pengembalian** dihitung sejak pengajuannya masuk, bawaannya 14 hari. Bila lewat, penanggung jawabnya diingatkan sekali, lalu atasannya bila setengah tenggat lagi berlalu. Ubah lamanya di Pengaturan, atau isi 0 untuk mematikannya. Perubahannya berlaku untuk pengajuan berikutnya.

**Berkas yang diminta mengikuti risikonya**

| Risiko | Contohnya | Yang diminta |
|---|---|---|
| Rendah | Kembali ke rekening asal, nominalnya di bawah batas | Kode verifikasi saja |
| Sedang | Rekening lain atas nama yang sama, atau nominalnya di atas batas | Ditambah bukti pemilik rekening |
| Tinggi | Salah transfer, rekening atas nama orang lain, atau alamat emailnya baru diganti | Ditambah KTP, SIM, atau NPWP, dan diperiksa petugas |

**Pengamanan**

- **Kode verifikasi** hanya dikirim ke alamat yang dicatat saat pelanggan diundang, berlaku sekali, dan terikat pada nominal serta rekening tujuannya. Kodenya tidak disimpan.
- **Pelanggan mengganti email?** Alamat lama diberi tahu, dan alamat baru baru bisa dibenarkan setelah masa tunggu, oleh orang yang berbeda dari yang menggantinya.
- **Nomor rekening dan berkas** bersandi di server. Setiap pembukaannya tercatat di Jejak Kejadian, dan isi berkasnya dihapus setelah masa simpannya lewat. Bukti bayar tetap disimpan sebagai bagian dari pembukuan.
- **Uang yang sama tidak bisa diajukan dua kali** selama pengajuan pertamanya berjalan.
- **Bisa Dikembalikan** adalah yang terkecil antara sisa di pembukuan dan uang yang terbukti masuk ke bank. Pernyataan dan bukti transfer dari pelanggan tidak menaikkan angkanya.
- **Asisten AI** tidak bisa membaca pengajuan, kontak portal, dan berkasnya.

**Yang bisa dilihat siapa**

- Pelanggan melihat pengajuannya sendiri. Rekannya di perusahaan yang sama hanya melihatnya bila ditandai **Kontak Keuangan** di Kontak Portal.
- Pelanggan tidak melihat nama petugas, tingkat risiko, atau catatan internal.
- Akuntan memeriksa, Direktur membaca tanpa membuka berkas atau nomor rekening lengkap, dan Manajer Keuangan mengatur.

**Batasan saat ini**

- Uangnya tetap ditransfer orang di bank. Pembayaran otomatis lewat API bank dan pengembalian lewat gateway dari pengajuan belum ada.
- Pesanan batal belum punya tombol langsung ke pengajuan; buatkan lewat **Buatkan untuk Pelanggan** setelah nota kreditnya terbit.
- Bukti yang sama dikenali dari isi berkasnya. Foto ulang atas bukti yang sama tidak dikenali, karena itu nomor referensinya juga diperiksa.
- Kode verifikasi baru lewat email, belum WhatsApp.
- Pengajuan yang masuk sebelum tenggatnya tersedia tidak punya tenggat, jadi tidak ikut terhitung lewat tenggat.
- Pembayaran yang belum cocok dengan mutasi bank belum bisa diajukan, termasuk pembayaran lewat gateway.
- Barang yang sudah dikirim tanpa retur belum diperingatkan di pengajuannya.
- Satu pengajuan untuk satu uang. Dua kelebihan bayar berarti dua pengajuan.
- Berkas dari pelanggan belum dipindai antivirus. PDF berisi skrip atau lampiran ditolak, dan foto ditulis ulang.
- Masa simpan KTP bawaannya 90 hari. Pastikan ke penasihat hukum Anda sebelum portalnya dipakai sungguhan.

## Biaya impor ke nilai stok

`clickerp_landed_cost` — Membagi ongkos kirim, bea masuk, dan biaya lokal ke nilai barang yang diterima, supaya laba per barang tidak tampak terlalu besar.

**Letak:** Penagihan ▸ Vendor ▸ Biaya Impor · Pembelian ▸ Order ▸ Biaya Impor · Pembelian ▸ Order ▸ Penerimaan Perlu Biaya Impor

**Yang perlu disiapkan**

1. Bagian keuangan menyetujui metode penilaian stoknya. Fitur ini berlaku untuk barang berharga rata-rata atau FIFO.
2. Administrator mencentang **Izinkan dibukukan ke nilai stok** di **Pengaturan ▸ Inventaris ▸ Penilaian**, lalu mengisi **Tandai penerimaan impor sejak**. Bawaannya mati, dan selama mati tidak ada nilai stok yang berubah.

**Cara memakai**

1. Buka penerimaan dari pemasok luar negeri yang sudah divalidasi, lalu klik **Biaya Impor**. Baris awalnya diambil dari Analisis Biaya yang sudah disetujui dan masih berupa perkiraan.
2. Setelah tagihan ekspedisi atau bea masuknya diposting, pilih tagihan itu di kolom **Tagihan / Jurnal**. Jumlah dan akunnya terisi sendiri.
3. Akuntan memeriksa **Pratinjau**: tambahan per barang, nilai baru per unit, dan jurnalnya. Lalu klik **Bukukan ke Stok**.
4. Bila keliru, klik **Batalkan Pembagian**. Nilai stok dan jurnalnya dikembalikan, dan tagihannya bisa dibagi lagi.

**Aturannya**

- Angka perkiraan tidak bisa dibukukan. Setiap baris harus menunjuk tagihan atau entri jurnal yang sudah diposting.
- Satu baris tagihan hanya bisa dibagi sekali, dan tagihan yang sudah dibagi tidak bisa dikembalikan ke draf.
- Untuk barang yang sudah terjual, bagian biayanya masuk ke harga pokok penjualan.
- PPN impor dan PPh 22 tidak ikut, karena dapat dikreditkan.
- Staf Pembelian boleh menyiapkan isiannya. Yang membukukan dan membatalkan hanya Akuntan.

**Batasan saat ini**

- Barang yang nilainya memakai harga standar tidak ikut dibagi.
- Harga pokok barang yang sudah terjual dikoreksi pada tanggal pembukuannya, bukan pada bulan barang itu terjual.
- Baru diuji dengan data contoh. Minta bagian keuangan memeriksa jurnal pertamanya.

## Pembayaran batch

`clickerp_payment_batch` — Mengelompokkan pembayaran dan membuat berkas untuk bank.

**Letak:** Penagihan ▸ Pelanggan ▸ Pembayaran Batch · Penagihan ▸ Vendor ▸ Pembayaran Batch

**Cara memakai**

1. Kelompokkan pembayaran masuk atau keluar dalam satu batch.
2. Klik **Validasi** untuk membuat berkas ekspor.
3. Unggah berkasnya ke internet banking.

**Kemampuan**

- ISO 20022 dan CSV
- Cetak daftar pembayaran
- Rekonsiliasi sekaligus

**Rekening penerima**

- Berkas bank ditolak selama ada penerima tanpa rekening, untuk format apa pun, dan namanya disebutkan.
- Rekening yang baru diisi di kontak langsung dipakai saat **Validasi**. Bila penerimanya punya lebih dari satu rekening, pilih sendiri di pembayarannya.
- **Batch keluar yang perlu persetujuan** tidak bisa divalidasi sebelum disetujui, dengan atau tanpa berkas bank. Batch masuk tidak dijaga.
- Bila batch perlu persetujuan, rekeningnya diperiksa saat diajukan, supaya penyetuju melihat rekening yang akan dibayar.

**Supaya tidak terkirim dua kali**

- **Satu batch satu mata uang.** Pembayaran yang mata uangnya berbeda disebutkan namanya, dan total batch memakai mata uang pembayarannya.
- **Kembali ke Draf** untuk batch keluar hanya bagi Administrator Akuntansi (peran Manajer Keuangan). Alasannya wajib diisi, dan pernyataan bahwa bank belum memproses berkasnya wajib dicentang. Batch masuk tetap sekali klik.
- **Berkas berikutnya bernomor versi,** misalnya `…-v2.xml`, dan nomor pesannya ikut berubah. **Buat Ulang File Ekspor** dengan isi yang sama memakai nama dan nomor yang sama. Bila rekening atau jumlahnya sudah berubah, tombol itu menolak.
- **Pembayaran di batch keluar yang sudah dikirim** hanya bisa dibatalkan atau dikembalikan ke draf oleh Administrator Akuntansi, dan batch yang pernah dikirim tidak bisa dihapus.
- Setiap berkas dan setiap pengembalian ke draf tercatat di riwayat batch: siapa, kapan, dan alasannya.

**Batasan saat ini**

- Sistem tidak tahu apa yang sudah diproses bank. Pernyataan bahwa berkasnya belum diproses tetap harus diperiksa orang.
- Batch valuta asing yang dibayar dari rekening rupiah belum bisa dicocokkan dengan mutasinya.
- Templat khusus per bank (BCA, Mandiri, BNI, BRI) belum tersedia.

## Kendali Keuangan

`clickerp_finance_control` — Uang keluar dan pembukuan yang bernilai besar baru berlaku setelah disetujui orang lain.

**Letak:** Penagihan ▸ Konfigurasi ▸ Kendali Keuangan

**Yang perlu disiapkan (Administrator)**

1. Klik **Atur Penyetuju**, lalu tambahkan minimal dua orang supaya tetap jalan saat salah satunya berhalangan.
2. Klik **Nyalakan yang Disarankan**, atau nyalakan satu per satu. Bawaannya mati.
3. Ubah batasnya sesuai kebiasaan perusahaan. `0` berarti semua nilai perlu disetujui.

| Pilihan | Yang ditahan | Batas yang disarankan |
|---|---|---|
| **Pembayaran satuan** | Pembayaran keluar, dari tagihan maupun dibuat langsung | Rp 10 juta |
| **Gabungkan ke penerima sama** | Beberapa pembayaran kecil ke penerima yang sama dalam sekian hari dinilai sebagai satu | 1 hari |
| **Pembayaran batch** | Batch keluar sebelum dikirim ke bank | Semua |
| **Jurnal manual** | Jurnal yang diketik, disalin, atau diimpor orang | Rp 10 juta |
| **Nota kredit pelanggan** | Nota kredit sebelum dikonfirmasi | Rp 5 juta |
| **Riwayat tidak bisa dihapus** | Jurnal yang pernah diposting hanya bisa dibatalkan, dan catatan perubahannya tidak bisa dihilangkan | Menyala sebelum data sebenarnya dipakai |

**Membayar tagihan yang mencapai batas**

1. Bayar tagihannya seperti biasa. Pembayarannya tersimpan sebagai draf dan permintaannya terkirim sendiri.
2. Penyetuju melihat dibayar dari mana, penerima, rekening tujuan, dan tagihannya, lalu memutuskan.
3. Setelah disetujui, pembayar diingatkan di **Pekerjaan Saya**. Lakukan transfernya, lalu klik **Konfirmasi**. Tagihannya lunas saat itu juga.

Membayar beberapa tagihan sekaligus dari bank yang sama menghasilkan satu batch dengan satu persetujuan, bila **Pembayaran batch** juga menyala.

**Aturannya**

- Pemohon tidak bisa menyetujui permintaannya sendiri, juga lewat persetujuan paksa.
- Persetujuan pembayaran gugur bila nilainya naik, atau penerima, rekening tujuan, atau tagihannya berganti. Untuk jurnal, perubahan nilai, akun, mitra, atau jadwal pengulangannya menggugurkannya.
- Penyetuju boleh menurunkan nominal satu pembayaran, sehingga tagihannya terbayar sebagian, atau menunda pembayaran tertentu dari batch. Yang ditunda kembali menunggu dan diajukan lagi saat akan dibayar. Penerima dan rekeningnya tidak bisa ia ubah. [Selengkapnya](produktivitas.md#setujui-dengan-perubahan).
- Nomor rekening ikut dicocokkan. Bila nomor di kontak penerima diganti sesudah disetujui, pembayaran dan berkas banknya ditolak.
- Pembayaran yang sudah tercatat keluar terkunci nilai, penerima, dan rekeningnya. Kembalikan ke draf dulu bila ada yang salah.
- Jurnal pembayaran harus sama dengan nilai pembayarannya. Bila jurnalnya diubah sendiri, pembayarannya tidak bisa dikonfirmasi.
- Persetujuan satu batch hanya berlaku untuk pembayaran yang ada di dalamnya saat disetujui.
- Sisa faktur yang dihapus lewat selisih pembayaran dihitung seperti nota kredit. Memindahkan akun atau periode sekaligus dihitung seperti jurnal manual.
- Cabang mengikuti pengaturan perusahaan induknya, kecuali punya pengaturan sendiri.
- Tagihan yang pembayarannya masih menunggu tidak bisa dibayar lagi. Bila sisanya berkurang di tengah jalan, pembayarannya ditolak supaya tidak dobel.
- Yang sudah disetujui lewat jalurnya sendiri tidak diminta dua kali, juga saat masuk batch: pengembalian dana, kasbon, gaji yang pay run-nya disetujui, dan biaya yang sudah dibayar kartu perusahaan.
- Jurnal buatan aplikasi, misalnya penyusutan, gaji, pajak, dan persediaan, tidak ditahan. Bila nilainya diubah tangan, jurnal itu ikut diperiksa.
- Salinan jurnal berulang mengikuti persetujuan jurnal pertamanya.
- Setiap perubahan pengaturan tercatat: siapa, kapan, dari berapa menjadi berapa.

**Batasan saat ini**

- Yang dijaga adalah pencatatannya. Transfer yang dilakukan langsung di internet banking baru terlihat saat mutasinya diimpor.
- Transaksi yang dicatat dari mutasi bank tidak ditahan, juga bila mutasinya diketik sendiri. Mutasi yang diketik tidak akan cocok dengan rekening koran, jadi periksa saldonya saat rekonsiliasi.
- Kasir (Point of Sale) belum didukung. Bila modul itu dipasang, nota kredit dari sesi kasir yang mencapai batas akan menahan penutupan sesinya.
- Membalik jurnal lewat tombol **Balik Entri** tidak ditahan; jurnal asal dan pembaliknya tetap terlihat.
- Draf jurnal yang ditulis sebelum modul ini dipasang dianggap buatan aplikasi.
- **Faktur baru setelah dibalik** langsung memposting nota kreditnya. Bila nilainya mencapai batas, pakai **Balik** biasa, lalu ajukan dari nota kreditnya.

## Format Order Pembelian

`clickerp_purchase_print` — Surat order pembelian dan permintaan penawaran dengan format perusahaan.

**Letak:** Pembelian ▸ Konfigurasi ▸ Format Order Pembelian

1. Isi **Syarat Pembelian**, satu per baris, dan syarat penagihannya bila ada.
2. Pilih bahasa surat dan kolom tanda tangan yang dicetak.
3. Klik **Lihat Contoh PDF**.

- Logo, slogan, dan kaki halamannya mengikuti **Format Penawaran**, jadi cukup diatur sekali.
- Bahasanya mengikuti bahasa pemasok: Indonesia atau Inggris. Bisa juga ditetapkan satu bahasa untuk semua.
- Kolom **Disetujui oleh** memakai nama yang menyetujui order itu di aplikasi, atau nama tetap yang Anda isi.
- Permintaan penawaran dicetak tanpa harga dan tanpa syarat. Order yang belum dikonfirmasi bertanda **Rancangan**.
- Kode barang menurut pemasok ikut tercetak bila terisi di data produknya.

## Pencocokan tagihan vendor

`clickerp_purchase_match` — Membandingkan tagihan vendor dengan order pembelian dan barang yang diterima, per baris, supaya perusahaan tidak membayar barang yang belum datang atau harganya berbeda.

**Letak:** Tab **Pencocokan** pada tagihan vendor · kolom dan saringan **Pencocokan** di Penagihan ▸ Vendor ▸ Tagihan · Pengaturan ▸ Purchase ▸ Penagihan

**Status tagihan**

| Status | Artinya |
|---|---|
| **Cocok** | Semua baris sesuai order dan barang yang diterima. |
| **Tidak Cocok** | Ada baris yang jumlah atau harganya berbeda; alasannya tertulis per baris. |
| **Tanpa Order** | Tidak ada baris yang tertaut ke order pembelian, misalnya tagihan listrik. |

**Cara memakai**

1. Buat tagihan dari order seperti biasa. Statusnya terisi sendiri dan ikut berubah saat barang diterima, diretur, atau nota kredit diposting.
2. Bila **Tidak Cocok**, buka tab **Pencocokan**. Tombol order dan **Penerimaan** di atas tagihan membuka dokumen terkait.
3. Koreksi tagihannya, minta nota kredit, atau tunggu barangnya diterima.

**Menahan pembayaran**

1. Di Pengaturan ▸ Purchase ▸ Penagihan, pilih **Menahan pembayaran**. Bawaannya **Hanya menandai**.
2. Klik **Atur Penyetuju**, buka **Pengecualian Pencocokan Tagihan**, dan isi tab **Approver**. Isi orang yang bukan pengaju.
3. Tagihan yang tertahan tetap bisa dibayar bila pengecualiannya disetujui: klik **Minta Pengecualian** di tagihan.

Yang tertahan: tombol Bayar, pembayaran beberapa tagihan sekaligus, pemakaian pembayaran atau uang muka yang sudah ada, serta validasi dan pembuatan berkas Pembayaran Batch. Memotong tagihan dengan nota kredit tetap boleh.

Pengaju tidak bisa menyetujui pengecualiannya sendiri, juga lewat setujui paksa. Pengecualian gugur bila baris tagihan diubah atau persetujuannya dibatalkan. Tagihan di bawah **Nominal Minimum** pada gerbang persetujuannya tidak ditahan (bawaan 0, jadi semua ditahan).

**Barang datang melebihi pesanan**

Saat penerimaan divalidasi, Gudang memilih **Terima Sesuai Pesanan** atau **Terima Semuanya** dengan alasan. Pilihan kedua membuat tugas untuk pembelinya. Toleransinya diatur di **Pengaturan ▸ Pembelian ▸ Penerimaan Melebihi Pesanan**, bawaannya 0 persen. Berlaku juga di aplikasi Barcode. Penerimaan tanpa order dan retur tidak diperiksa.

**Uang muka ke vendor**

1. Catat tagihan uang mukanya dengan akun **Uang Muka**, lalu konfirmasi.
2. Tagihan berikutnya dari vendor yang sama menampilkan kotak kuning berisi uang muka yang belum dipotong. Klik **Potong**.

- Baris potongannya memakai akun, PPN, dan objek PPh yang sama, jadi pajaknya tidak dihitung dua kali.
- Potongan yang diketik sendiri, potongan dari order pembelian, dan nota kredit ikut diperhitungkan. Uang muka yang sama tidak bisa dipotong melebihi sisanya.
- Kotaknya hanya mengingatkan dan tidak menahan konfirmasi, karena uang mukanya bisa untuk pesanan lain.
- Akunnya terisi dari bagan akun Indonesia, dan bisa diganti di Pengaturan ▸ Purchase ▸ Penagihan ▸ **Uang Muka ke Vendor**.
- Uang muka dalam mata uang yang berbeda dari tagihannya hanya disebutkan, dan harus dipotong sendiri.

**Aturan perbandingan**

- **Jumlah:** seluruh tagihan untuk baris order itu, dikurangi nota kredit, tidak boleh melebihi barang diterima setelah retur. Tagihan sebagian tetap cocok. Bila dua tagihan memperebutkan barang yang sama, yang sudah dibayar didahulukan, lalu yang lebih dulu dibuat.
- **Harga:** dibandingkan setelah diskon dan sebelum pajak, dengan satuan dan mata uang yang sudah disamakan. Kurs yang diisi di tagihan didahulukan. Selisih naik maupun turun ditandai.
- **Nota kredit:** boleh mengurangi jumlah atau hanya nilainya; yang dinilai adalah nilai bersih yang ditagih. Nota kredit sendiri tidak pernah ditahan.
- **Jasa:** dibandingkan dengan jumlah order, kecuali jumlah diterimanya dicatat.
- **Produk berkebijakan "jumlah yang dipesan":** mengikuti order dan tidak menunggu barang datang.
- **Uang muka dan baris di luar order** (misalnya ongkir): dianggap tidak cocok.
- **Toleransi** jumlah dan harga diisi dalam persen; bawaan 0.

**Batasan saat ini**

- Pembayaran langsung ke vendor yang tidak ditautkan ke tagihan tidak terdeteksi.
- Mencocokkan mutasi bank dengan tagihan tidak ditahan, karena uangnya sudah keluar.

**Uji manual**

- Tagihan 10 dari order yang baru diterima 8: kotak kuning "Tagihan tidak cocok…", panduan "Periksa dulu sebelum membayar: tagihan tidak cocok", dan baris merah "Lebih 2 … dari yang diterima".
- Setelah memilih **Menahan pembayaran**: panduan "Pembayaran tagihan ini ditahan", dan tombol Bayar menolak dengan nama tagihannya.
- Setelah penyetuju menyetujui: kotak kuning memuat "Pengecualian pembayarannya sudah disetujui." dan tagihan bisa dibayar.

## Kurs otomatis

`clickerp_currency_rate` — Mengisi tabel kurs dari Bank Indonesia atau Bank Sentral Eropa.

**Letak:** Penagihan ▸ Konfigurasi ▸ Kurs Otomatis · Pengaturan ▸ ClickERP ▸ Kurs Otomatis

**Cara memakai**

1. Aktifkan mata uang yang dipakai di **Mata Uang**, misalnya USD.
2. Buka **Kurs Otomatis** dan pastikan **Ambil Otomatis** menyala.
3. Klik **Ambil Sekarang** bila tidak ingin menunggu jadwalnya. Kurs 31 hari terakhir ikut terisi.

Kurs masuk ke tabel yang sama dengan kurs manual. Faktur, tagihan, analisis biaya impor, dan Mesin Harga langsung memakainya.

| Status | Artinya |
|---|---|
| **Berjalan** | Kurs terbaru sudah masuk. |
| **Dicoba Lagi** | Sumber sedang tidak bisa dibaca. Kurs terakhir tetap dipakai. |
| **Perlu Diperiksa** | Gagal lebih dari 24 jam, tidak ada kurs baru lebih dari 10 hari, atau ada kurs yang ditahan. Muncul juga di Rekomendasi. |
| **Mati** | Kurs diisi sendiri. |

**Aturan**

- **Bank Indonesia:** kurs tengah, yaitu rata-rata kurs beli dan kurs jual transaksi. Mata uang yang diterbitkan per 100, seperti yen, dihitung per satuan.
- **Kurs manual tidak ditimpa.** Kurs otomatis yang Anda ubah menjadi milik Anda dan ditandai **Manual**.
- **Lonjakan ditahan.** Kurs yang berbeda lebih dari 20% dari kurs terakhir tidak dipakai sampai Manajer Akuntansi mengklik **Terima Kurs Ditahan**.
- **Berlaku mulai hari berikutnya.** Kurs tanggal 23 dipakai untuk dokumen tanggal 24. Mesin Harga memakainya pada hari yang sama.
- **Tidak berpindah sumber sendiri.** Bila satu sumber lama tidak bisa dibaca, Anda yang memutuskan menggantinya.
- **Bawaan:** menyala untuk perusahaan Rupiah. Tetap mati bila dalam 90 hari terakhir kursnya diisi sendiri.
- **Data yang dikirim:** hanya kode mata uang dan rentang tanggal.

**Batasan saat ini**

- Kurs pajak mingguan dari Kementerian Keuangan belum diambil. Untuk faktur pajak, isi kursnya di dokumen.
- Kurs jual atau kurs beli saja belum bisa dipilih.

**Uji manual**

- Setelah **Ambil Sekarang**: status **Berjalan** dan panduan "Kurs masuk otomatis".
- Ubah satu kurs otomatis di Mata Uang: kolom **Sumber** menjadi **Manual**, dan tetap begitu setelah **Ambil Sekarang**.
- Matikan **Ambil Otomatis**: panduan "Kurs masih diisi sendiri".

## Digitalisasi faktur

`clickerp_invoice_ai` — Membaca tagihan vendor dari PDF atau gambar menjadi draf tagihan.

**Letak:** Tombol **Digitalisasi Dokumen** pada tagihan vendor

**Cara memakai**

1. Lampirkan berkas tagihan.
2. Klik **Digitalisasi Dokumen**.
3. Tinjau hasilnya, terutama isian yang ditandai berkeyakinan rendah, lalu posting.

**Kemampuan**

- Mitra, tanggal, dan baris terisi otomatis
- Posting otomatis bisa diatur per vendor
- PDF berteks tetap terbaca tanpa kunci AI

**Batasan saat ini**

- Dokumen gambar membutuhkan [penyedia AI](../penyedia-ai.md).
- Tanpa AI, hanya bagian kepala tagihan yang dibaca, dan hasilnya selalu perlu ditinjau.

## Baca struk pengeluaran

`clickerp_expense_ai` — Membaca foto struk karyawan menjadi draf pengeluaran.

**Letak:** Pengeluaran ▸ tombol **Unggah**, lalu **Baca Struk**

**Cara memakai**

1. Klik **Unggah** dan pilih satu atau beberapa foto struk. Satu foto menjadi satu draf.
2. Buka drafnya, lalu klik **Baca Struk**. Untuk beberapa draf sekaligus, centang di daftar, lalu klik **Baca Struk**.
3. Cocokkan isian yang disebut di atas formulir dengan struknya, lalu klik **Ajukan**.

**Kemampuan**

- Tanpa AI pun, kategori dan **Dibayar oleh** mengikuti pengeluaran terakhir Anda, dan tanggalnya diambil dari foto. Totalnya diketik sendiri
- Mengisi deskripsi, tanggal, total, mata uang, dan kategori. Vendor diisi hanya bila sudah ada di Kontak
- Isian yang sudah diketik tidak ditimpa; perbedaannya ditulis di atas formulir
- Total yang tidak terbaca, tanggal setelah hari ini, struk lama, dan kurs yang belum ada diberi tahu, bukan ditebak
- Foto dikecilkan dan data lokasinya dibuang sebelum dikirim ke penyedia AI
- Bisa dibuat otomatis saat struk diunggah di **Pengaturan ▸ ClickERP ▸ Baca Struk**. Bawaannya menunggu tombol diklik

**Batasan saat ini**

- Foto membutuhkan [penyedia AI](../penyedia-ai.md) yang mendukung gambar. Struk PDF yang berteks bisa dibaca penyedia mana pun, dan sebagian terbaca tanpa AI.
- Baru diuji dengan jawaban AI tiruan. Ketepatannya pada struk sungguhan belum diukur, jadi hasilnya selalu perlu dicocokkan.
- Foto HEIC dari iPhone belum bisa dibaca. Pakai JPG.
- Foto dari aplikasi pesan biasanya sudah kehilangan tanggalnya.
- Struk yang memuat beberapa kategori tetap menjadi satu pengeluaran. Pakai **Pisahkan** untuk membaginya.

**Uji manual**

- Unggah foto struk, lalu **Baca Struk**: total dan tanggal terisi, dan statusnya tetap Draf.
- Isi total sendiri dulu, lalu **Baca Struk**: angka Anda tetap, dan total di struk ditulis di atas formulir.
- Matikan di Pengaturan: tombol **Baca Struk** hilang.
