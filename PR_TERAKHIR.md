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

---

# PR_TERAKHIR — Product Intelligence Fase 5, Studio Kreatif (`clickerp_pi_creative`) — standar ZERO-FRICTION DATA ENTRY

Detail modul: `docs/product-intelligence-creative.md`. **Belum di-commit.**

## Audit standar zero-friction
- **Field wajib saat Draft:** Creative Request **1** (`judul`; jenis, pemohon, perusahaan punya bawaan), Brief **0**, Katalog **1** (`judul`). Syarat lain baru pada tahap (Brief Siap: audiens+pesan; Mulai Produksi: brief siap+produk+syarat komersial; Kirim Review: ≥1 aset; Rilis katalog: berkas disetujui). Peta tahap & `ui_tier` (primary/secondary/advanced) di `models/ui_tiers.py`, dites.
- **Auto-filled & sumbernya:** brief dari produk (permintaan dibuat dengan produk): Audiens ← aplikasi/industri produk (lookup, sedang); Pesan Utama ← deskripsi penjualan (lookup, sedang/rendah bila banyak produk); Klaim ← spesifikasi **terverifikasi** (lookup, tinggi, ditandai terverifikasi); Aset Sumber ← aset disetujui produk (lookup, sedang). Dari teks tempelan: jenis materi, prioritas, tenggat, harga (rule), produk (lookup: kode/part/model tinggi, nama lengkap tinggi, sebagian kata rendah), judul (rule, sedang), pesan utama (rule, **rendah**). Semua tercatat di `pi.creative.autofill` {nilai, sumber rule|lookup|ai, keyakinan}; tampil di tab brief; keyakinan rendah disorot (kuning/merah + peringatan "N isian berkeyakinan rendah").
- **Jalur cepat yang berfungsi (+tes `tests/test_smartfill.py`, 9 tes):** (1) *Tempel Permintaan (WA/Email)* — wizard baca teks → tinjau/ubah → buat permintaan+brief; (2) tombol *Permintaan Kreatif* di produk (brief terisi dari dossier); (3) *Duplikat & Ubah* permintaan; (4) *Isi dari Produk* pada brief (hanya mengisi yang kosong).
- **Tanpa API AI:** 100% rule + lookup internal; tidak ada pemanggilan AI. Tidak menimpa input manual (nilai yang diubah di wizard tidak diklaim otomatis; "Isi dari Produk" hanya kolom kosong).
- **Fondasi bersama:** `clickerp_smartfill` belum ada di master; logika sederhana dibuat di `models/smartfill.py` dengan bentuk {value, source, confidence} yang sama agar mudah dipindah.
- **Celah UX belum selesai:** drop zone PDF/gambar belum ada (tempel baris Excel dari papan klip sudah dibaca, sel dipisah tab); permintaan dari Inquiry **sudah ada** lewat modul jembatan auto-install `clickerp_pi_creative_inquiry` (produk, pelanggan, kebutuhan+syarat, prioritas, tenggat, lampiran; 4 tes); quick-create master produk dari wizard belum ada (karenanya tidak melewati gatekeeper anti-duplikat karena tidak membuat master); pengurai tanggal mengenal dd/mm/yyyy, "5 Januari [2027]", besok/lusa/minggu depan; belum ada pemilih preset; teks tempelan dipotong 5.000 karakter; tampilan wizard di layar ponsel belum dicoba.

## Tambahan Fase 5 (lanjutan): PDF katalog, A/B+komentar pin, tugas lintas departemen, marketing/sign/AI
Rincian di `docs/product-intelligence-creative.md` §1d. `clickerp_pi_creative` kini bergantung pada `clickerp_marketing_automation`, `clickerp_sign`, `clickerp_ai`. **Belum:** PDF memakai tata letak tabel sederhana (tanpa gambar/templat desain); pembanding visual hanya untuk gambar; tanda tangan memakai templat Sign (bukan PDF katalog); wizard A/B dan kanvas pin hanya diuji di Chrome pane desktop; tampilan ponsel belum dicoba.
