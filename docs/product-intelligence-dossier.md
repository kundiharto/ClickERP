# Product Intelligence — Dossier & Product 360° (Fase 4)

Modul: `clickerp_pi_dossier` (bergantung pada `clickerp_pi_core` dan `clickerp_documents`; **tidak** bergantung pada Inquiry, Sourcing, maupun Knowledge — bagian yang membutuhkannya memeriksa keberadaan modulnya saat berjalan).
Rujukan: `docs/product-intelligence/` (Roadmap Fase 4, Data Architecture §4.14, UI/UX §6, Workflow "spesifikasi produk berubah"). Dokumen ini mencatat apa yang **benar-benar dibangun**; perbedaan dari blueprint ada di §6.

## 1. Yang dibangun
| Area | Isi |
|---|---|
| Atribut spesifikasi | `pi.spec.attribute` sebagai **data**: nama, kode, kelompok (umum / parameter ukur / kondisi operasi / fisik / kepatuhan), jenis nilai (angka, rentang min–maks, teks, pilihan, ya/tidak), satuan, kategori produk yang memakai (kategori induk berlaku untuk turunannya; kosong = semua), tanda **spesifikasi inti**, batas wajar opsional (menangkap salah ketik). Atribut yang sudah dipakai tidak dapat diganti jenisnya atau dihapus (arsipkan saja) |
| Spesifikasi produk | `pi.product.spec`: satu baris per (produk, atribut); nilai menurut jenis, **akurasi, resolusi, kondisi operasi**, sumber (datasheet/pemasok/uji) + rujukan, **verifikasi** oleh Verifikator Teknis. Mengubah nilai membatalkan verifikasi |
| Revisi spesifikasi | `pi_spec_revision` naik saat spesifikasi ditambah/diubah/dihapus **atau** identitas produk (merek/model/part/produsen/deskripsi) berubah. Tiap revisi: catatan keputusan `pi.decision` (jenis *Revisi Spesifikasi*), pesan di chatter produk, peristiwa `pi.spec.changed` |
| Penandaan dampak | Penangan peristiwa menandai **penawaran pelanggan yang masih terbuka** (draf/terkirim) yang memuat produk: `pi.spec.impact` + pesan di penawarannya. Satu penandaan terbuka per penawaran (revisi berikutnya memperbarui nomor revisi); hanya baris yang dibuat sebelum perubahan. Menu *Produk ▸ Dampak Perubahan Spesifikasi* |
| Relasi produk | `pi.product.relation`: aksesori, kompatibel, suku cadang, konsumabel, alternatif, pelengkap. Ditolak: produk terhadap dirinya, **lingkaran** pada aksesori/suku cadang/konsumabel (A→B→C→A, tiga jenis dihitung sebagai satu hierarki), pasangan terbalik untuk jenis dua arah (kompatibel/alternatif/pelengkap), duplikat (unik per dari+ke+jenis) |
| Aplikasi & FAQ | `pi.product.application` (kasus penggunaan, industri), `pi.product.faq` (+ tanda *Sudah Ditinjau*). Sumber pengetahuan untuk penawaran dan konten (Fase 6) |
| Dokumen produk | `pi.product.document.type` (dari `pi_core`) diperkaya: urutan, kode, kelompok, penjelasan/templat isi. Data awal: Datasheet, Manual, Sertifikat Kalibrasi, Sertifikat/Izin, Gambar Teknis (**tidak wajib bawaan**; Admin Produk memilih yang wajib per kategori). Dialog **Atur Masa Berlaku** pada dokumen (membuat/memperpanjang `pi.validity` jenis dokumen). Mesin R10 di inti tidak diubah |
| Skor dossier | `pi_dossier_score` (0–100, cache): identitas 20, spesifikasi inti terisi 35, spesifikasi terverifikasi 10, dokumen 20, aplikasi+FAQ 10, deskripsi penjualan 5. Tiap bagian menyebut **apa yang kurang**. Disegarkan saat data berubah, oleh cron harian, dan saat dokumen berakhir. Kategori tanpa atribut inti: 5 spesifikasi terisi dianggap cukup |
| R15 opsional | Parameter `clickerp_pi.dossier_enforce_core_specs` (bawaan **False**): bila hidup, spesifikasi inti yang belum terisi menjadi alasan R15 ("Spesifikasi inti belum lengkap: …"). Bawaan mati agar produk lama tidak mendadak bersyarat (DK-23) |
| Product 360° | Layanan agregasi **baca-saja** `pi.product.360` + komponen Owl (`clickerp_pi_product360`). Header: status master, kelayakan + sampai kapan, skor dossier, revisi spesifikasi, "Langkah Anda / Disarankan". Delapan tab dimuat malas: **Ringkasan, Teknis, Pemasok & Biaya, Komersial, Pemasaran, Digital, Operasional, Linimasa**. Dibuka dari tombol *Product 360°* di form produk dan dari *Produk ▸ Dossier Produk* |
| Peran | Memakai grup `pi_core`. Aturan perusahaan pada semua model baru (DK-15). Daftar tolak AI untuk semua model dan kolom baru |
| Insight | produk aktif berdossier < 50%; penawaran terbuka yang perlu diperiksa karena spesifikasi berubah |
| Data awal | 4 kategori percontohan (Instrumen Ukur ▸ Aliran Udara, Instrumen Ukur ▸ Detektor Gas, Pompa) dengan 12 atribut (7 inti), plus 4 atribut umum (catu daya, suhu operasi, IP, berat) |

