# Anti-Duplicate Engine 4 Lapis + Lookup Maps (`clickerp_partner_dedupe`)

Modul: `addons/clickerp_partner_dedupe` (Odoo 20 Community, LGPL-3). Bergantung pada `base, mail, contacts, crm, clickerp_brand`.
**Tanpa dependensi keras** ke `clickerp_address`; integrasi alamat aktif otomatis bila modul itu terpasang.

## 1. Arsitektur 4 lapis

| Lapis | Isi | Lokasi |
|---|---|---|
| 1 Normalisasi | Fungsi murni Python (tanpa ORM): nama perusahaan (+`entity_type`), nama orang, telepon E.164, email/domain, NPWP/NIK/NITKU, sidik jari alamat, petunjuk hierarki | `services/normalizer.py` |
| 2 Layanan dedupe | `partner.dedupe.service`: HARD BLOCK, `find_candidates`, `evaluate_incoming_partner`, penegakan override | `models/dedupe_service.py` |
| 3 Duplicate Radar | Widget Owl `partner_dedupe_radar` di form kontak & lead; kartu kandidat + 3 aksi + "Cari di Maps" | `static/src/radar/` |
| 4 Hygiene + Safe Merge | `partner.duplicate.candidate` + cron harian berbatch; `partner.safe.merge.wizard`; jejak `partner.merge.log` | `models/duplicate_candidate.py`, `wizard/` |

**Tes impor kontak** juga menyebut nomor baris Excel yang telepon, email, NPWP, atau NIK-nya keliru (`models/import_check.py`). Kotaknya kuning dan tidak menahan impor; kolom kosong dan nomor luar negeri dilewati.

Satu service yang sama dipakai form kontak (`web_save`), lead (`crm.lead._dedupe_payload`), impor CSV/Excel (konteks `import_file`) dan staging/webhook/WhatsApp (`evaluate_incoming_partner`).

### Keputusan penting (adaptasi Odoo 20)
- **`is_company` di Odoo 20 diturunkan dari NPWP** (tanpa `vat` selalu False, walau di-set saat create). Maka mesin menganggap sebuah nama "perusahaan" bila `is_company` **atau** ada badan hukum (PT/CV/…) di tepi nama (`normalize_name_auto`). Jangan memfilter kandidat dengan `is_company`.
- `res.partner` Odoo 20 tidak punya `mobile`, `company_registry`, maupun field NPWP/NIK lokal (`l10n_id` tidak menambahnya). NPWP bersumber dari `vat`; ditambah `clickerp_nik` (NIK, hanya Manajer Duplikat Kontak/administrator). `nitku_code` hanya tampilan dari identitas TKU bawaan (`additional_identifiers['ID_TKU']`), sumber yang sama dengan e-Faktur. `mobile_e164` diturunkan dari `phone` bila berawalan +628.
- NPWP 16 digit berawalan `0` = `0` + 15 digit lama (badan usaha) → disatukan ke 15 digit; NPWP 16 digit orang pribadi (= NIK) tetap 16 digit.
- Library `phonenumbers` **tidak terpasang** di image; normalizer memakainya otomatis bila ada, selain itu fallback deterministik Indonesia (+62). Tambahkan `phonenumbers` ke `Dockerfile` bila ingin validasi internasional penuh.
- Field bayangan adalah **field turunan tersimpan** (`@api.depends`) sehingga selalu sinkron; nilai tampilan (`name`, `phone`, …) tidak pernah diubah. Backfill = hitung ulang idempoten (`res.partner._dedupe_backfill()`, server action "Backfill bidang duplikat kontak").
- **Telepon dan email juga diperiksa saat kontak lama diubah**, dan telepon diperiksa di formulir Pengguna (`res_users.py`), karena keduanya tersimpan di kontak. Nilai yang tidak berubah tidak diperiksa ulang, dan nomor yang sudah dipakai perusahaannya sendiri boleh dipakai stafnya.
- Penegakan "wajib alasan" hanya pada jalur UI (`web_save`) dan impor; kode internal/modul lain yang memanggil `create()` tidak pernah terblokir oleh peringatan lunak (hanya HARD BLOCK yang selalu berlaku).

