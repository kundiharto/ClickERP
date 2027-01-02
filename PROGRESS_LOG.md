# PROGRESS_LOG — ClickERP

(Dibuat bersama modul Mesin Alamat; riwayat sebelumnya ada di `git log` dan `docs/KESENJANGAN.md`.)

## 2026-12-20 — Mesin Alamat (`clickerp_address`), branch `feat/address-engine`

### Fase 0 — Audit repo
- Tidak ada `CLAUDE.md`, `MASTER_ROADMAP.md`, `PROGRESS_LOG.md`, `PR_TERAKHIR.md` sebelumnya (dibuat sekarang); acuan: `docs/KONVENSI_INTEGRASI.md`, `docs/IZIN_DAN_PERAN.md`, `docs/KESENJANGAN.md`.
- Core Odoo 20: `res.partner` punya `street/street2/zip/city/state_id/country_id/city_id`; `base_address_extended` terpasang (`res.city`, **0 baris**); `res.country.state` 2130 baris bawaan; `res.country` tanpa `zip_regex/has_districts`. PostgreSQL 16: **pg_trgm tersedia dan terpasang**, `unaccent` tersedia (tidak dipakai).
- Odoo 20: `ir.rule` sudah digantikan `ir.access` (baris tanpa grup = pembatas global, dengan grup = izin berdomain) — hak akses ditulis di `security/ir.access.csv`.
- Peta file: modul baru `addons/clickerp_address/` — `models/{region,partner_address,service,seeder,hosts,snapshot,settings}.py`, `lib/{text,parser}.py`, `cli/seed_addresses.py`, `controllers/main.py`, `data/{country,alias}_data.xml`, `views/*`, `static/src/{components,hygiene}`, `tests/`.

### Fase 1 — Skema non-destruktif ✅
Semua kolom/data lama dipertahankan. Model: kecamatan, kelurahan, kode pos (`dedupe_key`, `priority`), alias, alamat terpadu, snapshot (SO/PO/faktur/pengiriman), kolom bantu partner/lead/perusahaan/gudang, alamat pribadi karyawan (aturan akses HR). Backfill `legacy` idempoten (`post_init_hook`). Instal bersih di DB `clickerp`.

### Fase 2 — Seeder ✅
CLI `seed_addresses` (+ `--source-dir/--countries/--only/--dry-run/--download/--batch-size`), UPSERT idempoten, ringkasan inserted/updated/skipped/rejected. Dry-run via CLI diuji terhadap fixture.

### Fase 3 — AddressService ✅
Lookup bertingkat (exact→alias→prefix→contains→pg_trgm), reverse lookup, validasi, format, snapshot, duplikat lunak, parser Indonesia, hook parser eksternal (nonaktif), API Hygiene admin, controller `jsonrpc`.

### Fase 4 — Komponen Owl ⚠️
`AddressInput`, `AddressSnapshot`, halaman Address Hygiene ditulis dan dipasang di kontak, perusahaan, gudang, lead, alamat terpadu, dokumen. **Belum dieksekusi di browser** (hanya cek sintaks JS dengan `node --check` dan validasi view saat instal).

### Fase 5 — Tes & dokumen ✅
`/clickerp_address`: 27 tes lulus. Regresi `/clickerp_roles` + `/clickerp_subscriptions`: 118 tes lulus (0 gagal). Dokumen: `docs/address-engine.md`, `ATTRIBUTIONS.md`, `PR_TERAKHIR.md`.

## 2026-12-20 — Anti-Duplicate Engine 4 Lapis + adapter Places (`clickerp_partner_dedupe`), branch `feat/partner-dedupe-places`

### Fase 0 — Audit repo ✅
- Branch dibuat dari `feat/address-engine` (HEAD = `7366eef`, E1 langganan). **`clickerp_address` belum di-commit/digabung** (folder untracked di working tree yang sama) → integrasi dibuat **opsional** (tanpa `depends`; dicek lewat `'clickerp.address.service' in env`) dan dicatat di `PR_TERAKHIR.md`.
- Dokumen acuan: tidak ada `CLAUDE.md`/`MASTER_ROADMAP.md`; dipakai `docs/KONVENSI_INTEGRASI.md`, `docs/IZIN_DAN_PERAN.md`, `docs/address-engine.md`. Aturan: tiap model ber-`company_id` wajib baris `ir.access.csv` tanpa grup (aturan perusahaan); grup perlu `privilege_id`.
- Stack: Odoo 20.0 Community (submodule `./odoo`, tidak diedit), Python 3.12.16, PostgreSQL 16 (**pg_trgm tersedia & terpasang** di DB `clickerp`). **Library `phonenumbers` TIDAK terpasang** di image → normalizer memakai fallback deterministik ID (otomatis memakai `phonenumbers` bila nanti dipasang; dicatat di PR_TERAKHIR). `requests` 2.31 tersedia.
- Field identitas lokal di `res.partner` Odoo 20: hanya `vat`, `phone`, `email` (tidak ada `mobile`, `company_registry`; modul `l10n_id` **tidak** menambah field NPWP/NIK/NITKU/PKP di partner). Maka: NPWP bersumber dari `vat`; `NIK` dan `NITKU` ditambah sebagai field sumber baru (`clickerp_nik` terbatas RBAC, `nitku_code`). `mobile_e164` diturunkan dari `phone` bila berupa nomor seluler (+628…).
- Wizard merge bawaan `base.partner.merge.automatic.wizard`: memindah FK (`_update_foreign_keys`, `_update_reference_fields`, `_merge_bank_accounts`) lewat SQL generik yang aman-unik, tetapi lalu **`unlink()` partner sumber** (hard-delete) dan maks 3 partner, butuh email sama. → `partner.safe.merge.wizard` MEMBUNGKUS tiga metode pemindah FK itu (bukan `_merge`), lalu **arsip** loser + `merged_into_id`, bukan hapus.
- Model yang merujuk partner (dihitung di preview merge): `sale.order`, `purchase.order`, `account.move` (faktur), `account.payment`, `stock.picking`, `crm.lead`, `res.partner` (anak), `hr.employee` (`work_contact_id`), `mail.activity`, `mail.message` (chatter); model custom ClickERP ikut terpindah lewat penelusuran FK generik. Modul terpasang di DB dev: account, crm, hr, purchase, sale, stock, contacts, l10n_id, clickerp_address.
- RBAC: grup baru `group_partner_dedupe_manager` (dimasukkan ke `base.group_system`). Multi-company: semua model baru ber-`company_id` + aturan perusahaan; pencarian kandidat dibatasi `company_id in (False, perusahaan)`. Chatter: `res.partner` mewarisi `mail.thread` → alasan override & ringkasan merge ditulis di chatter.

### Peta file (modul baru `addons/clickerp_partner_dedupe/`)
`services/normalizer.py` (murni Python) · `services/place_providers/{base,google,photon,session}.py` · `models/{res_partner,partner_alias,dedupe_service,duplicate_candidate,merge_wizard,merge_log,place_service,settings,crm_lead}.py` · `controllers/main.py` · `security/*` · `views/*` · `data/*` · `static/src/radar/*` (Owl) · `tests/*`. Dokumen: `docs/partner-dedupe-and-places.md`.

### Fase 1 — Normalisasi + field bayangan ✅
`services/normalizer.py` murni Python; field bayangan turunan-tersimpan di `res.partner` (nama/telepon/email/NPWP/NIK/alamat), `nitku_code`, `clickerp_nik` (RBAC), `external_place_*`, `partner_alias_ids`, `duplicate_override_*`, `merged_into_id`. `post_init_hook`: `CREATE EXTENSION IF NOT EXISTS pg_trgm` (fallback anggun) + indeks GIN `name_normalized`; backfill idempoten. **Temuan:** `is_company` Odoo 20 diturunkan dari NPWP → deteksi perusahaan berbasis badan hukum (`normalize_name_auto`); bug ini ketahuan lewat tes dan diperbaiki.
### Fase 2 — Service dedupe ✅
`partner.dedupe.service`: HARD BLOCK (NPWP/NIK/ID tempat, tanpa UNIQUE pada email/telepon/nama), `find_candidates`, `evaluate_incoming_partner`, override `warn|require_reason` (+chatter), petunjuk hierarki, fallback difflib tanpa pg_trgm.
### Fase 3 — Radar, kandidat, Safe Merge ✅ (UI Owl ⚠️ belum dijalankan di browser)
`partner.duplicate.candidate` (+cron berbatch berkursor), menu Kebersihan Duplikat, `partner.safe.merge.wizard` (savepoint, FK bawaan Odoo tanpa unlink, alias, jejak/snapshot, arsip), guard unlink, grup `group_partner_dedupe_manager`.
### Fase 4 — Adapter Places ✅ (default `none`)
`GooglePlacesProvider` (Places API New, diverifikasi dokumentasi resmi), `OsmPhotonProvider`, `SessionTokenStore`, `partner.place.service` (rate limit, degradasi anggun, draf saja), pengaturan BYOK.
### Fase 5 — Tes & dokumen ✅
`/clickerp_partner_dedupe`: 31 tes lulus (normalizer, adapter dengan HTTP mock, integrasi). Dokumen: `docs/partner-dedupe-and-places.md`.

## 2026-12-22 — Smart Pricing Engine (`clickerp_pi_pricing`), branch `feat/pricing-engine`

- **Fase 0 — Pemetaan ✅** Tidak ada sumber kebenaran kedua: harga disetujui tetap di `pi.offer.version`, biaya di `pi.cost.analysis`, persetujuan di `clickerp_approvals`. Tabel di `docs/product-intelligence-pricing.md` §1. (`MASTER_ROADMAP.md` tidak ada di repo.)
- **Fase 1 — Model dan layanan ✅** Profil, aturan, lembar biaya, log yang tidak dapat diubah, `lib/calculator.py` (`Decimal`, tanpa AI).
- **Fase 2 — Izin, override, gerbang ✅** Dua tingkat persetujuan, persetujuan gugur bila masukannya berubah, penawaran ditahan bila ada harga di bawah batas.
- **Fase 3 — Layar ✅** Kolom harga dan panel tiga jangkar di Inquiry, dialog override, antrean di halaman Persetujuan. Diperiksa di peramban (rincian di `PR_TERAKHIR.md`).
- **Fase 4 — Tes ✅** Lihat `PR_TERAKHIR.md`.
- **Fase 5 — Dokumen ✅**
- **Pelajaran:** field yang `readonly` di daftar one2many membuat klien membuang nilai yang diketik di form barisnya, tanpa pesan. Tes server tidak menangkapnya; kini dijaga tes arsitektur tampilan.

## 2026-12-23 — Integrasi WhatsApp Tahap 1 + riwayat PJ (`clickerp_wa_hub`, `clickerp_ownership`), branch `feat/omni-wa-hub-rbac-h1`

