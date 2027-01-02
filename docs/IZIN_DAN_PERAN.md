# Izin dan Peran ClickERP

Dibuat pada gelombang 1 perbaikan audit (temuan I-03, C-02). Modul: `clickerp_roles`.

## Konvensi grup

1. Setiap aplikasi ClickERP yang punya tingkat izin memakai dua grup: `group_<app>_user` dan `group_<app>_manager` (manajer mengimplikasikan pengguna).
2. Aplikasi yang dapat dipakai semua karyawan (Dokumen, Knowledge, Persetujuan—mengajukan) bertumpu pada `base.group_user`; grup khusus hanya untuk pengelolaan (`group_documents_manager`, `group_approval_user` = petugas yang boleh menyetujui semua).
   Salinan lampiran di Dokumen mengikuti hak baca data asalnya, apa pun izin foldernya; hanya orang di daftar **Izin** dan Administrator Dokumen yang dikecualikan. Mengunggah berkas tidak memberi hak membaca salinannya. Hak mengedit isi folder bukan hak mengubah aksesnya: pemilik, izin, pembatas peran, dan tautan berbagi hanya diubah oleh pemilik, editor di daftar **Izin**, atau Administrator Dokumen. Bawaan pembatas perannya: SDM untuk petugas Karyawan (`hr.group_hr_user`); Keuangan untuk Akuntansi (`account.group_account_invoice`, `account.group_account_readonly`), yaitu Akuntan, Manajer Keuangan, dan Direktur; Legal untuk Direktur atau Pemilik.
3. Akses data multi-perusahaan **wajib** punya aturan global `company_id in company_ids` untuk setiap model ber-`company_id` (diuji otomatis oleh `clickerp_roles`). Baris tanpa `company_id` dibatasi lewat induknya, misalnya `[('policy_id.company_id', 'in', company_ids)]`; bila induknya boleh tanpa perusahaan, barisnya juga.
4. Jangan menambahkan pengguna ke banyak grup satu per satu; berikan **peran**.

## Paket peran (Pengaturan ▸ Pengguna ▸ kelompok "Peran ClickERP")

**Penyetuju Diskon** tampil di kelompok yang sama, tetapi bukan bagian dari paket mana pun. Pemegangnya memutuskan semua diskon dan harga di bawah batas, berapa pun besarnya, dan dapat melihat biaya serta laba. Peran ini selalu diberikan per orang; Manajer Penjualan dan Administrator pun tidak mendapatkannya otomatis. Pengajuan pemegangnya sendiri diputuskan atasan terdekatnya yang juga memegang peran ini. Bila tidak ada, ia memutuskan sendiri dan riwayatnya ditandai **Disetujui Sendiri**.

| Peran | Mengaktifkan |
|---|---|
| **Staf Penjualan & Pemasaran** | Penjualan (melihat semua dokumen, mengubah miliknya sendiri), pembuatan kontak, Otomasi Pemasaran, Email Massal, Sign, Janji Temu, Langganan (pengguna: **Tagih Sekarang**) |
| **Manajer Penjualan** | Staf Penjualan + manajer Penjualan, serta melihat harga beli dan margin. Laporan Penjualan seluruh perusahaan, target, dan ekspornya. Tidak otomatis menjadi Penyetuju Diskon |
| **Admin Penjualan** | Staf Penjualan + mengubah dokumen semua sales. Tanpa harga beli, margin, dan laporan seluruh perusahaan |
| **Staf Pembelian** | Pembelian (pengguna), PI Purchasing, tagihan pemasok, pembuatan kontak. Tanpa Inventori dan Barcode: tidak bisa memvalidasi barang datang |
| **Staf Gudang** | Inventori (pengguna) dan Barcode. Tanpa harga beli, nilai stok, dan tagihan pemasok |
| **Manajer Pembelian & Gudang** | Staf Pembelian + Staf Gudang + manajer Pembelian, Inventori, dan Barcode |
| **Akuntan** | Akuntansi penuh (laporan, bank, aset, anggaran, ...), ekspor data, Sign, pembuatan kontak, dan menarik order pembelian ke tagihan lewat **Isi Otomatis** (membaca order; tidak bisa membuat atau menghapusnya). Mencari pemilik uang masuk yang belum dikenal, serta mengundang pelanggan ke portal dan memeriksa pengajuan pengembalian dananya sampai meminta persetujuan |
| **Manajer Keuangan** | Akuntan + manajer Akuntansi (bagan akun, jurnal, tutup buku), Pajak Indonesia, dan pengaturan Uang Masuk & Pengembalian, termasuk penyetuju pengembalian dana. Mengatur laci kas dan memutuskan selisih hitungannya |
| **Supervisor Produksi** | Manufaktur, Inventori, Mutu (petugas), Planning (pengguna). Memindahkan bahan di dalam gudang, tanpa memvalidasi barang datang dan keluar |
| **Manajer Produksi** | Supervisor + manajer Manufaktur, Inventori, Mutu |
| **Staf SDM** | Karyawan (officer), Cuti (officer), Payroll (petugas, termasuk memulai Pay Run), Appraisal (petugas), Planning, Sign. Tanpa Perekrutan dan Absensi |
| **Manajer SDM** | Staf SDM + manajer Karyawan, Cuti, Payroll, Appraisal, Planning, **Perekrutan, Absensi**. Mengelola aturan Insights bidang SDM |
| **Agen Layanan Pelanggan** | Helpdesk (agen), Proyek/Layanan Lapangan (pengguna), Planning, Janji Temu, pembuatan kontak, **CS Ringkasan Terbatas** |
| **Manajer Layanan** | Agen + manajer Helpdesk, Proyek, Planning, Janji Temu. Proyek tertutup hanya yang ia ikuti sebagai anggota tim |
| **Direktur atau Pemilik** | Membaca seluruh bisnis tanpa bisa mengubahnya: penjualan, pembelian, stok, produksi, tiket, laporan keuangan, harga beli dan laba, serta slip gaji semua orang. Data pribadi karyawan tetap di SDM. Juga memutuskan kebijakan SLA, profil KPI, dan koreksi kinerja; mengelola semua aturan Insights; memverifikasi data teknis produk; melihat, mengekspor, dan mengunci Laporan Penjualan; serta meminta tanda tangan lewat Sign |
| **Auditor (hanya baca)** | Membaca dan mengekspor pembukuan: jurnal, faktur, pembayaran, laporan keuangan, aset, pinjaman, pajak, dan dokumen yang dibagikan. Tidak bisa menulis apa pun, dan tidak melihat penjualan, stok, percakapan, atau data karyawan. Gaji tampil sebagai satu angka. Punya **Akses Berakhir** (bawaan 90 hari), tidak digabung dengan peran lain, dan tidak bisa menjadi penyetuju |
| **Administrator ClickERP** | Seluruh peran di atas + manajer Penjualan, Langganan, Pembelian, Akuntansi, Pemasaran, Persetujuan, Dokumen, Sign, Survei, **Penyetuju Harga** (versi penawaran komersial), dan **menu Pengaturan penuh** (`base.group_system`). Pengguna `admin` otomatis memilikinya. |

