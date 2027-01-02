# PR_TERAKHIR — Cek Harga

- **`clickerp.price.check`** di `clickerp_order_supply` 20.0.0.6.0: satu cek harga terbuka per produk dan perusahaan; tiap penanya dan dokumen asalnya dicatat di `clickerp.price.check.ask`.
- **Jawabannya menjadi data produk:** baris harga pemasok baru beserta buktinya, harga jual, harga terendah, dan masa berlaku. Tidak ada salinan kedua.
- **`clickerp_sale_control` 20.0.0.16.0:** barang yang harganya lewat bisa dipilih di draf penawaran dan tetap tertahan saat dikirim. Baris Inquiry tanpa versi penawaran komersial dinilai dari harga katalognya, kecuali bila penegakannya `enforce`.
- **`clickerp_pi_inquiry` 20.0.0.9.1:** kait `_catalog_price_ready` untuk Penawaran Cepat.
- **Pengaturan:** Harga Tetap Langsung Selesai, dan Tenggat Cek Harga.
- **Belum selesai:** ongkir belum dihitung ke usulan harga jual.
- **Pemasangan:** `git pull`, lalu `./tools/perbarui.sh`.

# PR_TERAKHIR — Pencarian produk

- **`clickerp_pi_inquiry` 20.0.0.9.0:** `find_key` di produk menyimpan nama, merek, model, kode, barcode, keterangan, dan tag dalam bentuk kata dan bentuk rapat, dengan indeks trigram. `name_search`, kotak pencarian, katalog, dan pencarian dokumen lewat barangnya memakainya.
- **Sebutan Pencarian** (`clickerp.search.synonym`): sebutan yang artinya sama. Nama lain dari master Merek ikut dipakai.
- **Salah ketik** hanya dicoba bila tidak ada yang cocok, dan perlu `pg_trgm`.
- **`clickerp_sale_control` 20.0.0.15.1:** saringan Penjualan di daftar Produk memuat juga yang harganya lewat masa berlaku, dengan tandanya.
- **Diukur pada katalog hampir 19 ribu produk:** dari 300 produk bertanda hubung yang dicari tanpa tanda baca, cara lama menemukan 0 dan cara baru 300, 292 di antaranya paling atas. Waktu cari tengah 15 milidetik.
- **Pemasangan:** `git pull`, lalu `./tools/perbarui.sh`. Katalog besar menambah sekitar satu menit saat diperbarui.

# PR_TERAKHIR — Satu format alamat dan daftar kurir

- **Cetakan:** `res.partner._display_address` memakai format mesin alamat (`clickerp_address` 20.0.0.3.0). Penawaran, order pembelian, konfirmasi order, katalog, dan layanan lapangan tidak lagi merakit alamatnya sendiri.
- **Isian:** asal barang pemasok (`clickerp_order_supply` 20.0.0.5.0) memakai isian alamat yang sama; kota di Inquiry dan proyek dipilih dari daftar kota, dan nama tempat di luar daftar tetap bisa diketik.
- **Data lama:** alamat asal yang dulu satu teks dipindahkan. Pada migrasi yang sedang berjalan, bagian-bagiannya dibaca lagi dari data aslinya; yang sudah diubah orang tidak ditimpa.
- **Kurir:** `clickerp.expedition` punya jenis, kode, dan layanan. Hanya Manajer Penjualan, Manajer Pembelian, dan Administrator yang mengubah daftarnya.
- **Belum selesai:** alamat yang diisi pelanggan di portal masih memakai formulir bawaan. Sambungan cek ongkir belum ada.
- **Pemasangan:** `git pull`, lalu `./tools/perbarui.sh`.

# PR_TERAKHIR — Syarat khusus dari pimpinan

- **Sebabnya:** pemohon syarat khusus (termin, DP, minimum, tunggakan, batas kredit) dulu tidak pernah boleh memutuskan sendiri, jadi pengajuan pimpinan jatuh ke bawahannya yang juga penyetuju. Diskon sudah mengikuti jenjang jabatan.
- **`clickerp_sale_control` 20.0.0.15.0:** aturannya kini sama. Atasan yang juga penyetuju memutuskan lebih dulu; tanpa atasan seperti itu, **Ajukan & Setujui** tampil dan riwayatnya ditandai Disetujui Sendiri. Jendela gabungan memutuskan diskon dan syaratnya sekaligus.
- **Pengajuan yang sudah telanjur menunggu** tidak dipindahkan: tarik, lalu ajukan lagi.
- **Pemasangan:** `git pull`, lalu `./tools/perbarui.sh`.

# PR_TERAKHIR — Harga dan bukti pemasok

- **`clickerp_order_supply` 20.0.0.4.0:** baris vendor di produk membuka jendela berisi ongkir beserta mata uangnya, kurir, asal barang, garansi, bukti penawaran, dan riwayat pembelian. Bukti bisa ditempel, diseret, atau dipilih.
- **Hak akses:** Staf Pembelian boleh mengelola harga pemasok. Ongkir, bukti, dan berkasnya mengikuti hak melihat harga beli.
- **`clickerp_migration` 20.0.0.5.0:** dasar pembelian dan buktinya ikut dibawa. Migrasi yang sedang berjalan mengambilnya sendiri setelah diperbarui; isian yang sudah diubah orang tidak ditimpa.
- **PJ dan templatnya:** PJ tampil di bagian atas penawaran (`clickerp_quotation`), keadaan sekarang tampil di Riwayat PJ (`clickerp_ownership`), dan templat email tiap sales ikut dipindahkan.
- **Daftar wilayah:** `tools/wilayah.sh` mengisi daftar Indonesia tanpa menghentikan server (`clickerp_address` 20.0.0.2.2 menampilkan keterangan bila daftarnya kosong).
- **Petunjuk baru:** pengaturan alamat web, termasuk sebab sesi selalu kedaluwarsa.
- **Pengujian:** dicoba dengan data sungguhan. Semua baris harga pemasok dicocokkan dan harganya tidak berubah; buktinya dicoba pada 801 baris.
- **Belum selesai:** ongkir belum dihitung ke rekomendasi harga jual.
- **Pemasangan:** `git pull`, lalu `./tools/perbarui.sh`.

# PR_TERAKHIR — Pembaruan tanpa memasang ulang, dan temuan gladi penuh

- **`tools/perbarui.sh`:** mencadangkan, memperbarui hanya modul yang tertinggal, lalu menyalakan servernya lagi.
- **`clickerp_migration` 20.0.0.4.0:** administrator bisa menjawab Meja Konfirmasi milik siapa pun; kemajuan data punya tombol ke sana; mengikuti profil perusahaan; nomor lanjutan bertahun; mata uang pemasok; nama kontak dirapikan; tiap giliran berhenti sebelum batas waktu server. Migrasi yang sedang berjalan ikut dibetulkan saat diperbarui.
- **`clickerp_l10n_id_tax` 20.0.0.9.2:** PPN tidak hilang bila negara alamat kirim kosong.
- **`clickerp_sale_control` 20.0.0.14.1:** harga yang lewat masa berlaku tidak terkirim lewat dokumen yang digandakan.
- **`clickerp_order_supply` 20.0.0.3.1:** pemasok terakhir diusulkan beserta harga terakhirnya.
- **`clickerp_roles` 20.0.0.47.1:** riwayat dari sistem lama tidak masuk Pekerjaan Saya.
- **`clickerp_setup` 20.0.0.2.1:** masa berlaku penawaran ikut profil perusahaan, dan akun baru tidak dikirimi peringatan email.
- **Pengujian:** gladi penuh dari database kosong sampai disahkan, dikerjakan server sendiri dan sempat dimatikan paksa dua kali; satu hari kerja dijalani di atasnya. Pembaruannya dicoba pada migrasi yang setengah jalan.
- **Pemasangan:** `git pull`, lalu `./tools/perbarui.sh`.

# PR_TERAKHIR — Profil perusahaan: masa berlaku penawaran, dan peringatan email

- **`clickerp_setup` 20.0.0.2.1:** masa berlaku penawaran ikut profil. Sebelumnya database baru selalu memakai 30 hari.
- **Akun yang belum pernah masuk tidak dikirimi peringatan** saat profil mengubah emailnya. Orang yang sudah memakai akunnya tetap diperingatkan.
- **Pengujian:** 48 uji modulnya lulus di database baru. Satu profil lengkap diterapkan, dijalani dari penawaran sampai barang dikirim, lalu dikembalikan.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_setup`, dan mulai ulang server.

# PR_TERAKHIR — Migrasi Pintar

- **Modul baru `clickerp_migration` 20.0.0.3.0:** pemandu pindah dari sistem lama di database baru. Mengambil pengguna, pelanggan, vendor, produk, harga pemasok, nomor seri, peluang, Inquiry, penawaran, pesanan, pembelian, kiriman, faktur, garansi, perbaikan, brosur, dan lampirannya.
- **Meja Konfirmasi** untuk hal yang meragukan, dan **Lembar Hitung Stok** untuk stok awal.
- **`clickerp_sale_control` 20.0.0.14.0:** masa berlaku harga, harga terendah per produk, dan perpanjangan massal.
- **`clickerp_quotation`:** nama kontak tetap tercetak walau alamatnya berbeda.
- **Pengaman:** sistem lama hanya dibaca; aman diulang; email ke pelanggan ditahan sampai disahkan; kunci dan data antara dihapus sesudahnya. Dokumen lama tidak menyentuh stok dan jurnal, serta tidak bisa dibuka lagi atau dibatalkan.
- **Hak akses:** pemandunya hanya administrator. Karyawan hanya melihat pertanyaannya sendiri.
- **Pengujian:** 845 uji di sembilan modul terkait dan 12 uji layar lulus. Dicoba dengan data perusahaan sungguhan di database percobaan sampai disahkan; jumlah dan nilainya dicocokkan baris demi baris.
- **Belum selesai:** saldo awal, piutang, dan utang diisi terpisah. Jawaban Meja Konfirmasi saat percobaan masih simulasi, dan pengambilan seluruh brosur serta lampiran sekaligus belum dicoba.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_migration -u clickerp_sale_control,clickerp_quotation,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Setujui dengan Perubahan

- **`clickerp_approvals` 20.0.0.12.0:** mesin bersama. Yang diminta dibekukan saat diajukan, perubahan penyetuju dibandingkan, diperiksa arahnya, dicatat, dan dikabarkan. Aturannya per kategori: boleh mengubah atau tidak, dan langsung berlaku atau menunggu pemohon.
- **Yang memakainya:** permintaan umum, order pembelian dan kenaikannya (`clickerp_roles`), pengembalian dana (`clickerp_money_control`), pembayaran dan batch (`clickerp_finance_control`), cuti, lembur, dan koreksi absen (`clickerp_hcm_time`), kasbon dan pengeluaran (`clickerp_hcm_payroll`), tambahan orang (`clickerp_hcm_growth`), harga khusus Inquiry (`clickerp_pi_pricing`), koreksi kinerja (`clickerp_performance`), dan PJ proyek pasar (`clickerp_market_project`).
- **Diskon, syarat khusus, dan PJ pelanggan** sudah bisa diubah penyetujunya sejak dulu. Alurnya tetap; perubahannya kini ikut ke riwayat bersama.
- **Pengaman:** hanya penyetuju yang sedang ditunggu, hanya isian yang didaftarkan, dan bawaannya hanya untuk mengurangi. Pemasok, penerima, rekening, dan mata uang tidak termasuk. Dokumen yang berubah sejak diajukan ditolak sebelum perubahannya diterapkan. Harga pembelian mengikuti haknya, dan AI tidak bisa mengubah angka yang sedang diputuskan.
- **`clickerp_sale_control`:** permintaan persetujuan biasa bisa disimpan lagi dari formulirnya.
- **Dirilis bersama:** bahasa surat penawaran (`clickerp_quotation`, `clickerp_payment_stage`) serta email ringkasan dan ikon ponsel (`clickerp_brand`).
- **Pengujian:** 3.771 uji di 48 modul lulus pada hasil gabungan. Satu di antaranya sempat kehabisan waktu saat dua jalur uji berjalan bersamaan, dan lulus saat diulang sendiri. Alurnya dicoba di layar sebagai penyetuju dan pemohon.
- **Belum selesai:** pembayaran dengan selisih yang dihapus hanya disetujui atau ditolak. Di harga khusus Inquiry, penyetuju mengubah harganya saja, belum jumlah minimumnya.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_approvals,clickerp_ai,clickerp_pi_core,clickerp_brand,clickerp_quotation,clickerp_payment_stage,clickerp_warranty`, dan mulai ulang server.

# PR_TERAKHIR — Profil perusahaan

- **`clickerp_setup` 20.0.0.2.0:** satu berkas mengisi pengaturan 43 bagian, dari identitas sampai keamanan masuk. Dibandingkan dulu, diterapkan per bagian atau sekaligus, dan bisa dikembalikan.
- **Tidak menyimpan pengaturan kedua kali.** Profil membaca dan menulis ke halaman aturan yang sudah ada. Yang disimpan hanya berkasnya dan riwayat penerapannya.
- **Hak akses:** ditulis dengan hak orang yang menyetujui. Berkasnya hanya dikelola administrator.
- **Pengaman:** kata sandi dan kunci ditolak; usulan yang datanya berubah sejak dilihat harus diperiksa lagi; nomor dokumen tidak bisa mundur; cara menilai persediaan terkunci setelah ada jurnal; tidak ada pemberitahuan yang terkirim.
- **Pemeriksa Data pelanggan dibetulkan:** pelanggan tanpa NPWP kini terhitung.
- **Pengujian:** 5.217 uji di 83 modul dijalankan di database yang dipasang dari nol. Dua di antaranya gagal karena berjalan lewat tengah malam dan membaca hari menurut UTC; ujinya dibetulkan, dan 254 uji kedua modul itu lulus. Profil contoh diterapkan ke database kosong, diterapkan ulang tanpa menggandakan apa pun, dikembalikan, lalu satu hari kerja dijalani di atasnya sampai mutasi bank dicocokkan.
- **Belum selesai:** penggajian tidak ikut profil. Isi untuk perusahaan pertama menyusul, di luar repositori.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_setup`, dan mulai ulang server.

# PR_TERAKHIR — Pemandu Persiapan

- **Modul baru `clickerp_setup` 20.0.0.1.0:** halaman yang memeriksa 41 langkah di sembilan bagian, dari identitas perusahaan sampai pencadangan. Statusnya dibaca dari data setiap kali dibuka.
- **Tidak menyimpan pengaturan sendiri.** Tombolnya membuka halaman aslinya. Yang disimpan hanya langkah yang dilewati, siapa, dan alasannya.
- **Hak akses:** administrator dan direktur melihat semuanya, manajer hanya bagiannya, dan yang lain ditolak server. Langkah yang menghalangi tidak bisa dilewati siapa pun.
- **`clickerp_guide`:** tujuan di Pengaturan kini digulir sampai terlihat, bukan hanya disorot. Berlaku untuk semua tombol petunjuk.
- **`clickerp_dashboard`:** menunya masuk kelompok Sistem di bilah samping.
- **Pengujian:** 5.198 uji lulus di database yang dipasang dari nol, dan 125 uji modul yang berubah lulus di salinan data server. Setiap pemeriksa dibuktikan dua arah: belum beres saat datanya kosong, beres sesudah diisi. Halamannya dibuka di peramban, juga selebar ponsel.
- **Belum selesai:** pemandu baru memeriksa. Mengisi pengaturannya sekaligus dari satu berkas profil perusahaan menyusul di tahap berikutnya.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_setup -u clickerp_guide,clickerp_dashboard`, dan mulai ulang server.

# PR_TERAKHIR — Mulai pakai dari database kosong

- **Gladi bersih:** ClickERP dipasang persis menurut petunjuknya, lalu satu hari kerja dijalani per peran, dari permintaan pelanggan sampai mutasi bank dicocokkan. Neraca saldonya cocok.
- **`clickerp_guide` 20.0.0.4.1:** perusahaan pertama di database baru memakai negara Indonesia dan rupiah sebelum akuntansi terpasang, jadi bagan akun dan pajaknya ikut Indonesia. Sebelumnya menjadi perusahaan Amerika.
- **`clickerp_roles` 20.0.0.46.1:** perusahaan tanpa jurnal memakai persediaan perpetual, harga pokok rata-rata, dan tanpa SMS pengiriman. Daftar Harga menyala bila mata uangnya lebih dari satu. Barang yang dibuat dari menu Penjualan dan Pembelian dilacak stoknya.
- **`clickerp_landed_cost` 20.0.0.1.2:** pilihan Nilai Persediaan di Pengaturan ▸ Inventaris. Mesin intinya punya pilihan itu, tetapi tidak menampilkannya.
- **Perusahaan yang sudah berjalan tidak berubah.** Bawaan baru hanya berlaku saat modulnya pertama kali dipasang dan belum ada jurnal.
- **Pengujian:** pemasangan dari nol diulang lima kali, dan harinya dijalani tiga kali sampai hasilnya benar. 5.170 uji di 82 modul lulus di database baru dengan bawaan ini. Di salinan data server, 43 uji `clickerp_roles` gagal, sama persis dengan versi sebelumnya, karena ditulis untuk database kosong.
- **Belum selesai:** susunan untuk server sungguhan (HTTPS, tanpa mode pengembangan), dan tempat cadangan kedua.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_guide,clickerp_landed_cost,clickerp_roles`, dan mulai ulang server.

# PR_TERAKHIR — Penjelasan tindakan sebelum tombolnya ditekan

- **`clickerp_guide` 20.0.0.4.0:** katalog `action_info.py` di tiap modul mengisi tooltip dan dialog konfirmasi. Tujuan, akibat, cara mengoreksi, dan risikonya ditulis sekali.
- **1.162 tindakan dijelaskan**, dari 53. 265 di antaranya ditanyakan dulu, 21 hanya pada keadaan tertentu, dan 123 menghitung angka dokumennya. [Auditnya](docs/ux/CONTEXTUAL_ACTION_INTELLIGENCE_AUDIT.md).
- **Dialog bukan pengaman baru.** Hak akses, syarat, dan logika bisnis tidak berubah; yang tidak berhak tetap ditolak server.
- **Supaya tidak lelah ditanya:** hanya tindakan berdampak besar yang ditanyakan, tiap orang bisa mematikannya per tindakan, dan administrator bisa membatasinya untuk yang tidak bisa dibatalkan.
- **Hapus, Arsipkan, dan menu Tindakan** menyebut jumlah, nama, dan data yang ikut terhapus. Tindakan kritis untuk banyak data harus dicentang dulu.
- **Komponen layar:** Barcode, Shop Floor, rekonsiliasi bank, kampanye, dan jadwal kerja memakai dialog yang sama. Tombol ikonnya kini punya nama.
- **Konfirmasi lama yang keliru dibetulkan**, misalnya validasi slip gaji yang disebut tidak bisa diubah lagi.
- **Penjaga:** `python3 scripts/check_action_explanations.py`.
- **Pengujian:** 5.160 uji di 82 modul lulus di database yang dipasang dari nol, dan 435 uji lulus di salinan data server. Isi dialog untuk pesanan, stok, faktur, pembayaran, dan produksi dibandingkan dengan hasilnya.
- **Belum selesai:**
  - 85 tombol modul bawaan yang jarang dipakai belum dijelaskan, misalnya gamifikasi dan SMS massal.
  - 30 tindakan belum punya dokumen di data uji, jadi angkanya baru diuji dengan dokumen kosong.
  - Tiga uji peramban `clickerp_theme` (akses channel) gagal sejak sebelum perubahan ini.
  - Skrip penjaganya belum berjalan di CI, karena CI yang ada hanya membangun situs tutorial.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_guide,clickerp_knowledge,clickerp_mrp_mps,clickerp_mrp_shopfloor,clickerp_mrp_planning`, dan mulai ulang server. Modul lain yang berubah ikut diperbarui.

# PR_TERAKHIR — Layar Produksi dan Pergerakan Barang terbuka lagi

- **`clickerp_serial` 20.0.0.1.1:** isian pelacakan di produksi dan pergerakan barang mengambil pilihannya dari produk dengan cara yang benar. Sebelumnya server menolak saat layarnya meminta keterangan isian itu, sehingga daftar dan formulirnya tidak terbuka.
- **Mengapa lolos:** uji tampilan yang ada menyusun layarnya, tetapi tidak meminta keterangan isiannya. Sekarang semua isian di semua model diuji.
- **Pengujian:** ujinya gagal dulu di salinan data server, lalu 82 uji lulus sesudah dibetulkan. Kedua layar juga dibuka di peramban.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_serial`, dan mulai ulang server. Tidak ada data yang berubah.

# PR_TERAKHIR — Petunjuk yang bisa diklik

- **`clickerp_guide` 20.0.0.3.0:** `guide_error`, `settings_error`, `guide_note`, dan `guide_toast` membawa tombol ke tujuannya. Galatnya tetap turunan `UserError`, jadi impor, API, dan pekerjaan terjadwal tidak berubah.
- **Pengenal jalur menu:** "A ▸ B ▸ C" di dialog, banner, layar kosong, pemberitahuan, dan jawaban Asisten AI menjadi tombol bila menunya ada dan boleh dibuka pembacanya. Yang meragukan tidak diberi tombol.
- **Hak akses tidak berubah.** Yang diperiksa hak model, aturan rekaman, grup aksi, dan menunya sampai ke aplikasinya.
- **Minta Bantuan** memakai aktivitas bawaan. Isinya ditandatangani server, jadi tidak bisa ditulis ulang dari peramban.
- **Atribut Spesifikasi:** galatnya menyebut kategorinya, dan daftarnya tersaring untuk kategori produk itu.
- **Audit 120 modul:** 126 petunjuk tanpa tombol dan 13 jalur yang tidak ada, sekarang nol. [Rinciannya](docs/ux/ACTIONABLE_GUIDANCE_AUDIT.md).
- **Penjaga:** `python3 scripts/check_actionable_guidance.py`, dengan pengecualian yang wajib beralasan.
- **Pengujian:** 5.088 uji di 81 modul. Tujuh gagal: dua kesalahan perubahan ini, empat uji yang mencocokkan kalimat lama, dan satu uji kurs yang bergantung pada isi database. Semuanya dibetulkan dan lulus saat diulang. Dipasang di salinan data tanpa galat dan tanpa mengubah jumlah data.
- **Belum selesai:**
  - Alasan hambatan produksi belum punya layar, jadi galatnya tetap tanpa tombol.
  - Tooltip bantuan isian tidak bisa memuat tombol. Empat isian yang penting diberi kalimat bertombol di bawahnya.
  - Skrip penjaganya belum berjalan di CI, karena CI yang ada hanya membangun situs tutorial.
  - Tiga uji peramban `clickerp_theme` (akses channel) gagal sejak sebelum perubahan ini.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_guide,clickerp_account_closing,clickerp_appraisals,clickerp_approvals,clickerp_plm`, dan mulai ulang server. Modul yang bergantung padanya ikut diperbarui.

# PR_TERAKHIR — ClickPublish: foto, galeri, brosur berfoto, dan satu kalender

- **`clickerp_pi_creative` 20.0.0.4.0:** foto aset yang disetujui mengisi foto utama produk, dan asalnya dicatat. Galeri dibaca dari Pustaka Aset; yang disimpan hanya urutannya.
- **PDF brosur dan katalog** ditulis ulang dengan tiga tata letak. Identitasnya dari Format Penawaran, dan hurufnya memuat simbol teknis.
- **`clickerp_publish` 20.0.0.2.0:** satu kalender baca-saja yang hak bacanya mengikuti dokumen asalnya, dan pilihan pengisian foto per perusahaan.
- **Foto buatan orang** tidak ditimpa tanpa bertanya, dan salinannya disimpan di pesan produk.
- **Tidak ada pengisian massal saat pembaruan.** Manajer Kreatif menjalankannya dari Pengaturan ClickPublish.
- **Pengujian:** 2.673 uji di 36 modul. Satu gagal, yaitu laporan halaman situs yang salah tanggal sebelum pukul 07.00 WIB; cacat lama itu dibetulkan dan diberi uji. Dipasang di database bersih dan di salinan data, tanpa galat dan tanpa mengubah jumlah data.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_pi_creative,clickerp_publish,clickerp_quotation,clickerp_product_dedupe,clickerp_website_crm,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — ClickPublish: permintaan layanan, kesiapan produk, dan penerbitan yang terjaga

- **Modul baru `clickerp_publish`:** memperluas permintaan Studio Kreatif dan membaca konten serta publikasi yang ada. Tidak ada mesin kedua untuk aset, persetujuan, atau konten.
- **Persetujuan konten** mengikat website, kata kunci, dan versi aset. Versi lama tetap sah lewat patokan saat migrasi.
- **Larangan tampil** diperiksa di semua jalan penerbitan. Halaman yang telanjur tayang diminta ditarik.
- **`pi.url.history`** menyimpan alamat lama. Calon pengalihan dihitung saat dibaca, tanpa putaran.
- **Isian sistem** (status, persetujuan, verifikasi) tidak bisa disusupkan lewat nilai bawaan layar. Alatnya `sealed()` di `clickerp_pi_core`.
- **Kesiapan produk** ditandai saat datanya berubah dan dihitung cron. Perubahan saat hitungan berjalan tidak hilang.
- **Kotak tombol formulir** (`clickerp_dashboard`) diukur dari ruang yang ada.
- **Pengujian:** 3.345 uji di 53 modul lulus. Dipasang di database bersih berisi 119 modul dan di salinan data, tanpa galat dan tanpa mengubah jumlah data. Kesiapan 2.592 produk dihitung dalam satu detik.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_publish -u clickerp_pi_core,clickerp_documents,clickerp_pi_dossier,clickerp_pi_content,clickerp_pi_creative,clickerp_pi_inquiry,clickerp_product_dedupe,clickerp_dashboard,clickerp_theme,clickerp_roles,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Kontribusi penjualan, profil kontak, jaminan tender, titip jual, dan garansi

- **Empat modul baru:** `clickerp_sales_attribution`, `clickerp_contact_profile`, `clickerp_tender_bond`, dan `clickerp_consignment`. Diperbarui: `clickerp_warranty`, `clickerp_helpdesk`, `clickerp_helpdesk_stock`, `clickerp_hcm_commission`, dan `clickerp_pi_dossier`.
- **Kontribusi** membaca riwayat yang sudah ada dan mengisi pembagian komisi yang sudah ada. Yang memutuskan tidak ikut menerima bagian, dan komisi yang terkunci tidak disentuh.
- **Titip jual** memakai pemilik stok dan lokasi bawaan, tanpa mutasi kedua. Tiap pengiriman ditagihkan satu kali, dijaga kunci dan batas unik. Pokok yang terlanjur dibukukan dikoreksi saat barang pemasok keluar.
- **Jaminan** menyiapkan draf jurnal biasa. Jurnal yang dibalik dianggap belum pernah dibukukan.
- **Biaya garansi** dibaca dari stok dan pembukuan. Tidak ada jurnal baru.
- **Privasi:** catatan internal, data garansi, dan pencarian nomor seri tidak bisa dibaca akun portal.
- **Bawaannya mati:** titip jual, portal alat pelanggan, penerima dokumen menurut peran, dan ketentuan garansi di penawaran.
- **Pengujian:** 3.920 uji di sekitar 60 modul dijalankan. Satu gagal, yaitu tombol Klaim Garansi di layar varian; sudah diperbaiki dan lulus saat diulang. Dipasang di database bersih berisi 118 modul dan di salinan data, tanpa galat dan tanpa mengubah jumlah data.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_sales_attribution,clickerp_contact_profile,clickerp_tender_bond,clickerp_consignment -u clickerp_hcm_commission,clickerp_helpdesk,clickerp_helpdesk_stock,clickerp_warranty,clickerp_pi_dossier,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Pembagian prospek, mode bayangan

- **`clickerp_sales_allocation` 20.0.0.2.0:** pekerjaan terjadwal menghitung usulan sekitar satu menit setelah Inquiry masuk. Pembuatan Inquiry tidak menunggu dan tidak bisa gagal karenanya.
- **Antrean berjatah,** bukan acakan. Tiap usulan menyimpan semua calon, faktor, sebab ditolak, jatah sebelum dan sesudah, dan isi aturannya. Satu Inquiry satu usulan, dijaga kunci dan batas unik.
- **Tidak dibagi:** pelanggan terlindungi, yang sedang dilayani, dan permintaan proyek yang sudah ada PJ-nya. Simulasi memakai aturan yang sama.
- **Simulasi hanya membaca.** Beban masa lalu diperkirakan dari jumlah peluang yang terbuka saat itu.
- **Ketua tim** bawaannya tidak ikut menerima prospek, juga di database yang sudah berjalan.
- **Pengujian:** 97 uji untuk modul ini dan 2.163 uji di 29 modul terkait lulus. Dipasang di database bersih dan di salinan data tanpa mengubah jumlah data atau penanggung jawab mana pun. Simulasi 6.700 Inquiry selesai dalam dua detik.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_sales_allocation,clickerp_dropship,clickerp_help`, dan mulai ulang server. Mode bayangan langsung menyala; matikan di CRM ▸ Konfigurasi ▸ Performa dan Beban Sales.

# PR_TERAKHIR — Performa dan beban sales

- **Modul baru `clickerp_sales_allocation`:** hanya mengukur dan menampilkan. Omzet dan targetnya dari mesin Laporan Penjualan, jam kerja dan cutinya dari Kinerja Kerja, jadi tidak ada angka kedua.
- **Indeks** memakai jendela 30 dan 90 hari, perataan sampel kecil, dan pembanding prospek sejenis. Tiap hasil menyimpan versi dan isi rumusnya, dan tidak bisa diubah orang.
- **Keadilan:** cuti, prospek alihan, dan balasan yang tidak tercatat tidak dihitung sebagai kegagalan. Pola yang tidak biasa hanya ditandai untuk manajer.
- **Beban** dihitung per urusan pelanggan, bukan per dokumen. Kapasitas penuh belajar dari beban tim, paling banyak berubah 5% per malam.
- **`mail.activity.missed_on`** mencatat tenggat yang sudah lewat saat tanggalnya digeser.
- **Pengujian:** 40 uji untuk modul ini dan 1.952 uji di 24 modul lain lulus. Dipasang di database bersih dan di salinan data, tanpa mengubah jumlah data yang ada. Seluruh indeks dihitung dalam 11 detik.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_sales_allocation -u clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Proyek Pasar

- **Modul baru `clickerp_market_project`:** proyek, paket, pihak terkait, dan bukti sebelum pembelinya diketahui. Bukan proyek pelaksanaan. Penemunya memakai kunci pencatat pertama dari `clickerp_ownership`.
- **Pencocokan** dihitung dari teks tanpa AI dan selalu menyebut sebabnya. Tidak ada yang ditautkan atau digabung tanpa keputusan orang.
- **Verifikasi dan pergantian PJ** diputuskan orang yang tidak terlibat. Sales lain hanya melihat nama, tahap, dan pemegangnya.
- **Perlindungan pelanggan:** penjual proyek terverifikasi boleh menawari pihak proyek yang disetujui manajer, dan penawarannya tetap tercatat.
- **Pemasangan:** `-i clickerp_market_project -u clickerp_roles,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Kartu garansi, kirim langsung, dan pinjaman demo

- **Modul baru `clickerp_warranty`:** memperluas alat pelanggan yang sudah ada (`clickerp.customer.unit`), bukan daftar kedua. Garansinya memakai hitungan yang sama dengan tiket. Perpanjangan ikut saat baris dipecah, alat kembali dari servis, dan unit diganti.
- **Modul baru `clickerp_dropship`:** memakai rute dan jenis operasi kirim langsung bawaan. Yang ditambahkan: pilihan di baris penawaran, status di pesanan, dan pencatatan terima oleh Pembelian. Penahan DP dan pelunasan ikut berlaku.
- **Modul baru `clickerp_demo_loan`:** unitnya pindah ke lokasi internal, jadi tetap persediaan perusahaan. Transfer balik dan penjualannya memakai nomor seri pinjaman itu sendiri.
- **Sinkron alat pelanggan** dibuat bertahap. Satu kiriman yang bermasalah dilewati dan dicatat, tidak menggagalkan sisanya.
- **Pengujian:** pemasangan 113 modul dari nol tanpa galat, 2.706 uji di 40 modul, ditambah gladi di salinan data dengan jumlah data yang sama sebelum dan sesudahnya. Pengisian 9.480 kartu garansi pertama selesai dalam 9 detik.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_warranty,clickerp_dropship,clickerp_demo_loan -u clickerp_customer_calibration,clickerp_sale_control,clickerp_payment_stage,clickerp_order_supply,clickerp_roles,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Perlindungan dan pergantian PJ pelanggan

- **Modul baru `clickerp_customer_protection`:** PJ tetap `res.partner.user_id`. Yang baru hanya alasan dan masa berlakunya, dihitung ulang dari penawaran, pesanan, dan faktur, jadi aman dijalankan berkali-kali. Yang berakhir tidak dihapus.
- **Pergantian PJ** memakai mesin persetujuan yang ada. Pengaju, PJ lama, dan calon PJ tidak bisa memutuskan. Penggantian lewat induk perusahaan, penggabungan kontak, dan Insights mengikuti aturan yang sama.
- **`clickerp_ownership`:** `account.move.sold_by_user_id` menyimpan penjual asal saat faktur dialihkan karena keluar kerja. Laporan Penjualan dan komisi membacanya; piutang tetap mengikuti penagihnya.
- **Bawaannya aman:** penawaran ke pelanggan sales lain hanya diperingatkan, dan PJ-nya sendiri tidak melihat langkah tambahan.
- **Uji:** 2.112 uji lulus, ditambah pemasangan 109 modul dari nol dan gladi di salinan data server: jumlah data dan PJ setiap pelanggan tidak berubah.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_customer_protection -u clickerp_ownership,clickerp_sales_marketing_report,clickerp_hcm_commission,clickerp_insights,clickerp_roles,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Enam hal sebelum dipakai sehari-hari

- **`clickerp_partner_dedupe`:** nomor dan email lain disimpan di alias kontak yang sudah ada, kini dengan kegunaannya. Email masuk dari alamat kedua dikenali, dan kolom berisi beberapa alamat memakai alamat pertamanya, sama seperti bawaannya.
- **`clickerp_wa_hub`:** memakai nomor WhatsApp kontak lebih dulu. Permintaan berhenti dari satu nomor berlaku untuk semua nomor kontak itu.
- **`clickerp_quotation`:** kolom Harga Terakhir dibaca dari pesanan terkonfirmasi dengan hak pembacanya sendiri, tanpa tabel baru.
- **`clickerp_sale_control`:** kode pelanggan memakai kolom Referensi dan `ir.sequence` bawaan. Bawaannya mati, dan polanya ditebak dari kode yang sudah ada.
- **Modul baru `clickerp_purchase_print`:** surat order pembelian dan permintaan penawaran memakai identitas dari Format Penawaran.
- **`clickerp_helpdesk_stock`:** garansi dimulai dari penjualannya, bukan dari kiriman kembali setelah servis. Tiket yang sudah ditutup tidak dihitung ulang.
- **Ikut dibetulkan:** Manajer Penjualan dan Manajer Keuangan ditolak saat membuka menu Kendali Penjualan dan Kendali Keuangan, dan Direktur saat membuka daftar penerimaan barang. Kini ada uji yang membuka setiap menu untuk setiap peran.
- **Uji:** 2.244 uji di 30 modul terkait lulus, ditambah pemasangan 108 modul dari nol dan gladi di salinan data server. Garansi pada tiket yang sudah ada tidak berubah.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_purchase_print -u clickerp_partner_dedupe,clickerp_wa_hub,clickerp_quotation,clickerp_sale_control,clickerp_pi_dossier,clickerp_helpdesk_stock,clickerp_finance_control,clickerp_barcode,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Persetujuan yang bisa diubah dan termin bertahap

- **`clickerp_quotation`, `clickerp_sale_control`:** pengajuan menyimpan yang diminta dan yang disetujui secara terpisah. Penyetuju mengubah yang kedua di layar pengajuan atau di halaman Persetujuan, dan haknya diperiksa di barisnya. Bukti harga (`pi.price.override`) kini berlaku untuk rentang jumlah, bukan satu jumlah persis.
- **Setelah dikonfirmasi** syarat yang ditetapkan penyetuju tetap mengikat walau standarnya lebih longgar, dan persetujuan termin yang baru menggantikan yang lama.
- **Lokasi siap jual:** tanda di `stock.location`, dibaca lewat konteks `sale_ready_only` oleh status penawaran, reservasi pengiriman pelanggan, dan perkiraan kekurangan untuk Pembelian. Produksi dan mutasi tidak berubah.
- **Modul baru `clickerp_payment_stage`:** kejadian ditulis di baris termin pembayaran yang sudah ada, dan tahapnya disimpan di pesanan saat dikonfirmasi. Sudah ditagih dan sudah dibayar tetap dibaca dari faktur, tanpa catatan uang kedua. Fakturnya lewat pembuat faktur bawaan.
- **Bawaannya aman:** pengiriman hanya diperingatkan, pesan ke pelanggan dikirim petugas, dan hari indent dihitung sejak konfirmasi. Semuanya diatur di Kendali Penjualan.
- **Uji:** 2.244 uji di 30 modul terkait lulus, ditambah pemasangan 108 modul dari nol dan gladi di salinan data server dengan jumlah data yang sama.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_payment_stage -u clickerp_pi_pricing,clickerp_quotation,clickerp_sale_control,clickerp_order_supply,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Log perubahan dan jadwal pembayaran