### Isi tiap tab Product 360°
| Tab | Sumber (dibaca langsung, tidak disalin) | Catatan |
|---|---|---|
| Ringkasan | produk, `pi.commercial.service` (alasan R01–R15), `pi.dossier.service` | alasan kelayakan + langkah, rincian skor + yang kurang |
| Teknis | `pi.product.spec`, atribut inti yang belum diisi, `pi.product.relation` (dua arah), dokumen + masa berlaku, `pi.verification` | tombol *Kelola Spesifikasi/Relasi/Dokumen* |
| Pemasok & Biaya | `pi.supplier.quotation.line` (bila Sourcing terpasang), `product.supplierinfo` | **hanya dikirim ke grup biaya**; selain itu server menolak |
| Komersial | `pi.offer.version`, `pi.validity` (8 jenis → batang waktu dengan penanda "hari ini"), `pi.spec.impact` | kolom margin hanya untuk grup biaya |
| Pemasaran | aplikasi, FAQ | catatan: aset/konten belum ada (Fase 5–6) |
| Digital | — | catatan "belum tersedia" (Fase 6); tidak ada angka karangan |
| Operasional | `pi.inquiry.line` (bila Inquiry terpasang), `sale.order.line`, `project.task` | dibaca dengan hak pengguna sendiri (aturan perusahaan/akses berlaku) |
| Linimasa | `pi.decision`, pesan chatter, `clickerp.domain.event` | urut terbaru, maks. 100 baris |

## 2. Menjalankan
- Pasang `clickerp_pi_dossier` (otomatis ikut bila memasang `clickerp_roles`). Tidak ada data lama yang diubah; skor dossier awal dihitung saat pasang (maks. 2.000 produk, sisanya oleh cron harian).
- **Kategori percontohan** dan atributnya adalah data contoh (noupdate): ubah, arsipkan, atau tambah sendiri di *Konfigurasi ▸ Atribut Spesifikasi*. Tandai sedikit atribut sebagai **Spesifikasi Inti** — hanya yang benar-benar menentukan penawaran.
- Jenis dokumen wajib: *Konfigurasi ▸ Jenis Dokumen Produk* → centang **Wajib** dan pilih kategori. Dokumen diunggah di *Dokumen* (tautkan ke produk lewat tombol *Dokumen* di halaman produk, isi **Jenis Dokumen Produk**), lalu **Atur Masa Berlaku** bila jenisnya punya masa berlaku.
- Parameter sistem: `clickerp_pi.dossier_enforce_core_specs` (`False`). Mode penegakan tetap milik `pi_core` (`observe` bawaan).
- **Jangan** menghidupkan R15 spesifikasi inti sebelum atribut inti tiap kategori terisi untuk produk yang aktif.