Semua peran di atas, kecuali Auditor, sudah termasuk **mengajukan cuti dan mencatat absensi milik sendiri** (`group_employee_self`). Akun yang diimpor cukup diberi peran.

### Memilih peran

Peran dipilih lewat kartu di Pengaturan ▸ Pengguna ▸ **Hak Akses**. Tiap kartu menyebut yang boleh dan yang tidak, dan satu orang boleh memegang beberapa peran; haknya digabung. Mengubah hak lain di halaman yang sama tidak melepas peran yang sudah dipilih. Isi kartunya ada di `clickerp_roles/data/role_cards.xml`; ubah bersama batasnya.

Peran lama **Staf Pembelian & Gudang** dipecah dua. Saat pembaruan, pemegangnya otomatis mendapat Staf Pembelian dan Staf Gudang supaya pekerjaannya tidak terputus. Lepaskan yang tidak perlu dari kartu perannya; selama keduanya dipegang, harga beli tetap terlihat.

### Batas ubah dokumen penjualan

- **Staf Penjualan** membaca semua penawaran, pesanan, dan prospek, tetapi hanya mengubah miliknya dan yang belum ada pemegangnya. Pada dokumen rekan ia masih bisa berkomentar dan menyalin; salinannya menjadi miliknya. Ia boleh menyerahkan prospeknya ke rekan. Layar menampilkan siapa pemegangnya.
- **Admin Penjualan** dan **Manajer Penjualan** mengubah dokumen semua sales. Pemegang Penagihan juga tetap bisa, karena pembuatan faktur memperbarui pesanannya.
- **Gudang dan Produksi** hanya membaca pesanan. Merangkap peran Gudang tidak melonggarkan batas Staf Penjualan.

Batasnya berupa aturan tanpa grup di `clickerp_roles/security/ir.access.csv` (`limit_…`), jadi berlaku di atas izin dari modul mana pun. Pengguna yang diberi hak Penjualan langsung, tanpa peran, mengikuti hak bawaannya.

### Validasi barang masuk dan keluar

Hanya **Staf Gudang**, **Manajer Pembelian & Gudang**, **Manajer Produksi**, dan **Administrator ClickERP** yang memvalidasi penerimaan dan pengiriman. Pengguna tanpa peran yang diberi hak Inventaris langsung juga tetap bisa.

- **Supervisor Produksi** tetap memindahkan barang di dalam gudang dan menyelesaikan perintah produksi. Yang merangkap gudang diberi peran Staf Gudang juga.
- **Penjualan, Pembelian, dan Akuntansi** ditolak server, juga lewat Asisten AI dan aplikasi luar. Hak tulisnya atas transfer tetap ada, karena dipakai saat pesanan diubah atau dibatalkan.

Aturannya ada di `clickerp_roles/models/role_template.py` (`_clickerp_may_validate`). Tombol Validasi dan panduan di layar membaca field `can_validate_goods`.

### Rekomendasi menurut peran

Hak membaca dokumen belum berarti menerima ringkasan seluruh perusahaan di Insights. Penerimanya diatur di `clickerp_roles/models/insight_audience.py`:

| Ringkasan | Diterima |
|---|---|
| Invoice lewat jatuh tempo, risiko telat bayar | Penagihan dan Akuntansi, Manajer Penjualan, Direktur atau Pemilik |
| Tagihan vendor jatuh tempo | Penagihan dan Akuntansi, Direktur atau Pemilik |
| Pengembalian dana lewat tenggat atau berbeda dengan mutasi bank | Akuntansi, Direktur atau Pemilik |
| Prakiraan saldo kas (juga lewat Asisten AI) | Akuntansi, Direktur atau Pemilik |
| Penawaran dan prospek yang terdiam | Manajer dan Admin Penjualan, Direktur atau Pemilik. Staf Penjualan hanya menerima miliknya sendiri |
| Order pembelian menunggu persetujuan | Pembelian, Penagihan dan Akuntansi, Direktur atau Pemilik |
| Kutipan pemasok dan discovery | Pembelian, Admin Produk, Direktur atau Pemilik |

Ringkasan lama milik yang bukan penerimanya ditutup dan dikosongkan saat pembaruan. Rekomendasi per dokumen tidak berubah: tetap dikirim ke penanggung jawabnya.

**Risiko Administrator ClickERP.** Sejak Desember 2026 peran ini adalah administrator sistem: dapat mengubah hak siapa pun (termasuk dirinya), memasang atau mencopot modul, membaca kunci layanan dan server email, serta mengubah data teknis. Berikan hanya kepada orang yang memang mengelola sistem, bukan sebagai jalan pintas "bisa semua". Manajer bisnis cukup memakai gabungan peran manajer.

