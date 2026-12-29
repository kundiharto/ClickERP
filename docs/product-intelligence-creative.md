# Product Intelligence — Studio Komunikasi Pemasaran (Fase 5)

Modul: `clickerp_pi_creative` (bergantung pada `clickerp_pi_core`, `clickerp_pi_dossier`, dan `clickerp_documents`; **tidak** bergantung pada Inquiry maupun Sourcing).
Rujukan: `docs/product-intelligence/` (Roadmap Fase 5, Data Architecture §4.15, Workflow Tahap H, UI/UX §10). Dokumen ini mencatat apa yang **benar-benar dibangun**; perbedaan dari blueprint ada di §6.

## 1. Yang dibangun
| Area | Isi |
|---|---|
| Creative Request | `pi.creative.request`: jenis materi (desain grafis, fotografi produk, produksi video, brosur & katalog, copy/teks, ilustrasi), **banyak produk** (m2m), pemohon, pelaksana, tenggat, prioritas, status `Baru → Brief Siap → Produksi → Review ⇄ Revisi → Disetujui → Terkirim` (+ Dibatalkan). Papan kanban (kolom tetap, tidak dapat diseret: status hanya berubah lewat tombol), daftar, formulir. Kartu menampilkan jenis, produk, tenggat, **penghalang** ("Tertahan: menunggu harga disetujui"), jumlah putaran revisi, dan tanda eskalasi |
| Ketergantungan komersial | Otomatis dari jenis materi + isi brief + tambahan manual: **Tanpa** (foto/video produk: mulai bila produk disetujui *atau* sampel fisik tersedia), **Persetujuan teknis** (brosur/desain/copy tanpa harga: produk berstatus Disetujui/Aktif), **Harga jual disetujui** (materi ber-harga: tiap produk harus punya versi penawaran aktif), **Garansi & ketentuan** (ditambah: versi aktif memuat garansi/ketentuan). Kata "harga/diskon/promo/…" atau kotak "Memuat Harga" di brief menandai materi ber-harga; "garansi/ketentuan/syarat/…" menandai ketentuan komersial. Penandaan manual hanya dapat **menaikkan**, tidak dapat menurunkan hasil deteksi |
| Syarat mulai & rilis | **Mulai Produksi** ditolak bila ada penghalang (alasan dirinci per produk). Untuk materi ber-harga, versi penawaran aktif **disematkan** pada permintaan saat produksi dimulai. **Serahkan Hasil** dan **Kirim ke Review** memeriksa ulang bahwa versi tersemat masih aktif (cek versi saat rilis) |
| Creative Brief | `pi.creative.brief` terstruktur dan **berversi**: audiens, pesan utama, saluran, format, larangan, referensi, aset sumber, klaim (`pi.creative.claim`: teks, sumber, status verifikasi). Draf → Siap (terkunci) → Digantikan; "Buat Revisi Brief" menyalin brief (beserta klaim) menjadi revisi baru; revisi lama tetap tersimpan. Klaim hanya diverifikasi oleh Verifikator Teknis; klaim belum terverifikasi hanya memberi **peringatan** (DK-16) |
| Digital Asset Management | Perluasan `clickerp.documents.document` (bukan model baru): `Jenis Aset` (data `pi.asset.type`: foto, desain grafis, ilustrasi, video, brosur, katalog, copy, lainnya; tanda "memuat informasi teknis"), **banyak produk** (m2m), permintaan asal, **status kreatif** `Draf → Ditinjau → Disetujui / Ditolak → Dipensiunkan`, hak guna opsional (milik sendiri / lisensi pemasok / stok + batas waktu + catatan), klaim pada aset + "klaim sudah diperiksa", **versi penawaran tersemat** (aset menjadi "ber-harga"), tanda "spesifikasi berubah". Folder bawaan *Aset Kreatif Produk*. Pustaka Aset: kanban/daftar dengan filter produk, jenis, status, ber-harga, spesifikasi berubah. Aset mandiri (tanpa permintaan) diajukan sendiri |
| Asset Versioning | Versi file memakai `clickerp.documents.version` yang sudah ada (riwayat, unduh, pulihkan). Status kreatif **mengikuti versi**: mengunggah/memulihkan file pada aset *Disetujui* atau *Ditolak* mengembalikannya ke **Draf** (perlu persetujuan ulang) dan mencatat **versi file yang disetujui**; aset yang sedang *Ditinjau* tidak dapat diganti filenya; aset *Dipensiunkan* harus dibuka kembali dulu |
| Creative Approval | Kategori persetujuan baru "PI — Persetujuan Kreatif" lewat `clickerp_approvals`. Penyetuju = anggota **PI — Manajer Kreatif (Markom)** yang **bukan pelaksana dan bukan pengaju review**; persetujuan paksa tidak berlaku; keputusan dicatat di `pi.decision` (jenis *Persetujuan Kreatif*) lengkap dengan bukti (aset, produk, versi penawaran) |
| Revisi terbatas & eskalasi | Setiap penolakan review = 1 putaran. Mencapai batas (parameter `clickerp_pi_creative.max_revisions`, bawaan **3**) → permintaan **dieskalasi**: tugas ke Manajer Kreatif, tidak dapat dikirim ke review lagi sampai manajer menekan **Izinkan Putaran Tambahan** (hitungan dimulai ulang, tercatat) |
| Katalog & brosur | `pi.catalog` (+ `pi.catalog.line`): pilih produk → **Susun**: sistem memeriksa kelayakan tiap produk lewat `pi.commercial.service`, **mengecualikan** yang diblokir/belum disetujui/tak punya penawaran (alasannya per baris + ringkasan "N produk dikecualikan"), dan bila memuat harga **menyematkan versi penawaran aktif**; *tanggal berlaku* = masa berlaku terkecil dari versi tersemat. **Rilis** (Manajer Kreatif) memeriksa ulang: berkas desain berstatus Disetujui, versi tersemat masih aktif, spesifikasi belum direvisi |
| Aset ber-harga otomatis dipensiunkan | Penangan peristiwa `pi.offer.version.expired / superseded / withdrawn`: aset yang menyematkan versi itu menjadi **Dipensiunkan** (alasan dicatat, tugas "Perbarui aset" ke pemilik/pelaksana, peristiwa `pi.asset.retired`); katalog ber-harga yang memuatnya juga dipensiunkan; permintaan yang berjalan diberi peringatan. Idempoten |
| Konsumsi `pi.spec.changed` | Penangan peristiwa menandai **aset yang tidak dipensiunkan, berjenis "memuat informasi teknis", memuat produk itu, dan dibuat/diunggah sebelum revisi** sebagai *Spesifikasi berubah*; katalog tersusun/dirilis yang memuat produknya juga. Dicatat di tabel dampak dossier yang sama (`pi.spec.impact`, menu *Produk ▸ Dampak Perubahan Spesifikasi*), pesan di aset, tugas "Periksa aset". Satu penandaan terbuka per rekaman (revisi berikutnya memperbarui nomor revisinya). Hilang dengan **Tandai Sudah Diperiksa**, mengunggah versi file baru, atau menyusun ulang katalog |
| Product 360° | Tab **Pemasaran**: bagian "Aset kreatif" (jenis, versi + versi yang disetujui, status, "Spesifikasi berubah", "Ber-harga: <produk> V<n>", hak guna), "Permintaan kreatif yang berjalan" (dengan penghalang), "Katalog & brosur"; tab **Komersial**: bagian "Aset & katalog terdampak perubahan spesifikasi". Pengguna tanpa peran Kreatif hanya menerima **aset yang disetujui**. Hanya membaca |
| Peran | Menambah **PI — Manajer Kreatif (Markom)** (memuat PI — Kreatif). Paket peran: Staf Penjualan & Pemasaran → PI Kreatif; Administrator ClickERP → Manajer Kreatif. Lihat `docs/IZIN_DAN_PERAN.md` |
| Insight | aset berspesifikasi berubah; aset ber-harga dipensiunkan padahal produknya masih aktif; aset disetujui berklaim yang belum diperiksa; permintaan siap dimulai tetapi tertahan |
| Keamanan | Aturan perusahaan pada semua model baru (DK-15). Status, jejak persetujuan, hitungan revisi, versi tersemat, tanda kedaluwarsa, isi katalog hanya ditulis kode internal (tidak dapat dipalsukan lewat RPC/AI); daftar tolak AI untuk semua model dan kolom status baru |