### Fase 0 — Dokumen ✅
`docs/smart-whatsapp/` disesuaikan dengan K1–K15; tabel keputusan hanya ada di README supaya tidak berbeda antar-dokumen. Baru: `11-KONTRAK-OMNICRM.md` (environment, endpoint, webhook, kontrak H3). Repo ini tidak punya `CLAUDE.md` dan `MASTER_ROADMAP.md`; roadmap fitur ini di `docs/smart-whatsapp/07-ROADMAP.md`.

### Fase 1 — Model ✅
Sebelas model `clickerp.wa.*` (pemetaan dari nama tabel tugas: `docs/smart-whatsapp/05` bagian 2) dan `clickerp.ownership.history` yang hanya bertambah. Tautan penilaian Helpdesk: GET hanya menampilkan formulir, POST yang menyimpan.

### Fase 2 — Izin dan klien OmniCRM ✅
Satu evaluator 3 sumbu dengan pilihan nomor 3 tingkat, delegasi berbatas waktu, CS Ringkasan Terbatas, bukti pengguna JWT, outbox, pencocokan status, webhook HMAC. Kontrak dicocokkan dengan cabang `feat/clickerp-wa-acl-sync` di repo OmniCRM.
**Temuan:** peran Staf Penjualan membuka semua dokumen penjualan, sehingga aturan akses saja tidak mencegah Sales A mengirim penawaran Sales B. Evaluator menambah pemeriksaan PJ.

### Fase 3 — Layar ✅
Kirim WA, lencana WA, riwayat, pemilih kontak, Koreksi Atribusi, menu WhatsApp, 7 templat bawaan. 0 field wajib baru di dokumen.
**Cacat yang hanya terlihat di peramban, sudah diperbaiki:** pratinjau pesan kosong; editor hanya memakai separuh lebar; layar riwayat gagal terbuka.

### Fase 4 — Pengujian
- Modul baru dan Helpdesk, kode final, kunci AI kosong: **106 tes, 0 gagal**.
- Regresi seluruh modul ClickERP: **1.454 tes, 0 gagal, 1 galat**. Galatnya `TestGuideAssets.test_banner_in_backend_bundle` habis waktu HTTP saat tiga suite berjalan bersamaan; diulang sendirian bersama suite `clickerp_guide`, 14 dari 14 lulus.
- Diperiksa di peramban terhadap OmniCRM tiruan: kirim penawaran, pilih kontak ganda, status dibaca dan dibalas, halaman tautan pelanggan, layar kirim sebagai pengganti, Riwayat PJ, dan 11 layar menu WhatsApp.
- **Belum diuji:** OmniCRM sebenarnya dan nomor WhatsApp nyata.

### Tahap A — Penutup celah, PDF, pemasangan ✅
Jenis dokumen ditambah admin, penawaran pemasok, `CLICKERP_PUBLIC_URL`, `wkhtmltopdf`, logo utuh. Regresi di salinan database `clickerp`: 1.465 tes, 2 gagal, keduanya juga gagal dengan kode `master` sebelumnya.
**Pelajaran:** tampilan (`ir.ui.view`) baru di `clickerp_brand` menggagalkan pembaruan di database yang memasang Website, karena kolom `visibility` wajib terisi dan `website` dimuat belakangan. Hanya terlihat di salinan database asli.

## 2026-12-23 — Kampanye WhatsApp (`clickerp_wa_marketing`), Tahap B ✅
Langkah **Kirim WhatsApp** menumpang mesin kampanye dan antrean yang sudah ada; tidak ada jalur kirim kedua. Izin, STOP, dan keadaan dokumen diperiksa dua kali: saat langkah berjalan dan tepat sebelum kirim. Hasil tes ada di `PR_TERAKHIR.md`.
**Pelajaran:** setiap modul wajib punya ikon sendiri (`TestUx.test_01`), dan pengguna pemasaran biasa tidak berhak membaca `ir.model.fields`, jadi uji alur dengan pengguna biasa, bukan admin.

## 2026-12-24 — Kinerja Kerja (`clickerp_performance`), branch `feat/work-performance`

- **Fase 0 — Pemetaan ✅** Kalender, cuti, karyawan, antrean peristiwa, persetujuan, penilaian, penghubung OmniCRM, dan Rekomendasi dipakai ulang. Yang baru hanya kebijakan SLA, buku catatan waktu, KPI, periode, dan kapasitas. Tabelnya di `docs/work-performance.md` §1. (`CLAUDE.md` dan `MASTER_ROADMAP.md` tidak ada; padanannya `docs/DAFTAR_TUGAS.md` dan `docs/KESENJANGAN.md`.)
- **Fase 1 — Mesin ✅** Jam kerja, siklus SLA, kapasitas, dan nilai. Aritmetikanya di `lib/`, tanpa ORM dan tanpa AI. Buku catatan dijaga pemicu PostgreSQL.
- **Fase 2 — Pengait ✅** 14 jenis pekerjaan lewat `clickerp_roles/models/work_hooks.py`, tanpa isian baru di formulirnya. Persetujuan kini bisa berurutan dan didelegasikan.
- **Fase 3 — API dan izin ✅** Kunci API pengguna, 9 izin, peran baru Direktur atau Pemilik.
- **Fase 4 — Layar ✅** 11 halaman, menu, panduan, dan konfigurasi.
- **Fase 5 — Pemeriksaan** Hasil tes dan peramban ada di `PR_TERAKHIR.md`.
- **Fase 6 — Dokumen ✅**
- **Pelajaran:** aksi jendela yang dipanggil lewat `orm.call` harus membawa `views`; tanpa itu tombolnya gagal di peramban, padahal tes server lulus. `auth='bearer'` menolak sesi biasa, jadi pemanggil API wajib memakai kunci.

## 2026-12-24 — Proyek & Tugas (`clickerp_project`, `clickerp_roles`), branch `feat/kelola-kerja`

- **Audit ✅** Kode dibaca dulu, lalu 49 kemampuan dibandingkan: 19 dipertahankan, 13 dilewati, 17 dikerjakan atau dijadwalkan. `docs/kelola-kerja/KEPUTUSAN.md`.
- **Tahap 1 ✅** Mixin tugas di 13 dokumen, hak pelaksana, dan Pekerjaan Saya. Kolom asal tugas yang sudah ada dipakai ulang; tidak ada tabel tugas kedua.
- **Tahap 2 ✅** Tugas masuk Kinerja Kerja dan Insights, dengan pencegah hitung ganda.
- **Tahap 3 ✅** Batas per tahap, linimasa, status persetujuan lewat mixin, saringan pribadi, dan kabar penanggung jawab baru.
- **Tahap 3a ✅** Arah diubah atas masukan pemilik produk: fiturnya tidak boleh menambah klik. Daftar kerja terisi dari dokumen, tugas selesai bersama dokumennya, dan fitur perencanaan mati sejak awal.
- **Dokumen ✅** `docs/kelola-kerja/`. Angka tes ada di `PR_TERAKHIR.md`.
- **Pelajaran:** tombol di kepala daftar selalu mengirim id baris, jadi metodenya tidak boleh `@api.model`; tes yang memanggil metodenya langsung tidak menangkapnya. Templat kabar bawaan membaca `user_id`, sehingga dokumen ber-`owner_id` perlu templat sendiri. Tata letak linimasa yang salah juga hanya terlihat di peramban. Kelengkapan fitur bukan ukurannya: tanyakan dulu berapa klik yang bertambah bagi penggunanya.

## 2026-12-24 — ClickERP Insights (`clickerp_insights`, `clickerp_roles`), branch `feat/insights-engine`

- **Fase 0 — Audit ✅** `docs/insights/CLICKERP_INSIGHTS_ARCHITECTURE_AUDIT.md`. Yang ada diperluas, bukan diganti.
- **Fase 1–2 — Konteks dan proses ✅** 17 jenis dokumen dan 15 proses. Status tetap milik dokumennya; tidak ada status kedua dan tidak ada graph database.
- **Fase 3 — Aturan ✅** Syarat bertipe tanpa SQL atau kode, kasus uji wajib, versi, Rule Studio, dan 22 aturan bawaan.
- **Fase 4–5 — Rekomendasi dan tindakan ✅** Fakta, dugaan, dan prediksi dibedakan. Tindakan sensitif lewat Persetujuan dan diperiksa ulang tepat sebelum berjalan.
- **Fase 6 — Peran ✅** Penerima harus boleh membaca dokumen dan setiap data yang dipakai aturannya.
- **Fase 7 — Integrasi ⚠️** Peristiwa, SLA, dan persetujuan berjalan. WhatsApp, email, dan OmniCRM belum dicoba dengan layanan nyata.
- **Fase 8 — Layar ✅** Diperiksa di peramban.
- **Fase 9 — Pengujian ✅** Angkanya di `PR_TERAKHIR.md`, termasuk hasil di salinan data harian.
- **Fase 10 — Dokumen ✅** `docs/insights/`, dan `MASTER_ROADMAP.md` dibuat baru.
- **Pelajaran:** `min()` dengan satuan campuran di SCSS menggagalkan seluruh bundel CSS, dan hanya terlihat di peramban. Peristiwa yang sengaja ditunda membuat tes modul lain yang menghitung antrean ikut gagal, jadi regresi penuh tetap perlu walau suite modulnya lulus.

## 2026-12-24 — Katalog Instrumen, Fase P0 (`clickerp_pi_measure`, `clickerp_pi_capability`), branch `feat/pi-capability`

**Keputusan pemilik** dicatat di Master Blueprint §12: DK-24…DK-28 (master, satuan, basis, verifikasi, industri) untuk P0, dan DK-29…DK-33 (merek, angka teknis vs klaim, log pencarian, OmniCRM, situs) untuk P1–P3.

**Klarifikasi DK-16 (22 Des 2026):** keputusan itu tidak dicabut, hanya diperjelas. Hak guna aset dan klaim pemasaran tetap opsional (`unverified_claim`, tidak memblokir). Angka dan fakta teknis wajib terverifikasi sebelum tampil sebagai fakta resmi (DK-30).

- **Master ✅** `seed_catalog_master` idempoten: jalan kedua membuat 0 dan mengubah 0. 218 kategori, 96 parameter, 268 satuan, 42 industri.
- **Mesin satuan ✅** Terpisah dari UoM transaksi. Bolak-balik diuji untuk setiap pasangan satuan terbuka, dan tiap skala punya angka acuan yang ditulis terpisah dari data seed.
- **Kekerasan ✅** Tabel kosong, templat kosong, dan impor yang aman. Tesnya memakai angka buatan.
- **Verifikasi ✅** Smart Four-Eyes, tercatat di `pi.decision`.
- **Kategori ✅** Usulkan Kategori dengan pemeriksaan kemiripan.
- **Kemampuan ✅** Seri dan varian, tempel datasheet, baris siap isi, dan pencarian lintas satuan.
- **Penggabungan ✅** Produk dan kategori yang digabung membawa kemampuan, preset, industri, kategori sekunder, dan sinonimnya. Seed ulang mengikuti kategori penggantinya.
- **Data nyata ✅** Dipasang di salinan database `clickerp`: 35 detik tanpa galat. Produk, UoM, stok, pesanan, dan pembelian sebelum dan sesudahnya sama persis.
- **P1–P3:** belum dikerjakan. Titik sambung industri di Inquiry ada di `docs/product-intelligence-capability.md`.
- **Pelajaran:** `CHECK` bernilai NULL dianggap lolos, jadi kolom centang yang belum diisi perlu `IS TRUE`. Mengarsipkan lalu membuat rekaman pengganti butuh `flush_recordset()` di antaranya, karena indeks unik parsial memeriksa saat INSERT. Larangan nama kembar semula menolak semua kategori; tes inti Odoo menunjukkan itu terlalu ketat, jadi kini hanya kategori katalog yang dijaga.