**Pusat Panduan.** Grup **Pusat Panduan: Lihat Peluang Penyederhanaan** membuka tab PR Otomasi & Friction, bagian Peluang Penyederhanaan di tiap kasus, dan usulan dari pengguna. Grup ini ikut di paket Manajer Penjualan, Manajer Pembelian & Gudang, Manajer Keuangan, Manajer Produksi, Manajer SDM, Manajer Layanan, Direktur atau Pemilik, dan Administrator ClickERP. Peran lain ditolak oleh server, bukan sekadar disembunyikan.

**Atasan dan pengeluaran bawahan.** Siapa pun yang menjadi Manajer, Approver Pengeluaran, atau Manajer Departemen seorang karyawan otomatis memegang hak **Pengeluaran ▸ Approver Tim** lewat grup `clickerp_roles.group_expense_supervisor`, dan kehilangannya saat tidak lagi menjadi atasan. Jangan mengisi grup itu manual; hak yang diberikan langsung lewat Pengeluaran tidak ikut dicabut. Atasan tidak bisa menyetujui pengeluarannya sendiri atau milik tim lain. Hak bawaan ini juga membuka baca jurnal yang berasal dari pengeluaran.

**Proyek tertutup** (visibilitas "Hanya anggota tim", dengan atau tanpa pengguna portal) hanya terlihat oleh orang di kolom **Anggota Tim**. Sejak Desember 2026 ini berlaku juga bagi pemegang Proyek / Administrator, termasuk lewat peran Manajer Layanan. Yang tetap melihat semuanya hanya pemegang izin **Proyek: lihat semua proyek tertutup** (`clickerp_project.group_project_see_all`), yang datang dari Administrator ClickERP. Pembatasnya aturan tanpa grup di `clickerp_project/security/ir.access.csv`, jadi berlaku di atas izin dari modul mana pun, dan mencakup proyek, tugas, tonggak, kabar proyek, serta dua laporannya. Akun analitik proyek tidak ikut dibatasi: nama dan biayanya mengikuti hak Akuntansi dan Proyek.

**Harga beli dan margin** dikunci pada field, sehingga berlaku di layar, RPC, filter, pengelompokan, ekspor, dan spreadsheet (`clickerp_roles/models/cost_privacy.py`):

| Data | Yang boleh membaca |
|---|---|
| Biaya Satuan dan margin di penawaran, templat penawaran, dan analisis penjualan | hanya **PI — Boleh Melihat Harga Beli & Margin** (Pembelian, Akuntan, Manajer Penjualan, Direktur atau Pemilik, Admin Produk, penyetuju harga) |
| Modal produk, harga beli pemasok, harga dan total order pembelian, nilai stok, margin di analisis faktur | grup di atas + petugas Pembelian, manajer Inventori, petugas Manufaktur, Penagihan/Akuntansi, dan pengelola produk. Pemasok di portal melihat harga ordernya sendiri |

Staf Penjualan, Staf Gudang, Agen Layanan, SDM, dan karyawan biasa tidak termasuk keduanya. Gudang tetap bisa menerima, mengirim, meretur, dan menghitung barang; nilainya dihitung server dari harga aslinya. Perhitungan batas harga, Ajukan Diskon, pemilihan pemasok, dan tarif tetap pengeluaran tetap memakai angka aslinya di server. Kode baru yang membaca field ini atas nama pengguna harus memakai `sudo()` dan tidak mengirim angkanya ke layar.

**Permintaan berhenti dihubungi** lewat WhatsApp boleh dicatat semua pengguna internal yang bisa membuka kontaknya, satu nomor sekali klik, dan nama pencatatnya tersimpan. Mencabut atau menaikkannya menjadi "Jangan Hubungi Sama Sekali" tetap hanya pengelola WhatsApp.

**Tagih Sekarang** (Langganan) membuat **dan memposting** faktur siklus berikutnya dari isi kontrak, sama seperti penagihan otomatis. Periode yang belum dimulai selalu ditanyakan dulu. Penjualan boleh melakukannya tanpa hak membuat faktur bebas. Buka Kembali, Tandai Pembayaran Gagal, dan Konfigurasi Plan hanya untuk Pengelola Langganan (Administrator ClickERP).

**Pencarian data perusahaan di layanan luar** mati secara bawaan. Bila dinyalakan di Pengaturan ▸ Pengaturan Umum ▸ *Cari Data Perusahaan di Layanan Luar*, nama dan nomor pajak yang diketik di kontak dikirim ke layanan di luar ClickERP.

**Laporan mingguan ke penerbit perangkat lunak inti** mati total dan tidak punya saklar (`clickerp_brand`). Bawaan inti mengirim nama, email, dan telepon perusahaan, jumlah pengguna, daftar aplikasi, alamat web, serta kode database ke layanan di luar ClickERP. ClickERP tidak punya kontrak dengan penerimanya dan tidak memakai balasannya. Pagarnya menutup metode pengirim, jadi menyalakan lagi cron `Publisher: Update Notification` tetap tidak mengirim apa pun (diuji di `tests/test_publisher_report.py`). Instalasi lama tertutup begitu kode baru dimuat; cronnya ikut mati setelah `-u clickerp_brand`.

Product Intelligence menambah grup **PI — …** (Penjualan, Purchasing, Verifikator Teknis, Finance, Penyetuju Harga, Penyetuju Pengecualian, Admin Produk, Admin Tata Kelola, Kreatif, Konten). Paket peran menambahkan: Staf Penjualan → PI Penjualan; Staf Pembelian → PI Purchasing; Akuntan → PI Finance; Administrator ClickERP → PI Admin Produk & Tata Kelola. **Membuat produk lewat jalur biasa** (langsung aktif) adalah izin tersendiri, grup **PI — Boleh Membuat Produk Jalur Biasa**: bawaannya hanya dimiliki Admin Produk (penyetuju kandidat), dan dapat diberikan ke peran atau pengguna mana pun lewat pengaturan hak akses. Pengguna tanpa izin ditolak dengan pesan yang menyebut siapa yang bisa dimintai, dan diarahkan ke menu Kandidat Produk (tidak dibatasi). **Penyetuju Harga** ada di Administrator ClickERP; **Penyetuju Pengecualian dan Verifikator Teknis tidak otomatis** — berikan ke orang yang ditunjuk.

