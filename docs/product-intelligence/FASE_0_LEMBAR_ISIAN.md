# Fase 0 — Lembar Isian (Product Intelligence)

> **Penting — kapan lembar ini dibutuhkan:** isian di sini **bukan syarat untuk mulai membangun**. Sistem dibangun dengan peran sebagai *grup hak akses* dan matriks/kebijakan sebagai *data kosong yang dapat diisi lewat layar admin*; nama orang dan angka dapat diisi **kapan saja**, termasuk setelah modul jadi. Yang membuat isian ini penting adalah **go-live**: sebelum aturan "tidak boleh menawarkan" benar-benar **memblokir**, matriks persetujuan, peran penyetuju, dan kebijakan kategori harus terisi. Selama belum terisi, sistem berjalan dalam **mode pengamatan** (hanya mencatat apa yang akan diblokir, tidak menghalangi siapa pun) — sesuai keputusan DK-23.
>
> | Kapan dibutuhkan | Bagian |
> |---|---|
> | **Sebelum membangun** | tidak ada (keputusan arah sudah final; hanya perlu persetujuan blueprint) |
> | **Sebelum mode peringatan/blokir diaktifkan (go-live penegakan)** | B (peran & pemilik), C (matriks persetujuan), D (kategori & kebijakan), E1–E4, F4–F8 |
> | **Sebelum modul terkait dipakai** | G (kanal/lead) saat Inquiry dipakai · H (kurs/biaya) saat Sourcing · I (website/analitik) saat Konten · J (profil data) saat migrasi produk lama · K (baseline) kapan saja |
> | **Boleh diisi bertahap, diubah kapan saja** | semuanya — disimpan sebagai data, bukan kode |
>
> Cara mengisi: ganti `____` dengan jawaban; centang `[x]` pada pilihan. Kolom **Saran awal** hanyalah usulan yang boleh Anda terima atau ubah. Tulisan **(WAJIB)** di bawah berarti "wajib sebelum penegakan diaktifkan", **bukan** sebelum pembangunan.
> Rujukan: [Master Blueprint §12](PRODUCT_INTELLIGENCE_MASTER_BLUEPRINT.md) · [Roadmap §3 Fase 0 & §8](PRODUCT_INTELLIGENCE_IMPLEMENTATION_ROADMAP.md).

**Diisi oleh:** ____________  **Tanggal:** ____________  **Peninjau:** ____________

---

## A. Konfigurasi dasar
| # | Item | Isian | Saran awal |
|---|---|---|---|
| A1 | Zona waktu perusahaan (DK-21) | [x] WIB — Asia/Jakarta (sudah Anda pilih) | Konfigurasi diubah setelah blueprint disetujui |
| A2 | Nama perusahaan/entitas yang memakai ekosistem ini | ____ | satu perusahaan aktif (DK-15) |
| A3 | Mata uang dasar & mata uang asing yang dipakai | Dasar: ____ · Asing: ____ (mis. USD, EUR, CNY, SGD) | IDR dasar |
| A4 | Hari & jam kerja (untuk SLA & pengingat) | ____ | Senin–Jumat 08.00–17.00 WIB |
| A5 | Alamat email pengirim notifikasi | ____ | surel perusahaan yang sudah ada |

## B. Peran dan pemilik **(WAJIB sebelum go-live penegakan)**
Tulis **nama orang** (dan penggantinya) untuk setiap peran. Satu orang boleh memegang beberapa peran kecuali dilarang aturan pemisahan tugas (kolom terakhir).
| Peran | Tanggung jawab singkat | Nama utama | Pengganti | Catatan pemisahan tugas |
|---|---|---|---|---|
| Product Admin / Master Data | mengaktifkan/menghentikan produk, data master | ____ | ____ | tidak menyetujui permintaannya sendiri |
| Technical Specialist | verifikasi & persetujuan teknis | ____ | ____ | ≠ pencari kandidat |
| Purchasing (verifikator pemasok) | discovery, pemasok, kutipan | ____ | ____ | |
| Purchasing Manager | persetujuan pemasok/biaya kecil | ____ | ____ | |
| Finance (penyetuju biaya) | persetujuan biaya, kurs | ____ | ____ | di atas ambang ≠ penyetuju harga jual |
| Pricing Approver | persetujuan harga jual & margin | ____ | ____ | di atas ambang ≠ penyetuju biaya |
| Override Approver | menyetujui pengecualian kelayakan | ____ | ____ | pemohon ≠ penyetuju; Administrator **tidak** otomatis |
| Governance Admin | mengelola kebijakan kelayakan & matriks | ____ | ____ | tidak otomatis boleh override |
| Marketing/Sales Manager | PIC inquiry, escalasi | ____ | ____ | |
| Markom Manager (Creative Approver) | persetujuan kreatif | ____ | ____ | pembuat ≠ penyetuju |
| Content Reviewer / Web Manager | persetujuan publikasi, registri website | ____ | ____ | penulis ≠ penyetuju |
| Pemilik proses PI (eskalasi akhir) | keputusan akhir bila macet | ____ | ____ | |