- **Modul baru `clickerp_change_log`:** kait di dasar semua model mencatat perubahan, penghapusan, dan ekspor data yang ada di daftar **Data yang Dicatat**. Beberapa penyimpanan dalam satu transaksi menjadi satu catatan, dan simpan tanpa perubahan tidak dicatat.
- **Catatannya hanya bertambah:** pemicu database menolak perubahan dan penghapusan, isinya disegel berantai tiap 10 menit, lalu disalin ke berkas di folder data. Pemeriksaan harian membandingkan keduanya.
- **`tools/cadangkan.sh`** ikut menyalin berkas itu dan tidak menimpa salinan lama yang isinya berbeda.
- **`clickerp_roles`:** Direktur, Manajer Keuangan, dan Auditor membaca log. Auditor tidak melihat catatan tentang karyawan.
- **`clickerp_cash_forecast`:** Jadwal Pembayaran memakai rencana yang sama dengan Prakiraan Arus Kas (`clickerp.cash.change`), jadi tidak ada tanggal ganda. Pengeluaran Rutin bisa menyiapkan draf tagihannya, dan tagihan yang dicatat orang ditautkan satu lawan satu.
- **`clickerp_account_reports`, `clickerp_purchase_match`:** cetakan Bukti Jurnal, serta jumlah dengan huruf di bukti pembayaran dan order pembelian, memakai sakelar bawaan di perusahaan.
- **Hasil tes:** 1.595 tes dalam dua lajur di database yang dipasang dari nol dengan 105 modul, mencakup `clickerp_roles` seluruhnya. Satu gagal, di `clickerp_hcm` yang tidak diubah: tesnya membandingkan tanggal WIB dengan UTC, jadi gagal bila dijalankan antara pukul 00.00 dan 07.00.
- **Dicoba di layar** dengan salinan data server: rincian log, jadwal, pemindahan tanggal, draf tagihan rutin, empat cetakan, dan hak Manajer Keuangan, Direktur, Auditor, serta Sales. Percobaan ini menemukan rincian log yang gagal dibuka dan Auditor yang tertolak; keduanya diperbaiki. Pemasangannya dilatih di salinan itu, dan jumlah datanya sama.
- **Beban:** menyimpan data yang dicatat tidak terasa lebih lambat di salinan server (2,0 dibanding 1,8 detik untuk 100 kontak).
- **Tinjauan terpisah:** dua peninjau, 35 temuan. Yang nyata diperbaiki beserta tesnya; batas yang tersisa tertulis di panduannya.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_change_log -u clickerp_roles,clickerp_cash_forecast,clickerp_account_reports,clickerp_purchase_match,clickerp_help`, dan mulai ulang server. Mulai ulang juga wadah pencadangan supaya salinan lognya ikut.

# PR_TERAKHIR — Kendali uang

- **Modul baru `clickerp_finance_control`:** satu halaman untuk persetujuan pembayaran keluar, jurnal manual, nota kredit, dan jejak audit. Nilainya disimpan di Gerbang Persetujuan dan di perusahaan, jadi tidak ada pengaturan ganda. Bawaannya mati.
- **Penjaganya di titik posting,** bukan di tombol. Pembayaran, jurnalnya, dan status yang ditulis langsung lewat API melewati pemeriksaan yang sama, dan jurnal pembayaran dicocokkan dengan nilai yang disetujui.
- **Jurnal manual** dikenali dari asal isinya: disimpan langsung dari formulir, impor, program lain, atau usulan AI. Jurnal yang dibuat fitur aplikasi lewat tombol atau penjadwal tidak ditahan.
- **`clickerp_approvals`:** satu transaksi bisa punya beberapa gerbang (`scope`), cabang mengikuti induknya, dan subjek permintaan bisa ditentukan dokumennya.
- **`clickerp_roles`:** penggabungan order yang dipecah menjadi mixin `clickerp.approval.window` dan dipakai juga oleh pembayaran. Persetujuan batch kini terikat ke pembayaran di dalamnya.
- **`clickerp_sale_control`:** batas kredit memakai kolom dan hitungan bawaan di kontak, dengan pilihan tidak diperiksa, memperingatkan, atau menahan.
- **Ikut diperbaiki:** 25 tombol dan kotak tempel di layar varian produk yang galat; mengembalikan pinjaman, slip gaji, dan pembayaran ke draf saat jejak audit terbatas menyala.
- **Hasil tes:** 1.640 tes lulus dalam dua lajur, mencakup modul ini (69 tes) dan `clickerp_roles` seluruhnya; lajur keuangan dijalankan dengan jejak audit terbatas menyala.
- **Dicoba di layar** dengan salinan data server: menyalakan kendali, membayar satu dan beberapa tagihan, menyetujui, mengonfirmasi, jurnal manual, dan penawaran yang melewati batas kredit. Pemasangannya dilatih di salinan itu; jumlah datanya sama. Semua modul juga dipasang dari nol.
- **Tinjauan terpisah, dua putaran:** 8 jalan memutar yang kritis dan 17 masalah lain ditemukan. Yang nyata diperbaiki beserta tesnya. Point of Sale tidak dipasang, jadi belum didukung dan tertulis di batasannya.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_finance_control -u clickerp_approvals,clickerp_payment_batch,clickerp_roles,clickerp_sale_control,clickerp_account_loan,clickerp_payroll,clickerp_pi_core,clickerp_help`, dan mulai ulang server. Nyalakan kendalinya setelah penyetujunya dipastikan.

# PR_TERAKHIR — Packing list Pembelian (Pasokan Pesanan, tahap 2)

- **`clickerp_order_supply`:** packing list memakai `stock.picking.batch`. Isinya penerimaan PO yang dipecah sebanyak yang dikirim; tidak ada catatan stok kedua. Rancangannya di [docs/rancangan/pasokan-pesanan.md](docs/rancangan/pasokan-pesanan.md).
- **Keanggotaan** disimpan di `stock.picking.packing_list_id` dan hanya ditulis sistem.
- **Tanggal:** barang di packing list memakai perkiraan tibanya. Janji pemasok di PO tidak ikut berubah, dan sebaliknya.
- **Status sales** mendapat **Dalam pengiriman**, tanpa pemasok, nomor PO, nomor packing list, maupun resi.
- **Hak:** Pembelian menyusun, Gudang menerima, Direktur melihat. Pembelian mendapat hak baca dan ubah atas batch bertanda packing list saja.
- **`clickerp_landed_cost`:** satu dokumen biaya impor untuk beberapa penerimaan sekaligus.
- **Hasil tes:** 124 tes modul ini, dan 1.314 tes di uji luas yang mencakup `clickerp_roles` seluruhnya serta modul gudang, mutu, pembelian, dan penjualan. Semua tes ClickERP lulus. Sejumlah tes bawaan `purchase_stock` gagal di database yang memuat semua modul, karena bertabrakan dengan aturan ClickERP yang sudah ada (tagihan ganda, barang melebihi pesanan, kategori baru, harga beli tertutup) atau karena bahasanya Indonesia.
- **Dicoba di layar** dengan salinan data server: Pembelian menyusun satu packing list dari dua PO, mengisi tanggalnya, sales melihat statusnya, dan Gudang menerima semuanya sekali klik. Pemasangannya dilatih di salinan itu; jumlah data, stok, dan jurnalnya sama.
- **Tinjauan terpisah:** menemukan dua masalah kritis, sembilan penting, dan tiga kecil. Semuanya diperbaiki beserta tesnya di `tests/test_packing_review.py`. Salah satunya ada di `clickerp_barcode`: PO yang tidak dipindai ikut tercatat diterima bila satu batch divalidasi dari layar pindai.
- **Ikut diperbaiki, `clickerp_roles`:** pemasangan dari nol gagal karena tampilan masa berlaku akun dimuat sebelum tampilan induknya. Semua modul sudah dipasang dari nol di database kosong untuk memastikannya.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_order_supply,clickerp_landed_cost,clickerp_barcode,clickerp_roles,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Keamanan masuk

- **Modul baru `clickerp_login_security`.** Kode masuk, batas waktu, dan panjang kata sandi memakai modul inti `auth_totp_mail`, `auth_timeout`, dan `auth_password_policy`. Nilainya tetap disimpan di tempat yang dibaca inti.
- **Bawaannya mati.** Panjang kata sandi bawaan inti (8) dinolkan hanya bila baru dibuat oleh pemasangan ini.
- **Kode wajib tanpa jalan email** tidak mengunci orangnya: dialog di layar menahan sampai aplikasinya disiapkan. Penahanan ini di sisi peramban; kunci API tetap diwajibkan untuk program lain.
- **Kata sandi lama yang lemah** ditandai saat masuk. Kata sandinya tidak disimpan.
- **Hasil tes:** 31 tes modul ini dan 620 tes di database bersih lulus, mencakup `clickerp_roles` seluruhnya serta modul masuk bawaan. Dua tes bawaan `auth_totp_mail` gagal bila bahasanya Indonesia karena mencocokkan judul email berbahasa Inggris; tanpa modul ini pun gagal.
- **Dicoba di layar** dengan salinan data server: menyalakan aturan, menyiapkan kode, masuk dengan kode, layar terkunci dan dibuka lagi, ukuran ponsel, serta pemulihan ponsel hilang lewat perintah di panduan. Pemasangannya dilatih di salinan itu; jumlah datanya tidak berubah.
- **Tinjauan terpisah** menemukan tujuh masalah penting dan empat kecil. Semuanya diperbaiki, yang bisa diuji beserta tesnya.
- **Belum diuji:** kode lewat email sampai ke kotak masuk sungguhan, dan passkey.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_login_security -u clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Gabung lead dan nomor cabang pajak

- **Gabung lead (`clickerp_pi_inquiry`):** Inquiry dipindahkan ke lead yang tersisa sebelum lead lain dihapus, juga bila penggabungnya tidak punya hak Inquiry.
- **NITKU (`clickerp_partner_dedupe`):** `nitku_code` tidak lagi disimpan sendiri. Kolomnya menampilkan dan mengisi identitas TKU bawaan, sumber yang dibaca e-Faktur. NITKU yang tidak cocok dengan NPWP ditolak. Isian lama dipindahkan saat pembaruan.
- **e-Faktur (`clickerp_l10n_id_tax`):** nomor pembeli mengikuti kontak di faktur, seperti nama dan alamatnya. Kolom NITKU di ekspor Masa PPN juga. TKU harus 6 digit.
- **`tools/periksa_readme.py`** memeriksa peta modul tutorial, karena modul yang belum dipetakan menggagalkan penerbitan situsnya di GitHub.
- **Hasil tes:** 881 tes di dua database, mencakup `clickerp_roles` seluruhnya serta modul kontak, pajak, dan Inquiry, ditambah 52 tes di database kecil yang memuat semua tes e-Faktur bawaan. Enam kegagalan berasal dari susunan modul di database uji; semuanya lulus saat diulang dengan susunan yang sesuai.
- **Dicoba di salinan data server:** pembaruannya tanpa galat; dua lead digabung beserta dua Inquiry dan dua penawarannya; faktur atas nama cabang bernomor `000007`, sedangkan kantor pusat tetap `000000`. Belum dicoba lewat layar.
- **Belum diuji:** mengunggah berkas cabang ke Coretax.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_partner_dedupe,clickerp_l10n_id_tax,clickerp_pi_inquiry,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Nomor seri

- **Modul baru `clickerp_serial`.** Nomor, telusur, dan nilai persediaannya memakai mesin stok bawaan. Rancangannya di [docs/rancangan/nomor-seri.md](docs/rancangan/nomor-seri.md).
- **Bawaannya mati.** Setelah dipasang tidak ada yang berubah sampai Manajer Gudang mengklik **Mulai**. Setelah itu dokumen yang belum selesai ikut diminta nomornya.
- **Kapan diminta** diatur per jenis operasi, dan **barang apa** per kategori atau produk. Keduanya bisa diubah kapan saja.
- **Penukaran nomor:** bila petugas mengambil unit yang disisihkan mesin untuk dokumen lain, keduanya bertukar nomor. Jumlah dan isian dokumen lain tidak berubah.
- **Yang ikut disesuaikan:** produksi tidak lagi membuat nomor karangan untuk barang yang nomornya tidak diminta; perbaikan, pembuangan, bongkar, dan hitung stok tidak tertahan.
- **`clickerp_barcode`:** nomor hanya diminta bila jenis operasinya meminta. **`clickerp_customer_calibration`:** tiket juga mencari nomor di Alat Pelanggan.
- **Hasil tes:** 1.485 tes di dua database bersih lulus, mencakup `clickerp_roles` seluruhnya dan modul gudang, mutu, produksi, perbaikan, penjualan, serta layanan.
- **Dicoba di layar** dengan salinan data server dan akun Manajer Gudang serta Staf Gudang: pengaturan, memulai, mengisi nomor di pengiriman, dan memindai dengan ukuran layar ponsel. Pemasangannya juga dilatih di salinan itu; jumlah datanya tidak berubah.
- **Tinjauan terpisah** dua putaran menemukan enam masalah kritis dan enam belas penting. Semuanya diperbaiki, masing-masing dengan tes di `tests/test_review.py`.
- **Belum diuji:** pemindai fisik dan data nyata di luar simulasi.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_serial -u clickerp_barcode,clickerp_customer_calibration,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Tautan dokumen

- **Modul baru `clickerp_doc_links`.** Nomor di kolom teks dicocokkan persis dengan 29 jenis dokumen saat ditampilkan, lalu disaring dengan hak pembacanya. Tidak ada data yang diubah.
- **Dipasang otomatis** di formulir dan daftar lewat `_get_view`, jadi tampilan baru ikut mendapatkannya. Daftar kolomnya di `models/doc_link.py`.
- **Penguncian di layar:** nomor yang ditulis sistem atau yang dokumennya sudah berjalan tidak bisa diketik ulang.
- **Formulir yang sebelumnya gagal terbuka (`clickerp_roles`, `clickerp_approvals`):** pesanan untuk Gudang dan Produksi, order pembelian untuk Gudang, order produksi untuk Penjualan, dan tagihan dari pengeluaran karyawan untuk Pembelian.
- **Harga jual** tidak tampil di formulir pesanan bagi Gudang dan Produksi.
- **Log pindai barcode** menyebut nama dokumennya, bukan nama teknis dan nomor id.
- **Hasil tes:** 1.383 dari 1.384 tes lulus, mencakup `clickerp_roles` seluruhnya dan modul yang bersinggungan. Yang gagal `test_11_old_payment_does_not_confirm`, karena database ujinya tanpa metode pembayaran.
- **Dicoba di layar** dengan salinan data simulasi dan akun Administrator, Penjualan, Pembelian, Gudang, dan Akuntan. Di salinan yang sama, 264 pembukaan dokumen oleh semua peran berhasil tanpa galat.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_doc_links -u clickerp_roles,clickerp_approvals,clickerp_barcode,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Pasokan Pesanan, tahap 1

- **Modul baru `clickerp_order_supply`.** Memakai kaitan stok bawaan antara penerimaan dan pengiriman (`move_dest_ids`); tidak ada tabel kaitan, gerakan stok, atau jurnal sendiri. Rancangannya di [docs/rancangan/pasokan-pesanan.md](docs/rancangan/pasokan-pesanan.md).
- **Sales:** kolom **Pasokan** di pesanan dan halaman **Barang Pesanan**. Kolomnya hanya ditulis sistem.
- **Pembelian:** **Kebutuhan Pesanan**, **Stok Sudah Ada**, kolom **Untuk Pesanan**, dan tombol **Atur Alokasi** di PO.
- **Pengaman:** membatalkan PO, penerimaan, atau sisanya tidak membatalkan pengiriman pelanggan. Jumlah pesanan atau PO yang berubah melepas lalu mengaitkan ulang, juga setelah barangnya datang atau terkirim sebagian.
- **Hak akses yang berubah:** alokasi hanya untuk Pembelian. Gudang dan Direktur melihat saja; sales ditolak. Gudang bisa diizinkan lewat pengaturan.
- **Hasil tes:** 1.232 dari 1.233 tes modul ini, `clickerp_roles`, dan modul yang bersinggungan lulus di database baru. Yang gagal `test_11_old_payment_does_not_confirm`, karena database ujinya tanpa metode pembayaran. Di salinan data simulasi, nilai stok dan jurnal sama persis sebelum dan sesudah 138 kaitan dibuat.
- **Dicoba di layar** dengan salinan data simulasi dan akun Staf Penjualan, Staf Pembelian, Staf Gudang, Direktur, dan Administrator, termasuk lebar layar ponsel.
- **Tinjauan terpisah** menemukan empat masalah kritis dan tujuh penting. Semuanya diperbaiki, masing-masing dengan tes di `tests/test_review.py`.
- **Dua pembeli yang mengklik bersamaan** diuji dengan dua koneksi: hanya satu PO terbentuk.
- **Belum diuji:** data nyata di luar simulasi.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_order_supply -u clickerp_help`, mulai ulang server, dan jalankan **Kaitkan PO Berjalan** sekali.

# PR_TERAKHIR — Tujuh celah kendali

- **Tutup buku (`clickerp_account_closing`).** Penguncian tahunan mengulang pemeriksaannya. Entri penutup atau entri lain yang masih draf menahannya. Tanpa entri penutup, jendela konfirmasi tampil lebih dulu.
- **Persetujuan (`clickerp_approvals`).** **Tolak** membuka jendela alasan. Pengajuan diskon, harga, dan syarat khusus tetap memakai **Catatan Keputusan**-nya. Perubahan gerbang dan daftar penyetuju dicatat di riwayat **Kategori Persetujuan**, dan para penyetujunya dikabari.
- **Kendali penjualan (`clickerp_sale_control`).** Perubahan termin dan DP standar pelanggan masuk riwayat kontaknya.
- **Perubahan resep (`clickerp_plm`).** Pilihan penyetuju hanya berisi orang yang bisa membuka ECO. Peringatan tampil bila semua yang ditunjuk kehilangan haknya.
- **Hitung stok (`clickerp_barcode`).** Penghitung dan waktunya tercatat di barisnya, dan namanya di riwayat stok. Staf hanya bisa membuang hitungannya sendiri; manajer gudang dan Administrator Barcode bisa semuanya.
- **Retur (`clickerp_return_claim`).** **Retur ke Pemasok** mengambil barang yang dikarantina saat kembali dari pelanggan. Kekurangannya diambil dari stok.
- **Perilaku yang berubah:** `action_refuse` tanpa alasan membuka jendela dan tidak menolak. Kode yang memanggilnya perlu mengirim alasan.
- **Hak akses tidak berubah,** kecuali pembatasan **Buang** di atas.
- **Hasil tes:** 1.457 dari 1.459 tes lulus setelah digabung dengan master terbaru. Dua yang gagal sudah ada sebelumnya: `test_reminder_when_nobody_answers` (hanya gagal antara 00.00 dan 07.00 WIB) dan `test_11_old_payment_does_not_confirm` (database uji tanpa metode pembayaran). Belum dicoba dengan data nyata di luar simulasi.
- **Dicoba di layar** dengan salinan data simulasi: penolakan, gerbang, tutup buku, tahap ECO, hitung stok, dan retur ke pemasok, masing-masing dengan akun perannya.
- **Belum diuji:** pemindai barcode sungguhan, dan pengiriman kabar lewat email.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_account_closing,clickerp_approvals,clickerp_barcode,clickerp_plm,clickerp_return_claim,clickerp_roles,clickerp_sale_control,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Perbaikan harian

- **Perbaikan alat (`clickerp_helpdesk_repair`).** Tombol **Minta Penawaran** untuk yang tidak berhak menjual. Drafnya masuk ke sales pelanggan; bila belum ada, ke Admin Penjualan. Sebelum disetujui, isinya mengikuti perbaikan. Sesudahnya pesanan dibiarkan, dan sales mendapat aktivitas berisi selisihnya.
- **Celah lama yang ikut diperbaiki:** Gudang sebelumnya ditolak saat menyelesaikan perbaikan yang punya pesanan, karena sistem ikut menulis ke baris penjualan.
- **Data ganda (`clickerp_duplicate_guard`, `clickerp_partner_dedupe`).** Nomor PO dibandingkan tanpa tanda baca dan spasi. Order pembelian yang sudah ditagih penuh menunjuk tagihannya. Rekan satu perusahaan tidak lagi dianggap ganda karena alamat atau telepon kantornya sama.
- **Dokumen (`clickerp_documents`).** Lampiran dari kotak pesan ikut tersalin, dan **Kumpulkan yang Lama** menyalin yang lebih lama dari aturannya. Setiap klik mengolah 200 berkas.
- **Kinerja (`clickerp_performance`).** Pemutus klarifikasi mendapat aktivitas, pengaju dan karyawannya dikabari, dan layar kunci periode menyebut yang belum dijawab.
- **Akun (`clickerp_hcm`).** Pesan undangan yang gagal terkirim kini juga menyebut cara menyalin tautannya.
- **Produk (`clickerp_pi_inquiry`, `clickerp_pi_dossier`, `clickerp_pi_capability`).** Tombol **Penawaran Cepat** muncul begitu produknya dipilih, dokumen teknis punya tombol sendiri di produk, dan hasil pencarian kemampuan yang kosong menyebut sebabnya.
- **Hak akses yang berubah:** peran yang membaca data usaha kini bisa membaca catatan waktu pusat kerja, supaya kartu OEE tidak menolak.
- **Hasil tes:** setelah digabung dengan master, 659 tes modul yang berubah dan yang terkait lulus di database baru, dan 100 tes lulus di salinan data simulasi. Di salinan itu, empat tes PO ganda tidak bisa dijalankan karena **Konfirmasi Order** aktif; keempatnya lulus di database baru.
- **Dicoba di layar** dengan salinan data simulasi: perbaikan sebagai Staf Gudang, penawaran dan Inquiry sebagai Staf Penjualan, dan Sentralisasi File sebagai Administrator.
- **Belum diuji:** server email sungguhan, dan pengumpulan lampiran lama dalam jumlah besar.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_documents,clickerp_duplicate_guard,clickerp_hcm,clickerp_helpdesk_repair,clickerp_mrp_panel,clickerp_partner_dedupe,clickerp_performance,clickerp_pi_capability,clickerp_pi_dossier,clickerp_pi_inquiry,clickerp_roles,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Dari pemasok sampai sales, bagian kedua

Melengkapi rilis 21.23 (kutipan jadi permintaan pembelian, daftar pesan ulang, kabar barang mundur, dan tanda modal naik).

- **Kandidat Produk (`clickerp_pi_core`, `clickerp_pi_sourcing`).** Staf Pembelian boleh membuat produk berstatus Kandidat, dan mengubah buatannya sendiri selama belum diajukan. **Buat Kandidat** di permintaan pencarian mengisi namanya dan memasukkannya ke daftar perbandingan.
- **Barang mundur (`clickerp_roles`).** Atasan sales ikut dikabari. Bila atasannya belum diisi di data karyawan, pemimpin tim penjualannya yang dikabari.
- **Modal naik (`clickerp_pi_sourcing`).** Selain revisi kutipan, analisis biaya baru yang lebih mahal dan kurs yang melewati ambangnya ikut menandai penawaran terbuka. Satu kenaikan dikabarkan sekali. Pengaturan baru: **Kabari sales bila modal naik lebih dari (%)**, bawaannya 0.
- **Draf dari kutipan lama** dinilai menurut hari ini, bukan tanggal dibuatnya.
- **Hak akses yang berubah:** hanya hak membuat Kandidat untuk Staf Pembelian. Menyetujui, mengaktifkan, dan membuat produk aktif tetap seperti semula.
- **Hasil tes:** Lebih dari 900 tes modul yang berubah dan yang terkait dijalankan di database baru. Yang tersisa gagal hanya tiga, dan ketiganya sudah dikenal karena butuh modul atau data yang tidak ada di sana. Di salinan data simulasi, 26 tes kandidat dan kabar ke sales lulus.
- **Dicoba di layar** dengan salinan data simulasi: pencarian sampai kandidatnya sebagai Staf Pembelian, serta penawaran dan pesanan sebagai Staf Penjualan.
- **Belum diuji:** pengiriman email dan WhatsApp sungguhan, kurs otomatis di keadaan nyata, dan lebih dari satu perusahaan di layar.
- **Setelah dipasang:** isi **Ambang selisih kurs** di Pengaturan Sourcing bila kenaikan kurs ingin ikut dikabarkan. Selama nilainya 0, kurs tidak diperiksa.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_pi_core,clickerp_pi_sourcing,clickerp_field_service,clickerp_helpdesk_repair,clickerp_roles,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Perubahan sampai ke orang yang tepat

- **Planning (`clickerp_planning`).** Shift terbit yang jam, orang, atau perannya berubah ditandai, dan **Kabarkan Perubahan** mengirim email hanya ke yang terdampak, termasuk orang yang digantikan. Shift yang jatuh pada cuti disebut sebelum terbit dan bisa dijadikan shift terbuka. Pengulangan menyebut tanggal yang dilewati.
- **Shop Floor (`clickerp_mrp_shopfloor`).** **Minta Perawatan** kini bisa dipakai operator, supervisor, dan manajer. Pilih alat, lampirkan foto, dan blokir pusat kerja dalam satu simpan; permintaan yang masih terbuka tidak digandakan. Menu **Opsi** di kartu baris pertama tidak lagi terpotong.
- **Janji Temu (`clickerp_appointment`).** Janji yang dicatat staf diperingatkan bila bentrok, dengan tiga waktu kosong terdekat. Judul acara pribadi tidak ditampilkan.
- **Layanan Lapangan (`clickerp_field_service`).** **Buat Tugas Lapangan** menanyakan teknisi dan jadwalnya. Agen tiket tidak lagi otomatis menjadi petugasnya.
- **Akuntansi (`clickerp_account_closing`).** Draf faktur dan tagihan yang akan masuk ke bulan lalu diberi peringatan, dengan tombol untuk mencatatnya di bulan berjalan.
- **Inquiry (`clickerp_pi_inquiry`).** Penanggung jawab Inquiry mendapat aktivitas saat pencarian produknya selesai, tidak bisa dipenuhi, atau dibatalkan.
- **Hak akses tidak berubah,** kecuali jendela Buat Tugas Lapangan yang dibuka untuk Agen Layanan Pelanggan.
- **Hasil tes:** setelah digabung dengan master, 279 tes modul yang berubah dan yang terkait lulus di database baru, dan 114 tes lulus di salinan data simulasi. Sebelumnya, tes absensi, mutu, dan kalibrasi juga dijalankan: satu gagal, `test_day_with_overtime_is_one_span`, yang memang sudah gagal di database kosong sebelum perubahan ini.
- **Dicoba di layar** dengan salinan data simulasi: jadwal shift sebagai Manajer SDM, Shop Floor sebagai Supervisor Produksi, tiket dan janji sebagai Agen Layanan, dan tagihan sebagai Akuntan.
- **Belum diuji:** pengiriman email sungguhan, foto dari kamera tablet, dan aktivitas Inquiry di layar.
- **Setelah dipasang:** isi **Pusat Kerja** di data peralatan supaya alatnya muncul di Shop Floor. Email perubahan shift perlu server email keluar.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_planning,clickerp_mrp_shopfloor,clickerp_appointment,clickerp_field_service,clickerp_account_closing,clickerp_pi_inquiry,clickerp_roles,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Permintaan dari situs, log AI, dan petunjuk Aturan

- **Formulir situs (`clickerp_website_crm`, baru).** Terpasang sendiri bila Situs Web dan CRM ada. Formulir Hubungi Kami bawaan membuat peluang dengan tim dan penanggung jawab. Penerimanya diatur di pengaturan situs. Halaman yang pernah disunting tidak diubah.
- **Log Audit AI (`clickerp_ai`, `clickerp_ai_native`).** Baris log bisa dibuka: apa yang dilakukan, nilai barunya, dan dokumennya, sebatas hak baca pembacanya. Hak atas usulan orang lain tidak bertambah. Paket usulan kini menampilkan nilai barunya sebelum disetujui.
- **Aturan Insights (`clickerp_insights`).** Peringatan di atas formulir menyebut bidang yang belum dipegang dan siapa yang bisa menunjuk.
- **Perilaku yang berubah:** alamat email perusahaan tidak lagi menerima salinan permintaan dari situs.
- **Hasil tes:** 326 tes modul terkait lulus di database bersih, digabung dengan rilis 19.04. Di salinan data simulasi, 24 tes lama di Insights, konektor AI, dan agen gagal karena isi datanya; kode sebelum perubahan ini gagal di tes yang sama.
- **Dicoba di layar:** formulir kontak sampai peluangnya, peringatan Aturan, rincian log beserta tombolnya, pengaturan situs, serta halaman kontak yang disunting dan disimpan di penyunting situs lalu dikirim.
- **Belum diuji:** situs yang sudah dipakai pelanggan sungguhan, dan pemberitahuan email ke penanggung jawab.
- **Pemasangan:** `-i clickerp_website_crm -u clickerp_ai,clickerp_insights,clickerp_help`, lalu mulai ulang server.

# PR_TERAKHIR — Penagihan yang lebih terarah dan lima perbaikan harian

- **Penagihan (`clickerp_account_followup`).** Daftar Tindak Lanjut berisi satu baris per pelanggan, dari yang paling lama terlambat. **Kirim Pengingat** dihitung sebagai tingkatnya. **Tunda Penagihan** mengeluarkan satu faktur dari pengingat email, WhatsApp, dan Insights sampai tanggal tertentu; hanya Akuntan yang bisa, dengan alasan.
- **Barcode (`clickerp_barcode`).** Kode tidak dikenal tetap tampil sampai pindaian berikutnya. **Minta Didaftarkan** membuat satu tugas untuk orang yang boleh mengubah produk. Pengaturan baru: **Penerima Kode Tak Dikenal**.
- **Pekerjaan Saya (`clickerp_project`, `clickerp_approvals`).** Persetujuan masuk ke Hari ini, lalu Terlambat setelah satu hari kerja sejak giliran penyetujunya. Permintaan lama memakai waktu dibuatnya.
- **Penawaran (`clickerp_quotation`).** Layar kirim email dan WhatsApp mengingatkan diskon yang belum diputuskan. Pengirimannya tidak ditahan.
- **Pembelian (`clickerp_pi_sourcing`).** Order di bawah MOQ kutipan yang berlaku diperingatkan, dan peringatannya tercatat saat dikonfirmasi.
- **Helpdesk (`clickerp_helpdesk`).** Respons Pertama hanya dihitung dari balasan yang sampai ke pelanggan. Waktu di tiket lama tidak diubah.
- **Hasil tes:** 494 tes modul terkait di database baru: 493 lulus. Satu butuh metode pembayaran yang belum ada di sana, dan lulus di salinan data. Ditambah 77 tes peran, bantuan, dan penagihan: semuanya lulus.
- **Dicoba di layar** dengan salinan data 210 penunggak: daftar penagihan, pengingat, penundaan, dan **Pekerjaan Saya** sebagai Akuntan; barcode di ukuran ponsel sebagai petugas gudang; kirim penawaran sebagai penjual; order di bawah MOQ sebagai pembeli.
- **Belum diuji:** pemindai sungguhan, pengiriman email sungguhan, dan lebih dari satu perusahaan di layar. Hari libur nasional masih dihitung sebagai hari kerja di tenggat persetujuan.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_approvals,clickerp_helpdesk,clickerp_project,clickerp_account_followup,clickerp_barcode,clickerp_quotation,clickerp_pi_sourcing,clickerp_wa_marketing,clickerp_roles,clickerp_help`, dan mulai ulang server.
# PR_TERAKHIR — Dua belas panduan terakhir

- **Pusat Panduan (`clickerp_help`)** kini memuat semua 126 kasus. Yang baru: SLP-L3-02, QCK-L3-03, QCK-L4-02, ITM-L4-01 sampai 03, HRG-L3-03, MGT-L4-03, 05, 06, 07, dan 09.
- **Enam kasus memakai jalan sementara** karena fiturnya belum ada: sewa alat, laporan kalibrasi per nomor seri, kalibrasi ulang alat pelanggan, kunjungan web, pesangon, dan pencatatan pesaing. Batasnya ditulis di awal panduannya, dan statusnya di daftar menjadi `partial`.
- **Dua judul diganti** supaya sesuai dengan hasilnya: QCK-L3-03 menyebut laporan, bukan sertifikat, dan ITM-L4-03 menyebut halaman web, bukan kata kunci.
- **Tidak ada perubahan kode atau data.** Hanya isi panduan, daftar kasus, dan catatan.
- **Hasil tes:** 20 tes `clickerp_help` dan 44 tes alat panduan lulus. Validasi, peninjauan, dan pemeriksaan README bersih.
- **Dicoba** di salinan data simulasi memakai hak tiap peran; layar utamanya dicocokkan di browser.
- **Belum diuji:** promo ke nomor WhatsApp sungguhan, dan Lokasi Penyimpanan untuk sewa belum dicoba sampai selesai di layar. Aturan pesangon dan pajaknya perlu diperiksa konsultan.
- **Pemasangan:** `-u clickerp_help`, lalu mulai ulang server.

# PR_TERAKHIR — Mutu di layar pindai, order terdampak ECO, dan usulan ramalan

- **Pemeriksaan mutu di Barcode (`clickerp_barcode_quality`, baru).** Terpasang sendiri bila Barcode dan Mutu ada. **Validasi** membuka pemeriksaan wajib yang belum diisi, lalu berlanjut sendiri. Karantina dan **Lepas walau gagal** memakai aturan yang sama dengan halaman Mutu.
- **Order terdampak ECO (`clickerp_plm`).** Order produksi dan pembelian yang masih terbuka diputuskan sebelum perubahan berlaku, termasuk ECO berjadwal. Hanya order yang belum mulai yang diperbarui; yang lain mendapat tugas. ECO yang sudah diterapkan sebelumnya tidak berubah.
- **Usulan ramalan (`clickerp_mrp_mps`).** **Isi Usulan** merata-rata barang yang terkirim dikurangi retur. Angka yang sudah ada dianggap diketik orang, jadi tidak ditimpa.
- **Perubahan hak (`clickerp_roles`).** Semua peran memuat hak cuti dan absensi milik sendiri. Pengusul ECO tidak menyetujui usulannya sendiri selama ada penyetuju lain.
- **Hasil tes:** 823 tes modul terkait dan peran dijalankan di database bersih. Dua yang gagal karena paket ini sudah diperbaiki dan lulus saat diulang. Lima lainnya hanya gagal di database itu dan lulus di salinan data simulasi: empat karena modul situs web, alamat, dan penjaga duplikat tidak terpasang atau mata uangnya dolar, dan satu tentang pecahan jam lembur yang juga gagal di versi sebelumnya. Di salinan data itu, satu tes tagihan gagal karena jurnalnya belum punya akun bawaan; tes itu lulus di database bersih.
- **Dicoba di layar** di salinan data simulasi: penerimaan lima unit dengan dua gagal sampai karantina, dua ECO dengan order draf, terkonfirmasi, dan yang sudah mulai, serta 12 produk jadwal induk. Rata-rata tiga produk dicocokkan dengan hitungan terpisah dan sama. Dari situ ketahuan tombol **Urungkan** terlalu cepat hilang, dan sudah diperpanjang.
- **Belum diuji:** pemindai dan kamera sungguhan, serta lebih dari satu perusahaan.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_barcode_quality -u clickerp_barcode,clickerp_plm,clickerp_mrp_mps,clickerp_roles,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Prakiraan penjualan dari penawaran

- **Isi dari Penawaran (`clickerp_pi_inquiry`)** di Prakiraan mengusulkan nilai dan Perkiraan Penutupan yang kosong, lalu mengisinya sekaligus. Nilainya dari penawaran terakhir yang dikirim, sebelum pajak; tanggalnya dari masa berlakunya.
- **Angka yang diisi orang** tidak ditimpa. Yang dulu diisi dari penawaran diusulkan lagi bila penawarannya direvisi. Peluang yang diubah orang lain saat layarnya terbuka dilewati dan disebutkan.
- **Prakiraan** tidak lagi menampilkan peluang yang sudah berhasil tanpa tanggal, supaya kolom Tidak Ada hanya berisi yang masih terbuka.
- **Pekerjaan Saya (`clickerp_roles`, `clickerp_project`)** menampilkan peluang yang tanggalnya lewat sebagai satu baris. Halamannya juga tidak lagi gagal bila ada tugas dan dokumen yang sama-sama tanpa tenggat.
- **Data baru:** dua kolom di peluang dan satu dialog. Tidak ada migrasi, dan tidak ada peluang yang berubah sebelum pengguna mengklik.
- **Hasil tes:** 154 tes lulus setelah digabung dengan rilis servis dan kalibrasi: 16 tes prakiraan, tes `clickerp_pi_inquiry`, `clickerp_project`, dan `clickerp_help`, serta tes panduan dan Pekerjaan Saya di `clickerp_roles` lulus di database bersih. 18 di antaranya baru.
- **Dicoba di layar** sebagai Penjualan di salinan data simulasi. Untuk seluruh tim, 675 dari 735 peluang terisi sekaligus; 129 masih tanpa tanggal karena penawarannya sudah lewat masa berlaku.
- **Belum diuji:** lebih dari satu perusahaan.
- **Pemasangan:** `-u clickerp_pi_inquiry,clickerp_project,clickerp_roles,clickerp_help`, lalu mulai ulang server.

