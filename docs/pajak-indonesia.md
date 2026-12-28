# Pajak Indonesia (A10) — `clickerp_l10n_id_tax`

Modul: `addons/clickerp_l10n_id_tax` (LGPL-3, dibangun dari nol; tanpa kode Enterprise).
Dibangun di atas `l10n_id` (bagan akun & pajak PPN) dan `l10n_id_efaktur_coretax` (XML Faktur Pajak keluaran) milik core Community.

> ## ⚠ Catatan jujur — baca dulu
> - Pemilik memutuskan **tidak menunggu validasi konsultan pajak** sebelum modul dibangun. Konsekuensinya, **semua tarif, kode objek pajak, batas waktu, dan aturan di modul ini adalah data awal hasil riset per 20 Desember 2026 dan HARUS diverifikasi terhadap regulasi yang berlaku sebelum dipakai untuk pelaporan sungguhan.**
> - Riset dilakukan lewat agen pencari web. Ringkasan agen **bukan kutipan persis** dan sebagian PDF primer tidak terbaca (hasil scan/404). Setiap butir diberi tanda: **[P]** halaman primer (pajak.go.id / jdih.kemenkeu.go.id) terbaca; **[S]** hanya sumber sekunder (DDTC, Ortax, Pajakku, TipsPajak); **[TV]** tidak terverifikasi (dari ingatan atau tidak muncul di sumber).
> - Modul ini **tidak mengirim apa pun ke Coretax/DJP** dan **bukan SPT resmi**. Ia menyiapkan rekap kerja dari pembukuan ClickERP.
> - Jangan menambah atau mengubah tarif tanpa mengisi "Dasar Hukum" pada objek pajak.

## 1. Apa yang sudah ada sebelumnya (riset repo)
| Sumber | Isi | Hubungan |
|---|---|---|
| core `l10n_id` | Bagan akun Indonesia, pajak PPN (11%/12% DPP nilai lain: pajak "12%" non-mewah dimodelkan sebagai 11% atas harga jual; barang mewah 12%; STLG; 0%/ekspor/bebas; WAPU/Pemungut sebagai pajak grup dengan pajak pengimbang −11%). Grup pajak `l10n_id_tax_group_*`. | Dipakai: Rekap PPN mengenali pajak PPN dari grup pajak ini (`account.tax.clickerp_ppn_kind`). |
| core `l10n_id_efaktur_coretax` | Kode transaksi (01–10) di faktur/mitra, ekspor XML Faktur Pajak keluaran format Coretax (TaxInvoiceBulk). | Dipakai (`l10n_id_kode_transaksi`); **tidak diduplikasi**: gunakan menu e-Faktur core untuk XML faktur keluaran. |
| `clickerp_account_reports_extra` | Laporan Pajak generik per kode pajak. | Tetap ada; modul A10 menambah rekap per Masa PPN & PPh. |
| `clickerp_payroll_id` | PPh 21 pegawai (TER PP 58/2023, masa pajak terakhir, THR). | **Tidak diduplikasi.** PPh 21 pegawai tetap dihitung di Payroll. Modul A10 hanya menangani PPh 21 **bukan pegawai** (imbalan tenaga ahli) pada tagihan vendor. |
| `clickerp_payment_batch` | Pembayaran batch. | Utang usaha yang sudah dikurangi potongan PPh otomatis tercermin pada sisa tagihan sehingga pembayaran memakai nilai netto. |
| `res.partner.vat` | Sumber NPWP. | Dipakai sebagai sumber NPWP (lihat §3). |
| NITKU | `additional_identifiers['ID_TKU']` (6 digit kode cabang) di core. | Dipakai: NITKU = NPWP 16 digit + 6 digit TKU (pusat `000000`). |