### 1b. Zero-friction data entry (standar pemilik)
Ringkasan audit lengkap ada di `PR_TERAKHIR.md`: wajib saat draft hanya **judul** (permintaan, katalog) dan 0 (brief); jalur cepat **Tempel Permintaan (WA/Email)**, tombol *Permintaan Kreatif* di produk, **Duplikat & Ubah**, dan **Isi dari Produk**; semua isian otomatis tercatat {nilai, sumber, keyakinan} dan keyakinan rendah disorot; tanpa AI. Kode: `models/smartfill.py`, `wizard/paste_wizard.py`, `models/ui_tiers.py`.

### 1c. Jembatan Inquiry (`clickerp_pi_creative_inquiry`)
Modul kecil **auto-install** (terpasang sendiri bila Inquiry dan Studio Kreatif sama-sama ada) supaya kedua modul tetap tidak saling bergantung. Tombol **Permintaan Kreatif** di form Inquiry membuat permintaan dengan: produk terpilih pada baris kebutuhan, judul "Materi untuk <inquiry> — <pelanggan>", prioritas dan tenggat inquiry, jenis materi (hanya bila terbaca dengan keyakinan tinggi dari uraian), brief terisi (Audiens = pelanggan + industri produk, Pesan Utama = uraian tujuan inquiry, Referensi = daftar kebutuhan beserta syarat teknisnya) dan **lampiran inquiry** menjadi Aset Sumber brief (lampiran dijadikan dokumen sekali saja, tidak digandakan). Relasi **banyak-ke-banyak** `inquiry_ids` ↔ `creative_request_ids` (tombol pintar "Materi Kreatif" di inquiry; kolom Inquiry Asal & Pelanggan di permintaan). Semua isian tercatat {nilai, sumber, keyakinan}. Syarat: inquiry sudah punya produk terpilih ("Cocokkan Produk" dulu); bila belum, galat yang menjelaskan langkahnya. Tes: `tests/test_bridge.py` (4 tes).