## 2026-12-24 — Insights menjadi pusat tindakan, Rilis 1 (`clickerp_insights`, `clickerp_roles`, `clickerp_wa_hub`), branch `feat/insights-tindakan`

- **Audit dan cetak biru ✅** `docs/insights/CETAK_BIRU_ACTION_CENTER.md`, disetujui. Yang ada diperluas, tidak dibangun ulang.
- **Fase 1 ✅** Hasil yang diharapkan, kesegaran data, dan dokumen terdampak pada ringkasan. Hanya data nyata.
- **Fase 2 ✅** Registri mencatat tingkat, versi, modul pemilik, konfirmasi, aturan mengulang, dan kelas otomasi.
- **Fase 3 ✅** Upaya yang tertahan kini tercatat. Kondisi diperiksa lagi saat **Kirim** ditekan, bukan hanya saat draf dibuka.
- **Fase 4 ✅** Satu tindakan utama di panel dan lampu, kemajuan, dan riwayat tindakan. Jalur yang tidak bisa dipakai tampil sebagai alasan, bukan tombol.
- **Fase 5 ⚠️** Status WhatsApp dan email kembali ke rekomendasinya. Diuji dengan OmniCRM dan pengirim email tiruan; layanan nyata belum.
- **Fase 6 ✅** Status tindakan terpisah dari status rekomendasi. Gagal tidak menutup, dan terkirim yang belakangan gagal membuka lagi.
- **Fase 7 ✅** 4 aturan baru dan urutan tombol yang tetap. AI hanya menjelaskan.
- **Fase 8 dan 9:** belum dikerjakan (Rilis 3 dan 2).
- **Fase 10 ✅** Angkanya di `PR_TERAKHIR.md`.
- **Migrasi:** hanya kolom baru dan satu penjadwal, tanpa mengubah data lama. Aturan dan templat baru terpasang saat pembaruan; yang sudah diubah pengguna tidak ditimpa.
- **Pelajaran:** jangan menulis data sendiri dari dalam transaksi pengiriman email: bila gagal, email yang sudah keluar dikirim ulang. Titipkan ke penjadwal, lalu baca hasilnya sesudahnya. `mail.mail` juga menulis status gagal sementara sebelum mengirim. Tiga cacat hanya terlihat di peramban: memuat ulang halaman sesudah kirim menutup panelnya, panel yang sudah ditinggalkan menampilkan galat palsu, dan lampu masih menawarkan pesan yang sudah antre.

## 2026-12-24 — Insights Rilis 2: operasional (`clickerp_insights`, `clickerp_roles`), branch `feat/insights-operasional`

- **Audit dan rancangan ✅** `docs/insights/CETAK_BIRU_RILIS_2.md`, disetujui.
- **Lingkup per fakta ✅** Pesanan terkonfirmasi dan tagihan pemasok bisa dinilai tanpa melebarkan aturan lama.
- **Dokumen baru ✅** Prospek, pengiriman, titik pesan ulang, dan tiket. Tidak ada pengait baru di jalur penyimpanan stok atau faktur.
- **11 aturan baru ✅** Semuanya terjadwal, dengan contoh uji. `po_late` mendapat email ke pemasok, hanya bila aturannya belum pernah diubah.
- **Tombol ✅** Buat Faktur dan Catat Pembayaran hanya membuka layar resminya. Cek Ketersediaan dilaporkan gagal bila stoknya masih kurang. Buat Permintaan Pembelian menghasilkan draf setelah konfirmasi.
- **Ringkasan ganda ✅** Disembunyikan bila semua dokumennya sudah tampil sendiri.
- **Pemeriksaan independen ✅** 6 cacat penting dan 13 catatan kecil; tindak lanjutnya di `PR_TERAKHIR.md`.
- **Belum:** Rilis 3 (otomasi). Produksi sengaja tidak termasuk.
- **Migrasi:** tidak ada kolom baru.
- **Pelajaran:** nilai siap pakai di dokumen sering bukan yang dibayangkan. `amount_to_invoice` tidak mengurangi uang muka, `invoice_date_due` adalah cicilan terakhir, `sla_deadline` kosong begitu targetnya terlewat, dan titik pesan ulang buatan sistem dihapus sesudah dipesan. Tes yang menulis keadaan lewat SQL bisa menguji keadaan yang tidak pernah terjadi; pakai jalur aslinya.

## 2026-12-24 — Katalog Instrumen, Fase P1: Master Merek (`clickerp_pi_measure`), branch `feat/master-merek`

- **Master ✅** `pi.brand`: nama, Nama Lain, negara, status, dan nama ternormalisasi yang unik di database.
- **Teks lama ✅** `pi_brand` tetap ada dan mengikuti master. Harga, Inquiry, dan pencocokan produk ganda kini mengenali Nama Lain.
- **Usulkan Merek ✅** Tidak dibuat sebagai layar terpisah seperti kategori: mengetik merek baru di produk sudah menjadi usulan, supaya tidak ada klik tambahan.
- **Gabungkan Merek ✅** Produk pindah tanpa menaikkan revisi spesifikasi.
- **Migrasi ✅** Idempoten, untuk pemasangan baru dan pemutakhiran.
- **Sisa P1:** formulir produk bertab dan spesifikasi bertipe, pemindahan atribut angka lama ke Kemampuan, dan syarat angka terverifikasi (DK-30).
- **Pelajaran:** OdooBot memegang grup Admin Produk, jadi `has_group` saja tidak cukup untuk membedakan keputusan orang dari proses otomatis.

## 2026-12-25 — Laporan Penjualan & Pemasaran (`clickerp_sales_marketing_report`), branch `feat/sales-marketing-report-mvp`

- **Audit ✅** `SALES_MARKETING_REPORT_ARCHITECTURE_AUDIT.md`, dicocokkan ulang dengan `master` 59b5d9f.
- **Mesin hitung ✅** Satu tempat rumus untuk layar, PDF, XLSX, CSV, dan laporan terkunci. Memakai `Decimal`, `Asia/Jakarta`, dan tanpa AI.
- **Target dan skor ✅** Bobot per peran, prorata, dan aturan untuk target nol, data kosong, dan data yang terlalu sedikit.
- **Penguncian ✅** Atomik, bernomor, tidak bisa diubah di database, dengan revisi resmi.
- **Layar ✅** Dasbor Eksekutif, Laporan Tim, Scorecard Sales, dan Target, dengan telusur ke dokumennya.
- **Tanda tangan dan persetujuan ✅** Memakai Sign dan Persetujuan yang ada, dipasang di `clickerp_roles`. Gerbangnya mati sejak awal.
- **Belum:** isian pesaing pada penawaran yang kalah, saran di Insights, dan bab tutorial bergambar.
- **Migrasi:** dua kolom waktu di pesanan, terisi oleh sistem. Tidak ada skrip dan tidak ada data lama yang diubah.
- **Pelajaran:** kolom tersimpan yang mengikuti kolom lain ditulis lewat `UPDATE` kedua, sehingga pemicu pengunci menolak barisnya sendiri. Riwayat kosong harus dikirim ke grafik sebagai kosong, bukan nol. Pembanding untuk periode berjalan harus sama panjangnya; bila tidak, setiap awal bulan tampak turun. Tes yang membuat PDF sungguhan harus memakai `allow_pdf_render()`; tanpa itu tesnya macet di database baru. Batas grup di templat Sign hanya cocok dengan grup yang diberikan langsung, jadi paket peran harus ikut disebut.

## 2026-12-26 — Pusat Panduan (`clickerp_help`, `docs/tutorials`), branch `feat/tutorials-framework-help-center`

- **Audit menu ✅** 745 menu, 688 alamat, izin, dan berkas buktinya, dibaca dari server yang berjalan. 573 aktif, 158 mati, 14 sebagian, dan 11 gap.
- **Registry ✅** 114 kasus untuk 11 peran dan rantai lintas peran. Tiga ditulis lengkap dan dicoba di layar: SLB-L1-02, SLB-L3-01, dan E2E-L3-02.
- **Daftar peluang ✅** Disimpan di luar repo karena repo ini publik. Alat dan aplikasinya jalan tanpa berkas itu.
- **Alat ✅** `validate`, `build-index`, `tinjau`, `verifikasi`, `peta`, dan `rekap`, tanpa pustaka tambahan.
- **Layar ✅** Pusat Panduan, tombol **?**, dan usulan dari pengguna. Penyaringan hak terjadi di server.
- **Belum:** 111 kasus, perbaikan peluang selain lima yang pertama, dan status untuk usulan pengguna.
- **Migrasi:** satu tabel baru, `tutorial_friction_feedback`. Tidak ada data lama yang diubah.
- **Pelajaran:** langkah yang lolos lewat kode belum tentu cocok di layar. Tombol Penawaran Cepat baru muncul setelah inquiry disegarkan, dan sales ternyata melihat Batas Bawah. Fokus dan gulir setelah perubahan keadaan harus menunggu `onPatched`, bukan `requestAnimationFrame`. Server tiruan di tes antarmuka memakai `onRpc(..., { pure: true })`, karena `mockFetch` tertimpa.

## 2026-12-26 — Penyetuju yang mengajukan sendiri (FRIC-APV-02), branch `fix/penyetuju-permintaan-sendiri`

- **Aturan ✅** Penyetuju kategori yang ikut mengajukan digantikan atasannya. Tanpa atasan yang bisa memutuskan, ia memutuskan sendiri dan riwayatnya mencatat itu.
- **Cakupan ✅** Permintaan umum, gerbang transaksi, dan pengecualian tagihan. Diskon, harga, pemasok, dan konten menyusun penyetujunya sendiri, jadi tidak berubah.
- **Migrasi:** tidak ada.
- **Pelajaran:** atasan dicari ke atas sampai ada yang punya akun aktif di perusahaan yang sama, dengan penjaga untuk data karyawan yang melingkar.

## 2026-12-26 — Diskon dan harga khusus ikut ke atasan, branch `fix/diskon-ke-atasan`

- **Aturan ✅** Penyetuju Diskon yang mengajukan sendiri diputuskan atasan terdekatnya yang juga Penyetuju Diskon. Tanpa atasan seperti itu, ia memutuskan sendiri. Satu tempat: `_approval_superior` di pola `pi.sourcing.approvable`.
- **Layar ✅** Nama atasan tertulis di jendela pengajuan, dan tombol **Ajukan & Setujui** hilang bila ia yang memutuskan.
- **Migrasi:** tidak ada.
- **Pelajaran:** atasan diperiksa lagi saat memutuskan, bukan hanya saat mengajukan, karena data karyawan bisa berubah di antaranya.

