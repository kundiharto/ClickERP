# Product Intelligence — Roadmap Implementasi

> Dokumen 8 dari 8. Status: **RANCANGAN untuk persetujuan. Tidak ada pekerjaan implementasi dimulai.**
> Roadmap hanya bergantung pada modul yang **sudah ada** (Audit §3) dan pada modul PI yang dibangun **pada fase sebelumnya**. Tidak ada fase yang mengasumsikan modul rencana (E2, C3, C4, A12, E4, E5) selesai.
> Ukuran relatif (bukan estimasi jam): **S** ≈ beberapa hari · **M** ≈ 1–2 minggu · **L** ≈ 3–5 minggu · **XL** ≈ lebih dari itu, dipecah menjadi sub-rilis.

## 1. Strategi
1. **Nilai & risiko terbesar dahulu:** kendali komersial (Validity Engine + penegakan) sebelum hal lain — karena tanpa itu semua modul hilir dapat memuat informasi tidak sah.
2. **Peluncuran bertahap per kebijakan:** *shadow mode* (hanya mencatat apa yang akan diblokir) → *warn* → *enforce* per kategori produk (DK-23). Menurunkan risiko hambatan operasional dan memungkinkan penyesuaian kebijakan dengan data nyata.
3. **Satu fase = satu modul yang dapat diuji dan dipakai**, lengkap dengan: tes server, tes bypass/integrasi, panduan pengguna, aturan Insight, hak akses, uji manual browser, dokumentasi.
4. **Pakai ulang, perluas, jangan ganda:** persetujuan, dokumen, tugas, AI, Insight, panduan (Blueprint §7).
5. **Tidak ada fase tanpa keputusan bisnis yang menjadi prasyaratnya** (kolom "Keputusan yang harus selesai").

## 2. Ringkasan fase
| Fase | Nama | Modul | Ukuran | Bergantung pada | Keputusan prasyarat |
|---|---|---|---|---|---|
| **0** | Prasyarat & keputusan | (tanpa kode produk) | S | — | DK-01..03, 04, 14, 21, 23 |
| **1** | Kendali komersial & penegakan | `clickerp_pi_core` | **XL** (3 sub-rilis) | Fase 0 | DK-05, 06, 07, 08, 22 |
| **2** | Inquiry & pencocokan | `clickerp_pi_inquiry` | L | Fase 1 | DK-01, 19 |
| **3** | Sourcing, verifikasi & biaya | `clickerp_pi_sourcing` | L | Fase 1 | DK-09, 12, 13 |
| **4** | Dossier & Product 360° | `clickerp_pi_dossier` | L | Fase 1 (lunak: 3) | DK-02, 15 |
| **5** | Studio kreatif | `clickerp_pi_creative` | M–L | Fase 1, 4 | DK-16 |
| **6** | Konten & Kehadiran Digital | `clickerp_pi_content` | L | Fase 4, 5 | DK-10, 11 |
| **7** | Analitik & bantuan AI | `clickerp_pi_analytics` | M | Fase 2–6 (bertahap) | DK-11 |
| **8** | Integrasi lanjutan (opsional) | konektor CMS, Search Console, marketplace/sewa | M tiap | Fase 6/7 | DK-10, DK-20 |
Fase 2, 3, dan 4 dapat berjalan **paralel** setelah Fase 1 selesai (tim berbeda), dengan kontrak peristiwa yang sudah baku.

## 3. Rincian fase