Bila [ClickPublish](modul/clickpublish.md) terpasang, kedua tombol **Permintaan Kreatif** itu digantikan **Minta Layanan**.

### Yang disetujui tetap yang disetujui
| Yang diubah pada aset | Sedang ditinjau | Sudah disetujui |
|---|---|---|
| Berkas | terkunci | kembali ke Draf |
| Alamat (aset berupa tautan) | terkunci | kembali ke Draf |
| Daftar produk | terkunci | kembali ke Draf, karena daftar ini menentukan brosur yang dikirim bersama penawaran |
| Jenis dan versi penawaran | terkunci | terkunci, unggah versi baru dulu |

- Versi berkas yang pernah disetujui tidak bisa diubah atau dihapus, juga oleh pengelola dokumen. Asetnya tidak bisa dihapus dan tidak ikut terbuang dari sampah; klik *Pensiunkan* bila tidak dipakai lagi.
- Aset dari permintaan yang sudah selesai kini bisa diajukan sendiri saat diperbarui. Sebelumnya tombolnya tidak ada.
- Aset yang dibuat dari permintaan **satu produk** langsung mendapat produk itu. Bila permintaannya beberapa produk, pembuatnya yang memilih, karena belum tentu semua produk tampil di tiap berkas.
- Aset tanpa produk terlihat lewat saringan *Produk belum dipilih* di Pustaka Aset, dan disebut di permintaannya saat dikirim ke review.
- Penggabungan produk dan pengisian oleh sistem tidak menggugurkan persetujuan.

### Bila dua produk digabungkan
Yang kini ikut pindah: datasheet dan dokumen lain di Dokumen, permintaan materi, dan produk pilihan katalog. Katalog yang sudah disusun tetapi belum dirilis kembali ke Draf supaya disusun ulang. Sebelum tombol *Gabungkan*, layar menyebut yang ikut berubah: larangan tampil yang pindah, halaman yang akan diminta ditarik, katalog yang harus disusun ulang, dan konten atau aset yang harus ditinjau karena spesifikasinya berbeda. Daftar yang sama tersimpan di jejaknya. Bila spesifikasi keduanya sejalan, tidak ada konten atau aset yang ditandai usang.