## 2. Aturan (Lapis 2)

**HARD BLOCK** (per `company_id`; kontak tanpa perusahaan dianggap bersama):
- `npwp_normalized` unik di antara kontak aktif berstatus entitas komersial (tanpa induk, atau punya `nitku_code`). Pengecualian: cabang di bawah induk yang sama dengan NITKU berbeda, atau cabang vs induknya (NITKU cabang terisi & berbeda).
- `nik_normalized` unik.
- `external_place_id` unik di antara kontak aktif top-level; jalur eksplisit: alasan override `shared_building`/`new_branch`, atau dibuat sebagai anak.
- **Dilarang UNIQUE keras** pada email, telepon, nama.

**SOFT WARNING** (`find_candidates` → `{partner_id,name,is_company,parent_name,score,match_level,matched_reasons,…}`):
nama (pg_trgm, `warn`=0,60 / `high`=0,78), telepon eksak, domain email non-publik (saran PIC), alamat eksak (sidik jari; tidak dihitung untuk rekan satu perusahaan, begitu juga telepon dan email milik kantornya), alias lama, ID tempat/NPWP/NIK (level `exact`), saran hierarki ("PT X - Gudang", "PT X Cabang", "Budi (PT X)"). Nama orang saja = level `low` (peringatan ringan); naik bila bersama kota/telepon/email/induk.
Mode (`clickerp_dedupe.override_mode`): `warn` (hanya tampilkan) | `require_reason` (kandidat level `high`/`warn` mewajibkan `duplicate_override_reason`; alasan + kandidat dicatat di chatter).

`evaluate_incoming_partner(payload)` → `{decision: exact_match|review_required|safe_to_create, best_partner_id, candidates}`.

## Beberapa nomor dan email per kontak

- **Nomor WhatsApp** ada di bawah telepon utama bila telepon utamanya bukan nomor seluler. Nomor itu yang dipakai saat mengirim WhatsApp. Bila kosong dan telepon utamanya nomor kantor, dipakai nomor seluler lain yang Anda catat, kecuali yang bertanda Tagihan.
- Permintaan berhenti dari satu nomor berlaku untuk semua nomor kontak itu.
- Tab **Nomor & Email Lain** menampung sisanya, masing-masing dengan kegunaannya: WhatsApp, Kantor, Tagihan, Pribadi, atau Lainnya. Tidak ada batas jumlahnya.
- Semuanya dikenali saat mencari kontak, memeriksa duplikat, dan menerima email. Email dari alamat kedua masuk ke kontak yang sama, bukan membuat kontak baru.
- Kolom email yang berisi beberapa alamat dipisah koma juga dikenali; alamat pertama menjadi yang utama.
- Di jendela Kirim WhatsApp, **Pakai Nomor Lain** menawarkan nomor lain milik kontak itu dan orang-orang di perusahaannya.
- Orang yang berbeda sebaiknya tetap dibuat sebagai kontak sendiri di bawah perusahaannya.

Datanya disimpan di alias kontak (`partner.alias`) yang sudah dipakai deteksi duplikat, jadi tidak ada tabel kedua.

## 3. Konfigurasi (Pengaturan ▸ Duplikat Kontak, atau `ir.config_parameter`)

| Kunci (`clickerp_dedupe.`) | Bawaan | Keterangan |
|---|---|---|
| `override_mode` | `require_reason` | `warn`/`require_reason` |
| `warn_threshold` / `high_threshold` | 0.60 / 0.78 | ambang kemiripan nama |
| `public_email_domains` | kosong | tambahan domain publik (koma) |
| `scan_batch_size` / `scan_max_batches` | 200 / 25 | cron kandidat |
| `place_provider` | **`none`** | `none`\|`osm_photon`\|`google_places` |
| `google_places_api_key` | kosong | BYOK; hanya admin; tak pernah di log/respons klien |
| `google_places_base_url` | `https://places.googleapis.com` | |
| `google_places_field_mask` | `id,displayName,formattedAddress,addressComponents,location,internationalPhoneNumber` | minimal; buang telepon bila tak perlu (SKU lebih mahal) |
| `osm_photon_url` | kosong | Photon self-hosted (jangan instans publik tanpa izin) |
| `place_default_country` | `ID` | juga region telepon bawaan |
| `place_timeout` / `place_rate_limit` | 5 dtk / 20 per pengguna per menit | |