## C. Matriks persetujuan **(WAJIB sebelum go-live penegakan — DK-07, DK-22)**
Penegakan tidak diaktifkan sebelum tabel C1–C3 terisi; membangun modulnya tidak menunggu ini. Angka boleh diubah belakangan.

### C1. Persetujuan Harga Jual (Selling Price Approval)
Penyetuju ditentukan oleh **margin** dan **nilai transaksi** (per baris penawaran atau total versi — pilih satu: [ ] per unit/baris  [ ] total nilai potensial).
| Pita | Margin | Nilai | Penyetuju | Minimum persetujuan |
|---|---|---|---|---:|
| 1 | ≥ ____ % | < Rp ____ | ____ | ____ |
| 2 | ____ – ____ % | Rp ____ – ____ | ____ | ____ |
| 3 | < ____ % **atau** | > Rp ____ | ____ | ____ |
*Saran awal:* margin ≥25% & nilai <Rp50 jt → Sales Manager; 15–25% atau Rp50–250 jt → Pricing Approver; <15% atau >Rp250 jt → Direksi.
**Lantai margin** (di bawah ini harga tidak boleh dipakai tanpa persetujuan khusus): ____ %

### C2. Persetujuan Biaya (Cost Approval)
| Pita nilai biaya | Penyetuju | Minimum |
|---|---|---:|
| < Rp ____ | ____ | ____ |
| Rp ____ – ____ | ____ | ____ |
| > Rp ____ | ____ | ____ |

### C3. Persetujuan lainnya
| Jenis | Penyetuju | Berlaku bila (kategori/nilai/risiko) | Batas waktu (SLA) |
|---|---|---|---|
| Supplier Approval | ____ | ____ | ____ hari kerja |
| Technical Approval | ____ | ____ | ____ hari kerja |
| Product Activation | ____ | ____ | ____ hari kerja |
| Creative Approval | ____ | ____ | ____ hari kerja |
| Publication Approval | ____ | ____ | ____ hari kerja |
| Override Eligibility | ____ | ____ | ____ hari kerja |
**Ambang pemisahan tugas (DK-22):** di atas nilai Rp ____ penyetuju Biaya dan Harga Jual **wajib dua orang berbeda**. (Saran: sama dengan batas pita 2 di C1.)
**Eskalasi bila penyetuju tidak merespons:** setelah ____ hari → atasan; setelah ____ hari → pemilik proses.

## D. Kategori produk dan kebijakan kelayakan **(WAJIB sebelum go-live, minimal kategori pilot — DK-05)**
Daftarkan kategori produk (mulai dari 2–3 kategori **pilot**). Untuk tiap kategori, tentukan tindakan sistem bila persyaratan tidak terpenuhi: **B** = blokir, **P** = peringatan (Bersyarat), **—** = abaikan.
> Persyaratan **terkunci** (tidak dapat diturunkan): produk aktif, tidak diblokir, verifikasi teknis, persetujuan komersial, harga jual & penawaran produk berlaku, ketentuan khusus, lantai margin.
| Kategori | Jenis (barang/jasa/langganan) | Kutipan pemasok kedaluwarsa (R07) | Biaya kedaluwarsa (R08) | Garansi wajib? (R09) | Dokumen wajib (R10) — sebutkan | Stok belum terkonfirmasi (R11) | Lead time belum terkonfirmasi (R12) |
|---|---|---|---|---|---|---|---|
| ____ | ____ | [ ]B [ ]P [ ]— | [ ]B [ ]P [ ]— | [ ]Ya [ ]Tidak | ____ (B/P) | [ ]B [ ]P [ ]— | [ ]B [ ]P [ ]— |
| ____ | ____ | [ ]B [ ]P [ ]— | [ ]B [ ]P [ ]— | [ ]Ya [ ]Tidak | ____ (B/P) | [ ]B [ ]P [ ]— | [ ]B [ ]P [ ]— |
| ____ | ____ | [ ]B [ ]P [ ]— | [ ]B [ ]P [ ]— | [ ]Ya [ ]Tidak | ____ (B/P) | [ ]B [ ]P [ ]— | [ ]B [ ]P [ ]— |
*Saran awal (sudah Anda setujui di DK-05, DK-17):* R07 = P; R08 = P; R11/R12 = P (klausa "subject to availability"/"estimasi dapat berubah"); R09 & R10 ditentukan per kategori.
**Masa berlaku bawaan** per jenis (untuk mengisi formulir lebih cepat):
| Jenis validitas | Bawaan lama berlaku |
|---|---|
| Penawaran produk (offer) | ____ hari (saran 30) |
| Harga jual | ____ hari (saran 30; ≤ masa berlaku penawaran) |
| Kutipan pemasok | mengikuti dokumen pemasok |
| Konfirmasi stok/ketersediaan | ____ hari (saran 7) |
| Konfirmasi lead time | ____ hari (saran 14) |
**Pengingat kedaluwarsa** (bawaan H-30, H-14, H-7, H-1): [ ] terima  [ ] ubah menjadi: ____