## 2. Fitur
- **Objek Pajak PPh** (`clickerp.tax.object`): jenis (PPh 21 bukan pegawai / 22 / 23 / 4(2) final), kode objek, tarif, **tarif tanpa NPWP**, DPP (% dari bruto), dasar hukum, akun utang per perusahaan. Data awal di `data/tax_objects.xml` (noupdate; bisa diubah di UI).
- **Pemotongan otomatis**: pada baris tagihan vendor pilih *Objek Pajak PPh*. Saat tagihan diposting dibuat satu **bukti potong (draf)** per objek per tagihan, plus **jurnal utang pajak** (Dr Utang Usaha / Cr Utang PPh) yang direkonsiliasi ke tagihan, sehingga sisa utang vendor = tagihan − PPh. Idempoten (posting ulang tidak menggandakan); mengembalikan tagihan ke draf membatalkan bukti potong draf (yang sudah *diterbitkan* memblokir sampai dibatalkan).
- **Bukti Potong** (`clickerp.tax.withholding`): nomor internal berurutan saat diterbitkan, nomor resmi Coretax (diisi manual), masa pajak, status draf/diterbitkan/dibatalkan, terkait tagihan & pembayaran, cetak PDF (QWeb), snapshot NPWP penerima, penanda *tarif tanpa NPWP*. Bisa dibuat manual tanpa tagihan.
- **Kode transaksi pemungut PPN:** bila pajak di faktur memuat pengimbang pemungut tetapi kodenya bukan 02 atau 03, faktur menampilkan kotak kuning dengan kedua pilihannya. Pilihan itu ditulis di faktur dan di kontak pelanggannya. Hanya mengingatkan, dan ditolak bila Faktur Pajaknya sudah dibuat.
- **Masa PPN** (`clickerp.tax.vat.period`): hitung ulang dari pembukuan → daftar faktur pajak keluaran/masukan (no. seri faktur, tanggal, kode transaksi, DPP, PPN), status **kredit pajak masukan** (dapat/tidak dapat dikreditkan; tanpa nomor faktur otomatis ditandai tidak dikreditkan), **PPN dipungut pemungut** (pajak pengimbang WAPU tidak ikut disetor sendiri), kurang/lebih bayar, **kompensasi** lebih bayar ke masa berikutnya atau pilihan restitusi, **jurnal penutup** (idempoten; urutan masa dipaksa; buka kembali hanya masa terakhir), ekspor CSV/XLSX, cetak rekap.
- **Faktur yang sudah dihitung di masa tertutup terkunci.** Tanggal Faktur Pajaknya tidak bisa dipindah ke masa lain dan status kreditnya tidak bisa diubah sampai masanya dibuka kembali. Saat masa berikutnya dihitung, faktur itu dilewati dan disebutkan di riwayat masanya. PPN masukan yang belum pernah dikreditkan, misalnya karena Faktur Pajaknya terlambat, tetap bisa dikreditkan.
- **Dokumen terlambat ditahan.** Faktur ber-PPN yang tanggalnya jatuh di masa tertutup tidak bisa dikonfirmasi, karena PPN-nya tidak akan masuk rekap mana pun. Dokumen yang sudah dihitung di masa itu juga tidak bisa dikembalikan ke draf atau dibatalkan. Pesannya menyebut masanya dan pilihannya: memakai tanggal di masa yang masih terbuka, membuat nota kredit, atau membuka kembali masanya. Tagihan yang ditandai **Tidak dapat dikreditkan** tidak ditahan.
- **Menutup masa yang masih bermasalah meminta alasan.** Dialognya menyebut jumlah faktur bermasalah menurut jenisnya dan bisa langsung membuka daftarnya. Alasannya tersimpan di riwayat masa. Masa tanpa masalah tetap ditutup seperti biasa.
- **Persetujuan**: penutupan masa memanggil `_approval_check()`; gerbang `gate_vat_period` dipasang (nonaktif bawaan) di `clickerp_roles`.
- **Peran**: grup *Akuntan Pajak* (`group_tax_user`) dan *Administrator Pajak* (`group_tax_manager`; hanya ia yang boleh menutup/membuka masa PPN & mengubah objek pajak/konfigurasi). Peran **Akuntan** mendapat Akuntan Pajak; **Administrator ClickERP** mendapat Administrator Pajak. Aturan perusahaan pada semua model ber-`company_id`.
- **Insight** (di `clickerp_roles`): kartu Masa PPN yang belum ditutup (batas lapor akhir bulan berikutnya) dan bukti potong yang masih draf (batas lapor tanggal 20 bulan berikutnya). Keduanya muncul 10 hari sebelum batasnya, menjadi mendesak di 3 hari terakhir, dan bertahan bila terlambat. Jaraknya diatur per perusahaan di **Konfigurasi ▸ Pengingat Batas Lapor**, dan kartunya bisa dijeda di Insights. Batas yang jatuh pada hari libur tidak digeser.
- **Laporan**: Rekap PPN masa (PDF/CSV/XLSX), Daftar Bukti Potong (PDF/CSV/XLSX), Rekap PPh per jenis/objek/masa (PDF/XLSX). Menu: Akuntansi ▸ Pajak Indonesia.