Bila kedua produk punya halaman di website yang sama, barisnya disatukan: alamat produk yang dipertahankan tetap dipakai, alamat yang lain masuk Riwayat Alamat, dan larangan tampil dari produk lama ikut berlaku.

### 1d. Fitur lanjutan (sesi lanjutan)
| Area | Isi |
|---|---|
| PDF katalog otomatis | `reportlab` (tanpa wkhtmltopdf, karena tidak ada di kontainer). Tombol **Unduh PDF** dan **Buat PDF sebagai Aset** pada katalog tersusun: PDF memuat hanya produk yang termuat (nama, merek/model/kode, spesifikasi **terverifikasi**, harga + nomor versi bila ber-harga, tanggal berlaku, nomor halaman). "Buat PDF sebagai Aset" menyimpan sebagai aset Draf (jenis Katalog/Brosur, produk + versi penawaran tersemat), menjadikannya berkas katalog; mengulang → **versi file baru** pada aset yang sama. Tata letak berfoto: Lembar per Produk, Petak Berfoto, dan Daftar, lihat [ClickPublish](modul/clickpublish.md#brosur-dan-katalog-berfoto) |
| Perbandingan A/B + komentar | Tombol **Tinjau & Bandingkan** pada aset: dua versi file berdampingan (bawaan: dua terakhir), klik pada gambar → **pin posisi** (persen), komentar per versi (`pi.asset.comment`: terbuka/selesai, penulis, versi), pin bernomor kuning (terbuka) / abu (selesai) di gambar. Widget Owl `pi_image_pins`. Hanya pratinjau gambar; PDF/video belum dapat dibandingkan secara visual (komentar umum tanpa posisi tetap bisa) |
| Tugas lintas departemen | `pi.creative.task.template` (data, dapat diubah di *Konfigurasi ▸ Templat Tugas Kreatif*) + orkestrator idempoten ke `project.task` dengan proyek per departemen (PI — Kreatif / Produk / Harga): aset dipensiunkan, spesifikasi berubah (per revisi), katalog usang/dipensiunkan, eskalasi revisi (ke Manajer Kreatif), **permintaan tertahan produk belum disetujui → tugas ke Admin Produk**, **tertahan harga → tugas ke Penyetuju Harga**, kampanye dihentikan. Menggantikan to-do biasa |
| Marketing automation | `marketing.campaign.pi_asset_ids`: kampanye **tidak dapat dimulai** bila ada aset yang belum Disetujui / ditandai spesifikasi berubah / memuat harga versi usang; kampanye berjalan **dihentikan otomatis** (+ pesan + tugas) saat asetnya dipensiunkan |
| Tanda tangan | `pi.catalog` memakai `clickerp.sign.mixin`: tombol **Minta Tanda Tangan** + tombol pintar; penandatanganan memakai templat Sign yang dipilih pengguna (mis. persetujuan manajemen). Dokumen yang ditandatangani adalah templat Sign, **bukan** PDF katalog |
| AI (saran saja) | Tombol **Saran AI** pada brief draf: AI mengusulkan Audiens/Pesan Utama/Larangan dari fakta aman (nama/merek/model, spesifikasi terverifikasi, aplikasi; **tanpa harga/biaya/margin/pemasok**). Pengguna memilih bagian yang dipakai; dicatat sumber `ai`, keyakinan rendah. AI tidak menulis model PI (model baru masuk daftar tolak). Tanpa penyedia AI: galat jelas, fitur lain tetap jalan |

## 2. Menjalankan
- Pasang `clickerp_pi_creative` (otomatis ikut bila memasang `clickerp_roles`). Tidak ada data lama yang diubah. Data awal: 8 jenis aset, folder *Aset Kreatif Produk*, kategori persetujuan, dua urutan nomor.
- Beri orang yang ditunjuk peran **PI — Manajer Kreatif (Markom)** — **minimal dua orang** supaya pelaksana yang juga manajer tetap dapat dinilai orang lain. Tanpa manajer lain, "Kirim ke Review" ditolak dengan pesan yang menyebut peran yang harus ditambahkan.
- Parameter sistem: `clickerp_pi_creative.max_revisions` (`3`). Mode penegakan tetap milik `pi_core` (`observe` bawaan).
- Jenis aset: *Konfigurasi ▸ Jenis Aset Kreatif* (tambah sendiri; centang "Memuat Informasi Teknis" hanya bila isinya menyebut spesifikasi).

## 3. Alur singkat
1. **Sales/Markom**: *Kreatif ▸ Papan Permintaan Kreatif* → Baru: judul, jenis materi, produk (boleh banyak). Klik **Buka Brief**, isi Audiens dan Pesan Utama (tambah klaim bila ada), **Brief Siap**.
2. Baca kotak **Penghalang** bila ada (menunggu persetujuan teknis / harga). Bila kosong klik **Mulai Produksi** (materi ber-harga: versi penawaran aktif disematkan).
3. **Pelaksana** mengunggah hasil sebagai aset (tombol *Aset* → Baru, isi Jenis Aset dan produk), lalu **Kirim ke Review**.
4. **Manajer Kreatif** (bukan pelaksana) membuka permintaan persetujuan di *Persetujuan* → **Setujui** atau **Tolak**. Tolak = putaran revisi; setelah batas → eskalasi.
5. **Serahkan Hasil**. Aset *Disetujui* tampil di tab Pemasaran Product 360° dan dapat dipakai.
6. Harga berganti/berakhir → aset ber-harga *Dipensiunkan* otomatis; spesifikasi direvisi → aset/katalog ditandai *Spesifikasi berubah*. Kerjakan tugas yang muncul: unggah versi baru atau **Tandai Sudah Diperiksa**.
7. **Katalog**: *Kreatif ▸ Katalog & Brosur* → Baru → pilih produk → **Susun** → pilih berkas (aset disetujui) → Manajer Kreatif **Rilis**.

## 4. Uji otomatis
Tag `clickerp_pi_creative` (**55 tes**, termasuk 10 isi-cepat) + `test_pi_creative_e2e` (tag `clickerp_roles`, 3 tes). Cakupan: deteksi ketergantungan dari brief dan tak dapat diturunkan; syarat mulai per jenis (kandidat vs foto + sampel; materi ber-harga menunggu versi aktif lalu menyematkannya; garansi); alur penuh dengan pemisahan tugas (pelaksana tidak dapat menyetujui, manajer yang juga pelaksana dikeluarkan dari penyetuju, tanpa manajer → galat jelas); putaran revisi → eskalasi → izin tambahan; serah ditolak bila versi tersemat sudah diganti; batal saat review; brief terkunci + revisi + klaim (hanya Verifikator Teknis); banyak-ke-banyak produk↔permintaan dan produk↔aset; aset mandiri (setujui, file baru → Draf, terkunci saat ditinjau, tak dapat diajukan bila bagian permintaan); **aset ber-harga dipensiunkan saat versi digantikan dan saat berakhir menurut waktu**, idempoten; sematkan versi tanpa versi aktif ditolak; spesifikasi berubah menandai hanya jenis berinformasi teknis (bukan foto, bukan yang dipensiunkan, bukan yang dibuat sesudahnya), idempoten, hilang lewat tandai/ack/unggah; hak guna opsional tetapi memperingatkan; status tak dapat dipalsukan dan non-Kreatif tak dapat mengubah aset; katalog (pengecualian blokir/kandidat, penyematan versi + tanggal berlaku minimum, rilis hanya manajer + berkas disetujui, pensiun saat versi diganti, cek ulang saat rilis, tanda spesifikasi berubah memblokir rilis sampai disusun ulang, semua dikecualikan = galat); Product 360° (aset/permintaan/katalog tampil, Penjualan hanya yang disetujui, lencana, tidak menulis); keamanan (daftar tolak AI, tidak dapat memalsukan, Sales hanya meminta, isolasi perusahaan, log keputusan hanya-tambah, kolom kanban).

## 5. Daftar uji manual UI
Jalankan sebagai pengguna berperan sesuai. Konsol peramban harus bebas galat merah (galat pendaftaran service worker pada port uji dapat diabaikan).

| # | Langkah | Yang harus terlihat |
|---|---|---|
| 1 | *Kreatif ▸ Papan Permintaan Kreatif* (kosong) | kolom Baru…Terkirim; layar kosong "Belum ada permintaan kreatif" dengan langkah pertama |
| 2 | Baru → judul, jenis, produk → simpan | nomor `KR/…`; kotak kuning **Penghalang** ("Brief belum ditandai siap"); setelah muat ulang banner "Isi brief dulu…" dan tombol **Buka Brief** berdenyut |
| 3 | Buka Brief → isi Audiens, Pesan Utama → **Brief Siap** (Ok) | status brief "Siap", isi terkunci, tombol "Buat Revisi Brief" |
| 4 | Kembali, **Mulai Produksi** | status "Produksi"; banner "Sedang diproduksi — unggah hasil" |
| 5 | Tombol **Aset** → Baru → unggah, Jenis Aset, produk → simpan; kembali, **Kirim ke Review** | status "Review"; banner "Menunggu keputusan Manajer Kreatif" |
| 6 | Sebagai Manajer Kreatif: *Persetujuan* → permintaan "Persetujuan kreatif: …" → **Setujui** | permintaan "Disetujui"; aset "Disetujui"; sebagai pelaksana, tombol Setujui ditolak server |
| 7 | *Kreatif ▸ Pustaka Aset* | kartu aset dengan lencana status, jenis, versi "V1 (disetujui: V1)", produk |
| 8 | Buka aset | banner hijau "Aset disetujui…"; statusbar Draf/Ditinjau/Disetujui; tab **Aset Kreatif** (produk, hak guna + peringatan bila kosong, versi tersemat, klaim); tombol Pensiunkan hanya untuk Manajer |
| 9 | Ubah spesifikasi produk (Admin/Purchasing), tunggu ≤ 5 menit | aset: banner kuning "Spesifikasi produk berubah…" + tombol **Tandai Sudah Diperiksa**; *Dampak Perubahan Spesifikasi* memuat baris aset; Product 360° ▸ Pemasaran: lencana "Spesifikasi berubah" |
| 10 | **Tandai Sudah Diperiksa** | peringatan hilang; baris dampak "Sudah Diperiksa" |
| 11 | *Katalog & Brosur* → Baru → produk → **Susun** | status "Tersusun", tab Isi Katalog; **Rilis** tanpa berkas → dialog "Operasi Tidak Valid" menyebut "Pilih Berkas Katalog (Aset)" |
| 12 | Form produk → Selengkapnya | tombol **Aset Kreatif** dan **Permintaan Kreatif** dengan hitungan |
| 13 | Product 360° ▸ Pemasaran | tabel aset (dengan lencana), permintaan berjalan, katalog; catatan "Konten edukasi… Fase 6 belum tersedia" |
| 14 | Materi ber-harga: brief memuat "harga" lalu **Mulai Produksi** tanpa versi aktif | dialog galat "Menunggu harga disetujui untuk …" |
| 15 | Tolak review 3 kali | kotak merah "Putaran revisi melewati batas"; **Kirim ke Review** hilang; Manajer melihat **Izinkan Putaran Tambahan** |

**Dijalankan 2026-12-22** pada DB uji baru (port 8070, peramban pane aplikasi, lebar ±1.211 px); pengguna *Staf Penjualan & Pemasaran* (`ui_sales`) dan pengguna dengan peran *Manajer Kreatif* saja (`ui_mgr`): no. 1, 2, 3 (konfirmasi Ok), 4–5 (lewat RPC dengan hak pengguna yang sama; tampilan hasilnya diperiksa di UI), 6 (klik Setujui di UI sebagai `ui_mgr`), 7, 8, 9 (spesifikasi diubah lewat RPC), 10 (klik di UI), 11 (Susun lewat RPC; Rilis dicoba di UI dan menampilkan galat yang membantu), 12, 13. **Tiga cacat ditemukan dan diperbaiki lewat uji ini:** kolom kanban gagal dimuat (`group_expand` mengembalikan tipe yang salah di Odoo 20), konteks aksi Pustaka Aset memakai sintaks yang tidak dikenal klien web, dan label versi "disetujui: V?" untuk pengguna yang bukan pemilik berkas (riwayat versi disembunyikan hak akses).
**Dijalankan kemudian (sesi lanjutan):** no. 14 (kartu kanban pengguna PI Penjualan murni menampilkan "Tertahan: Menunggu harga disetujui…") dan no. 15 (permintaan tereskalasi: banner merah + panduan, tombol Kirim ke Review hilang, tombol Izinkan hanya untuk Manajer) sebagai pengguna *PI Penjualan murni*; wizard *Tempel Permintaan* sebagai Staf Penjualan.
**Belum dijalankan di peramban:** pengunggahan berkas lewat dialog pemilih berkas, tema gelap, lebar ponsel, dua perusahaan aktif di UI, kinerja pada ribuan aset.

## 6. Perbedaan dari blueprint & asumsi kerja
| # | Hal | Penjelasan / usulan koreksi dokumen |
|---|---|---|
| 1 | Ketergantungan modul | Roadmap/Integration Matrix: `creative → dossier` **lunak**; dibuat **keras** (`depends` ke `clickerp_pi_dossier`) karena tab Pemasaran Product 360° dan tabel dampak spesifikasi milik dossier. Matriks menyebut `clickerp_planning` opsional: tidak dipakai |
| 2 | Versi penawaran pada aset | Blueprint §4.15 menyebut `pi_based_on_offer_version_id` (satu). Dibuat **m2m** (`pi_offer_version_ids`) karena satu aset/brosur seri memuat banyak produk, tiap produk punya penawarannya sendiri. Aset "ber-harga" = punya versi tersemat |
| 3 | Pembuat ≠ penyetuju | Diwujudkan sebagai: penyetuju = Manajer Kreatif selain **pelaksana** dan **pengaju review**. Pemohon permintaan (mis. Sales) tidak dikecualikan karena bukan pembuat hasil |
| 4 | "Klaim → persetujuan Technical" (Workflow §3) | **Tidak** ditegakkan sebagai persetujuan tambahan (keputusan pemilik DK-16: tidak diwajibkan untuk klaim pemasaran; angka teknis mengikuti DK-30). Yang ada: verifikasi klaim oleh Verifikator Teknis (opsional), peringatan di permintaan, dan Insight |
| 5 | "Review A/B, komentar pada area gambar/halaman" (UI/UX §10) | **Belum ada.** Review memakai layar Persetujuan standar (Setujui/Tolak) dan chatter; riwayat versi file memakai tampilan versi dokumen yang ada |
| 6 | Alasan wajib saat menolak | Memakai kolom alasan layar Persetujuan; **belum** diwajibkan oleh modul ini |
| 7 | Brosur/katalog "tersusun" | Yang dibangun adalah **penyusunan data** (produk yang termuat/dikecualikan, versi tersemat, tanggal berlaku, rilis). **Tidak ada pembuatan berkas PDF/gambar otomatis dan tidak ada templat tata letak**: berkas hasil desain diunggah sebagai aset oleh Markom |
| 8 | Tugas | Tindak lanjut (aset dipensiunkan, spesifikasi berubah, eskalasi) dibuat sebagai **aktivitas (to-do)** pada rekamannya, bukan `project.task` lewat TaskOrchestrator (`pi.task.template` belum ada). Proyek "Creative" dari Workflow §4 belum dibuat |
| 9 | Peristiwa | Dipakai: `pi.spec.changed`, `pi.offer.version.expired/superseded/withdrawn`. Diterbitkan: `pi.asset.approved`, `pi.asset.retired`, `pi.catalog.released`, `pi.catalog.retired`, `pi.creative.escalated`, `pi.creative.delivered`. `pi.offer.version.activated` tidak dikonsumsi (aset lama sudah dipensiunkan lewat `superseded`) |
| 10 | "Spesifikasi relevan" | Seperti di dossier: semua revisi spesifikasi sebuah produk menandai semua aset berjenis "memuat informasi teknis" miliknya; belum ada pemetaan atribut → aset |
| 11 | Hak edit folder aset | Folder *Aset Kreatif Produk* berakses **Editor** bagi semua pengguna internal (syarat pembuatan dokumen di `clickerp_documents`). Perlindungan ada di modul ini: kolom kreatif, status, dan **isi file aset** hanya dapat diubah anggota PI Kreatif; nama, label, dsb. masih dapat diubah siapa pun yang berhak edit dokumen. Bila perlu lebih ketat, ubah akses folder dan beri izin per pengguna |
| 12 | Kampanye pemasaran | Integrasi `clickerp_marketing_automation` (kampanye menyebut harga wajib menyematkan versi penawaran; jeda saat versi berakhir) **belum dibangun**; begitu pula `clickerp_sign` dan `clickerp_ai` (tak ada ringkas/usulan AI di modul ini — AI sengaja diblokir dari model PI) |
| 13 | Putaran revisi | Hitungan memakai penolakan di mesin Persetujuan; Manajer Kreatif yang menolak berarti satu putaran. Batas satu angka global (parameter), belum per jenis materi |
| 14 | Inquiry ↔ produk banyak-ke-banyak | Sudah ada di modul Inquiry (Fase 2). Modul ini menambahkan sisi aset/permintaan/katalog ↔ produk; tautan permintaan kreatif ↔ inquiry dibuat di modul jembatan terpisah (§1c) |

## 7. Belum dibangun / belum terverifikasi
- **Belum dibangun:** (tautan ke inquiry: §1c; PDF katalog sederhana, A/B+pin, tugas lintas departemen, kampanye/sign/AI: §1d); templat desain katalog berbasis gambar produk; pembanding visual untuk PDF/video; pratinjau video; alasan wajib saat menolak review (memakai layar Persetujuan standar); tanda tangan atas PDF katalog itu sendiri; batas putaran per jenis materi; pemetaan atribut → aset (hanya yang relevan yang ditandai); kalender/kapasitas tim kreatif (`clickerp_planning`); pelaporan "produk aktif tanpa materi"; pencabutan akses folder per aset.
- **Belum diverifikasi:** kinerja Pustaka Aset dan tab Pemasaran pada ribuan aset; konkurensi (dua manajer menyetujui serentak ditangani mesin Persetujuan, belum diuji ulang di sini); multi-company dengan dua perusahaan aktif di UI (hanya diuji ORM); tema gelap dan ponsel; unggah berkas besar; peran PI Penjualan murni, Purchasing, dan Verifikator Teknis di peramban.
- **Keputusan pemilik yang masih menunggu isian:** siapa saja Manajer Kreatif (minimal dua), batas putaran revisi (3 bawaan), apakah hak guna aset ingin diwajibkan di kemudian hari (DK-16), dan apakah jenis aset tertentu (mis. video) perlu ditandai "memuat informasi teknis".

## 8. Hasil uji (2026-12-22)
- Pasang `clickerp_roles` (menarik semua modul PI termasuk `clickerp_pi_creative`) di **database kosong** dengan bahasa Indonesia (`--load-language=id_ID`): berhasil, tanpa galat.
- Tes gabungan `clickerp_roles` + `clickerp_pi_core` + `clickerp_pi_inquiry` + `clickerp_pi_sourcing` + `clickerp_pi_dossier` + `clickerp_pi_creative` + `clickerp_guide`: **293 tes; semua lulus kecuali 1 tes kanban baru yang salah menulis pemanggilan** (diperbaiki, lalu modul dijalankan ulang: **45 tes creative, 0 gagal**). Rincian per modul: roles 75 (termasuk E2E creative 3, tes standar panduan, tes ikon unik), core 51, inquiry 23, sourcing 45, dossier 39, creative 45, guide 13. Regresi dossier setelah perubahan kecil pada tab 360° (§9) dijalankan ulang dan lulus.
- Satu baris `ERROR: duplicate key ... clickerp_approval_gate_unique_model` di log berasal dari tes `clickerp_approvals` yang memang menguji kendala unik (tes lulus); sudah ada sebelum Fase 5.
- Tidak dijalankan: regresi penuh seluruh modul master (dijalankan terpisah oleh sesi induk).

## 9. Perubahan pada modul lain
- `clickerp_pi_dossier/models/product360.py`: tab Pemasaran memanggil titik sambung baru `_marketing_creative_sections()` (bawaan: catatan "belum tersedia"); bagian dampak/saran di 360° dibatasi ke penawaran penjualan (`res_model = sale.order`) karena tabel dampak kini juga memuat aset dan katalog (bagian itu ditampilkan oleh tab Komersial di modul ini).
- `clickerp_roles`: `depends` + `clickerp_pi_creative`; Staf Penjualan & Pemasaran → PI Kreatif; Administrator ClickERP → Manajer Kreatif; tes `test_pi_creative_e2e`.
- `docs/IZIN_DAN_PERAN.md` (paragraf Studio Kreatif) dan catatan status di roadmap Fase 5.