### Fase 0 — Prasyarat & keputusan (S)
**Catatan (2026-12-22):** isian Fase 0 (nama peran, matriks, kategori, angka) **tidak menghalangi pembangunan**; sistem dibangun dengan peran sebagai grup dan konfigurasi sebagai data kosong, dan hanya **go-live penegakan** yang menunggu isian tersebut (mode pengamatan berlaku sebelum itu).
**Lembar isian:** [FASE_0_LEMBAR_ISIAN.md](FASE_0_LEMBAR_ISIAN.md) (peran, matriks persetujuan, kategori & kebijakan, ambang, website, data produk).
**Tujuan:** menghilangkan ketidakpastian yang akan memaksa pengerjaan ulang.
**Kegiatan:**
1. Konfirmasi keputusan DK yang disebut (Master Blueprint §12); terutama DK-01 (inquiry di CRM), DK-02 (kandidat), DK-03 (sumber harga), DK-04 (semantik akhir), DK-21 (zona waktu), DK-23 (mode peluncuran).
2. **Atur zona waktu perusahaan** (saat ini kosong) — perubahan konfigurasi; dilakukan hanya setelah disetujui.
3. Profilkan data produk produksi (jumlah, kategori, kelengkapan, produk dengan `supplierinfo`/pricelist bertanggal) untuk menetapkan **kebijakan produk lama** (DK-14).
4. Susun daftar kategori produk awal dengan kebijakan eligibility per kategori (draf DK-05).
5. Tetapkan peran/pemilik: Product Admin, Pricing Approver, Override Approver, Governance Admin, Web Manager.
6. Tetapkan kriteria keberhasilan terukur (Blueprint §11) dan baseline.
**Acceptance:** keputusan DK terdokumentasi (**sudah dijawab semua pada 2026-12-22; Master Blueprint §12**); zona waktu **WIB (Asia/Jakarta)** terisi; laporan profil data; daftar pemilik peran; daftar kategori+kebijakan awal; **matriks persetujuan terisi oleh manajemen (DK-07) — penegakan tidak diaktifkan sebelum ini**; ambang dampak harga (DK-09) dan drift kurs (DK-12) ditetapkan.

### Fase 1 — Kendali komersial & penegakan: `clickerp_pi_core` (XL)
**Sub-rilis 1A — Pondasi (M–L):** lifecycle & blokir produk (`pi_state`, `pi_blocked`, kandidat tak dapat dijual/dibeli), `pi.manufacturer`, `pi.validity` + layanan, `pi.product.document.type` (minimal, untuk R10), `clickerp.domain.event` (outbox) + penangan idempoten, `pi.decision`, kebijakan (`pi.eligibility.policy`), peran & grup, panduan, daftar tolak AI, tes DAG.
**Lingkup jenis penawaran (DK-20):** barang, **jasa, dan langganan** sejak Fase 1 (`offer_kind`; langganan memakai plan/harga berulang dan tunduk pada kelayakan saat perpanjangan/upsell), sehingga Fase 1 lebih besar dari semula.
**Sub-rilis 1B — Penawaran & kelayakan (L):** `pi.offer`, `pi.offer.version` (+tier, immutability, aktivasi atomik, sinkron pricelist), `pi.commercial.service` (R01–R15), `pi.eligibility.log`, `pi.offer.exception`, perluasan `clickerp_approvals` (aturan/matriks, SoD, SLA/eskalasi minimal) dan kategori PI, Product 360° ringkas (hanya tab Komersial) + **antrean revalidasi**.
**Sub-rilis 1C — Penegakan & penawaran pelanggan (L):** kait penegakan (`sale.order.line`, kirim, konfirmasi, salin/templat/portal/langganan, CRM tahap awal, faktur manual, pricelist), `pi.quote.snapshot` + `pi.quote.impact`, PDF dari snapshot, pemeriksa harian, templat tugas peristiwa, Monitor Komersial v1, aturan Insight (kedaluwarsa, diblokir, dampak, persetujuan tertunda, event dead), **tes bypass**, migrasi produk lama (sesuai DK-14).
**Mode peluncuran:** shadow → warn → enforce **per kategori**; panel "yang akan terblokir" membantu pembersihan data sebelum enforce.
**Acceptance (semua wajib):**
1. Tes server: R01–R15 (tiap kode, kombinasi, kebijakan tak dapat menurunkan persyaratan terkunci).
2. **Tes bypass hijau:** produk `blocked` **ditolak** lewat UI-ORM, impor, API/RPC, `sudo()`, Administrator, asisten AI, agen, otomasi Studio/kampanye, salin, templat, portal, perpanjangan langganan; faktur manual sesuai kebijakan.
3. Tes waktu: batas `valid_until − 1 ms / valid_until`, mode inklusif/eksak, zona perusahaan ≠ zona pengguna.
4. Tes konkurensi (dua koneksi): konfirmasi vs kedaluwarsa/aktivasi; satu versi aktif.
5. Versi `approved` tidak dapat diubah/dihapus; snapshot tidak berubah ketika harga pemasok berubah; `pi.quote.impact` dibuat.
6. Pengecualian: hanya peran sah, alasan wajib, sekali pakai/berbatas waktu; persyaratan terkunci tidak dapat di-override; Administrator tidak otomatis boleh.
7. Pengingat H-30/14/7/1 tepat waktu & idempoten; cron mati lalu hidup tetap mengejar; penegakan tidak bergantung cron.
8. AI/agen: tidak ada alat/aksi yang mengubah validitas/persetujuan/versi/pengecualian (tes daftar tolak).
9. Panduan pengguna untuk semua model berstatus (tes standar hijau); uji browser manual terdokumentasi dan dijalankan; daftar peran & izin diperbarui.
10. Regresi penuh seluruh modul ClickERP hijau; pemasangan bersih di database kosong berhasil.
11. Pengukuran kinerja: evaluasi 200 baris < 2 dtk (target awal; disesuaikan setelah pengukuran).
**Risiko utama:** penegakan terlalu ketat menghambat Sales (mitigasi: shadow/warn); kompleksitas kebijakan (mitigasi: persyaratan terkunci sedikit & jelas); data lama tidak bersih (mitigasi: DK-14 + backfill).