## 3. NPWP / NIK / NITKU pada mitra
- Kolom **NPWP (vat)** bawaan tetap sumber NPWP. `clickerp_npwp` (terhitung) = 16 digit: NPWP 15 digit diberi awalan `0`; bila `vat` kosong dan **NIK** 16 digit terisi, NIK dipakai (PMK 112/2022: NIK berfungsi sebagai NPWP orang pribadi).
- `clickerp_has_npwp` menentukan tarif normal vs **tarif tanpa NPWP**. Modul **tidak memeriksa status aktivasi NIK/NPWP** di DJP: NIK yang belum aktif di DJP tetap dianggap punya NPWP (lihat butir 3 "perlu diverifikasi").
- `clickerp_nitku` = NPWP 16 digit + 6 digit TKU (sumber: identitas tambahan `ID_TKU`; kosong → `000000`). TKU harus 6 digit.

**Faktur untuk cabang pelanggan**

1. Buat cabangnya sebagai kontak di bawah perusahaan induknya.
2. Isi **NITKU** di tab **Identitas & Duplikat**. Cukup 6 digit terakhirnya; NPWP-nya mengikuti induk.
3. Pilih cabang itu sebagai alamat faktur di pesanan, atau sebagai pelanggan di fakturnya.

Nama, alamat, dan nomor cabang di berkas e-Faktur mengikuti kontak di faktur. Orang di bawah cabang memakai nomor cabangnya. Bila barangnya dikirim ke cabang tetapi fakturnya atas nama kantor pusat, berkasnya tetap memakai nomor kantor pusat; tanyakan ke konsultan pajak bila pelanggan meminta lain.

## 4. Hasil riset regulasi (diakses 2026-12-20)
Legenda: [P] primer terbaca · [S] sekunder · [TV] tidak terverifikasi.