## 4. Adapter Places (opsional, default mati)

Kontrak `PlaceLookupProvider.autocomplete(query, session_token, country_code)` / `get_details(place_id, session_token)` di `services/place_providers/`. Tanpa penyedia/API key/internet → tombol "Cari di Maps" **tidak muncul** dan input manual tetap penuh.

**Google Places API (New)** — diverifikasi pada dokumentasi resmi Google (Des 2026):
- Autocomplete: `POST {base}/v1/places:autocomplete`, header `X-Goog-Api-Key`, body `{input, sessionToken, includedRegionCodes:["id"], languageCode:"id"}`; respons `suggestions[].placePrediction.{placeId,text.text,structuredFormat}`. Field mask di autocomplete opsional.
- Details: `GET {base}/v1/places/{placeId}` dengan `X-Goog-FieldMask` **wajib** (tanpa daftar bawaan). `sessionToken` dikirim sebagai parameter query — *halaman dokumentasi tidak memberi contoh eksplisit; nama parameter mengikuti referensi REST dan perlu diuji dengan kunci sungguhan* (dicatat di `PR_TERAKHIR.md`). Sub-field `addressComponents[].longText/shortText/types` juga belum diuji dengan respons nyata.
- Penagihan: `displayName` = Pro; `internationalPhoneNumber` = Enterprise; alamat/komponen/lokasi = Essentials.

**Alur session token:** `SessionTokenStore` (uuid4, per pengguna, kedaluwarsa 3 menit, memori proses): semua autocomplete dalam satu sesi memakai token yang sama; satu `details` menutup sesi lalu token **dirotasi**. Beda worker = token beda (hanya memengaruhi penagihan, bukan hasil).

**Kepatuhan ToS:**
- Hanya `external_place_id` yang disimpan permanen (diizinkan Google). Nama/alamat/telepon dari details hanyalah **draf** di form yang harus dikonfirmasi user; tidak ada penyimpanan payload mentah, tanpa bulk scraping/auto-enrichment.
- Tidak ada payload Google di chatter/log; log hanya memuat kode kesalahan generik. Cache: hanya Photon (data OSM) menahan hasil ≤ 5 menit di memori untuk `get_details`; Google tidak di-cache.
- 429/timeout/5xx/kunci ditolak → `{ok:false, manual:true, message}`; form tidak pernah terblokir.
- Peringatan UI: "Pastikan nama sesuai legalitas NPWP/Faktur Pajak dan pilih tipe alamat yang tepat."
- Pemetaan alamat: bila `clickerp_address` terpasang, teks alamat diurai ke master wilayah; kecamatan/kelurahan tidak pasti → `clickerp_address_status = needs_review`. Telepon → E.164.

Alur UI: ketik nama → Radar lokal (debounce 600 ms, min 3 huruf) → bila tidak ada kecocokan tombol "Cari di Maps" ditonjolkan (tidak pernah otomatis memanggil penyedia) → pilih hasil → draf diterapkan → Radar dijalankan ulang sebelum simpan.

## 5. Duplicate Hygiene & Safe Merge