### Fase 2 — Inquiry & pencocokan: `clickerp_pi_inquiry` (L)
*Catatan kanal (DK-19):* WhatsApp dan kanal lain didukung sebagai **kanal berregistri** (pesan dicatat/ditempel manual); **konektor otomatis WhatsApp tetap menunggu modul E4 yang ditunda** dan tidak diasumsikan ada.
**Lingkup:** model `pi.inquiry` (asal Pelanggan/Internal, kanal berregistri), tautan ke `crm.lead` + tombol *Buat Inquiry*/*Penawaran Cepat* pada form lead, baris, requirement, kecocokan, `MatchingService` (eksak → alias → fuzzy `pg_trgm` → spesifikasi → opsional AI), normalizer produk (pakai ulang util dedup), klasifikasi baris (ready/incomplete/expired/unmatched/unfulfillable), Ruang Kerja Inquiry (UI/UX §4), pembuatan Discovery Request (peristiwa; penerima baru di Fase 3, sementara dibuat sebagai tugas), analitik "permintaan tak terpenuhi" v1, kanal: email + manual + form web (DK-19).
**Acceptance:** satu lead banyak inquiry; satu inquiry banyak produk & satu produk banyak inquiry (tes relasi); inquiry **internal** tanpa pelanggan (empat jenis tujuan) tidak pernah menghasilkan penawaran pelanggan; Penawaran Cepat tetap melewati kelayakan; analitik memisahkan permintaan pelanggan vs internal; kanal baru dapat ditambah tanpa kode; status baris tidak `quoted` sebelum penawaran lolos Eligibility; kecocokan menyimpan skor+alasan; produk `blocked` tak dapat dipilih; deteksi inquiry mirip; tes akurasi pencocokan pada kumpulan uji (typo, alias, part number); Duplicate Radar pada kontak; panduan & Insight; uji browser.
**Risiko:** akurasi pencocokan (mitigasi: hasil selalu usulan + alasan; manusia memilih); data produk lama tanpa merek/model (mitigasi: tugas pelengkapan).

### Fase 3 — Sourcing, verifikasi & biaya: `clickerp_pi_sourcing` (L)
**Status (2026-12-22):** dibangun; rincian, penyimpangan, dan yang belum terverifikasi: [../product-intelligence-sourcing.md](../product-intelligence-sourcing.md).
**Lingkup:** `pi.supplier.profile`, `pi.supplier.quotation(+line)` + sinkron `product.supplierinfo`, `pi.cost.analysis` (kurs, freight, bea, PPN impor, PPh 22 — tingkat detail sesuai DK-13), `pi.discovery.request`, perbandingan pemasok & spesifikasi, `pi.verification` (pemasok/teknis/komersial), persetujuan Supplier/Technical/Cost, kinerja pemasok (dari penerimaan/mutu/ketepatan), Bangku Kerja Sourcing (UI/UX §5), bantuan AI (ekstraksi kutipan dengan status "draf — periksa").
**Acceptance:** satu produk banyak pemasok/kutipan berbeda validitas; kutipan `valid` ⇒ `supplierinfo` sesuai (dan sebaliknya saat habis); perubahan harga kutipan memicu `pi.cost.changed` dan dampak; verifikasi gagal ⇒ produk tidak dapat `approved`; SoD pada Cost vs Price; biaya mendarat dihitung deterministik dan teruji (kasus kurs berubah); pemasok baru terdeteksi duplikat; panduan & uji browser.
**Risiko:** akurasi pajak impor (mitigasi: rincian bertahap, label "asumsi", validasi finance); sumber kurs (DK-12).

### Fase 4 — Dossier & Product 360°: `clickerp_pi_dossier` (L)
**Status (2026-12-22):** dibangun; rincian, penyimpangan, dan yang belum terverifikasi: [../product-intelligence-dossier.md](../product-intelligence-dossier.md).
**Lingkup:** `pi.spec.attribute`/`pi.product.spec` per kategori (parameter ukur, rentang, akurasi, resolusi, satuan, kondisi operasi), relasi produk (aksesori/kompatibel/suku cadang/konsumabel/alternatif/pelengkap), aplikasi/FAQ, jenis dokumen produk + validitas dokumen, skor kelengkapan, **Product 360° lengkap** (UI/UX §6) sebagai layanan agregasi baca-saja, linimasa produk, sumber ide pengetahuan.
**Acceptance:** 360° tidak menyimpan data duplikat (tes: tiap bagian membaca sumber); Sales tidak melihat harga beli/margin; relasi mencegah siklus tak masuk akal (mis. produk menjadi aksesori dirinya); `pi_spec_revision` naik saat spek berubah & konten/aset/penawaran terbuka ditandai; dokumen wajib kedaluwarsa memengaruhi R10; panduan; uji browser.
**Risiko:** bentuk spesifikasi berbeda tiap kategori (mitigasi: definisi atribut sebagai data, mulai dari 2–3 kategori pilot).

### Fase 5 — Studio Komunikasi Pemasaran: `clickerp_pi_creative` (M–L)
**Status (2026-12-22):** dibangun; rincian, penyimpangan, dan yang belum terverifikasi: [../product-intelligence-creative.md](../product-intelligence-creative.md).
**Lingkup:** Creative Request, Brief terstruktur, jenis permintaan (desain grafis, fotografi produk, produksi video, brosur & katalog, copy/ilustrasi), DAM (perluasan dokumen: jenis aset, hak guna, produk banyak, status kreatif, versi), katalog/brosur tersusun dengan penyematan versi penawaran, Creative Approval, versi aset, ketergantungan menurut jenis materi (Workflow §Tahap H), papan kanban.
**Acceptance:** materi tanpa harga dapat mulai setelah persetujuan teknis; materi ber-harga tertahan sampai harga disetujui; aset ber-harga otomatis `retired` saat versi berakhir; satu aset banyak produk; revisi berversi dengan batas putaran & eskalasi; hak guna wajib; panduan; uji browser.

### Fase 6 — Konten & Kehadiran Digital: `clickerp_pi_content` (L)
**Lingkup:** `pi.content(+version)`, kalender, ide dari Product Knowledge Base, review editorial, jadwal & **pemeriksaan ulang saat publikasi**, republish/unpublish, registri `pi.website`, `pi.product.website`, `pi.publication`, pemeriksa tautan, deteksi konten usang, SEO metadata, antrean publikasi (`project.task`), Peta Kehadiran (UI/UX §12). **Tahap awal: pencatatan manual URL + pemeriksaan tautan** (DK-10).
**Acceptance:** setiap produk menampilkan semua website + URL di Product 360°; publikasi ditolak bila versi sumber tidak lagi sah; perubahan spesifikasi/penawaran menandai konten `update_needed`; tautan rusak terdeteksi terjadwal (aman dari SSRF: hanya domain terdaftar, batas waktu & ukuran); URL tidak berupa teks bebas; panduan; uji browser.
**Risiko:** variasi CMS (mitigasi: adaptor di Fase 8); performa tautan (mitigasi: antrean & batas).
**Status (2026-12-22):** dibangun (alur terbit belum diuji di peramban); rincian dan penyimpangan: [../product-intelligence-content.md](../product-intelligence-content.md).

### Fase 7 — Analitik & bantuan AI: `clickerp_pi_analytics` (M, bertahap)
**Lingkup:** katalog metrik (definisi, sumber, formula, pemilik), dasbor Permintaan/Sourcing/Komersial/Konten/Kehadiran, tren biaya & harga jual, analisis margin, kedaluwarsa, cakupan publikasi, kinerja pemasok & konten, anomali (harga beli/margin/diskon) memakai `ai_native`, alat AI baca-saja (pencarian produk, perbandingan spesifikasi, ringkasan pemasok, ide konten), prakiraan permintaan produk.
**Acceptance:** setiap metrik punya definisi & sumber tampil di UI; metrik tanpa sumber (mis. traffic) tampil "tidak tersedia", bukan angka palsu; tidak ada alat AI yang mengubah validitas/persetujuan; tiap rekomendasi mencantumkan alasan & sumber; tes akurasi pada data uji.
**Status (2026-12-22):** dibangun; rincian dan penyimpangan: [../product-intelligence-analytics.md](../product-intelligence-analytics.md).

### Fase 8 — Integrasi lanjutan (opsional, per keputusan)
Konektor CMS (mis. dorong publikasi), Search Console/analitik (DK-11), marketplace/sewa (bila modulnya ada & memakai `check_offer_eligibility`), produk jasa/langganan (DK-20). Masing-masing **proyek terpisah** dengan kontrak penegakan.

## 4. Peta dependensi
```
Fase 0 ─► Fase 1 (core) ─┬─► Fase 2 (inquiry) ──────────────┐
                         ├─► Fase 3 (sourcing)  ◄─ peristiwa ┤
                         └─► Fase 4 (dossier) ─► Fase 5 (creative) ─► Fase 6 (content) ─► Fase 7 (analytics) ─► Fase 8
```
Dependensi **modul** (harus DAG, dites otomatis): `inquiry`, `sourcing`, `dossier`, `creative`, `content`, `analytics` → `core`; `content` → `creative`; `creative` → `dossier`(lunak); tidak ada panah dari `core` ke modul PI lain.

## 5. Strategi migrasi & peluncuran
| Aspek | Rencana |
|---|---|
| Produk lama (DK-14) | Status awal `active` dengan penawaran `legacy_unverified` berstatus **bersyarat** (klausa "harga akan dikonfirmasi") dengan tenggat; antrean "validasi data lama" prioritas menurut frekuensi pemakaian |
| Harga lama (`list_price`, pricelist) | Dibaca oleh impor satu kali menjadi versi V1 (draf) → disetujui bertahap; item pricelist bersumber PI diberi penanda |
| Mode | shadow (log) → warn → enforce per kategori; laporan harian "yang akan terblokir" |
| Pelatihan | panduan dalam aplikasi (sudah menjadi bagian DoD) + sesi singkat per peran |
| Cadangan & pemulihan | cadangan sebelum aktivasi enforce; skrip *rollback* hanya mematikan penegakan (tidak menghapus data) |
| Pemantauan awal | Insight "pengecualian melonjak", "penegakan gagal-tertutup", "event dead" |

## 6. Definition of Done (berlaku untuk setiap fase)
1. Tes server menyeluruh + tes integrasi lintas modul + (Fase 1) tes bypass.
2. Regresi seluruh modul ClickERP hijau; pemasangan bersih di database kosong.
3. Panduan pengguna (`data/guide.xml`), `help=` pada field penting, bantuan layar kosong, form sendiri — **ditegakkan tes standar**.
4. Aturan Insight, hak akses, aturan perusahaan, ikon unik.
5. Dokumentasi modul + daftar uji manual browser yang **dijalankan** (bukan hanya ditulis) dan hasilnya dicatat.
6. Peninjauan keamanan: data sensitif (harga beli/margin) hanya bagi yang berhak; tidak ada jalur AI ke aksi terlarang; tidak ada SQL langsung.
7. Pembaruan `docs/KESENJANGAN.md`, `docs/KONVENSI_INTEGRASI.md`, dan blueprint ini bila ada penyimpangan.

## 7. Register risiko
| # | Risiko | Dampak | Kemungkinan | Mitigasi |
|---|---|---|---|---|
| R1 | Penegakan terlalu ketat menghambat penjualan | Tinggi | Sedang | shadow/warn/enforce bertahap; kebijakan per kategori; pengecualian sah cepat |
| R2 | Kebocoran jalur (bypass) tak terdeteksi | Tinggi | Sedang | tes bypass berbasis introspeksi registri; pemeriksa deteksi harian; larangan SQL langsung |
| R3 | Zona waktu/semantik akhir salah | Tinggi | Sedang | satu definisi; DK-21/04; tes batas; tampilan eksplisit zona |
| R4 | Data produk lama berantakan | Sedang | Tinggi | profil data Fase 0; DK-14; antrean validasi |
| R5 | Kinerja evaluasi massal | Sedang | Sedang | evaluasi per batch; cache non-otoritatif; indeks; ukur sejak Fase 1 |
| R6 | Konflik data harga (list_price vs versi) | Tinggi | Sedang | DK-03; `list_price` cermin hanya-baca; item pricelist bersumber PI dilindungi |
| R7 | Ruang lingkup membengkak | Tinggi | Tinggi | fase berurutan; DoD ketat; fitur "fase 8" terpisah |
| R8 | Adopsi rendah (informasi tidak dipakai) | Sedang | Sedang | panduan, inbox per peran, rekomendasi bermanfaat, melibatkan pengguna awal per fase |
| R9 | Kualitas rekomendasi/AI buruk | Sedang | Sedang | AI hanya usulan; alasan & sumber; evaluasi akurasi; tidak untuk keputusan wajib |
| R10 | Penyalahgunaan pengecualian | Tinggi | Rendah–Sedang | peran khusus, sekali pakai, laporan & Insight lonjakan |
| R11 | Biaya impor/kurs salah | Sedang | Sedang | label asumsi; validasi Finance; ambang drift; rincian bertahap |
| R12 | Variasi CMS/website | Sedang | Tinggi | awal manual + pemeriksa tautan; adaptor di Fase 8 |
| R13 | Hak guna aset/klaim pemasaran (**pemilik memutuskan tidak diwajibkan, DK-16**) | Sedang | Sedang | field hak guna & verifikasi klaim tersedia sebagai opsi; Insight menandai aset berklaim tanpa verifikasi; risiko dicatat sebagai diterima pemilik |
| R14 | Antrean peristiwa menumpuk/gagal | Sedang | Rendah | idempotensi, coba ulang, `dead` + Insight, metrik |
| R15 | UI Owl tak teruji di browser (container tanpa browser) | Sedang | Tinggi | uji manual terjadwal tiap fase (bagian DoD); pagar tes aset; laporan pengguna |
| R16 | Konflik dengan modul lain saat perluasan (`crm`, `sale`, `approvals`, `documents`) | Sedang | Sedang | perluasan melalui `_inherit` minimal; tes regresi penuh; kontrak §5 Integration Matrix |

## 8. Status keputusan bisnis (rincian di Master Blueprint §12)
**Semua 23 keputusan sudah dijawab (2026-12-22).** Yang masih memerlukan **isian angka/daftar** sebelum fase terkait dimulai:
| Isian | Pemilik | Dibutuhkan sebelum |
|---|---|---|
| Matriks persetujuan: pita nilai/margin dan pejabat (DK-07) | Manajemen | **penegakan diaktifkan** (Fase 1) |
| Daftar kategori produk + kebijakan per kategori (DK-05) | Product Admin + Management | Fase 1 (mode pengamatan) |
| Ambang dampak harga pemasok % (DK-09) | Pricing Approver | Fase 1C |
| Ambang drift kurs (DK-12) | Finance | Fase 3 |
| Daftar website dan platformnya (DK-10) | Web Manager | Fase 6 |
| Akses Search Console/Analytics (DK-11) | Web Manager | Fase 7 |
| Kebijakan faktur manual: peringatan atau blokir (Spec §7.1) | Finance | Fase 1C |
Dua hal yang **berubah dari rekomendasi awal** dan berdampak ke ruang lingkup: **DK-01** (Inquiry model terpisah, dengan asal Pelanggan/Internal) dan **DK-20** (jasa & langganan sejak awal → Fase 1 lebih besar). **DK-16** (hak guna & klaim tidak diwajibkan) diterima sebagai risiko pemilik; sejak 24 Des 2026 cakupannya dibatasi pada klaim pemasaran, sedangkan angka teknis wajib terverifikasi (**DK-30**).

## 9. Hasil pemeriksaan konsistensi akhir (dilakukan pada penyusunan dokumen)
| Pemeriksaan | Hasil |
|---|---|
| Semua nomor keputusan (DK-01…DK-33) yang dirujuk dokumen mana pun terdaftar di Master Blueprint §12, dan semuanya sudah dijawab pemilik (DK-01…DK-23 pada 2026-12-22, DK-24…DK-33 pada 2026-12-24) | ✔ (diperiksa dengan pencarian teks) |
| Semua rujukan silang bagian (§) antardokumen menunjuk bagian yang benar | ✔ setelah 5 perbaikan (Workflow→Spec §7/§9/§12; Audit→Integration §2; Integration→UI/UX §14) |
| Setiap model `pi.*` yang disebut di dokumen lain didefinisikan di Data Architecture | ✔ (satu penyimpangan — sebuah model `pi.dossier.completeness` — diganti menjadi cache terhitung `pi_dossier_score` pada produk) |
| Kontradiksi **Product Master ↔ Commercial Offer ↔ Customer Quotation Snapshot ↔ Validity Engine** | Tidak ditemukan: status Master (`pi_state`) dan kelayakan dipisah; snapshot memegang salinan beku; masa berlaku penawaran pelanggan ≤ validitas produk; blokir keselamatan menang atas snapshot (Spec §9) |
| Setiap proses punya pemilik data tunggal | ✔ Data §6 & Integration §8 |
| Setiap modul punya kontrak integrasi | ✔ Integration §3, §5, §6 |
| Tidak ada jalur transaksi yang melewati engine | ✔ **dirancang** (Spec §7) — **belum terbukti**; dibuktikan oleh tes bypass Fase 1 |
| Roadmap tidak mengasumsikan modul belum ada | ✔ hanya bergantung pada modul di Audit §3 dan fase sebelumnya; Discovery pada Fase 2 sementara dibuat sebagai tugas karena `pi_sourcing` baru di Fase 3 |
| Ketergantungan sirkular | ✔ tidak ada pada rancangan (DAG; dites otomatis di Fase 1) |
Catatan: pemeriksaan ini dilakukan dengan membaca dan pencarian teks; belum ada alat verifikasi formal. Penyimpangan yang ditemukan kemudian akan dicatat pada dokumen terkait.

## 10. Yang dapat dimulai **tanpa** menunggu persetujuan blueprint?
Tidak ada pekerjaan implementasi. Satu-satunya langkah yang disarankan setelah persetujuan adalah **Fase 0** (keputusan + zona waktu + profil data). Fase 1 dimulai setelah keputusan prasyaratnya selesai.
