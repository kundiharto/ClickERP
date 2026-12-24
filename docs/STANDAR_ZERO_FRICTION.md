# Standar Zero-Friction Data Entry ClickERP

**Prinsip:** pengguna tidak boleh mengetik ulang apa yang sudah diketahui sistem. Membuat draf harus terasa seperti "tempel, periksa, simpan", bukan mengisi formulir panjang. Standar ini **wajib** untuk setiap modul/fitur baru dan ditegakkan oleh `clickerp_roles/tests/test_zero_friction_standard.py` (laporan untuk modul lama, gagal-keras untuk modul yang ditandai). Fondasi bersama ada di modul **`clickerp_smartfill`**.

## 1. Aturan

| # | Aturan | Ukuran |
|---|---|---|
| 1 | **Friction budget** — saat membuat draf, pengguna mengetik **maksimal 5 field wajib**. Kelengkapan lain wajib hanya pada tahap tertentu (`required_on_stage`: Submit/Approve/Publish). | Audit `clickerp.smartfill.audit` |
| 2 | **Klasifikasi tampilan** — tiap field ber-`ui_tier`: `primary` (tampil langsung), `secondary` (tab proses), `advanced` (dilipat/bawah). | `_zf_ui_tier` |
| 3 | **Dilarang minta ketik ulang** data yang sudah ada di dokumen induk, relasi master, atau histori: isian harus `derived` (diturunkan) atau `carry-over` (dibawa). | `_zf_derived` + review |
| 4 | **Hierarki smart entry** (berurutan, berhenti di yang pertama menghasilkan nilai): derived/inherit → default/preset → lookup (internal dulu, eksternal opsional) → parse (aturan dulu; AI BYOK hanya cadangan opsional) → manual. | `SmartFillService.suggest()` |
| 5 | **Minimal satu jalur cepat** per modul transaksional/master: PasteOrDropZone, quick-create inline, Duplikat & Ubah / Terapkan Preset, atau wizard transisi lintas modul yang membawa data & lampiran. | Daftar di §5 |
| 6 | **Kontrak keluaran** `{value, source: rule|lookup|ai, confidence: high|medium|low}`. Keyakinan `low` **disorot** di UI. Sistem **tidak pernah menimpa isian manual secara diam-diam**. Seluruh fitur jalan 100% tanpa kunci AI. | Tes `clickerp_smartfill` |
| 7 | **Master baru lewat jalur cepat wajib melewati gatekeeper anti-duplikat** (`clickerp_partner_dedupe` / `clickerp_address`); jangan menyalin logikanya. | `quick_create_partner()` |
| 8 | **Definition of Done** — laporkan: jumlah field wajib saat draf, daftar field auto-isi + sumbernya, jalur cepat + tes, sorotan keyakinan rendah, celah yang belum selesai (di `PR_TERAKHIR.md`). | §6 |

## 2. Cara memakai (dari modul Anda)

### 2.1 Pasang mixin dan tandai field
`depends` ke `clickerp_smartfill`, lalu:
```python
class Quotation(models.Model):
    _name = 'x.quotation'
    _inherit = ['mail.thread', 'clickerp.smartfill.mixin']

    _zf_ui_tier = {'partner_id': 'primary', 'currency_id': 'secondary', 'owner_id': 'advanced'}
    _zf_derived = {'currency_id': 'kutipan terakhir pemasok', 'owner_id': 'pengguna saat ini'}
    _zf_required_on_stage = {'submit': ['valid_until']}          # dituntut hanya bila kode memanggil zf_check_stage
    _zf_preset_fields = ['currency_id', 'payment_term_id']        # satu-satunya field yang boleh diisi preset
    _zf_draft_required = ['partner_id']                           # kewajiban yang ditegakkan KODE (bukan atribut required)

    def action_submit(self):
        self.zf_check_stage('submit')   # galat jelas: "Lengkapi dulu sebelum “Ajukan”: Berlaku Sampai."
        ...
```
Memasang mixin **tidak mengubah perilaku**: `_zf_required_on_stage` hanya berlaku bila Anda memanggil `zf_check_stage`. Mixin menambah satu kolom `zf_meta` (JSON: field mana diisi otomatis, sumber, keyakinan). Mengubah isian secara manual otomatis menghapus tandanya.