**Sourcing PI** (`clickerp_pi_sourcing`) memakai grup yang sama: Purchasing mengelola profil pemasok, kutipan, analisis biaya, discovery, dan verifikasi pemasok; Finance menyetujui biaya, memutuskan evaluasi komersial, dan mengatur Pengaturan Sourcing; **Manajer** Purchasing (grup Purchase) menyetujui pemasok; Verifikator Teknis memutuskan verifikasi teknis kandidat. Penjualan **tidak** membaca profil pemasok, kutipan, analisis biaya, kandidat perbandingan, atau verifikasi pemasok/komersial (hanya status Discovery). Pemisahan tugas: pemohon ≠ penyetuju, dan penyetuju biaya ≠ penyetuju harga jual versi yang sama.

**Dossier PI** (`clickerp_pi_dossier`) memakai grup yang sama: Purchasing, Verifikator Teknis, dan Admin Produk menyunting spesifikasi, relasi, aplikasi, dan FAQ; hanya **Verifikator Teknis** yang memverifikasi spesifikasi; Penjualan membaca semuanya dan boleh menambah aplikasi/FAQ tetapi **tidak** menyunting spesifikasi atau relasi. **Product 360°** hanya untuk pemegang peran PI; tab Pemasok & Biaya (harga beli, kutipan) dan kolom margin hanya dikirim server kepada grup biaya, tidak sekadar disembunyikan di layar.

**Katalog instrumen** (`clickerp_pi_measure`, `clickerp_pi_capability`): Purchasing, Verifikator Teknis, dan Admin Produk mengisi kemampuan produk; semua peran PI membaca dan mencarinya. Yang memverifikasi adalah Verifikator Teknis, Admin Produk, atau Direktur/Pemilik, dan **tidak ada yang memverifikasi ketikannya sendiri** kecuali pemegang grup **PI — Boleh Memverifikasi Data Sendiri** (bawaan: Admin Produk dan Direktur atau Pemilik), dengan alasan yang tercatat. **Kategori produk baru** hanya dibuat Admin Produk; peran lain mengusulkannya. **Merek baru** boleh ditulis semua peran PI dan langsung terpakai sebagai usulan; hanya Admin Produk yang mengesahkan, menolak, mengubah, dan menggabungkannya. Master pengukuran dan tabel kekerasan juga hanya diubah Admin Produk.

**Isian Cepat** (`clickerp_smartfill`): semua pengguna internal memakai zona tempel/seret dan membuat **preset pribadi** (hanya terlihat pemiliknya). Grup **Isian Cepat — Pengelola Preset** (lewat Administrator ClickERP; ada juga di `base.group_system`) membagikan preset ke semua pengguna. Preset hanya dapat mengisi field yang dideklarasikan model (`_zf_preset_fields`); tidak ada jalur menulis status, harga, atau persetujuan. AI tidak memanggil `smartfill_apply`.
**Pencocokan Tagihan Vendor** (`clickerp_purchase_match`) tidak menambah grup. Status dan alasannya terlihat oleh siapa pun yang boleh membuka tagihannya. Penyetuju pengecualian diisi di kategori persetujuan **Pengecualian Pencocokan Tagihan** (bawaannya kosong), dan **pengaju tidak bisa menyetujui pengajuannya sendiri**, juga lewat setujui paksa.
**Mutu** (`clickerp_quality`): siapa pun yang boleh memvalidasi transfer atau order produksi dapat memasukkan barang gagal ke karantina. Hanya **Manajer Mutu** yang dapat melepasnya, mengirimnya ke pelanggan walau gagal, atau membuat pemeriksaan wajib menjadi tidak wajib.
**Kurs Otomatis** (`clickerp_currency_rate`) tidak menambah grup. Manajer Akuntansi mengubah pengaturan, mengambil kurs, dan menerima kurs yang ditahan; staf penagihan hanya melihat.
**Baca Struk Pengeluaran** (`clickerp_expense_ai`) tidak menambah grup. Karyawan hanya bisa membaca struk pada pengeluaran yang boleh ia ubah, selama masih Draf. Pemakaian AI-nya dicatat dan dibatasi atas nama karyawan itu. Pembaca struk tidak pernah mengajukan atau menyetujui.
**Mesin Harga PI** (`clickerp_pi_pricing`) menambah peran **Penyetuju Diskon** (`group_discount_approver`), satu-satunya yang memutuskan harga di bawah batas pada Inquiry dan diskon pada penawaran. Lihat catatan di atas tabel paket peran. **Penyetuju Harga** hanya untuk versi penawaran komersial dan tidak memuat peran ini. Penjualan melihat tiga jangkar harga dan batas, **tidak** melihat biaya, margin, atau laba. Profil, aturan, lembar biaya, dan log hanya untuk grup biaya.
**Kurir dan Ekspedisi** (`clickerp_order_confirm`) ditambah dan diubah oleh Manajer Penjualan, Manajer Pembelian, dan Administrator. Yang lain hanya memilih.

