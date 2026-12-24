# Riwayat Pembaruan ClickERP

[← Kembali ke README](README.md)

Perubahan yang terasa oleh pengguna, dari yang terbaru. Perbaikan kecil tidak dicatat di sini; rinciannya ada di [riwayat commit](https://github.com/kundiharto/ClickERP/commits/master).

## 24 Desember 2026

**Baru**

- **Pekerjaan Saya.** Daftar kerja yang terisi sendiri: penawaran yang belum dikirim, pembelian yang belum dikonfirmasi, tiket yang belum ditutup, persetujuan, dan lainnya. Barisnya hilang sendiri setelah dokumennya diproses. [Panduan](docs/kelola-kerja/README.md)
- **Proyek & Tugas.** Titipkan pekerjaan ke rekan langsung dari 13 jenis dokumen. Tugasnya selesai sendiri saat dokumennya tuntas. [Panduan](docs/kelola-kerja/README.md#memakainya-sehari-hari)
- **Linimasa proyek dan batas tugas per tahap** untuk proyek besar. Mati sejak awal; nyalakan di Pengaturan ▸ Proyek. [Panduan](docs/kelola-kerja/README.md#untuk-proyek-besar-saja)
- **Insights yang menjelaskan dan menyarankan tindakan.** Rekomendasi kini per dokumen: apa masalahnya, sebabnya, siapa yang memegangnya, dan tombol untuk menindaklanjutinya. Sales, pembelian, dan atasan mendapat saran yang berbeda untuk masalah yang sama. [Panduan](docs/insights/README.md)
- **Aturan rekomendasi buatan sendiri.** Susun syarat tanpa kode, uji pada data nyata, lalu aktifkan. Setiap perubahan menjadi versi yang bisa dikembalikan. [Panduan](docs/insights/README.md#membuat-aturan-sendiri)
- **Kinerja Kerja.** Ketepatan waktu, produktivitas, mutu, dan beban kerja dihitung dari dokumen yang memang sudah dikerjakan, tanpa lembar waktu. Waktu menunggu pelanggan, pemasok, atau persetujuan tidak dibebankan ke pelaksananya. [Panduan](docs/modul/sdm.md#kinerja-kerja) · [Tutorial](https://kundiharto.github.io/ClickERP/aplikasi/kinerja-kerja/)
- **Persetujuan berurutan dan delegasi.** Penyetuju bisa diminta satu per satu, dan yang berhalangan bisa menunjuk rekan. [Panduan](docs/modul/produktivitas.md#persetujuan)
- **Sambungan Aplikasi AI.** Aplikasi AI yang sudah Anda pakai bisa membaca data ClickERP dengan hak akses Anda sendiri. Setiap perubahan hanya berupa usulan yang menunggu persetujuan Anda, dan sambungannya bisa dicabut kapan saja. [Panduan](docs/mcp.md)
- **Kurs Otomatis.** Kurs harian Bank Indonesia masuk sendiri dan langsung dipakai faktur, biaya impor, dan Mesin Harga. Kurs yang Anda isi sendiri tidak ditimpa, dan lonjakan yang janggal ditahan dulu. [Panduan](docs/modul/keuangan.md#kurs-otomatis)
- **Baca Struk Pengeluaran.** Karyawan memfoto struk, lalu tanggal, total, dan kategorinya terisi sebagai draf untuk dicocokkan sebelum diajukan. Perlu penyedia AI yang mendukung gambar; ketepatannya pada struk sungguhan belum diukur. [Panduan](docs/modul/keuangan.md#baca-struk-pengeluaran)
- **Pencocokan Tagihan Vendor.** Tagihan dibandingkan per baris dengan order dan barang yang diterima, supaya barang yang belum datang atau harganya berbeda tidak telanjur dibayar. [Panduan](docs/modul/keuangan.md#pencocokan-tagihan-vendor)

**Lebih baik**

- **Status persetujuan tampil di dokumennya.** Tombol **Minta Persetujuan** tidak lagi tersembunyi di menu Tindakan.
- **Penanggung jawab baru langsung dikabari** di inquiry, pencarian produk, penawaran pemasok, dan konten.
- **Saringan antrean pribadi** di Tanda Tangan, Mutu, dan Janji Temu.
- **Karyawan biasa bisa membuka dan menyelesaikan tugasnya** tanpa hak aplikasi Proyek. Sebelumnya formulirnya gagal dibuka.
- **Modal dan margin tertutup** bagi peran yang tidak berhak, termasuk Staf Penjualan. Ada juga peran baru, Manajer Penjualan. [Izin dan peran](docs/IZIN_DAN_PERAN.md)
- **Studio lewat AI menunggu persetujuan.** Laporan dan otomasi yang dibuat, diubah, atau dijeda dari chat AI baru berlaku setelah Anda setujui. [Panduan](docs/modul/fondasi.md#studio)
- **Panduan formulir selalu mengikuti keadaan terbaru** setelah menekan tombol, menyimpan, atau pindah rekaman. Rekaman yang belum diberi nama kini juga mendapat panduan.
- **DeepSeek bisa membaca gambar** dengan model `deepseek-flash`, termasuk foto tagihan vendor.
- **Karyawan tanpa atasan bisa mengajukan pengeluaran.** Sebelumnya ditolak karena tidak punya hak membaca jurnal.
- **Data perusahaan tidak keluar diam-diam.** Laporan mingguan ke penerbit perangkat lunak inti dimatikan total. Pengayaan lead lewat layanan luar mati secara bawaan.
- **Permintaan dari Inquiry langsung tampil di Pipeline**, tanpa perlu dikonversi dulu.
- **Lebih banyak yang berbahasa Indonesia.** Email pembelian, undangan akun, kode masuk, dan survei, serta label pembayaran, pengeluaran, dan manufaktur. Templat email yang sudah Anda ubah tidak ditimpa.
- **Jam mengikuti waktu setempat** di Planning, Janji Temu, dan jadwal kerja, termasuk untuk karyawan baru.

**Perhatikan saat memperbarui**

- Insights langsung menilai dokumen yang sedang berjalan. Tinjau 22 aturan bawaan yang aktif di Insights ▸ Aturan, dan pastikan atasan tiap karyawan terisi, karena merekalah penyetuju tindakan yang sensitif.
- Kinerja Kerja hanya mengukur dokumen yang bergerak setelah modulnya terpasang. Tinjau target bawaannya sebelum dipakai menilai orang.
- Kurs Otomatis langsung menyala untuk perusahaan Rupiah yang kursnya tidak diisi sendiri dalam 90 hari terakhir. Matikan di Penagihan ▸ Konfigurasi ▸ Kurs Otomatis bila tidak diinginkan.
- Pencocokan tagihan awalnya hanya menandai. Isi penyetujunya dulu sebelum memilih **Menahan pembayaran**.
- Order produksi tidak bisa diselesaikan bila pemeriksaan mutu wajibnya belum diisi.
- Sambungan aplikasi AI tidak dimiliki siapa pun sampai izinnya diberikan, termasuk Administrator.

## 23 Desember 2026

**Baru**

- **Penawaran bermerek perusahaan.** PDF memakai format dan logo perusahaan, dengan identitas dan templat pesan tiap salesperson. Brosur produk bisa ikut dikirim. [Panduan](docs/modul/penjualan-layanan.md#penawaran)
- **Ajukan Diskon.** Harga di bawah batas tertahan sampai disetujui, dan revisinya tercatat.
- **Mesin Harga.** Harga lantai, rekomendasi, dan daftar dihitung otomatis di Inquiry dari biaya, kurs, termin, dan riwayat penjualan. [Panduan](docs/product-intelligence-pricing.md)
- **WhatsApp lewat OmniCRM.** Kirim penawaran dan faktur langsung dari dokumennya, atau sebagai langkah kampanye dengan persetujuan promosi dan batas harian. Belum dicoba dengan nomor WhatsApp nyata. [Panduan](docs/modul/penjualan-layanan.md#whatsapp)
- **Riwayat Penanggung Jawab.** Terlihat siapa yang memegang pelanggan, sejak kapan, dan mengapa berganti. [Panduan](docs/modul/penjualan-layanan.md#riwayat-pj)
- **[Tutorial ClickERP](https://kundiharto.github.io/ClickERP/).** Belajar langkah demi langkah dengan satu perusahaan contoh, lengkap dengan gambar.

**Lebih baik**

- Halaman masuk memakai tampilan ClickERP, dan semua layar khusus bisa digulir sampai bawah.
- Pengaturan tidak lagi menampilkan opsi berbayar; yang ditampilkan adalah fitur ClickERP sendiri.

## 22 Desember 2026

**Baru**

- **Product Intelligence.** Produk diikuti dari permintaan, sourcing, biaya, spesifikasi, konten, sampai analitik, sehingga jelas mana yang layak ditawarkan. [Pengantar](README.md#product-intelligence)
- **Isian Cepat.** Data bisa ditempel, diseret, atau diambil dari preset, dan data dari Lead terbawa sampai penawaran tanpa diketik ulang. [Standar](docs/STANDAR_ZERO_FRICTION.md)
- **Dashboard Utama.** Ringkasan menurut peran, sidebar aplikasi, serta tema terang dan gelap. [Panduan](docs/dashboard.md)

## 21 Desember 2026

**Baru**

- **AI yang menganalisis.** Deteksi anomali yang belajar dari koreksi, prakiraan arus kas dan stok, serta agen yang bekerja dalam batas risiko. [Cara kerja](docs/ai-native.md)
- **Bebas memilih penyedia AI,** dengan kunci milik sendiri. [Daftar penyedia](docs/penyedia-ai.md)
- **Pajak Indonesia.** PPN masa, PPh 21/22/23/4(2), dan bukti potong. [Panduan](docs/pajak-indonesia.md)
- **Barcode** untuk penerimaan, pengiriman, transfer, dan hitung stok. [Panduan](docs/barcode.md)
- **Langkah Anda.** Formulir menunjukkan keadaan dan tombol yang perlu ditekan berikutnya. [Panduan](docs/modul/fondasi.md#panduan-pengguna)

## 20 Desember 2026

**Baru**

- **Keuangan lengkap:** laporan keuangan, rekonsiliasi bank, aset, anggaran, pinjaman, tindak lanjut piutang, dan penutupan tahun. [Panduan](docs/modul/keuangan.md)
- **Manufaktur dan mutu:** Shop Floor, jadwal produksi, jadwal induk, perubahan teknik, dan pemeriksaan mutu. [Panduan](docs/modul/manufaktur-mutu.md)
- **SDM:** penggajian dengan BPJS, PPh 21, dan THR, serta penilaian kinerja. [Panduan](docs/modul/sdm.md)
- **Produktivitas:** dokumen, spreadsheet, tanda tangan elektronik, persetujuan, knowledge, dan planning. [Panduan](docs/modul/produktivitas.md)
- **Layanan dan pemasaran:** helpdesk, layanan lapangan, janji temu, langganan, dan otomasi pemasaran. [Panduan](docs/modul/penjualan-layanan.md)
- **Kontak dan alamat rapi:** wilayah Indonesia sampai kelurahan, serta pencegahan dan penggabungan kontak ganda. [Alamat](docs/address-engine.md) · [Anti-duplikat](docs/partner-dedupe-and-places.md)

## 19 Desember 2026

- **Awal ClickERP:** merek dan tema, Asisten AI dengan persetujuan manusia, Rekomendasi Proaktif, dan Studio untuk membuat laporan serta otomasi tanpa kode.