## 3. Alur singkat
1. Admin Produk menetapkan atribut inti per kategori. Purchasing/Teknis membuka produk → tombol **Spesifikasi** → baris baru: pilih atribut, isi nilai, akurasi, resolusi, kondisi.
2. Verifikator Teknis membuka spesifikasi → **Verifikasi** (spesifikasi yang diubah kemudian kembali "Belum").
3. Purchasing mengisi **Relasi**, **Aplikasi**, **FAQ**; mengunggah datasheet/sertifikat dan mengatur masa berlakunya.
4. Siapa pun dengan peran PI: klik **Product 360°** untuk melihat gambaran penuh, apa yang menghambat kelayakan, dan apa yang kurang di dossier.
5. Saat spesifikasi direvisi: Sales/pemilik penawaran melihat pesan di penawaran terbuka dan daftar *Dampak Perubahan Spesifikasi* → periksa isi penawaran → **Sudah Diperiksa**.

## 4. Uji otomatis
Tag `clickerp_pi_dossier` (39 tes) + `test_pi_dossier_e2e` (tag `clickerp_roles`). Cakupan: atribut per kategori turunan, validasi nilai (min>maks, batas wajar, pilihan), unik per atribut, revisi naik/tidak naik, verifikasi batal saat nilai berubah, hanya Verifikator Teknis yang memverifikasi dan `verified` tidak dapat dipalsukan, Sales baca-saja, atribut terpakai terkunci; relasi (diri sendiri, lingkaran 3 produk, pasangan terbalik, duplikat, Sales baca-saja); skor (mengikuti isi, bagian verifikasi, penyebab ≤ 3, dokumen wajib → R10 lalu kedaluwarsa), dialog masa berlaku dokumen (buat + perpanjang), R15 opsional, cron; penandaan dampak (hanya penawaran terbuka, idempoten, banyak revisi → satu penandaan, penawaran yang dibuat sesudah revisi tidak ditandai, tidak dapat dipalsukan); 360° (tiap tab terbit, **membaca sumber dan tidak menyimpan salinan**, **tidak menulis apa pun**, Sales tidak menerima biaya/margin — termasuk uji teks angka biaya di seluruh jawaban —, pengguna non-PI ditolak, batang 8 masa berlaku, linimasa, kutipan Sourcing); Insight (dua aturan); keamanan (daftar tolak AI, aturan perusahaan untuk pengguna perusahaan lain, skor/revisi tidak dapat ditulis).

## 5. Daftar uji manual UI
Jalankan sebagai pengguna berperan sesuai. Konsol peramban harus bebas galat merah (galat pendaftaran service worker pada port uji dapat diabaikan).

| # | Langkah | Yang harus terlihat |
|---|---|---|
| 1 | *Produk Intelijen ▸ Produk ▸ Dossier Produk* | daftar produk dengan kolom Kelengkapan Dossier (bilah) dan tombol **Product 360°** per baris |
| 2 | Klik **Product 360°** | judul produk, lencana Status/Kelayakan/Dossier/Revisi, kartu "Langkah Anda / Disarankan", 8 tab (7 bagi Sales) |
| 3 | Tiap tab | Ringkasan: Identitas, alasan kelayakan, rincian skor · Teknis: spesifikasi (atribut inti kosong berlabel merah "Belum diisi"), relasi, dokumen · Komersial: versi, batang 8 masa berlaku dengan garis merah "hari ini", dampak · Pemasaran: aplikasi/FAQ · Digital & Pemasaran-aset: catatan "belum tersedia" |
| 4 | Form produk | tombol **Product 360°** di header; tombol pintar Spesifikasi/Relasi/Dokumen (di "Selengkapnya" bila sempit); tab *Product Intelligence* ▸ bagian **Dossier produk** dengan bilah skor |
| 5 | Tombol pintar **Spesifikasi** → baris baru | daftar editable; kolom nilai hanya muncul sesuai jenis atribut; nilai di luar batas wajar ditolak dengan penjelasan |
| 6 | Buka satu spesifikasi → **Verifikasi** (Verifikator Teknis) | dialog konfirmasi; setelahnya tombol berganti **Batalkan Verifikasi**, "Diverifikasi Oleh" terisi |
| 7 | Ubah nilai spesifikasi terverifikasi | verifikasi hilang; revisi spesifikasi produk naik; pesan "Revisi spesifikasi menjadi N" di chatter |
| 8 | Ada penawaran penjualan draf berisi produk, lalu ubah spesifikasi (tunggu cron ≤ 5 mnt) | *Dampak Perubahan Spesifikasi*: baris "Perlu Diperiksa"; pesan di penawaran; **Sudah Diperiksa** → daftar kosong berpanduan "Tidak ada penawaran yang perlu diperiksa" |
| 9 | Relasi: produk menjadi aksesori dirinya / membentuk lingkaran | galat yang menyebut nama produk dan rantainya |
| 10 | Dokumen produk bertipe Sertifikat Kalibrasi → **Atur Masa Berlaku** | dialog dengan penjelasan; setelah disimpan dokumen berstatus "Berlaku" di tab Teknis |
| 11 | Masuk sebagai Staf Penjualan → Product 360° | tidak ada tab Pemasok & Biaya; tab Komersial tanpa kolom Margin; harga jual/garansi/waktu kirim terlihat |
| 12 | *Konfigurasi ▸ Atribut Spesifikasi* | daftar atribut percontohan; form: jenis nilai mengatur bagian Pilihan/Batas wajar |