**Kendali Penjualan** (`clickerp_sale_control`) menambah grup **Penyetuju Termin, DP, dan Minimum Pesanan**. Anggotanya dipilih Administrator di Penjualan ▸ Konfigurasi ▸ Kendali Penjualan; tidak ada peran yang memilikinya secara bawaan. Setelah ada penyetuju, hanya mereka yang dapat mengubah termin dan DP standar pelanggan, sehingga Akuntan dan Penjualan hanya melihatnya. Pengajuan seorang penyetuju diputuskan atasannya yang juga penyetuju; tanpa atasan seperti itu ia memutuskan sendiri, dan riwayatnya ditandai. Piutang pelanggan pada pengajuan hanya terlihat oleh penyetuju, dan biaya atau margin tidak ditampilkan. Sales hanya melihat versi dan pengajuan dari penawarannya sendiri, kecuali ia berhak melihat semua penawaran.
**Anti-Duplikat Produk** (`clickerp_product_dedupe`) menambah grup **Manajer Duplikat Produk**, otomatis untuk Administrator. Pemegangnya menggabungkan produk dan kategori, termasuk memindahkan sisa stoknya.
**Studio Kreatif PI** (`clickerp_pi_creative`) menambah grup **PI — Manajer Kreatif (Markom)** (implisit memuat PI — Kreatif). Paket peran: Staf Penjualan & Pemasaran → PI Kreatif (membuat permintaan, brief, dan aset; menyusun katalog; mengajukan review); Administrator ClickERP → Manajer Kreatif. Manajer Kreatif menyetujui hasil kreatif, merilis katalog, memensiunkan aset, dan memutuskan eskalasi putaran revisi; **pembuat/pelaksana dan pemohon review tidak dapat menyetujui hasilnya sendiri** dan persetujuan paksa tidak berlaku. Peran PI Penjualan murni (tanpa PI Kreatif) hanya boleh membuat permintaan kreatif dan brief, serta melihat **aset yang disetujui** di Product 360°; tidak boleh mengubah aset kreatif. Verifikasi klaim pada brief hanya oleh Verifikator Teknis. Peran tanpa grup PI tidak membaca model Studio Kreatif.

**WhatsApp** (`clickerp_wa_hub`) menambah grup **Pengelola WhatsApp**, **WhatsApp: Hapus Log Pesan** (keduanya lewat Administrator ClickERP), dan **CS Ringkasan Terbatas** (lewat Agen Layanan Pelanggan). Hak mengirim tidak datang dari grup, melainkan dari Izin Nomor: dokumen ∩ nomor ∩ cakupan nomor. CS yang merangkap Penjualan tetap memegang hak Penjualan penuh. Manajer Penjualan boleh memberi delegasi nomor.

**Perlindungan Pelanggan** (`clickerp_customer_protection`) menambah grup **Penyetuju Pergantian PJ Pelanggan**. Manajer Penjualan otomatis termasuk; orang lain ditunjuk Administrator di Kendali Penjualan. Sales mengajukan dan melihat pengajuannya sendiri.

**Proyek Pasar** (`clickerp_market_project`) memakai grup Penjualan yang sudah ada. Sales mengerjakan proyek yang ia temukan, pegang, atau ikuti sebagai anggota. Sales lain hanya melihat nama, tahap, dan pemegangnya. Manajer Penjualan melihat semuanya, dan memeriksa proyek yang bukan miliknya.

**Performa dan Beban Sales** (`clickerp_sales_allocation`) mengikuti hak Laporan Penjualan: sales melihat miliknya, ketua tim dan atasan melihat orang yang dipimpinnya, dan hak Seluruh Perusahaan melihat semuanya. Aturan dan kapasitas diatur Manajer Penjualan, bukan untuk dirinya sendiri. Usulan, perbandingan, dan simulasi pembagian prospek hanya terlihat oleh Manajer Penjualan. Dalam mode Dibantu, ketua tim juga melihat usulan untuk anggotanya di Inquiry dan bisa menyerahkannya.

**Kontribusi Penjualan** (`clickerp_sales_attribution`) menambah grup **Penyetuju Kontribusi Penjualan**. Manajer Penjualan dan pengelola gaji otomatis termasuk. Yang ikut dalam pesanannya tidak bisa memutuskan. Sales hanya melihat pesanan yang ikut ia kerjakan, dan aturannya diubah Manajer Penjualan.

**Profil Kontak** (`clickerp_contact_profile`) tidak menambah grup. Hubungan, peran, industri tambahan, dan tautan mengikuti hak atas kontaknya: yang boleh mengubah salah satu dari dua kontak boleh mengubah hubungannya, dan hubungan dengan kontak milik perusahaan lain tidak terlihat. Jenis hubungan, daftar peran, dan Penerima Dokumen diatur Manajer Penjualan. Pihak Proyek Pasar di tab Profil hanya tampil bagi Penjualan, menurut hak pembacanya atas proyek itu. AI tidak boleh menulis di semua model modul ini.

**Garansi** (`clickerp_warranty`):

- **Biaya Garansi** dan ongkos klaimnya: dibaca pemegang hak harga pokok (Manajer Penjualan, Direktur, Staf Pembelian, Penyetuju Harga, dan Penyetuju Diskon). Yang mencatat dan mengubah ongkosnya hanya Manajer Penjualan, Staf Pembelian, dan Manajer Layanan yang juga memegang hak itu; Direktur hanya membaca. Ongkos tidak bisa dihapus, dan perubahannya tercatat. Manajer Layanan dan Gudang tidak melihat biaya, kecuali diberi haknya.
- Menu **Pembelian ▸ Pelaporan** kini terbuka bagi pemegang hak harga pokok, tetapi yang tampil hanya Biaya Garansi. Laporan pembelian lainnya tetap untuk manajer.
- **Ketentuan garansi khusus:** diubah Manajer Layanan dan Manajer Penjualan.
- **Alasan Penolakan Garansi:** dibaca semua karyawan, diubah Manajer Layanan. Yang tidak dipakai dinonaktifkan, bukan dihapus.
- **Akun portal** hanya membaca isian tiket yang memang untuk pelanggan: nomor, subjek, deskripsi, tahap, dan penilaiannya. Isian lain ditolak server dari pintu mana pun.

**Jaminan Tender** (`clickerp_tender_bond`) dan **Titip Jual** (`clickerp_consignment`):