## E. Ambang dan aturan angka
| # | Item | Isian | Saran awal |
|---|---|---|---|
| E1 | Dampak perubahan biaya pemasok pada penawaran terbuka (DK-09): kenaikan biaya **di atas** ini → **wajib amandemen** | ____ % | 5% |
| E2 | Kenaikan biaya di bawah ambang → hanya **ditinjau** Sales | [x] ya (sesuai jawaban Anda) | |
| E3 | Margin yang menyebabkan wajib amandemen (di bawah lantai margin) | ____ % | = lantai margin C1 |
| E4 | Drift kurs yang memicu peringatan revalidasi biaya (DK-12) | ____ % dari kurs asumsi | 3% |
| E5 | Jumlah putaran revisi kreatif sebelum eskalasi | ____ putaran | 3 |
| E6 | Umur data yang membuat produk masuk daftar "perlu revalidasi" walau belum kedaluwarsa | ____ hari | 90 |
| E7 | Lama pengecualian (override) berlaku | ____ hari / [ ] sekali pakai | sekali pakai atau 7 hari |
| E8 | Batas nilai maksimal satu pengecualian | Rp ____ | ____ |
| E9 | Target waktu: inquiry baru dicocokkan | ____ jam kerja | 4 |
| E10 | Target waktu: discovery selesai | ____ hari kerja | 5 |

## F. Kebijakan transisi (DK-14, DK-23)
| # | Pertanyaan | Isian |
|---|---|---|
| F1 | Produk lama: penawaran **Bersyarat sementara** berlaku sampai tanggal | ____ (saran: 90 hari sejak aktif) |
| F2 | Klausa yang tertulis pada penawaran produk lama | ____ (saran: "Harga akan dikonfirmasi saat pemesanan") |
| F3 | Urutan validasi produk lama | [ ] paling sering ditawarkan lebih dulu  [ ] per kategori  [ ] lainnya: ____ |
| F4 | Kategori **pertama** yang diaktifkan penegakannya (setelah mode pengamatan) | ____ |
| F5 | Lama mode **pengamatan** sebelum **peringatan** | ____ minggu (saran 4) |
| F6 | Lama mode **peringatan** sebelum **blokir** | ____ minggu (saran 4) |
| F7 | Faktur manual (tanpa pesanan penjualan) yang memuat produk tak layak | [ ] hanya peringatan  [ ] diblokir |
| F8 | Pembelian (PO) memakai kutipan pemasok kedaluwarsa | [ ] hanya peringatan  [ ] diblokir |

## G. Inquiry, kanal, dan lead (DK-01, DK-19)
| # | Item | Isian |
|---|---|---|
| G1 | Kanal inquiry yang dipakai sehari-hari (centang; tambah bila perlu) | [ ] Email  [ ] Telepon/tatap muka  [ ] Formulir web  [ ] WhatsApp (manual)  [ ] Pameran/event  [ ] Lainnya: ____ |
| G2 | **Konfirmasi asumsi kerja:** inquiry asal pelanggan wajib punya lead; bila Marketing mencatat tanpa lead, sistem membuat lead otomatis (setelah cek duplikat pelanggan) | [ ] Setuju  [ ] Tidak, alasan: ____ |
| G3 | Tim/departemen yang boleh membuat inquiry **internal** | ____ |
| G4 | Prioritas inquiry: tingkat yang dipakai | [ ] Rendah/Sedang/Tinggi  [ ] lainnya: ____ |
| G5 | Siapa PIC bawaan bila tak ada penugasan otomatis | ____ |

## H. Pemasok, biaya, dan impor (DK-12, DK-13)
| # | Item | Isian |
|---|---|---|
| H1 | Siapa yang memperbarui tabel kurs & seberapa sering | ____ / ____ (saran: Finance, mingguan) |
| H2 | Komponen biaya mendarat yang dipakai awal (centang) | [ ] Harga beli  [ ] Freight  [ ] Bea masuk  [ ] Asuransi  [ ] Biaya lokal  [ ] Lainnya: ____ |
| H3 | PPN impor & PPh 22 dirinci pada Fase 3 bersama Finance | [ ] Setuju  [ ] Mulai lebih awal: ____ |
| H4 | Kriteria verifikasi pemasok baru (daftar singkat) | ____ (mis. legalitas, otorisasi merek, referensi, risiko) |
| H5 | Jumlah pemasok/produk aktif perkiraan | Pemasok: ____ · Produk: ____ |