### 2.2 Zona tempel/seret (PasteOrDropZone)
1. Daftarkan profil penguraian di Python:
```python
from odoo.addons.clickerp_smartfill.models.service import smartfill_profile
from odoo.addons.clickerp_smartfill.models import parsers

@smartfill_profile('x.quotation')
def _profile(env, text, ctx):
    return {'fields': parsers.parse_contact(text), 'rows': [...]}   # semua nilai berbentuk parsers.hasil(...)
```
2. Tangani penerapan: `def _smartfill_apply_x_quotation(self, payload)` (bawaan hanya mengisi `fields`). Pakai `zf_apply_results`, `_zf_attach_files`, `_zf_post_source`.
3. Pasang di form: `<widget name="clickerp_paste_zone" profile="x.quotation" hint="…"/>` dan `<field name="zf_meta" invisible="1" force_save="1"/>`.
4. Sorotan di daftar: `<field name="zf_meta" column_invisible="1"/>` (sel bernilai `low` otomatis kuning).

Perilaku zona: tempel (Ctrl+V), ketik lalu "Baca Teks", atau seret berkas. `.txt/.csv/.tsv/.eml` dan PDF berteks dibaca; gambar/PDF pindaian **dilampirkan saja** (OCR di luar lapisan aturan). Hasil tampil sebagai **pratinjau**: tidak ada yang tersimpan sebelum "Terapkan"; isian yang sudah Anda isi tampil sebagai konflik ("Timpa" harus dicentang sadar); keyakinan rendah kuning; teks asli disimpan di chatter.

### 2.3 Preset
`clickerp.smartfill.preset` (Pengaturan ▸ ClickERP ▸ Preset Isian). Urutan keutamaan: **mitra/pemasok → kategori → umum → pemakaian terakhir**. Preset pribadi bawaan; hanya Pengelola Preset yang dapat membagikan. Hanya field dalam `_zf_preset_fields` yang diterima (tak ada jalur menulis `state`, harga, atau persetujuan). Tombol di form: `action_zf_apply_preset` ("Terapkan Preset") dan `action_zf_save_preset` ("Simpan sebagai Preset").

### 2.4 SmartFillService
```python
svc = env['clickerp.smartfill.service']
svc.parse_text('x.quotation', text, use_ai=False)    # {'fields', 'rows', 'ai_used', 'summary', 'warnings'}
svc.suggest('x.quotation', 'payment_term_id', values={...}, scope={'partner_id': 5})   # satu isian lewat seluruh hierarki
svc.lookup_partner(name=..., email=..., phone=...)   # internal; memakai partner.dedupe.service bila ada
svc.quick_create_partner({'name': 'PT Baru'})        # {'status': 'duplicates', ...} bila ada kandidat; harus konfirmasi
```
`source`: `rule` (turunan/preset/parse aturan), `lookup` (data internal), `ai` (cadangan). Hasil AI **selalu `low`**, hanya bila admin menyalakan "Izinkan AI sebagai cadangan" **dan** pengguna menekan "Coba dengan AI", lewat `clickerp.ai.service` (log, kuota, penyamaran data). AI tidak menulis model PI (`ai_guard` pi_core tetap berlaku; `smartfill_apply` tidak masuk `METHOD_WHITELIST`).

### 2.5 Aturan "tidak menimpa"
`zf_apply_results(results, overwrite=())` hanya mengisi field kosong. Nilai yang sama dengan bawaan field (mis. prioritas `0`) dianggap belum dipilih. Field yang sudah diisi menjadi `conflicts`; menimpanya butuh pilihan eksplisit pengguna.

## 3. Penegakan (tes)
`clickerp_roles/tests/test_zero_friction_standard.py`:
- **Laporan** (tidak menggagalkan): ringkasan per modul + `ZF_AUDIT_JSON` di log, daftar model terburuk.
- **Gagal-keras**: model di modul `ZERO_FRICTION_ENFORCED_MODULES` (`clickerp_smartfill`) dan `ZERO_FRICTION_ENFORCED_MODELS` (`pi.inquiry`, `pi.inquiry.line`) tidak boleh melebihi 5 field wajib saat draf. **Tambahkan, jangan kurangi.**
- **Gagal-keras untuk semua pemakai mixin**: tier sah, setiap field yang disebut `_zf_*` ada, profil widget terdaftar.

### Cara audit menghitung (dan batasnya)
Dihitung sekali per field: `required=True` di Python tanpa default, bukan hanya-baca/komputasi, bukan tautan induk baris; `required="1"` konstan di form; dan field di `_zf_draft_required`. `required="<ekspresi>"` dilaporkan sebagai *bersyarat* tetapi tidak dihitung. **Tidak terlihat:** kewajiban di `@api.constrains`/kode `create` yang tak dideklarasikan, field wizard (model transien), field wajib per-baris pada daftar anak. Angka audit karenanya batas bawah; deklarasikan kewajiban kode lewat `_zf_draft_required`.