## 2026-12-26 — Kasus harian Pusat Panduan, branch `docs/panduan-harian`

- **Isi ✅** Sembilan kasus L1: SLB-L1-01, SLB-L1-03, ADS-L1-01 sampai 03, FIN-L1-01 sampai 03, dan GDG-L1-01. Alur utamanya dicoba di layar memakai salinan data simulasi 2026, dengan akun Penjualan, Layanan, Akuntan, dan Gudang.
- **Audit menu ✅** Diulang; tidak ada menu yang berubah.
- **Tes ✅** Dua tes menganggap setiap kasus punya temuan. Kasus yang memang lancar kini diterima.
- **Belum:** 102 kasus, dan pemeriksaan isi oleh orang yang mengerjakannya sehari-hari. Pengiriman WhatsApp dan pembacaan struk belum dicoba, karena keduanya belum disiapkan di salinan uji.
- **Migrasi:** tidak ada.
- **Pelajaran:** tautan `/help/...` ke kasus peran lain bisa berakhir 403, jadi periksa dengan akun pembacanya. Menu yang dibuka lewat aksi server memunculkan konfirmasi bila dibuka dari tautan; pakai nama menunya di artikel.

## 2026-12-26 — Satu kasus untuk setiap peran, branch `docs/panduan-gelombang-3`

- **Isi ✅** Sembilan kasus: MGT-L1-01, SLB-L2-04, PUR-L1-01, QCK-L1-01, PRD-L1-01, HRG-L1-02, ITM-L1-02, SLP-L1-01, dan GDG-L2-01. Alur utamanya dicoba di layar memakai salinan data simulasi 2026 dan akun menurut perannya.
- **Cacat yang ditemukan saat mencobanya ✅** Jendela email tertutup bagi yang bukan Penjualan, berkas dari halaman rekaman tidak tertaut, dan pita mutu tampil di setiap order produksi. Ketiganya diperbaiki dengan tes.
- **Belum:** 93 kasus, dan pemeriksaan isi oleh orang yang mengerjakannya sehari-hari.
- **Migrasi:** tidak ada.
- **Pelajaran:** field hitung non-simpan yang membaca model terbatas harus `compute_sudo`, karena formulirnya dibuka semua orang. Rekaman kosong yang dipakai sebagai nilai Char tersimpan sebagai teks nama modelnya, bukan kosong.

## 2026-12-26 — Delapan rantai lintas peran, branch `docs/panduan-rantai`

- **Isi ✅** E2E-L2-01, E2E-L3-01, E2E-L3-03 sampai L3-06, E2E-L4-01, dan E2E-L4-02. Bersama E2E-L3-02, kesembilan rantai sudah lengkap. Setiap rantai dijalankan sampai akhir di salinan data simulasi 2026 dengan akun menurut perannya; layar kuncinya dilihat di peramban, sisanya lewat fungsi yang sama dengan tombolnya.
- **Cacat yang ditemukan saat mencobanya ✅** Tautan layar di Pusat Panduan memunculkan jendela konfirmasi berbahasa Inggris untuk layar yang dibuka lewat aksi server. Kini layarnya dibuka seperti dari menu, dan menunya ikut berganti.
- **Belum:** 85 kasus, dan pemeriksaan isi oleh orang yang mengerjakannya sehari-hari.
- **Migrasi:** tidak ada.
- **Pelajaran:** isian `location_id` transfer tersembunyi tanpa hak banyak lokasi, jadi saran di dokumen harus dicoba dengan akun perannya, bukan administrator. Faktur uang muka menyalin termin pesanan. Perubahan hak peran bisa membuat panduan keliru tanpa ada tes yang gagal, jadi rantainya dijalankan ulang dengan akun satu peran.

## 2026-12-26 — Kasus khusus tiap peran, branch `docs/panduan-khusus`

- **Isi ✅** 21 kasus L3: SLB-L3-02 sampai 04, SLP-L3-01, ADS-L3-01 dan 02, FIN-L3-01, PUR-L3-01, GDG-L3-01 dan 02, QCK-L3-01 dan 02, PRD-L3-01 sampai 03, ITM-L3-01 sampai 03, HRG-L3-01 dan 02, serta MGT-L3-01. Alur utamanya dijalankan di salinan data simulasi 2026 dengan akun satu peran.
- **Belum:** 64 kasus, lima di antaranya kasus khusus yang menunggu fitur, dan pemeriksaan isi oleh orang yang mengerjakannya sehari-hari.
- **Migrasi:** tidak ada.
- **Pelajaran:** nama tombol di naskah harus dicocokkan dengan layarnya, karena tombol di daftar dan di jendelanya bisa berbeda nama. Menjalankan dua wadah uji sekaligus di Mac ini bisa membuat tugas terjadwal server utama melewati batas waktunya dan memulai ulang server; pakai satu wadah dengan CPU dibatasi.

## 2026-12-26 — Retur dari karantina dan koreksi gaji (FRIC-RET-03, FRIC-PAY-08), branch `fix/retur-dan-koreksi-gaji`

- **Mutu ✅** Retur ke pemasok dan pembuangan dari dokumen tempat barangnya gagal mengambil karantina lebih dulu.
- **Payroll ✅** Pembayaran koreksi dikelompokkan per karyawan menjadi satu jumlah bersih. Satu tempat: `_payment_groups` di slip gaji, dipakai jendela **Bayar** dan batch pembayaran.
- **Belum:** barang yang dikarantina saat kembali dari pelanggan masih harus dilepas dulu.
- **Migrasi:** satu kolom baru (`paid_with_id`), tanpa skrip.
- **Pelajaran:** field hitung di jendela yang belum tersimpan menerima rekaman sementara; gabungannya dengan hasil pencarian terhitung dua kali, jadi pakai `_origin` dan uji lewat `Form`. Status penerimaan dihitung ulang saat ada pembuangan, jadi jangan dijadikan syarat.

## 2026-12-27 — Delapan panduan SDM, branch `docs/panduan-lanjutan`

- Delapan kasus HRG menjadi `verified`; katalog HRG-L2-07 pindah ke Siap ditulis karena slipnya kini tampil di Kepegawaian Saya.
- **Migrasi:** tidak ada.
- **Pelajaran:** buktikan juga jalan keluar di tabel Jebakan, bukan hanya galatnya.

## 2026-12-27 — Nomor komponen yang tidak ada di stok ditolak, branch `fix/nomor-komponen`

- `clickerp_mrp_shopfloor` 20.0.0.3.0: `_sf_objection` memeriksa nomor sebelum dicatat. `sf_register_component` mengembalikan `rejected`, `similar`, `can_create`, dan `ask_manager`; tidak ada yang ditulis bila ditolak.
- Pengecualian memakai alasan: Manajer Produksi, atau siapa pun bila `use_create_components_lots` menyala di tipe operasinya. Nomor yang masih di gudang lain, sudah keluar, atau terpasang di order lain tidak punya pengecualian.
- Stok tanpa nomor yang diterima sebelum pelacakan menyala tetap bisa dinomori saat dipasang.
- `_sf_record` membagi satu lot ke semua rak tempatnya tersimpan. Sebelumnya semuanya diambil dari satu rak, dan rak itu bisa menjadi minus.
- **Migrasi:** tidak ada.
- **Pelajaran:** kembalikan penolakan sebagai data, bukan galat, bila layarnya perlu menawarkan jalan keluar.

## 2026-12-27 — Catat Lot mengganti nomor yang dipesankan, branch `fix/catat-lot-sensor`

- `clickerp_mrp_shopfloor` 20.0.0.2.0: `models/component.py` menambah `sf_recorded` di `stock.move.line` (nomor dicatat operator) dan `_sf_align` di `stock.move`. `sf_register_component` menetapkan jumlah, bukan menambah; `sf_release_component` melepas nomor yang keliru.
- Stok berkurang dari rak tempat nomornya tersimpan, bukan selalu dari lokasi induk.
- Saat ditutup, komponen bernomor yang jumlahnya berbeda dari kebutuhan ditanyakan lewat jendela pemakaian bawaan, tidak diubah sendiri.
- Tes `test_component_lots.py` (15).
- **Migrasi:** satu kolom baru, tanpa skrip.
- **Pelajaran:** `picked` tidak membedakan nomor yang dicatat orang dari nomor yang dipesankan sistem, dan inti berhenti menyesuaikan jumlah begitu satu baris ditandai. Penyesuaian otomatis juga bisa menghapus isian tangan; bila ragu, tanyakan.

## 2026-12-27 — Langganan hanya menagih masa yang dilayani, branch `fix/tagihan-langganan`

- `clickerp_subscriptions` 20.0.0.3.0: `_sub_period` dan `_sub_period_amount` dipakai bersama oleh faktur dan jendela konfirmasi, jadi jumlahnya tidak bisa berbeda. Wizard `clickerp.subscription.invoice.wizard` dan `clickerp.subscription.resume.wizard`.
- `_sub_serves` menahan penagihan mulai tanggal penutupan terjadwal, di penagihan otomatis maupun manual.
- `sub_prorate_next` menjaga plan yang diselaraskan ke awal periode setelah penagihan mulai lagi di tengah periode.
- Perpanjangan menyaring baris lewat `_get_copiable_order_lines` dengan konteks `sub_renewal`; duplikat biasa tidak berubah.
- Tes `test_billing_guard.py` (19). `test_10_pause_stops_billing` disesuaikan, karena melanjutkan setelah jadwal tagih terlewat kini bertanya dulu.

## 2026-12-27 — Variasi pekerjaan proyek, teknisi, produksi, IT, dan manajer, branch `docs/panduan-variasi-2`

- **Isi ✅** 10 kasus: SLP-L2-01 dan 02, QCK-L2-01, PRD-L2-01, ITM-L2-01 sampai 05, dan MGT-L2-01. Alur utamanya dijalankan di salinan data simulasi 2026 dengan akun perannya.
- **Belum:** 38 kasus, sebagian besar kasus kendali (L4) dan milik SDM, serta pemeriksaan isi oleh orang yang mengerjakannya sehari-hari.
- **Migrasi:** tidak ada.
- **Pelajaran:** `key_buttons` hanya boleh memuat tombol yang terekam di peta layar; tombol di jendela kecil cukup disebut di isi artikel. Tulis tabel Jebakan Umum setelah pesan galatnya benar-benar dimunculkan, karena satu pesan bisa punya dua sebab.

## 2026-12-27 — Salinan lampiran mengikuti izin data asalnya (FRIC-DOC-02), branch `fix/berkas-sdm`

