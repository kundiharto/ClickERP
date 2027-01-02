# Mesin Alamat ClickERP (`clickerp_address`)

Satu sumber kebenaran untuk alamat: **`AddressService`** (server) dan komponen Owl **`AddressInput`** (klien). Semua lokal-dulu: tanpa API berbayar, tanpa dependensi eksternal wajib.

## Adaptasi istilah spesifikasi → Odoo
| Spesifikasi | Implementasi |
|---|---|
| tabel / migrasi | model Odoo (`_name`), kolom dibuat otomatis saat `-i/-u`; hak akses lewat `security/ir.access.csv` (Odoo 20: `ir.access`, menggantikan `ir.rule`) |
| backfill migrasi | `post_init_hook` + `clickerp.partner.address._backfill_from_partners()` (idempoten, kunci `legacy_source`) |
| CLI `seed_addresses` | perintah Odoo `seed_addresses` (`addons/clickerp_address/cli/seed_addresses.py`) |
| REST | controller `type='jsonrpc'` di `/clickerp/address/*` (butuh login) + metode publik `clickerp.address.service` yang bisa dipanggil `orm.call` |
| komponen UI | widget field Owl 3 `clickerp_address_input`, `clickerp_address_snapshot`, aksi klien `clickerp_address.hygiene` |
| CLI/server action | `odoo-bin shell` dengan `env['clickerp.address.seeder'].run(...)` juga bisa |

## Model
- `res.country` (+): `zip_regex`, `zip_required`, `has_districts`, `has_subdistricts`, `label_*` (label dinamis), `clickerp_address_format` (format cetak; token `{street_line} {street2} {area_line} {city} {state} {state_code} {zip} {country}` dll; kolom `address_format` bawaan Odoo **tidak disentuh**, tetapi `res.partner._display_address` memakai format ini, jadi faktur, surat jalan, penawaran, PO, portal, dan kartu kontak mencetak alamat yang sama). Konfigurasi 10 negara di `data/country_data.xml` (ID, SG, MY, US, GB, AU, JP, CN, DE, NL).
- `res.country.state`, `res.city` (+): `source`, `external_ref` (kunci UPSERT), `name_norm` (indeks trigram). Provinsi bawaan Odoo diadopsi (nama dipertahankan), bukan digandakan.
- `clickerp.address.district` (kecamatan), `clickerp.address.subdistrict` (kelurahan/desa).
- `clickerp.address.postal.code`: `dedupe_key = NEGARA|ZIP|nama-tempat-ternormalisasi` (komponen kosong → `''`, jadi aman NULL) dengan constraint unik; `priority` (kemendagri 100 > dr5hn 50 > geonames 10; manual 200). Sumber berprioritas lebih rendah tidak pernah menimpa yang lebih tinggi.
- `clickerp.address.alias`: `jkt, jaksel, jakpus, jakbar, jakut, jaktim, jogja, yogya, sby, bdg, smg, pwt, purwokerto, …` → nama kanonik (dicocokkan sebagai kata utuh).
- `clickerp.partner.address` (alamat terpadu): tipe `contact/invoice/delivery/other`, kolom teks kompatibilitas (`city`, `state_text`, `district_text`, `subdistrict_text`), `status` (`verified | needs_review | legacy`), `raw_input`, `formatted_cache`, `scope` (`general | private`), `legacy_source`.
- Snapshot (`clickerp.address.snapshot.mixin`) pada `sale.order`, `purchase.order`, `account.move`, `stock.picking`: `address_snapshot_json` + `address_formatted_snapshot`, dibekukan saat konfirmasi/posting (SO `sale`, PO `purchase`, faktur `posted`, pengiriman `confirmed/assigned/done`). Menulis ulang snapshot → `UserError`.
- Kolom bantu `clickerp_*` di `res.partner`, `crm.lead` (+ `clickerp_city_id`), kolom terkait di `res.company` dan `stock.warehouse`.
- Karyawan: alamat pribadi = baris `scope='private'` (`hr.employee.clickerp_private_address_ids`, grup `hr.group_hr_user`); alamat kerja tetap `address_id` (kontak biasa).

### Sinkronisasi dengan kolom lama
Kolom alamat `res.partner` **tidak dihapus** dan tetap dipakai laporan/faktur bawaan. Menyunting partner mencerminkannya ke baris alamat utama; menyunting baris alamat utama (kontak, umum) mendorong balik ke partner. Penjaga: context `clickerp_addr_sync`.

### Status alamat
`verified` bila hierarki tanpa konflik **dan** lengkap (negara, provinsi bila ada master, kota, kecamatan/kelurahan bila negara memilikinya, jalan, kode pos bila wajib). Pengisian manual ("isi manual") → `needs_review`. Hasil backfill → `legacy`; disunting → dinilai ulang.