| Siapa | Jaminan Tender | Titipan pemasok | Titipan ke pelanggan |
|---|---|---|---|
| Sales | Membuat dan mengubah yang menjadi tanggung jawabnya | Tidak melihat | Membuat dan mengubah miliknya |
| Manajer Penjualan | Semua, termasuk aturan dan jenisnya. Tidak melihat pilihan akun | Tidak melihat | Semua |
| Keuangan | Semua, termasuk jurnalnya | Melihat | Tidak melihat |
| Manajer Keuangan | Semua, termasuk akun dan aturannya | Melihat | Tidak melihat |
| Pembelian | Tidak melihat | Mengelola, menagihkan, dan membatalkan | Tidak melihat |
| Gudang | Tidak melihat | Menerima barangnya, tanpa harga | Melihat dan memvalidasi transfernya, tanpa harga dan komisi |
| Peran yang hanya membaca pembukuan | Melihat | Melihat | Tidak melihat |
| Auditor | Tidak melihat catatannya. Jurnalnya tetap terbaca | Tidak melihat catatannya. Tagihannya tetap terbaca | Tidak melihat |

Titip jual dinyalakan oleh Administrator.

**Riwayat PJ** (`clickerp_ownership`) tidak menambah grup. Koreksi pencatat pertama dan sumber lead hanya untuk **Manajer Penjualan**, dengan alasan wajib.