- **Salinan ✅** Dibaca, diubah, dan diunduh hanya oleh orang yang boleh membuka data asalnya. Pengunggah tidak mendapat hak tambahan, dan sub-folder otomatis tidak lagi menjadi miliknya.
- **Folder ✅** Isian **Hanya untuk Peran**, turun ke sub-folder. Folder SDM, Keuangan, dan Legal dibatasi sejak awal. Pemilik, pembatas peran, dan tautan berbagi hanya diubah pemilik, editor bernama, atau Administrator Dokumen; tautan folder tidak menyertakan salinan lampiran.
- **Migrasi:** salinan lama ditandai, termasuk yang ada di Sampah. Folder yang aksesnya sudah diatur sendiri tidak diubah.
- **Pelajaran:** menyalin data berarti ikut menyalin izinnya. Kolom pemilik juga pintu akses: folder otomatis yang dimiliki pengunggah pertama membuka semua berkas berikutnya. Kolom hitung yang bisa dicari membuat satu aturan akses berlaku sama untuk pencarian, pembacaan langsung, dan unduhan.

## 2026-12-26 — PPN dobel kredit, rekening bank kosong, dan alamat proyek (FRIC-TAX-03, FRIC-BANK-05, FRIC-KTK-02), branch `fix/ppn-rekening-alamat`

- **Kode ✅** `clickerp_l10n_id_tax` 20.0.0.3.0, `clickerp_payment_batch` 20.0.0.3.0, `clickerp_address` 20.0.0.2.0, `clickerp_order_confirm` 20.0.0.1.1, `clickerp_roles` 20.0.0.15.4. Tiga panduan ikut diperbarui.
- **Migrasi:** tidak ada.
- **Belum:** alamat di tab Alamat Lain belum ditawarkan di pesanan.
- **Pelajaran:** persetujuan batch mencatat rekening penerima, jadi apa pun yang mengisi rekening harus berjalan sebelum pengajuan, bukan saat validasi. Jangan memanggil `_compute_available_partner_bank_ids` pada pembayaran yang rekeningnya kosong; isian rekeningnya ikut terhitung ulang dan diam-diam memakai rekening pertama. Tes pajak dan batch perlu database bersih, karena data simulasi punya masa PPN yang masih terbuka.

## 2026-12-26 — Variasi pekerjaan penjualan, keuangan, dan pembelian, branch `docs/panduan-variasi`

- **Isi ✅** 15 kasus: SLB-L2-01 sampai 03, ADS-L2-01 sampai 03, FIN-L2-01 sampai 03, PUR-L2-01 sampai 05, dan ITM-L1-01. Alur utamanya dijalankan di salinan data simulasi 2026 dengan akun satu peran.
- **Belum:** 49 kasus, sebelas di antaranya milik SDM, dan pemeriksaan isi oleh orang yang mengerjakannya sehari-hari.
- **Migrasi:** tidak ada.
- **Pelajaran:** `master` bisa maju saat artikel ditulis. Samakan cabang dan ulangi `tinjau --ketat` sebelum menyajikan hasil, karena tombol yang disebut artikel bisa ikut berubah.

## 2026-12-26 — Stock Status mengikuti stok (FRIC-SO-02, FRIC-SO-03), branch `fix/penawaran-gagal-kirim`

- **Stock Status ✅** Dihitung saat dibaca selama draf, dibekukan saat dikirim, dan pita kuning muncul bila barang yang dijanjikan ternyata habis. Stok sebagian disebut.
- **Jadwal kirim ✅** Hari indent yang tertulis menjadi lama waktu baris saat dikonfirmasi. Lama waktu dan Janji Pengiriman yang diisi sales didahulukan.
- **Ditutup juga:** FRIC-SO-07, FRIC-WA-02, dan FRIC-BANK-04 sudah diperbaiki di `6b29eb7`, FRIC-SO-09 di `cc8dd86`; daftarnya saja yang belum diperbarui.
- **Migrasi:** `quote_stock_status` menjadi `quote_stock_saved`; teks ketikan di draf disalin ke `quote_stock_manual`.
- **Pelajaran:** layar mengirim balik nilai hitungannya sendiri saat disimpan. Kolom hitung yang boleh diketik harus membedakan keduanya, kalau tidak hasil hitungan lama ikut terpaku. Cocokkan butir daftar kelemahan dengan kode sebelum mengusulkannya.

## 2026-12-26 — Uang keluar dua kali (FRIC-PAY-03, FRIC-BILL-01), branch `fix/cegah-bayar-ganda`

- **Batch pembayaran ✅** Satu mata uang per batch, kembali ke draf dengan alasan oleh Administrator Akuntansi, dan berkas bernomor versi.
- **Tagihan pemasok ✅** Nomor yang kosong ditanyakan saat Konfirmasi, hanya untuk tagihan dari order pembelian.
- **Ditutup juga:** FRIC-PAY-04, sudah diperbaiki sebelumnya di `c59f20f`.
- **Migrasi:** tiga kolom baru di batch, tanpa skrip. Batch lama dihitung sebagai versi pertama.
- **Pelajaran:** tes yang berjalan sebagai superuser melewati semua penjaga, jadi jalan sampingnya diuji dengan akun biasa: hapus, ubah status langsung, dan pindahkan pembayaran ke batch lain.

## 2026-12-26 — Lima celah P0 (FRIC-SO-01, APV-01, QC-01, PAY-01, PAY-02), branch `feat/tutorials-framework-help-center`

- **Pesanan ✅** Batas harga dan termin berlaku juga setelah konfirmasi, dengan pengajuan dari pesanan yang sama.
- **Persetujuan ✅** Isi dokumen dicatat saat diajukan dan dibandingkan lagi sebelum diproses.
- **Mutu ✅** Karantina di luar gudang, pelepasan oleh Manajer Mutu, dan penahan yang sama untuk produksi, barcode, dan AI.
- **Payroll ✅** Gaji terakhir karyawan yang diarsipkan dan prorata menurut gaji tiap hari.
- **Migrasi:** kolom baru saja, tanpa skrip.
- **Pelajaran:** lokasi di bawah gudang selalu terhitung siap jual, jadi karantina harus di luar gudang. Jumlah barang jadi baru ditulis ulang saat order produksi diposting, sehingga penahan harus berada di pindahan stoknya, bukan hanya di tombolnya. Pindahan yang digabung sudah terhapus saat `_action_confirm` selesai. Arsip tanpa tanggal keluar tidak boleh dianggap masih bekerja, karena akan digaji penuh terus-menerus.

## 2026-12-26 — SDM Terpadu, Gelombang 1 (`clickerp_hcm`, `clickerp_hcm_time`), branch `feat/smart-hcm-integrated`

- **Data pribadi ✅** Tampil tersamar, dibuka lewat ikon mata, dan pembukaannya tercatat. Sandi database aktif setelah kuncinya dipasang.
- **Dokumen, aset, dan rekening ✅** Dokumen berversi dengan pengingat, serah terima barang, dan perubahan rekening yang diperiksa orang kedua.
- **Waktu kerja ✅** Impor mesin absen, koreksi, masalah absensi, area absen, hak cuti, dan hari libur.
- **Masuk dan keluar ✅** Langkahnya selesai sendiri dari data. Pekerjaan yang ditinggalkan dipindai di semua modul lalu dialihkan.
- **Kebijakan SDM ✅** Semua aturan perusahaan di satu menu, dengan panduan pengaturan langkah demi langkah.
- **Pelajaran:** aturan jam kerja memecah satu kehadiran menjadi beberapa baris absensi, jadi hitungan dan koreksi harus membaca kehadirannya, bukan barisnya. Pengganti kehilangan hak baca begitu keputusannya selesai, sehingga langkah sesudah keputusan perlu dijalankan sistem. Widget isian buatan sendiri harus menyerahkan ketikannya sebelum formulir disimpan, kalau tidak pintasan simpan melewatkannya.

## 2026-12-27 — SDM Terpadu, Gelombang 2 (`clickerp_hcm_payroll`, `clickerp_hcm_commission`), branch `feat/smart-hcm-integrated`

- **Pemeriksaan gaji ✅** Disiapkan, diperiksa, dan dikunci oleh orang yang berbeda. Mati bawaan dan dinyalakan di Kebijakan SDM.
- **Kejanggalan ✅** Yang menghalangi harus dibetulkan, yang lain boleh dijelaskan. Daftarnya dikelompokkan per masalah.
- **Tarif ✅** Setiap angka pajak dan BPJS punya sumber, versi, dan pemeriksa. Yang berubah harus diperiksa lagi.
- **Potret gaji ✅** Aturan dan bahan hitungan tersimpan saat gaji dikunci, dan bisa dicocokkan kembali.
- **Kasbon dan penggantian biaya ✅** Cicilan masuk ke slip setelah uangnya dibayar. Klaim biaya diperiksa dua orang.
- **Komisi ✅** Dari faktur yang lunas, bertingkat, bisa dibagi, dan ditarik kembali oleh retur.
- **Pelajaran:** peran bawaan pada kolom banyak-pilihan tidak mengisi kebijakan yang sudah ada saat modul dipasang, jadi modul baru harus mengisinya sendiri. Galat membatalkan catatan yang baru dibuat, sehingga daftar kejanggalan dikembalikan sebagai layar. Satu fungsi hitung untuk kolom terkunci dan kolom yang boleh diubah membuat formulir baru gagal.

## 2026-12-27 — SDM Terpadu, Gelombang 3 (`clickerp_hcm_growth`, `clickerp_hcm_recruit`, `clickerp_hcm_insight`), branch `feat/smart-hcm-integrated`

- **Penilaian ✅** Indikator berbobot dari kinerja, sasaran, penjualan, dan layanan yang sudah tercatat. Yang datanya kurang ditahan.
- **Beban dan tambahan orang ✅** Indeks mingguan dengan penyebabnya. Permintaan yang disetujui hanya menambah target lowongan.
- **Keahlian dan pelatihan ✅** Keahlian yang hanya dikuasai satu orang ditandai, usulan pelatihan perlu disetujui orang.
- **Perekrutan ✅** Lembar wawancara terpisah, penawaran, dan satu jalan menjadi karyawan. Bantuan AI mati bawaan.
- **Wawasan ✅** Survei tanpa nama, simulasi tim, Lima Hal Minggu Ini, dan sudut pandang Pimpinan SDM.
- **Pelajaran:** tes yang berjalan sebagai superuser meloloskan tombol yang gagal untuk Manajer SDM, jadi tombol diuji dengan akun perannya. Nama menu dan tahap bawaan punya terjemahan sendiri, sehingga harus ditulis per bahasa. Antara pukul 00.00 dan 07.00 hari UTC masih kemarin; tes yang memakai hari UTC gagal pada jam itu. Kelompok kecil di survei bisa ditebak dari selisih total, jadi kelompok lain harus ikut disembunyikan.

## 2026-12-27 — Hasil tanda tangan dan Jejak Audit gaji, branch `docs/panduan-lanjutan`

- **Hasil tanda tangan ✅** Tanpa folder pilihan, hasilnya mengikuti izin data asalnya. Kontrak karyawan selalu tertutup.
- **Jejak Audit ✅** Semua perubahan nilai yang memengaruhi gaji tampil, termasuk isi slip dan tarif yang diubah manual.
- **Pelajaran:** data kontak terbaca hampir semua orang, jadi izinnya tidak boleh diwariskan ke perjanjiannya. Penanda "dikerjakan sistem" di context bisa dikirim dari luar bila berupa nilai biasa; pakai objek yang hanya ada di server. Riwayat perubahan nilai berjenis `tracking`, bukan `notification`.