## 4. Daftar periksa modul baru
1. `_zf_ui_tier` untuk semua field yang tampil; ≤ 5 field wajib saat draf; sisanya `_zf_required_on_stage`.
2. Tak ada isian yang meminta ketik ulang data induk/relasi/histori — turunkan atau bawa.
3. Minimal satu jalur cepat (§5) **dengan tes**.
4. Pembuatan master baru lewat gatekeeper anti-duplikat.
5. Sorotan `low` terpasang (`zf_meta` di form/daftar) dan diuji.
6. Berjalan tanpa kunci AI (tes dengan AI mati).
7. Panduan layar (`STANDAR_PANDUAN_PENGGUNA.md`) menyebut jalur cepatnya.
8. Daftarkan model di `ZERO_FRICTION_ENFORCED_MODELS` begitu patuh.

## 5. Jalur cepat yang sudah ada
| Modul | Jalur cepat | Tes |
|---|---|---|
| `clickerp_pi_inquiry` | **Tempel WA/email/Excel/PDF teks** di Inquiry (pelanggan: kontak + baris; internal: baris), lookup pelanggan & satuan, sorotan baris ber-jumlah-tak-pasti, lampiran, teks asli di chatter; **Terapkan/Simpan Preset** | `clickerp_pi_inquiry/tests/test_smartfill.py` |
| `clickerp_pi_sourcing` | **Duplikat & Ubah** Kutipan Pemasok (kutipan baru, masa berlaku digeser, harga ditandai harus disesuaikan); **Preset per pemasok**; syarat dibawa dari kutipan terakhir pemasok (`onchange`, keyakinan sedang) | `TestQuotationSmartFill` |
| `clickerp_pi_sourcing` | **Tempel penawaran pemasok** (profil `pi.quotation`, aturan tanpa AI, keyakinan per nilai; baris idempoten); Kandidat Discovery → **Buat Kutipan**; baris kutipan → **Analisis Biaya**; wizard Versi Penawaran terisi masa berlaku/garansi/mata uang (harga jual tetap diisi sendiri) | `test_quotation_parse.py`, `test_carry_over.py` |
| `clickerp_pi_inquiry` (carry-over) | Lead → Inquiry (kontak, tenggat, prioritas, PIC, catatan, kanal, lampiran); Inquiry → penawaran (satuan; target harga/anggaran/catatan sebagai catatan **internal**; lampiran) dan → Discovery | `test_carry_over.py` |
| `clickerp_pi_pricing` | Harga baris Inquiry terisi sendiri begitu produk dipilih (0 field wajib baru), pratinjau langsung saat jumlah/harga berubah, **Terapkan** satu klik, harga manual tidak ditimpa, asal dan keyakinan ditampilkan | `test_inquiry_pricing.py`, `test_pi_pricing_e2e.py` |
| `clickerp_pi_dossier` | **Tempel tabel spesifikasi** di produk (atribut dicocokkan master; yang belum ada dilewati) | `TestDossierSmartFill` |
| `clickerp_pi_capability` | **Tempel tabel datasheet** di tab Kemampuan (rentang, akurasi, resolusi; server membaca ulang tiap baris); **Siapkan Kemampuan** membuat baris menurut kategori; satuan dan metode terisi begitu parameter dipilih | `test_preset_paste.py`, `test_datasheet.py` |
| `clickerp_smartfill` | Preset, parser, mixin, audit | `clickerp_smartfill/tests` |

Lampiran disalin lewat `clickerp.smartfill.service.copy_attachments(sumber, tujuan)` (idempoten). Berkas/harga pemasok **tidak** disalin ke Versi Penawaran karena terlihat oleh Sales.

## 6. Uji manual (teks panduan yang seharusnya muncul)
- Inquiry baru ▸ kotak **"Isian Cepat — Tempel pesan WhatsApp/email…"** di atas form. Tempel pesan → tabel pratinjau; baris tanpa jumlah **kuning "Perlu dicek"**; "Terapkan" → baris masuk, daftar menyorot sel kuning; kolom yang sudah Anda isi muncul **"Sudah terisi … tidak diubah kecuali Anda centang Timpa"**.
- Kutipan terverifikasi ▸ **"Duplikat & Ubah"** → kutipan baru: tanggal "Berlaku Sampai" kuning; pesan chatter "SESUAIKAN HARGA".
- Pengaturan ▸ ClickERP ▸ **Preset Isian** kosong menampilkan "Belum ada preset isian" + langkah pertama.