**Kinerja Kerja** (`clickerp_performance`): setiap karyawan hanya melihat datanya sendiri. Atasan otomatis melihat bawahan langsung dan tidak langsung serta mengatur kapasitas timnya, dan kehilangan hak itu saat tidak lagi menjadi atasan; jangan mengisi grupnya manual. Staf SDM mengelola kapasitas dan kalender. Manajer SDM melihat seluruh perusahaan, menyetujui target, memutuskan koreksi, dan mengelola penilaian. Kebijakan dan penguncian periode ada pada Direktur atau Pemilik dan Administrator ClickERP. **Tidak ada yang bisa memutuskan koreksi untuk dirinya sendiri.** Tabel izinnya ada di [work-performance.md](work-performance.md#9-izin).

**Pemeriksa Rekening** dan **Pelaksana Bayar** (`clickerp_money_control`) ditunjuk per orang, bukan lewat paket peran. Yang pertama menerima bukti rekening tujuan di pengajuan pengembalian dana; yang kedua mentransfer dan mencatat buktinya. Orang yang mengajukan, membuatkan, atau memeriksa rekening sebuah pengajuan tidak bisa menyetujuinya, dan penyetujunya tidak bisa membayarnya, termasuk administrator. **Ringkasan** Uang Masuk & Pengembalian terbuka untuk Akuntan, Manajer Keuangan, dan Direktur atau Pemilik; bagian polanya hanya untuk dua yang terakhir.

**Sewa Alat** (`clickerp_rental`) tidak menambah grup. Sales menambah sewa dan memutuskan hari tambahan di pesanannya sendiri, Gudang menyerahkan dan menerima alat tanpa melihat harga, dan Keuangan mencatat serta mengembalikan deposit. Manajer Penjualan mengisi tarif dan Aturan Sewa, tetapi tidak bisa mengubah isi lain di Peralatan.

**SDM Terpadu dan modul turunannya** (`clickerp_hcm`, `clickerp_hcm_time`, `clickerp_hcm_payroll`, `clickerp_hcm_severance`, `clickerp_hcm_commission`, `clickerp_hcm_growth`, `clickerp_hcm_recruit`, `clickerp_hcm_insight`) tidak menambah kelompok peran baru. Haknya mengikuti peran yang ada dan bisa digeser di **Karyawan ▸ Konfigurasi ▸ Kebijakan SDM**:

| Kemampuan | Bawaannya dipegang |
|---|---|
| Melihat data sendiri | Setiap karyawan, lewat Kepegawaian Saya |
| Memutuskan cuti, lembur, dan koreksi absen tim | Atasan langsung, atau penggantinya selama ia cuti. Tidak pernah untuk diri sendiri |
| Mengurus data karyawan, dokumen, dan barang kantor | Staf SDM dan Manajer SDM |
| Membuka data pribadi lengkap | Staf SDM dan Manajer SDM; setiap pembukaan tercatat |
| Menyetujui perubahan rekening | Manajer SDM atau Manajer Keuangan, selama bukan pengajunya |
| Menyiapkan gaji dan komisi | Staf SDM dan Manajer SDM |
| Menyetujui gaji, kasbon, dan komisi | Manajer Keuangan atau Manajer SDM, selama bukan penyiapnya. Komisi juga tidak boleh disetujui penerimanya |
| Menghitung pesangon dan hak akhir | Manajer SDM |
| Menyetujui pesangon dan hak akhir | Atasan pengajunya, atau penyetuju di kategori **Hak Akhir Karyawan**. Yang tidak punya atasan memutuskan sendiri, dan itu dicatat |
| Memeriksa tarif pajak dan BPJS | Manajer Keuangan atau Manajer SDM, selama bukan yang mengubahnya |
| Memastikan dasar komisi yang masih perkiraan | Manajer Keuangan |
| Mengubah Kebijakan SDM dan membaca Jejak Akses | Manajer SDM |
| Melihat beban kerja, keahlian, dan pelatihan | Staf SDM dan Manajer SDM; atasan untuk timnya |
| Mengajukan tambahan orang | Atasan dan bagian SDM |
| Menyetujui tambahan orang dan simulasi tim | Manajer SDM, selama bukan pengajunya |
| Menyesuaikan nilai penilaian | Manajer SDM, tidak pernah untuk diri sendiri |
| Mengisi lembar wawancara | Pewawancara yang ditunjuk; hanya lembarnya sendiri |
| Menerima pelamar sebagai karyawan | Pemegang peran Perekrutan yang juga mengurus data karyawan |
| Membuka dan menutup survei | Manajer SDM. Hasilnya juga dibaca Staf SDM |
| Membaca komentar survei | Manajer SDM. Jawaban mentahnya tidak bisa dibuka siapa pun lewat aplikasi |

Asisten AI, Sambungan Aplikasi AI, dan WhatsApp tidak bisa membaca data modul ini.

**Laporan Penjualan** (`clickerp_sales_marketing_report`): setiap sales hanya melihat hasilnya sendiri. Ketua tim penjualan melihat timnya dan atasan melihat bawahannya, otomatis. Seluruh perusahaan, target, dan ekspor ada pada Manajer Penjualan; penguncian periode ada pada Direktur atau Pemilik dan Administrator ClickERP. Laba kotor mengikuti hak lihat biaya, jadi Manajer Penjualan dan **Direktur atau Pemilik melihatnya**. Telusur dokumen menampilkan nomor, pelanggan, tanggal, dan nilai; membuka dokumennya tetap memerlukan hak atas dokumen itu. Tabel izinnya ada di [laporan-penjualan.md](laporan-penjualan.md#7-izin).

**Sambungan Aplikasi AI** (`clickerp_mcp`) menambah grup **Pengguna Sambungan AI**. Grup ini tidak ada di paket peran mana pun dan tidak dimiliki Administrator secara otomatis, karena pemegangnya dapat mengirim data yang boleh ia baca ke penyedia AI luar. Aplikasi yang tersambung memakai hak pemiliknya; hanya pemilik dan `base.group_system` yang melihat dan mencabut koneksinya.

Mencabut peran mencabut seluruh paketnya (diuji). Pengguna yang butuh hak tambahan tetap dapat diberi grup modul secara langsung.

**Pengayaan lead otomatis** mati secara bawaan, juga pada instalasi lama yang parameter intinya bernilai "auto". Administrator menyalakannya di Pengaturan ▸ CRM ▸ *Lengkapi Data Lead Secara Otomatis*. Bila menyala, setiap lead baru mengirim domain emailnya (bagian setelah @; domain umum seperti gmail.com dilewati), nomor lead, serta kode akun dan database ke layanan di luar ClickERP; lead dari 24 jam terakhir ikut diproses. Tombol **Enrich** di lead tetap ada dan mengirim data yang sama hanya saat diklik.

## Jaminan yang diuji (`clickerp_roles`)

- Matriks peran: grup yang harus dan tidak boleh dimiliki tiap peran.
- Akses fungsional: mis. Agen Layanan tidak dapat membaca faktur/batch gaji; Akuntan tidak dapat membaca tiket Helpdesk; Staf SDM tidak dapat membaca pesanan penjualan.
- Batas peran (`tests/test_role_limits.py`): dokumen rekan, harga beli di gudang, pimpinan yang hanya membaca, slip gaji, dan penerima ringkasan Insights. Alur terima, kirim, hitung, dan pindah barang dijalankan sebagai Staf Gudang untuk tiga metode penilaian stok.
- Celah peran (`tests/test_role_gaps.py`): tiap hak di atas diuji dari dua sisi, yang boleh dan yang tidak boleh.
- Pelaksana tugas (`tests/test_task_links.py`): karyawan tanpa hak aplikasi Proyek bisa menyelesaikan tugasnya sendiri, tetapi tidak bisa memindah proyek, mengganti dokumen terkait, atau melihat tugas orang lain.
- Isolasi perusahaan: 16 model yang sebelumnya terbuka kini punya aturan perusahaan; diuji perilakunya pada Helpdesk, Planning, dan Mutu.
- Pengayaan lead: tidak ada permintaan keluar secara bawaan, dan hanya domain email yang terkirim setelah saklarnya dinyalakan.

**Konten & Kehadiran Digital** (`clickerp_pi_content`) menambah grup **PI — Manajer Konten & Web** (implisit memuat PI — Konten). Paket peran: Staf Penjualan & Pemasaran → PI Konten; Administrator ClickERP → Manajer Konten. Hanya Manajer Konten (dan Admin Tata Kelola) yang mendaftarkan website; **penulis tidak dapat menyetujui tulisannya sendiri**.

**Pemandu Persiapan** (`clickerp_setup`):

- **Yang melihat:** Administrator dan Direktur melihat semua bagian. Manajer Penjualan, Gudang, Keuangan, Layanan, dan SDM hanya melihat bagiannya. Yang lain tidak melihat menunya, dan server menolaknya.
- **Pemeriksanya memakai hak sistem dan hanya membaca.** Keterangannya tidak memuat angka uang, gaji, atau kunci.
- **Melewati langkah** hanya oleh yang mengerjakannya, dengan alasan. Langkah yang menghalangi tidak bisa dilewati, juga oleh administrator.
- **Tidak memberi hak baru:** tombol **Buka** hanya tampil bila orangnya memang boleh membuka halamannya.
- **Berkas profil** hanya dimuat, disimpan, dan dibuang administrator. Menerapkan satu bagian memerlukan hak tulis atas datanya, dan penulisannya memakai hak orang itu. Administrator teknis tanpa hak akuntansi, misalnya, tidak bisa menerapkan termin; layarnya menyebut bagian mana yang menunggu orang lain.
- **Riwayat penerapan** (siapa, kapan, nilai sebelumnya) hanya terbaca administrator dan tidak bisa diubah dari layar.

**Harga dan bukti pemasok** (`clickerp_order_supply`):

- **Staf Pembelian** boleh menambah, mengubah, dan menghapus harga pemasok. Sebelumnya hanya Manajer Pembelian dan Admin Produk.
- **Ongkir, bukti penawaran, dan catatannya** mengikuti hak melihat harga beli. Berkas buktinya juga tertutup bila alamatnya dibuka langsung.

**Cek Harga** (`clickerp_order_supply`):

- **Bertanya:** semua sales dan Pembelian. **Menjawab:** Pembelian. **Menetapkan harga jual:** Manajer Penjualan, Manajer Produk, dan Admin Produk.
- **Harga beli, pemasok, dan buktinya** hanya terbaca yang berhak melihat harga beli. Penanya melihat status, harga jual, dan keterangannya.

**Migrasi Pintar** (`clickerp_migration`):

- **Seluruh pemandunya hanya untuk administrator.** Server menolak yang lain, juga bila dipanggil langsung.
- **Meja Konfirmasi:** setiap karyawan hanya melihat dan menjawab pertanyaan untuknya sendiri. Administrator bisa membuka dan menjawab milik siapa pun; namanya yang tercatat. Menunya hilang bila tidak ada pertanyaan.
- **Dokumen dari sistem lama** mengikuti hak dokumennya sendiri. Tidak ada peran yang bisa memposting, membatalkan, atau menghapus faktur lama.
- **Lembar Hitung Stok:** diisi petugas gudang dan administrator. Memasangnya sebagai stok awal hanya oleh Manajer Gudang.
- **Kunci sistem lama** disandikan di database, pembukanya berkas di folder data server, dan tidak terbaca dari layar maupun API.
- **Ruang antara** berisi data pribadi. Hanya administrator yang membacanya, tidak bisa diubah dari layar, dan isinya dihapus saat migrasi disahkan.
- **Pengguna hasil migrasi** hanya mendapat peran yang disahkan administrator. Hak lama, termasuk administrator penuh, tidak ikut.

**ClickPublish** (`clickerp_publish`):

- **Permintaan layanan:** setiap karyawan membaca permintaannya sendiri dan membuatnya lewat **Minta Layanan**, tanpa grup Product Intelligence. Papan lengkapnya tetap untuk PI — Pengguna Dasar ke atas. Tidak ada grup baru.
- **Hasil untuk pemohon:** berkas hanya diserahkan bila asetnya disetujui dan orang itu boleh membaca permintaannya.
- **Pustaka Aset:** aset yang belum disetujui dan bahan permintaan hanya terbaca PI — Pengguna Dasar, Manajer Dokumen, pemiliknya, dan orang yang diberi izin langsung. Hasil yang diunggah ke permintaan tetap tertutup walau jenis asetnya belum diisi.
- **Lampiran dokumen asal:** pelaksana mendapat izin baca atas berkas yang dibawa saja, selama ia mengerjakannya.
- **PI — Konten & Web** boleh mengubah permintaan yang hasilnya konten atau halaman website, misalnya mengganti konten yang ditautkan.
- **Pengaturan ClickPublish:** diubah PI — Manajer Kreatif dan PI — Manajer Konten & Web. Perubahannya tercatat.
- **Kesiapan Produk:** dibaca PI — Pengguna Dasar. Tidak ada yang bisa mengubahnya; isinya dihitung.
- **Rencana tampil:** ditetapkan PI — Konten & Web, sama seperti sebelumnya.

- **Foto utama produk:** ditulis sistem setelah asetnya sah disetujui. Menyetujui aset tidak memberi hak mengubah produk.
- **Galeri:** semua karyawan melihat foto yang disetujui. Mengurutkan, memilih foto utama, menambah, dan mengajukan foto hanya PI — Kreatif. Draf di galeri hanya tampil bagi PI — Kreatif.
- **Isi Foto Utama** (foto lama): PI — Manajer Kreatif.
- **Buat Brosur** dan **Ajukan foto ini:** PI — Kreatif.
- **Unduh PDF katalog:** semua yang boleh membaca katalognya.
- **Kalender:** hak bacanya mengikuti dokumen asalnya, termasuk perusahaannya. Pemohon tanpa peran PI hanya melihat permintaannya sendiri.

Yang berubah di konten dan aset:

| Model | Siapa | Hak |
|---|---|---|
| `pi.url.history` | PI — Konten & Web, PI — Admin Tata Kelola | baca. Dibuat sistem saja; ubah dan hapus ditolak untuk semua orang |
| `pi.url.change.wizard` | PI — Konten & Web | pakai |
| `pi.website.unverified_policy` | mengikuti hak ubah Website: PI — Manajer Konten & Web, PI — Admin Tata Kelola | |
| status, persetujuan, dan verifikasi | ditetapkan sistem saat rekaman dibuat; nilai awal dari layar atau nilai bawaan pengguna diabaikan (konten, versi, publikasi, aset, permintaan, brief, klaim, katalog, spesifikasi, versi penawaran, masa berlaku) | |
| `clickerp.documents.version` | hak lama tetap; versi yang pernah disetujui tidak bisa diubah atau dihapus siapa pun | |

Asisten AI tidak boleh menulis ke `pi.url.history`, `pi.url.change.wizard`, dan `clickerp.documents.version`.

**Analitik** (`clickerp_pi_analytics`) tidak menambah grup. Dasbor Permintaan untuk Penjualan/Purchasing/Admin Produk; Sourcing dan semua angka margin hanya untuk **PI — Boleh Melihat Harga Beli & Margin**; bidang lain untuk semua pengguna PI. Angka dihitung dengan hak akses pengguna. Anomali kutipan dan margin tersembunyi dari analis tanpa hak biaya.

**Dashboard** (`clickerp_dashboard`) tidak menambah grup. Sudut pandang **Pimpinan SDM** hanya untuk Manajer SDM. Sudut pandang mengikuti hak yang sudah dimiliki: Staf Penjualan dan Manajer Penjualan → Penjualan; Staf Pembelian → Pembelian; Staf Gudang → Gudang; Akuntan → Keuangan; Direktur atau Pemilik → Perusahaan, Penjualan, Keuangan, Pembelian, Gudang; Staf SDM → SDM; Administrator ClickERP → semuanya termasuk Perusahaan. Semua pengguna internal memiliki Ruang Kerja Saya; portal ditolak. Angka dihitung dengan hak akses pengguna.

**Setujui dengan Perubahan** (`clickerp_approvals`) tidak menambah grup. Angka di permintaan hanya diubah penyetuju yang sedang ditunggu, hanya isian yang didaftarkan jenisnya, dan bawaannya hanya untuk mengurangi. Pemasok, penerima uang, rekening, mata uang, dan kategorinya tidak termasuk. Harga pembelian di tab **Yang Disetujui** mengikuti hak harga pembelian. Yang diminta dan yang disetujui disimpan sistem; riwayatnya dibaca pemohon dan penyetujunya, Petugas Persetujuan (tanpa baris harga pembelian), dan Administrator Persetujuan. Asisten AI tidak bisa mengubah angka yang sedang diputuskan penggunanya.