## AddressService (`clickerp.address.service`)
| Metode (alias camelCase) | Fungsi |
|---|---|
| `lookup(level, q, country_id, state_id, city_id, district_id, limit)` | peringkat **exact → alias → prefix → contains → fuzzy (pg_trgm)**; ambang `clickerp_address.trgm_threshold` (bawaan 0.3). Tanpa pg_trgm: fallback `difflib` |
| `reverse_lookup_by_postal_code(country_id, zip)` (`reverseLookupByPostalCode`) | prioritas sumber; negara tanpa kecamatan jatuh ke kota/negara bagian sumber; `ambiguous` bila kode pos mencakup banyak wilayah |
| `validate(vals)` | konflik hierarki, pola kode pos negara, peringatan kode pos↔kota; `ok`/`complete` |
| `format_address(vals)` (`formatAddress`) | format cetak per negara, baris kosong dibuang |
| `snapshot_for_document(roles)` (`snapshotForDocument`) | JSON + teks cetak untuk dokumen |
| `detect_duplicate_addresses(vals)` (`detectDuplicateAddresses`) | duplikat **lunak** (negara+kode pos sama, jalan ≥90% mirip); hanya peringatan |
| `parse_raw_address(raw, country_id)` (`parseRawAddress`) | parser rule-based Indonesia (Jl./Gg./No./RT/RW/Kel./Kec./Kab./Kota/Prov.) + pola Singapura; keluaran `values`, `confidence`, `level`, `matched_by`, `warnings`, `unmatched` |
| `external_parse` | mengurai alamat lewat `clickerp.ai.service` (**nonaktif bawaan**; perlu kunci AI; teks alamat dikirim ke penyedia AI; hasil berkeyakinan paling tinggi `medium`). Penyedia lain: warisi `clickerp.address.external.parser` |
| `hygiene_summary / review_list / duplicates / auto_resolve` | API Address Hygiene, **hanya** grup `Administrator Alamat` |

Semua SQL terparameterisasi (nilai lewat parameter; hanya nama tabel/kolom dari konstanta internal yang diinterpolasi).

## Seeding
Sumber (lokal; diunduh hanya dengan `--download`): dr5hn `countries-states-cities-database` (JSON), `cahyadsn/wilayah` + `cahyadsn/wilayah_kodepos` (CSV `kode,nama` atau SQL), GeoNames kode pos (`{CC}.txt`/`{CC}.zip`). Tata letak `--source-dir`:
```
dr5hn/{countries,states,cities}.json   wilayah/{wilayah,wilayah_kodepos}.{csv|sql}   geonames/{CC}.{txt|zip}
```
Opsi: `--source-dir`, `--countries ID,SG,…` (bawaan ID,SG,MY,US,GB,AU,JP,CN,DE,NL), `--only dr5hn,kemendagri,geonames,backfill`, `--dry-run` (savepoint dibatalkan), `--download` (bawaan mati), `--batch-size`. Keluaran JSON `inserted/updated/skipped/rejected` per entitas + `warnings`. Untuk ID, dr5hn dilewati bila data kemendagri tersedia. Baris ditolak: kode pos tak sesuai `zip_regex`, induk tak ditemukan.

Untuk Indonesia cukup `./tools/wilayah.sh` ([petunjuk](INSTALASI.md#daftar-wilayah)). Negara lain atau sumber berkas sendiri, lokal / produksi (Docker):
```bash
docker-compose run --rm --entrypoint python -v /path/ke/data:/data:ro web /opt/odoo/odoo-bin --addons-path=/opt/odoo/addons,/mnt/clickerp-addons seed_addresses -c /etc/odoo/odoo.conf -d clickerp --db_password="$POSTGRES_PASSWORD" --source-dir /data --dry-run
```
Hapus `--dry-run` untuk menyimpan. Jalankan 2× aman (idempoten). **Cadangkan DB produksi lebih dulu**; seed hanya menambah/menyesuaikan master wilayah, tidak menghapus apa pun.

## UI (Owl)
`AddressInput` (widget `clickerp_address_input`; dengan `options="{'city_only': True}"` hanya satu isian kota, dan teks yang diketik tetap dipakai): negara → label dinamis per negara, cascade bertingkat dengan pencarian (alias & salah ketik), reverse lookup kode pos (hanya mengisi kolom kosong), "Isi manual" → `needs_review`, Smart Paste (pratinjau + confidence; kolom tak cocok disorot bila confidence rendah), tombol "Urai dengan AI" hanya bila diaktifkan dan AI terpasang, pratinjau cetak + lencana status, peringatan duplikat. Dipasang di: kontak (halaman *Alamat*, plus daftar multi-alamat), perusahaan, gudang, lead CRM (parsial), form alamat terpadu; `clickerp_address_snapshot` (read-only) di SO, PO, faktur, pengiriman; halaman **Pengaturan ▸ Mesin Alamat ▸ Address Hygiene**.

## Pengaturan
`clickerp_address.trgm_threshold` (0.05–0.95) dan `clickerp_address.external_parser_enabled` di Mesin Alamat ▸ Pengaturan Alamat.

## Tes
`--test-tags /clickerp_address` (27 tes, fixture offline di `tests/fixtures`): zip_regex per negara, format, parser (Jaksel, Purwokerto, Singapura, teks WA lengkap/tak lengkap), `dedupe_key`, konflik hierarki, duplikat lunak, typo `jakrta/bandng/pwokerto`, seed 2×, kemendagri > geonames, reverse SG/US, snapshot SO/PO/faktur/pengiriman tidak berubah, RBAC alamat pribadi, Hygiene hanya admin.

## Yang belum diverifikasi
Komponen Owl **belum diuji di browser** (container tanpa browser; tour tidak mungkin). Yang sudah pasti: XML view lolos validasi saat instal, JS belum dieksekusi. Lihat `PR_TERAKHIR.md`.