- Menu: Kontak ▸ Kebersihan Duplikat ▸ Kandidat Duplikat / Jejak Penggabungan (grup `group_partner_dedupe_manager`, otomatis ke administrator).
- **Pindai Sekarang** di daftar kandidat memeriksa semua kontak saat itu juga (lebih dari 1.000 kontak dikerjakan di latar belakang).
- Kolom **Yang sama** menulis apa yang cocok beserta nilainya, misalnya nomor teleponnya. Pasangan yang datanya sudah diperbaiki keluar sendiri dari antrean (status `resolved`).
- Dua kontak yang sama-sama dipakai akun pengguna atau perusahaan sistem tidak bisa digabung. Layarnya menjelaskan sebabnya dan meminta nomor atau email yang salah diperbaiki.
- Di daftar Kontak, pilih dua kontak lalu **Tindakan ▸ Gabungkan Kontak (Aman)**. Menu *Merge* bawaan dilepas karena menghapus kontak yang digabung.
- Cron harian `_cron_scan`: kursor id, batch; tiap kontak dicari lewat kunci terindeks (NPWP, telepon, email, alamat, GIN trigram) → **bukan O(n²)**. Pasangan kanonik A<B + unik; `ignored_not_duplicate` dan `merged` dilewati; peringatan ringan (`low`/`hierarchy`) tidak masuk antrian.
- **Safe Merge** (`partner.safe.merge.wizard`): pratinjau berdampingan, pemenang per field, hitungan relasi (SO, PO, faktur, pembayaran, pengiriman, lead, anak, karyawan, aktivitas, chatter), wajib centang konfirmasi. Satu savepoint: (1) jejak + snapshot nama/alamat dokumen final (SO/PO terkonfirmasi, faktur posted, pengiriman selesai) di `partner.merge.log.line` — baris ini tidak pernah diubah; (2) alias nama/telepon/email/ID tempat loser → pemenang; (3) pemindahan FK memakai `_update_foreign_keys`/`_update_reference_fields`/`_merge_bank_accounts` bawaan Odoo (aman-unik) — **tanpa** `unlink` bawaan; (4) loser **diarsipkan** + `merged_into_id`; (5) ringkasan di chatter kedua kontak. Gagal di mana pun → rollback bersih (diuji).
- Guard: kontak yang sudah bertransaksi (SO/PO/faktur/pembayaran/pengiriman) tidak dapat di-`unlink` (arsipkan/Safe Merge). Kontak terkait pengguna sistem atau kontak perusahaan sistem tidak boleh digabung sebagai loser.
- Catatan snapshot: dokumen PDF Odoo membaca partner secara langsung, jadi cetakan ulang menampilkan data pemenang; bukti nama/alamat historis ada di jejak merge (dan di snapshot `clickerp_address` bila terpasang, yang tidak disentuh).

## 6. Menghubungkan staging WhatsApp / CSV
```python
res = env['partner.dedupe.service'].evaluate_incoming_partner({
    'name': 'PT Maju', 'is_company': True, 'phone': '0812-3456-7890', 'email': 'a@maju.co.id',
    'vat': '01.234.567.8-901.000', 'street': 'Jl Sudirman No 5', 'zip': '12190', 'company_id': 1})
# res['decision'] ∈ exact_match | review_required | safe_to_create ; res['best_partner_id']; res['candidates']
```
- `exact_match` → pakai `best_partner_id`; `review_required` → antrekan ke peninjau manusia; `safe_to_create` → buat lewat ORM (HARD BLOCK tetap berlaku).
- Impor CSV/Excel bawaan Odoo: konteks `import_file` mengaktifkan penegakan alasan (mode `require_reason`); kolom `duplicate_override_reason` dapat diisi di berkas.
- Queue WhatsApp eksternal belum ada (lihat `PR_TERAKHIR.md`).

## 7. Aktivasi
- **Lokal/dev & produksi:** instal modul → penyedia Maps tetap `none`. Aktifkan hanya dengan mengisi Pengaturan ▸ Duplikat Kontak (Photon: URL; Google: API key milik sendiri). Bawaan `override_mode=require_reason`; turunkan ke `warn` bila tim hanya ingin peringatan.

**Gerbang jalur cepat:** quick-create (`name_create`) yang mirip kontak lama ditolak sehingga form lengkap (dengan Radar) terbuka; konversi lead berhenti sampai pengguna memilih kontak atau mencentang "Tetap buat kontak baru"; form publik hanya menautkan otomatis lewat email (selain itu kontak baru + antrean tinjauan); usulan/agen AI ikut ditegakkan. `find_or_create` (surel masuk) dan proses superuser tidak diganggu.
- Instal pada DB produksi: field bayangan dihitung saat instal (hook); pada DB sangat besar jalankan instal di jendela sepi atau salin DB dahulu.