## 2026-12-27 — Tujuh panduan kendali, branch `docs/panduan-lanjutan`

- **Panduan ✅** Penagihan bertingkat, tagihan tidak cocok, opname, standar termin dan DP, pelanggan menunggak, batas nilai pembelian, dan komisi sales. Terverifikasi: 104 dari 126 kasus.
- **Pelajaran:** kasus kendali harus dicoba dengan akun yang ingin melewatinya, bukan hanya dengan penyetujunya. Daftar yang memuat perusahaan beserta narahubungnya membuat jumlah barisnya menyesatkan.

## 2026-12-27 — Batas pembelian dan penerapan hitungan stok, branch `fix/kendali-pembelian-opname`

- **Order pembelian ✅** Kenaikan nilai sesudah konfirmasi diperiksa terhadap batas dan isi yang disetujui, dan bisa diajukan langsung dari pesannya.
- **Hitungan stok ✅** Hanya Administrator Inventaris yang menerapkan selisih, di layar mana pun hitungannya diisi.
- **Pelajaran:** menyembunyikan tombol tidak cukup, jadi pemeriksaannya ada di server. Tombol yang hilang perlu diganti keterangan, supaya pengguna tahu siapa yang melanjutkan. Kolom hitungan di formulir yang sedang diubah membaca salinan sementara, sehingga tombolnya hilang bila tidak dibaca dari rekaman aslinya. Tes yang gagal karena isi data dibandingkan dengan kode lama, lalu diulang di database kosong yang punya bagan akun.

## 2026-12-27 — Empat panduan keuangan dan gudang, branch `docs/panduan-keuangan-gudang`

- **Panduan ✅** Mutasi rekening dolar, potongan PPh dari pelanggan, tutup Masa PPN, dan biaya impor ke nilai stok. Terverifikasi: 108 dari 126 kasus.
- **Pelajaran:** skrip yang mencatat dokumen di database yang sama tidak bisa dijalankan bersamaan, karena nomor urutnya saling mengunci. Tombol di formulir penerimaan bisa tersembunyi di balik **Selengkapnya**, jadi letaknya diperiksa di layar sebelum ditulis.

## 2026-12-27 — Tampilan baru Ringkasan, Insights, dan Laporan Penjualan, branch `feat/tampilan-dashboard`

- **Gaya ✅** Tiga layar dan sidebar memakai token gaya timbul; layar lain tetap.
- **Grafik ✅** Sembilan kartu baru di Ringkasan, dihitung dengan hak pengguna dan bisa disusun sendiri.
- **Pelajaran:** kategori produk yang banyak membuat pembagian jadi "Lainnya" semua, jadi kelompoknya dinaikkan ke induk sebelum digambar. Gerak yang dijalankan browser sendiri lebih ringan daripada menggambar ulang tiap saat, dan yang digambar ulang perlu mengukur dirinya supaya laptop lambat tidak tersendat.

## 2026-12-27 — Masa PPN yang tertutup dan saran Rekonsiliasi, branch `fix/masa-ppn-rekonsiliasi`

- **Masa PPN ✅** Dokumen yang tidak akan terhitung di masa mana pun ditahan, dan menutup masa yang masih bermasalah meminta alasan.
- **Rekonsiliasi ✅** Baris pendapatan dan biaya tidak lagi disarankan, juga oleh aturan otomatis.
- **Pelajaran:** isian wajib di dialog menahan semua tombolnya, termasuk tombol untuk melihat data. Kewajibannya diperiksa di tombol yang membutuhkannya. Tes server baru menangkapnya setelah memakai `Form`.

## 2026-12-27 — Enam panduan analisis dan kendali, branch `docs/panduan-analisis-peran`

- **Panduan ✅** Target sales, prakiraan proyek, tiket terlambat, pemasok baru, kalibrasi alat standar, dan rencana produksi mingguan. Terverifikasi 114 dari 126 kasus.
- **Pelajaran:** laporan perlu dibuka dengan data setahun sebelum ditulis panduannya. Dengan data sedikit, jumlah jam dan rata-ratanya sama-sama tampak wajar.

## 2026-12-27 — Slip ganda, slip yang perlu dikoreksi, dan THR, branch `fix/penggajian-thr`

- **Pay run ✅** Periode yang sudah digaji disebutkan, dan slip kedua hanya dibuat dengan alasan.
- **Koreksi ✅** Perubahan gaji dan penyesuaian menandai slip yang sudah divalidasi, dengan selisihnya. Penyesuaian yang dihapus ikut hilang dari slip draf.
- **THR ✅** Usulan menurut masa kerja, dibuat sekaligus, dengan aturan per perusahaan dan pengingat.
- **Pelajaran:** menandai semua perubahan membuat tandanya tidak dibaca, jadi kenaikan penyesuaian berulang tidak membuka bulan yang sudah lewat. Pay run lama bisa tidak menyimpan strukturnya, dan itu baru terlihat saat jendelanya dibuka di salinan data. Beberapa tes lama gagal di salinan data karena aturan persetujuan di dalamnya, lalu lulus di database kosong.

## 2026-12-27 — Pemasok di order dan jadwal induk, branch `fix/pemasok-jadwal-induk`

- **Pemasok ✅** Yang ditangguhkan atau ditolak selalu ditahan; yang belum disetujui mengikuti pengaturan. Tombol Tangguhkan kini berfungsi.
- **Jadwal induk ✅** Tambahan kebutuhan ditawarkan penuh, transfer terlambat ikut dihitung, dan kiriman yang menyusul disebutkan di pratinjau.
- **Pelajaran:** saringan yang dikirim ke layar harus dicoba lewat JSON. Batas lokasi stok memuat SQL, sehingga daftarnya kosong di peramban walau tes servernya lulus.

## 2026-12-27 — Tenggat pesan di jadwal induk, branch `fix/tenggat-pesan-jadwal-induk`

- **Pesan Paling Lambat ✅** Tampil di pratinjau Replenish dari waktu kirim pemasok atau waktu produksi, merah bila sudah lewat, dan yang tenggatnya di periode berjalan ikut tercentang.
- **Pelajaran:** hitungan waktu kirim bawaan ikut menyebut horizon perusahaan. Untuk tenggat pesan, horizon harus dikeluarkan; bawaannya 365 hari.

## 2026-12-27 — Tanggal datang pasokan yang telat, branch `fix/tanggal-datang-jadwal-induk`

- **Tanggal datang ✅** Order dari Replenish memakai waktu kirim, kekurangannya tetap terlihat, dan tidak ditawarkan dua kali.
- **Pelajaran:** memundurkan tanggal permintaan bisa membuat aturan stok memilih pemasok lain, jadi pemasok yang ditampilkan harus dikunci.

## 2026-12-27 — Tutup buku dan kendali, branch `fix/tutup-buku-kendali`

- **Tutup bulan ✅** Diperiksa Akuntan, dikunci Administrator Akuntansi, dibuka kembali dengan alasan.
- **Kendali ✅** Penawaran pelanggan yang menunggak ditahan, dan order kecil ke pemasok yang sama dijumlahkan.
- **Pengingat dan bank ✅** Bukti potong yang lama ditunggu diminta lewat salesperson, dan nama di keterangan bank mendahulukan tagihannya.
- **Warna dashboard ✅** Kembali ke warna asli atas permintaan pengguna; grafiknya tetap.
- **Pelajaran:** `@api.constrains` dijalankan sebagai sistem, jadi pemeriksaan hak di dalamnya tidak pernah berlaku. Hak diperiksa di `create` dan `write`, atau lewat aturan akses. Celah ini tertangkap tes sebelum dirilis.

## 2026-12-27 — Penjumlahan order dirapikan, branch `fix/order-gabungan-rapi`

- **Batas persetujuan ✅** Order yang sudah dilihat penyetuju tidak dinilai dua kali, dan kenaikan harga menyebut order lain yang digabung.
- **Pelajaran:** di data simulasi, jangka 7 hari menahan sekitar 27 order sebulan dan 3 hari sekitar 17, jadi panduan menyarankan 3.

## 2026-12-27 — Servis dan kalibrasi, branch `feat/servis-kalibrasi`

- **Tiket ✅** Jam selesai target yang terlewat tercatat, dan pembatalan tidak dihitung berhasil.
- **Perbaikan dan lapangan ✅** Order perbaikan dibuat dari tiket dengan garansinya, dan laporan teknisi menjadi PDF di tiket.
- **Mutu ✅** Hasil per nomor seri dalam satu tabel, dan kalibrasi alat standar diingatkan.
- **Pelajaran:** kolom yang dipakai widget buatan sendiri dianggap hanya-baca oleh layar kecuali ditulis `readonly: false`, jadi isiannya hilang tanpa pesan. Tes server tidak menangkapnya; layarnya harus dicoba.

## 2026-12-27 — Prakiraan dari penawaran, branch `fix/prakiraan-peluang`

- **Prakiraan ✅** Nilai dan tanggal peluang diisi sekaligus dari penawarannya, dan yang tanggalnya lewat masuk ke Pekerjaan Saya.
- **Pelajaran:** daftar gabungan yang diurutkan dengan nomor harus membandingkan jenisnya dulu. Nomor tugas berupa angka dan nomor dokumen berupa teks, sehingga Pekerjaan Saya bisa gagal dibuka.

## 2026-12-27 — Empat celah prioritas tinggi, branch `feat/celah-prioritas-tinggi`

- **Gudang dan mutu ✅** Pemeriksaan wajib diisi di layar pindai, sampai karantinanya.
- **Produksi ✅** Order terdampak diputuskan sebelum ECO berlaku, dan ramalan jadwal induk diusulkan dari penjualan.
- **Peran ✅** Hak cuti dan absensi milik sendiri ada di semua peran.
- **Pelajaran:** `service or self.Service` salah untuk model layanan, karena recordset kosong bernilai salah. Pakai `is None`.

## 2026-12-27 — Dua belas panduan terakhir, branch `docs/panduan-sisa`

- **Pusat Panduan ✅** Semua 126 kasus sudah ditulis. Enam di antaranya memakai jalan sementara dan menyebut batasnya.
- **Pelajaran:** kasus yang fiturnya belum ada tetap bisa berguna bila jalan sementaranya dicoba dulu dengan hak tiap peran, dan judulnya tidak menjanjikan lebih dari hasilnya.

## 2026-12-27 — Paket pertama prioritas sedang, branch `feat/prioritas-sedang-1`

- **Penagihan ✅** Satu baris per pelanggan, dari yang paling lama terlambat. Pengingat manual dihitung sebagai tingkatnya, dan satu faktur bisa ditunda dengan alasan.
- **Pekerjaan harian ✅** Kode barcode yang tidak dikenal bisa diminta didaftarkan, persetujuan punya tenggat, dan order di bawah MOQ diperingatkan.
- **Pelayanan ✅** Respons Pertama tidak lagi dihitung dari catatan internal, dan pengirim penawaran diingatkan bila diskonnya belum diputuskan.
- **Pelajaran:** pembeli tidak boleh mengubah produk, jadi permintaan mendaftarkan barcode harus dikirim ke orang yang izinnya cukup, bukan otomatis ke pembuat order.