# PR_TERAKHIR — Servis, uji per unit, dan kalibrasi alat standar

- **Target tiket (`clickerp_helpdesk`).** Target yang terlewat tetap Gagal, tetapi waktu dan jam selesainya dicatat. Tahap pembatalan punya hasil sendiri, **Tiket Dibatalkan**. Hasil target hanya ditulis sistem. Migrasinya melengkapi catatan lama; yang waktunya tidak bisa dipastikan dibiarkan kosong.
- **Perbaikan dari tiket (`clickerp_helpdesk_repair`, baru).** **Minta Perbaikan** menampilkan pratinjau, lalu membuat order perbaikan dengan garansi dari tiketnya. Agen tidak perlu hak Gudang. **Ubah Garansi Perbaikan** hanya untuk Manajer Layanan, dengan alasan.
- **Lembar kerja teknisi (`clickerp_field_service`).** Isian berjenis dengan pemeriksaan di layar dan di server, jenis Tanggal, dan kunci setelah selesai. Laporannya PDF, terlampir di tiket, dan dikirim agen lewat draf email.
- **Uji per nomor seri (`clickerp_quality`).** **Cara Memeriksa** di titik kontrol: sekali per produk, setiap nomor seri, atau sampel. Bawaannya sekali per produk, sama seperti sebelumnya.
- **Kalibrasi alat standar (`clickerp_calibration`, baru).** Dibaca dari permintaan perawatan preventif. Muncul di Pekerjaan Saya, Insights, dan peringatan di pemeriksaan mutu. Tidak menahan ujinya.
- **Perubahan hak:** agen tidak bisa lagi mengubah hasil SLA. Manajer Mutu boleh mengatur kalibrasi di kategori alat, dan hanya itu. Petugas Mutu boleh membuat jadwal kalibrasi alat standar.
- **Hasil tes:** 150 tes tiket, mutu, lapangan, kalibrasi, perbaikan, dan retur lulus di database bersih. Dari 453 tes peran dan lapangan di salinan data simulasi, 32 kejadian gagal berasal dari 26 tes; semuanya juga gagal di versi sebelumnya dengan data yang sama, dan semuanya lulus di database bersih.
- **Dicoba di layar** di salinan data simulasi sebagai teknisi mutu, teknisi lapangan di ukuran ponsel, agen, dan manajer. Dari situ ketahuan isian lembar kerja tidak ikut tersimpan, dan sudah diperbaiki.
- **Belum diuji:** pemindai sungguhan, tanda tangan di ponsel sungguhan, dan pengiriman email ke pelanggan.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_calibration,clickerp_helpdesk_repair -u clickerp_helpdesk,clickerp_quality,clickerp_field_service,clickerp_roles,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Penjumlahan order ke pemasok yang sama dirapikan

- **Yang sudah dilihat penyetuju (`clickerp_roles`)** tidak dihitung lagi, termasuk order yang disebut di permintaan order lain. Bila nilainya dinaikkan sesudah itu, ordernya dihitung lagi.
- **Order yang sendirian mencapai batas** tidak ikut dijumlahkan. Itu sudah dinilai sendiri, atau dikonfirmasi sebelum gerbangnya dinyalakan.
- **Kenaikan setelah dikonfirmasi:** pesan dan permintaannya menyebut order lain yang digabung.
- **Pusat Panduan:** lima panduan yang celahnya sudah ditutup di rilis sebelumnya kini juga tercatat selesai, dan indeksnya dibangun ulang.
- **Data:** tidak ada kolom atau migrasi baru. Permintaan yang disetujui sebelum pembaruan ini tidak mencatat order yang disebutnya, jadi order itu masih bisa dihitung sekali lagi.
- **Hasil tes:** 30 tes penjumlahan dan kenaikan order lulus di database bersih, 7 di antaranya baru.
- **Dicoba** di salinan data simulasi dengan jangka 3 hari.
- **Belum diuji:** lebih dari satu perusahaan.
- **Pemasangan:** `-u clickerp_roles,clickerp_help`, lalu mulai ulang server.

# PR_TERAKHIR — Tutup bulan, pelanggan menunggak, order terpecah, bukti potong, dan nama di mutasi bank

- **Tutup bulan (`clickerp_account_closing`).** Menu **Penutupan Buku** kini punya jenis Bulanan dengan daftar periksa yang sama. **Kunci Bulan Ini** menampilkan ringkasan dulu. **Buka Kembali** wajib beralasan, berlaku juga untuk tahunan, dan hanya untuk Administrator Akuntansi. Akuntan menyiapkan. Bawaannya mati.
- **Pelanggan menunggak (`clickerp_sale_control`).** Batas hari dan nilai di **Kendali Penjualan**. Penawaran yang kena masuk ke **Pengajuan Syarat Khusus** dan lepas sendiri setelah dibayar. Bawaannya mati.
- **Order terpecah (`clickerp_roles`, `clickerp_approvals`).** **Gabungkan Order (hari)** di gerbang Order Pembelian. Permintaannya menyebut order lain yang ikut dihitung. Bawaannya 0, artinya mati.
- **Bukti potong pelanggan (`clickerp_l10n_id_tax`).** Kartu Insights dan aktivitas untuk salesperson setelah 30 hari. **Menyala sejak dipasang**; isi 0 untuk mematikannya.
- **Nama di mutasi bank (`clickerp_bank_reconcile`, `clickerp_bank_import`).** Nama yang tertulis di keterangan menaikkan saran. Tidak ada yang tercentang atau tervalidasi sendiri. Daftar hasil impor menampilkan tanggal, keterangan, dan jumlah.
- **Warna dashboard (`clickerp_theme`, `clickerp_dashboard`, `clickerp_insights`, `clickerp_sales_marketing_report`).** Latar abu dan bayangan timbul dilepas, jadi layarnya memakai token yang sama dengan layar lain. Warna grafiknya tetap dan lolos uji buta warna di latar terang dan gelap. Kartu Ringkasan hanya dipudarkan selama angkanya masih yang lama; dulu semuanya pudar sampai kartu terakhir selesai.
- **Data baru:** satu setelan perusahaan, dua kolom di penutupan, tiga di Kendali Penjualan, satu di pengajuan, satu di gerbang, satu di konfigurasi pajak, satu dialog, satu jenis aktivitas, dan satu tugas terjadwal harian. Tidak ada migrasi.
- **Hasil tes:** 148 tes tutup buku, bank, dan pajak lulus. Dari 525 tes kendali penjualan, peran, dan panduan, 5 gagal di database bersih. Satu nyata (penulisan XML di layar THR) dan sudah diperbaiki. Empat lainnya karena database itu tidak memasang semua modul atau masih mengaktifkan bahasa Inggris; semuanya lulus di lingkungan yang sesuai. Tes modul yang berubah sesudahnya diulang dan lulus.
- **Dicoba di layar** di salinan data simulasi sebagai Akuntan, Administrator Akuntansi, Penjualan, Pembelian, dan Administrator.
- **Belum diuji:** mutasi bank sungguhan, dan tutup bulan pada pembukuan sungguhan.
- **Batasan:** barang yang sudah diterima tetapi belum ditagih tidak diperiksa saat tutup bulan. Tanpa salesperson di pelanggannya, bukti potong hanya tampil sebagai kartu Insights.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_approvals,clickerp_roles,clickerp_sale_control,clickerp_account_closing,clickerp_bank_reconcile,clickerp_bank_import,clickerp_l10n_id_tax,clickerp_payroll_policy,clickerp_theme,clickerp_dashboard,clickerp_insights,clickerp_sales_marketing_report,clickerp_help`, dan mulai ulang server.

# PR_TERAKHIR — Tanggal datang pasokan yang telat dipesan

- **Order dari jadwal induk (`clickerp_mrp_mps`)** memakai tanggal datang yang lebih akhir antara tanggal kebutuhan dan hari ini ditambah waktu kirim pemasok atau waktu produksi. Tenggat dokumennya tetap tanggal kebutuhan.
- **Jadwal induk** membaca tanggal datang di order draf. **Stok akhir** tetap merah sampai barangnya datang, dan yang sudah dipesan tidak ditawarkan lagi.
- **Pratinjau** menyebut perkiraan datang pada baris yang lewat tenggat. Kiriman yang sudah dijatah untuk kebutuhan lama tidak dihitung menutup kebutuhan baru.
- **Order draf gabungan:** kebutuhan yang lebih mendesak memajukan tanggal datang dan batas pesannya. Kebutuhan yang lebih longgar tidak memundurkannya.
- **Pemasoknya** selalu yang ditampilkan di pratinjau.
- **Data:** tidak ada tabel, kolom, atau migrasi baru. Order yang sudah ada tidak diubah.
- **Hasil tes:** 47 tes `clickerp_mrp_mps` lulus di database bersih, 9 di antaranya baru.
- **Dicoba di layar** sebagai manajer produksi di salinan data simulasi, sampai lima pasokannya terbentuk.
- **Belum diuji:** pasokan antargudang dan pemasok yang ordernya dikelompokkan per hari atau per minggu.
- **Pemasangan:** `-u clickerp_mrp_mps,clickerp_help`, lalu mulai ulang server.

# PR_TERAKHIR — Tenggat pesan di jadwal induk

- **Pratinjau Replenish (`clickerp_mrp_mps`)** menampilkan **Pesan Paling Lambat** per baris: tanggal kebutuhan dikurangi waktu kirim pemasok yang akan dipakai dan hari persiapan pembelian. Barang produksi memakai waktu produksi dan hari persiapan bahannya. Yang sudah lewat bertanda merah beserta jumlah harinya.
- **Yang tercentang dari awal** kini periode terdekat dan semua yang tenggatnya jatuh di periode berjalan atau sudah lewat. Sebelumnya hanya periode terdekat.
- **Kiriman menyusul** hanya dihitung menutup satu kekurangan, tidak sekaligus kekurangan minggu berikutnya.
- **Horizon perusahaan** tidak ikut dihitung, karena hanya mengatur kapan kebutuhan dilihat.
- **Data:** tidak ada tabel, kolom, atau migrasi baru.
- **Hasil tes:** 38 tes `clickerp_mrp_mps` lulus di database bersih, 11 di antaranya baru.
- **Dicoba di layar** sebagai manajer produksi di salinan data simulasi, dengan ramalan contoh untuk beberapa minggu ke depan.
- **Belum diuji:** pasokan antargudang dan waktu kirim yang sebenarnya dari pemasok.
- **Pemasangan:** `-u clickerp_mrp_mps,clickerp_help`, lalu mulai ulang server.

# PR_TERAKHIR — Pemasok bermasalah di order dan hitungan jadwal induk

- **Pemasok di order (`clickerp_pi_sourcing`).** Order ke pemasok yang ditangguhkan atau ditolak tidak bisa dikonfirmasi. Untuk yang belum disetujui atau belum punya profil, **Pengaturan Sourcing** menentukan: peringatkan (bawaan), minta izin manajer untuk order itu, atau tolak. Statusnya tampil di order sejak pemasok dipilih. Pemasok yang disetujui tidak mendapat langkah tambahan.
- **Tombol Tangguhkan** sebelumnya selalu gagal karena alasannya tidak bisa diisi di layar. Kini alasannya ditanyakan, disimpan, dan tampil di order. Dialognya menyebut order yang masih terbuka.
- **Jadwal induk (`clickerp_mrp_mps`).** Pasokan yang sudah dibuat dihitung sekali, sejak masih draf. Transfer yang lewat tanggal masuk ke periode berjalan dan bisa dibuka dari tandanya. Pratinjau menyebut barang yang sudah dipesan dan menyusul.
- **Data baru:** satu tabel izin pemasok dan satu pengaturan. Tidak ada migrasi.
- **Hasil tes:** di database bersih, tes `clickerp_pi_sourcing`, `clickerp_mrp_mps`, `clickerp_pi_core`, `clickerp_pi_pricing`, `clickerp_sale_control`, `clickerp_purchase_match`, `clickerp_landed_cost`, dan `clickerp_help` lulus. Di `clickerp_quotation` dan `clickerp_roles` ada empat tes yang gagal, dan keempatnya juga gagal pada kode sebelum perubahan ini: `test_11_old_payment_does_not_confirm`, `test_duplicate_order_is_still_held_for_finance`, `test_02_general_settings_open_the_full_page`, dan `test_03_special_settings_keep_their_own_menu`.
- **Dicoba di layar** di salinan data simulasi sebagai staf pembelian, manajer pembelian, dan manajer produksi: peringatan di order, menangguhkan pemasok, meminta dan memberi izin, jadwal induk, daftar transfer terlambat, dan pratinjaunya.
- **Belum diuji:** gudang dengan pengiriman bertahap di layar, dan impor order lewat berkas.
- **Setelah dipasang:** usulan jadwal induk bisa berubah karena transfer terlambat ikut dihitung. Tinjau dulu sebelum membuat pasokan.
- **Pemasangan:** `-u clickerp_pi_sourcing,clickerp_mrp_mps,clickerp_help`, lalu mulai ulang server.

# PR_TERAKHIR — Slip ganda, slip yang perlu dikoreksi, dan THR

- **Pay Run Baru (`clickerp_payroll`)** menyebut pay run yang sudah ada di periode itu, melewati karyawan yang sudah punya slip, dan meminta alasan untuk slip tambahan.
- **Slip yang perlu dikoreksi** kini juga ditandai saat gaji, tanggal berlaku, atau penyesuaiannya berubah. Jendela koreksi menampilkan selisih gaji bersihnya, dan **Biarkan** wajib beralasan.
- **Penyesuaian yang dihapus** hilang dari slip draf dan tercatat di karyawannya. Yang sudah dipakai slip tervalidasi ditolak dan diarahkan ke **Selesai**.
- **THR (`clickerp_payroll_policy`).** **Siapkan THR** mengusulkan jumlah per orang dan membuat semuanya sekaligus. Syarat, tunjangan, kelipatan, pembulatan, dan batas bayarnya ada di **Aturan THR**, satu untuk tiap perusahaan. Pengingatnya berupa aktivitas dan peringatan di Dashboard Payroll.
- **Kejanggalan gaji (`clickerp_hcm_payroll`).** Slip tambahan yang beralasan tidak lagi menghalangi, cukup menjadi catatan.
- **Data baru:** aturan THR, tanggal hari raya di penyesuaian, alasan slip tambahan, dan catatan perubahan di slip. Migrasinya hanya memperbarui keterangan satu peringatan.
- **Hasil tes:** 288 tes modul penggajian, kendali, komisi, dan waktu kerja di database kosong: 286 lulus. Dua yang gagal juga gagal pada kode sebelum perubahan ini: satu mengharapkan format rupiah di database dolar, satu tentang pemecahan jam lembur.
- **Dicoba di layar** di salinan data simulasi sebagai Administrator Payroll: Pay Run Baru untuk bulan yang sudah digaji, jendela koreksi setelah gaji naik, THR 24 karyawan, menjalankannya lagi, dan Aturan THR.
- **Belum diuji:** pembayaran THR sungguhan, pengingat di hari kerja sebenarnya, upah per jam, dan karyawan yang baru keluar di luar data contoh.
- **Batasan:** THR dibayar bersama slip gaji; belum ada slip khusus THR.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_payroll,clickerp_payroll_policy,clickerp_hcm_payroll,clickerp_help`, dan mulai ulang server. Setelahnya, isi tanggal hari raya berikutnya di **Aturan THR**.

# PR_TERAKHIR — Enam panduan analisis dan kendali di Pusat Panduan (`clickerp_help`)

- **Panduan baru:** SLB-L4-01 (scorecard dan penawaran yang dikejar), SLP-L4-01 (prakiraan proyek), ADS-L4-01 (penyebab tiket terlambat), PUR-L4-01 (persetujuan pemasok baru), QCK-L4-01 (kalibrasi alat standar), PRD-L4-01 (rencana produksi mingguan). Terverifikasi: 114 dari 126 kasus.
- **Kode aplikasi** tidak berubah.
- **Cara diperiksa:** alurnya dijalankan di server salinan data simulasi dengan akun sales, staf dan manajer pembelian, manajer layanan, manajer produksi, dan staf gudang. Yang dibuka di peramban: Prakiraan, Scorecard, Penawaran, Analisis Tiket, Analisis SLA, Profil Pemasok, Jadwal Induk Produksi, Permintaan Maintenance, dan Peralatan.
- **Hasil tes:** 25 tes server Pusat Panduan dan 31 tes alat panduan lulus, 0 gagal. `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus.
- **Belum diuji:** Jadwal Produksi (Gantt), jendela Tinjau Sebelum Dibuat, Pengaturan Sourcing, dan Rekomendasi tidak dibuka di layar pada putaran ini. Ramalan, persetujuan pemasok, dan jadwal kalibrasi berulang dijalankan lewat akun perannya di server, tidak diklik.
- **Pemasangan:** `-u clickerp_help`, lalu mulai ulang server. Tidak ada migrasi.

# PR_TERAKHIR — Masa PPN yang tertutup dan saran Rekonsiliasi

- **Dokumen di masa tertutup (`clickerp_l10n_id_tax`).** Faktur, tagihan, dan nota kredit ber-PPN yang tidak akan terhitung di masa mana pun ditolak saat dikonfirmasi atau saat tanggal Faktur Pajaknya dipindah. Yang sudah dihitung tidak bisa kembali ke draf atau dibatalkan. Tagihan yang ditandai tidak dapat dikreditkan tidak ditahan.
- **Tutup Masa PPN** meminta alasan bila masih ada faktur bermasalah. Dialognya sekaligus menjadi konfirmasi, jadi jumlah langkahnya tetap.
- **Impor Nomor Coretax** tidak mencentang baris yang tanggalnya jatuh di masa tertutup.
- **Rekonsiliasi (`clickerp_bank_reconcile`).** Saran dan aturan otomatis hanya memakai piutang, utang, pembayaran, dan saldo terbuka di jurnal biasa. Pencarian tidak berubah.
- **Data baru:** satu kolom alasan di Masa PPN dan satu dialog. Tidak ada migrasi.
- **Hasil tes:** di database bersih, tes `clickerp_l10n_id_tax`, `clickerp_bank_reconcile`, dan modul keuangan yang terkait lulus, 0 gagal.
- **Dicoba di salinan data simulasi:** akuntan mengonfirmasi, mengembalikan ke draf, dan membatalkan faktur di masa tertutup; manajer keuangan menutup masa dengan 708 faktur bermasalah di layar; saran untuk transfer ke pemasok.
- **Belum diuji:** tagihan langganan otomatis yang tanggalnya jatuh di masa tertutup, dan berkas Coretax sungguhan.
- **Pemasangan:** `-u clickerp_l10n_id_tax,clickerp_bank_reconcile,clickerp_help`, lalu mulai ulang server.

# PR_TERAKHIR — Tampilan baru Ringkasan, Insights, dan Laporan Penjualan

- **Gaya timbul (`clickerp_theme`).** Token baru untuk tiga layar itu dan sidebar, terang dan gelap. Formulir, daftar, dan layar lain tidak berubah. Tombol tema pindah ke bilah atas.
- **Ringkasan (`clickerp_dashboard`).** Sembilan grafik baru, susunan kartu per peran, dan **Atur kartu** untuk menyeret atau menyembunyikannya. Donat Distribusi Bisnis diganti kartu Komposisi, yang menaikkan kategori kecil ke induknya.
- **Kartu dari modul lain.** Nilai Tim dari `clickerp_performance` dan Target Tahun Ini dari `clickerp_sales_marketing_report`, dengan hak lihat yang sama seperti layar asalnya.
- **Laporan Penjualan.** Perjalanan SQ digambar sebagai corong, dan angkanya tetap bisa dibaca sebagai tabel.
- **Perkiraan pendapatan** dihitung dari kecenderungan bulan-bulan lalu, tanpa AI dan tanpa pengaruh musim.
- **Data baru:** satu kolom di pengaturan pengguna untuk susunan kartunya.
- **Hasil tes:** tes server `clickerp_dashboard`, `clickerp_insights`, `clickerp_performance`, `clickerp_sales_marketing_report`, dan `clickerp_theme` dijalankan di database kosong; yang semula gagal diperbaiki lalu lulus saat diulang. Tes layar Ringkasan dan tema baru lulus. Dua tes layar kotak pesan habis waktu, dan hasilnya sama pada kode sebelum perubahan ini.
- **Dicoba di layar** di salinan data simulasi sebagai Administrator: ketiga layar dalam tema terang, Ringkasan dan Insights juga dalam tema gelap, sudut pandang Perusahaan, Gudang, dan Pimpinan SDM, lebar 1366, 1024, dan 390 piksel, menyeret, menyembunyikan, dan mengembalikan kartu. Hak tiap peran diperiksa lewat server.
- **Belum diuji:** kelancaran gerak di laptop yang benar-benar lambat, dan ketepatan perkiraan pendapatan dengan data nyata.
- **Batasan:** peta mengandalkan nama provinsi di alamat kirim. Susunan kartu lewat seret dibuat untuk laptop; di ponsel dipakai tombol panahnya.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_theme,clickerp_dashboard,clickerp_insights,clickerp_performance,clickerp_sales_marketing_report` dan mulai ulang server. Tidak ada migrasi.

# PR_TERAKHIR — Empat panduan keuangan dan gudang di Pusat Panduan (`clickerp_help`)

- **Panduan baru:** FIN-L3-02 (mutasi rekening dolar), FIN-L3-03 (pelanggan memotong PPh), FIN-L4-01 (tutup Masa PPN), GDG-L4-02 (biaya impor ke nilai stok). Terverifikasi: 108 dari 126 kasus. Peran Keuangan kini lengkap.
- **Kode aplikasi** tidak berubah.
- **Cara diperiksa:** alurnya dijalankan di salinan data simulasi dengan akun akuntan, manajer keuangan, staf pembelian, staf gudang, manajer gudang, dan sales. Yang dibuka di peramban: Rekonsiliasi untuk transfer rupiah, transfer yang dipotong PPh, dan rekening dolar; Masa PPN sampai dihitung ulang; serta Biaya Impor dari penerimaan sampai drafnya dibatalkan.
- **Hasil tes:** 25 tes server Pusat Panduan dan 31 tes alat panduan lulus, 0 gagal. `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus.
- **Belum diuji:** mutasi rekening dolar, berkas Coretax, dan jurnal biaya impor yang sebenarnya. Penutupan Masa PPN dan pembukuan biaya impor dijalankan lewat akun perannya di server, tidak diklik di layar.
- **Pemasangan:** `-u clickerp_help`, lalu mulai ulang server. Tidak ada migrasi.

# PR_TERAKHIR — Batas persetujuan pembelian dan penerapan hitungan stok (`clickerp_approvals`, `clickerp_roles`, `clickerp_barcode`)

- **Order pembelian.** Batas persetujuan juga diperiksa saat order yang sudah dikonfirmasi disimpan. Kenaikan yang melewati batas atau nilai yang disetujui ditolak, dan pesannya membuka **Ajukan Kenaikan** dengan nilai yang sudah terisi. Setelah disetujui, order bisa diubah sampai nilai itu.
- **Yang tetap bebas:** menurunkan nilai, mengubah catatan dan tanggal, menerima barang, dan menagih. Tanpa gerbang persetujuan pembelian, tidak ada yang berubah.
- **Hitungan stok.** Selisih di Inventaris Fisik, laporan stok, dan formulir produk hanya diterapkan Administrator Inventaris. Staf Gudang tetap mengisi hitungannya, dan barisnya ditandai **Menunggu**.
- **Perubahan perilaku:** Staf Gudang yang selama ini menerapkan sendiri hitungannya perlu diberi peran manajer gudang. Tes `test_07` di `test_role_limits.py` diubah mengikuti aturan ini.
- **Hasil tes:** 882 tes server di database kosong, termasuk 26 tes baru. Empat gagal di sana dan lulus di salinan data simulasi: dua karena modul Alamat dan Website tidak terpasang, satu karena format angka Inggris, dan satu (pesanan ganda) belum ditelusuri sebabnya. 31 tes alat panduan lulus. Latihan pemasangan di salinan data simulasi tanpa galat, dan jumlah datanya tidak berubah.
- **Dicoba di layar** di salinan data simulasi sebagai staf pembelian, staf gudang, dan manajer: dari kenaikan yang ditolak, diajukan, disetujui, sampai order tersimpan, dan dari hitungan staf sampai diterapkan manajer.
- **Batasan:** pemasok atau mata uang order yang sudah disetujui hanya bisa diganti dengan membatalkan order dan membuat yang baru. Order lama yang disetujui sebelum isi persetujuan dicatat perlu diajukan lagi bila nilainya naik. Manajer yang ikut menghitung masih bisa menerapkan hitungannya sendiri.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_approvals,clickerp_barcode,clickerp_roles,clickerp_help` dan mulai ulang server. Tidak ada migrasi.

# PR_TERAKHIR — Lima perbaikan penjualan dan layanan, dan kotak pesan yang bisa dilipat

- **Penawaran Cepat (`clickerp_pi_inquiry`, `clickerp_pi_pricing`).** Varian dipilih di baris Inquiry, atau terisi bila permintaannya menyebut tepat satu. Baris yang belum siap ditinggal dan disebutkan, bukan menggagalkan semuanya. Pelanggan baru dibuatkan kontak.
- **Cocokkan PO (`clickerp_po_match`, baru).** PO dari Excel, CSV, PDF berteks, atau tempelan dibandingkan dengan versi penawaran yang terakhir dikirim. Perbedaannya direvisi atau diterima dengan alasan.
- **Inquiry dari WhatsApp (`clickerp_inquiry_chat`, baru).** Membaca percakapan lewat API OmniCRM yang sudah ada, dengan hak akun penggunanya. Hanya pesan yang dicentang yang tersimpan. Bawaannya mati.
- **Barang dan garansi di tiket (`clickerp_helpdesk_stock`, baru).** Dari nomor seri atau riwayat pengiriman. Agen Layanan tidak melihat harga.
- **Retur dan klaim (`clickerp_return_claim`, baru).** Satu kasus untuk Layanan, Gudang, Keuangan, dan Pembelian. Klaim yang lama tidak dijawab masuk Insights.
- **Kotak pesan (`clickerp_theme`).** Di samping formulir terlipat menjadi bilah berisi jumlah pesan, aktivitas, dan lampiran. Pilihannya diingat per jenis dokumen di peramban itu. Tiket terbuka sejak awal.
- **Hak akses yang bertambah:** Pembelian boleh mengubah Peringatan Mutu untuk mencatat klaim. Agen Layanan membaca kasus yang berasal dari tiket, dan Akuntan membaca kasus yang punya pengiriman atau penerimaan.
- **Hasil tes:** sekitar 1.280 tes server di database kosong, lulus semua kecuali satu yang butuh metode pembayaran; tes itu lulus di salinan data simulasi. Di salinan yang sama, dua tes revisi penawaran gagal karena termin bawaannya sudah 30 hari, sama dengan termin yang dipakai tesnya. Ditambah 4 tes layar dan latihan pemasangan tanpa galat.
- **Dicoba di layar** di salinan data simulasi, per peran: mengambil Inquiry dari percakapan OmniCRM tiruan, mencocokkan PO dan menerima perbedaannya, tiket dengan nomor seri, lalu kasus returnya sebagai Gudang, Pembelian, dan Akuntan.
- **Belum diuji:** OmniCRM yang sebenarnya, PO pelanggan sungguhan, dan pengiriman email klaim. Data simulasinya tidak memuat nomor seri, varian, maupun masa garansi, jadi ketiganya diuji dengan data contoh.
- **Batasan:** termin dan alamat di PO masih dibaca orang. Foto dan berkas di WhatsApp dibuka di OmniCRM. Barang yang pernah diterima lebih dari sekali tanpa nomor seri, penerimaan asalnya dipilih sendiri.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_pi_inquiry,clickerp_pi_pricing,clickerp_smartfill,clickerp_quality,clickerp_theme,clickerp_approvals,clickerp_roles,clickerp_help` dan mulai ulang server. Empat modul baru ikut terpasang. Tidak ada migrasi.

# PR_TERAKHIR — Tujuh panduan kendali di Pusat Panduan (`clickerp_help`)

- **Panduan baru:** FIN-L4-02 (penagihan bertingkat), FIN-L4-03 (tagihan yang tidak cocok), GDG-L4-01 (opname gudang), MGT-L4-01 (standar termin dan DP), MGT-L4-02 (pelanggan menunggak minta penawaran), MGT-L4-04 (batas nilai pembelian), MGT-L4-08 (komisi sales). Terverifikasi: 104 dari 126 kasus.
- **Katalog:** MGT-L4-08 pindah ke Siap ditulis, karena fitur komisinya sudah ada.
- **Kode aplikasi** tidak berubah.
- **Cara diperiksa:** alurnya dijalankan di salinan data simulasi dengan akun akuntan, sales, staf pembelian, staf gudang, manajer, dan Direksi. Layar yang dibuka di peramban: Tindak Lanjut dan laporannya, tagihan yang ditahan, Rekomendasi, Kendali Penjualan, hitung stok di Barcode, Inventaris Fisik, Komisi Bulanan, dan Skema Komisi.
- **Hasil tes:** 20 tes Pusat Panduan dan 31 tes alat panduan lulus, 0 gagal. `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus.
- **Belum diuji:** pengiriman pengingat lewat server email sungguhan, pemindaian dengan alat pindai, dan komisi dengan data nyata.
- **Pemasangan:** `-u clickerp_help`, lalu mulai ulang server. Tidak ada migrasi.

# PR_TERAKHIR — Lima perbaikan keuangan: uang muka, nomor Coretax, bank, dan biaya impor

- **Uang muka (`clickerp_sale_control`).** Status di pesanan mengikuti faktur dan pembayaran. Persennya terisi saat menagih, dan faktur uang muka tidak lagi mewarisi termin pesanan. Pembelian diberi peringatan, atau ditahan bila pengaturannya dinyalakan.
- **Nomor dari Coretax (`clickerp_l10n_id_tax`).** Daftar .xlsx atau .csv dicocokkan dengan faktur dan bukti potong, lalu nomornya diisi sekaligus. Bisa dibatalkan.
- **Rekonsiliasi (`clickerp_bank_reconcile`).** Mata uang asing dengan pratinjau selisih kurs, dan pencarian gabungan faktur untuk satu transfer.
- **PPh yang dipotong pelanggan (`clickerp_bank_tax`, baru).** Potongannya dikenali saat pencocokan, dan bukti potongnya ditunggu sampai berkasnya diunggah.
- **Biaya impor (`clickerp_landed_cost`, baru).** Dibagi ke nilai barang yang diterima, hanya dari tagihan atau jurnal yang sudah diposting. Bawaannya mati.
- **Hasil tes:** 834 tes server di database kosong. Delapan yang semula gagal sudah diperbaiki atau diulang dengan modul lengkap, dan semuanya lulus. Ditambah 3 tes layar dan 31 tes alat panduan. Pemasangan dicoba di salinan data simulasi tanpa galat.
- **Diuji per peran:** Pembelian menyiapkan biaya impor, hanya Akuntan yang membukukan, Gudang dan Penjualan ditolak.
- **Dicoba di layar** di salinan data simulasi: transfer gabungan yang dipotong PPh, tagihan mata uang asing yang dibayar dari rekening rupiah, membukukan dan membatalkan biaya impor, status uang muka, daftar impor, dan pengaturannya.
- **Belum diuji:** berkas Coretax sungguhan dan mutasi rekening dolar sungguhan.
- **Batasan:** akun selisih belum bisa digabung dengan dokumen yang mata uangnya berbeda dari rekeningnya. Harga pokok barang yang sudah terjual dikoreksi pada tanggal pembukuan biaya impornya.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_bank_reconcile,clickerp_l10n_id_tax,clickerp_sale_control,clickerp_smartfill,clickerp_pi_measure,clickerp_help,clickerp_roles` dan mulai ulang server. Dua modul baru ikut terpasang. Tidak ada migrasi.

# PR_TERAKHIR — Hasil tanda tangan tertutup dan Jejak Audit gaji lengkap (`clickerp_sign`, `clickerp_payroll`, `clickerp_roles`)

Perbaikan keamanan dan kendali.

- **Hasil tanda tangan** tanpa folder pilihan mengikuti izin data asalnya, bukan lagi terbuka di Kotak Masuk. Kontrak dari data karyawan terisi folder SDM dan selalu hanya terbaca petugas SDM, juga bila foldernya diganti. Yang dikirim dari Kontak atau langsung dari Sign hanya terbaca pengirimnya dan Administrator Sign.
- **Hasil lama** ditutup dengan aturan yang sama saat pembaruan. Yang foldernya dulu dipilih orang tidak diubah.
- **Jejak Audit** menampilkan perubahan gaji, PTKP, dan penyesuaian yang selama ini tidak tampil. Isi slip dan tarif yang ditambah, diubah, atau dihapus orang kini dicatat. Bisa dicari menurut karyawan; catatan rutin tersaring sejak dibuka.
- **Slip yang sudah divalidasi** tidak lagi bisa diubah dengan mengirim penanda perhitungan dari luar.
- **Hasil tes:** 23 tes baru lulus. Tes Payroll, Tanda Tangan, berkas SDM, dan Pusat Panduan: 125 lulus, 0 gagal, di salinan data simulasi. Di modul gaji lainnya dua tes `clickerp_hcm_payroll` gagal (`test_payroll_entry_reduces_the_same_receivable`, `test_off_keeps_the_old_flow`), dan gagal sama persis dengan kode lama di salinan data itu. Tes yang terhalang aturan persetujuan di data itu diulang dengan aturannya dimatikan dan lulus.
- **Dicoba di layar** sebagai Manajer SDM: Jejak Audit, pencarian karyawan, tombol Buka, dan riwayat tarif.
- **Belum diuji:** penggajian nyata dan halaman tanda tangan di peramban penerima.
- **Batasan:** isi slip dan tarif baru tercatat sejak pembaruan ini. Riwayat ikut hilang bila slip atau penyesuaiannya dihapus. Kontrak yang selesai masih diunggah sendiri ke dokumen karyawan.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_sign,clickerp_payroll,clickerp_roles,clickerp_help` dan mulai ulang server. Ada migrasi: izin hasil tanda tangan lama.

# PR_TERAKHIR — Sembilan panduan SDM di Pusat Panduan (`clickerp_help`)

- **Panduan baru:** HRG-L1-01 (pay run), HRG-L1-03 (jadwal shift), HRG-L2-01 (THR), HRG-L2-02 (lembur), HRG-L2-04 (naik gaji di tengah bulan), HRG-L2-05 (kontrak ditandatangani dari jauh), HRG-L2-06 (penilaian satu departemen), HRG-L2-07 (slip gaji ke setiap karyawan), HRG-L4-01 (Jejak Audit). Terverifikasi: 97 dari 126 kasus.
- **Disesuaikan:** HRG-L3-02 memakai fitur Kasbon untuk sisa pinjaman. Status fitur HRG-L2-02, HRG-L2-04, dan HRG-L2-07 di katalog menjadi `active`.
- **Kode aplikasi** hanya berubah pada perbaikan di bawah ini.
- **Cara diperiksa:** alurnya dijalankan di salinan data simulasi dengan akun Staf SDM, Manajer SDM, atasan, dan karyawan. Pesan galat di bagian Jebakan dimunculkan sungguhan, kecuali pesan konfirmasi penilaian yang sudah berjalan dan pesan sebagian lembur, yang dibaca dari kodenya. Layar yang dibuka di peramban: pay run, data karyawan, jadwal, lembur, kampanye penilaian, dan Kepegawaian Saya.
- **Hasil tes:** 20 tes Pusat Panduan dan 31 tes alat panduan lulus, 0 gagal. `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus.
- **Belum diuji:** penggajian nyata, pengiriman email sungguhan, dan halaman tanda tangan di peramban penerima.
- **Pemasangan:** `-u clickerp_help`, lalu mulai ulang server. Tidak ada migrasi.

# PR_TERAKHIR — Pratinjau replenish, kategori anak di titik mutu, dan pengingat pajak lebih awal

- **Jadwal induk (`clickerp_mrp_mps`).** Replenish menampilkan pratinjau dulu. Yang dibuat hanya yang dicentang, dalam satu kelompok bernomor yang bisa dibatalkan selama belum berjalan. Produk tanpa pemasok dulu ditandai "sudah dibuat" padahal tidak terbentuk apa pun; sekarang ditolak dengan sebabnya.
- **Mutu (`clickerp_quality`).** Kategori yang dipilih mencakup semua kategori di bawahnya, dan jumlah produknya tampil di formulir.
- **Pajak (`clickerp_l10n_id_tax`, `clickerp_roles`).** Kartu Masa PPN dan bukti potong muncul sebelum batas lapor. Jarak harinya menjadi pengaturan per perusahaan.
- **Insights (`clickerp_insights`).** Ringkasan yang hanya berisi satu dokumen langsung membuka dokumennya.
- **Hasil tes:** 212 tes modul terkait lulus, 0 gagal, ditambah 31 tes alat panduan. Pemasangan dicoba di salinan data simulasi tanpa galat.
- **Dicoba di layar** di salinan data simulasi: pratinjau, klik ganda, pembatalan sekelompok, jumlah yang kembali ditawarkan, daftar produk titik mutu, dan setelan pengingat pajak.
- **Belum diuji:** pratinjau dengan produk yang diproduksi sendiri hanya lewat tes otomatis, karena data simulasinya hanya berisi pembelian.
- **Batasan:** ramalan MPS tetap diisi manual, batas lapor yang jatuh pada hari libur tidak digeser, dan siapa pun yang boleh membuka jadwal induk masih boleh menjalankan replenish.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_mrp_mps,clickerp_quality,clickerp_l10n_id_tax,clickerp_insights,clickerp_roles,clickerp_help` dan mulai ulang server. Tidak ada migrasi.