**Dijalankan 2026-12-22** pada DB uji baru (port 8070, peramban pane aplikasi, lebar ±1024), pengguna Administrator: no. 1, 2, 3, 4, 5 (daftar dibuka; baris baru tidak diisi lewat UI), 6, 8 (penawaran dibuat dan spesifikasi diubah lewat RPC, selebihnya di UI), 12 (tidak dibuka; hanya daftar atribut lewat tes). Pengguna Staf Penjualan (grup PI Penjualan saja): no. 2 dan 11 (tab Pemasok & Biaya tidak ada; pemanggilan langsung `get_tab('sourcing')` ditolak server; jawaban tab Komersial tidak memuat "Margin"). Konsol: hanya galat pendaftaran service worker.
**Belum dijalankan di peramban:** no. 7, 9, 10 (dialog masa berlaku diuji server saja), pengisian baris spesifikasi lewat UI, tema gelap, lebar ponsel, pengguna selain Administrator/Penjualan (Purchasing, Verifikator Teknis), dua perusahaan aktif.

## 6. Perbedaan dari blueprint & asumsi kerja
| # | Hal | Penjelasan / usulan koreksi dokumen |
|---|---|---|
| 1 | Satuan | Satuan adalah **teks pada definisi atribut** (`unit`), bukan relasi ke `uom.uom` seperti pada `unit_id` di Data Architecture §4.14: satuan ukur (m/s, ppm) tidak ada di UoM Odoo dan satuan ditetapkan per atribut supaya semua produk sebanding. Konversi satuan belum ada |
| 2 | Ketergantungan | Integration Matrix menyebut `clickerp_knowledge`; **tidak dipakai**. FAQ/aplikasi disimpan sendiri di dossier. Usul: hapus dari matriks atau hubungkan saat Fase 6 membutuhkan artikel |
| 3 | Product 360° tanpa tab Pemasok & Biaya untuk non-biaya | Tab dihilangkan dan server menolak pemanggilannya; bukan hanya disembunyikan |
| 4 | Bentuk 360° | Satu komponen Owl generik yang merender bagian-bagian (tabel, kv, batang waktu, catatan) dari jawaban server. Tombol tindakan membuka layar standar (spesifikasi, relasi, dokumen); belum ada edit sebaris di 360° |
| 5 | Sumber ide pengetahuan | Hanya FAQ + aplikasi; tanda *Sudah Ditinjau* belum dipakai oleh siapa pun (konten Fase 6 yang akan mensyaratkannya) |
| 6 | Penandaan "konten/aset" | **Aset dan katalog kini ditandai oleh `clickerp_pi_creative` (Fase 5)** lewat kontrak yang sama dan tabel `pi.spec.impact` ini; konten (Fase 6) belum ada. Kontraknya: peristiwa `pi.spec.changed` (payload `revision`, `reason`) — Fase 5–6 berlangganan dengan `@on_event`. Yang ditandai sekarang hanya **penawaran pelanggan terbuka** (`sale.order` draf/terkirim) |
| 7 | "Spesifikasi relevan" | Semua perubahan spesifikasi sebuah produk menandai semua penawaran terbukanya; belum ada pemetaan atribut → relevansi ("relevan" = produk yang sama) |
| 8 | R15 | Pemeriksaan inti tetap (merek/produsen atau deskripsi); pemeriksaan spesifikasi inti **opsional dan mati bawaan** (§1). Perubahan kecil di `pi_core`: R15 dipindah ke metode `_check_dossier_minimum` agar dapat diperluas |
| 9 | Nilai angka nol | Atribut berjenis Angka bernilai 0 dianggap **belum terisi** (batas nilai tunggal `0` tidak dapat dibedakan dari kosong). Rentang 0–100 tetap terisi |
| 10 | Skor | Bobot (20/35/10/20/10/5) adalah keputusan implementasi; Spec §15 hanya menyebut "persen field kunci terisi". Skor bukan syarat penegakan apa pun |
| 11 | Cakupan jasa/langganan (DK-20) | Dossier berlaku untuk semua `product.template` termasuk jasa dan langganan; atribut dipilih per kategori. Tidak ada atribut khusus layanan di data awal |
| 12 | Jenis dokumen | Tidak ada jenis yang wajib bawaan; kategori percontohan tidak mewajibkan dokumen apa pun |

