# Izin dan Peran ClickERP

Dibuat pada gelombang 1 perbaikan audit (temuan I-03, C-02). Modul: `clickerp_roles`.

## Konvensi grup

1. Setiap aplikasi ClickERP yang punya tingkat izin memakai dua grup: `group_<app>_user` dan `group_<app>_manager` (manajer mengimplikasikan pengguna).
2. Aplikasi yang dapat dipakai semua karyawan (Dokumen, Knowledge, Persetujuan—mengajukan) bertumpu pada `base.group_user`; grup khusus hanya untuk pengelolaan (`group_documents_manager`, `group_approval_user` = petugas yang boleh menyetujui semua).
3. Akses data multi-perusahaan **wajib** punya aturan global `company_id in company_ids` untuk setiap model ber-`company_id` (diuji otomatis oleh `clickerp_roles`).
4. Jangan menambahkan pengguna ke banyak grup satu per satu; berikan **peran**.

## Paket peran (Pengaturan ▸ Pengguna ▸ kelompok "Peran ClickERP")

| Peran | Mengaktifkan |
|---|---|
| **Staf Penjualan & Pemasaran** | Penjualan (semua dokumen), pembuatan kontak, Otomasi Pemasaran, Email Massal, Sign, Janji Temu |
| **Staf Pembelian & Gudang** | Pembelian (pengguna), Inventori (pengguna), pembuatan kontak |
| **Akuntan** | Akuntansi penuh (laporan, bank, aset, anggaran, ...), ekspor data, Sign, pembuatan kontak |
| **Supervisor Produksi** | Manufaktur, Inventori, Mutu (petugas), Planning (pengguna) |
| **Manajer Produksi** | Supervisor + manajer Manufaktur, Inventori, Mutu |
| **Staf SDM** | Karyawan (officer), Cuti (officer), Payroll (petugas), Appraisal (petugas), Planning, Sign |
| **Manajer SDM** | Staf SDM + manajer Karyawan, Cuti, Payroll, Appraisal, Planning |
| **Agen Layanan Pelanggan** | Helpdesk (agen), Proyek/Layanan Lapangan (pengguna), Planning, Janji Temu, pembuatan kontak, **CS Ringkasan Terbatas** |
| **Manajer Layanan** | Agen + manajer Helpdesk, Proyek, Planning, Janji Temu |
| **Administrator ClickERP** | Seluruh peran di atas + manajer Penjualan, Pembelian, Akuntansi, Pemasaran, Persetujuan, Dokumen, Sign, Survei. **Tanpa** hak teknis (`base.group_system`, `base.group_erp_manager`). Pengguna `admin` otomatis memilikinya. |

Product Intelligence menambah grup **PI — …** (Penjualan, Purchasing, Verifikator Teknis, Finance, Penyetuju Harga, Penyetuju Pengecualian, Admin Produk, Admin Tata Kelola, Kreatif, Konten). Paket peran menambahkan: Staf Penjualan → PI Penjualan; Staf Pembelian → PI Purchasing; Akuntan → PI Finance; Administrator ClickERP → PI Admin Produk & Tata Kelola. **Membuat produk lewat jalur biasa** (langsung aktif) adalah izin tersendiri, grup **PI — Boleh Membuat Produk Jalur Biasa**: bawaannya hanya dimiliki Admin Produk (penyetuju kandidat), dan dapat diberikan ke peran atau pengguna mana pun lewat pengaturan hak akses. Pengguna tanpa izin ditolak dengan pesan yang menyebut siapa yang bisa dimintai, dan diarahkan ke menu Kandidat Produk (tidak dibatasi). **Penyetuju Harga, Penyetuju Pengecualian, dan Verifikator Teknis tidak otomatis** — berikan ke orang yang ditunjuk. Harga beli dan margin hanya terlihat oleh grup biaya.

**Sourcing PI** (`clickerp_pi_sourcing`) memakai grup yang sama: Purchasing mengelola profil pemasok, kutipan, analisis biaya, discovery, dan verifikasi pemasok; Finance menyetujui biaya, memutuskan evaluasi komersial, dan mengatur Pengaturan Sourcing; **Manajer** Purchasing (grup Purchase) menyetujui pemasok; Verifikator Teknis memutuskan verifikasi teknis kandidat. Penjualan **tidak** membaca profil pemasok, kutipan, analisis biaya, kandidat perbandingan, atau verifikasi pemasok/komersial (hanya status Discovery). Pemisahan tugas: pemohon ≠ penyetuju, dan penyetuju biaya ≠ penyetuju harga jual versi yang sama.

**Dossier PI** (`clickerp_pi_dossier`) memakai grup yang sama: Purchasing, Verifikator Teknis, dan Admin Produk menyunting spesifikasi, relasi, aplikasi, dan FAQ; hanya **Verifikator Teknis** yang memverifikasi spesifikasi; Penjualan membaca semuanya dan boleh menambah aplikasi/FAQ tetapi **tidak** menyunting spesifikasi atau relasi. **Product 360°** hanya untuk pemegang peran PI; tab Pemasok & Biaya (harga beli, kutipan) dan kolom margin hanya dikirim server kepada grup biaya, tidak sekadar disembunyikan di layar.

