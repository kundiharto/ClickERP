# Product Intelligence — Sourcing, Verifikasi & Biaya (Fase 3)

Modul: `clickerp_pi_sourcing` (bergantung pada `clickerp_pi_core`, `purchase`, `purchase_stock`, `clickerp_partner_dedupe`, `clickerp_documents`; **tidak** bergantung pada `clickerp_pi_inquiry` — hubungan keduanya lewat peristiwa domain).
Rujukan: `docs/product-intelligence/` (Roadmap Fase 3, Data Architecture §4.3–4.5 & §4.11–4.12, Workflow Tahap C). Dokumen ini mencatat apa yang **benar-benar dibangun**; perbedaan dari blueprint ada di §6.

## 1. Yang dibangun
| Area | Isi |
|---|---|
| Profil pemasok | `pi.supplier.profile` per kontak: peran (pemasok/distributor/agen/penjual resmi), merek yang resmi dilayani, tingkat risiko, status persetujuan `Draf → Ditinjau → Disetujui / Ditangguhkan / Ditolak`, deteksi kontak mirip (memakai `clickerp_partner_dedupe`), **kinerja dihitung** (tepat waktu dari penerimaan 12 bulan, lulus mutu bila `clickerp_quality` terpasang, harga sesuai kutipan) |
| Kutipan pemasok | `pi.supplier.quotation` + baris: satu produk boleh punya banyak pemasok dan banyak kutipan berbeda masa berlaku; harga bertingkat = beberapa baris dengan jumlah minimal berbeda; revisi = rekaman baru (`Buat Revisi`), kutipan terverifikasi terkunci; masa berlaku memakai mesin `pi.validity` (jenis `supplier_quotation`), batas akhir eksklusif, zona waktu perusahaan |
| Sinkron harga beli | Kutipan terverifikasi menulis `product.supplierinfo` (tanggal mulai/akhir = masa berlaku). Ditarik/digantikan → baris harga beli **dihapus**; kadaluwarsa → tanggal akhir sudah lewat sehingga Odoo tidak memakainya. Harga beli bersumber PI **dilindungi** (tidak dapat diubah langsung) |
| Analisis biaya | `pi.cost.analysis` + komponen: kurs (tabel kurs Odoo atau **manual dengan alasan**, DK-12), freight, asuransi, bea masuk, cukai, PPN impor, PPh 22, biaya lokal, lainnya; dasar hitung nominal/per unit/% barang/% CIF/% nilai impor. Hasil: biaya mendarat total & per unit (dasar versi penawaran) dan kas keluar (termasuk pajak yang dapat dikreditkan). Rincian **bertahap** (DK-13): Dasar → Standar → Impor lengkap; komponen pajak berlabel **asumsi** sampai Finance menghilangkan label |
| Persetujuan biaya | Finance menyetujui (pemohon ≠ penyetuju, persetujuan paksa tidak berlaku), dicatat di `pi.decision`; tidak dapat diubah setelah diajukan. Pemisahan tugas **Biaya ↔ Harga**: penyetuju biaya tidak boleh menyetujui harga jual versi yang memakai biaya itu (batas nilai dapat diatur) |
| Jembatan ke versi penawaran | Dari analisis biaya yang disetujui: **Pakai di Versi Penawaran** membuat versi draf (biaya mendarat, pemasok, garansi, lead time) lengkap dengan masa berlaku kutipan/biaya/lead time. Versi tidak dapat diajukan bila analisisnya belum disetujui atau dasarnya berubah |
| Perubahan dasar biaya | Revisi kutipan dengan harga berbeda, kutipan ditarik, atau kurs bergeser melewati ambang → peristiwa `pi.cost.changed` → analisis ditandai "dasar berubah", versi penawaran yang memakainya diminta revalidasi (tugas). Kutipan ditarik → masa berlaku kutipan pada versi dicabut sehingga R07 terpicu |
| Discovery | `pi.discovery.request` menerima peristiwa `pi.discovery.requested` dari Inquiry (permintaan serupa **digabung**, tenggat = deadline − 3 hari), kandidat & **perbandingan** (harga mendarat, lead time, garansi, MOQ, status & kinerja pemasok, hasil verifikasi teknis, kecocokan spesifikasi; sel terbaik berwarna hijau), verifikasi teknis per kandidat (kandidat yang gagal ditolak otomatis), penyelesaian mengirim `pi.discovery.resolved` sehingga baris Inquiry dicocokkan ulang atau ditandai tidak bisa dipenuhi |
| Verifikasi | `pi.verification` diperluas dengan jenis **Pemasok** (diputuskan Purchasing) dan **Komersial** (diputuskan Finance), daftar periksa bawaan yang dapat diubah, butir wajib harus diperiksa, lulus bersyarat wajib catatan; evaluasi komersial yang gagal menghalangi "Setujui Produk". Verifikasi pemasok gagal → pemasok Ditolak |
| Ekstraksi AI | "Ekstrak dengan AI" menyusun baris **draf** dari teks kutipan yang ditempel; baris bertanda kuning dan kutipan **tidak dapat diverifikasi** sebelum tiap baris dicentang "Sudah Saya Periksa" |
| Kutipan menjadi order | **Buat Permintaan Pembelian** di kutipan yang masih berlaku membuat draf berisi pemasok, mata uang, termin, barang, jumlah terkecil yang diterima, harga, dan lama kirim. Selama drafnya belum dikonfirmasi, tombol itu membuka draf yang sama. Barang yang belum boleh dibeli disebut di atas order |
| Penawaran pelanggan | Revisi kutipan yang menaikkan harga beli menandai penawaran pelanggan yang masih terbuka, tanpa angka modal. Rinciannya di [Barang mundur dan modal naik](modul/penjualan-layanan.md#barang-mundur-dan-modal-naik) |
| Pesan ulang stok | **Pembelian ▸ Order ▸ Perlu Dipesan Ulang** menampilkan barang di bawah batas minimum. Staf Pembelian membuat drafnya sejumlah saran; batas stok dan pemasok bawaan tetap diatur pengelola stok. Bisa dimatikan di **Pengaturan ▸ Pembelian** |
| Pembelian | Konfirmasi PO ke pemasok yang kutipannya sudah tidak berlaku mencatat **peringatan** di pesan PO (DK-05: peringatan, bukan blokir) |
| Minimal pesan (MOQ) di order | Jumlah di bawah MOQ kutipan yang masih berlaku memunculkan peringatan di formulir order dan tercatat saat dikonfirmasi. Barang yang sama di beberapa baris dijumlahkan dulu, dan konfirmasinya tidak ditahan |
| Status pemasok di order | Order ke pemasok **Ditangguhkan** atau **Ditolak** selalu ditahan. Yang belum disetujui atau belum punya profil mengikuti Pengaturan Sourcing: peringatan, minta izin Manajer Pembelian untuk order itu, atau ditolak. Statusnya tampil di formulir order sejak pemasok dipilih. Diperiksa saat dikonfirmasi, disetujui, diimpor, dan saat pemasok order yang sudah dikonfirmasi diganti |
| Insight | kutipan segera berakhir, discovery lewat tenggat, analisis biaya perlu dibuat ulang, kutipan dari pemasok belum disetujui |
| Peran & izin | memakai grup `pi_core`: Purchasing (kutipan, analisis, discovery, verifikasi pemasok), Finance (persetujuan biaya, evaluasi komersial, pengaturan), Manajer Purchasing Odoo (persetujuan pemasok), Verifikator Teknis, Penyetuju Harga. **Sales tidak dapat membaca** profil, kutipan, biaya, kandidat, maupun sumber biaya versi penawaran; Sales hanya melihat status Discovery. Semua model punya `company_id` + aturan perusahaan (DK-15). Daftar tolak AI mencakup semua model baru |

## 2. Menjalankan
- Pasang `clickerp_pi_sourcing` (otomatis ikut bila memasang `clickerp_roles`). Tidak ada data lama yang diubah.
- **Pengaturan Sourcing** (menu *Sourcing ▸ Pengaturan Sourcing*, untuk Finance dan Admin Tata Kelola):
  | Pengaturan | Bawaan | Arti |
  |---|---|---|
  | Order ke pemasok yang belum disetujui | Peringatkan saja | Minta izin Manajer Pembelian = izin per order; Tolak = tidak bisa dikonfirmasi. Peringatan baru tampil setelah ada pemasok yang disetujui |
  | Tolak kutipan dari pemasok belum disetujui | mati | mati = hanya peringatan; hidup = verifikasi kutipan ditolak bila pemasok belum Disetujui |
  | Ambang selisih kurs (%) | 0 (tidak diperiksa) | **Finance wajib menetapkan** (DK-12). Lewat ambang → versi penawaran diminta revalidasi |
  | Batas nilai pemisahan Biaya ↔ Harga | 0 (selalu) | harga jual di bawah nilai ini boleh disetujui orang yang sama dengan penyetuju biaya |
  | Tarif PPN impor / PPh 22 usulan | 11 / 2,5 | hanya usulan awal pada komponen; tetap berlabel asumsi |
- **Kurs**: tabel kurs terisi lewat [Kurs Otomatis](modul/keuangan.md#kurs-otomatis) atau diisi Finance. Tabel ini memakai kurs bertanggal **sebelum** tanggal acuan; bila tak ada kurs sampai tanggal itu, analisis menampilkan peringatan dan tidak dapat diajukan.
- Penyetuju pemasok: anggota grup Purchase **Manajer**; penyetuju biaya: anggota **PI — Finance**; selain pemohon, cukup satu. Matriks persetujuan berjenjang (DK-07) belum diisi.
- Mode penegakan (`observe/warn/enforce`) tetap milik `pi_core`; modul ini tidak mengubahnya.

## 3. Alur singkat
1. Purchasing: *Sourcing ▸ Profil Pemasok* → **Mulai Tinjauan** → isi daftar periksa (**Buka Verifikasi**) → **Nyatakan Lulus** → **Ajukan Persetujuan**; Manajer Purchasing menyetujui.
2. *Sourcing ▸ Kutipan Pemasok* → Baru → isi baris harga (atau **Ekstrak dengan AI**) → **Verifikasi**. Harga beli Odoo terbentuk. Saat memesan, klik **Buat Permintaan Pembelian**.
3. *Sourcing ▸ Analisis Biaya* (atau tombol di kutipan) → pilih baris kutipan, kurs, komponen → **Ajukan ke Finance**; Finance menyetujui.
4. **Pakai di Versi Penawaran** → versi draf → tambahkan ketersediaan → **Ajukan Persetujuan** (Penyetuju Harga lain).
5. Dari Inquiry: **Minta Discovery** pada baris tanpa produk → *Sourcing ▸ Permintaan Discovery* → **Mulai Cari** → **Buat Kandidat** (langsung masuk ke daftar) → catat kutipan+analisis → **Kandidat Ditemukan** → **Mulai Verifikasi Teknis** → **Pilih** + isi **Hasil** → **Selesaikan**; PIC tiap Inquiry asal mendapat satu aktivitas, juga bila produknya tidak ditemukan.

## 4. Uji otomatis
Tag `clickerp_pi_sourcing` (45 tes: kutipan, sinkron harga beli, batas waktu eksklusif, cron, revisi & dampak biaya, kunci, gerbang pemasok, ekstraksi AI dengan AI ditiru, peringatan PO; biaya deterministik termasuk kasus kurs berubah, kurs tabel Odoo & peringatan tanpa kurs, persetujuan Finance, pemisahan Biaya↔Harga, jembatan versi, dasar berubah, selisih kurs; verifikasi pemasok/komersial; discovery & penggabungan; keamanan: Sales tidak membaca, daftar tolak AI, DAG modul, aturan perusahaan, pengaturan) dan `test_pi_sourcing_e2e` (tag `clickerp_roles`: Inquiry → Discovery → kutipan → biaya → verifikasi → kembali ke Inquiry memakai paket peran).
Hasil pada §8.

## 5. Daftar uji manual UI
Jalankan sebagai pengguna berperan sesuai. Konsol peramban harus bebas galat merah (galat pendaftaran service worker pada port uji dapat diabaikan).

| # | Langkah | Yang harus terlihat |
|---|---|---|
| 1 | Menu **Produk Intelijen ▸ Sourcing** | Permintaan Discovery · Kutipan Pemasok · Harga Beli per Produk · Analisis Biaya · Profil Pemasok · Pengaturan Sourcing |
| 2 | *Profil Pemasok* (kosong) | "Belum ada profil pemasok" + langkah pertama |
| 3 | Profil baru → pilih kontak → simpan | banner "Pemasok belum ditinjau…"; **Mulai Tinjauan** berdenyut; kolom Peran/Merek disorot |
| 4 | **Mulai Tinjauan** → muat ulang | banner "Tinjauan berjalan…", tombol **Buka Verifikasi** berdenyut |
| 5 | **Buka Verifikasi** → **Nyatakan Lulus** tanpa mengisi butir | dialog "Masih ada 4 butir wajib yang belum diperiksa…" |
| 6 | Kutipan baru (pemasok belum disetujui) | peringatan kuning "Pemasok belum berstatus Disetujui…" |
| 7 | Kutipan ber-baris → **Verifikasi** | status menjadi **Berlaku**; tombol Analisis Biaya/Buat Revisi/Tarik muncul; masa berlaku "sampai … 23:59 WIB" |
| 8 | Analisis Biaya baru → pilih baris kutipan | kurs terisi dari tabel Odoo ("Tabel kurs Odoo per …"); tambah komponen freight 200 EUR → nilai "3.500.000" muncul seketika; tab Hasil menampilkan nilai barang, CIF, biaya mendarat/unit |
| 9 | **Ajukan ke Finance** pada analisis dengan kutipan belum diverifikasi | dialog "Kutipan sumber belum diverifikasi…" |
| 10 | Inquiry → **Minta Discovery** | Discovery baru berasal dari Inquiry; tenggat = deadline − 3 hari |
| 11 | Discovery berkandidat → tab Kandidat & Perbandingan | termurah/tercepat/garansi terlama berwarna hijau; **Mulai Verifikasi Teknis** membuat verifikasi "Menunggu" |
| 12 | Kanban Permintaan Discovery | kolom menurut status, kartu menampilkan jumlah inquiry & tenggat |
| 13 | Produk (kandidat) | tombol **Evaluasi Komersial** di header; tombol pintar "Kutipan Pemasok" (di menu "Selengkapnya" bila layar sempit) |
| 14 | *Sourcing ▸ Pengaturan Sourcing* | dialog enam pengaturan, tombol Simpan |

**Dijalankan 2026-12-22** pada DB dev baru (pengguna Administrator, peramban pane aplikasi, lebar ±1024): no. 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 (lewat RPC lalu dilihat di UI), 11, 12, 13 (tombol header; tombol pintar tidak diperiksa), 14 (dibuka; tombol Simpan tidak diklik). **Belum dijalankan di peramban:** persetujuan Finance/Manajer lewat layar Persetujuan (diuji server saja), "Pakai di Versi Penawaran", "Ekstrak dengan AI" (butuh kunci AI), peran selain Administrator, lebar ponsel, tema gelap.
Temuan (bukan dari modul ini, perilaku `clickerp_guide`): setelah mengklik tombol alur, status dan tombol langsung berubah tetapi **banner "Langkah Anda" baru berganti setelah halaman dimuat ulang**.

## 6. Perbedaan dari blueprint & asumsi kerja
| # | Hal | Penjelasan |
|---|---|---|
| 1 | `pi.verification` | Diperluas di `pi_core` (kolom `kind`, `product_tmpl_id` tidak lagi wajib di tingkat kolom tetapi wajib untuk jenis teknis/komersial lewat kendala) agar jenis Pemasok/Komersial tidak terhitung sebagai verifikasi teknis (R03). Perubahan kecil di `pi_core` dan `pi_inquiry` (peristiwa `pi.discovery.requested`, penangan `pi.discovery.resolved`) |
| 2 | Status kutipan | `state` tersimpan hanyalah **cache** (disegarkan cron 15 menit dan oleh peristiwa); semua keputusan memakai `effective_state` yang dihitung dari waktu. Kutipan ≤30 hari langsung berstatus *Segera Berakhir* (jadwal pengingat pertama 30 hari, sama seperti mesin validitas) |
| 3 | Kadaluwarsa kutipan | Baris `supplierinfo` tidak dihapus saat kadaluwarsa (tanggal akhirnya sudah lewat); hanya saat ditarik/digantikan |
| 4 | Persetujuan | Tanpa matriks (DK-07 belum diisi): penyetuju = semua anggota grup selain pemohon, cukup satu |
| 5 | SoD Biaya ↔ Harga | Berlaku selalu (batas nilai 0) sampai Finance mengisi batas |
| 6 | Pajak impor | Tarif bukan dibaca dari `clickerp_l10n_id_tax`; hanya usulan awal yang dapat diubah di pengaturan, selalu berlabel asumsi. Roadmap menyebut "rujukan" ke modul pajak: **belum dihubungkan** |
| 7 | Bangku Kerja Sourcing | Form/kanban/daftar standar dengan tab perbandingan (bukan dua panel Owl). Spesifikasi dibandingkan sebagai teks bebas karena atribut spesifikasi baru ada di Fase 4 |
| 8 | Kinerja pemasok | Tepat waktu memakai `date_deadline` bila ada, bila tidak `scheduled_date` (pendekatan). "Responsivitas" **tidak** dibangun. Akurasi harga membandingkan baris PO dengan kutipan yang berlaku saat itu (toleransi 2%) |
| 9 | Ekstraksi AI | Hanya dari **teks yang ditempel** (lampiran/PDF tidak dibaca otomatis); mencocokkan produk hanya lewat kode (`default_code`/nomor part) |
| 10 | Kurs | Tidak ada tarik kurs otomatis (DK-12). Kurs bertanggal tepat pada tanggal acuan tidak dipakai Odoo (hanya yang sebelumnya) |
| 11 | Peristiwa | `pi.supplier.quotation.received/verified/expiring/expired/superseded/withdrawn`, `pi.cost.changed`, `pi.cost.approved`, `pi.supplier.approved/suspended`, `pi.discovery.requested/resolved` dicatat di outbox; penangan bawaan hanya untuk kadaluwarsa, `pi.cost.changed`, verifikasi gagal, dan discovery |

## 7. Belum dibangun / belum terverifikasi
- **Belum dibangun:** `pi.quote.snapshot`/`pi.quote.impact` (dampak ke penawaran pelanggan terbuka — saat ini hanya tugas revalidasi versi), sinkron item pricelist dari versi, matriks persetujuan berjenjang, hubungan ke `clickerp_l10n_id_tax`, responsivitas pemasok, konektor ekstraksi dari lampiran/PDF, tab "Pemasok & Biaya" pada Product 360° (hanya tombol pintar), langganan pada analisis biaya (jasa memakai alur sama).
- **Belum diverifikasi:** konkurensi dua koneksi (kutipan expire vs. aktivasi versi), kinerja kutipan/analisis berjumlah besar, ekstraksi AI dengan penyedia nyata (diuji dengan AI ditiru), persetujuan lewat layar Persetujuan di peramban, multi-company dengan dua perusahaan aktif di UI, perhitungan kinerja pemasok dengan data transaksi nyata (diuji hanya tanpa data).
- **Keputusan pemilik yang masih menunggu isian:** ambang drift kurs (Finance), batas nilai pemisahan Biaya↔Harga, matriks persetujuan (DK-07), kebijakan gerbang pemasok (hidupkan setelah pemasok utama disetujui).

## 8. Hasil uji (2026-12-22)
- Pasang `clickerp_roles` (menarik semua modul PI, 179 modul) di **database kosong** dengan bahasa Indonesia: berhasil.
- Tes gabungan `clickerp_roles` + `clickerp_pi_core` + `clickerp_pi_inquiry` + `clickerp_pi_sourcing` + `clickerp_guide`: **205 tes, 0 gagal** (sourcing 45, core 51, inquiry 23, roles 71 termasuk E2E sourcing dan tes standar panduan, guide 13).
- Catatan: `clickerp_guide` · `TestEmptyHelp` gagal di master pada DB tanpa bahasa Indonesia (lihat dokumen Inti & Inquiry); lulus bila `--load-language=id_ID`.
- Perubahan pada `pi_core` (jenis verifikasi, akses `pi.verification`) dan `pi_inquiry` (peristiwa discovery) lulus tes kedua modul tersebut.