## I. Website, konten, dan data performa (DK-10, DK-11)
**Daftar website perusahaan** (satu baris per situs):
| Nama | URL dasar | Platform (WordPress / Odoo Website / lain) | Pengelola | Bahasa |
|---|---|---|---|---|
| ____ | https://____ | ____ | ____ | ____ |
| ____ | https://____ | ____ | ____ | ____ |
| ____ | https://____ | ____ | ____ | ____ |
**Akses data performa:**
| Sumber | Tersedia? | Pemilik akses | Catatan |
|---|---|---|---|
| Google Search Console | [ ] Ya [ ] Tidak | ____ | ____ |
| Google Analytics | [ ] Ya [ ] Tidak | ____ | ____ |
**Kebijakan konten:** lama konten dianggap **usang** bila sumbernya tak berubah (hari): ____ (saran 180) · Pemeriksaan tautan setiap ____ hari (saran 7).
**Aset kreatif (DK-16, tidak diwajibkan):** [ ] tetap catat hak guna bila diketahui  [ ] abaikan sepenuhnya.

## J. Data produk saat ini (untuk profil data Fase 0)
| # | Pertanyaan | Isian |
|---|---|---|
| J1 | Di mana data produk resmi saat ini disimpan? | [ ] database ClickERP produksi  [ ] spreadsheet  [ ] sistem lain: ____ |
| J2 | Perkiraan jumlah produk aktif | ____ |
| J3 | Apakah ada produk dengan harga/kutipan pemasok yang sudah bertanggal berlaku? | [ ] Ya, perkiraan ____ item  [ ] Tidak  [ ] Tidak tahu |
| J4 | Kategori produk yang paling sering ditawarkan (5 teratas) | 1.____ 2.____ 3.____ 4.____ 5.____ |
| J5 | Apakah ada produk yang **tidak boleh** ditawarkan sekarang (recall/diblokir) | ____ |
| J6 | Siapa yang dapat memberi akses baca ke data produksi untuk profil data (hanya-baca)? | ____ |
*Catatan:* profil data produksi **tidak dijalankan** sebelum Anda mengizinkan akses (dev berisi data demo).

## K. Kriteria keberhasilan dan baseline (Blueprint §11)
| Metrik | Kondisi saat ini (perkiraan) | Target 6 bulan setelah Fase 1 |
|---|---|---|
| Penawaran terbit dengan data komersial kedaluwarsa | ____ per bulan (bila tahu) | **0** |
| Waktu dari "kutipan mendekati habis" sampai versi baru aktif | ____ hari | ≤ ____ hari |
| Inquiry dicocokkan dalam target waktu | ____ % | ≥ ____ % |
| Produk aktif dengan dossier lengkap | ____ % | ≥ ____ % |

## L. Ringkasan keputusan yang sudah final (hanya untuk pengingat — tidak perlu diisi)
DK-01 Inquiry model terpisah (asal pelanggan/internal; lead tetap pintu masuk) · DK-02 kandidat = produk berstatus `candidate` · DK-03 harga jual dari Versi Penawaran · DK-04 akhir hari inklusif · DK-05 kutipan kedaluwarsa = peringatan · DK-06 override peran khusus · DK-08 penawaran terbit dihormati · DK-10 WordPress+Odoo+lain · DK-11 Search Console+Analytics · DK-12 kurs manual · DK-13 biaya impor bertahap · DK-14 produk lama aktif+bersyarat · DK-15 satu perusahaan siap multi · DK-16 hak guna tidak wajib · DK-17 subject to availability boleh · DK-18 retensi permanen+anonimisasi · DK-19 kanal netral · DK-20 jasa & langganan sejak awal · DK-21 WIB · DK-22 SoD di atas ambang · DK-23 peluncuran bertahap.

## M. Persetujuan Fase 0
| | Nama | Tanda tangan / konfirmasi | Tanggal |
|---|---|---|---|
| Pemilik proses | ____ | ____ | ____ |
| Manajemen (matriks C) | ____ | ____ | ____ |
| Finance (C2, E4, H) | ____ | ____ | ____ |
| Purchasing (D, H) | ____ | ____ | ____ |
| Web Manager (I) | ____ | ____ | ____ |

**Setelah lembar ini terisi**, langkah berikutnya: (1) atur zona waktu WIB, (2) profil data produk (hanya-baca, setelah izin J6), (3) memasukkan matriks & kebijakan sebagai data awal saat Fase 1, (4) mulai Fase 1 hanya setelah blueprint disetujui.