**Isian Cepat** (`clickerp_smartfill`): semua pengguna internal memakai zona tempel/seret dan membuat **preset pribadi** (hanya terlihat pemiliknya). Grup **Isian Cepat — Pengelola Preset** (tidak otomatis; ada di `base.group_system`) membagikan preset ke semua pengguna. Preset hanya dapat mengisi field yang dideklarasikan model (`_zf_preset_fields`); tidak ada jalur menulis status, harga, atau persetujuan. AI tidak memanggil `smartfill_apply`.
**Mesin Harga PI** (`clickerp_pi_pricing`) menambah grup **PI — Override Harga Tingkat 1** (sampai 5% di bawah batas) dan **Tingkat 2** (lebih dari itu atau rugi); keduanya dapat melihat biaya. **Penyetuju Harga** otomatis memegang Tingkat 2. Grup-grup ini **tidak ada di paket peran mana pun**: tunjuk orangnya, karena tanpa penyetuju pengajuan override ditolak. Penjualan melihat tiga jangkar harga dan batas, **tidak** melihat biaya, margin, atau laba; pengaju tidak dapat menyetujui pengajuannya sendiri. Profil, aturan, lembar biaya, dan log hanya untuk grup biaya.
**Studio Kreatif PI** (`clickerp_pi_creative`) menambah grup **PI — Manajer Kreatif (Markom)** (implisit memuat PI — Kreatif). Paket peran: Staf Penjualan & Pemasaran → PI Kreatif (membuat permintaan, brief, dan aset; menyusun katalog; mengajukan review); Administrator ClickERP → Manajer Kreatif. Manajer Kreatif menyetujui hasil kreatif, merilis katalog, memensiunkan aset, dan memutuskan eskalasi putaran revisi; **pembuat/pelaksana dan pemohon review tidak dapat menyetujui hasilnya sendiri** dan persetujuan paksa tidak berlaku. Peran PI Penjualan murni (tanpa PI Kreatif) hanya boleh membuat permintaan kreatif dan brief, serta melihat **aset yang disetujui** di Product 360°; tidak boleh mengubah aset kreatif. Verifikasi klaim pada brief hanya oleh Verifikator Teknis. Peran tanpa grup PI tidak membaca model Studio Kreatif.

**WhatsApp** (`clickerp_wa_hub`) menambah grup **Pengelola WhatsApp**, **WhatsApp: Hapus Log Pesan** (keduanya lewat Administrator ClickERP), dan **CS Ringkasan Terbatas** (lewat Agen Layanan Pelanggan). Hak mengirim tidak datang dari grup, melainkan dari Izin Nomor: dokumen ∩ nomor ∩ cakupan nomor. CS yang merangkap Penjualan tetap memegang hak Penjualan penuh. Manajer Penjualan boleh memberi delegasi nomor.

**Riwayat PJ** (`clickerp_ownership`) tidak menambah grup. Koreksi pencatat pertama dan sumber lead hanya untuk **Manajer Penjualan**, dengan alasan wajib.

**Sambungan Aplikasi AI** (`clickerp_mcp`) menambah grup **Pengguna Sambungan AI**. Grup ini tidak ada di paket peran mana pun dan tidak dimiliki Administrator secara otomatis, karena pemegangnya dapat mengirim data yang boleh ia baca ke penyedia AI luar. Aplikasi yang tersambung memakai hak pemiliknya; hanya pemilik dan `base.group_system` yang melihat dan mencabut koneksinya.

Mencabut peran mencabut seluruh paketnya (diuji). Pengguna yang butuh hak tambahan tetap dapat diberi grup modul secara langsung.

## Jaminan yang diuji (`clickerp_roles`)

- Matriks peran: grup yang harus dan tidak boleh dimiliki tiap peran.
- Akses fungsional: mis. Agen Layanan tidak dapat membaca faktur/batch gaji; Akuntan tidak dapat membaca tiket Helpdesk; Staf SDM tidak dapat membaca pesanan penjualan.
- Isolasi perusahaan: 16 model yang sebelumnya terbuka kini punya aturan perusahaan; diuji perilakunya pada Helpdesk, Planning, dan Mutu.

**Konten & Kehadiran Digital** (`clickerp_pi_content`) menambah grup **PI — Manajer Konten & Web** (implisit memuat PI — Konten). Paket peran: Staf Penjualan & Pemasaran → PI Konten; Administrator ClickERP → Manajer Konten. Hanya Manajer Konten (dan Admin Tata Kelola) yang mendaftarkan website; **penulis tidak dapat menyetujui tulisannya sendiri**.

**Analitik** (`clickerp_pi_analytics`) tidak menambah grup. Dasbor Permintaan untuk Penjualan/Purchasing/Admin Produk; Sourcing dan semua angka margin hanya untuk **PI — Boleh Melihat Harga Beli & Margin**; bidang lain untuk semua pengguna PI. Angka dihitung dengan hak akses pengguna. Anomali kutipan dan margin tersembunyi dari analis tanpa hak biaya.

**Dashboard** (`clickerp_dashboard`) tidak menambah grup. Sudut pandang mengikuti hak yang sudah dimiliki: Staf Penjualan → Penjualan; Staf Pembelian & Gudang → Pembelian, Gudang; Akuntan → Keuangan; Staf SDM → SDM; Administrator ClickERP → semuanya termasuk Perusahaan. Semua pengguna internal memiliki Ruang Kerja Saya; portal ditolak. Angka dihitung dengan hak akses pengguna.