# PR_TERAKHIR — Nomor komponen yang tidak ada di stok ditolak (`clickerp_mrp_shopfloor`)

- **Ditolak sebelum tercatat:** nomor yang tidak dikenal, yang ada di gudang lain, yang sudah keluar dari stok, yang terpasang di order lain, dan lot yang sisanya kurang. Pesannya menyebut sebabnya.
- **Nomor mirip** yang tersedia ditawarkan dan tinggal diklik. O dan 0, juga I, L, dan 1, dianggap sama.
- **Tetap Catat** hanya untuk Manajer Produksi, dengan alasan yang tertulis di order. Pengaturan nomor baru untuk komponen di tipe operasi membukanya untuk semua operator.
- **Stok lama tanpa nomor** tetap bisa dinomori saat dipasang, dengan peringatan.
- **Lot di dua rak** kini diambil dari keduanya, bukan membuat satu rak minus.
- **Hasil tes:** 9 tes baru. Bersama tes lama Shop Floor, panel produksi, mutu, Pusat Panduan, dan standar panduan: 115 lulus, 0 gagal, di salinan data simulasi. `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus.
- **Dicoba di layar** di salinan data simulasi dengan produk contoh: sebagai Supervisor Produksi (salah ketik, nomor mirip, nomor milik order lain) dan sebagai Manajer Produksi (mencatat dengan alasan).
- **Belum diuji:** produksi nyata dan alat pemindai sungguhan.
- **Batasan:** pemeriksaan ini hanya di Shop Floor. Dua operator yang mencatat nomor yang sama pada detik yang sama masih bisa lolos sampai produksi ditutup.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_mrp_shopfloor,clickerp_help` dan mulai ulang server. Tidak ada migrasi.

# PR_TERAKHIR — Catat Lot memotong tepat sebanyak yang dipasang (`clickerp_mrp_shopfloor`)

- **Mengganti, bukan menambah.** Nomor yang dicatat operator menggantikan nomor yang dipesankan. Mencatat nomor yang sama berulang kali tidak mengubah jumlahnya.
- **Lepas.** Nomor yang keliru bisa dilepas selama produksi belum ditutup. Kelebihan ditolak dengan pesan yang menyebut nomor yang sudah tercatat.
- **Kartu dan jendelanya** membedakan nomor yang terpasang dari yang dipesankan. Nomor yang dipesankan cukup diklik, dan isian jumlah tidak lagi tampil untuk nomor seri.
- **Jumlah dikerjakan** yang lebih kecil dari nomor yang sudah tercatat ditolak, dan angkanya kembali seperti semula.
- **Penutupan.** Bila jumlah komponen bernomor berbeda dari kebutuhan, misalnya ditambah lewat Perincian, sistem bertanya dulu.
- **Hasil tes:** 15 tes baru. Bersama tes lama Shop Floor, panel produksi, mutu, dan standar panduan: 87 lulus, 0 gagal, di salinan data simulasi. `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus.
- **Dicoba di layar** sebagai Supervisor Produksi di salinan data simulasi dengan produk contoh: catat, lepas, salah ketik, tiga kiriman bersamaan, dan penutupan. Stok akhirnya cocok.
- **Belum diuji:** produksi nyata. Data simulasi belum punya komponen bernomor seri.
- **Batasan:** nomor yang tidak ada di stok hanya diperingatkan, belum ditolak. Produksi yang sudah ditutup tidak diperbaiki.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_mrp_shopfloor,clickerp_help` dan mulai ulang server. Tidak ada migrasi.

# PR_TERAKHIR — Langganan hanya menagih masa yang dilayani (`clickerp_subscriptions`)

- **Tagih Sekarang.** Periode yang sudah dimulai langsung ditagih. Yang belum dimulai ditanyakan dulu, lengkap dengan periode dan jumlah termasuk pajak. Tiga klik bersamaan menghasilkan satu faktur.
- **Lanjutkan setelah jeda.** Bila ada periode yang terlewat, sistem bertanya sekali: mulai dari tanggal baru (bawaan) atau tagih juga masa jeda. Jeda pendek yang belum melewati jadwal tagih tetap langsung dilanjutkan.
- **Penutupan terjadwal.** Kontrak yang berhenti di akhir periode tidak lagi ditagih satu periode tambahan pada hari penutupannya.
- **Perpanjang.** Hanya jasa berulang yang disalin. Biaya sekali bayar yang ditinggalkan disebutkan di catatan pesanan.
- **Asisten AI** berhenti di jendela pertanyaan dan tidak menjawabnya sendiri; perilaku ini sudah ada sebelumnya.
- **Hasil tes:** 19 tes baru, semuanya bersama tes lama langganan lulus (45). Jumlah yang ditampilkan sama dengan faktur nyata pada 41 kontrak simulasi. Sebelas tes `clickerp_ai_native` dan satu tes `clickerp_roles` gagal di salinan data simulasi, dan gagal persis sama di `master`.
- **Dicoba di layar** sebagai penjual: Tagih Sekarang, Lanjutkan, dan Perpanjang.
- **Belum diuji:** kontrak nyata, dan plan yang diselaraskan ke awal periode di luar tes otomatis. Penutupan lewat portal pelanggan juga belum dicoba.
- **Batasan:** sisa periode yang sudah dibayar sebelum jeda tidak dihitung otomatis.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_subscriptions,clickerp_help` dan mulai ulang server. Tidak ada migrasi.

# PR_TERAKHIR — Variasi pekerjaan proyek, teknisi, produksi, IT, dan manajer di Pusat Panduan (`docs/tutorials`, `clickerp_help`)

Sepuluh kasus baru untuk pekerjaan yang sering ditemui tetapi tidak persis sama setiap kali. Delapan puluh delapan dari 126 kasus kini tertulis.

- **Isi.** Proyek (SLP-L2-01 dan 02), Teknisi (QCK-L2-01), Produksi (PRD-L2-01), IT dan Markom (ITM-L2-01 sampai 05), dan Manajer (MGT-L2-01).
- **Tidak ada perubahan kode.** Hanya artikel, indeks, dan dokumen.
- **Belum ditulis:** 38 kasus, sebagian besar kasus kendali (L4) dan sebagian variasi SDM.
- **Hasil tes:** 20 tes server di `clickerp_help` di salinan data simulasi 2026, 0 gagal. Alat panduan 31 tes; `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus.
- **Dicoba:** alur utama setiap kasus dijalankan di salinan data simulasi 2026 dengan akun peran yang bersangkutan, lewat fungsi yang sama dengan tombolnya. Shop Floor dan Perincian komponen juga dibuka di layar.
- **Belum diuji:** aplikasi AI sungguhan, website sungguhan, dan pelacakan nomor seri pada produksi nyata, karena data simulasi belum memakainya. Sebagian jalan cadangan di tabel Jebakan Umum juga belum dicoba. Isinya belum dibaca orang yang mengerjakannya sehari-hari.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_help` dan mulai ulang server. Tidak ada migrasi. Bila daftar peluang dipasang, salin ulang `_friction/` lalu jalankan `build-index`.

# PR_TERAKHIR — Salinan lampiran mengikuti izin data asalnya (`clickerp_documents`, `clickerp_roles`)

Perbaikan keamanan. Lampiran karyawan, slip gaji, penilaian, dan transaksi disalin otomatis ke folder Dokumen, dan sebelumnya salinannya mengikuti izin folder, bukan izin data asalnya.

- **Salinan lampiran** hanya terbaca oleh orang yang boleh membuka data asalnya, orang di daftar **Izin**, dan Administrator Dokumen. Berlaku untuk pencarian, pembacaan langsung, versi, unduhan, zip, dan duplikatnya.
- **Mengunggah tidak memberi hak membaca.** Pengunggah pertama tidak lagi menjadi pemilik sub-folder otomatis.
- **Hanya untuk Peran** membatasi folder beserta sub-foldernya. Sejak awal, SDM untuk petugas SDM, Keuangan untuk bagian keuangan dan Direktur, dan Legal untuk Direktur.
- **Akses folder** (pemilik, akses, peran, tautan berbagi) hanya diubah oleh pemiliknya, editor di daftar Izin, atau Administrator Dokumen. Tautan berbagi folder tidak menyertakan salinan lampiran.
- **Pembaruan:** salinan lama ikut ditandai, termasuk yang ada di Sampah. Folder yang aksesnya sudah Anda atur sendiri tidak diubah.
- **Belum berubah:** lampiran lewat kotak pesan belum ikut tersalin, dan belum ada peran khusus bagian legal.
- **Hasil tes:** 20 tes baru lulus. Dari 806 tes modul terkait, 51 gagal, dan semuanya juga gagal di `master` karena memakai database berisi data dan setelan simulasi.
- **Dicoba di salinan data simulasi setahun:** untuk 12 jenis data, selain Administrator tidak ada akun yang membaca salinan melebihi data asalnya. Berkas lama yang tadinya terbaca akun penjualan dan gudang tertutup setelah pembaruan. Belum diuji di data perusahaan yang sebenarnya.

# PR_TERAKHIR — SDM Terpadu, Gelombang 3 (`clickerp_hcm_growth`, `clickerp_hcm_recruit`, `clickerp_hcm_insight`, `clickerp_dashboard`, `clickerp_roles`)

**Ada di cabang `feat/smart-hcm-integrated`. Belum digabung dan belum dipasang di server.**

Penilaian, keahlian, perekrutan, dan suara karyawan memakai data yang sudah tercatat, dan semua keputusannya tetap di tangan orang.

- **Penilaian berbobot.** Angka kinerja, sasaran, penjualan, dan layanan terisi sendiri beserta buktinya. Yang datanya kurang ditahan, bukan dianggap nol.
- **Radar Beban** menyebut penyebab beban tinggi. **Tambahan Orang** diajukan atasan, diputuskan orang lain, dan hanya menambah target lowongan.
- **Peta Keahlian** menandai yang hanya dikuasai satu orang. Pelatihan yang lulus menaikkan tingkatnya dan masuk ke riwayat.
- **Perekrutan.** Lembar wawancara terpisah, tahap Penawaran yang terkunci sampai lembarnya cukup, dan satu tombol menjadi karyawan yang aman diklik dua kali.
- **Survei tanpa nama.** Nama dan waktu mengisi tidak disimpan bersama jawaban. Kelompok kecil disembunyikan, termasuk yang bisa ditebak dari selisih.
- **Simulasi Tim** menghitung dampak tanpa mengubah data asli. **Lima Hal Minggu Ini** dan sudut pandang **Pimpinan SDM** merangkum yang mendesak.
- **Hasil tes:** 263 tes data karyawan, waktu kerja, pengembangan, perekrutan, wawasan, dan dasbor, lalu 276 tes gaji, komisi, dan aturan tampilan (sebagian sama), di database yang memuat hampir semua modul. Satu tes gagal di tiap putaran karena tesnya memakai hari yang keliru lewat tengah malam; setelah dibetulkan, 95 tes yang terkait lulus semua.
- **Setelah digabung dengan `master`:** 404 lalu 646 tes. Tiga kegagalan milik SDM Terpadu dibetulkan dan diuji ulang, 222 dari 222 lulus. Sisanya: satu tes Konfirmasi Order yang bergantung jam, dua tes setelan yang butuh modul Website dan Alamat, dan satu tes lembur lewat tengah malam yang juga gagal tanpa perubahan ini. Rinciannya di `docs/hcm/LAPORAN_AKHIR.md`.
- **Dicoba di layar** dengan akun Manajer SDM, atasan, dan karyawan: penilaian, radar beban, tambahan orang, pelatihan, perekrutan sampai masuk kerja, survei dari dibuka sampai hasilnya terbaca, simulasi, dan dasbor.
- **Dipasang di salinan data simulasi setahun:** data lama sama persis, slip tiga bulan terakhir tidak berubah saat dihitung ulang, dan semua layar SDM terbuka untuk setiap akun yang berhak.
- **Belum diuji:** bantuan AI dengan penyedia sungguhan, CV sungguhan, dan perusahaan dengan ratusan karyawan.
- **Batasan:** biaya di simulasi adalah perkiraan dari gaji pokok dan lembur. Usulan pelatihan untuk produk baru dibuat sendiri. Orang yang memegang server dan memantau database selama survei berjalan masih bisa menebak penjawabnya.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_hcm_growth,clickerp_hcm_recruit,clickerp_hcm_insight -u clickerp_hcm,clickerp_hcm_time,clickerp_dashboard,clickerp_roles,clickerp_help` dan mulai ulang server. Gelombang 1 dan 2 harus ikut terpasang. Tahap perekrutan bawaan berganti nama; yang sudah diubah pengguna dibiarkan.

# PR_TERAKHIR — SDM Terpadu, Gelombang 2 (`clickerp_hcm_payroll`, `clickerp_hcm_commission`, `clickerp_payroll`, `clickerp_hcm`, `clickerp_roles`)

**Ada di cabang `feat/smart-hcm-integrated`. Belum digabung dan belum dipasang di server.**

Gaji diperiksa orang lain sebelum dikunci, komisi dihitung dari uang yang sudah diterima, dan kasbon terpotong sendiri. Mesin hitung gajinya tetap yang sudah ada.

- **Kirim, setujui, kunci.** Penyiap tidak bisa menyetujui gajinya sendiri. Penguncian bisa sekaligus atau oleh orang ketiga. **Mati sejak awal**, dinyalakan di Kebijakan SDM.
- **Kejanggalan.** Slip ganda, rekening yang baru diganti, gaji yang berubah jauh, tarif yang belum diperiksa, dan lainnya disebut beserta cara membereskannya. Angka gaji tidak pernah diubah sendiri.
- **Pemeriksaan Tarif.** Setiap tarif pajak dan BPJS mencatat sumber, versi, dan pemeriksanya, dalam kalimat yang terbaca.
- **Asal angka.** Karyawan dan pemeriksa bisa membuka asal setiap angka slip. Aturan yang dipakai disimpan saat dikunci.
- **Kasbon** diajukan dari Kepegawaian Saya, dibayar Keuangan, lalu dicicil dari slip. **Klaim biaya** diperiksa dua orang.
- **Komisi** bertingkat, bisa dibagi, ditahan bila modalnya masih perkiraan, dan ditarik kembali oleh retur.
- **Empat kartu Insights** baru untuk gaji, komisi, klaim biaya, dan slip.
- **Hasil tes:** 125 tes penggajian, pemeriksaan gaji, dan aturan tampilan dijalankan di database yang memuat hampir semua modul; satu galat karena nama akun ujinya bentrok, lulus setelah diperbaiki. 30 tes komisi dan kebijakan serta 81 tes waktu kerja, gaji Indonesia, dan kasbon juga lulus.
- **Dicoba di layar** dengan akun Manajer SDM, Keuangan, atasan, dan karyawan: skema komisi sampai terkunci, kasbon dari pengajuan sampai cicilan, memeriksa tarif, serta gaji dari hitung sampai terkunci. Gaji, komisi, dan potongannya cocok dengan hitungan tangan.
- **Belum diuji:** gaji perusahaan yang sebenarnya, dan angka tarif terhadap peraturan resminya. Tarif bawaan berstatus **belum diperiksa** sampai orang yang berhak memastikannya.
- **Batasan:** komisi diakui saat faktur lunas penuh. Perusahaan yang gajinya tidak dijurnal tidak mendapat pengurangan piutang kasbon otomatis. Pemberitahuan slip hanya di aplikasi dan tidak menyebut jumlahnya.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_hcm_payroll,clickerp_hcm_commission -u clickerp_hcm,clickerp_payroll,clickerp_roles,clickerp_dashboard,clickerp_help` dan mulai ulang server. Gelombang 1 harus ikut terpasang. Slip lama tidak diubah.

# PR_TERAKHIR — SDM Terpadu, Gelombang 1 (`clickerp_hcm`, `clickerp_hcm_time`, `clickerp_approvals`, `clickerp_roles`)

**Ada di cabang `feat/smart-hcm-integrated`. Belum digabung dan belum dipasang di server.**

Urusan karyawan dari hari pertama sampai hari terakhir kini di satu tempat, tanpa data karyawan kedua: semuanya menempel di Karyawan, Kehadiran, dan Cuti yang sudah dipakai.

- **Kebijakan SDM** berisi semua aturan perusahaan, per perusahaan, dengan panduan pengaturan tujuh langkah. Tidak ada aturan perusahaan yang ditanam di kode.
- **Data pribadi** (KTP, NPWP, BPJS, dan sejenisnya) tampil tersamar. Yang membukanya tercatat di Jejak Akses.
- **Dokumen dan aset.** Dokumen punya versi dan pengingat habis berlaku. Barang kantor diserahkan dan dikembalikan dengan catatan.
- **Rekening gaji** diganti lewat pengajuan yang diperiksa orang lain. Karyawan bisa mengajukannya sendiri.
- **Masuk dan keluar kerja.** Langkahnya selesai sendiri mengikuti data. Pekerjaan orang yang keluar dipindai di semua modul, lalu dialihkan, sebelum akunnya ditutup.
- **Absensi dan cuti.** Impor mesin absen, koreksi lewat atasan, daftar masalah absensi, area absen, hak cuti tahunan, dan hari libur.
- **Pengganti penyetuju.** Selama seseorang cuti, permintaan yang menunggunya diputuskan penggantinya, lalu kembali sendiri.
- **Kepegawaian Saya** untuk setiap karyawan, **dasbor SDM**, dan lima kartu Insights.
- **Hasil tes:** 155 dari 155 tes SDM, panduan, dan aturan tampilan lulus di database yang memuat hampir semua modul. Dalam uji yang lebih lebar (842 tes), yang masih gagal hanya tes yang juga gagal tanpa perubahan ini di database kosong.
- **Dicoba di layar** dengan akun Manajer SDM, Keuangan, atasan, dan karyawan: panduan pengaturan sampai selesai, membuka data tersamar, impor mesin absen, koreksi, dokumen, aset, ganti rekening, masuk kerja, dan keluar kerja.
- **Belum diuji:** berkas dari mesin absen sungguhan dan sandi database dengan kunci sungguhan.
- **Batasan:** lokasi absen dari peramban bisa dipalsukan, jadi hanya petunjuk. Data yang bersandi tidak bisa dicari. Nomor rekening dan status PTKP tersamar, tetapi tidak bersandi. Jumlah percakapan WhatsApp orang yang keluar dilihat di OmniCRM.
- **Pemasangan:** cadangkan database, lalu `-i clickerp_hcm,clickerp_hcm_time -u clickerp_approvals,clickerp_roles,clickerp_dashboard,clickerp_help` dan mulai ulang server. Data karyawan yang ada tidak diubah. Sandi database memerlukan `HCM_ENCRYPTION_KEY` di `.env` dan baru aktif setelah Administrator menyalakannya.

# PR_TERAKHIR — PPN dobel kredit, rekening bank kosong, dan alamat proyek (`clickerp_l10n_id_tax`, `clickerp_payment_batch`, `clickerp_address`, `clickerp_roles`)

Tiga kelemahan yang ditemukan saat menulis panduan keuangan dan penjualan.

- **Masa PPN.** Tanggal Faktur Pajak dan status kredit tidak bisa diubah bila fakturnya sudah diperhitungkan di masa tertutup, kecuali tanggalnya tetap di masa yang sama. Saat menghitung masa lain, faktur itu dilewati dan disebutkan di riwayat. PPN masukan yang belum pernah dikreditkan tetap bisa dikreditkan belakangan.
- **Berkas bank.** Validasi dan pembuatan berkas menolak penerima tanpa rekening untuk semua format, dengan namanya. Rekening tunggal yang baru diisi di kontak langsung dipakai; bila lebih dari satu, orang yang memilih. Bila gerbang persetujuan batch aktif, rekeningnya dilengkapi dan diperiksa saat diajukan, jadi penyetuju melihat rekening yang akan dibayar.
- **Alamat Tujuan.** Isiannya tampil di pesanan bila pelanggan punya dua alamat pengiriman atau lebih, tanpa menyalakan pengaturan Alamat Pelanggan. Ada pengingat selama alamatnya masih pilihan otomatis. `clickerp_order_confirm` hanya berubah letak isian Ekspedisinya, supaya tetap di bawah alamat.
- **Hasil tes:** 403 tes server di database bersih, semuanya lulus: pajak, pembayaran batch, alamat, Konfirmasi Order, penawaran, kendali penjualan, dan 91 tes gabungan di `clickerp_roles`. Dua tes perlu data uji tambahan: satu pemasok kini diberi rekening, dan satu tes penawaran memerlukan metode pembayaran yang tidak ada di database bersih. Alat panduan 31 tes. Isian alamat dan penolakan berkas bank dicoba di layar, dan penguncian PPN dijalankan di salinan data simulasi 2026 dengan akun akuntan.
- **Batasan:** alamat bertipe Pengiriman di tab **Alamat Lain** belum ditawarkan di pesanan. Pengingat alamat tidak menahan konfirmasi. Unggah berkas ke bank dan pelaporan Coretax sungguhan belum dicoba.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_l10n_id_tax,clickerp_payment_batch,clickerp_address,clickerp_order_confirm,clickerp_roles,clickerp_help` dan mulai ulang server. Tidak ada migrasi data.

# PR_TERAKHIR — Variasi pekerjaan penjualan, keuangan, dan pembelian di Pusat Panduan (`docs/tutorials`, `clickerp_help`)

Lima belas kasus baru untuk pekerjaan yang sering ditemui tetapi tidak persis sama setiap kali, misalnya penawaran berisi barang ready dan indent, termin yang lebih panjang dari standar, PPh 23 atas jasa, atau membandingkan tiga pemasok. Enam puluh lima dari 114 kasus kini tertulis.

- **Isi.** Penjualan (SLB-L2-01 sampai 03), Admin Penjualan (ADS-L2-01 sampai 03), Keuangan (FIN-L2-01 sampai 03), Pembelian (PUR-L2-01 sampai 05), dan Markom (ITM-L1-01). Peran yang menerima estafetnya juga bisa membaca kasus yang menyangkut mereka.
- **Tidak ada perubahan kode.** Hanya artikel, indeks, dan dokumen.
- **SDM belum.** Sebelas kasusnya menunggu pekerjaan SDM yang sedang berjalan, supaya tidak ditulis dua kali.
- **Hasil tes:** 20 tes server di `clickerp_help` di salinan data simulasi 2026, 0 gagal. Alat panduan 31 tes; `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus. Tes antarmuka di peramban tidak diulang karena kodenya tidak berubah.
- **Dicoba:** alur utama setiap kasus dijalankan di salinan data simulasi 2026 dengan akun yang memegang satu peran, lewat fungsi yang sama dengan tombolnya. Nama tombol dan isian dicocokkan di layar. Hak baca dan tautan kelima belas kasus diperiksa dengan sebelas akun.
- **Belum diuji:** email janji temu, unggah berkas ke bank, dan pelaporan Coretax sungguhan, serta sebagian jalan cadangan di tabel Jebakan Umum. Isinya belum dibaca orang yang mengerjakannya sehari-hari. Ketentuan pajaknya sebaiknya dibaca dulu oleh yang memegang pajak di perusahaan Anda.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_help` dan mulai ulang server. Tidak ada migrasi. Bila daftar peluang dipasang, salin ulang `_friction/` lalu jalankan `build-index`.

# PR_TERAKHIR — Stock Status mengikuti stok, hari indent menjadi tanggal kirim (`clickerp_quotation`)

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026.**

Penawaran bisa menulis Ready untuk barang yang sudah dipesan pelanggan lain, dan "Indent 45 hari" dijadwalkan kirim hari itu juga. Keduanya diperbaiki tanpa tombol tambahan.