## 2026-12-27 — Permintaan dari situs, log AI, dan petunjuk Aturan, branch `docs/panduan-sisa`

- **Situs ✅** Formulir kontak bawaan membuat peluang dengan penanggung jawabnya.
- **AI ✅** Perubahan lewat AI bisa ditelusuri dari log sampai dokumennya, sebatas hak baca.
- **Insights ✅** Yang belum memegang bidang diberi tahu sebelum mengisi aturan.
- **Pelajaran:** halaman situs jangan diubah lewat tampilan turunan, karena bagian yang disentuh tidak bisa lagi disunting di editornya. Ubah isi halaman bawaannya setiap modul diperbarui, dan biarkan salinan yang sudah disunting. Tandai juga halamannya sudah diubah (`arch_updated`), karena server dengan `--dev=xml` membaca halaman dari berkasnya. Server uji perlu dijalankan dengan pilihan yang sama seperti server aslinya.

## 2026-12-27 — Paket kedua prioritas sedang, branch `feat/prioritas-sedang-2`

- **Jadwal ✅** Perubahan shift dikabarkan ke orangnya, bentrok cuti terlihat sebelum terbit, dan janji yang bentrok diperingatkan.
- **Lapangan dan produksi ✅** Tugas lapangan langsung punya teknisi dan jadwal. Kerusakan alat dilaporkan dari kartu pekerjaan, tanpa permintaan ganda.
- **Penjualan dan keuangan ✅** Sales dikabari saat pencarian produknya selesai. Tagihan bulan lalu diperingatkan sebelum dikonfirmasi.
- **Pelajaran:** tes yang lulus belum membuktikan tombolnya bisa diklik. Menu yang terpotong dan pilihan alat yang tidak tampil baru ketahuan saat dicoba di layar.

## 2026-12-27 — Paket ketiga prioritas sedang, branch `feat/prioritas-sedang-3`

- **Pembelian ✅** Staf Pembelian mengusulkan produk baru sebagai Kandidat dari permintaan pencariannya. Persetujuannya tetap di orang lain.
- **Penjualan ✅** Atasan sales ikut dikabari saat barang mundur. Modal yang naik karena ongkos atau kurs ikut menandai penawaran terbuka, dengan batas di pengaturan.
- **Pelajaran:** dua sesi sempat mengerjakan paket yang sama. Periksa master dan sesi lain sebelum mulai, bukan hanya sebelum menggabungkan.

## 2026-12-28 — Perbaikan harian, branch `feat/perbaikan-harian`

- **Penjualan dan servis ✅** Gudang meminta penawaran perbaikan tanpa hak menjual. PO yang sama ditahan walau tanda bacanya beda.
- **Keuangan dan dokumen ✅** Order yang sudah ditagih penuh menunjuk tagihannya, dan lampiran lama bisa dikumpulkan.
- **Kinerja dan akun ✅** Klarifikasi punya pemberitahuan, dan pesan undangan yang gagal menyebut cara menyalin tautannya.
- **Pelajaran:** coba alurnya sampai akhir dengan peran yang mengerjakannya. Membuat penawarannya berhasil, tetapi menyelesaikan perbaikannya ternyata ditolak karena hak di dokumen lain. Pastikan juga modul yang diuji memang terpasang; tes modul yang tidak terpasang dilewati tanpa pesan.

## 2026-12-28 — Tujuh celah kendali, branch `feat/tujuh-celah`

- **Keuangan dan persetujuan ✅** Tahun buku tidak terkunci selama entri penutupnya draf. Penolakan beralasan, dan perubahan aturan persetujuan serta termin pelanggan tercatat.
- **Gudang dan produksi ✅** Penghitung stok tercatat, barang karantina dari pelanggan langsung bisa diretur ke pemasok, dan penyetuju ECO dipilih dari yang berhak.
- **Pelajaran:** cocokkan daftar perbaikan dengan kode sebelum menyarankannya; satu dari delapan butir ternyata sudah dibuat. Saringan `domain` pada kolom many2many ikut berlaku saat data dibaca, jadi pilihan yang tidak lagi memenuhi saringan hilang dari daftar. Untuk menyaring pilihan saja, tulis `domain` di tampilannya.

## 2026-12-28 — Pasokan Pesanan tahap 1, branch `feat/pasokan-pesanan`

- **Status per barang ✅** Dihitung bersama perkiraan barang lengkap yang sudah ada, dari stok yang disisihkan, PO, dan perkiraan stok.
- **Kebutuhan Pesanan dan kaitan otomatis ✅** Kaitannya terbentuk sejak PO masih draf, supaya barang yang sama tidak dipesan dua kali.
- **Berikutnya:** tahap 2, packing list untuk Pembelian.
- **Pelajaran:** coba fitur bawaan sampai pembatalannya sebelum dipakai. Alokasi bawaan ikut membatalkan pengiriman pelanggan saat PO-nya dibatalkan. Pelepasan alokasi bawaan juga mengubah jumlah kiriman setelah barang datang sebagian, jadi modul ini melepasnya sendiri. Uji juga dengan cache kosong: pesan untuk daftar yang sudah basi baru terlihat saat dicoba dengan dua koneksi.

## 2026-12-28 — Tautan dokumen, branch `feat/tautan-dokumen`

- **Nomor yang bisa diklik ✅** Satu penelusur untuk semua kolom teks, bukan kolom relasi baru di tiap modul.
- **Formulir untuk semua peran ✅** Setiap jenis dokumen dibuka dengan setiap peran, dan empat yang gagal diperbaiki.
- **Pelajaran:** tautan membawa orang ke layar yang sebelumnya tidak pernah mereka buka, jadi periksa juga layar tujuannya. Galat yang diperbaiki bisa membuka data yang tadinya tertutup hanya karena galat itu; harga jual hampir terlihat oleh Gudang.

## 2026-12-28 — Nomor seri (`clickerp_serial`), branch `feat/nomor-seri`

- Mesin lot dan seri bawaan dipakai ulang. Stok tanpa nomor ditambal mesin stok saat unitnya keluar dengan nomor (`stock.move.line._action_done`), jadi stok awal tidak perlu diberi nomor.
- `tracking` di baris stok dan `product_tracking` di produksi menjadi computed: kosong bila nomornya tidak diminta di operasi itu. Dengan begitu `product.tracking` boleh menyala untuk semua perusahaan.
- `use_create_lots` dan `use_existing_lots` hanya dinyalakan, tidak pernah dimatikan, supaya barang bernomor lot tidak terganggu.
- Nomor yang disisihkan mesin untuk dokumen lain ditukar, bukan dilepas. `_do_unreserve` menghapus isian baris lain dan tidak berjalan untuk gerakan yang sebagian sudah diambil.
- Perbaikan dan bongkar bawaan selalu menuntut nomor. Dipakai penanda `serial_placeholder` yang dihapus lagi dari stok.
- Diatur per perusahaan: kapan nomornya diminta. Berlaku untuk semua perusahaan: barang apa yang dilacak.


## 2026-12-28 — Gabung lead dan nomor cabang pajak, branch `fix/lead-dan-nitku`

- **Gabung lead ✅** Tautan Inquiry melarang penghapusan lead, jadi Inquiry harus dipindahkan di `_merge_dependences`.
- **NITKU cabang ✅** Dua kolom untuk nomor yang sama disatukan; sumbernya identitas TKU per kontak di inti.
- **Pelajaran:** kontak anak yang baru dibuat belum menerima NPWP induknya saat kolom terbalik (inverse) dijalankan, jadi bandingkan dengan perusahaan induknya.

## 2026-12-28 — Keamanan masuk (`clickerp_login_security`), branch `feat/keamanan-masuk`

- Inti sudah punya hampir semuanya; yang kurang hanya kode masuk per peran, aturan isi kata sandi, dan satu halaman untuk memilihnya.
- `auth_totp.policy` bawaan mengirim kode lewat email tanpa memeriksa apakah emailnya bisa terkirim. Di server tanpa email keluar, itu mengunci semua orang.
- Kolom terkait (`related`) yang ditulis bersamaan dibaca basi dalam transaksi yang sama, jadi dibaca ulang sebelum diperiksa.
- **Pelajaran:** `/web/session/logout` hanya menerima POST di versi 20. Dialog yang dibuka sebelum layar pertama selesai dimuat akan ditutup lagi oleh pemuatan itu. Metode publik yang memakai `sudo()` harus memeriksa hak pemanggilnya dulu.

## 2026-12-28 — Packing list (Pasokan Pesanan tahap 2), branch `feat/packing-list`

- **Isi kiriman ✅** Penerimaan PO dipecah sebanyak yang dikirim, dan bisa digabung lagi ke PO-nya tanpa mengubah jumlah.
- **Status "Dalam pengiriman" ✅** Barang yang sudah berangkat dijanjikan ke pesanan lebih dulu daripada sisa PO.
- **Jebakan inti:** `batch_id` dilepas saat satu penerimaan divalidasi sendirian; menulis tanggal gerakan ikut menulis tanggal di PO; menggabungkan gerakan mengambil tanggal terawal; mengubah jumlah PO menghitung ulang harganya, dan gerakan yang harganya berbeda tidak digabung.
- **Pelajaran:** latih pemasangan di salinan yang seumur dengan kodenya. Salinan yang diambil setelah rilis sesi lain gagal dimuat oleh kode yang belum memuat rilis itu.

## 2026-12-28 — Kendali uang (`clickerp_finance_control`), branch `feat/kendali-uang`

- **Yang diperiksa harus jurnal akhirnya.** Versi pertama membandingkan nilai di pembayaran, padahal baris jurnalnya bisa diubah sendiri. Penjaga dipindah ke perubahan status menjadi Diposting.
- **Kolom `readonly` hanya berlaku di layar.** Lewat API semuanya bisa ditulis, jadi kolom sistem ditolak untuk selain sistem, dan tautan ke dokumen lain hanya dipercaya bila berlaku dua arah.
- **Jebakan inti:** jendela Bayar membuat jurnalnya sebelum pembayaran dikonfirmasi; menolak pembayaran meninggalkan draf jurnalnya; membatalkan pembayaran menghapus jurnal yang pernah diposting, dan itu ditolak jejak audit terbatas; `res.partner.credit` tidak segar sendiri dalam satu transaksi.
- **Pelajaran:** layar varian produk memakai tampilan produk induk, tetapi tidak mewarisi metodenya. Kini ada tes yang memeriksa semua tombol di layar itu.

## 2026-12-29 — Log perubahan dan jadwal pembayaran, branch `feat/log-perubahan`

