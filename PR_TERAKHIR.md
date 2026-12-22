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

## Celah UX / yang BELUM diselesaikan
- **Audit statis hanya batas bawah:** tidak melihat kewajiban di `@api.constrains`/`create`, field wizard, kewajiban per baris. Hanya `account.loan` (6) yang melampaui anggaran di seluruh sistem (Lampiran C di dokumen standar) — gesekan terbesar kemungkinan bukan di hitungan field wajib melainkan form padat (`primary` belum dikurasi) dan data yang diketik ulang antar-dokumen.
- **Modul PI lain belum diberi jalur cepat:** Dossier (tempel tabel spesifikasi/FAQ), Discovery (prefill dari baris inquiry), Cost Analysis (turunan dari baris kutipan) — jalur pembuatan dan pengisian otomatisnya belum diaudit. Penawaran (`pi.offer.version`) belum disentuh.
- **Gambar & PDF pindaian tidak dibaca** (tidak ada OCR di lapisan aturan); hanya dilampirkan. Ekstraksi gambar via AI vision belum dibuat.
- Pratinjau paste: tak ada pembatalan setelah "Terapkan" selain menghapus baris/Ctrl+Z manual; data kontak yang ditemukan untuk Inquiry *internal* sengaja diabaikan.
- Zona tempel tidak menawarkan **quick-create inline pelanggan baru** di pratinjau: pelanggan baru tetap lewat "Nama Pelanggan Baru" (gatekeeper `partner.dedupe.service` di `_ensure_lead`/`res.partner.create` tetap berlaku). `quick_create_partner()` (dengan gerbang anti-duplikat + tes) tersedia tetapi belum dipasang ke tombol UI.
- Penyorotan daftar hanya untuk sel mode baca; sorotan di baris x2many yang sedang diedit mengandalkan patch `Field` (diuji di form, bukan semua widget).
- Peran: grup Pengelola Preset belum dimasukkan ke paket peran "Administrator ClickERP" (ada di `base.group_system`).
- `_zf_required_on_stage` tersedia tetapi belum dipakai model PI mana pun (penegakan tahap PI sudah di aksi masing-masing).
- Diuji hanya di Chrome pane bawaan; paste via `ClipboardEvent` sintetis (tombol "Baca Teks" dan drop sintetis juga), bukan clipboard sistem sungguhan.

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