## 7. Belum dibangun / belum terverifikasi
- **Belum dibangun:** grafik riwayat harga beli dan kinerja pemasok di tab Pemasok & Biaya; daftar website dan SEO (Fase 6); aset kreatif (Fase 5); penandaan konten/aset terhadap revisi spesifikasi (menunggu modulnya; kontrak peristiwa sudah ada); saran AI untuk relasi ("Tambah relasi" dengan usulan AI); impor spesifikasi dari datasheet/PDF; konversi satuan; relasi lintas perusahaan; pemetaan "spesifikasi relevan" per atribut; "Antrean Dossier" berurutan menurut urgensi; edit sebaris di Product 360°; atribut khusus jasa/langganan.
- **Belum diverifikasi:** kinerja Product 360° di katalog besar (target < 2 dtk belum diukur; tiap tab menghitung dari sumbernya tanpa cache); skor dossier untuk puluhan ribu produk (cron memproses per 100 produk, belum diukur); konkurensi (dua pengguna merevisi spesifikasi serentak: nomor revisi dapat bertabrakan secara logis meski tercatat dua kali); multi-company dengan dua perusahaan aktif di UI (hanya diuji di tingkat ORM); tema gelap dan layar ponsel; Verifikator Teknis dan Purchasing di peramban.
- **Keputusan pemilik yang masih menunggu isian:** atribut inti per kategori (data contoh hanya percontohan), jenis dokumen yang wajib per kategori, kapan R15 spesifikasi inti dihidupkan.

## 8. Hasil uji (2026-12-22)
- Pasang `clickerp_roles` (menarik semua modul PI dan 180 modul sistem) di **database kosong** dengan bahasa Indonesia (`--load-language=id_ID`): berhasil, tanpa galat.
- Tes gabungan `clickerp_roles` + `clickerp_pi_core` + `clickerp_pi_inquiry` + `clickerp_pi_sourcing` + `clickerp_pi_dossier` + `clickerp_guide`: **244 tes, 0 gagal** (dossier 38 di jalur ini dan 39 setelah tes Insight ditambahkan — dijalankan ulang terpisah: 39 tes, 0 gagal; core 51, inquiry 23, sourcing 45, guide 13, roles 72 termasuk E2E dossier, tes standar panduan, dan tes ikon unik).
- Perubahan pada `pi_core` (R15 dipindah ke metode `_check_dossier_minimum`) lulus tes core dan inquiry.
- Satu baris `ERROR: duplicate key ... clickerp_approval_gate_unique_model` di log berasal dari tes `clickerp_approvals` yang memang menguji kendala unik (tes lulus); sudah ada sebelum Fase 4.
- Tidak dijalankan: regresi penuh seluruh modul master (dijalankan terpisah oleh sesi induk).
