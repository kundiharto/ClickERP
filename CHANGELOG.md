# Riwayat Pembaruan ClickERP

[← Kembali ke README](README.md)

Perubahan yang terasa oleh pengguna, dari yang terbaru. Perbaikan kecil tidak dicatat di sini; rinciannya ada di [riwayat commit](https://github.com/kundiharto/ClickERP/commits/master).

## 27 Desember 2026

**Baru**

- **Ringkasan, Insights, dan Laporan Penjualan tampil dengan gaya baru.** Kartunya timbul di atas latar abu, warnanya lebih tegas, dan grafiknya bergerak sekali saat dibuka. Di laptop yang tersendat geraknya dilewati. Formulir dan daftar tidak berubah. [Panduan](docs/dashboard.md)
- **Sembilan grafik di Ringkasan.** Perkiraan pendapatan enam bulan, target tahunan, komposisi, perjalanan Inquiry sampai lunas, peta pengiriman per provinsi, pesanan setahun, jam ramai, alur barang, dan nilai tim. Tiap peran hanya melihat yang menjadi haknya. Perkiraannya mengikuti kecenderungan bulan lalu dan belum memperhitungkan musim. [Panduan](docs/dashboard.md#grafik)
- **Susun Ringkasan sendiri.** Klik **Atur kartu** untuk menyeret atau menyembunyikan kartu. Susunannya hanya untuk Anda dan bisa dikembalikan. [Panduan](docs/dashboard.md#mengatur-kartu)
- **Ganti tema sekali klik.** Tombol terang dan gelap kini ada di bilah atas. [Panduan](docs/modul/fondasi.md#merek-dan-tema)
- **THR disiapkan sekali klik.** Buka **Payroll ▸ Slip Gaji ▸ Siapkan THR**: jumlah tiap orang diusulkan menurut masa kerja dan upahnya, yang belum berhak dan yang sudah punya ditandai, lalu semuanya dibuat sekaligus. Syarat, kelipatan, dan batas bayarnya diatur di **Aturan THR**, dan Anda diingatkan sebelum terlambat. Belum dipakai untuk pembayaran sungguhan. [Panduan](docs/modul/sdm.md#kebijakan-penggajian)
- **PO pelanggan dicocokkan dengan penawaran.** Lampirkan berkasnya atau tempel isinya; barang, jumlah, dan harga yang berbeda langsung tampil sebelum pesanan dikonfirmasi. Perbedaannya direvisi atau diterima dengan alasan, dan hasilnya tersimpan di riwayat penawaran. Belum dicoba dengan PO sungguhan. [Panduan](docs/modul/penjualan-layanan.md#cocokkan-po-pelanggan)
- **Inquiry langsung dari WhatsApp.** Pilih percakapannya, centang pesan yang berisi permintaan, dan kontak beserta daftar barangnya terisi tanpa disalin. Pesan lain tidak tersimpan. Bawaannya mati, dan belum dicoba dengan percakapan sungguhan. [Panduan](docs/modul/penjualan-layanan.md#mengambil-inquiry-dari-whatsapp)
- **Tiket mengenali barang dan garansinya.** Ketik nomor seri, atau pilih dari riwayat pengiriman, lalu pesanan asal dan sisa garansinya terisi. Agen Layanan tidak perlu lagi bertanya ke Penjualan dan Gudang, dan harga tetap tidak terlihat. Baru diuji dengan data contoh. [Panduan](docs/modul/penjualan-layanan.md#barang-dan-garansi)
- **Retur, nota kredit, dan klaim pemasok dalam satu kasus.** Dokumen asalnya ditemukan sendiri, setiap bagian menyiapkan dokumennya dengan satu klik, dan klaim yang belum dijawab pemasok diingatkan di Insights. Baru diuji dengan data contoh. [Panduan](docs/modul/manufaktur-mutu.md#retur-dan-klaim-pemasok)
- **Biaya impor masuk ke nilai stok.** Ongkos kirim, bea masuk, dan biaya lokal dibagi ke barang yang diterima, sehingga laba per barang tidak tampak terlalu besar. Isian awalnya dari Analisis Biaya, dan yang dibukukan hanya angka dari tagihan sungguhan. Pembagian yang keliru bisa dibatalkan. Bawaannya mati sampai bagian keuangan menyetujui dan Administrator menyalakannya. Baru diuji dengan data contoh. [Panduan](docs/modul/keuangan.md#biaya-impor-ke-nilai-stok)
- **Rekonsiliasi bank untuk mata uang asing.** Rekening dolar, dan tagihan dolar yang dibayar dari rekening rupiah, kini bisa dicocokkan. Kurs dan selisih kursnya tampil sebelum Anda mengklik **Validasi**. Belum dicoba dengan mutasi rekening dolar sungguhan. [Panduan](docs/modul/keuangan.md#rekonsiliasi-bank)
- **Satu transfer untuk banyak faktur dikenali sendiri.** Layar menawarkan gabungan faktur yang jumlahnya pas, termasuk bila pelanggan memotong PPh atau biaya transfer. Tinggal diklik lalu diperiksa. [Panduan](docs/modul/keuangan.md#rekonsiliasi-bank)
- **Bukti potong dari pelanggan tidak lagi terlupa.** PPh yang dipotong pelanggan tercatat saat transfernya dicocokkan, lalu ditunggu sampai berkas bukti potongnya diunggah. [Panduan](docs/pajak-indonesia.md#pph-yang-dipotong-pelanggan)
- **Nomor Faktur Pajak dan bukti potong diisi sekaligus.** Unggah daftar dari Coretax, periksa pasangannya, lalu isi semuanya dengan satu klik. Belum dicoba dengan berkas Coretax sungguhan. [Panduan](docs/pajak-indonesia.md#mengisi-nomor-dari-coretax-sekaligus)

**Lebih baik**

- **Gaji sebulan tidak lagi bisa dibuat dua kali tanpa sengaja.** Pay Run Baru menyebut pay run yang sudah ada dan hanya membuat slip untuk yang belum punya. Slip tambahan tetap bisa, dengan alasan. [Panduan](docs/modul/sdm.md#payroll)
- **Kenaikan gaji yang terlambat dicatat tidak lagi terlewat.** Slip yang sudah divalidasi ditandai bila gaji atau penyesuaiannya berubah, dan selisihnya tampil sebelum Anda mengoreksi. Membiarkannya perlu alasan. [Panduan](docs/modul/sdm.md#payroll)
- **Penyesuaian yang dihapus tidak lagi ikut terbayar.** Ia hilang dari slip draf dan tercatat di Jejak Audit. Yang sudah dipakai slip tervalidasi tidak bisa dihapus. [Panduan](docs/modul/sdm.md#payroll)
- **Kotak pesan tidak lagi memakan separuh layar.** Di samping formulir ia terlipat menjadi bilah sempit yang menampilkan jumlah pesan, aktivitas, dan lampiran. Satu klik membukanya, dan pilihan Anda diingat untuk tiap jenis dokumen. Tiket pelanggan tetap langsung terbuka. [Panduan](docs/modul/fondasi.md#merek-dan-tema)
- **Penawaran Cepat menerima produk bervarian.** Variannya dipilih di baris Inquiry, atau terisi sendiri bila disebut dalam permintaan. Satu baris yang belum siap tidak lagi menggagalkan seluruh penawaran, dan pelanggan baru dibuatkan kontaknya. [Panduan](docs/product-intelligence-inti-inquiry.md#3-alur-singkat)
- **Faktur terlambat tidak lagi hilang dari rekap PPN.** Faktur ber-PPN yang tanggalnya jatuh di masa yang sudah ditutup kini ditahan saat dikonfirmasi. Faktur yang sudah dihitung di masa itu tidak bisa dikembalikan ke draf atau dibatalkan. Pesannya menyebut masanya dan apa yang bisa dilakukan. [Panduan](docs/pajak-indonesia.md)
- **Tutup Masa PPN menyebut faktur yang masih bermasalah.** Jumlahnya tampil menurut jenis masalahnya, daftarnya bisa langsung dibuka, dan alasannya diminta bila masanya tetap ditutup. Masa tanpa masalah ditutup seperti biasa. [Panduan](docs/pajak-indonesia.md)
- **Transfer ke pemasok tidak lagi ditawari faktur pelanggan yang jumlahnya sama.** Rekonsiliasi, termasuk yang otomatis, hanya menyarankan piutang, utang, pembayaran, dan saldo terbuka. Bila Anda memakai aturan otomatis, periksa pencocokan lama yang masuk ke akun Penjualan. [Panduan](docs/modul/keuangan.md#rekonsiliasi-bank)
- **Batas persetujuan pembelian tetap berlaku setelah order dikonfirmasi.** Kenaikan yang melewati batas, atau melewati nilai yang sudah disetujui, ditolak saat disimpan. Pesannya langsung membuka **Ajukan Kenaikan**, dan nilainya sudah terisi. Menurunkan nilai dan mengubah catatan tetap bebas. Hanya berlaku bila gerbang persetujuan pembelian dinyalakan. [Panduan](docs/modul/produktivitas.md#persetujuan)
- **Selisih hitungan stok hanya diterapkan manajer.** Di Inventaris Fisik dan laporan stok, Staf Gudang kini cukup mengisi hitungannya, sama seperti di layar Barcode. Bila di tempat Anda staf yang menerapkannya, beri orang itu peran manajer gudang. [Panduan](docs/barcode.md)
- **Status uang muka terlihat di pesanan.** Belum ditagih, menunggu pembayaran, atau diterima, dan statusnya berubah sendiri. Faktur uang muka langsung terisi persennya dan jatuh tempo hari itu juga. Bagian Pembelian diberi tahu bila uangnya belum masuk, dan pemesanannya bisa ditahan lewat pengaturan. [Panduan](docs/modul/penjualan-layanan.md#kendali-penjualan)
- **Hasil tanda tangan mengikuti izin data asalnya.** Perbaikan keamanan. Sebelumnya dokumen yang ditandatangani tanpa memilih folder masuk Kotak Masuk dan terbaca semua akun internal. Kini kontrak karyawan masuk folder SDM dan hanya terbaca petugasnya, dan perjanjian pelanggan hanya terbaca orang yang boleh membuka pesanannya. Hasil lama ikut ditutup saat Anda memperbarui, kecuali yang foldernya dulu dipilih sendiri. Rekan yang selama ini membukanya dari Kotak Masuk mungkin tidak melihatnya lagi. [Panduan](docs/modul/produktivitas.md#tanda-tangan-elektronik)
- **Jejak Audit gaji menampilkan semua perubahan nilai.** Sebelumnya perubahan gaji, PTKP, dan penyesuaian tidak tampil di sana, dan isi slip atau tarif yang diubah manual tidak tercatat sama sekali. Kini semuanya tampil dengan nilai lama, nilai baru, dan orangnya, dan bisa dicari menurut nama karyawan. Isi slip dan tarif baru tercatat sejak pembaruan ini. [Panduan](docs/modul/sdm.md#payroll)
- **Replenish ditinjau dulu sebelum dibuat.** Jadwal induk produksi kini menampilkan produk, jumlah, dan pemasoknya, dan yang tercentang hanya periode terdekat. Hasilnya bernomor, sehingga pasokan yang belum berjalan bisa dibatalkan sekaligus lewat **Riwayat Replenish**. Produk tanpa pemasok tidak lagi ditandai "sudah dibuat" padahal belum dipesan. [Panduan](docs/modul/manufaktur-mutu.md#jadwal-induk-produksi)
- **Pengingat pajak muncul sebelum terlambat.** Kartu Insights untuk Masa PPN dan bukti potong PPh mulai tampil 10 hari sebelum batas lapor dan menjadi mendesak di 3 hari terakhir. Jaraknya bisa diubah di **Pajak Indonesia ▸ Konfigurasi**. Libur nasional belum diperhitungkan. [Panduan](docs/pajak-indonesia.md)
- **Titik kontrol mutu mencakup kategori di bawahnya.** Memilih satu kategori induk sudah cukup, dan formulirnya menyebut berapa produk yang kena. Setelah memperbarui, titik yang memakai kategori induk menahan lebih banyak barang; periksa jumlahnya di **Mutu ▸ Konfigurasi ▸ Titik Kontrol**. [Panduan](docs/modul/manufaktur-mutu.md#mutu)
- **Salah ketik nomor komponen tidak lagi menjadi nomor baru.** Catat Lot di Shop Floor menolak nomor yang tidak ada di stok, yang masih di gudang lain, atau yang sudah terpasang di order lain, lalu menawarkan nomor yang mirip. Manajer Produksi bisa tetap mencatatnya dengan alasan, dan alasannya tertulis di order. Stok lama yang belum bernomor tetap bisa dicatat. Baru diuji dengan data contoh. [Panduan](docs/modul/manufaktur-mutu.md#shop-floor)
- **Catat Lot di Shop Floor memotong tepat sebanyak yang dipasang.** Sebelumnya nomor yang dicatat ditambahkan di samping nomor yang dipesankan, sehingga dua sensor bisa habis untuk satu unit. Kini nomor yang dipasang menggantikannya, mencatat dua kali tidak mengubah jumlah, dan kelebihan ditolak. Nomor yang keliru bisa dilepas selama produksi belum ditutup. Produksi yang sudah ditutup tidak diubah; periksa yang memakai Catat Lot. Baru diuji dengan data contoh. [Panduan](docs/modul/manufaktur-mutu.md#shop-floor)
- **Langganan tidak lagi menagih masa yang tidak dilayani.** Tagih Sekarang yang diklik dua kali tidak menerbitkan faktur periode depan; periode dan jumlahnya ditanyakan dulu. Kontrak yang dilanjutkan setelah jeda mulai ditagih dari hari itu, kecuali Anda memilih menagih masa jedanya. Kontrak yang dijadwalkan berhenti di akhir periode tidak ditagih satu periode lagi, dan perpanjangan tidak menyalin biaya sekali bayar. [Panduan](docs/modul/penjualan-layanan.md#langganan)
- **Laporan Penjualan langsung tampil sejak pertama kali dibuka.** Rekapannya kini disiapkan sistem di belakang layar dan dipakai bersama, jadi laporan yang belum pernah Anda buka pun tidak perlu menunggu. Angkanya dihitung ulang hanya bila ada transaksi, target, atau pengaturan yang berubah, dan jamnya selalu tertulis. Setelah memperbarui, periode lama terisi bertahap; yang belum sempat disiapkan masih menunggu beberapa detik sekali saja. [Panduan](docs/modul/penjualan-layanan.md#laporan-penjualan)
- **Salinan lampiran di Dokumen mengikuti izin data asalnya.** Perbaikan keamanan. Lampiran karyawan, slip gaji, penilaian, tagihan pemasok, dan transaksi lain yang tersalin otomatis ke folder kini hanya terbaca oleh orang yang boleh membuka datanya, termasuk berkas lama saat Anda memperbarui. Folder SDM hanya untuk petugas SDM, Keuangan untuk bagian keuangan dan Direktur, dan Legal untuk Direktur. Folder yang aksesnya sudah Anda atur sendiri tidak diubah. Folder lain bisa dibatasi per peran lewat isian **Hanya untuk Peran**. [Panduan](docs/modul/produktivitas.md#dokumen)
- **Lembur yang melewati pukul 00.00 dihitung utuh.** Sebelumnya hadir 08.00–01.00 dengan lembur disetujui 22.00–01.00 hanya terhitung 2 jam, bukan 3. Jam sesudah tengah malam juga terbaca sebagai absen masuk keesokan harinya, sehingga yang terlambat atau tidak hadir pada hari itu tidak tercatat. Slip yang masih draf ikut betul setelah Anda mengklik **Hitung**. Slip yang sudah divalidasi tidak diubah; periksa yang memuat lembur lewat tengah malam. [Panduan](docs/modul/sdm.md#kebijakan-penggajian)

## 26 Desember 2026

**Baru**

- **Konfirmasi Order sebelum pesanan dikonfirmasi.** Sales mengklik **Minta Penagihan**, Keuangan mencocokkan datanya, lalu mengirimnya ke pelanggan lewat WhatsApp, email, atau keduanya. Pesannya tersusun sendiri dari pesanan, dan tombol **Konfirmasi** baru tampil setelah pelanggan setuju atau menandatangani di portal. Bawaannya mati; belum dicoba dengan nomor WhatsApp dan server email sungguhan. [Panduan](docs/modul/penjualan-layanan.md#konfirmasi-order)
- **SDM Terpadu.** Setiap karyawan mendapat layar **Kepegawaian Saya** untuk absensi, saldo cuti, lembur, slip, dokumen, dan barang kantornya. Bagian SDM mendapat alur masuk dan keluar kerja, dokumen yang diingatkan sebelum habis, dan serah terima barang. Semua aturannya di **Kebijakan SDM**, dan ada panduan yang menuntun pengaturannya. Baru diuji dengan data contoh. [Panduan](docs/modul/sdm.md#sdm-terpadu)
- **Data pribadi karyawan tampil tersamar.** NIK, NPWP, BPJS, alamat, dan HP dibuka lewat ikon mata, dan setiap pembukaan tercatat. Setelah kuncinya dipasang, datanya juga bersandi di database. Rekening gaji baru berlaku setelah disetujui orang lain. [Panduan](docs/modul/sdm.md#sdm-terpadu)
- **Karyawan keluar tanpa pekerjaan yang telantar.** Pelanggan, penawaran, faktur, persetujuan, dan tugasnya yang masih terbuka dihitung lalu dialihkan sekaligus. Yang sudah selesai tetap atas namanya. [Panduan](docs/modul/sdm.md#sdm-terpadu)
- **Impor mesin absen dan koreksi absen.** Berkas CSV diperiksa baris demi baris dan aman diunggah dua kali. Lupa absen diajukan karyawan dan diputuskan atasannya. Belum dicoba dengan berkas dari mesin sungguhan. [Panduan](docs/modul/sdm.md#waktu-kerja)
- **Pengganti selama penyetuju cuti.** Permintaan yang menunggu berpindah ke penggantinya, lalu kembali setelah ia masuk, di semua persetujuan. [Panduan](docs/modul/sdm.md#waktu-kerja)
- **Hak cuti tahunan dan hari libur.** Hak cuti diberikan sekali klik atau otomatis, dan daftar libur cukup ditempel dari surat keputusannya. [Panduan](docs/modul/sdm.md#waktu-kerja)
- **Gaji diperiksa orang lain sebelum dikunci.** Kejanggalan seperti slip ganda, rekening yang baru diganti, atau gaji yang berubah jauh disebutkan lebih dulu beserta cara membereskannya. Karyawan bisa membuka asal setiap angka slipnya. Mati sampai Anda menyalakannya di Kebijakan SDM. Baru diuji dengan data contoh, dan tarif pajak serta BPJS harus diperiksa dulu. [Panduan](docs/modul/sdm.md#kendali-penggajian)
- **Komisi penjualan.** Dihitung dari faktur yang sudah lunas, bertingkat, dan bisa dibagi beberapa orang. Retur menarik kembali komisinya, dan satu faktur tidak bisa terbayar dua kali. Setelah disetujui, jumlahnya masuk ke slip gaji. Baru diuji dengan data contoh. [Panduan](docs/modul/sdm.md#komisi-penjualan)
- **Kasbon karyawan.** Diajukan dari Kepegawaian Saya, dan cicilannya dipotong sendiri dari slip gaji. [Panduan](docs/modul/sdm.md#kendali-penggajian)
- **Penilaian kinerja dengan bukti.** Angka dari pekerjaan, sasaran, penjualan, dan layanan terisi sendiri, lalu dibobot. Yang datanya kurang ditahan, bukan dianggap nol. Baru diuji dengan data contoh. [Panduan](docs/modul/sdm.md#pengembangan-karyawan)
- **Peta keahlian dan radar beban.** Keahlian penting yang hanya dikuasai satu orang dan karyawan yang bebannya berlebih terlihat lebih dulu, lengkap dengan penyebabnya. Pelatihan dan permintaan tambahan orang disiapkan dari sana. [Panduan](docs/modul/sdm.md#pengembangan-karyawan)
- **Perekrutan dengan kriteria yang sama.** Tiap pewawancara mengisi lembarnya sendiri, dan pelamar yang diterima menjadi karyawan sekali klik. Bantuan AI untuk meringkas CV mati sejak awal dan belum dicoba dengan penyedia AI sungguhan. [Panduan](docs/modul/sdm.md#perekrutan-terarah)
- **Survei tanpa nama, simulasi tim, dan Lima Hal Minggu Ini.** Karyawan memberi pendapat tanpa namanya tersimpan. Dampak menambah atau memindahkan orang dihitung tanpa mengubah data asli. Manajer SDM mendapat sudut pandang **Pimpinan SDM** di Dashboard. [Panduan](docs/modul/sdm.md#wawasan-sdm)
- **Kebijakan Penggajian.** Satu menu untuk aturan perusahaan Anda sendiri: lembur, terlambat, tidak hadir, uang makan dan transpor, tanggal tutup absensi, dan slip lewat email. Aturannya bisa berbeda per departemen, jabatan, atau orang, dan **Coba Hitung** memperlihatkan hasilnya sebelum diberlakukan. Slip gaji tidak berubah sampai Anda mengklik **Berlakukan**. Baru diuji dengan data contoh; minta konsultan memeriksa aturannya dulu. [Panduan](docs/modul/sdm.md#kebijakan-penggajian)
- **Lembur diajukan karyawan dan disetujui atasannya.** Yang dibayar adalah jam yang disetujui dan benar-benar ada di absensi. Tidak ada yang bisa menyetujui lemburnya sendiri. [Panduan](docs/modul/sdm.md#kebijakan-penggajian)
- **Slip gaji lewat email sebagai PDF bersandi.** Satu klik di pay run, dan yang datanya belum lengkap disebutkan namanya. Perlu server email keluar; belum dicoba lewat server email sungguhan. [Panduan](docs/modul/sdm.md#kebijakan-penggajian)
- **Rekap Pajak Tahunan.** Penghasilan dan PPh 21 setahun tiap karyawan, siap disalin ke bukti potong di Coretax atau diunduh ke Excel. Ini bukan formulir resminya. [Panduan](docs/modul/sdm.md#payroll-indonesia)
- **Pusat Panduan.** Tombol **?** di bilah atas membuka panduan untuk layar yang sedang Anda buka, dan halaman **Pusat Panduan** memuat studi kasus menurut peran, dari yang rutin sampai yang jarang terjadi. Bagian yang terasa ribet bisa dilaporkan dari sana. Seratus empat belas dari 126 kasus sudah ditulis lengkap. Setiap peran punya kasus harian dan kasus khusus, misalnya barang impor yang mundur, alat yang rusak saat kardusnya dibuka, atau cuti yang baru disetujui setelah gajian. Penjualan, keuangan, dan pembelian juga punya variasi pekerjaan sehari-hari, misalnya termin yang lebih panjang dari standar, PPh 23 atas jasa, atau membandingkan tiga pemasok. SDM punya sembilan panduan baru: pay run bulanan, jadwal shift, THR, lembur, naik gaji di tengah bulan, kontrak yang ditandatangani dari jauh, penilaian satu departemen, slip gaji untuk setiap karyawan, dan pemeriksaan Jejak Audit. Kasus kendali mencakup penagihan bertingkat, tagihan yang tidak cocok, opname gudang, standar termin dan DP, pelanggan yang menunggak, batas nilai pembelian, dan komisi sales. Yang terbaru ada enam: target sales, prakiraan proyek, tiket yang terlambat, persetujuan pemasok baru, kalibrasi alat standar, dan rencana produksi mingguan. Begitu juga proyek, teknisi, produksi, IT, dan manajer, misalnya kontrak kalibrasi tahunan, uji ukur bertoleransi, atau mengalihkan persetujuan saat cuti. Kesembilan rantai kerja lintas peran juga sudah lengkap, misalnya dari retur sampai klaim pemasok. Sisanya tampil sebagai rencana. [Panduan](docs/modul/fondasi.md#pusat-panduan)
- **Templat peran yang tinggal dipilih.** Di data pengguna, tiap peran tampil sebagai kartu yang menyebut apa yang boleh dan apa yang tidak, dan satu orang boleh memegang beberapa. Ada empat templat baru: Admin Penjualan, Staf Gudang, Manajer Pembelian & Gudang, dan Manajer Keuangan. [Panduan](docs/modul/fondasi.md#peran-dan-integrasi)

**Lebih baik**

- **Pelamar menjadi karyawan lewat satu tombol.** Tahap bawaannya kini bernama **Penawaran** dan **Diterima**; tahap yang sudah Anda ganti namanya tidak diubah. Pindah ke Penawaran perlu lembar wawancara yang sudah dikirim, dan jumlahnya bisa diatur di Kebijakan SDM. [Panduan](docs/modul/sdm.md#perekrutan-terarah)
- **Karyawan tidak lagi bisa mengubah jam absennya sendiri secara langsung;** perubahannya lewat Koreksi Absensi. Petugas SDM juga tidak bisa menyetujui cutinya sendiri. Keduanya bisa diatur di Kebijakan SDM. [Panduan](docs/modul/sdm.md#waktu-kerja)
- **Pengeluaran karyawan tanpa atasan kini menunggu persetujuan bagian keuangan,** tidak lagi langsung disetujui. Bila ingin seperti sebelumnya, matikan **Pengeluaran Sendiri Disetujui Orang Lain** di Kebijakan SDM.
- **Laporan Penjualan, Ringkasan, dan Insights terbuka jauh lebih cepat.** Laporan yang pernah Anda buka langsung menampilkan hasil terakhir beserta jamnya, lalu angkanya diganti sendiri begitu hitungan baru selesai. Perlu angka saat itu juga? Klik **Perbarui**. Pembukaan pertama tiap laporan masih menunggu beberapa detik. Ekspor dan **Kunci Periode** selalu dihitung langsung. [Panduan](docs/modul/penjualan-layanan.md#laporan-penjualan)
- **Batas tiap peran dirapikan. Periksa peran tim Anda setelah memperbarui.** Staf Penjualan melihat semua penawaran dan prospek, tetapi hanya mengubah miliknya sendiri. Gudang bekerja tanpa melihat harga beli, nilai stok, dan tagihan pemasok, dan barang masuk atau keluar hanya divalidasi peran yang mengurus gudang. Direktur melihat seluruh bisnis termasuk laba dan slip gaji, tanpa bisa mengubahnya. Pemegang Staf Pembelian & Gudang otomatis mendapat kedua peran penggantinya; lepaskan yang tidak perlu. [Panduan](docs/IZIN_DAN_PERAN.md#paket-peran-pengaturan--pengguna--kelompok-peran-clickerp)
- **Rekomendasi di Insights mengikuti peran.** Sebelumnya staf bisa menerima total piutang, tagihan, dan prakiraan kas seluruh perusahaan. Kini ringkasan itu hanya sampai ke bidang yang mengurusnya, dan Staf Penjualan hanya menerima miliknya sendiri. [Panduan](docs/IZIN_DAN_PERAN.md#rekomendasi-menurut-peran)
- **Memberi dua peran ke satu orang kini aman.** Sebelumnya peran kedua bisa hilang tanpa peringatan begitu hak lainnya diubah.
- **Harga dan termin tetap dijaga setelah pesanan dikonfirmasi.** Sebelumnya harga bisa diturunkan di bawah batas dan termin diperpanjang tanpa persetujuan siapa pun. Kini keduanya diajukan dari pesanan yang sama dan langsung berlaku setelah disetujui. [Panduan](docs/modul/penjualan-layanan.md#kendali-penjualan)
- **Persetujuan gugur bila isinya berubah.** Order, batch pembayaran, batch gaji, dan ECO yang totalnya naik atau yang penerima atau barangnya berganti harus disetujui ulang. Sebelumnya statusnya tetap Disetujui. Berlaku pada gerbang yang Anda nyalakan. [Panduan](docs/modul/produktivitas.md#persetujuan)
- **Keputusan persetujuan hanya berubah lewat tombolnya.** Perbaikan keamanan: status, isi, keputusan, dan daftar penyetujunya terkunci setelah permintaan dikirim. Ada yang keliru? Klik **Batalkan**, lalu **Kembali ke Draft**, perbaiki, dan kirim lagi. Penyetuju yang ditentukan kategori selalu ikut, dan pengaju tidak bisa menambahkan dirinya sendiri. Pasang pembaruan ini bila Anda memakai gerbang persetujuan. [Panduan](docs/modul/produktivitas.md#persetujuan)
- **Penyetuju yang mengajukan permintaannya sendiri kini diputuskan atasannya.** Atasannya dibaca dari data karyawan dan mendapat tugasnya otomatis. Yang tidak punya atasan tetap memutuskan sendiri, dan itu tercatat di riwayat. Berlaku untuk permintaan umum, gerbang transaksi, diskon penawaran, dan harga khusus. Untuk diskon dan harga khusus, atasannya juga harus Penyetuju Diskon; yang bukan dilewati karena tidak boleh melihat biaya. [Panduan](docs/modul/produktivitas.md#persetujuan)
- **Barang yang gagal pemeriksaan wajib masuk karantina,** bukan stok siap jual. Isi jumlah yang gagal saat validasi; sisanya masuk stok seperti biasa. Pengiriman ke pelanggan ditahan, dan hanya Manajer Mutu yang bisa melepasnya dengan alasan. [Panduan](docs/modul/manufaktur-mutu.md#mutu)
- **Barang rusak bisa langsung diretur ke pemasok atau dibuang dari penerimaannya.** Yang di karantina diambil lebih dulu, tanpa menunggu Manajer Mutu melepasnya. Sebelumnya yang berkurang stok barang bagus, sementara unit rusaknya tetap tercatat. Retur yang sudah terlanjur tidak dibetulkan otomatis. [Panduan](docs/modul/manufaktur-mutu.md#mutu)
- **Tujuan pengiriman terlihat untuk pelanggan dengan beberapa proyek.** Isian **Alamat Tujuan** tampil sendiri di penawaran dan pesanan, dengan pengingat selama alamatnya masih pilihan otomatis. Sebelumnya proyek pertama terpilih tanpa terlihat. Pelanggan dengan satu alamat tidak mendapat isian tambahan. [Panduan](docs/modul/penjualan-layanan.md#penawaran)
- **PPN masukan tidak bisa dikreditkan dua kali.** Faktur yang sudah dihitung di Masa PPN tertutup tidak bisa dipindah ke masa lain, dan dilewati saat masa berikutnya dihitung. Faktur Pajak yang datang terlambat tetap bisa dikreditkan. [Panduan](docs/pajak-indonesia.md)
- **Berkas bank ditolak bila ada rekening penerima yang kosong,** termasuk format CSV, dan nama penerimanya disebutkan. Rekening yang baru diisi di kontak langsung terpakai saat **Validasi**. [Panduan](docs/modul/keuangan.md#pembayaran-batch)
- **Koreksi gaji hanya mentransfer selisihnya.** Sebelumnya file transfer memuat baris minus dan gaji penuh sekali lagi. Kini satu orang satu jumlah bersih, slip lama yang belum dibayar ikut selesai, dan yang kelebihan bayar disebutkan tanpa masuk file. Bonus atau potongan sekali jalan tidak lagi hilang saat slip yang sudah dibayar dikoreksi. [Panduan](docs/modul/sdm.md#payroll)
- **Karyawan yang keluar tetap mendapat gaji terakhirnya.** Sebelumnya yang sudah diarsipkan hilang dari pay run tanpa peringatan. Kini ia ikut, dan yang belum punya slip muncul di Dashboard Payroll. [Panduan](docs/modul/sdm.md#payroll)
- **Gaji yang naik di tengah bulan dihitung menurut harinya.** Sebelumnya sebulan penuh memakai gaji baru. Slip mencantumkan gaji lama, gaji baru, dan jumlah harinya. Periksa hasilnya sebelum dipakai menggaji sungguhan. [Panduan](docs/modul/sdm.md#payroll)
- **Jumlah pada pesanan yang sudah dikonfirmasi bisa ditambah lagi.** Sebelumnya berakhir dengan pesan galat.
- **File Transfer Bank di Payroll bisa dibuat lagi.** Sebelumnya berakhir dengan pesan galat begitu ada karyawan yang punya rekening. Karyawan tanpa rekening kini tidak ikut ditandai Dibayar: namanya disebutkan, dan slipnya menunggu sampai rekeningnya diisi. [Panduan](docs/modul/sdm.md#payroll)
- **Pembayaran yang sudah dikirim ke bank tidak mudah terkirim dua kali.** Mengembalikan batch pembayaran keluar ke draf kini perlu alasan, pernyataan bahwa bank belum memprosesnya, dan hak Administrator Akuntansi. Berkas berikutnya bernomor versi. Satu batch hanya untuk satu mata uang. [Panduan](docs/modul/keuangan.md#pembayaran-batch)
- **Nomor tagihan pemasok yang terlupa ditanyakan saat Konfirmasi.** Berlaku untuk tagihan dari order pembelian, karena tanpa nomor itu tagihan ganda sulit dikenali. Isi langsung di jendelanya. Listrik, sewa, klaim biaya, dan nota kredit tidak ditanya. [Panduan](docs/tutorials/roles/finance/FIN-L1-01.md)
- **Batas persetujuan berlaku juga untuk mata uang asing.** Sebelumnya pembelian USD 3.370 dibaca sebagai Rp3.370, jadi lolos dari batas Rp25 juta. Kini nilainya dikonversi ke mata uang perusahaan dulu, termasuk untuk batch pembayaran. Yang belum punya kurs selalu perlu persetujuan. [Panduan](docs/modul/produktivitas.md#persetujuan)
- **Status stok di penawaran mengikuti stok yang sebenarnya.** Sebelumnya `Ready` tetap tercetak walau barangnya sudah dipesan pelanggan lain. Kini isinya mengikuti stok sampai penawaran dikirim, stok yang ada sebagian ikut disebut, dan sales diberi tahu bila barang yang sudah dijanjikan ternyata habis. [Panduan](docs/modul/penjualan-layanan.md#penawaran)
- **Hari indent menjadi tanggal kirim.** Sebelumnya penawaran menulis "Indent 45 hari", tetapi pesanannya dijadwalkan kirim hari itu juga. Bila lama waktu produk belum diisi, dipakai lama kirim pemasoknya. Pesanan yang sudah dikonfirmasi tidak diubah. [Panduan](docs/modul/penjualan-layanan.md#penawaran)
- **Email penawaran yang gagal keluar langsung terlihat.** Sebelumnya penawaran tampak terkirim, padahal pelanggan tidak menerima apa pun. Kini pita merah di atas penawaran menyebut penerima dan sebabnya, dengan tombol **Kirim Ulang**, dan hilang setelah emailnya berhasil keluar. Email yang gagal sebelum pembaruan ini tidak ditandai. [Panduan](docs/modul/penjualan-layanan.md#penawaran)
- **Isian Cepat tidak lagi memilihkan pelanggan yang hanya mirip.** Kontak dengan domain email yang sama atau nama yang mirip ditampilkan sebagai dugaan tanpa dicentang, dan **Nama Pelanggan Baru** tetap ditawarkan. Yang email, telepon, atau namanya persis sama tetap tercentang. [Panduan](docs/modul/fondasi.md#isian-cepat)
- **Membatalkan pencocokan bank tidak lagi memunculkan kotak merah.** Pembatalannya memang berhasil; barisnya kini langsung terbuka lagi untuk dicocokkan ulang. [Panduan](docs/modul/keuangan.md#rekonsiliasi-bank)
- **Mengirim email dari dokumen kini bisa dilakukan semua bagian.** Sebelumnya Pembelian, Gudang, HR, dan Keuangan mendapat galat akses saat membuka jendela email, misalnya lewat **Kirim PPw** atau **Pesan email**. Pasang pembaruan ini bila tim Anda mengirim email dari ClickERP.
- **Berkas yang diunggah dari halaman sebuah produk tetap tertaut ke produk itu.** Sebelumnya **Unggah File** menaruhnya di Kotak Masuk tanpa tautan, jadi tidak terbaca di Product 360°. Berkas lama perlu diunggah ulang dari produknya.
- **Tautan layar di Pusat Panduan langsung membuka layarnya.** Sebelumnya sebagian tautan memunculkan jendela konfirmasi berbahasa Inggris, misalnya tautan ke templat email dan WhatsApp.
- **Pita kuning di order produksi hanya muncul bila memang ada barang yang gagal pemeriksaan.** Sebelumnya tampil di setiap order dengan teks yang tidak terbaca.
- **Proyek bisa dibuat dan dibuka di instalasi baru.** Bila modul inti Sales - Project ikut terpasang, formulir proyek sebelumnya berakhir dengan pesan galat bagi pengelola proyek tanpa hak Penjualan, termasuk Manajer Layanan, dan bagi yang memegang peran Penjualan sekaligus Manajer Layanan. Haknya tidak bertambah: pesanan pada proyek tetap khusus tim penjualan, order penjualannya tidak ikut diubah, dan perkiraan biaya proyek hanya tampil bagi pemegang hak biaya. [Panduan](docs/kelola-kerja/README.md)
- **Tombol di daftar tidak lagi tertutup penunjuk halaman.** Saat baris dipilih di layar laptop, tombol **Tindakan** dan **Cetak** tertimpa. Kini semuanya terlihat; pemilih tampilan disembunyikan selama ada baris terpilih bila tempatnya sempit.
- **Minta Tanda Tangan dari daftar memproses semua baris yang dicentang.** Sebelumnya hanya baris pertama. Tiap dokumen mendapat permintaannya sendiri dengan kontaknya masing-masing, dan bila ada yang belum punya email, namanya disebutkan sebelum ada yang terkirim. [Panduan](docs/modul/produktivitas.md#tanda-tangan-elektronik)
- **Pengingat piutang dipisah per perusahaan.** Sebelumnya, bila pengingat menyala di dua perusahaan, surat bisa berulang dan memuat faktur perusahaan lain. Tingkat dan jadwal yang sudah berjalan ikut pindah, jadi tidak ada surat yang terulang. [Panduan](docs/modul/keuangan.md#tindak-lanjut-piutang)
- **Tombol Buat Faktur hanya tampil di pesanan yang boleh Anda ubah.** Sebelumnya tetap tampil di pesanan milik sales lain, lalu berakhir dengan pesan galat. Dari daftar, pesanan yang dipegang orang lain disebutkan beserta pemegangnya.
- **Daftar dan laporan besar tidak lagi gagal karena memori database.** Jatah memori bersama database dinaikkan dari 64 MB ke 256 MB. Setelah memperbarui, jalankan `docker compose up -d` agar setelannya berlaku; datanya tidak berubah.
- **Beranda tidak lagi kosong sepulang dari layar penuh** seperti Lantai Produksi. Menu langganan bawaan di profil, yang selalu gagal dibuka, juga dihapus.

## 25 Desember 2026

**Baru**

- **Laporan Penjualan & Pemasaran.** Target, hasil per sales, funnel, laba kotor, piutang, dan pelanggan yang berisiko berhenti, dihitung sendiri dari penawaran sampai pembayaran. Bulan yang sudah berakhir bisa dikunci, diberi nomor, ditandatangani, dan diunduh sebagai PDF, XLSX, atau CSV. [Panduan](docs/modul/penjualan-layanan.md#laporan-penjualan)

**Lebih baik**

- **Surat penagihan terakhir hanya dikirim sekali.** Sebelumnya surat tingkat terakhir terkirim ulang setiap hari selama pengingat otomatis menyala. Pelanggannya tetap ada di daftar **Memerlukan Tindak Lanjut** untuk Anda tindak sendiri. [Panduan](docs/modul/keuangan.md#tindak-lanjut-piutang)
- **Hari dihitung menurut jam perusahaan** di Insights, pengingat faktur, dan pilihan templat WhatsApp. Sebelumnya antara pukul 00.00 dan 07.00 WIB masih dianggap kemarin, jadi peringatannya terlambat.
- **Tahap persetujuan perubahan produk (ECO) tidak bisa dilewati lagi,** juga dengan menggeser kartunya. Penyetujunya mendapat aktivitas selama keputusannya ditunggu, dan ECO yang dimundurkan harus disetujui ulang. [Panduan](docs/modul/manufaktur-mutu.md#perubahan-teknik-plm)
- **Penagihan langganan yang terhenti dikabarkan** ke penjualnya dan ke orang yang berhak melanjutkannya, lengkap dengan penyebabnya. Sebelumnya hanya tercatat di riwayat pesanan. [Panduan](docs/modul/penjualan-layanan.md#langganan)
- **Minta Persetujuan untuk banyak baris sekaligus** dari menu Tindakan di daftar. Sebelumnya hanya baris pertama yang diajukan tanpa pemberitahuan. [Panduan](docs/modul/produktivitas.md#persetujuan)
- **Proyek "Hanya anggota tim" kini benar-benar tertutup.** Administrator Proyek dan Manajer Layanan yang bukan anggotanya tidak lagi melihat proyek itu beserta tugas dan laporannya. Hanya Administrator ClickERP yang tetap melihat semuanya. Setelah memperbarui, periksa kolom **Anggota Tim** pada proyek tertutup Anda. [Panduan](docs/kelola-kerja/README.md#proyek-tertutup)
- **Tombol di Product 360° berfungsi lagi.** Kelola Spesifikasi, Kelola Dokumen, Buka Penawaran, dan tombol lain di dalam tabnya sebelumnya berakhir dengan pesan galat.
- **Rentang 30, 90, dan 365 hari di Insights ▸ Analitik bisa dipilih lagi.** Sebelumnya pilihannya berakhir dengan pesan galat.
- **Panduan mengikuti hak Anda di semua modul.** Yang berhak mendapat langkahnya. Yang hanya melihat membaca keadaan dokumennya dan siapa yang mengerjakannya, misalnya "Dikerjakan oleh Akuntan", bukan disuruh menekan tombol yang tidak ada di layarnya. Tombol yang pasti ditolak juga tidak ditampilkan lagi. [Panduan](docs/STANDAR_PANDUAN_PENGGUNA.md#4-panduan-mengikuti-hak-pembacanya)
- **Klaim biaya dengan uraian yang sama tidak lagi dianggap tagihan ganda.** Dua klaim "Hotel satu malam" kini hanya diperingatkan bila tanggal dan nilainya juga sama, dan keduanya bisa dikonfirmasi.

## 24 Desember 2026

**Baru**

- **Pekerjaan Saya.** Daftar kerja yang terisi sendiri: penawaran yang belum dikirim, pembelian yang belum dikonfirmasi, tiket yang belum ditutup, persetujuan, dan lainnya. Barisnya hilang sendiri setelah dokumennya diproses. [Panduan](docs/kelola-kerja/README.md)
- **Proyek & Tugas.** Titipkan pekerjaan ke rekan langsung dari 13 jenis dokumen. Tugasnya selesai sendiri saat dokumennya tuntas. [Panduan](docs/kelola-kerja/README.md#memakainya-sehari-hari)
- **Linimasa proyek dan batas tugas per tahap** untuk proyek besar. Mati sejak awal; nyalakan di Pengaturan ▸ Proyek. [Panduan](docs/kelola-kerja/README.md#untuk-proyek-besar-saja)
- **Master Merek.** Satu merek satu nama, dengan ejaan lain yang tetap dikenali saat mencari, mengimpor, mencocokkan Inquiry, dan menghitung harga. Merek baru cukup diketik di produk, lalu disahkan atau digabungkan Admin Produk. [Panduan](docs/product-intelligence-capability.md#merek)
- **Insights bisa langsung ditindaklanjuti sampai selesai.** Kirim WhatsApp, email, pengingat faktur, atau buat revisi dari rekomendasinya, lalu lihat hasilnya di tempat yang sama. Pesan baru disebut berhasil setelah pengirimnya memastikan. Belum diuji dengan OmniCRM dan server email yang sebenarnya. [Panduan](docs/insights/README.md#mengirim-pesan-dan-melihat-hasilnya)
- **Empat saran baru untuk penjualan dan piutang.** Penawaran yang 5 hari tanpa jawaban, hampir berakhir, atau sudah berakhir, dan faktur lewat jatuh tempo yang belum diingatkan. Batas harinya bisa diubah di layar Aturan. [Panduan](docs/insights/README.md#aturan-bawaan)
- **Insights untuk pekerjaan sehari-hari di luar penjualan.** Sebelas saran baru: prospek yang belum dihubungi, permintaan harga tanpa jawaban, pesanan yang siap ditagih, pengiriman terlambat atau kurang barang, stok yang perlu dipesan ulang, tagihan pemasok, dan tiket. Tombolnya membuka layar faktur atau pembayaran, memeriksa stok, atau membuat draf pembelian; uang dan pengiriman barang tetap Anda sahkan sendiri. [Panduan](docs/insights/README.md#aturan-bawaan)
- **Riwayat revisi penawaran.** Klik **Buat Revisi** untuk mengubah penawaran terkirim tanpa membuat dokumen baru. Setiap versi tersimpan dan bisa dibandingkan, dan pelanggan hanya bisa menyetujui versi terbaru. [Panduan](docs/modul/penjualan-layanan.md#penawaran)
- **Kendali Penjualan.** Pelunasan yang lebih lama, DP yang lebih kecil, atau jumlah di bawah minimum pesanan ditahan sampai disetujui orang yang Anda tunjuk. [Panduan](docs/modul/penjualan-layanan.md#kendali-penjualan)
- **Insights yang menjelaskan dan menyarankan tindakan.** Rekomendasi kini per dokumen: apa masalahnya, sebabnya, siapa yang memegangnya, dan tombol untuk menindaklanjutinya. Sales, pembelian, dan atasan mendapat saran yang berbeda untuk masalah yang sama. [Panduan](docs/insights/README.md)
- **Aturan rekomendasi buatan sendiri.** Susun syarat tanpa kode, uji pada data nyata, lalu aktifkan. Setiap perubahan menjadi versi yang bisa dikembalikan. [Panduan](docs/insights/README.md#membuat-aturan-sendiri)
- **Cari alat menurut kemampuannya.** Rentang, akurasi, dan resolusi dicatat per parameter dan per varian, lalu dicari dengan satuan apa pun: 0–100 psi juga menemukan alat 0–10 bar. Isinya bisa ditempel langsung dari datasheet. [Panduan](docs/product-intelligence-capability.md)
- **Master katalog instrumen siap pakai.** 218 kategori bersinonim Indonesia–Inggris, 96 parameter ukur, 268 satuan teknis, dan 42 industri. Kategori yang belum ada diusulkan lewat **Usulkan Kategori**. [Panduan](docs/product-intelligence-capability.md#mengisi-master)
- **Produk dan kategori ganda bisa ditemukan dan digabung.** Data lama diarsipkan, bukan dihapus. Draf, harga pemasok, dokumen, dan sisa stoknya pindah dengan nilai persediaan yang sama, sedangkan pembukuan lama tidak berubah. Belum diuji pada data perusahaan yang besar. [Panduan](docs/duplikat-produk.md)
- **Data ganda dicegah saat mengetik.** Tagihan vendor, nomor seri Faktur Pajak masukan, nomor PO pelanggan, lead, Inquiry, karyawan, rekening bank, dan aset yang sudah ada langsung ditampilkan beserta tautannya. Penyimpanan hanya ditahan bila nomor resminya pasti sama. Belum diuji pada data perusahaan yang besar. [Panduan](docs/pencegahan-data-ganda.md)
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
- **Daftar Insights tidak lagi dobel.** Ringkasan seperti "3 tiket belum ada petugas" disembunyikan bila semuanya sudah tampil sendiri di daftar Anda.
- **Barang terlambat datang** bisa langsung ditindaklanjuti dengan email ke pemasoknya dari rekomendasinya.
- **Angka kecil dibaca benar saat ditempel.** `0,125` tidak lagi terbaca 125 pada spesifikasi, jumlah, harga pemasok, dan opname. Di Dossier, angka yang bisa berarti dua hal seperti `1.500` kini ditandai **Perlu dicek**.
- **Modal dan margin tertutup** bagi peran yang tidak berhak, termasuk Staf Penjualan. Ada juga peran baru, Manajer Penjualan. [Izin dan peran](docs/IZIN_DAN_PERAN.md)
- **Studio lewat AI menunggu persetujuan.** Laporan dan otomasi yang dibuat, diubah, atau dijeda dari chat AI baru berlaku setelah Anda setujui. [Panduan](docs/modul/fondasi.md#studio)
- **Satu peran untuk menyetujui diskon.** Hanya **Penyetuju Diskon** yang memutuskan diskon dan harga di bawah batas. Bila ia sendiri yang berjualan, cukup klik **Ajukan & Setujui**; riwayatnya lengkap dan ditandai *Disetujui Sendiri*. [Panduan](docs/modul/penjualan-layanan.md#penawaran)
- **Kontak ganda lebih mudah dibereskan.** Tombol **Pindai Sekarang**, keterangan apa yang sama, dan gabung langsung dari daftar kontak. Tombol **Bandingkan & Gabung** yang sebelumnya selalu gagal sudah diperbaiki. [Panduan](docs/partner-dedupe-and-places.md)
- **Telepon dan email ganda lebih sulit lolos.** Nomor yang sudah dipakai kontak lain kini juga ditahan saat kontak lama diubah dan saat pengguna dibuat atau diubah, bukan hanya saat kontak baru dibuat.
- **Terkirim dua kali tidak lagi menjadi dua data.** Berlaku untuk simpanan yang diulang setelah koneksi putus, berkas impor yang sama, formulir tiket publik, dan jam janji temu yang dipesan bersamaan. [Panduan](docs/pencegahan-data-ganda.md#simpan-dua-kali-dan-impor-berulang)
- **Izin bisa diberikan ke pengguna yang sedang login.** Sebelumnya formulir pengguna menampilkan error setiap kali peran atau izinnya diubah.
- **Panduan formulir selalu mengikuti keadaan terbaru** setelah menekan tombol, menyimpan, atau pindah rekaman. Rekaman yang belum diberi nama kini juga mendapat panduan.
- **DeepSeek bisa membaca gambar** dengan model `deepseek-flash`, termasuk foto tagihan vendor.
- **Karyawan tanpa atasan bisa mengajukan pengeluaran.** Sebelumnya ditolak karena tidak punya hak membaca jurnal.
- **Data perusahaan tidak keluar diam-diam.** Laporan mingguan ke penerbit perangkat lunak inti dimatikan total. Pengayaan lead lewat layanan luar mati secara bawaan.
- **Permintaan dari Inquiry langsung tampil di Pipeline**, tanpa perlu dikonversi dulu.
- **Lebih banyak yang berbahasa Indonesia.** Email pembelian, undangan akun, kode masuk, dan survei, serta label pembayaran, pengeluaran, dan manufaktur. Templat email yang sudah Anda ubah tidak ditimpa.
- **Jam mengikuti waktu setempat** di Planning, Janji Temu, dan jadwal kerja, termasuk untuk karyawan baru.

**Perhatikan saat memperbarui**

- Kategori produk baru kini hanya bisa dibuat Admin Produk. Pengguna lain memakai **Usulkan Kategori**.
- Tabel konversi kekerasan dikirim kosong karena berhak cipta. Impor dari salinan standar milik perusahaan bila diperlukan.
- Penawaran terkirim kini terkunci dan diubah lewat **Buat Revisi**. Versi sebelum pembaruan ini tidak dapat dipulihkan.
- Kendali Penjualan belum memeriksa apa pun sampai penyetuju, standar umum, dan minimum produk diisi. Pembayaran DP lewat portal dengan penyedia pembayaran nyata belum dicoba.
- **Tunjuk Penyetuju Diskon.** Beri peran itu di Pengaturan ▸ Pengguna. Manajer Penjualan dan Administrator tidak lagi mendapatkannya otomatis, dan tanpa penyetuju, diskon di bawah batas tidak bisa diajukan.
- **Tagihan vendor dengan pemasok, nomor, dan tanggal yang sama kini ditolak**, bukan hanya diperingatkan. Begitu juga NIK karyawan dan kode aset yang sama.
- Insights langsung menilai dokumen yang sedang berjalan. Tinjau 37 aturan per dokumen yang aktif di Insights ▸ Aturan, dan pastikan atasan tiap karyawan terisi, karena merekalah penyetuju tindakan yang sensitif.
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