---

## Lampiran A — Audit modul PI (Fase 1–4)
Field wajib saat draf (audit statis, model utama; baris/anak tak dihitung). Semua ≤ 5.

| Model | Wajib saat draf | Catatan |
|---|---|---|
| `pi.inquiry` | pelanggan: **1** (`customer_name`/pelanggan/lead); internal: **2** (`purpose_kind`, `purpose_text`; pemohon & departemen diturunkan) | patuh + terkunci di `ZERO_FRICTION_ENFORCED_MODELS` |
| `pi.inquiry.line` | 1 (`name`) | baris; jumlah default 1 |
| `pi.supplier.quotation` | 2 (`partner_id`, `valid_until_date`) | **tidak diturunkan**: masa berlaku kutipan adalah semantik komersial inti (DK masa berlaku); dibantu Duplikat & Ubah/preset |
| `pi.offer.version` | 2 + 1 bersyarat (`offer_id`, `selling_price`; `recurring_price` hanya langganan) | tidak diubah (harga jual = keputusan persetujuan harga) |
| `pi.supplier.quotation.line` | 1 (`unit_price`) | baris |
| `pi.cost.analysis` | 1 (`quotation_line_id`) | diaudit: dibuat per baris kutipan; tidak diubah |
| `pi.discovery.request` | 1 (`requirement_summary`) | diaudit: ringkasan turun otomatis dari baris inquiry lewat peristiwa discovery; tidak diubah |
| `pi.spec.attribute`, `pi.manufacturer`, `pi.product.document.type`, `pi.eligibility.policy` | 1 | master konfigurasi |
| lainnya (`pi.validity`, `pi.verification`, `pi.decision`, …) | 0–1 (+bersyarat) | sistem/proses |

## Lampiran C — Modul non-PI yang paling banyak melanggar
*Audit statis, hanya daftar; modul-modul ini **tidak diubah**.* Hitungan = field wajib tanpa default pada model utama (batas 5). Modul lain di bawah 3.

| Peringkat | Modul | Model terburuk | Wajib | Field |
|---|---|---|---|---|
| 1 | `clickerp_account_loan` | `account.loan` | **6 (melanggar)** | nama, jumlah, bunga, 3 akun (pinjaman/bunga/pembayaran) — akun layak diturunkan dari jurnal/preset |
| 2 | `clickerp_appointment` | `clickerp.appointment.booking` | 5 (di batas) | jenis, nama, email, mulai, selesai — `stop` layak diturunkan dari durasi jenis; kontak dari lookup |
| 3 | `clickerp_payroll` | `hr.salary.attachment` | 3 (7 model, total 13) | karyawan, komponen gaji, jumlah |
| 4 | `clickerp_documents` | `clickerp.documents.central` | 3 | nama, model, folder |
| 5 | `clickerp_ai_native` | `clickerp.anomaly.mute` | 3 | jenis, kunci grup, sampai |
| 6 | `clickerp_l10n_id_tax` | `clickerp.tax.object` | 3 | nama, jenis, tarif |
| 7 | `clickerp_plm` | `clickerp.eco` | 3 | judul, produk, BoM — BoM layak diturunkan dari produk |
| 8 | `clickerp_account_budget` | `clickerp.budget` | 3 | nama, dari, sampai — tanggal layak diturunkan dari tahun fiskal |
| 9 | `clickerp_appraisals` | `hr.appraisal.goal` | 2 (6 model) | |
| 10 | `clickerp_sign` | `clickerp.sign.request` | 2 (4 model) | nama diturunkan dari templat |
| 11 | `clickerp_planning` | `clickerp.planning.slot` | 2 | mulai, selesai |
| 12 | `clickerp_account_closing`, `clickerp_payment_batch` | `clickerp.closing`, `account.batch.payment` | 2 | |

**Catatan keterbatasan (penting):** daftar ini adalah *batas bawah* dari gesekan nyata. Ia belum menangkap kewajiban di `@api.constrains`/`create`, field wizard, dan kewajiban per baris (mis. banyak modul HR/akuntansi memaksa isian di wizard). Hanya **satu model** (`account.loan`) melampaui anggaran pada audit statis; gesekan terbesar sistem kemungkinan di formulir dengan banyak field *opsional* yang tampil bersamaan (tier `primary` belum dikurasi) dan di dokumen turunan lintas modul yang meminta ketik ulang — keduanya perlu tinjauan UX per modul, bukan hanya hitungan field wajib.