### 4.1 PPN
- Tarif umum 12%; BKP/JKP nonmewah memakai **DPP nilai lain 11/12 × harga jual** (efektif 11%); barang mewah 12% penuh — PMK 131/2024 [S; PDF resmi tidak terbaca]. Transaksi DPP nilai lain memakai Faktur Pajak **kode 04** [S]. Konsolidasi ketentuan DPP nilai lain/besaran tertentu: **PMK 11/2025** (4 Feb 2025), diubah **PMK 53/2025** [P]: https://jdih.kemenkeu.go.id/dok/pmk-11-tahun-2025/evaluasi. Perubahan 2026 atas tarif: tidak ditemukan [TV].
- Faktur Pajak di Coretax: **PER-11/PJ/2025** (berlaku 22 Mei 2025) [P: https://jdih.kemenkeu.go.id/dok/per-11pj2025], diubah **PER-12/PJ/2026** (berlaku 1 Okt 2026; fokus pembetulan SPT skema *replace*) [P judul; isi pasal S: https://jdih.kemenkeu.go.id/dok/per-12pj2026].
- Nomor seri faktur (NSFP): 17 digit = 2 digit kode transaksi + 2 digit kode status + 13 digit nomor seri (2 digit tahun + 11 digit urut) — Pasal 37 PER-11/PJ/2025 [S: https://ortax.org/ketentuan-terbaru-kode-transaksi-dan-nomor-seri-faktur-pajak]. *Modul menerima 13–17 digit dengan tanda baca diabaikan, karena nomor dari Coretax diberikan sistem; tidak memvalidasi struktur.*
- Kode transaksi 01–10 (Lampiran D PER-11/PJ/2025) [S]: 01 umum; 02 ke pemungut instansi pemerintah; 03 ke pemungut selain instansi; 04 DPP nilai lain; 05 besaran tertentu; 06 turis asing; 07 PPN tidak dipungut/ditanggung pemerintah; 08 dibebaskan; 09 penyerahan aktiva Pasal 16D; 10 penyerahan lainnya. Kode 08 tidak dapat dikreditkan [S]; kode 09 dapat dikreditkan [S].
- Pajak masukan tidak dapat dikreditkan: Pasal 9 ayat (8) UU PPN s.t.d.t.d. UU HPP [S; daftar persis belum diverifikasi]. Batas pengkreditan paling lama **3 masa pajak** setelah masa faktur (Pasal 9 ayat 9) [S, redaksi sumber tidak seragam]. *Modul tidak menegakkan batas 3 masa; status kredit diatur manual per tagihan.*
- Batas lapor SPT Masa PPN: akhir bulan berikutnya [P: https://www.pajak.go.id/id/wajib-pajak/instansi/pelaporan/pelaporan-spt-masa-ppn]; batas setor sama [TV]. Batas unggah e-Faktur tanggal 20 bulan berikutnya (Pasal 44 PER-11/PJ/2025) [S]. Modul memakai "akhir bulan berikutnya" untuk setor & lapor.
- Bentuk SPT Masa PPN di Coretax: induk + lampiran A1/A2/B1/B2/B3/C (PER-11/PJ/2025 Pasal 72–76) [S: https://news.ddtc.co.id/berita/nasional/1812049/jenis-spt-masa-ppn-berubah-begini-perinciannya]; formulir 1111 lama tidak lagi jadi dasar. Kolom persis per lampiran tidak ditemukan [TV]. **Modul tidak menghasilkan lampiran A1–C**; ia menghasilkan daftar keluaran/masukan serupa A2/B2 sebagai rekap kerja.
- Kompensasi/restitusi (Pasal 9 ayat 4, 4a, 4b UU PPN): dari ingatan, **[TV]**. Modul menerapkan: lebih bayar → dikompensasikan ke masa berikutnya (bawaan) atau ditandai restitusi (tidak dibawa). Syarat restitusi tidak ditegakkan.
- Format impor Coretax Faktur Pajak: XML (`TaxInvoiceBulk`; elemen dibaca dari kode core `l10n_id_efaktur_coretax`, bukan dari XSD DJP yang tidak ditemukan publik) [S]. Templat Excel + konverter resmi DJP: https://www.pajak.go.id/id/reformdjp/coretax/template-xml-dan-converter-excel-ke-xml (404 saat diambil, [TV]). **Impor XML faktur *masukan* tidak terverifikasi [TV]** → modul tidak membuat XML; faktur keluaran gunakan ekspor core.

### 4.2 PPh
- **PPh 23**: jasa 2% dari bruto (daftar jasa PMK 141/PMK.03/2015, 62 jenis; jdih.kemenkeu.go.id/dok/141-pmk-03-2015/view) [P, tidak dicek perubahan sesudahnya]; sewa harta selain tanah/bangunan 2%; dividen, bunga, royalti, hadiah/penghargaan/bonus 15% [S: tipspajak.com kode-akun-pajak-pph-unifikasi-terbaru-2025]. **Tanpa NPWP: tarif 100% lebih tinggi** (2%→4%, 15%→30%; Pasal 23 ayat 1a UU PPh) [S]. DJP 2022: NIK yang belum diaktivasi tetap kena kenaikan [S: news.ddtc.co.id/nik-belum-aktif-aturan-kenaikan-tarif-pph-23-non-npwp-tetap-berlaku-40707]; FAQ DJP 2023 menyebut bila NIK tidak valid bukti potong tidak bisa diterbitkan [P via ringkasan pencarian]; perlakuan setelah PMK 81/2024 **[TV]**.
- **PPh 21 bukan pegawai** (PMK 168/2023): tenaga ahli DPP **50%** × tarif Pasal 17 ayat (1) (tidak kumulatif), +20% bila tanpa NPWP (Pasal 21 ayat 5a) [S/P]. Modul memakai **5% (lapisan terendah)** dan 6% tanpa NPWP sebagai bawaan; untuk penghasilan besar/kumulatif **atur tarif secara manual**. Imbalan kepada badan = PPh 23.
- **PPh 22**: pemungut menurut PMK 81/2024 Pasal 217–219 (8 golongan) [S]. **Tarif impor 2,5/7,5/10% dan 1,5% pembelian pemerintah/BUMN: [TV]** (berasal dari PMK 34/2017 yang sudah diganti). Emas batangan LJK bulion 0,25% — PMK 51/2025 [P]. Kode objek 27-xxx tidak ditemukan [TV]. *Objek PPh 22 yang di-seed berstatus "perlu diverifikasi" dan tanpa kode objek.*
- **PPh 4(2) final**: konstruksi PP 9/2022 [P: https://pajak.go.id/id/siaran-pers/tarif-pph-final-jasa-konstruksi-turun]: pelaksana kecil 1,75%; menengah/besar/spesialis 2,65%; tanpa sertifikat 4%; konsultansi bersertifikat 3,5%, tanpa sertifikat 6%; terintegrasi 2,65%/4%. (Berbeda dari asumsi awal 3,5%/4%.) UMKM 0,5% — PP 55/2022 diubah **PP 20/2026** (22 Apr 2026) [S/P, ketentuan peralihan ditafsirkan berbeda]. **Sewa tanah/bangunan 10%, bunga deposito 20%, pengalihan tanah/bangunan 2,5%: [TV]** (dari ingatan; PP asli belum dicek).
- **Setor & lapor PPh**: **setor tanggal 15** bulan berikutnya, lapor SPT Masa tanggal 20 (PMK 81/2024, berlaku 1 Jan 2025) [P: https://pajak.go.id/id/coretaxpedia/batas-waktu-pelaporan-pembayaran] — **koreksi** dari asumsi tanggal 10.
- **Bukti potong unifikasi (e-Bupot/Coretax)**: PER-11/PJ/2025, satu bukti potong per kode objek; jenis BPPU (PPh 22/23/4(2)/15), BPNR (PPh 26), BP21/BP26, BPA1/BPA2 [S]. **PER-12/PJ/2026 mengganti Lampiran A, B, E, G, H** → daftar kode objek bisa berubah [S]. Format impor: XML, dengan konverter Excel→XML resmi ("BPU Excel to XML.xlsx"); **nama kolom persis tidak terverifikasi [TV]**.
- **Kode objek yang di-seed** (PPh 23: 24-100-01/02, 24-101-01, 24-102-01, 24-103-01, 24-104-xx; PPh 21 tenaga ahli 21-100-07; UMKM 28-423-02) berasal dari TipsPajak/Pajakku/DDTC [S]. Kode 4(2) sewa/konstruksi dan 22 dikosongkan karena tidak terverifikasi.
- **NIK=NPWP** PMK 112/2022 (diubah PMK 136/2023) [P: jdih.kemenkeu.go.id]; **NITKU 22 digit** = NPWP 16 digit + 6 digit nomor urut TKU (pusat 000000 [TV]) [S/P-ringkasan]; Coretax mensyaratkan 16 digit.

## 5. Cara pakai singkat
1. Pajak ▸ Konfigurasi: pilih jurnal & akun (Utang PPh, PPN Keluaran/Masukan, Utang PPN, PPN Lebih Bayar); tombol *Isi Akun PPN dari Pajak l10n_id* membantu.
2. Tinjau/ubah **Objek Pajak PPh** (tarif, kode, dasar hukum) — wajib.
3. Tagihan vendor: pilih Objek Pajak per baris → Posting → bukti potong draf + jurnal. Buka bukti potong → *Terbitkan* → cetak/isi nomor Coretax.
4. Faktur: isi *No. Seri Faktur Pajak* (tab Pajak) dan, untuk masukan, status kredit. Nomor masukan yang sudah dipakai tagihan lain [diperingatkan atau ditahan](pencegahan-data-ganda.md).
5. Masa PPN: buat masa (atau cron), *Hitung Ulang*, periksa faktur bermasalah, *Tutup Masa PPN* (Administrator Pajak). Bila masih ada yang bermasalah, isi alasannya.
6. Laporan PPh: Pajak Indonesia ▸ Laporan PPh.

### Mengisi nomor dari Coretax sekaligus
1. Unduh daftar Faktur Pajak keluaran atau bukti potong dari Coretax (.xlsx atau .csv).
2. Buka **Pajak Indonesia ▸ Impor Nomor Coretax**, klik **Impor Nomor dari Coretax**, pilih berkasnya, lalu klik **Cocokkan**.
3. Baris yang nomor dokumen, nilai, dan NPWP-nya cocok sudah dicentang. Baca keterangan baris lainnya, lalu centang atau pilih dokumennya bila memang benar.
4. Klik **Isi Nomor yang Dicentang**. Nomor yang sudah terisi tidak ditimpa.

Baris yang tanggalnya jatuh di Masa PPN tertutup tidak dicentang, dan tidak bisa diisi sebelum masanya dibuka kembali.

Bila berkasnya keliru, klik **Batalkan Impor**. Nomor yang masuk ke Masa PPN tertutup tidak bisa ditarik sebelum masanya dibuka kembali.

### Faktur yang ditarik setelah Faktur Pajaknya dibuat
Tombol **Kembalikan ke Draf** menanyakan keadaannya di Coretax lebih dulu: sudah diganti, sudah dibatalkan, atau belum diurus. Nomor lamanya tersimpan di riwayat faktur.

- **Belum diurus** menjadi satu tugas bertenggat. Tenggat dan penerimanya diatur di **Pajak Indonesia ▸ Konfigurasi**.
- Bila fakturnya dikonfirmasi lagi tanpa ada isi yang berubah, tugasnya selesai sendiri dan nomornya tetap dipakai.
- Yang belum selesai terkumpul di **Pajak Indonesia ▸ Faktur Pajak yang Ditarik**, dan disebut saat Masa PPN-nya ditutup.
- Aplikasi tidak tersambung ke Coretax, jadi jawabannya dicatat atas nama yang menjawab dan tidak bisa diperiksa sendiri.

### PPh yang dipotong pelanggan
Pelanggan yang memotong PPh membayar kurang dari nilai fakturnya. [Rekonsiliasi bank](modul/keuangan.md#rekonsiliasi-bank) mengenali selisih itu, membukukannya ke akun PPh dibayar dimuka, lalu membuat barisnya di **Pajak Indonesia ▸ Bukti Potong dari Pelanggan** dengan status **Menunggu berkas**. Setelah pelanggan mengirim bukti potongnya, isi nomornya dan unggah berkasnya; statusnya menjadi **Diterima**.

Bukti potong yang ditunggu lebih dari 30 hari muncul di **Insights**, dan salesperson pelanggannya mendapat aktivitas **Minta Bukti Potong** di kontak pelanggan itu. Aktivitasnya hilang sendiri setelah berkasnya diterima. Jaraknya diatur di **Ingatkan Bukti Potong Setelah (hari)**; 0 berarti tidak diingatkan.

Yang dikenali sejak awal adalah PPh 23 jasa dan PPh 22 pemungut. Pilihan dan akunnya diatur di **Konfigurasi**, bagian **PPh yang Dipotong Pelanggan**. Tarifnya mengikuti Objek Pajak PPh, jadi periksa dulu seperti yang lain.

## 6. Batasan yang diketahui
- Pemotongan otomatis hanya untuk **tagihan vendor** (`in_invoice`); nota debit/retur pembelian (`in_refund`) tidak membalik potongan otomatis.
- PPh yang **dipotong pelanggan** dicatat dan ditagih bukti potongnya, tetapi belum dihitung ke SPT Tahunan. PPh 4(2) yang dipotong pelanggan tidak dikenali otomatis.
- Impor nomor dari Coretax mencari kolom dari judulnya. **Belum pernah dicoba dengan berkas Coretax sungguhan**, jadi periksa tab Kolom Berkas pada pemakaian pertama.
- PPh 21 pegawai: lihat modul Payroll; tidak digabung ke rekap PPh modul ini.
- PPN masukan yang **tidak dapat dikreditkan** tetap berada di akun PPN Masukan setelah penutupan (tidak direklasifikasi ke beban).
- PPN keluaran yang dipungut pemungut (WAPU) tetap di akun keluaran; rekonsiliasi dengan piutang pemungut dilakukan manual.
- DPP/PPN rekap diambil dari baris pajak yang dibukukan; DPP nilai lain mengikuti cara pajak `l10n_id` dimodelkan.
- Tidak ada unggah ke Coretax. Ekspor CSV/XLSX adalah **format rekap kerja sendiri**, **bukan** templat impor resmi Coretax/e-Bupot (format publiknya tidak dapat diverifikasi).
- Laporan PDF memakai wkhtmltopdf yang ada di image sejak 23 Desember 2026; PDF modul ini belum diperiksa hasilnya.
- Tidak ada penegakan batas waktu (pengkreditan 3 masa, batas lapor); hanya aturan Insight peringatan.

## 7. Pengujian
- Tes server `clickerp_l10n_id_tax`: NPWP/NIK/NITKU; objek seed; PPh 23 (2%/4%, 15%/30%), PPh 21 DPP 50%, PPh 22, PPh 4(2) final (tanpa tarif lebih tinggi); banyak objek/baris per tagihan; idempotensi posting ulang; terbit/batal/blokir draf; bukti potong manual; akun belum diisi; akun per objek; Masa PPN (hitung, tanggal faktur menentukan masa, retur, WAPU, penutupan idempoten & jurnal seimbang, kompensasi lebih bayar, urutan masa, buka kembali, restitusi); laporan HTML & ekspor CSV/XLSX; izin; isolasi perusahaan.
- Tes `clickerp_roles` (`test_tax_id.py`): peran, gerbang persetujuan, aturan Insight; plus regresi seluruh `clickerp_roles` (ikon unik, aturan perusahaan).
- **Belum diverifikasi**: semua tampilan UI di browser (form, menu, wizard, tombol), render PDF sungguhan (wkhtmltopdf), unduhan lampiran dari tombol ekspor di browser, cron, impor ke Coretax.

### Checklist uji manual (browser)
- [ ] Menu Akuntansi ▸ Pajak Indonesia tampil untuk Akuntan Pajak; *Konfigurasi* hanya untuk Administrator Pajak.
- [ ] Form mitra: kolom NIK/NPWP/NITKU tampil di bawah NPWP; validasi NIK 16 digit.
- [ ] Form tagihan vendor: kolom *Objek Pajak PPh* hanya pada tagihan vendor; tab *Pajak (Indonesia)*; posting memunculkan bukti potong; sisa tagihan berkurang.
- [ ] Bukti potong: Terbitkan → nomor berurutan; Cetak PDF terbaca & rapi; Batalkan membuka kembali sisa tagihan.
- [ ] Masa PPN: Hitung Ulang, daftar faktur, badge status, Tutup (konfirmasi), jurnal penutup benar, Buka Kembali, tombol Ekspor XLSX/CSV mengunduh.
- [ ] Wizard Laporan PPh: empat tombol bekerja; PDF rekap.
- [ ] Gerbang Persetujuan `Masa PPN` diaktifkan → tombol Tutup diblokir sampai disetujui.
- [ ] Form pajak (`account.tax`): kolom *Peran dalam Rekap PPN* tampil.