- **Log perubahan ✅** Kait di `create`, `write`, `unlink`, dan `export_data`; dicatat tepat sebelum commit, jadi yang dibatalkan tidak pernah tercatat.
- **"Dilakukan orang" lebih aman ditentukan dari pengecualiannya.** Versi pertama mendaftar tombol yang dianggap perbuatan orang, dan melewatkan layar Pengaturan, tindakan otomatis, serta penggabungan kontak. Kini semua permintaan dihitung kecuali akibat dokumen stok, produksi, dan pembukuan.
- **Penghapusan berantai di database** (`ondelete='cascade'`) tidak melewati `unlink`, jadi anaknya dicatat saat induknya dihapus.
- **Janji harus sesuai kemampuannya.** Administrator yang menulis kode di tindakan otomatis bisa menyentuh database langsung. Yang dijanjikan: ketahuan, bukan mustahil.
- **Jadwal pembayaran ✅** Satu sumber dengan prakiraan. Baris gaji sempat ikut tampil beserta namanya; dicoba di salinan data server baru terlihat.
- **Pelajaran:** kolom `Many2oneReference` butuh kolom modelnya di tampilan, dan tes server tidak menangkapnya. Model baru tertutup untuk Auditor sampai didaftarkan, walau grupnya sudah diberi hak baca. Tes `post_install` hanya jalan untuk modul yang ikut diperbarui.

## 2026-12-30 — Petunjuk yang bisa diklik, branch `feat/actionable-guidance-clickable-links`

- **Audit ✅** 126 petunjuk menyuruh mencari sendiri dan 13 jalur menunya tidak ada, di 54 dari 120 modul. Hanya empat galat yang sudah bertombol.
- **`RedirectWarning` bukan turunan `UserError` di versi 20.** Dipakai langsung, ia lolos dari 75 tempat yang menangkap `UserError`: impor, pekerjaan terjadwal, dan API. Karena itu galat bertombolnya turunan keduanya, dan kalimatnya tetap sama bila dibaca kode lain.
- **Nama menu di teks sering bukan nama yang dilihat pengguna.** Bilah samping memakai nama sendiri. Pengenal jalurnya membaca nama itu dari berkas bilah samping, jadi sumbernya tetap satu.
- **Boleh membaca datanya tidak sama dengan punya layarnya.** Tautan untuk sekadar melihat juga mensyaratkan menunya tampil bagi orang itu.
- **Tombol bawaan `RedirectWarning` membuang isian yang belum disimpan.** Kini tujuannya dibuka di tab baru bila formulirnya sedang diisi.
- **Pelajaran:** kalimat yang bertombol harus dibuktikan di tempat tampilnya, bukan di tempat ditulisnya. Skrip penjaga mewajibkan teks yang disusun kode mencatat di mana ia muncul.

## 2026-12-31 — Penjelasan tindakan, branch `feat/contextual-action-intelligence`

- **Audit ✅** dari tampilan yang hidup, bukan dari berkas: 2.350 tombol dan 239 tindakan menu. Hanya 53 punya penjelasan dan 145 punya konfirmasi, sebagian keliru. Konfirmasi slip gaji menyebut "tidak bisa diubah lagi", padahal bisa.
- **Memakai tempat bawaan.** Mesin inti sudah punya atribut `help`, `confirm`, dan `confirm-label` serta pencegah klik ganda. Katalognya mengisi atribut itu, jadi tombol tetap aman walau dialog lengkapnya tidak termuat.
- **Pertanyaan bersyarat.** Menautkan permintaan ke proyek tidak ditanya, kecuali bila itu menggabungkan dua proyek.
- **Bukti, bukan dugaan.** Fungsi faktanya dijalankan pada dokumen nyata sebagai administrator dan sales; 30 tindakan belum punya dokumen di data uji. Isi dialog untuk pesanan, stok, faktur, pembayaran, dan produksi dibandingkan dengan keadaan sesudah tombolnya dijalankan.
- **Ketahuan sambil jalan:** layar Produksi dan Pergerakan Barang tidak terbuka sejak Nomor Seri dipasang. Uji tampilannya menyusun layar tanpa meminta keterangan isiannya.
- **Pelajaran:** pemampat JavaScript membuang spasi di dalam teks bertingkat (`…${`…`}…`). Menu Tindakan mengirim nomor aksi, bukan ID XML-nya. Skrip penjaga harus gagal keras bila sebuah berkas tidak termuat, karena yang terlewat diam-diam terlihat seperti lulus.

## 2026-12-31 — Gladi bersih mulai pakai, branch `fix/mulai-pakai`

- **Alurnya siap, bawaannya yang belum.** Satu hari kerja tembus di percobaan pertama. Yang salah adalah pilihan awal yang tidak pernah ditanyakan: negara, mata uang, bagan akun, cara menilai persediaan, dan SMS.
- **Skrip data tutorial diam-diam menutupi cacat pemasangan.** Ia mengganti negara sebelum modul lain dipasang, sedangkan petunjuk resminya tidak menyebutnya.
- **Nilai persediaan periodik terlihat benar sampai dibandingkan.** Harga pokoknya tercatat dari pembelian, bukan dari barang yang keluar, sampai persediaan ditutup.
- **Pelajaran:** petunjuk instalasi harus dijalankan persis seperti tertulis, di database kosong, sebelum setiap rilis besar.

## 2026-12-31 — Pemandu Persiapan tahap 1, branch `feat/pemandu-persiapan`

- **Status dibaca, bukan dicentang.** Daftar centang cepat tidak cocok dengan keadaan sebenarnya. Setiap langkah punya pemeriksa sendiri di `steps/`, dan modul lain bisa menambahkannya lewat `registry.py`.
- **Yang benar di hari pertama belum tentu benar sesudahnya.** Pemeriksa persediaan awalnya membandingkan nilai stok dengan bukunya. Di salinan data server ia keliru menyala, karena barang yang sudah diterima tetapi belum ditagih memang membuat selisih. Setelah ada faktur, yang diperiksa hanya jurnal saldo awalnya.
- **Tersorot belum tentu terlihat.** Tombol petunjuk ke Pengaturan menyorot bagian yang berada jauh di bawah layar. Uji komponennya lulus; yang menemukannya adalah membuka halamannya di peramban.
- **Peta menu menangkap yang lolos dari 5.197 uji.** Di database baru, menu Daftar Harga ternyata mati. Rupiah dinyalakan sebelum modul produk terpasang, jadi aturan bawaan yang menyalakannya terlewat. Uji lengkapnya tidak mempersoalkannya karena tidak ada yang mensyaratkan menu itu.
- **Pelajaran:** keluaran uji yang diam bukan bukti lulus. Skrip uji perambannya hanya mencetak kegagalan, jadi jumlah uji per modul harus ikut diperiksa.

## 2027-01-01 — Profil perusahaan (Pemandu Persiapan tahap 2), branch `feat/profil-perusahaan`

- **Mesinnya umum, daftarnya pendek.** Isian 23 halaman aturan dibaca dari modelnya, jadi pilihan baru ikut tanpa menulis ulang. Yang ditulis tangan hanya urutan, pengenal, dan pengecualiannya.
- **Bukti terkuatnya bolak-balik.** Seluruh pilihan salinan data server disimpan sebagai profil, dimuat lagi, dan tidak satu pun berbeda.
- **Database kosong menjadi perusahaan contoh dalam lima detik,** lalu satu hari kerja dijalani di atasnya sampai mutasi bank dicocokkan. Neraca saldonya seimbang.
- **Menerapkan profil sempat mengirim enam pemberitahuan** ke orang yang baru dibuat. Kini tidak ada yang keluar, tetapi catatannya tetap tertulis.
- **Pemeriksa pelanggan tahap 1 keliru.** Mesin inti menganggap mitra sebagai perusahaan bila punya NPWP, jadi pelanggan tanpa NPWP tidak terhitung. Baru ketahuan setelah harinya dijalani di database baru, karena data server sudah terlalu lengkap untuk memperlihatkannya.
- **Uji yang berjalan lewat tengah malam tahun baru** menemukan dua uji lama yang memakai tanggal UTC, padahal aplikasinya memakai WIB. Aplikasinya benar; ujinya yang dibetulkan.
- **Pelajaran:** pencarian nama lengkap kategori ikut membawa semua turunannya. Induk harus ditelusuri satu tingkat demi satu tingkat.

## 2027-01-01 — Setujui dengan Perubahan, branch `feat/setujui-dengan-perubahan`

- **Satu mesin, sebelas pemakai.** Diskon sudah punya kolom “Disetujui” sejak dulu. Daripada menyalinnya ke tiap jenis, aturannya ditaruh di modul Persetujuan dan tiap jenis hanya mendaftarkan isiannya.
- **Arah perubahan menentukan siapa yang ditanya lagi.** Nilai yang turun tercakup persetujuan sebelumnya. Yang naik atau berganti jenis tidak.
- **Uji menemukan celah di rancangannya sendiri.** Isi baru dicatat sebagai yang disetujui setelah diterapkan. Rekening yang diganti sesudah diajukan sempat ikut disahkan begitu penyetuju menurunkan nominalnya. Isi dokumennya kini diperiksa sebelum diterapkan.
- **Memotret layar menemukan cacat lama:** permintaan persetujuan biasa tidak bisa disimpan dari formulirnya, karena layar mengirim isian kosong milik pengajuan bersama. 92 uji modulnya lolos karena semuanya membuat permintaan tanpa lewat layar.
- **Uji lama yang gagal setiap 1 Januari** di Kendali Keuangan dibetulkan: aset contohnya mulai di bulan yang sama, sehingga belum ada penyusutan yang jatuh tempo.
- **Pelajaran:** pengaturan baru di formulir lama bisa mendorong yang lebih penting ke luar layar. Ketahuan karena alat potretnya menolak unsur yang tidak terlihat.

## 2027-01-02 — Migrasi Pintar, branch `feat/migrasi-pintar`

- **Riwayat dibuat sebagai dokumen sungguhan, tanpa akibatnya.** Kiriman lama lewat lokasi riwayat dan faktur lama tidak dijurnal, jadi stok dan pembukuan tetap nol sampai diisi dengan sengaja.
- **Cocokkan semua baris, bukan contohnya.** Pajak yang tercantum tetapi tidak dihitung, alamat yang berpindah, dan huruf rusak baru ketahuan setelah setiap baris dibandingkan.
- **Urutan datang tidak bisa diandalkan.** Kiriman sempat masuk lebih dulu karena pesanannya menunggu jawaban soal produk lain, sehingga hubungannya putus. Kini kiriman dan faktur menunggu pesanannya.
- **Riwayat harus diam.** Pemberitahuan, aktivitas, peristiwa, dan versi dokumen dimatikan selama pemuatan. Pengingat “tawarkan lagi” untuk pesanan bertahun lalu sempat lolos dan baru terlihat dari antrean email.
- **Memotret layar menemukan yang lolos dari uji:** tombol membuka ulang faktur di pesanan lama, dan daftar di halaman pelanggan yang menyembunyikan penawaran lewat.
- **Pelajaran:** pertanyaan yang sudah dijawab tidak boleh muncul lagi dalam potongan lain. Jawabannya kini disimpan per kontak, bukan per kelompok.