- **Selama draf** Stock Status dihitung dari stok bebas setiap kali dibaca, dicetak, atau dikirim: `Ready`, `Ready 2, sisanya Indent 45 hari`, atau `Indent 45 hari`. Produk yang sama di dua baris berbagi stok yang sama.
- **Setelah terkirim** isinya tetap. Bila barang yang dijanjikan Ready ternyata habis, pita kuning menyebut barangnya. Membatalkan revisi tetap bisa walau stoknya sudah bergerak.
- **Lama indent** diambil dari versi penawaran produk, Lama Waktu produk, lalu lama kirim pemasok. Lama kirim 1 hari adalah bawaan kolomnya, jadi tidak dianggap janji.
- **Tanggal kirim** mengikuti hari indent yang tertulis, dihitung dari tanggal konfirmasi. Lama Waktu baris dan Janji Pengiriman yang diisi sales didahulukan.
- **Pengaturan baru** di Format Penawaran: **Sebut Stok Sebagian** dan **Pakai Lama Kirim Pemasok**. Keduanya menyala sejak awal.
- **Hasil tes:** kode ini digabung dengan Kebijakan Penggajian lalu dipasang di database bersih. Dari 565 tes penawaran dan modul terkait, 27 di antaranya baru, semuanya lulus; `TestRevision.test_11` perlu cara bayar contoh lebih dulu karena database bersih tidak punya. Dari 441 tes `clickerp_roles` dan `clickerp_payroll`, tiga gagal dan bukan dari perubahan ini: `TestDefaultViews` 02 dan 03 serta `TestWarehouse.test_early_morning_schedule`.
- **Pembaruan dicoba** di salinan data simulasi 2026: isi 95 ribu baris lama sama sebelum dan sesudahnya, dan teks ketikan di draf terbawa.
- **Dicoba di layar** dengan akun Staf Penjualan: jumlah diubah, surat dicetak, penawaran dikirim, stok dihabiskan pesanan lain, lalu dikonfirmasi. Jadwal ketiga barangnya 30, 45, dan 21 hari dari tanggal konfirmasi.
- **Belum diuji:** pengiriman WhatsApp sungguhan. Status yang dipakai pesan WhatsApp dan surat dihitung dari stok yang sama.
- **Batasan:** satu baris punya satu tanggal kirim, jadi barang yang siap sebagian dijadwalkan pada tanggal sisanya; Gudang boleh mengirimnya lebih dulu. Barang yang sedang dalam perjalanan belum memperpendek hari indent. Stok yang berubah saat jendela email terbuka tidak mengubah PDF yang sudah terlampir. Penawaran terkirim dan pesanan lama tidak diubah.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_quotation,clickerp_help` dan mulai ulang server. Ada skrip migrasi yang mengganti nama satu kolom, jadi kembali ke versi lama harus lewat cadangan.

# PR_TERAKHIR — Mencegah uang keluar dua kali (`clickerp_payment_batch`, `clickerp_duplicate_guard`)

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026.**

Dua jalan yang bisa membuat pemasok terbayar dua kali ditutup: batch pembayaran yang dibuka lalu dikirim lagi, dan tagihan pemasok yang dicatat tanpa nomor.

- **Batch pembayaran.** Kembali ke Draf untuk batch keluar perlu alasan, pernyataan bahwa bank belum memproses berkasnya, dan hak Administrator Akuntansi. Berkas berikutnya bernomor versi, termasuk nomor pesannya. Satu batch satu mata uang.
- **Jalan samping ikut ditutup.** Batch yang pernah dikirim tidak bisa dihapus, statusnya tidak bisa diubah langsung, dan pembayarannya tidak bisa dipindah ke batch lain. Akuntan juga tidak bisa membatalkan pembayaran yang sudah ada di berkas bank.
- **Nomor tagihan pemasok.** Bila kosong, jendela kecil muncul saat **Konfirmasi** pada tagihan dari order pembelian. Nomornya diisi di sana. Pemasok yang tidak memberi nomor tetap bisa dilanjutkan dan tercatat di riwayat.
- **Yang tidak berubah:** jumlah klik untuk pekerjaan yang lancar, batch masuk, tagihan tanpa order, klaim biaya, nota kredit, dan persetujuan.
- **Hasil tes:** 92 dari 92 tes kedua modul lulus di database bersih. Pembaruan dicoba di salinan data simulasi 2026: ke-23 batch lama utuh dengan total yang sama. Dari 482 tes di `clickerp_roles`, `clickerp_purchase_match`, `clickerp_help`, `clickerp_guide`, dan transfer gaji, tiga gagal dan bukan dari perubahan ini: `TestDefaultViews` 02 dan 03 membutuhkan modul yang tidak dipasang di database uji, dan `TestWarehouse.test_early_morning_schedule` juga gagal di `master`. Alat panduan 31 tes; `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus.
- **Dicoba di layar:** dengan akun Akuntan, tagihan tanpa nomor dikonfirmasi lewat jendelanya dan nomor yang mirip langsung disebut; batch divalidasi, dan **Kembali ke Draf** ditolak dengan penjelasan. Dengan akun Manajer Keuangan, batch dikembalikan dengan alasan lalu dikirim lagi sebagai versi 2.
- **Belum diuji:** unggah berkas ke bank sungguhan, termasuk apakah bank menolak nomor pesan yang sama.
- **Batasan:** sistem tidak tahu apa yang sudah diproses bank. Batch valuta asing dari rekening rupiah belum bisa dicocokkan dengan mutasinya. Jendela nomor tagihan muncul dari tombol **Konfirmasi** di formulir, bukan saat mengonfirmasi banyak tagihan sekaligus dari daftar.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_payment_batch,clickerp_duplicate_guard,clickerp_roles,clickerp_help` dan mulai ulang server. Tiga kolom baru, tanpa skrip migrasi. Bila daftar peluang dipasang, salin ulang `_friction/` lalu jalankan `build-index`.

# PR_TERAKHIR — Retur dari karantina dan koreksi gaji (`clickerp_quality`, `clickerp_payroll`, `clickerp_roles`)

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026.**

Dua kelemahan yang ditemukan saat menulis kasus khusus diperbaiki: retur ke pemasok mengurangi stok barang bagus, dan file transfer koreksi gaji memuat angka minus.

- **Retur dan pembuangan.** Dari penerimaan tempat barangnya gagal, **Retur** dan **Pembuangan** mengambil yang di karantina lebih dulu, tanpa dilepas Manajer Mutu. Jumlahnya tercatat di Peringatan Mutu dan di transfernya.
- **Koreksi gaji.** Satu orang satu jumlah bersih, di File Transfer Bank dan di batch pembayaran. Slip asal yang belum dibayar ikut selesai, dan yang kelebihan bayar disebutkan tanpa masuk file. Jendela **Bayar** menyebut jumlahnya sebelum dibayar.
- **Ikut diperbaiki.** Bonus dan potongan sekali jalan hilang saat slip yang sudah dibayar dikoreksi. **Bayar** kini ada juga di menu **Tindakan** daftar Slip Gaji, untuk memotong kelebihan dari gaji berikutnya.
- **Hasil tes:** 505 dari 508 tes lulus di database bersih (`clickerp_roles`, `clickerp_payroll`, `clickerp_quality`, `clickerp_help`), digabung dengan `master` 26 Desember 2026. Tiga yang gagal bukan dari perubahan ini: `TestDefaultViews` 02 dan 03 membutuhkan modul yang tidak dipasang di database itu dan lulus di salinan data simulasi, dan `TestWarehouse.test_early_morning_schedule` juga gagal di `master`. Pembaruan di atas salinan data simulasi: 85 tes terkait, 0 gagal, dengan gerbang persetujuan pay run dimatikan. Alat panduan 31 tes; `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus.
- **Dicoba di layar:** dengan akun Staf Gudang, 2 unit diretur dan 1 unit dibuang; stok baik tetap 16 dan karantina habis. Dengan akun Manajer SDM, tiga koreksi: slip asal belum dibayar, kurang bayar, dan kelebihan yang dipotong dari gaji berikutnya. Di sana ditemukan dan diperbaiki jumlah yang tampil dua kali lipat di jendela **Bayar**.
- **Belum diuji:** unggah file ke bank sungguhan, dan barang bernomor seri lewat layar (hanya lewat tes).
- **Batasan:** barang yang dikarantina saat kembali dari pelanggan masih harus dilepas dulu, dan **Pembuangan** dari menu Inventaris mengambil stok utama. Retur dan koreksi yang sudah terlanjur tidak dibetulkan otomatis.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_quality,clickerp_payroll,clickerp_roles,clickerp_help` dan mulai ulang server. Satu kolom baru, tanpa skrip migrasi. Bila daftar peluang dipasang, salin ulang `_friction/` lalu jalankan `build-index`.

# PR_TERAKHIR — Kasus khusus untuk setiap peran di Pusat Panduan (`docs/tutorials`, `clickerp_help`)

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026.**

Dua puluh satu kasus baru untuk keadaan yang jarang terjadi tetapi mahal bila salah, misalnya barang impor yang mundur, alat yang rusak saat kardusnya dibuka, komponen yang diganti saat produksi berjalan, atau cuti yang baru disetujui setelah gajian. Lima puluh dari 114 kasus kini tertulis, dan setiap peran punya kasus harian serta kasus khusus.

- **Isi.** Setiap kasus memuat langkah berurut, siapa yang mengerjakannya, apa yang disampaikan saat pekerjaan berpindah tangan, dan jalan cadangan bila langkahnya tertahan. Langkah yang belum dijaga sistem ditulis terus terang sebagai pekerjaan orang.
- **Tidak ada perubahan kode.** Hanya artikel, indeks, dan dokumen.
- **Lima kasus khusus belum ditulis** karena menunggu fiturnya: SLP-L3-02, FIN-L3-02, FIN-L3-03, QCK-L3-03, dan HRG-L3-03.
- **Hasil tes:** 40 tes server di `clickerp_help` dan batas peran di `clickerp_roles`, di database baru, serta 7 tes antarmuka di peramban, 0 gagal. Alat panduan 31 tes; `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus. Hak baca kedua puluh satu kasus diperiksa dengan akun menurut perannya.
- **Dicoba:** alur utama setiap kasus dijalankan di salinan data simulasi 2026 dengan akun yang memegang satu peran, lewat fungsi yang sama dengan tombolnya. Di peramban dilihat Shop Floor, pesanan penjualan, koreksi slip gaji, retur penerimaan, produk ganda, dan Delegasi; layar lainnya dicocokkan dengan definisinya.
- **Belum diuji:** pengiriman WhatsApp dan email nyata, unggah berkas gaji ke bank, penerbitan ke website sungguhan, dan sebagian jalan cadangan di tabel Jebakan Umum. Isinya belum dibaca orang yang mengerjakannya sehari-hari.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_help` dan mulai ulang server. Tidak ada migrasi. Bila daftar peluang dipasang, salin ulang `_friction/` lalu jalankan `build-index`.

# PR_TERAKHIR — Delapan rantai kerja lintas peran, dan tautan layar Pusat Panduan (`docs/tutorials`, `clickerp_help`)

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026.**

Kesembilan rantai lintas peran di Pusat Panduan kini lengkap, dari lamaran sampai gaji pertama, dari retur sampai klaim pemasok, dan dari pengingat kalibrasi sampai faktur. Mencobanya menemukan satu cacat yang sudah ada sebelumnya; perbaikannya ikut di sini.

- **Isi.** Setiap kasus memuat langkah berurut, siapa yang mengerjakannya, dan apa yang harus disampaikan saat pekerjaan berpindah tangan. Semua peran di rantainya bisa membacanya, bukan hanya bagian yang memulai.
- **Tautan layar.** Tautan di artikel dan di **Buka layarnya** kini membuka layar seperti dari menu. Sebelumnya layar yang memakai aksi server memunculkan jendela konfirmasi berbahasa Inggris. Tautan yang dibuka di tab baru masih memunculkannya.
- **Hasil tes:** `clickerp_help` 20 tes server di database baru dan 7 tes antarmuka di peramban, 0 gagal. Satu tes antarmuka baru, yang gagal lebih dulu tanpa perbaikannya. Alat panduan 31 tes; `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus. Hak baca kesembilan rantai diperiksa dengan akun menurut perannya.
- **Dicoba:** setiap rantai dijalankan sampai akhir di salinan data simulasi 2026. Layar kuncinya dilihat di peramban; langkah lainnya dijalankan lewat fungsi yang sama dengan tombolnya.
- **Batas peran baru:** setelah batas tiap peran dirapikan, langkah yang bergantung pada hak dijalankan ulang dengan akun yang memegang satu peran saja, termasuk Staf Gudang, Staf Pembelian, Admin Penjualan, dan Direktur. Enam kasus disesuaikan, misalnya Staf Pembelian tidak bisa membuka pesanan penjualan, dan hak melepas karantina hanya ikut peran Manajer Produksi.
- **Belum diuji:** email undangan dan tanda tangan yang benar-benar keluar, unggah berkas gaji ke bank, tanda tangan pelanggan di ponsel, dan penerbitan ke website sungguhan. Isinya belum dibaca orang yang mengerjakannya sehari-hari.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_help` dan mulai ulang server. Tidak ada migrasi. Bila daftar peluang dipasang, salin ulang `_friction/` lalu jalankan `build-index`.

# PR_TERAKHIR — Satu kasus panduan untuk setiap peran, dan tiga perbaikan (`docs/tutorials`, `clickerp_quotation`, `clickerp_documents`, `clickerp_quality`)

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026.**

Sembilan kasus baru, sehingga setiap peran di Pusat Panduan punya paling sedikit satu. Mencobanya di layar menemukan tiga cacat yang sudah ada sebelumnya; ketiganya diperbaiki di sini.

- **Jendela email.** Siapa pun di luar tim Penjualan mendapat galat akses saat membuka jendela email di dokumen apa pun, karena daftar templat penawaran dibaca dengan hak pengguna. Kini daftarnya dihitung oleh sistem; isi templatnya tetap mengikuti hak Penjualan.
- **Unggah dari halaman rekaman.** **Unggah File** kini membawa rekaman asalnya. Berkas yang terlanjur di Kotak Masuk tidak dipindahkan otomatis.
- **Pita mutu di order produksi** hanya tampil bila ada pemeriksaan yang gagal.
- **Hasil tes:** 201 tes di empat modul, 0 gagal, di salinan bersih cadangan server utama dengan tabel kurs dikosongkan. Tiga tes baru, semuanya gagal lebih dulu tanpa perbaikannya. Alat panduan 31 tes; `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus. Hak baca kesembilan kasus diperiksa dengan sepuluh akun.
- **Belum diuji:** email yang benar-benar keluar, sebagian jalan cadangan di tabel Jebakan Umum, dan delegasi persetujuan sampai diputuskan penggantinya. Isinya belum dibaca orang yang mengerjakannya sehari-hari.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_documents,clickerp_quality,clickerp_quotation,clickerp_help` dan mulai ulang server. Tidak ada migrasi. Bila daftar peluang dipasang, salin ulang `_friction/` lalu jalankan `build-index`.

# PR_TERAKHIR — Diskon dan harga khusus ikut ke atasan (`clickerp_pi_sourcing`, `clickerp_pi_pricing`, `clickerp_quotation`)

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026.**

Penyetuju Diskon yang mengajukan diskon penawaran atau harga khusus kini diputuskan atasannya. Bila tidak punya atasan yang berhak, ia tetap memutuskan sendiri dengan **Ajukan & Setujui**, dan riwayatnya ditandai *Disetujui Sendiri*.

- **Atasan yang berhak** adalah atasan terdekat yang juga Penyetuju Diskon. Yang tidak memegang peran itu dilewati, karena tidak boleh melihat biaya dan laba. Hak akses siapa pun tidak bertambah.
- **Di layar:** tombol **Ajukan & Setujui** hilang bila ada atasan yang memutuskan, dan nama atasannya tertulis di jendela pengajuan. Server menolak hal yang sama, juga dari halaman Persetujuan.
- **Tidak berubah:** pengajuan staf yang bukan penyetuju tetap ke semua Penyetuju Diskon. Termin, DP, minimum pesanan, pemasok, dan analisis biaya tetap tidak boleh diputuskan pemohonnya.
- **Pengajuan yang sudah menunggu** saat pembaruan dipasang tetap bisa diputuskan penyetuju lain di daftarnya, tetapi tidak lagi oleh pemohonnya bila ia punya atasan yang berhak.
- **Hasil tes:** 885 tes di sebelas modul terkait, 0 gagal, di salinan cadangan server utama 26 Desember 2026 pukul 04.56 dengan tabel kurs dikosongkan. Lima tes baru. Jalur dengan atasan (diskon dan harga khusus) dan jalur tanpa atasan (diskon) juga dicoba di layar; di sana ditemukan dan diperbaiki satu teks yang salah tampil, lalu tes diskon, harga khusus, dan panduan diulang.
- **Belum diuji:** karyawan yang punya data di lebih dari satu perusahaan.
- **Pemasangan:** cadangkan database, lalu `-u clickerp_pi_sourcing,clickerp_pi_pricing,clickerp_quotation,clickerp_help` dan mulai ulang server. Tidak ada migrasi.

# PR_TERAKHIR — Penyetuju yang mengajukan sendiri (`clickerp_approvals`)

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026**, menyusul tiga perbaikan layar di bawah. Uji gabungannya: 1.067 tes, 0 gagal.

Bila pengaju juga penyetuju di kategorinya, atasannya yang memutuskan. Bila tidak punya atasan, ia memutuskan sendiri dan itu tercatat di riwayat.

- **Atasan** dibaca dari data karyawan, dari yang terdekat ke atas. Yang tanpa akun aktif atau tanpa akses ke perusahaan permintaan dilewati. Kewajiban dan urutannya ikut pindah, dan tidak ada penyetuju kembar.
- **Berlaku** untuk permintaan umum, gerbang transaksi, dan permintaan yang dikirim ulang. Mengajukan atas nama orang lain, setujui paksa, dan delegasi tidak mengembalikan keputusannya ke pengaju.
- **Pengecualian tagihan** yang diajukan satu-satunya penyetujunya kini naik ke atasannya, bukan ditolak. Tanpa atasan tetap harus diajukan rekan lain.
- **Tidak berubah:** termin, pemasok, dan konten menyusun penyetujunya sendiri. Diskon penawaran dan harga khusus menyusul di bagian di atas.
- **Perubahan kebiasaan:** penyetuju yang digantikan atasannya tidak bisa lagi membuat permintaan atas nama orang lain, sama seperti staf biasa. Petugas persetujuan tetap bisa.
- **Hasil tes:** di salinan cadangan server utama 26 Desember 2026 pukul 04.56 dengan tabel kurs dikosongkan. `clickerp_approvals` 47 tes, `clickerp_roles` dan `clickerp_help` 377 tes, dua belas modul pemakai lain 631 tes; 0 gagal. Kedua jalur juga dicoba di layar.
- **Belum diuji:** susunan atasan perusahaan yang sebenarnya, dan karyawan yang punya data di lebih dari satu perusahaan.
- **Pemasangan:** perbarui `clickerp_approvals`, lalu mulai ulang server. Tidak ada migrasi. Permintaan yang sudah terkirim tidak berubah.

# PR_TERAKHIR — Tiga gangguan kecil (rekonsiliasi bank, penawaran, Isian Cepat)

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026.**

- **Rekonsiliasi bank:** Batalkan tidak lagi memanggil server dengan id -1, jadi kotak merahnya hilang. Barisnya terbuka lagi untuk dicocokkan ulang.
- **Penawaran:** pita merah menyebut penerima dan sebab email yang gagal, dengan tombol **Kirim Ulang**. Hanya untuk draf dan penawaran terkirim, dan hanya penerima yang dituju; salinan ke rekan yang gagal tidak dihitung. Panduan "Penawaran sudah di tangan pelanggan" tidak tampil selama pitanya ada. Statusnya tidak diubah.
- **Isian Cepat:** pelanggan yang hanya mirip tidak dicentang, dan nama barunya tetap ditawarkan. Mencentang yang satu melepas yang lain. Nama yang persis sama kini dinilai **Cukup yakin** bila hanya satu kontak yang memakainya, supaya tetap tercentang.
- **Hasil tes:** 18 tes baru: 13 di server dan 5 di antarmuka. Yang menguji perbaikan gagal lebih dulu, lalu semuanya lulus. Dari 938 tes modul terkait, 4 gagal; keempatnya juga gagal di kode sebelum perubahan ini pada DB uji yang sama. Ketiganya dicoba di layar.
- **Belum diuji:** kegagalan dari server email sungguhan, termasuk email yang ditolak belakangan oleh server penerima.
- **Dampak pada data:** satu kolom baru di pesanan, tanpa skrip migrasi. Email yang gagal sebelum pembaruan ini tidak ditandai.
- **Memasang:** cadangkan database, lalu `-u clickerp_bank_reconcile,clickerp_quotation,clickerp_smartfill,clickerp_pi_inquiry,clickerp_help`.

# PR_TERAKHIR — Kasus harian Pusat Panduan (`docs/tutorials`)

Sembilan kasus harian untuk Penjualan, Admin Sales, Finance, dan Gudang. Hanya isi panduan dan dua tes yang berubah; tidak ada logika bisnis atau data yang disentuh.

- **Dicoba:** alur utama setiap kasus dijalankan di layar memakai salinan data simulasi 2026 dan akun menurut perannya. Hak baca kesembilan kasus diperiksa dengan empat akun.
- **Hasil tes:** `clickerp_help` 20 tes, alat panduan 31 tes, semuanya lulus. `validate`, `tinjau --ketat`, dan `periksa_readme.py` lulus.
- **Belum diuji:** pengiriman WhatsApp, pembacaan struk otomatis, persetujuan dan penggantian biaya setelah diajukan, serta menyimpan kontak baru dengan alasan. Sebagian jalan cadangan di tabel Jebakan Umum hanya dicocokkan dengan kode atau tombolnya. Isinya belum dibaca orang yang mengerjakannya sehari-hari.
- **Pemasangan:** tidak ada migrasi. Bila daftar peluang dipasang, salin ulang `_friction/` lalu jalankan `build-index`.

# PR_TERAKHIR — Kunci keputusan persetujuan (`clickerp_approvals`)

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026**, bersama tiga bagian di bawah.

## Uji gabungan keempat bagian
- Seluruh modul ClickERP di salinan cadangan 26 Desember 2026 pukul 04.56, dengan tabel kurs dikosongkan: 2.677 tes, 0 gagal.
- Tes antarmuka: 24 dari 24 lulus. Pusat Panduan dan formulir persetujuan dilihat di peramban.
- Di salinan data simulasi 2026, 153 tes dan kelompok tes gagal karena gerbang, aturan, dan dokumen simulasinya bertabrakan dengan isi tes. 148 di antaranya gagal dengan pesan yang sama pada kode sebelum rilis; lima lainnya tes baru dengan sebab yang sama.
- **Belum diuji:** hitungan gaji oleh akuntan dan mengunggah berkas transfer ke bank sungguhan.

## Yang diperbaiki
Perbaikan keamanan pada permintaan persetujuan dan gerbang transaksi (order pembelian, batch pembayaran, batch gaji, ECO, dan gerbang lain yang memakai mixin yang sama).

- Status, keputusan, delegasi, jumlah minimum, dan tautan ke transaksi hanya ditulis sistem lewat tombol resmi, juga saat permintaan dibuat. Berlaku untuk semua pengguna, termasuk petugas persetujuan.
- Daftar penyetuju hanya bisa disusun pengaju atau petugas sebelum dikirim. Sesudahnya hanya **Delegasikan** yang menggantinya.
- Isi permintaan dan baris produknya terkunci setelah dikirim. Untuk memperbaikinya: **Batalkan**, **Kembali ke Draft**, lalu kirim lagi.
- Pada permintaan dari transaksi, nama, nominal, referensi, kontak, kategori, pemilik, dan penyetujunya selalu mengikuti transaksinya, juga setelah dikembalikan ke draf. Deskripsinya tetap bisa ditambah pengaju, dan formulirnya menampilkan yang lain hanya-baca.
- Pengaju tidak bisa menambahkan dirinya sendiri sebagai penyetuju.
- Penyetuju dari kategori yang terhapus atau diturunkan dari wajib dikembalikan saat dikirim, dan tercatat di riwayat.
- Kartu di papan persetujuan tidak bisa digeser antar status.

## Untuk pengembang
- Kode yang membuat atau menutup permintaan harus memakai `sudo()` setelah memeriksa hak penggunanya. Lihat `docs/KONVENSI_INTEGRASI.md`. Semua pemakai yang ada sudah begitu, kecuali gerbang transaksi yang kini disesuaikan.
- `TestPurchaseMatchException.test_06` diperketat: permintaan bertautan buatan sendiri kini ditolak saat dibuat. Pemeriksaan kategorinya tetap diuji sebagai lapis kedua.
- Permintaan bertautan di `test_work_performance.py` kini dibuat dengan `sudo()`, seperti yang dilakukan sistem.

## Dampak pada data yang ada
Tidak ada migrasi dan tidak ada data lama yang diubah. Pada cadangan server utama 26 Desember 2026 pukul 04.56 tidak ada permintaan berstatus Disetujui tanpa keputusan penyetuju atau tanda setujui paksa.

## Hasil tes
Di salinan cadangan server utama 26 Desember 2026 pukul 04.56, dengan tabel kurs dikosongkan karena kurs USD-nya bertabrakan dengan data tes:

- 17 tes baru. Lima belas gagal pada kode lama lalu lulus; dua lagi menjaga alur resmi dan isian formulir tetap diterima.
- `clickerp_approvals`: 33 tes, 0 gagal.
- Seluruh `clickerp_roles`: 352 tes, 0 gagal.
- Pemakai lain (`clickerp_pi_core`, `_pi_pricing`, `_pi_sourcing`, `_pi_creative`, `_pi_content`, `clickerp_sale_control`, `clickerp_quotation`, `clickerp_project`): 432 tes, 0 gagal.

## Memasang
Cadangkan database, lalu `-u clickerp_approvals`. Bila digabung bersama cabang di bawah, modul itu sudah termasuk di daftarnya.

---

# PR_TERAKHIR — File Transfer Bank di Payroll (`clickerp_payroll`)

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026.**

## Yang diperbaiki
- Bayar dengan mode File Transfer Bank selalu gagal bila ada karyawan yang punya rekening, atau bila **Sertakan yang Belum Memiliki Rekening** dicentang. Penyebabnya nama kolom lama `acc_number`; kini `account_number`. Tidak ada pemakaian lain di `addons/`.
- Slip karyawan tanpa rekening dilewati di file, tetapi tetap ditandai Dibayar tanpa pemberitahuan. Kini tetap Divalidasi, dan namanya disebutkan di jendela hasil.
- Bila tidak satu pun karyawan punya rekening, pembayarannya ditolak dengan menyebut namanya. Sebelumnya filenya kosong dan semua slip ditandai Dibayar.
- Rekening yang diisi sesudah slip dibuat kini terpakai. Tanpa ini, slip yang dilewati tidak bisa dibayar lewat file walau rekeningnya sudah diisi.
- Kolom Pemilik Rekening memakai nama pemilik di rekeningnya, bukan selalu nama karyawan.

## Tidak berubah
- Bila **Sertakan yang Belum Memiliki Rekening** dicentang, karyawan tanpa rekening masuk file dengan nomor kosong dan slipnya ditandai Dibayar.
- Mode Manual.

## Keterbatasan
- Seluruh gaji bersih ditulis ke satu rekening utama. Pembagian gaji ke beberapa rekening belum diikuti.
- Format filenya umum, bukan format unggahan bank tertentu.

## Dampak pada data yang ada
- Satu kolom baru di jendela Bayar. Tidak ada skrip migrasi, dan tidak ada slip lama yang diubah. Slip yang dulu ditandai Dibayar padahal tidak masuk file bisa dikembalikan dengan **Tandai Belum Dibayar**.

## Hasil tes
- Enam tes baru sebagai Petugas Payroll. Lima gagal dulu lalu lulus; yang keenam menjaga mode Manual tetap sama.
- `clickerp_payroll` 41 dan `clickerp_payroll_id` 12, semuanya lulus. Satu tes lama kini mencentang **Sertakan yang Belum Memiliki Rekening**, karena sebelumnya mengandalkan slip tanpa rekening yang ikut ditandai Dibayar.
- Dilihat di peramban pada salinan database dengan karyawan fiktif: pemberitahuan nama yang dilewati, filenya, dan status kedua slip.
- **Belum diuji:** mengunggah file ke bank sungguhan, dan modul lain di luar Payroll.

## Memasang
Cadangkan database, lalu `-u clickerp_payroll`, bersama modul di Lima celah P0 di bawah.

---

# PR_TERAKHIR — Lima celah P0 di kendali dan payroll

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026**, bersama Pusat Panduan di bawah.

## Yang diperbaiki
| Temuan | Sekarang |
|---|---|
| FRIC-SO-01 | Harga di bawah batas dan termin yang lebih berisiko di pesanan terkonfirmasi harus diajukan dari pesanan itu, lalu berlaku sendiri setelah disetujui |
| FRIC-APV-01 | Persetujuan gugur bila totalnya naik, atau kontak, mata uang, atau isinya berganti. Berlaku untuk order pembelian, batch pembayaran, batch gaji, dan ECO yang gerbangnya dinyalakan |
| FRIC-QC-01 | Jumlah yang gagal pemeriksaan wajib masuk lokasi karantina di luar gudang. Pengiriman ke pelanggan ditahan, dan hanya Manajer Mutu yang bisa melepasnya dengan alasan |
| FRIC-PAY-01 | Karyawan yang sudah diarsipkan ikut pay run bulan terakhirnya. Yang belum punya slip muncul di Dashboard Payroll |
| FRIC-PAY-02 | Gaji dihitung menurut nilai yang berlaku pada tiap hari kerja, dengan keterangan di slip |

## Ikut diperbaiki karena menghalangi
- `clickerp_address`: menambah jumlah pada pesanan terkonfirmasi berakhir dengan galat karena pindahan stoknya sudah digabung.
- `clickerp_ai`: langkah yang berhenti di jendela pertanyaan kini dilaporkan belum tuntas. Sebelumnya dianggap berhasil.
- `clickerp_barcode`: pesan validasi menyebut nama jendelanya, bukan nama teknis.

## Keputusan pemilik
- Harga pesanan: ditahan dan bisa diajukan.
- Setuju ulang: bila total naik berapa pun, atau isinya berganti. Penurunan nilai tetap lolos.
- Gagal uji: karantina otomatis, produksi ikut aturan yang sama.
- BPJS: dari gaji yang dibayar bulan itu.

## Keterbatasan
Yang perlu diketahui saat memakainya ada di `docs/modul`. Rincian lain dicatat pemilik di luar repo.

## Dampak pada data yang ada
- Kolom baru di pengajuan diskon, pengajuan syarat khusus, permintaan persetujuan, pemeriksaan mutu, gudang, dan slip gaji. Tidak ada skrip migrasi, dan tidak ada data lama yang diubah.
- Lokasi karantina dibuat saat pertama kali dipakai.

## Hasil tes
- Setiap temuan: tesnya gagal dulu, lalu lulus. `clickerp_quality` 36, `clickerp_payroll` dan `clickerp_payroll_id` 47, `clickerp_approvals` beserta gerbang 53, `clickerp_sale_control` 30, `TestDiscount` 33, semuanya tanpa kegagalan.
- Regresi modul terkait di salinan data simulasi: 1.426 tes, 3 gagal. Ketiganya tes kurs (`TestEngine.test_fx_spike`, `TestCost.test_fx_drift_cron_flags_basis`, `TestCost.test_fx_from_odoo_rate_table_and_missing_rate_warning`) yang terganggu kurs USD di data simulasi, dan lulus setelah tabel kurs uji dikosongkan.
- `clickerp_roles` diulang setelah perubahan terakhir: 350 tes, 0 gagal.
- Dilihat di peramban: jendela Barang Gagal Pemeriksaan, Lepas dari Karantina, peringatan persetujuan di order pembelian, slip dan pay run, Dashboard Payroll, serta Ajukan Termin dan Ajukan Diskon sebagai Staf Penjualan.
- **Belum diuji:** pemakaian sungguhan, hasil gaji terhadap hitungan akuntan, alur pemindai dengan perangkat fisik, dan upgrade di server asli.

## Memasang
Cadangkan database, lalu `-u clickerp_address,clickerp_approvals,clickerp_quotation,clickerp_sale_control,clickerp_quality,clickerp_payroll,clickerp_barcode,clickerp_ai,clickerp_roles`. Untuk Pusat Panduan, lihat bagian berikutnya.

---

# PR_TERAKHIR — Pusat Panduan & Studi Kasus (`clickerp_help`, `docs/tutorials`)

**Digabung ke `master` dan dipasang di server utama 26 Desember 2026.** Cara menulis dan merawat isinya: `docs/tutorials/README.md`.

## Sudah ada sebelumnya dan dipakai ulang
- Banner "Langkah Anda", bantuan layar kosong, paket peran, tema, ikon, sidebar, dan situs tutorial bergambar.

## Baru
- `docs/tutorials`: peta 745 menu, 114 kasus, dan 3 artikel lengkap.
- `tools/tutorials_tool.py` untuk memeriksa dan mengemas isinya, dan `tools/tutorials_audit.py` untuk membaca menu dari server.
- `clickerp_help`: halaman Pusat Panduan (`/help`), tombol **?** di bilah atas, dan tabel `tutorial_friction_feedback`.
- Dipakai modul lain: `getTutorialsForRoute` dan `getOnboardingChecklist`.

## Berubah di modul lain
- `clickerp_roles`: lima paket manajer mendapat hak melihat peluang penyederhanaan. Administrator mendapatkannya lewat peran manajer.
- `clickerp_dashboard`: ikon menu Pusat Panduan di sidebar.
- Pusat Panduan sendiri tidak mengubah logika bisnis.

## Daftar peluang disimpan di luar repo
Daftar bagian yang masih ribet beserta buktinya tidak ikut di-commit, karena repo ini publik. Alat, tes, dan aplikasinya jalan dengan atau tanpa daftar itu. Cara memasangnya: `docs/tutorials/README.md`, bagian "Daftar peluang disimpan terpisah".

## Keterbatasan
- 111 kasus belum ditulis; 11 di antaranya menunggu fitur.
- Usulan pengguna hanya bisa dibaca, belum bisa diberi status atau dibalas.
- Tab PR Otomasi & Friction kosong sampai daftarnya disalin ke server. Usulan pengguna tetap tampil.

## Dampak pada data yang ada
- Satu tabel baru. Tidak ada skrip migrasi, dan tidak ada data yang diubah atau dihapus.

## Hasil tes
- Modul ini: 20 tes server, 0 gagal, di database kosong tanpa kunci AI, dengan dan tanpa daftar peluang.
- Antarmuka semua modul ClickERP: 23 tes, 0 gagal, dijalankan di peramban karena wadah tidak punya peramban sendiri. Setelah daftar peluang dikeluarkan, 18 tes dari Pusat Panduan, Dashboard, Panduan, dan Tema diulang, 0 gagal.
- Alat: 31 tes, 0 gagal. `validate`, `tinjau --ketat`, `periksa_readme.py`, dan `alat/periksa.mjs` lulus.
- Regresi `clickerp_roles`, `clickerp_dashboard`, `clickerp_guide`, dan `clickerp_theme`: 415 tes. Putaran pertama 2 gagal: satu karena template modul ini melanggar aturan nama variabel (sudah diperbaiki), satu karena database uji sudah memuat kurs untuk tanggal yang dipakai tes. Keduanya lulus saat diulang. Setelah perbaikan terakhir, 102 tes yang terkait diulang, 0 gagal. Modul lain tidak dijalankan.
- Tiga kasus contoh dicoba dengan salinan data simulasi 2026 memakai akun Penjualan, Pembelian, Akuntan, dan Administrator. SLB-L1-02 dijalankan lewat layar. SLB-L3-01 dan E2E-L3-02 dijalankan lewat kode dengan hak tiap akun, lalu layar utamanya dicocokkan.
- Diperiksa di peramban: tema terang dan gelap, lebar 375 px, tab manajer, kirim usulan, dan penolakan 403 untuk sales.
- **Belum diuji:** build situs tutorial (Node di komputer ini 22.15, sedangkan situsnya meminta 22.23.4 ke atas; halamannya sudah lolos kompilasi), pengguna sungguhan, dan banyak pengguna bersamaan. Repo ini tidak punya linter; Python diperiksa dengan pyflakes dan JavaScript dengan pemeriksaan sintaks.

## Memasang
Cadangkan database, lalu `-i clickerp_help -u clickerp_dashboard,clickerp_roles`.

---

# PR_TERAKHIR — Laporan Penjualan & Pemasaran (`clickerp_sales_marketing_report`, `clickerp_roles`)

Cabang `feat/sales-marketing-report-mvp`, di atas `master` 59b5d9f. Digabung ke `master` dan dipasang di database `clickerp` pada 25 Desember 2026 (cadangan: `~/ClickERP-backups/clickerp-20261225-0156-sebelum-laporan-db.dump` dan `-filestore.tar.gz`). Rincian: `docs/laporan-penjualan.md` dan `SALES_MARKETING_REPORT_ARCHITECTURE_AUDIT.md`.

## Sudah ada sebelumnya dan dipakai ulang
- Dokumen penjualan, faktur, pembayaran, stok, dan CRM; Riwayat PJ; versi penawaran; pengajuan diskon; kontak anti-duplikat; Sign; Persetujuan; kerangka layar Kinerja Kerja; grafik Dashboard.

## Baru
- Dasbor Eksekutif, Laporan Tim, Scorecard Sales, dan Target. Semua angka langsung dari dokumen, tanpa impor.
- Satu mesin hitung untuk layar, PDF, XLSX, CSV, dan laporan terkunci.
- Kunci periode dengan nomor, revisi resmi, dan catatan tindakan. Isinya tidak bisa diubah, juga lewat SQL.
- Tanda tangan Manajer Penjualan lalu Direktur lewat Sign, dan gerbang persetujuan yang mati sejak awal.

## Berubah di modul lain
- `clickerp_performance`: kerangka layarnya bisa dipakai layar lain. Tampilannya sama.
- `clickerp_dashboard`: menu Laporan Penjualan di sidebar, dan grafik yang tidak menggambar bulan tanpa riwayat sebagai nol.
- `clickerp_roles`: hak laporan di paket Manajer Penjualan, Direktur atau Pemilik, dan Administrator.

## Keterbatasan
- Pesaing hanya diketahui dari pengajuan harga. Kepuasan pelanggan hanya untuk seluruh perusahaan. Cross-sell menunggu kategorinya dipilih.
- Waktu pembatalan pesanan tercatat sejak modul dipasang; yang lama memakai perkiraan dan ditandai.
- Faktur tidak punya riwayat penanggung jawab, jadi memakai sales yang tertulis di faktur.
- Direktur atau Pemilik tidak melihat laba kotor kecuali diberi hak lihat biaya.
- Belum ada saran di Insights dan bab tutorial bergambar.

## Dampak pada data yang ada
- Pesanan mendapat dua kolom waktu yang diisi sistem. Tidak ada skrip migrasi, dan tidak ada data yang diubah atau dihapus.

## Hasil tes
- Modul ini: 98 tes, 0 gagal.
- Regresi modul terkait (Penawaran, Riwayat PJ, Kendali Penjualan, Kinerja Kerja, Dashboard, Insights, Langganan, Proyek): 348 tes, 0 gagal.
- Paket peran dan integrasi: 327 tes, 1 gagal, yaitu `TestTickets.test_target`. Tes ini juga tercatat gagal di `master` (lihat catatan Proyek & Tugas di bawah). Uji ini pun berjalan dini hari WIB dan belum diulang siang hari. Modul lain tidak dijalankan ulang.
- Setelah regresi, templat tanda tangan diperbaiki: pemegang paket peran semula ditolak membukanya, karena Sign hanya mengenali grup yang diberikan langsung. Lima tes jembatannya diulang di dua database, 0 gagal.
- Pemasangan di database kosong: berhasil, 98 tes modul ini ditambah tes peran dan panduan lulus. Bahasa Indonesia harus dimuat lebih dulu (`--load-language=id_ID`, seperti di panduan instalasi).
- **Salinan data harian:** Proyek lalu modul ini dipasang tanpa galat, dan pembaruan ulangnya juga. Pesanan dan faktur tidak berubah. Semua halaman dan ekspor terbuka, dan penguncian dicoba lalu dibatalkan. Penjualan bersih, jumlah faktur, dan SO sama dengan hitungan SQL terpisah. Datanya masih sangat sedikit, jadi ini belum membuktikan ketepatan pada pemakaian penuh.
- Diperiksa di peramban sebagai administrator dengan data fiktif: tema terang dan gelap, lebar 375 px.
- **Belum diuji:** peran selain administrator di peramban (hanya lewat tes), pengiriman tanda tangan lewat email, ribuan pesanan, dan banyak pengguna bersamaan.

## Memasang
Cadangkan database, lalu `-i clickerp_sales_marketing_report -u clickerp_performance,clickerp_dashboard,clickerp_roles`.

---

# PR_TERAKHIR — Proyek & Tugas (`clickerp_project`, `clickerp_roles`)

Cabang `feat/kelola-kerja`, sudah disamakan dengan `master` f9f7273. Digabung ke `master` dan dipasang di database `clickerp` pada 25 Desember 2026 (cadangan: `~/ClickERP-backups/clickerp-20261225-0042-sebelum-proyek-db.dump` dan `-filestore.tar.gz`). Rincian: `docs/kelola-kerja/README.md` dan `docs/kelola-kerja/KEPUTUSAN.md`.

## Sudah ada sebelumnya dan dipertahankan
- Tugas, subtugas, dependensi, milestone, dan papan dari aplikasi Proyek; Persetujuan; aktivitas; Kinerja Kerja; Insights. Kolom dokumen asal di tugas juga sudah ada, tetapi belum tampil di layar mana pun.

## Baru
- Pekerjaan Saya terisi sendiri dari 10 jenis dokumen, ditambah persetujuan, aktivitas, dan tugas. Barisnya hilang sendiri setelah dokumennya diproses.
- Penawaran di luar syarat standar menampilkan petunjuk **Ajukan Persetujuan** di Pekerjaan Saya, lalu hilang dari daftar selama penyetuju memutuskan.
- Tugas titipan dari 13 jenis dokumen, dengan tautan dua arah. Tugasnya selesai sendiri saat dokumennya tuntas.
- **Tersedia tetapi mati sejak awal:** linimasa dan batas tugas per tahap (Pengaturan ▸ Proyek), pengukuran tugas (Kinerja Kerja ▸ Proses yang Diukur), dan tiga pengingat tugas (Insights ▸ Aturan).

## Diperbaiki
- Pelaksana tanpa hak aplikasi Proyek bisa menyelesaikan tugasnya. Formulirnya sebelumnya gagal dibuka karena bagian Layanan Lapangan.
- Status dan tombol persetujuan tampil di pesanan pembelian, batch pembayaran, batch gaji, masa PPN, dan ECO.
- Penanggung jawab baru dokumen Product Intelligence dikabari, sekali per pergantian.
- Saringan pribadi di Tanda Tangan, Mutu, dan Janji Temu.
- Semua halaman bisa digulir ke samping sejauh lebar sidebar. Penyebabnya satu elemen tersembunyi dari aplikasi situs web.

## Keterbatasan
- Dokumen yang tidak disentuh lebih dari 90 hari tidak tampil di Pekerjaan Saya. Pengiriman, produksi, lead, pelamar, dan cuti belum tampil sendiri.
- Tugas titipan ditutup paling lama 30 menit setelah dokumennya tuntas.
- Batas per tahap menghitung tugas yang tampil di papan, dan hanya memperingatkan.
- Linimasa hanya untuk satu proyek, paling banyak 500 tugas.

## Dampak pada data yang ada
- Tugas lama tidak berubah dan tidak ditutup otomatis; hanya tugas yang dibuat dari dokumen setelah pembaruan yang mengikuti dokumennya.
- 93 aturan Insights yang sudah ada tetap aktif. Tiga aturan tugas ditambahkan dalam keadaan dijeda, dan proses Tugas Proyek ditambahkan dalam keadaan tidak diukur.
- Bertambah satu proyek bersama untuk tugas titipan. Tidak ada skrip migrasi dan tidak ada data yang dihapus.

## Hasil tes
- Regresi seluruh 71 modul pada kode akhir, dibagi ke dua database hasil pembaruan dari `master`: **2.395 tes, 2 gagal**. Kedua yang gagal juga gagal pada `master` tanpa perubahan ini: `TestTickets.test_target` dan `TestDryRunAndComposer.test_invoice_templates_follow_due_date`. Dugaan penyebabnya jam uji: tesnya berjalan pukul 00.20–00.35 WIB, saat tanggal UTC masih sehari di belakang. Belum diulang pada siang hari.
- Pembaruan dari database `master` f9f7273: 67 tes, 0 gagal. Pemasangan 71 modul di database kosong: 59 tes, 0 gagal.
- Diperiksa di peramban dengan data fiktif sebagai administrator, sales, dan staf pembelian: tema terang dan gelap, lebar 1280 dan 375 px, dan jendela setinggi 600 px. Yang dicoba langsung: membuat tugas dari pesanan, menyelesaikan dan menunda, menggeser dan menarik batang linimasa, dan meminta persetujuan. Peran lainnya hanya diperiksa lewat tes.
- **Salinan data harian:** pembaruan lengkap dan pembaruan sebagian berjalan tanpa galat, dan jumlah dokumennya sama. Pembaruan sebagian semula gagal karena bidang Insights baru dibuat tanpa tanda pengenal; sudah diperbaiki dan diberi tes.
- **Belum diuji:** banyak pengguna bersamaan, proyek dengan ratusan tugas, dan menggeser linimasa dengan jari di ponsel nyata.

## Memasang
Cadangkan database, lalu `-i clickerp_project -u clickerp_approvals,clickerp_pi_core,clickerp_insights,clickerp_performance,clickerp_dashboard,clickerp_sign,clickerp_quality,clickerp_appointment,clickerp_field_service,clickerp_roles`.

---

# PR_TERAKHIR — Master Merek, Katalog Instrumen Fase P1 (`clickerp_pi_measure`)

Branch `feat/master-merek`. Digabung ke `master` dan dipasang di database `clickerp` pada 25 Desember 2026 (cadangan: `~/ClickERP-backups/clickerp-20261225-0003-sebelum-merek-db.dump` dan `-filestore.tar.gz`). Panduan: `docs/product-intelligence-capability.md`, bagian Merek. Keputusan: DK-29.

## Selesai
- **Merek** punya daftar sendiri dengan Nama Lain, negara, dan status. Nama yang sama ditolak walau beda huruf besar, spasi, atau tanda baca.
- **Usulan tanpa layar tambahan:** merek baru diketik di produk, langsung terpakai, lalu disahkan Admin Produk.
- **Gabungkan Merek** dari daftar atau form, dengan saran merek yang dipertahankan dan jumlah produk yang ikut pindah.
- **Teks merek lama** mengikuti master. Aturan harga, Inquiry, dan pencegah produk ganda tetap berjalan dan kini mengenali Nama Lain.

## Migrasi
- `20.0.0.2.0/post-migrate.py` menghubungkan teks yang ada. Ejaan yang sama digabung; yang hanya mirip dibiarkan terpisah.

## Yang berubah perilakunya
- Kolom Merek di produk kini pilihan dari daftar, bukan teks bebas. Impor dengan teks merek tetap bisa.

## Keterbatasan
- "Merek yang Resmi Dilayani" di profil pemasok masih memakai data Produsen.
- Penggabungan merek tidak memeriksa produk yang menjadi kembar sesudahnya. Jalankan pemindai Produk Ganda.

## Hasil tes
- **2.337 tes di seluruh modul ClickERP, 0 gagal** (929 di 16 modul yang memakai merek, 1.408 di modul lainnya), di atas `master` `d97134b`. 18 di antaranya khusus Master Merek.
- Sesudahnya ada satu perbaikan: profil harga yang mereknya hanya tanda seperti "-" tidak lagi dianggap berlaku untuk semua merek. Tes merek, harga, Inquiry, dan Sourcing dijalankan ulang, semuanya lulus.
- **Migrasi** diuji dari versi lama: ejaan yang beda huruf besar dan spasi menjadi satu merek, "GmbH" tetap terpisah, dan tanda "-" dibiarkan.
- **Salinan data harian:** pembaruan 26 detik tanpa galat. Produk, satuan, stok, pesanan, pembelian, faktur, kontak, dan profil harga sama persis sebelum dan sesudahnya. Belum ada produk yang mereknya terisi di sana, jadi tidak ada produk yang berubah dan daftar Merek mulai dari kosong.
- **Layar** dilihat sebagai staf dan Admin Produk: merek baru, merek mirip, Gabungkan Merek, dan ponsel 375 px, dengan tema gelap.

## Memasang
- `-u clickerp_pi_core,clickerp_pi_measure`. Tidak ada modul baru dan tidak ada langkah manual; modul lain yang bergantung ikut diperbarui.

---

# PR_TERAKHIR — Insights Rilis 2: operasional (`clickerp_insights`, `clickerp_roles`)

Cabang `feat/insights-operasional`, dari `7ca52e4`. Digabung ke `master` dan dipasang di database `clickerp` pada 24 Desember 2026 (cadangan: `~/ClickERP-backups/clickerp-20261224-2329-sebelum-insights-r2-db.dump` dan `-filestore.tar.gz`). 11 aturan baru aktif, dan `po_late` naik ke versi 2. Rancangan: `docs/insights/CETAK_BIRU_RILIS_2.md`. Panduan: `docs/insights/README.md`. Rincian teknis: `docs/insights/TEKNIS.md`.

## Selesai
- **11 aturan baru:** prospek belum dihubungi, peluang tidak bergerak, permintaan harga belum dijawab, pesanan siap ditagih, pengiriman terlambat, barang belum cukup, stok perlu dipesan ulang, tagihan jatuh tempo, pembayaran ditahan, tiket tanpa petugas, dan tiket hampir melewati target.
- **4 jenis dokumen baru** di registri: prospek, pengiriman, titik pesan ulang, dan tiket. Pesanan terkonfirmasi dan tagihan pemasok ikut lewat lingkup, sehingga aturan lama tidak melebar.
- **Tombol:** Buat Faktur dan Catat Pembayaran hanya membuka layar resminya, dan baru disebut berhasil setelah pengguna itu menyimpannya. Cek Ketersediaan melaporkan barang yang masih kurang. Buat Permintaan Pembelian membuat draf setelah konfirmasi.
- **Email ke pemasok** untuk permintaan harga dan barang terlambat. Aturan "Barang terlambat datang" diperbarui sekali, hanya bila belum pernah diubah.
- **Ringkasan ganda** disembunyikan bila semua dokumennya sudah tampil sendiri.

## Sebagian
- **Pengiriman pesan** diuji sampai layar kirimnya terbuka. Email dan WhatsApp nyata belum dicoba.
- **Kinerja** pada ribuan dokumen belum diukur; yang diuji adalah pencarian penerimanya tidak berulang.

## Terhambat
- Uji WhatsApp ujung ke ujung masih menunggu event webhook dan pemetaan pengguna di OmniCRM.

## Tertunda
- Rilis 3 (otomasi terkendali). Belum ada tindakan yang berjalan sendiri.
- Produksi.

## Berkas dan migrasi
- Baru: `clickerp_roles/tests/test_insights_operation.py`, `docs/insights/CETAK_BIRU_RILIS_2.md`.
- Diubah: `clickerp_insights/lib/registry.py`, `models/{action,context,engine,insight,rule,run,workspace}.py`; `clickerp_roles/models/insight_{bridge,catalog,message,processes,setup}.py`.
- Tidak ada kolom baru. Aturan baru terpasang saat pembaruan modul.
- Modul yang dipakai lewat API resminya: Penjualan, Akuntansi, Stok, Pembelian, CRM, Helpdesk, Pencocokan Tagihan, dan WhatsApp.

## Berbeda dari rancangan
- Tombol pemesanan ulang hanya untuk pengelola stok (di peran bawaan: Manajer Produksi), karena staf pembelian dan gudang hanya berhak membaca titik pesan ulang. Staf mendapat **Buka dokumen**.

## Pemeriksaan independen
6 temuan penting, semuanya diperbaiki dan diberi tes: menekan lagi sesudah uang muka berakhir galat, faktur lama terbaca sebagai hasil saat butuh persetujuan, tiket turun prioritas begitu lewat target, nilai siap tagih tidak dikurangi uang muka, pencarian penerima berulang pada kelompok besar, dan pemasok yang sudah membalas masih ditagih.

Dari 13 catatan kecil, 9 diperbaiki. Sisanya dibiarkan dan ditulis di "Batasnya" pada panduan: pesanan tanpa penjual, prospek yang hanya punya alamat email, dan ringkasan yang ikut tersembunyi saat dokumennya ditunda. Satu lagi adalah perbedaan rancangan di atas.

## Hasil tes
- **820 tes di dua salinan database, tidak ada yang gagal pada hasil akhirnya.** 355 di Insights dan modul peran, 325 di WhatsApp, dasbor, penawaran, kendali penjualan, kinerja, dan AI-Native, serta 140 di MCP, pencocokan tagihan, helpdesk, dan tindak lanjut faktur.
- Satu tes bundel kehabisan waktu 12 detik saat mesin sedang padat, lalu lulus saat diulang.
- Sesudah satu perbaikan teks tombol, tes Insights dan aturan operasional dijalankan lagi dan lulus.
- Pembaruan dari salinan versi lama berjalan tanpa galat: 11 aturan baru aktif, dan `po_late` naik ke versi 2 tepat sekali.
- Layar dilihat sebagai manajer produksi dan akuntan: pemesanan ulang, stok kurang, pembayaran yang ditutup lalu disimpan, mode gelap, dan ponsel 375 px.

---

# PR_TERAKHIR — Insights menjadi pusat tindakan, Rilis 1 (`clickerp_insights`, `clickerp_roles`, `clickerp_wa_hub`)

Digabung ke `master` dan dipasang di database `clickerp` pada 24 Desember 2026 (cadangan: `~/ClickERP-backups/clickerp-20261224-2147-sebelum-insights.dump` dan `-filestore.tar.gz`). 78 aturan lama tidak berubah, 4 aturan baru aktif; jumlah penawaran, faktur, dan kontak sebelum dan sesudahnya sama. Rancangan: `docs/insights/CETAK_BIRU_ACTION_CENTER.md`. Rincian: `docs/insights/README.md` dan `docs/insights/TEKNIS.md` bagian 6.

## Selesai
- **Status tindakan terpisah dari status rekomendasi.** Membuka draf tidak lagi dihitung berhasil. Hasil WhatsApp dan email kembali ke rekomendasinya.
- **Gerbang eksekusi** memeriksa ulang kondisi dan izin saat tombol ditekan dan sekali lagi saat pesannya dikirim. Yang tertahan tercatat beserta alasannya.
- **Registri tindakan** mencatat tingkat, versi, modul pemilik, cara konfirmasi, dan kelas otomasi.
- **Pilihan jalur:** WhatsApp dan email tampil sendiri-sendiri. Jalur yang tidak bisa dipakai menjelaskan alasannya.
- **Buat Revisi** untuk memperpanjang penawaran terkirim, dengan konfirmasi bila penawarannya masih berlaku.
- **4 aturan baru:** penawaran 5 hari tanpa jawaban, berakhir dalam 3 hari, sudah berakhir, dan faktur lewat jatuh tempo tanpa pengingat 7 hari.
- **5 templat WhatsApp baru**, hanya disarankan saat menindaklanjuti dari Insights.
- **Layar:** satu tindakan utama di panel dan lampu, kemajuan, riwayat tindakan, "Dianggap selesai bila", dan waktu data diperiksa.

## Sebagian
- **WhatsApp dan email** diuji dengan OmniCRM dan pengirim email tiruan. Layanan nyata belum dicoba.

## Terhambat
- Uji ujung ke ujung OmniCRM menunggu event webhook dan pemetaan pengguna diatur. Uji kirim pertama sebaiknya lewat kanal Simulator.

## Tertunda
- Rilis 2 (operasional) dan Rilis 3 (otomasi terkendali). Belum ada tindakan yang berjalan sendiri.

## Berkas dan migrasi
- Baru: `clickerp_roles/data/insight_cron.xml`, `clickerp_insights/models/run.py`, `clickerp_insights/static/src/run_action.js`, `clickerp_roles/models/insight_message.py`, `clickerp_roles/tests/test_insights_message.py`.
- Migrasi: hanya kolom baru dan satu penjadwal. Aturan dan templat baru terpasang saat pembaruan; yang sudah ada tidak ditimpa.
- Kontrak lama dipertahankan: `get_feed` dan `execute` hanya bertambah isinya. Perbedaannya, tindakan yang tertahan kini mengembalikan `state: 'blocked'`, bukan galat.

## Keterbatasan
- Kontak lewat telepon atau aplikasi lain tidak terbaca.
- Ringkasan jumlah tetap tampil di samping rekomendasi per dokumennya.

## Pemeriksaan independen
Menemukan 3 cacat penting dan 7 kecil; semuanya diperbaiki dan diberi tes. Yang terberat: pencatatan hasil di dalam transaksi pengiriman bisa membuat email yang sudah keluar dikirim ulang. Kini transaksi itu tidak menulis apa pun ke Insights.

## Hasil tes
- **660 tes di dua salinan database, tidak ada yang gagal pada hasil akhirnya.** 409 tes (Insights, peran dan jembatan, MCP, dasbor) dijalankan setelah perubahan server terakhir. 251 tes (WhatsApp, kampanye, penawaran, tindak lanjut faktur, panduan, merek) dijalankan tepat sebelumnya; perubahan itu hanya menyentuh cara Insights membuka lagi rekomendasi.
- Satu tes bundel Spreadsheet sempat gagal karena berkas bundel di database uji hilang bersama kontainer sebelumnya. Setelah catatan bundelnya dibersihkan, tesnya lulus.
- Pembaruan dari salinan versi lama berjalan tanpa galat; keempat aturan baru dan templatnya terpasang.
- Layar dilihat sebagai pengguna penjualan: panel, Buat Revisi, email yang gagal, dan ponsel 375 px.
- **Belum diuji:** pengiriman WhatsApp dan email sungguhan. OmniCRM memakai tiruan.

## Memasang
Cadangkan database dan filestore, lalu `-u clickerp_insights,clickerp_roles,clickerp_wa_hub`. Sesudah itu periksa keempat aturan baru di Insights ▸ Aturan.

---

# PR_TERAKHIR — Katalog Instrumen, Fase P0 (`clickerp_pi_measure`, `clickerp_pi_capability`)

Digabung ke `master` dan dipasang di database `clickerp` pada 24 Desember 2026 (cadangan: `~/ClickERP-backups/clickerp-20261224-1908-sebelum-katalog.dump` dan `-filestore.tar.gz`). Produk, UoM, stok, pesanan, dan pembelian sebelum dan sesudahnya sama persis. Panduan: `docs/product-intelligence-capability.md`. Keputusan: DK-24 sampai DK-33 di Master Blueprint.

## Baru
- `seed_catalog_master`: 218 kategori, 96 parameter, 268 satuan, 42 industri, 47 metode, 38 material, 33 aplikasi, 54 standar, dan baris siap isi untuk 156 kategori.
- Mesin satuan teknis yang terpisah dari UoM transaksi, tanpa `eval()`, dengan alasan untuk setiap konversi yang dikunci.
- Impor tabel kekerasan. Tabelnya dikirim kosong, beserta templat berisi judul kolom saja.
- Kemampuan per seri dan per varian, tempel datasheet, dan pencarian lintas satuan.
- Smart Four-Eyes dan Usulkan Kategori.

## Berubah pada yang sudah ada
- Kategori produk baru hanya bisa dibuat Admin Produk, dan tidak boleh memakai nama atau sinonim kategori katalog. Proses sistem tidak terkena.
- Direktur atau Pemilik boleh memverifikasi data teknis, sehingga kini ikut membaca Product Intelligence (tanpa biaya).
- Penggabungan produk dan kategori ikut memindahkan kemampuan, preset, industri, kategori sekunder, dan sinonim. Seed ulang mengikuti kategori penggantinya.
- Tes Pencocokan Tagihan Vendor memakai pengguna berizin Admin Produk, karena pengguna ujinya membuat kategori.

## Belum
- P1 sampai P3. Atribut angka lama belum dipindahkan, jadi tab Spesifikasi dan Kemampuan berjalan berdampingan.
- Tabel kekerasan asli belum pernah diimpor. Impornya diuji dengan angka buatan.
- Asal data `ai_extracted` dan `file_import` sudah dikenal aturan verifikasi, tetapi belum ada yang menghasilkannya.

## Hasil tes
Kunci AI kosong, di atas `master` 7e49776, 24 Desember 2026.

- **Seluruh modul ClickERP: 2.220 tes, 2 gagal.** Keduanya juga gagal di `master`: `TestReceipt.test_without_ai` dan `TestRevision.test_11_old_payment_does_not_confirm`. Enam tes bundel tampilan sempat gagal karena database salinan tidak membawa berkas bundelnya; setelah cache-nya dibuang, semuanya lulus.
- **Tes inti Odoo** (UoM, produk, stok, penilaian stok, pembelian, penjualan): 1.431 tes. Kelas yang gagal dijalankan ulang di `master` murni, dan hasilnya sama persis: 91 gagal dan 112 galat dari 652 tes di keduanya. Penyebabnya bukan modul ini.
- **Salinan database `clickerp`:** terpasang dalam 35 detik tanpa galat. Produk, UoM, kategori lama, industri kontak, stok, pesanan, pembelian, dan pergerakan stok sama persis. Seed ulang membuat 0 dan melengkapi 0.
- **Peramban:** tab Kemampuan, tempel datasheet, pencarian lintas satuan, Usulkan Kategori, Tabel Konversi Kekerasan, dan Konversi Satuan. Tab Kemampuan dan Konversi Satuan juga dilihat di ukuran ponsel.
- **Belum diuji:** tes modul `account` bawaan Odoo, tema gelap, serta jendela alasan verifikasi sendiri dan impor tabel di peramban (keduanya hanya lewat tes otomatis).

# PR_TERAKHIR — ClickERP Insights (`clickerp_insights`, `clickerp_roles`)

Digabung ke `master` dan dipasang di database `clickerp` pada 24 Desember 2026 (cadangan: `~/ClickERP-backups/clickerp-20261224-0832-sebelum-insights.dump` dan `-filestore.tar.gz`). Rincian: `docs/insights/README.md` dan `docs/insights/TEKNIS.md`.

## Sudah ada sebelumnya dan dipertahankan
- Lampu di bilah atas, `get_feed`, 56 ringkasan `@rule`, tindak lanjut lewat asisten AI, bagian Perlu Perhatian di Dashboard, dan pembacaan lewat aplikasi AI luar.

## Baru
- Rekomendasi per dokumen: alasan, data pendukung, penyebab, dampak, penanggung jawab, dan riwayat.
- Konteks lintas modul, 15 proses di 11 bidang, dan 17 jenis dokumen.
- Mesin aturan bertipe dengan versi, kasus uji wajib, dan Rule Studio. 22 aturan bawaan.
- 7 jenis tindakan dengan pemeriksaan ulang, pencegah klik ganda, dan persetujuan untuk yang sensitif.
- Saran berbeda per peran; cakupan milik saya, tim, departemen, dan organisasi.
- Layar Rekomendasi, Prioritas, Analitik, Riwayat, dan Aturan.

## Sebagian
- **Bidang operasi, layanan, dan produksi** baru memakai ringkasan lama. Dokumennya belum didaftarkan ke mesin baru.
- **Prediksi** terbatas pada peluang terlambat, kebiasaan bayar, dan proyeksi margin. Dua yang pertama baru muncul bila contohnya cukup.
- **Tindakan yang diizinkan** baru 8 tombol dokumen. Perubahan harga tidak bisa dijalankan dari sini, hanya diajukan.

## Integrasi tertunda
- WhatsApp, email, dan OmniCRM **belum dicoba dengan layanan nyata**. Draf dan status balasan diuji dengan data tiruan.
- Penjelasan AI diuji dengan penyedia tiruan.

## Keterbatasan
- Lama di suatu tahap dicatat sejak modul ini terpasang; untuk dokumen lama angkanya perkiraan.
- Perubahan dokumen dinilai lewat antrean, bukan seketika. Satu aturan memeriksa paling banyak 3.000 dokumen terbaru.
- Dokumen yang dipegang akun nonaktif tidak punya penerima, jadi rekomendasinya tidak dikirim.

## Hasil tes
- Database kosong berisi seluruh 65 modul: terpasang tanpa galat.
- Regresi seluruh modul di database itu: **1.975 tes, 10 gagal, 0 galat**. Kesepuluhnya ditelusuri:
  - 1 ikon model lama di layar aturan: diperbaiki.
  - 8 tes Kinerja Kerja: tesnya menganggap semua peristiwa langsung selesai, padahal penilaian Insights memang menunggu antrean. Pemeriksaannya disesuaikan untuk antrean itu saja; pengukurannya tidak berubah.
  - 1 tes struk (`TestReceipt.test_without_ai`): mengandaikan perusahaan memakai Rupiah, sedangkan database kosong memakai USD. Lulus di database Rupiah. Tidak diubah.
- Diulang pada kode akhir: `clickerp_roles` dan `clickerp_guide` **213 tes, 0 gagal**; Insights, struk, panduan, dan standar tampilan di database Rupiah **127 tes, 0 gagal**.
- Setelah digabung dengan `master` 37a7c70, di salinan database `clickerp`: pembaruan 19 detik, rekomendasi lama tetap ada, dan **219 tes, 0 gagal** (Insights, Persetujuan, Kinerja Kerja, Dashboard, dan standar panduan). Regresi penuh dijalankan sebelum penggabungan itu dan tidak diulang.
- Beban, 1.500 inquiry yang semuanya memenuhi syarat: satu aturan 2,4 detik, satu dokumen lewat peristiwa 0,03 detik, tiap layar organisasi sekitar 1 detik.
- Diperiksa di peramban sebagai sales, staf pembelian, dan direktur: tema terang dan gelap, ponsel 375 px, dan jendela pendek. Peran lainnya hanya diperiksa lewat tes.

## Memasang
Cadangkan database, lalu `-u clickerp_insights,clickerp_roles,clickerp_dashboard`. Sesudah itu tinjau Insights ▸ Aturan bersama pemilik prosesnya, dan pastikan atasan tiap karyawan terisi.

---

# PR_TERAKHIR — Pencocokan tagihan vendor (`clickerp_purchase_match`)

Rincian: `docs/modul/keuangan.md` bagian Pencocokan tagihan vendor. Belum dipasang dan belum di-push.

## Yang selesai
- Tagihan vendor dibandingkan per baris dengan order dan barang yang diterima: Cocok, Tidak Cocok, atau Tanpa Order, dengan alasannya.
- Pengaturan: hanya menandai (bawaan) atau menahan pembayaran, toleransi jumlah dan harga, dan tagihan tanpa order.
- Bila ditahan, pembayaran satuan, beberapa tagihan sekaligus, pemakaian uang muka, dan Pembayaran Batch ikut tertahan.
- Pengecualian lewat Persetujuan (`clickerp_roles`). Pengaju tidak bisa menyetujui sendiri, dan pengecualian gugur bila isi tagihan berubah.
- `roles.xml` tidak diubah. Isian wajib baru di tagihan: 0.

## Hasil tes
- Setelah digabung dengan `master` a08ecf9, database baru berisi seluruh modul: terpasang bersih, **499 tes di 16 modul terkait, 0 gagal, 0 galat**.
- Sebelum digabung: modul ini, `purchase`, dan `purchase_stock` di database berisi modul ini saja: **397 tes, 0 gagal**.
- Diperiksa di peramban: tertahan, ajukan pengecualian, disetujui orang lain, dibayar; juga Pengaturan, daftar tagihan, dan layar HP. Dilakukan sebelum digabung dengan `master`.
- **Belum diuji:** salinan database harian, dan Pembayaran Batch lewat peramban (sudah lewat tes).

## Memasang
`-i clickerp_purchase_match -u clickerp_roles`. Sesudah itu isi penyetuju di kategori **Pengecualian Pencocokan Tagihan** sebelum memilih Menahan pembayaran.

---

# PR_TERAKHIR — Kampanye WhatsApp (`clickerp_wa_marketing`)

Rincian: `docs/smart-whatsapp/05-DESAIN-MODUL-DAN-TEMPLATE.md` bagian 5. Belum di-push.

## Yang selesai
- Langkah **Kirim WhatsApp** di Otomasi Pemasaran, memakai izin, templat, antrean, dan log yang sama dengan kirim manual. Modul jembatan terpasang sendiri; kedua modul tetap bisa berdiri sendiri.
- Templat siap pakai: Pengingat Faktur (H-3, H+0, H+7), Tindak Lanjut Penawaran, dan Promosi.
- Uji Coba sebagai bawaan, persetujuan promosi, batas dan jeda per nomor, jam kerja, saklar henti, dan berhenti sendiri setelah 5 kegagalan.
- Faktur yang sudah lunas membatalkan pengingatnya. Faktur yang ditangani Tindak Lanjut Piutang otomatis tidak ditagih dua kali.
- Terkirim, dibaca, dibalas, tautan dibuka, dan gagal bisa menjadi syarat langkah berikutnya dan tampil di statistik.
- Dua cacat lama di Otomasi Pemasaran diperbaiki: pengguna pemasaran biasa gagal memulai kampanye berpemicu tanggal, dan templat untuk dokumen selain kontak meninggalkan aturan ganda milik kontak.

## Hasil tes
- Modul WhatsApp, kampanye, dan otomasi pemasaran, kode final, kunci AI kosong: **163 tes, 0 gagal** (termasuk 4 tes tampilan modul).
- Regresi seluruh modul di salinan database `clickerp`: **1.498 tes, 3 gagal**. Dua sudah gagal sebelum pekerjaan WhatsApp (`test_lead_to_order`, `test_04_login_pages_follow_the_theme`). Satu lagi, ikon kembar pada modul baru, sudah diperbaiki dan lulus saat diulang.
- Ujung ke ujung dengan OmniCRM tiruan lewat jaringan: dua faktur menghasilkan tepat dua pesan, dengan jeda, walau pekerjaan terjadwal dijalankan berulang.
- **Belum diuji:** OmniCRM sebenarnya dan nomor WhatsApp nyata.

## Memasang
`-i clickerp_wa_marketing -u clickerp_wa_hub,clickerp_marketing_automation`

---

# PR_TERAKHIR — Integrasi WhatsApp Tahap 1 + riwayat PJ (`clickerp_wa_hub`, `clickerp_ownership`)

Digabung ke `master` dan dipasang di database `clickerp` pada 23 Desember 2026 (cadangan: `~/ClickERP-backups/20261223-114153-sebelum-whatsapp`); belum di-push. Rincian: `docs/smart-whatsapp/README.md`.

## Yang selesai
- Kirim manual Penawaran dan Faktur lewat OmniCRM, dengan hak akses 3 sumbu, nomor bertipe, delegasi cuti, STOP dua tingkat, uji coba (bawaan), dan riwayat di dokumen.
- Riwayat PJ, pencatat pertama, dan sumber lead; koreksi hanya oleh Manajer Penjualan dengan alasan.
- Peran CS Ringkasan Terbatas. Tautan penilaian Helpdesk tidak lagi menyimpan nilai saat dibuka.
- Admin menambah jenis dokumen lain tanpa mengetik nama teknis; data SDM, sistem, biaya, dan persetujuan ditolak; selalu mulai dari Uji Coba. Penawaran pemasok (Sourcing) didukung tanpa harga.
- PDF: `wkhtmltopdf` 0.12.6.1 (Qt ditambal, checksum terkunci) ada di image. PDF Penawaran dan Faktur dari salinan data dibuka dan dilihat: logo, tabel, dan nomor halaman benar, tanpa tulisan "Odoo" di isi maupun metadata.
- Logo bawaan yang huruf terakhirnya terpotong diganti (`clickerp_brand`); logo pilihan perusahaan tidak disentuh.

## Hasil tes
- Modul baru dan Helpdesk, kode final, kunci AI kosong: **106 tes, 0 gagal**.
- Regresi seluruh modul di database bersih: **1.454 tes, 0 gagal, 1 galat**. Galatnya `TestGuideAssets.test_banner_in_backend_bundle` habis waktu HTTP saat tiga suite berjalan bersamaan; diulang sendirian, 14 dari 14 lulus.
- Regresi kode akhir di **salinan database `clickerp`**: **1.465 tes, 2 gagal**. Keduanya (`TestPiEndToEnd.test_lead_to_order`, `TestTheme.test_04_login_pages_follow_the_theme`) juga gagal dengan kode `master` sebelumnya pada data yang sama, jadi berasal dari isi database, bukan perubahan ini.
- Diperiksa di peramban terhadap OmniCRM tiruan: kirim penawaran, pilih kontak ganda, status dibaca dan dibalas, halaman tautan pelanggan, layar kirim sebagai pengganti, Riwayat PJ, dan 11 layar menu WhatsApp.
- **Belum diuji:** OmniCRM sebenarnya dan nomor WhatsApp nyata.

## Pemasangan di server lain dan sebelum dipakai
1. OmniCRM memakai versi dengan kontrak pada `docs/smart-whatsapp/11-KONTRAK-OMNICRM.md` (perlu migrasi `0051` dan `0052` di sana).
2. Isi environment `OMNICRM_*` dan `PUBLIC_BASE_URL` di `.env`, lalu buat ulang kontainer.
3. Gabung dan pasang bersamaan: `clickerp_roles` kini bergantung pada kedua modul baru. Bila keduanya belum terpasang, Odoo melewati seluruh `clickerp_roles`, termasuk gerbang persetujuan.
4. Cadangkan database, bangun image baru, lalu `-i clickerp_wa_hub,clickerp_ownership -u clickerp_brand,clickerp_helpdesk,clickerp_dashboard,clickerp_roles`.
5. Mulai dengan mode Uji Coba dan channel Simulator OmniCRM.

## Item lanjutan
- **WA-01** Uji kirim Baileys nyata ke nomor milik sendiri: terkirim, sampai, dibaca, STOP, dan balasan.
- **WA-02** Uji sambungan dengan server OmniCRM yang sebenarnya; sejauh ini hanya tiruan.
- **WA-03** Pasang `stock_delivery` agar nomor resi bisa dikirim.
- **WA-04** Pindahkan promosi rutin ke Cloud API sebelum kirim massal dibuka (K4).
- **WA-05** Panel ERP di OmniCRM (H3, K10). Kontrak data ada, endpoint belum; perlu ADR baru di OmniCRM.
- **WA-06** ✅ `wkhtmltopdf` ada di image. Bila `web.base.url` menjadi alamat publik, atur `report.url` (dokumen 11).
- **WA-07** Harga pokok (`standard_price`) di form Produk terbaca semua pengguna internal, termasuk CS. Ini perilaku bawaan Odoo; putuskan apakah perlu dibatasi.
- **WA-08** ✅ Kirim otomatis dan ke banyak penerima lewat kampanye (`clickerp_wa_marketing`). Sisanya: kirim langsung dari daftar, persetujuan per pesan, dan pemicu Workflow Studio.
- **WA-10** Halaman masuk 8069 memakai tampilan modul Website, bukan tema ClickERP; tes temanya gagal pada data ini sejak sebelum perubahan ini.
- **WA-09** Halaman penawaran pelanggan masih menampilkan "Disajikan oleh Odoo" dan warna bawaan.

---

# PR_TERAKHIR — Smart Pricing Engine (`clickerp_pi_pricing`)

Digabung ke `master` dan dipasang di database `clickerp` pada 23 Desember 2026 (cadangan: `~/ClickERP-backups/20261223-065953-sebelum-mesin-harga`); belum di-push. Rincian: `docs/product-intelligence-pricing.md`.

## Yang selesai
- Modul baru: tiga jangkar harga (Lantai, Rekomendasi, Daftar) otomatis di tiap baris Inquiry, asal dan keyakinan biaya, override dua tingkat lewat halaman Persetujuan yang ada, gerbang saat membuat penawaran, profil, aturan, lembar biaya, dan log yang tidak dapat diubah. Tanpa AI.
- Modul lain: `clickerp_pi_core/models/enforcement.py` (evaluasi R14 dapat dipakai ulang), `clickerp_pi_inquiry/models/quote.py` (titik sambung harga), `clickerp_roles` (dependensi, tes ujung ke ujung, penegakan zero-friction).
- Keputusan pemilik: harga versi penawaran yang disetujui menjadi batas bawah; di bawahnya wajib override.
- Zero-Friction: **0** field wajib baru saat draf.

## Diperiksa di peramban (server uji terisolasi, data contoh)
Sebagai Penjualan: harga otomatis, panel, Terapkan, harga manual di bawah batas, penawaran ditahan, pengajuan override, pratinjau saat jumlah berubah, Minta Re-confirm, Minta Sourcing, layar 390 px. Sebagai Penyetuju Harga: Tolak tanpa alasan ditahan, Setujui, lalu penawaran terbentuk dengan harga yang disetujui; halaman admin.

Cacat yang hanya terlihat di peramban, sudah diperbaiki: harga yang diketik hilang saat inquiry disimpan; kolom harga terpotong; tombol "Buka Inquiry" tampil bagi penyetuju yang tidak berhak.

## Belum diperiksa di peramban
Mode gelap (ClickERP di cabang ini belum memilikinya), tampilan peran Finance dan Purchasing, override tingkat 2, dan pesan galat saat server terputus. Tingkat 2 dan hak per peran diuji otomatis.

## Hasil tes
`0 failed, 0 error(s)` dari **1.359 tes** (398 + 354 + 508 + 99): regresi penuh seluruh modul ClickERP di atas `master` 68870d3, bahasa Indonesia, kunci AI dikosongkan, empat bagian berurutan.

Regresi ini menemukan cacat zona waktu yang sudah diperbaiki: antara 00.00 dan 07.00 WIB, bagi pengguna tanpa zona waktu, biaya bertanggal hari ini diabaikan sehingga harga di bawah batas bisa lolos. Kini tanggal mengikuti zona perusahaan.

## Pemasangan
Sudah dilakukan: geladi pada salinan database `clickerp`, lalu pemasangan (`-i clickerp_pi_pricing -u clickerp_pi_core`); server mati sekitar 42 detik, jumlah data tidak berubah.

Di server lain, gabung dan pasang harus bersamaan. `clickerp_roles` bergantung pada `clickerp_pi_pricing`; bila modul itu belum terpasang, Odoo **melewati seluruh `clickerp_roles`**, termasuk gerbang persetujuan PO, batch pembayaran, dan penggajian.

## Item lanjutan
- **SPE-01** Angka profil bawaan (margin lantai 15%, target 25%, daftar +10%, biaya modal 1%/bulan, administrasi 1%) adalah asumsi; perlu disahkan Finance.
- **SPE-02** Belum ada peran yang memegang hak setuju override. Tunjuk orangnya sebelum dipakai.
- **SPE-03** Setelah penawaran terbentuk, mengubah harga di Sales Order hanya dijaga aturan R14 yang ada (bawaan: mengamati), bukan batas mesin.
- **SPE-04** Umur biaya dihitung ulang saat panel dibuka dan saat konversi; belum ada pekerjaan terjadwal, jadi lencana di daftar bisa tertinggal.
- **SPE-05** Pajak yang sudah termasuk harga (price-included) pada baris penjualan belum ditangani khusus.
- **SPE-06** Impor massal harga pesaing dan sinkron otomatis ke Decision Engine belum ada.
- **SPE-07** `_compute_orders` di `clickerp_pi_inquiry` menolak pengguna tanpa hak baca Sales Order (kode lama, tidak diubah; paket peran yang ada tidak terkena).

---

# PR_TERAKHIR — Zero-Friction Sprint 3 (cabang `claude/zf-sprint3`)

Digabung ke `master` dan dipasang di database `clickerp` pada 23 Desember 2026 (cadangan: `~/ClickERP-backups/20261223-063046-sebelum-zf-sprint3`); belum di-push. Menyelesaikan sisa temuan: ZF-003, 004, 032, 033, 042, 043, 044.

## Yang selesai
- **Dokumen:** jatuhkan berkas ke layar, periksa di formulir Unggah, simpan.
- **Studio:** kolom kustom lewat formulir, tanpa AI (administrator).
- **Hitung stok:** tempel daftar kode dan jumlah sekaligus; baris yang gagal tetap di kotak bersama lokasinya.
- **Keyakinan seragam:** tagihan menyebut isian yang perlu dicocokkan dengan dokumen; radar duplikat memakai kata, bukan persen.
- **Preset dan kelengkapan bertahap:** shift, tiket, aset.
- **Alamat:** tombol "Urai dengan AI" untuk alamat yang tidak terbaca aturan.
- **Fondasi:** rekening, nomor part, dan GTIN dari satu sumber.

## Yang perlu diketahui
- "Urai dengan AI" mati secara bawaan. Bila dinyalakan, teks alamat dikirim ke penyedia AI.
- Kolom kustom tidak bisa dihapus dari Studio (sama seperti jalur AI sebelumnya).
- `clickerp_smartfill` menjadi dependensi enam modul lagi; `clickerp_address` kini bergantung pada `clickerp_ai`.

## Hasil tes
Regresi penuh semua modul ClickERP pada pemasangan bersih, di atas `master` a013cfc: **1.293 tes, 0 gagal, 2 error**. Kedua error adalah tes bundel aset (`clickerp_barcode`, `clickerp_guide`) yang melewati batas waktu saat mesin penuh; seluruh tes kedua modul itu diulang sendirian: 77 tes, 0 gagal. Sesudah regresi hanya `clickerp_barcode` yang berubah (jumlah lot, klik ganda), dan seluruh tesnya diulang pada kode akhir: 0 gagal.

Upgrade pada salinan database `clickerp` berhasil; jumlah kontak, jurnal, mutasi stok, dan pesanan tidak berubah.

Dicoba di peramban (database uji): jatuhkan berkas pada kanban dan daftar, kolom kustom di tab Kolom Tambahan, tempel daftar hitungan (termasuk kirim ulang sisa dan klik ganda), radar duplikat, "Urai dengan AI" dengan server AI tiruan, pesan kelengkapan aset, kotak "Cocokkan dengan dokumen" pada tagihan. Tombol preset shift dan tiket hanya dilihat, belum diklik. **Belum dicoba:** pengurai alamat dan pembaca tagihan dengan AI sungguhan.

---

# PR_TERAKHIR — Halaman masuk mengikuti design system (`clickerp_theme`)

Digabung ke `master` dan dipasang di database `clickerp` pada 23 Desember 2026; belum di-push.

- Halaman masuk, daftar, dan atur ulang kata sandi memakai warna, huruf, dan logo ClickERP, terang dan gelap (mengikuti pilihan tema terakhir di peramban itu).
- Gaya terkurung di `.ck-login`; portal pelanggan (`/my`) tidak berubah dan masih memakai warna bawaan Odoo.
- Nilai token gelap pindah ke `tokens_dark_values.scss` agar dipakai bersama bundel gelap dan halaman masuk.
- Tes: tema dan UI smoke, 11 tes lulus. Dicoba di peramban pada salinan data: masuk, sandi salah, pilih pengguna, daftar, atur ulang sandi. **Belum dilihat:** verifikasi dua langkah dan konfirmasi kata sandi (memakai kerangka yang sama).

---

# PR_TERAKHIR — Zero-Friction Sprint 2 (cabang `claude/zf-sprint2`)

Digabung ke `master` dan dipasang di database `clickerp` pada 23 Desember 2026 (cadangan: `~/ClickERP-backups/20261223-050847-sebelum-zf-sprint2`); sudah di-push.

## Yang selesai
- **Fondasi:** satu sumber normalisasi telepon, NPWP, NIK, dan NITKU. Vendor dengan NPWP 15 digit kini cocok dengan tulisan 16 digitnya pada tagihan.
- **Jalan tanpa kunci AI:** laporan dan otomasi Studio, spreadsheet, dan kampanye.
- **Tidak ketik ulang / tidak tertimpa:** alamat tempelan dipilih per bagian dan bisa diurungkan, barcode tak dikenal ditautkan ke produk, langkah kerja disalin, tanda tangan diingat, preset pinjaman dan titik mutu.

## Perubahan perilaku yang perlu diketahui
- Formulir Unggah secara bawaan memindahkan berkas ke folder yang namanya disebut di nama berkas ("Rapikan otomatis" bisa dimatikan).
- Otomasi yang dibuat lewat formulir langsung aktif dengan hak pembuatnya; ringkasan dan jumlah data yang cocok tampil lebih dulu.
- `clickerp_smartfill` kini menjadi dependensi delapan modul lain.

## Belum
- Sebagian: ZF-003, 004, 032, 033, 042, 043 (rincian di bawah tiap temuan). Belum: ZF-044.
- Pengguna pemasaran tanpa hak penjualan tidak bisa membaca program kupon, jadi templat kampanye berkupon tetap butuh hak penjualan (keadaan lama).

## Hasil tes
Regresi penuh semua modul ClickERP pada pemasangan bersih, di atas `master` b506474: **1.266 tes, 1 gagal, 0 error**. Yang gagal adalah tes panduan lama yang menganggap kontak belum punya panduan bawaan; tesnya diisolasi dari data bawaan, lalu seluruh tes `clickerp_guide` dan `clickerp_roles` diulang: 110 tes, 0 gagal. Regresi penuh tidak diulang setelah itu karena hanya berkas tes yang berubah.

Upgrade pada salinan database `clickerp` berhasil; jumlah kontak, jurnal, mutasi stok, dan pesanan tidak berubah.

Dicoba di peramban (database uji): laporan Studio sampai grafik, tautkan barcode, tempel alamat (centang dan Urungkan), tanda tangan tersimpan, panduan kontak baru. Hanya dibuka: formulir Unggah dan Otomasi Baru. **Belum dicoba di peramban:** batch pada rekonsiliasi, salin langkah, preset, templat kampanye, spreadsheet tanpa AI.

---

# PR_TERAKHIR — Zero-Friction Sprint 1 (cabang `claude/zf-sprint1`)

Digabung ke `master` bersama dashboard utama, dipasang di database `clickerp`, dan sudah di-push.

## Yang selesai
- **Risiko data:** NPWP salah panjang menahan posting bila tarif PPh-nya jadi lebih tinggi, Faktur Pajak ganda per vendor ditolak (ZF-022); rekonsiliasi otomatis lewat pratinjau, dan nomor pendek seperti "1" tidak lagi cocok dengan "21 Januari" (ZF-024); mitra pada impor bank tidak ditebak bila rekeningnya dipakai bersama (ZF-023); layanan lapangan tidak lagi mengeluarkan stok dua kali (ZF-030); titik mutu tanpa cakupan diberi peringatan (ZF-040).
- **Bug yang ditemukan saat mengerjakan:** staf akuntansi tidak bisa membuka kontak bila modul pajak dan modul duplikat kontak terpasang bersama (AccessError pada NIK); larangan tulis AI tidak diperiksa ulang saat langkah paket dijalankan.
- **Tidak ketik ulang:** akun pinjaman, janji temu, langganan, kampanye, lampiran persetujuan, struktur gaji, templat appraisal, ECO/BoM, stok pengaman MPS, tahun buku, penandatangan.
- **Jalan tanpa kunci AI:** kepala tagihan dari PDF berteks, klasifikasi tiket, pengurutan dokumen.

## Perubahan perilaku yang perlu diketahui
- NPWP/NIK karyawan harus 15/16 digit, BPJS Kesehatan 13, BPJS Ketenagakerjaan 11, dan tidak boleh dipakai dua karyawan. Data lama baru diperiksa ketika kolomnya diubah.
- Kolom NPWP 16 digit dan NITKU pada kontak hanya terlihat oleh pengguna akuntansi (bisa berasal dari NIK).
- Rekonsiliasi otomatis tidak langsung membukukan; pengguna menekan tombol sekali lagi.
- Formulir tiket publik dengan email dan subjek sama dalam 7 hari masuk ke tiket yang masih terbuka.
- Tagihan yang dibaca tanpa AI selalu perlu ditinjau dan tidak pernah terposting otomatis.

## Belum
Dilanjutkan di Sprint 2 (di atas).

## Hasil tes
`0 failed, 0 error(s)` dari **1.230 tes** (308 + 307 + 308 + 307) atas kode gabungan dengan dashboard, semua modul ClickERP pada pemasangan bersih, dijalankan dalam empat bagian bersamaan; upgrade pada salinan database `clickerp` juga berhasil. Tes perbaikan inti ditulis dan dilihat gagal lebih dulu.

Dicoba di peramban (database uji): pratinjau rekonsiliasi (Batal dan jalankan) dan Radar pada lead yang hanya berisi nama orang. **Belum dicoba di peramban:** peringatan pada tempel alamat, layar lain yang berubah (hanya dipastikan tampilannya termuat), serta sisa UI Sprint 0. PDF tagihan sungguhan belum dicoba; pembacaan diuji dengan teks contoh.

---

# PR_TERAKHIR — Dashboard utama dan design system (`clickerp_dashboard`, `clickerp_theme`)

Di cabang `feat/dashboard` (worktree `dashboard`). Sudah digabung ke `master` dan dipasang di database `clickerp`, sudah di-push. Rincian: `docs/dashboard.md`.

## Yang selesai
- Modul baru `clickerp_dashboard`: halaman Ringkasan dengan tujuh sudut pandang menurut hak akses, sidebar aplikasi permanen, pencarian global, rentang tanggal. Tanpa tabel baru; tiap angka membuka laporan sumbernya.
- `clickerp_theme`: token warna, tema gelap (menu profil), huruf Inter, ikon Lucide. Warna utama semua modul bergeser ke ungu.
- Modul lain: warna tetap di 14 berkas SCSS diganti token; `clickerp_insights` tidak lagi galat saat dua permintaan menyegarkan rekomendasi bersamaan; `clickerp_roles` (dependensi dan tes).

## Belum
- `clickerp_pi_dossier`, `clickerp_pi_analytics`, `clickerp_spreadsheet` belum disesuaikan untuk tema gelap.
- Kinerja pada data besar; peran Supervisor Produksi dan Layanan di peramban; pembaca layar.
- **Masalah lama, sudah diperbaiki di Zero-Friction Sprint 1:** pengguna yang bukan Administrator sistem atau Manajer Duplikat Kontak mendapat "Akses Eror" (`clickerp_nik`) saat membuka formulir kontak tanpa NPWP. Penyebab: `clickerp_l10n_id_tax/models/res_partner.py` membaca NIK tanpa `sudo`, sedangkan `clickerp_partner_dedupe` membatasi field itu.

## Hasil tes
`0 failed, 0 error(s)` dari **1.187 tes** (571 + 616): regresi penuh seluruh modul ClickERP dalam dua bagian bersamaan. Setelah itu ada perbaikan kecil (tanggal yang belum diterapkan, ukuran laporan yang dibuka, warna gelap); yang diulang 57 tes: dashboard, tema, insights, uji asap tampilan, standar panduan, dan ikon, semua lulus. Satu tes render di peramban otomatis dilewati karena image Docker tidak punya `websocket-client` dan Chrome; tampilan diperiksa langsung di peramban.

---

# PR_TERAKHIR — Product Intelligence Fase 7: Analitik & Bantuan AI (`clickerp_pi_analytics`)

Di cabang `feat/pi-analytics` (worktree `pi-analytics`). Sudah digabung ke `master`, belum di-push.

## Yang selesai
- Modul baru: katalog 45 metrik berdefinisi, lima dasbor (Permintaan, Sourcing, Komersial, Konten, Kehadiran Digital), saran beralasan dan bersumber, prakiraan permintaan, dua pendeteksi anomali (kutipan pemasok, margin), enam alat AI baca-saja, tambahan di Product 360°, Insight, panduan.
- Modul lain: `clickerp_roles` (dependensi dan tes ujung ke ujung).

## Belum
- Data trafik dan posisi pencarian (Fase 8); metrik lama pembaruan harga dan pengecualian (sumbernya belum dicatat).
- Kinerja pada data besar, tampilan ponsel, dan peran selain Administrator di peramban.

## Hasil tes
`0 failed, 0 error(s)` dari **1.154 tes** (421 + 733): regresi penuh seluruh modul ClickERP pada pemasangan bersih, bahasa Indonesia, dijalankan dalam dua bagian bersamaan. Modul ini: 31 tes, ditambah 2 tes ujung ke ujung di `clickerp_roles`. Setelah itu metrik margin diperbaiki (+1 tes); yang diulang hanya tes modul ini, tes ujung ke ujungnya, dan uji asap tampilan: 38 tes, semua lulus.

---

# PR_TERAKHIR — Product Intelligence Fase 6: Konten & Kehadiran Digital (`clickerp_pi_content`)

Sudah digabung ke `master`, belum di-push.

## Yang selesai
- Modul baru: konten berversi + persetujuan (penulis ≠ penyetuju), ide dari pengetahuan produk, kalender dan antrean publikasi, registri website, URL per produk, publikasi, pemeriksa tautan aman-SSRF terjadwal, penandaan "Perlu Diperbarui", Product 360° tab Digital, Peta Kehadiran, panduan, Insight, hak akses.
- Modul lain: titik sambung konten di `clickerp_pi_creative/models/product360.py`; `clickerp_roles` (dependensi, grup pada dua paket peran, tes ujung ke ujung, penegakan zero-friction untuk empat model baru).

## Belum
- Uji alur terbit di peramban (daftar di `docs/product-intelligence-content.md` §7), termasuk sambungan HTTPS sungguhan dari pemeriksa tautan.
- Konektor CMS, Search Console, bantuan AI menulis.

## Hasil tes
`0 failed, 0 error(s) of 1119 tests` (regresi penuh seluruh modul ClickERP, database kosong `clickerp_c6_full3`, bahasa Indonesia).

Baris `ERROR: duplicate key ... / violates check constraint` di log berasal dari tes kendala yang memang disengaja. Pada regresi sebelumnya (`clickerp_c6_full2`), `clickerp_planning` `test_backend_bundle_contains_grid` sekali gagal karena kehabisan waktu memuat bundel aset; pada ulangan lulus.

---

# PR_TERAKHIR — Audit ZF-014, ZF-018, ZF-019 (data tidak diketik ulang)

Sudah di-commit di cabang `claude/unruffled-noyce-c74832`. Sudah digabung ke `master`, belum di-push.

## Yang selesai
- **ZF-014 (Lead → Inquiry → Penawaran/Discovery):** kontak, tenggat, prioritas, PIC, catatan, kanal (bila nama medium/sumber lead sama dengan kanal inquiry) dan lampiran lead terbawa; nilai yang sudah diketik tidak ditimpa. Penawaran cepat memakai satuan yang diminta (harga dikonversi); satuan yang tak sepadan → satuan produk + peringatan di chatter. Target harga, anggaran, catatan, kanal masuk **catatan internal** (tidak tercetak); lampiran inquiry ikut. Tugas Discovery memuat satuan, target, anggaran, catatan.
- **ZF-018 (parser kutipan pemasok):** profil `pi.quotation`, berbasis aturan, tanpa kunci AI, keyakinan per nilai: nomor, masa berlaku, mata uang, incoterm, syarat bayar; per baris uraian, kode, harga, MOQ, lead time, garansi. Tempel/ekstrak ulang tidak menggandakan baris. Ekstraksi AI kini juga tidak menggandakan.
- **ZF-019 (Sourcing → Kutipan → Analisis → Versi):** lampiran permintaan ikut ke Discovery; tombol **Buat Kutipan** pada kandidat; tombol **Analisis Biaya** pada baris kutipan (jumlah dari MOQ, lampiran ikut); wizard versi terisi masa berlaku (yang tersempit), garansi, mata uang.

## Belum selesai / keputusan yang perlu dikoreksi bila keliru
- **Harga jual** pada versi penawaran tetap diisi manual (keputusan harga).
- **Berkas pemasok tidak disalin** ke Versi Penawaran atau penawaran pelanggan (Sales tidak boleh melihat harga beli).
- **Lampiran inquiry kini juga terlihat** oleh yang boleh melihat rekaman Discovery.
- Penawaran pelanggan → kutipan pemasok tidak menyalin lampiran.
- PDF hasil pindai/gambar belum dibaca (tidak ada OCR). Parser diuji pada contoh buatan, belum pada penawaran pemasok asli.
- Di browser dicoba: tempel kutipan → terapkan → Analisis Biaya, dan Lead → Inquiry. Discovery → Kutipan, wizard versi, dan penawaran cepat hanya diuji lewat tes otomatis.

---

# PR_TERAKHIR — Zero-Friction Data Entry (`clickerp_smartfill` + jalur cepat PI)

## Ringkasan
Modul baru **`clickerp_smartfill`** (depends `web, mail, clickerp_guide`; AI opsional lewat `clickerp.ai.service`, tanpa dependensi keras): `SmartFillService` (kontrak `{value, source, confidence}`, profil penguraian pluggable `@smartfill_profile`), `clickerp.smartfill.preset` (mitra → kategori → umum → pemakaian terakhir; pribadi bawaan), `clickerp.smartfill.mixin` (`_zf_ui_tier`, `_zf_required_on_stage`, `_zf_derived`, `_zf_preset_fields`, `_zf_draft_required`, `zf_meta`), widget Owl **`clickerp_paste_zone`** (PasteOrDropZone), sorotan keyakinan rendah (patch `Field` + `ListRenderer`), `clickerp.smartfill.audit` (anggaran gesekan). Standar: `docs/STANDAR_ZERO_FRICTION.md` (+ KONVENSI §7, IZIN_DAN_PERAN). Penegak: `clickerp_roles/tests/test_zero_friction_standard.py` (mode laporan + `ZERO_FRICTION_ENFORCED_MODULES/MODELS`). Menu Pengaturan ▸ ClickERP ▸ Isian Cepat / Preset Isian ditambahkan di `clickerp_roles/views/settings_menu.xml`.

## Laporan Definition of Done
- **Field wajib saat draf** (audit statis): `pi.inquiry` pelanggan **1**, internal **2**; `pi.inquiry.line` 1; `pi.supplier.quotation` 2; `pi.offer.version` 2 (+1 bersyarat); modul smartfill (`preset`) 2. Tidak ada model PI di atas 5 sejak awal — **saya tidak menurunkan satu pun field wajib PI** (lihat "Keputusan").
- **Field auto-isi + sumber:** Inquiry — `email_from`, `phone` (rule), `customer_name` (rule; medium), `partner_id` (lookup via `partner.dedupe.service`), baris: `name`/`qty` (rule), `uom_id` (lookup `uom.uom`), `target_price` (rule, dari kolom Excel). Kutipan — `incoterm_id`, `payment_term_id`, `currency_id` (carry-over kutipan terakhir pemasok, medium), `valid_from_date` (medium) dan `valid_until_date` (**low**, digeser dari kutipan asal) pada Duplikat & Ubah; preset: kanal/prioritas/tujuan/lokasi/departemen (Inquiry), mata uang/incoterm/syarat bayar (Kutipan).
- **Jalur cepat + tes:** tempel/seret di Inquiry (`clickerp_pi_inquiry/tests/test_smartfill.py`, 8 tes), Duplikat & Ubah + preset per pemasok + carry-over di Kutipan (`TestQuotationSmartFill`, 3 tes), fondasi (`clickerp_smartfill/tests`, parser/servis/AI-opsional/preset/mixin), penegak (`test_zero_friction_standard.py`, 4 tes).
- **Highlight low-confidence:** diuji di browser dev (port 8071, DB kosong terpasang bersih): pratinjau kuning "Perlu dicek", sel daftar kuning, field form `o_zf_low` (Berlaku Sampai pada hasil Duplikat & Ubah), `o_zf_auto` bagi yang yakin; konflik "Sudah terisi … Timpa" diuji; drop berkas (.tsv + gambar) menambah baris dan melampirkan berkas.
- **Tanpa kunci AI:** seluruh fitur jalan dengan aturan; AI hanya bila admin menyalakan "Izinkan AI sebagai cadangan" dan pengguna menekan "Coba dengan AI"; hasil AI selalu `low` (diuji dengan mock).

## Keputusan yang saya ambil (mohon dikoreksi bila keliru)
- Kewajiban **`valid_until_date`** pada Kutipan Pemasok **tidak** diturunkan ke required_on_stage: ia bagian semantik masa berlaku (mesin validitas), DK tidak membolehkan kutipan tanpa batas waktu. Dibantu Duplikat & Ubah.
- Preset pribadi bawaan (hanya pemilik); berbagi butuh grup **Isian Cepat — Pengelola Preset**.
- `clickerp_pi_sourcing.EDITABLE_AFTER_VERIFY` diberi `zf_meta` agar sorotan dapat dibersihkan pada kutipan terkunci. Tidak ada perubahan lain pada aturan bisnis PI; tidak ada pelemahan syarat Submit/Approve (verifikasi kutipan, kelayakan, DK-01..23 tak disentuh).

## Celah UX — status setelah putaran kedua

**Diperbaiki setelah uji ulang browser:**
- Satuan "pcs"/"buah" hilang tanpa peringatan bila nama satuan diterjemahkan (Bahasa Indonesia). Bug ini sudah ada di `master`.
- Kalimat pengantar berakhiran ":" (mis. "mau tanya:") ikut terbaca sebagai baris kebutuhan.

Regresi akhir di atas gabungan percobaan dengan `master` (a51ef8f, termasuk Sprint 0): 383 tes, 0 gagal. Saat digabung, `roles.xml` bentrok satu baris: pertahankan grup `pi_creative` dan `smartfill`.

**Selesai:**
- **Dossier:** tempel tabel spesifikasi (profil `pi.product.specs`, widget di tab Product Intelligence produk): atribut dicocokkan ke master (lookup), nilai angka/rentang/Ya-Tidak/pilihan dibaca menurut jenis atribut, satuan beda → kuning; atribut yang belum ada **tidak dibuat otomatis** (master tata kelola) dan baris dilewati dengan penjelasan; hasil tidak terverifikasi; hanya Purchasing/Verifikator/Admin Produk. Tes `TestDossierSmartFill` (3) + diuji di browser.
- **Discovery:** diaudit — ringkasan permintaan sudah turun otomatis dari baris inquiry lewat peristiwa `pi.discovery.requested` (tak perlu ketik ulang). **Cost Analysis:** diaudit — 1 field wajib (baris kutipan), dibuat dari daftar analisis kutipan; tak ada jalur pengisian ulang yang perlu diubah.
- **Pengelola Preset** kini masuk paket peran "Administrator ClickERP".
- Widget paste menerima atribut `columns` (kolom pratinjau bebas per profil).
- **Quick-create pelanggan:** pelanggan baru di Inquiry tidak membuat `res.partner` langsung (lewat "Nama Pelanggan Baru" → lead, pencocokan anti-duplikat di `_ensure_lead`), jadi tombol quick-create di pratinjau tidak diperlukan; `quick_create_partner()` tetap tersedia + teruji untuk modul lain.

**Masih terbuka (keputusan/di luar jangkauan aturan):**
- **OCR gambar & PDF pindaian** — butuh mesin OCR atau AI vision (BYOK); hanya dilampirkan. Perlu keputusan pemilik soal penyedia.
- **`pi.offer.version`** (harga jual) sengaja tidak disentuh: keputusan harga/persetujuan.
- **Audit statis hanya batas bawah** (constrains/create, wizard, kewajiban per baris tak terlihat); kurasi `primary` form padat per modul non-PI adalah pekerjaan UX tersendiri.
- `_zf_required_on_stage` belum dipakai model PI mana pun (penegakan tahap sudah di aksinya).
- Tidak ada "urungkan" setelah Terapkan selain hapus baris manual; paste diuji dengan peristiwa sintetis, bukan clipboard sistem.

## Cara menjalankan tes
`set -a && . ./.env && set +a && docker-compose -p clickerp-odoo run --rm web -d <db> --db_host=db --db_user=odoo --db_password="$POSTGRES_PASSWORD" -i clickerp_roles --load-language=id_ID --test-enable --test-tags "/clickerp_smartfill,/clickerp_pi_core,/clickerp_pi_inquiry,/clickerp_pi_sourcing,/clickerp_pi_dossier,/clickerp_guide,/clickerp_roles" --stop-after-init`

---

# PR_TERAKHIR — Anti-Duplicate Engine 4 Lapis + Lookup Maps (`feat/partner-dedupe-places`)

## Ringkasan
Modul baru `clickerp_partner_dedupe` (depends `base, mail, contacts, crm, clickerp_brand`; **tanpa dependensi keras ke `clickerp_address`**, yang belum digabung). Normalisasi, HARD BLOCK NPWP/NIK/ID tempat, peringatan lunak pg_trgm, Duplicate Radar (Owl), kandidat harian, Safe Merge non-destruktif, adapter Places opsional (default `none`). Dokumentasi: `docs/partner-dedupe-and-places.md`. Tes: 31 lulus di `/clickerp_partner_dedupe`.

## Bagian yang BELUM diverifikasi
- **Browser:** widget Owl `partner_dedupe_radar` (kartu, aksi, panel Maps), tampilan wizard Safe Merge, menu & view XML hanya divalidasi saat instal; JS hanya dicek sintaks. Lakukan satu putaran manual sebelum merge.
- **Google Places sungguhan:** tidak ada kunci/internet. Nama parameter `sessionToken` di Place Details (query) dan sub-field `addressComponents` mengikuti referensi REST namun belum diuji; uji dengan kunci BYOK di lingkungan staging.
- Photon: belum diuji terhadap server Photon nyata (hanya mock).
- Cron `_cron_scan` diuji logikanya, bukan lewat penjadwal; kinerja pada puluhan ribu kontak belum diukur (disarankan salinan DB).

## Item non-kritis (ditunda)
- Optimasi UI Radar (cache hasil per kunci, indikator "sedang memeriksa", navigasi keyboard).
- Alat batch lanjutan: Safe Merge >2 kontak sekaligus, aksi massal "Bukan duplikat", penggabungan otomatis berkeyakinan tinggi.
- Perluasan daftar gelar (belakang/depan) dan domain email publik; saat ini daftar konservatif agar nama seperti Heri/Siti/Putri aman.
- Queue WhatsApp eksternal: `evaluate_incoming_partner` siap dipakai, penghubung/antrean peninjau belum dibuat.
- **Instal `phonenumbers`** di `Dockerfile` (belum terpasang; fallback ID aktif).
- `clickerp_roles`: grup `Manajer Duplikat Kontak` belum dimasukkan ke paket peran "Administrator ClickERP" (modul itu tidak bergantung pada modul ini); otomatis ada di `base.group_system`.
- `is_company` Odoo 20 diturunkan dari NPWP — kontak perusahaan tanpa NPWP dan tanpa badan hukum dalam nama ("Toko Maju") diperlakukan seperti nama orang (peringatan ringan).
- Penegakan alasan hanya saat pembuatan lewat UI/impor; edit kontak lama tidak memaksa alasan.
- Rate-limit & token sesi berada di memori proses (per worker).
- Alamat Maps → master `clickerp_address` hanya parsing teks; level kecamatan/kelurahan tak pasti selalu `needs_review`.

## Konfigurasi aktivasi
Lokal & produksi: penyedia Maps **`none`** secara bawaan; `override_mode=warn`. Aktifkan Photon (isi URL self-hosted) atau Google Places (isi API key sendiri) di Pengaturan ▸ Duplikat Kontak.

---

# PR_TERAKHIR — Mesin Alamat (`feat/address-engine`)

## Ringkasan
Modul baru `clickerp_address` (depends `clickerp_brand`, `base_address_extended`, `sale`, `purchase`, `stock`, `account`, `crm`, `hr`): master wilayah + kode pos + alias, alamat terpadu, snapshot dokumen, `AddressService`, CLI `seed_addresses`, komponen Owl `AddressInput`, halaman Address Hygiene. Dokumentasi: `docs/address-engine.md`.

## Bagian yang BELUM diverifikasi di browser
Tidak ada browser di container. Belum diuji manual: render/interaksi `AddressInput` (dropdown, Smart Paste, reverse lookup), `AddressSnapshot`, halaman Address Hygiene, dan tata letak halaman "Alamat" di form kontak/perusahaan/gudang/lead. Sintaks JS lolos `node --check`; XML view lolos validasi Odoo. API Owl 3 (`proxy`, `useProps`, `fieldDependencies`) mengikuti pola widget bawaan, tetapi eksekusi nyata belum dilihat. **Lakukan satu putaran manual di browser sebelum merge.**

## Item non-kritis (ditunda)
- Photon/Geofabrik (geocoding/peta lokal) dan libpostal sebagai penyedia `clickerp.address.external.parser` — hook sudah ada, penyedia belum.
- Di form kontak utama, blok alamat bawaan Odoo kini disembunyikan dan digantikan `AddressInput` (kolom tetap ada & sinkron); tab "Alamat Lain" menampung alamat tambahan. Belum terverifikasi di browser.
- **Master wilayah kosong setelah instal modul**: autocomplete baru bekerja setelah `seed_addresses` dijalankan (data ID lengkap sudah dimuat ke DB dev `clickerp` pada 2026-12-20 dari berkas cahyadsn: 38 provinsi, 514 kota, 7.285 kecamatan, 83.762 kelurahan).
- Cleanup data legacy (`hygiene_auto_resolve` baru mencocokkan kota berkeyakinan tinggi) dan **penghapusan kolom lama** — sengaja tidak dilakukan.
- `--download` belum diuji online (tanpa jaringan di sesi ini); URL berkas bisa berubah. Lisensi data di `ATTRIBUTIONS.md` perlu diverifikasi ulang.
- Muat seed penuh (ID ≈ 83 ribu kelurahan, GeoNames global) belum dijalankan; performa hanya diuji pada fixture mini. Sarankan jalankan di salinan DB lebih dulu.
- Grup `Administrator Alamat` ditambahkan otomatis ke `base.group_system`; belum dimasukkan ke paket peran "Administrator ClickERP" di `clickerp_roles` (modul itu tidak bergantung pada `clickerp_address`).
- Konversi lead→kontak membawa `clickerp_*` (RT/RW/kecamatan/kelurahan/kota master); alur "gabung lead" tidak ditangani.
- Alamat pribadi karyawan hanya dikelola Petugas SDM (tidak ada swa-layanan karyawan).
- Pencarian `fuzzy` memakai `similarity`/`word_similarity` tanpa `unaccent` (nama sudah dinormalisasi tanpa aksen di `name_norm`).

---

## Audit Zero-Friction Data Entry Standard — 2026-12-22
> Sumber lengkap: `AUDIT_ZERO_FRICTION.md`. Urutkan pengerjaan dari Fondasi/Core lalu P0 -> P1 -> P2 -> P3. Catatan: ZF-001 memperluas butir lama *Anti-Duplicate* "Penegakan alasan hanya saat pembuatan lewat UI/impor" dan "Queue WhatsApp eksternal: `evaluate_incoming_partner` siap dipakai" (tidak ada ID lama).

- [x] **[ZF-001] [P0]** `clickerp_partner_dedupe + clickerp_brand + clickerp_ai (+ai_native)` — Gatekeeper anti-duplikat tidak menutup jalur cepat pembuatan kontak
  - **Bukti:** `clickerp_partner_dedupe/models/res_partner.py:106-138` (enforce hanya bila ctx `partner_dedupe_enforce`/`import_file`, disetel hanya di `web_save`); tidak ada override `name_create` di addons; `odoo/addons/crm/models/crm_lead.py:1966-1987` (konversi lead->partner hanya cocok email); `clickerp_brand/models/partner.py:9-20` (`_clickerp_find_or_create` hanya cocok email, `create` sudo; dipakai `clickerp_appointment/models/appointment.py:322` dan `clickerp_helpdesk/controllers/main.py:54`); `clickerp_ai/models/ai_core.py:255` dan `clickerp_ai_native/models/agent.py:31-34` (`Model.create(values)` tanpa dedupe); `partner_dedupe/models/dedupe_service.py:285` (`evaluate_incoming_partner` tanpa satu pun pemanggil di addons)
  - **Masalah:** Kontak ganda lahir lewat jalur paling sering dipakai: ketik nama di many2one lalu 'Buat', konversi lead, booking/tiket publik beda email tapi HP/nama sama, usulan AI 'Buat Kontak'. Hanya form utama (`web_save`) dan impor yang dijaga.
  - **Target Perbaikan:** Lapis 2/4: pasang `evaluate_incoming_partner` sebagai gatekeeper tunggal di `res.partner.name_create`, `crm.lead._create_customer`, `_clickerp_find_or_create` (pindahkan helper ke modul dedupe atau balik arah dependensi), dan `execute_step`/`propose_create` (kartu persetujuan menampilkan kandidat). `exact_match` -> pakai yang ada; `review_required` -> buka form lengkap dengan Radar. Aktifkan enforce secara default untuk semua `create` non-sistem (kecuali `skip_dedupe_check`).
  - **Dependensi:** `Mandiri (modul dedupe); lalu dipakai Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-007] [P0]** `clickerp_invoice_ai` — Digitalisasi menimpa isian manual diam-diam dan memilih vendor fuzzy sebelum auto-post
  - **Bukti:** `clickerp_invoice_ai/models/digitize.py:106-138` (menulis `partner_id`, `ref`, tanggal; `invoice_line_ids=[(5,0,0)]+lines` di baris 137); `:82-93` (loop semua partner ber-VAT lalu `=ilike`/`ilike` ambil satu); `:182-194` (cron `auto` + `autopost=always` -> `action_post`)
  - **Masalah:** Koreksi user pada draf hilang; 'PT Maju' bisa cocok 'PT Maju Jaya Abadi' lalu tagihan terposting ke vendor salah tanpa jejak per-field.
  - **Target Perbaikan:** Lapis 0/3: isi hanya field kosong, field terisi jadi saran per-field (Apply/Undo); jangan hapus baris bila sudah ada; vendor dicari via `partner.dedupe.service.find_candidates` - hanya `exact_match` diisi otomatis (`source=lookup, confidence=high`), sisanya low-confidence; tolak auto-post bila confidence < high.
  - **Dependensi:** `ZF-003`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-012] [P0]** `clickerp_pi_inquiry` — Pelanggan baru tidak pernah menjadi kontak lewat jalur anti-duplikat; `partner_id` quick-create terbuka
  - **Bukti:** `clickerp_pi_inquiry/models/quote.py:38`; `wizard/quick_quote.py` (buntu bila partner kosong); `partner_id` pada inquiry dan wizard Penawaran Cepat tanpa `no_quick_create`; enforce dedupe hanya lewat `web_save` (`partner_dedupe/models/res_partner.py:106-138`); `inquiry.py:141-150` (`_ensure_lead` sudah memakai `find_candidates` - pola yang benar)
  - **Masalah:** Quick-create nama-saja menghasilkan kontak ganda; di sisi lain pelanggan baru terpaksa keluar alur untuk membuat kontak.
  - **Target Perbaikan:** Lapis 4: quick-create kontak dari inquiry lewat gatekeeper (ZF-001) dengan prefill dari lead/WA; pengikatan otomatis `inquiry.py:144` ditampilkan transparan (`source=lookup, confidence`).
  - **Dependensi:** `ZF-001`
  - **Status Bukti:** `[VERIFIED-CODE] / [NEEDS-RUNTIME-CHECK] (UI)`

- [x] **[ZF-017] [P0]** `clickerp_pi_sourcing` — Quick-create pemasok dan produk kandidat dari baris kutipan/discovery tidak lewat gatekeeper
  - **Bukti:** `clickerp_pi_sourcing` view `partner_id` tanpa `no_create` pada profil pemasok/kutipan; `product_tmpl_id` kandidat quick-create di dua view; `models/supplier.py:102-107` (`duplicate_note` baru muncul setelah simpan); `partner_dedupe/dedupe_service.py:27` (mode `warn`)
  - **Masalah:** Pemasok/produk ganda dibuat saat entri kutipan; peringatan datang terlambat.
  - **Target Perbaikan:** Lapis 4 + gatekeeper: quick-create via ZF-001/ZF-015; cek brand+model+part number pada produk kandidat sebelum buat.
  - **Dependensi:** `ZF-001, ZF-015`
  - **Status Bukti:** `[VERIFIED-CODE] / [NEEDS-RUNTIME-CHECK] (UI)`

- [x] **[ZF-036] [P0]** `clickerp_marketing_automation` — Wizard Templat dan wizard AI menimpa kampanye diam-diam dan menghapus semua aktivitas
  - **Bukti:** `clickerp_marketing_automation/models/templates.py:132-138` (`campaign.write(model_id, trigger_type, domain)` lalu `campaign.activity_ids.unlink()`); `views/campaign_views.xml:13-14` (tombol hanya disembunyikan saat kampanye berjalan)
  - **Masalah:** Kampanye yang sudah disusun user hilang tanpa konfirmasi.
  - **Target Perbaikan:** Konfirmasi dengan ringkasan diff; terapkan sebagai kampanye baru (Duplicate & Modify) atau hanya pada kampanye kosong.
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-002] [P1]** `clickerp_partner_dedupe` — Mode default `warn` tidak menahan apa pun; Radar tidak ada di quick-create
  - **Bukti:** `partner_dedupe/models/dedupe_service.py:27` (mode default `warn`), `:303-307` (`_enforce_override` return awal bila bukan `require_reason`); `views/res_partner_views.xml:10` (Radar `invisible="id"`, hanya form utama); `static/src/radar/radar.js:23` (payload lead memakai `partner_name` saja, server `crm_lead.py:10-11` memakai `partner_name or contact_name`)
  - **Masalah:** Peringatan bisa diabaikan sehingga 'gatekeeper' tidak menjaga; lead tanpa nama perusahaan tidak memicu Radar di UI.
  - **Target Perbaikan:** Default `require_reason` hanya untuk kandidat `high`/exact (`warn` tetap lunak); samakan peta payload lead di `radar.js`; verifikasi Radar pada dialog 'Buat dan Edit'.
  - **Dependensi:** `ZF-001`
  - **Status Bukti:** `[VERIFIED-CODE] / [NEEDS-RUNTIME-CHECK] (dialog)`

- [x] **[ZF-003] [P1]** `fondasi (lintas modul)` — Kontrak seragam {value, source, confidence} belum ada - 4 dialek berbeda
  - **Status (Sprint 3):** SELESAI — kandidat duplikat kontak dan hasil baca tagihan kini membawa asal dan keyakinan yang sama (`source`, `confidence`). Radar menulis "Sangat mirip/Mungkin sama/Sedikit mirip", dan tagihan menyebut isian yang perlu dicocokkan. Posting otomatis tidak berubah.
  - **Bukti:** address: `clickerp_address/models/service.py:461-468` (float + `level`); dedupe: `dedupe_service.py:205-207` (`score` + `match_level`); barcode: `clickerp_barcode/models/service.py:93-154` (`type`/`status`); invoice_ai: `clickerp_invoice_ai/models/digitize.py:144-145` (tidak ada); PI inquiry `find_matches` mengembalikan `{product, score, matched_by, reasons}`
  - **Masalah:** Tiap modul menafsirkan keyakinan sendiri; UI tidak bisa menyorot low-confidence secara seragam; `clickerp.ai.service` hanya mengembalikan respons mentah (`clickerp_ai/models/ai_service.py:94-126`).
  - **Target Perbaikan:** Definisikan satu kontrak di SmartFillService (`{value, source: rule|lookup|ai, confidence: high|medium|low}`) dengan adaptor untuk lima dialek di atas; tambah `ask_fields(schema, text)` di `clickerp.ai.service` yang membungkus hasil `source=ai`. Ambil `parse_raw_address` sebagai kontrak referensi.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-005] [P1]** `clickerp_partner_dedupe + clickerp_l10n_id_tax` — Field `clickerp_nik` didefinisikan dua kali dan tampil dua kali di form kontak
  - **Status (Sprint 2):** SELESAI — NIK tampil sekali. Definisinya tetap ada di dua modul karena keduanya bisa dipasang terpisah; hak aksesnya sudah disamakan di Sprint 1.
  - **Bukti:** `clickerp_partner_dedupe/models/res_partner.py:32` (dengan `groups`) vs `clickerp_l10n_id_tax/models/res_partner.py:14` (tanpa grup, tanpa saling depend); `l10n_id_tax/views/inherit_views.xml:8-12` (NIK/NPWP/NITKU di tab utama bawah `vat`) vs `partner_dedupe/views/res_partner_views.xml:13`
  - **Masalah:** Pembatasan akses NIK tidak konsisten; tiga field identitas pajak menumpuk di halaman utama kontak.
  - **Target Perbaikan:** Satu pemilik field; modul lain `_inherit` tanpa redefinisi; pindahkan NIK/NITKU ke grup/tab sekunder (`ui_tier=secondary`).
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[NEEDS-RUNTIME-CHECK]`

- [x] **[ZF-006] [P1]** `clickerp_ai + clickerp_ai_native` — Dua eksekutor aksi AI kembar; `create` mode auto tanpa gatekeeper
  - **Bukti:** `clickerp_ai/models/ai_core.py:244-266` vs `clickerp_ai_native/models/agent.py:25-52`
  - **Masalah:** Perbaikan (mis. dedupe, konfirmasi) harus dibuat dua kali; otonomi `auto` bisa membuat master duplikat.
  - **Target Perbaikan:** Satu `execute_step` bersama di `clickerp_ai`; blok/rute `create` master lewat ZF-001.
  - **Dependensi:** `ZF-001`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-008] [P1]** `clickerp_invoice_ai` — Fitur wajib API key AI: tanpa fallback rule-based dan tanpa confidence per field
  - **Bukti:** `clickerp_invoice_ai/models/digitize.py:69-80` (`_clickerp_call_ai` -> `ai.service.complete`, `NOT_CONFIGURED`), `:144-145` (hanya catatan chatter)
  - **Masalah:** Melanggar syarat 100% jalan tanpa AI; user tidak tahu field mana hasil tebakan; vendor baru harus diketik ulang dari dokumen (`:109-110`).
  - **Target Perbaikan:** Lapis 3: ekstraksi teks PDF + regex (NPWP, tanggal, total, nomor faktur) dulu, AI BYOK hanya fallback; tool-schema AI menambah `confidence`; tombol Lapis 4 'Buat vendor dari dokumen' melalui gatekeeper (ZF-001).
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-009] [P1]** `clickerp_barcode` — Pindai kode tak dikenal berhenti buntu; resolver tanpa confidence/source
  - **Status (Sprint 2):** SELESAI — kode tak dikenal bisa ditautkan ke produk yang ada dari layar pindai (perlu hak ubah produk; barcode yang sudah terisi tidak pernah diganti).
  - **Bukti:** `clickerp_barcode/models/service.py:154,390,887`; `clickerp_barcode/static/src/js/barcode_app.js:306-307`; `service.py:80-97` (`_find_product` hanya `strip()`, normalisasi GTIN baru lewat GS1 opsional `gs1.py:154`)
  - **Masalah:** Operator gudang harus keluar aplikasi untuk menautkan barcode ke produk.
  - **Target Perbaikan:** Lapis 4: aksi 'Tempel ke produk' / quick-create produk minimal lewat gatekeeper produk; bungkus hasil `{type, source: lookup|rule, confidence}`; terapkan `gtin_candidates` juga untuk kode polos 8/12/13/14 digit.
  - **Dependensi:** `ZF-003, ZF-015`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-013] [P1]** `clickerp_pi_inquiry` — Tidak ada tempel/parse teks WA/email; `lead.description` tidak dibawa
  - **Bukti:** `clickerp_pi_inquiry/models/crm_lead.py:16-23` (hanya partner/email/telepon/nama dibawa); tidak ada JS di `static/src` modul
  - **Masalah:** Permintaan mentah pelanggan diketik ulang menjadi baris & requirement.
  - **Target Perbaikan:** Lapis 3: `PasteOrDropZone` di form inquiry: parser rule-based (qty, satuan, merek/model, part number) -> baris dengan confidence; AI BYOK hanya fallback; kecocokan memakai `find_matches`.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-014] [P1]** `clickerp_pi_inquiry` — Carry-over Lead->Inquiry->SO/Sourcing putus (satuan, target harga, anggaran, catatan, kanal, lampiran)
  - **Bukti:** `clickerp_pi_inquiry/models/quote.py:29,63` (field tidak masuk `sale.order`); `models/line.py:193` + `clickerp_pi_sourcing/models/discovery.py:195-216` (persyaratan diratakan jadi teks); `crm_lead.py:16-23` (owner, deadline, kanal tidak dibawa)
  - **Masalah:** Info yang sudah ada di dokumen induk diketik ulang pada Quotation dan Sourcing.
  - **Target Perbaikan:** Lapis 0: perluas pemetaan derived (uom_id, target_price, budget, notes, channel_ref, lampiran) dan bawa lampiran lewat `clickerp.documents.central`; satukan default turunan lead->inquiry (kini ditulis di dua tempat).
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-015] [P1]** `clickerp_pi_core` — Produk baru tidak melewati gatekeeper SKU/part number/merek+model; `pi_part_number` tidak unik
  - **Bukti:** `clickerp_pi_core/models/product.py` (`pi_part_number`); `models/manufacturer.py` (cek duplikat produsen tidak memeriksa alias)
  - **Masalah:** Produk kembar karena beda kapitalisasi/format SKU; tidak ada deteksi saat quick-create produk kandidat.
  - **Target Perbaikan:** Lapis 2: gatekeeper produk (normalizer ZF-004 + `pi.matching.service.find_matches`) pada `product.template.create` jalur cepat; peringatan lalu blok `exact`.
  - **Dependensi:** `ZF-004`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-016] [P1]** `clickerp_pi_core` — Penawaran + Versi harga butuh dua form terpisah
  - **Bukti:** `clickerp_pi_core/models/offer.py` (`pi.offer.product_tmpl_id`) dan `pi.offer.version` (`offer_id`, `selling_price` wajib)
  - **Masalah:** Membuat penawaran pertama = dua kali simpan/navigasi.
  - **Target Perbaikan:** Lapis 4/0: buat versi pertama inline (one2many editable) atau wizard 'Buat Penawaran' yang menurunkan `valid_until` dari preset.
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-018] [P1]** `clickerp_pi_sourcing` — Parser kutipan pemasok hanya AI, tanpa rule-based dan tanpa confidence per nilai
  - **Bukti:** `clickerp_pi_sourcing/wizard/extract.py` (`pi.quotation.extract`, `ask_json`); gerbang hanya `ai_suggested`/`ai_checked` per baris; `wizard/extract.py:37`
  - **Masalah:** Tanpa API key tidak ada jalur tempel teks penawaran; ekstraksi ulang menggandakan baris; user harus memeriksa semua sel tanpa sorotan.
  - **Target Perbaikan:** Lapis 3: parser rule-based (tabel/CSV/teks 'qty x harga') dengan `{value, source, confidence}`, AI fallback; sorot low-confidence; ekstraksi idempoten (kunci baris).
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-019] [P1]** `clickerp_pi_sourcing` — Estafet Discovery -> Kutipan -> Biaya putus; wizard `cost_to_version` meminta ketik ulang masa berlaku & garansi
  - **Bukti:** `clickerp_pi_sourcing/models/*` dan `wizard/*` tidak memuat aksi 'buat kutipan dari kandidat', 'buat analisis dari baris kutipan', 'buat profil dari kutipan'; wizard `pi.cost.to.version` mewajibkan `selling_price`, `valid_until_date`
  - **Masalah:** Data yang sudah ada di kutipan/biaya diketik ulang saat menuju versi penawaran.
  - **Target Perbaikan:** Lapis 0: tombol estafet tiga arah yang membawa data+lampiran; default `valid_until_date` = batas kutipan/biaya, `warranty_months` dari kutipan.
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-020] [P1]** `clickerp_pi_dossier` — Tidak ada preset spesifikasi inti per kategori dan tidak ada tempel/impor dari datasheet
  - **Bukti:** `clickerp_pi_dossier/models/spec.py` (`pi.product.spec` butuh `product_tmpl_id`, `attribute_id`; `_applicable` hanya dipakai skor, `:136` nilai 0 dianggap kosong)
  - **Masalah:** Spesifikasi produk diketik atribut demi atribut.
  - **Target Perbaikan:** Lapis 1/3: Apply Preset per kategori (atribut inti terisi baris kosong) + PasteOrDropZone datasheet (rule-based dulu).
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-022] [P1]** `clickerp_l10n_id_tax` — NPWP salah panjang diam-diam dianggap 'tanpa NPWP' sehingga tarif PPh naik; objek pajak baris tanpa default
  - **Bukti:** `clickerp_l10n_id_tax/models/res_partner.py:22-34`; `models/withholding.py:66`; `clickerp_tax_object_id` pada baris tagihan tanpa default dari vendor/akun
  - **Masalah:** Bukti potong bisa memakai tarif tinggi tanpa peringatan; objek pajak diketik berulang per baris.
  - **Target Perbaikan:** Lapis 1/2: peringatan (confidence low) untuk NPWP 14/17 digit tidak valid, bukan diam-diam; default `tax_object` dari vendor/akun terakhir (SmartPreset).
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-023] [P1]** `clickerp_bank_import` — Pencocokan partner tanpa source/confidence dan wildcard `=ilike`; pemetaan kolom tidak tersimpan
  - **Bukti:** `clickerp_bank_import/models/bank_import.py:89-116` (pencocokan partner), `:61-76` + `duplicates.py` (deteksi duplikat baris sudah baik)
  - **Masalah:** Partner bisa salah cocok tanpa sorotan; `%`/`_` di nama dianggap wildcard; pemetaan kolom diulang tiap impor.
  - **Target Perbaikan:** Lapis 2/3: `{value, source: lookup, confidence}` via dedupe service; escape wildcard; simpan pemetaan kolom sebagai preset per jurnal; PasteOrDropZone untuk file/teks mutasi.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-024] [P1]** `clickerp_bank_reconcile` — Skor saran tidak dipetakan ke pita confidence; auto-reconcile massal tanpa pratinjau
  - **Bukti:** `clickerp_bank_reconcile/models/bank_rec.py:53-83` (skor + `why`), `:287-298` (auto massal); `views/matching.xml:77-82`
  - **Masalah:** Rekonsiliasi massal bisa salah tanpa pratinjau/laporan rinci.
  - **Target Perbaikan:** Pita high/medium/low + sorot; wizard pratinjau sebelum auto-reconcile; normalisasi nomor dokumen pada label.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-025] [P1]** `clickerp_account_loan` — Pinjaman: 5 field diketik manual (+`interest_rate` tanpa default eksplisit), akun tanpa default last-used, tanpa jalur cepat
  - **Bukti:** `clickerp_account_loan/models/loan.py` (`name`, `amount`, 3 akun wajib; `interest_rate` required)
  - **Masalah:** Hingga 6 field wajib saat draft; akun diketik tiap pinjaman.
  - **Target Perbaikan:** Pindahkan 3 akun ke `required_on_stage` (konfirmasi) dengan default last-used/jurnal; tambah Duplicate & Modify / Apply Preset.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-027] [P1]** `clickerp_appointment` — Booking backend memaksa ketik ulang nama/email/akhir waktu (5 field wajib)
  - **Bukti:** `clickerp_appointment/views/booking_views.xml:15-24`; model `clickerp.appointment.booking` (`type_id`, `name`, `email`, `start`, `stop` wajib)
  - **Masalah:** Memilih kontak tidak mengisi nama/email; `stop` tidak dihitung dari `type.duration`.
  - **Target Perbaikan:** Lapis 0: onchange `partner_id` -> nama/email; `stop = start + durasi jenis`; field wajib turun jadi `type_id`, `start`, kontak.
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-028] [P1]** `clickerp_helpdesk` — Klasifikasi AI menimpa prioritas dan tipe diam-diam, tanpa confidence dan tanpa jalur rule-based
  - **Bukti:** `clickerp_helpdesk/models/ticket.py:228-233`; `clickerp_ai/models/ai_service.py:117-126` (error tanpa kunci)
  - **Masalah:** Pilihan manual agen tertimpa; tombol error tanpa API key.
  - **Target Perbaikan:** Lapis 3: klasifikasi rule-based (kata kunci/SLA/pelanggan) dulu; AI fallback; hanya isi bila kosong atau sebagai saran dengan confidence.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-029] [P1]** `clickerp_planning` — Templat shift: jam templat ditambahkan ke UTC (08:00 jadi 15:00 WIB) dan `_onchange_template` menimpa jam/peran manual
  - **Bukti:** `clickerp_planning/models/planning.py:157-173`
  - **Masalah:** Jadwal salah zona waktu dan koreksi manual tertimpa.
  - **Target Perbaikan:** Konversi zona waktu user; hanya isi bila kosong; default peran dari `employee.default_planning_role_id` (`employee.py:9`, kini tidak dipakai).
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[NEEDS-RUNTIME-CHECK]`

- [x] **[ZF-030] [P1]** `clickerp_field_service + clickerp_helpdesk` — Carry-over Tiket -> Tugas Lapangan -> Faktur tidak lengkap; risiko stok keluar ganda
  - **Bukti:** `clickerp_field_service/models/task.py:355-367,304-324` (lampiran, prioritas, jadwal, analytic, tautan tiket tidak terbawa; proyek FSM `limit=1`); `:263,319-322` (picking FSM dan SO dari material yang sama)
  - **Masalah:** Data diketik ulang di tugas dan faktur; potensi pengiriman ganda.
  - **Target Perbaikan:** Lapis 0: estafet membawa data+lampiran; proyek dari preset; cek idempotensi stok.
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[NEEDS-RUNTIME-CHECK]`

- [x] **[ZF-032] [P1]** `clickerp_documents` — Tidak ada drop zone / upload wizard / klasifikasi rule-based; auto-sort AI menimpa folder; tanpa deteksi duplikat file
  - **Status (Sprint 3):** SELESAI — berkas bisa dijatuhkan ke layar Dokumen (kanban dan daftar), lalu masuk ke formulir Unggah untuk diperiksa sebelum disimpan.
  - **Bukti:** `clickerp_documents/views/document_views.xml:38-67` (kanban tanpa area unggah); `models/document.py:306` (`save_attachment_to_documents` tanpa pemanggil); `models/folder.py:233-258` (auto-sort AI memindahkan dokumen tanpa konfirmasi/confidence); `clickerp_ai/models/ai_service.py:92` (UserError tanpa kunci); `default_tag_ids` hanya dipakai alias email
  - **Masalah:** Unggah dokumen = banyak klik + klasifikasi manual; tanpa kunci AI auto-sort mati; berkas sama bisa diunggah ganda.
  - **Target Perbaikan:** Lapis 3/4: `PasteOrDropZone` di kanban + klasifikasi rule-based (nama berkas, tipe, pemasok) dengan confidence; auto-sort = saran, bukan pindah otomatis; hash berkas untuk anti-duplikat.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-033] [P1]** `clickerp_studio` — Seluruh pembuatan laporan/otomasi/kolom kustom bergantung pada AI
  - **Status (Sprint 3):** SELESAI — administrator menambah kolom kustom lewat Studio ▸ Kolom Kustom tanpa AI, di formulir utama atau tab "Kolom Tambahan".
  - **Bukti:** `clickerp_studio/models/ai_integration.py`; `views/studio_views.xml:27` (form manual hanya menampilkan definisi readonly); `models/customize.py:97-103` (semua kolom kustom di satu group tanpa tier)
  - **Masalah:** Tanpa API key modul tidak bisa dipakai.
  - **Target Perbaikan:** Form manual terbatas (preset otomasi/laporan) sebagai jalur utama, AI fallback; pola propose-confirm dipertahankan.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-034] [P1]** `clickerp_approvals` — Permintaan persetujuan tidak membawa lampiran dari transaksi induk; aturan wajib ganda sejak Draft
  - **Bukti:** `clickerp_approvals/models/gate.py` (`action_request_approval`); `data/approval_data.xml` (kategori `contract`/`payment`: `has_document=required`); `views/request_views.xml:44-60` (`required=` di XML aktif sejak Draft padahal `_check_ready` sudah menjaga saat kirim)
  - **Masalah:** Pemohon unggah ulang berkas yang sudah ada di transaksi.
  - **Target Perbaikan:** Lapis 0: bawa lampiran induk via `res_model/res_id`; pindahkan `required` XML ke `required_on_stage` (Submit).
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-037] [P1]** `clickerp_marketing_automation` — Wizard AI tanpa fallback tanpa kunci; pembuatan mailing list dan program diskon 10% tanpa konfirmasi
  - **Status (Sprint 2):** SELESAI — program kupon, besar diskon, dan daftar mailing bisa dipilih; tanpa kunci AI, deskripsi dicocokkan ke templat.
  - **Bukti:** `clickerp_ai/models/ai_service.py:90-92`; `templates.py:119-127,161`; tombol 'Tanya AI' selalu tampil
  - **Masalah:** Efek samping tak diminta; fitur mati tanpa API key.
  - **Target Perbaikan:** Templat rule-based dari Python dipindah ke data/preset; AI fallback; tampilkan efek samping sebagai opsi centang.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-038] [P1]** `clickerp_marketing_automation` — Enroll kampanye tidak melewati gatekeeper kontak; dedupe sendiri
  - **Bukti:** `clickerp_marketing_automation/models/campaign.py:179-200` (hanya `unique_field_id`, opsional dan default kosong); `events.py:11-12` (`email =ilike` `limit=1`); manifest tidak bergantung `clickerp_partner_dedupe`
  - **Masalah:** Kontak ganda ikut menerima pesan ganda; pemicu event memilih partner ambigu.
  - **Target Perbaikan:** Pakai `partner.dedupe.service` untuk resolusi kontak; default `unique_field_id` = email ternormalisasi.
  - **Dependensi:** `ZF-001`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-039] [P1]** `clickerp_subscriptions` — `plan_id` menimpa `price_unit` manual pada baris SO; plan tak membawa harga/duplikat
  - **Bukti:** `clickerp_subscriptions/models/subscription.py:112-126`; `plan.py:25` (harga `copy=False`); `subscription.py:346-353` (upsell tidak membawa alamat, fiscal position, team)
  - **Masalah:** Harga manual tertimpa; ketik ulang harga plan dan alamat saat upsell.
  - **Target Perbaikan:** Hanya isi harga bila kosong; prefill dari `list_price`; salin harga pada duplikat; carry-over alamat/FP/team.
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-040] [P1]** `clickerp_quality` — Titik kontrol tanpa scope berlaku untuk semua produk (default `required=True`) sehingga bisa memblokir validasi picking
  - **Bukti:** `clickerp_quality/models/` `_matches_product` mengembalikan True bila scope kosong; tidak ada preset titik
  - **Masalah:** Titik baru tanpa scope diam-diam menjadi blokade global.
  - **Target Perbaikan:** Wajib scope atau konfirmasi eksplisit; preset titik per kategori.
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[NEEDS-RUNTIME-CHECK]`

- [x] **[ZF-004] [P2]** `fondasi (lintas modul)` — Normalisasi identifier tersebar >=7 salinan (HP, NPWP/NIK, rekening, GTIN, part number)
  - **Status (Sprint 3):** SELESAI — nomor rekening, nomor part, GTIN, dan teks polos pindah ke `clickerp_smartfill/lib/identifiers.py`; pemakai lama mengekspor ulang. `manufacturer.normalize_name` sengaja dibiarkan (artinya beda dan nilainya tersimpan).
  - **Bukti:** `clickerp_partner_dedupe/services/normalizer.py`; `clickerp_invoice_ai/models/digitize.py:85-89`; `clickerp_bank_import/models/bank_import.py:92`; `clickerp_l10n_id_tax/models/res_partner.py:22-38`; `clickerp_barcode/models/gs1.py:154`; `clickerp_address/lib/text.py:13-43`; part number PI: `pi_inquiry/models/matching.py` (memakai `nz._plain` privat), `pi_core` manufacturer.py, `pi_sourcing` discovery.py `normalize_key`, `pi_sourcing` extract.py:37 (pencarian `=` pada kode mentah)
  - **Masalah:** Aturan beda-beda menyebabkan duplikat karena kapitalisasi/format, dan perbaikan harus berkali-kali.
  - **Target Perbaikan:** Satu paket normalizer bersama (HP E.164, NPWP/NIK, rekening, GTIN, brand+model+part number) yang diimpor semua modul; migrasikan 4 versi part number PI dan loop `isalnum` di invoice_ai.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-010] [P2]** `clickerp_address` — 'Terapkan' Smart Paste menimpa semua field alamat tanpa diff/undo; confidence per hasil, bukan per field
  - **Status (Sprint 2):** SELESAI — nilai sekarang dan hasil urai tampil berdampingan, dengan centang per bagian dan tombol Urungkan.
  - **Bukti:** `clickerp_address/static/src/components/address_input.js:316-335`; `models/service.py:461-468`; `lib/parser.py:157-164`
  - **Masalah:** User yang sudah mengetik jalan lalu menempel teks lain kehilangan nilai; ambang hard-coded sehingga tidak reusable.
  - **Target Perbaikan:** Kolom 'nilai sekarang' vs 'hasil parse' dengan centang per field + Undo; ekstrak sebagai `PasteOrDropZone`; keluarkan `fields:[{value, source, confidence}]` dari `parse_raw_address`.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-011] [P2]** `clickerp_guide` — Aturan `scope=new` hanya dipakai satu modul; belum menjelaskan field minimum/required_on_stage
  - **Status (Sprint 2):** SELESAI — petunjuk rekaman baru untuk penawaran, pembelian, kontak, prospek, dan produk.
  - **Bukti:** `clickerp_guide/models/guide.py:37-60,161-165`; hanya `clickerp_pi_inquiry/data/guide.xml` memakai `scope=new`
  - **Masalah:** Tidak ada petunjuk 'cukup isi ini dulu' pada kontak, lead, sale.order.
  - **Target Perbaikan:** Tambah rule `new` yang menyorot field minimum dan menampilkan sumber auto-fill lewat `field_hints`.
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-021] [P2]** `clickerp_pi_core + pi_inquiry + pi_sourcing + pi_dossier` — Detail UX PI: skor kecocokan tanpa pita high/medium/low, sumber default 'datasheet', tanpa preset komponen biaya
  - **Bukti:** `pi_inquiry/models/matching.py:160` (`ai_suggest` mengirim 60 produk pertama tanpa urutan relevansi); `pi_dossier` `source` default `datasheet`; `pi_sourcing` `_onchange_kind` menimpa isian; tidak ada `ui_tier`/preset di keempat modul
  - **Masalah:** Kecocokan eksak 100 tetap perlu klik; label sumber menyatakan bukti yang belum ada; user mengetik ulang komponen biaya impor.
  - **Target Perbaikan:** Petakan skor ke pita confidence + sorot; kandidat AI = top-N lokal; `default source` kosong; SmartPreset komponen biaya.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-026] [P2]** `clickerp_account_asset, budget, closing, deferred, payment_batch` — Penimpaan onchange dan default periode/akun yang belum cerdas
  - **Status (Sprint 2):** SELESAI — tanggal akhir penangguhan diusulkan dari yang terakhir pada produk/akun yang sama; batch pembayaran diurutkan dengan alasan dan tingkat keyakinan.
  - **Bukti:** `clickerp_account_asset/models/account_asset.py:68-74` (`_onchange_model_id` menimpa 10 field tanpa konfirmasi); `account_budget` & `account_closing` (`date_from`/`date_to` tidak diturunkan dari tahun fiskal); `account_deferred` (tanggal per baris tanpa preset); `l10n_id_tax` nomor Faktur Pajak tak dicek duplikat per vendor; `payment_batch` cocok ke mutasi hanya berdasarkan jumlah
  - **Masalah:** Ketik ulang dan risiko menimpa isian manual saat ganti model aset.
  - **Target Perbaikan:** Hanya isi field kosong atau tampilkan diff; default periode dari tahun fiskal; preset penangguhan per akun/produk; cek unik nomor faktur pajak.
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-031] [P2]** `clickerp_payroll, payroll_id, appraisals, helpdesk` — Default dan normalisasi SDM/tiket yang belum ada
  - **Status (Sprint 2):** SELESAI — penerima umpan balik 360 terisi bawahan langsung dan rekan satu atasan; bisa diubah sebelum dikirim.
  - **Bukti:** `clickerp_payroll_id/models/hr_version.py:21-25` (NPWP/NIK/BPJS tanpa normalisasi/unik); `clickerp_payroll/wizard/payslip_wizard.py:18` (struktur tanpa default); `clickerp_appraisals/models/appraisal.py:69-71` + `clickerp_appraisals/wizard/wizard.py:17,72` (template `limit=1` tanpa urutan; penerima 360 tanpa default); `clickerp_helpdesk/controllers/main.py:44-58` (tiket publik tanpa anti-duplikat); `clickerp_helpdesk/wizard/wizard.py:22-26` (gabung tiket tak memindahkan lampiran/pengikut/tag)
  - **Masalah:** Salah ketik identifier tidak tertangkap; pilihan template tak deterministik.
  - **Target Perbaikan:** Normalizer bersama (ZF-004) + unik; last-used pada wizard; anti-duplikat tiket (HP+subjek).
  - **Dependensi:** `ZF-004`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-035] [P2]** `clickerp_spreadsheet + clickerp_sign` — Spreadsheet: 3 mode AI tanpa fallback; Sign: tanda tangan tak dapat dipakai ulang dan estafet PDF belum penuh
  - **Status (Sprint 2):** SELESAI — tanda tangan bisa diingat di peramban penandatangan (pilihan sendiri, bisa dilupakan); spreadsheet tanpa AI memakai templat terdekat dan aturan rumus sederhana.
  - **Bukti:** `clickerp_spreadsheet/models/document.py:398-490` (8 template rule-based sudah ada untuk fallback; filter wizard sisip diketik sebagai teks Python); `clickerp_sign/static/src/public/sign_page.js:24-62`; `clickerp_sign/wizard/wizard.py:38-43` (hanya penandatangan pertama terisi), `_onchange_template_id` menimpa semua baris
  - **Masalah:** Ketik ulang filter/tanda tangan; kehilangan penandatangan saat ganti template.
  - **Target Perbaikan:** Fallback rule-based ke 8 template; simpan tanda tangan (opt-in); onchange hanya isi bila kosong.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-041] [P2]** `clickerp_plm, mrp_mps, mrp_shopfloor, mrp_planning` — Pengisian silang dan penimpaan jadwal yang belum cerdas
  - **Status (Sprint 2):** SELESAI — langkah kerja bisa disalin dari operasi lain tanpa menggandakan yang sudah ada.
  - **Bukti:** `clickerp_plm` (ECO manual: `product_tmpl_id`/`bom_id` tak saling terisi, tanpa pembatas ECO ganda pada BoM); `clickerp_mrp_mps` (parameter tak diambil dari reorder rule, tanpa tambah massal); `clickerp_mrp_shopfloor` (tak bisa salin langkah antar operasi); `clickerp_mrp_planning` `plan_auto_all` mungkin menimpa jadwal manual
  - **Masalah:** Ketik ulang BoM/produk, parameter MPS, langkah operasi.
  - **Target Perbaikan:** Onchange dua arah; parameter MPS dari reorder rule; 'Salin langkah dari operasi'; jangan timpa jadwal manual.
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[NEEDS-RUNTIME-CHECK]`

- [x] **[ZF-042] [P2]** `fondasi (seluruh repo)` — Tidak ada klasifikasi `ui_tier`/`required_on_stage` sama sekali
  - **Status (Sprint 3):** SELESAI untuk modul entri data utama — ditambah shift, tiket, dan aset; aset baru menuntut akun dan jurnal saat Konfirmasi dan menyebut yang kurang. Modul lain memakai mixin yang sama bila diperlukan.
  - **Bukti:** Pencarian `ui_tier`/`required_on_stage` di `addons/` kosong; progressive disclosure hanya notebook/`invisible` kondisional (mis. `clickerp_address/views/host_views.xml:8-26`)
  - **Masalah:** Tiap modul menyusun sendiri; tidak bisa diaudit/diatur seragam.
  - **Target Perbaikan:** `FieldPolicy` di SmartFill (metadata `ui_tier` + `required_on_stage` per field, penerapan ke `required`/`invisible` view); adopsi bertahap mulai modul transaksional.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-043] [P2]** `fondasi (seluruh repo)` — Tidak ada SmartPreset / memori nilai terakhir
  - **Status (Sprint 3):** SELESAI untuk modul entri data utama — ditambah preset shift dan tiket (per pelanggan). Aset tidak diberi preset karena Model Penyusutan sudah berperan sama.
  - **Bukti:** Pencarian `ir.default`/`last_used`/preset di `addons/` (python) kosong; tiga cara preset berbeda ditulis sendiri (asset model, planning/worksheet template, subscription plan)
  - **Masalah:** Akun, pajak, template, struktur diketik ulang tiap dokumen.
  - **Target Perbaikan:** `SmartPreset` (last-used per user/perusahaan + preset bernama) dipakai loan, asset, payslip wizard, planning, quality, dll.
  - **Dependensi:** `Butuh Smart Entry Engine`
  - **Status Bukti:** `[VERIFIED-CODE]`

- [x] **[ZF-044] [P3]** `clickerp_address, brand, barcode, roles` — Poles: parser alamat eksternal lewat `ai.service`, dependensi terbalik brand<->dedupe, PasteOrDrop daftar kode barcode, mixin sign pada partner
  - **Status (Sprint 3):** SELESAI — pengurai alamat AI lewat `clickerp.ai.service` (bawaan nonaktif), dependensi anti-duplikat ke `clickerp_brand` diganti `clickerp_guide`, tempel daftar kode pada hitung stok. Tanda tangan pada kontak diperiksa: hanya ada di menu Tindakan, tidak menambah isian formulir.
  - **Bukti:** `clickerp_address/models/service.py:475-483`; `clickerp_partner_dedupe` manifest `depends clickerp_brand`; `clickerp_barcode/static/src/xml/barcode_app.xml`; `clickerp_roles/models/adoption.py:74-77`
  - **Masalah:** Mikro-friksi dan pemeliharaan.
  - **Target Perbaikan:** Rute parser eksternal lewat `clickerp.ai.service`; pindahkan helper ke dedupe; verifikasi field mixin sign pada form kontak.
  - **Dependensi:** `Mandiri`
  - **Status Bukti:** `[NEEDS-RUNTIME-CHECK]`

# PR_TERAKHIR — Product Intelligence Fase 5, Studio Kreatif (`clickerp_pi_creative`) — standar ZERO-FRICTION DATA ENTRY

Detail modul: `docs/product-intelligence-creative.md`. **Belum di-commit.**

## Audit standar zero-friction
- **Field wajib saat Draft:** Creative Request **1** (`judul`; jenis, pemohon, perusahaan punya bawaan), Brief **0**, Katalog **1** (`judul`). Syarat lain baru pada tahap (Brief Siap: audiens+pesan; Mulai Produksi: brief siap+produk+syarat komersial; Kirim Review: ≥1 aset; Rilis katalog: berkas disetujui). Peta tahap & `ui_tier` (primary/secondary/advanced) di `models/ui_tiers.py`, dites.
- **Auto-filled & sumbernya:** brief dari produk (permintaan dibuat dengan produk): Audiens ← aplikasi/industri produk (lookup, sedang); Pesan Utama ← deskripsi penjualan (lookup, sedang/rendah bila banyak produk); Klaim ← spesifikasi **terverifikasi** (lookup, tinggi, ditandai terverifikasi); Aset Sumber ← aset disetujui produk (lookup, sedang). Dari teks tempelan: jenis materi, prioritas, tenggat, harga (rule), produk (lookup: kode/part/model tinggi, nama lengkap tinggi, sebagian kata rendah), judul (rule, sedang), pesan utama (rule, **rendah**). Semua tercatat di `pi.creative.autofill` {nilai, sumber rule|lookup|ai, keyakinan}; tampil di tab brief; keyakinan rendah disorot (kuning/merah + peringatan "N isian berkeyakinan rendah").
- **Jalur cepat yang berfungsi (+tes `tests/test_smartfill.py`, 9 tes):** (1) *Tempel Permintaan (WA/Email)* — wizard baca teks → tinjau/ubah → buat permintaan+brief; (2) tombol *Permintaan Kreatif* di produk (brief terisi dari dossier); (3) *Duplikat & Ubah* permintaan; (4) *Isi dari Produk* pada brief (hanya mengisi yang kosong).
- **Tanpa API AI:** 100% rule + lookup internal; tidak ada pemanggilan AI. Tidak menimpa input manual (nilai yang diubah di wizard tidak diklaim otomatis; "Isi dari Produk" hanya kolom kosong).
- **Fondasi bersama:** `clickerp_smartfill` belum ada di master; logika sederhana dibuat di `models/smartfill.py` dengan bentuk {value, source, confidence} yang sama agar mudah dipindah.
- **Celah UX belum selesai:** drop zone PDF/gambar & tempel baris Excel belum ada; permintaan dari Inquiry (carry-over pelanggan/lampiran) belum — modul Inquiry tidak boleh jadi dependensi, perlu pengait di `pi_inquiry`; quick-create master produk dari wizard belum ada (karenanya tidak melewati gatekeeper anti-duplikat karena tidak membuat master); pengurai tanggal hanya format dd/mm/yyyy dan "5 Januari [2027]"; belum ada pemilih preset; wizard belum menolak teks sangat panjang; tampilan wizard di layar ponsel belum dicoba.

---

## Status perbaikan Sprint 0 Zero-Friction (cabang `claude/zf-sprint0`)

- **Selesai:** ZF-001, ZF-007, ZF-029, ZF-036.
- **Sebagian:**
  - ZF-002: mode bawaan kini `require_reason`; payload Radar lead belum disamakan.
  - ZF-006: kedua eksekutor AI kini lewat gerbang; duplikasi kodenya belum disatukan.
  - ZF-012 / ZF-017: quick-create kontak/pemasok lewat gerbang; quick-create **produk** kandidat belum (lihat ZF-015).
  - ZF-026: hanya onchange model aset.
  - ZF-028: tidak menimpa lagi; jalur tanpa-AI belum ada.
  - ZF-039: harga manual tidak ditimpa; prefill/duplikat harga plan belum.
- **Belum:** ZF-038 (enroll kampanye tidak membuat kontak; dikerjakan terpisah).
- **Koreksi audit:** ZF-036 — wizard kampanye sebenarnya sudah menampilkan peringatan sebelum menimpa; kini ditambah centang wajib.
- **Temuan tambahan yang ikut tertutup:** digitalisasi faktur dalam mata uang yang tidak aktif dulu bisa **terposting** dalam mata uang bawaan (Rp1.000.000 menjadi $1.000.000); kini ditahan sebagai draf.
- **Perubahan perilaku:** mode duplikat bawaan `require_reason` juga berlaku pada impor; kontak baru yang mirip butuh alasan.
- **Belum diverifikasi di browser:** dialog yang terbuka setelah quick-create ditolak, centang di wizard kampanye, checkbox di form lead, onchange shift.

- **Celah UX belum selesai:** drop zone PDF/gambar belum ada (tempel baris Excel dari papan klip sudah dibaca, sel dipisah tab); permintaan dari Inquiry **sudah ada** lewat modul jembatan auto-install `clickerp_pi_creative_inquiry` (produk, pelanggan, kebutuhan+syarat, prioritas, tenggat, lampiran; 4 tes); quick-create master produk dari wizard belum ada (karenanya tidak melewati gatekeeper anti-duplikat karena tidak membuat master); pengurai tanggal mengenal dd/mm/yyyy, "5 Januari [2027]", besok/lusa/minggu depan; belum ada pemilih preset; teks tempelan dipotong 5.000 karakter; tampilan wizard di layar ponsel belum dicoba.

## Tambahan Fase 5 (lanjutan): PDF katalog, A/B+komentar pin, tugas lintas departemen, marketing/sign/AI
Rincian di `docs/product-intelligence-creative.md` §1d. `clickerp_pi_creative` kini bergantung pada `clickerp_marketing_automation`, `clickerp_sign`, `clickerp_ai`. **Belum:** PDF memakai tata letak tabel sederhana (tanpa gambar/templat desain); pembanding visual hanya untuk gambar; tanda tangan memakai templat Sign (bukan PDF katalog); wizard A/B dan kanvas pin hanya diuji di Chrome pane desktop; tampilan ponsel belum dicoba.

## Penutupan celah Product Intelligence (ZF-012, 015, 016, 017, 020, 021) — 2026-12-22
- **ZF-015/017:** gerbang produk ganda di `clickerp_pi_core` (nomor part, merek + model, kode internal; quick-create juga nama). Produk yang memang berbeda: isi "Alasan Bukan Produk Ganda". Proses sistem (sudo) tidak terkena; produk ganda yang sudah ada tidak dipindai.
- **ZF-016:** versi pertama diisi di form Penawaran, sekali simpan. Masa berlaku **tidak** diberi bawaan: belum ada preset dan lamanya keputusan bisnis.
- **ZF-012:** form kontak baru dari Inquiry/Penawaran Cepat terisi nama, email, telepon; pengaitan otomatis dicatat di Inquiry beserta alasannya.
- **ZF-020:** tombol "Siapkan Spesifikasi Inti" (atribut Ya/Tidak tidak disiapkan).
- **ZF-021:** pita keyakinan pada kecocokan, kandidat AI diambil dari yang paling mirip, sumber spesifikasi tanpa bawaan, "Salin Komponen Terakhir" pada analisis biaya. `ui_tier` tetap di ZF-042.
- Uji: regresi penuh di database kosong 1.082 tes, 0 gagal. Layar belum diperiksa di browser.

## Kinerja Kerja (`clickerp_performance`) — 2026-12-24, branch `feat/work-performance`

Digabung ke `master` dan dipasang di database `clickerp` pada 24 Desember 2026 (cadangan: `~/ClickERP-backups/clickerp-20261224-0650-sebelum-kinerja.dump`). Regresi setelah digabung dengan Kurs harian: 1.890 tes, hanya sembilan kegagalan lama di bawah.

**Terbangun:** SLA dengan jeda dan atribusi, nilai kinerja, kapasitas, peta hambatan, analisis persetujuan, penilaian, API, dan 11 halaman. `clickerp_approvals` mendapat mode berurutan dan delegasi; `clickerp_roles` mendapat pengait dan peran Direktur atau Pemilik. Rincian di `docs/work-performance.md`.

**Hasil uji (tanpa kunci AI)**
- Regresi 63 modul di salinan database tutorial: 1.876 tes, 11 tidak lulus. Dua milik pekerjaan ini (panduan dua model, nomor urut menu) sudah diperbaiki dan diulang: lulus.
- Sembilan sisanya **juga gagal dengan kode `master`** di database yang sama. Delapan lulus di database kosong; penyebabnya sandi admin dan data tutorial (masa PPN Desember, stok). Satu lagi, `TestDryRunAndComposer.test_invoice_templates_follow_due_date`, gagal di keduanya.
- Pemasangan dari database kosong: 63 modul terpasang.
- Peramban: seluruh 26 menu dibuka sebagai Direktur; alur atasan (telusur, klarifikasi, delegasi) dan staf (halaman orang lain ditolak); tema gelap dan lebar 390 piksel.

**Belum selesai atau belum diuji**
- Metrik percakapan OmniCRM: alamat `GET /api/v1/metrics/agent-performance` belum ada di OmniCRM. Penghubungnya hanya diuji dengan jawaban tiruan.
- Target SLA, bobot, dan ambang bawaan adalah titik awal; perlu ditinjau pemilik.
- Dokumen yang selesai sebelum pemasangan tidak diukur.
- Belum ada ekspor PDF, uji data besar, dan uji di ponsel sungguhan. Alur kunci periode, putusan koreksi, dan penilaian diuji di server, belum diklik sampai tuntas di peramban.
- Tutorial belum memuat Kinerja Kerja.

**Temuan di luar pekerjaan ini**
- `test_invoice_templates_follow_due_date` memakai tanggal UTC, sehingga tampaknya gagal antara pukul 00.00 dan 07.00 WIB.
