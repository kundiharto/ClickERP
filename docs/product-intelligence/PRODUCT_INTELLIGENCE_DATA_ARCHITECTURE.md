# Product Intelligence — Arsitektur Data

> Dokumen 3 dari 8. Status: **RANCANGAN**. Tidak ada migrasi/skrip skema yang dibuat. Nama model memakai awalan `pi.` untuk entitas baru; "ext" berarti memperluas model yang sudah ada lewat `_inherit`.
> Kosakata: **PK** = kunci utama (`id` integer Odoo), **FK** = Many2one (kebijakan `ondelete` disebut bila penting), **immutable** = tidak dapat diubah/dihapus setelah status tertentu (dijaga di lapisan model, bukan UI).

## 1. Prinsip data
1. **Satu pemilik per fakta.** Product 360° mengagregasi; tidak menyalin (kecuali *cache terhitung* yang ditandai non-otoritatif).
2. **Identitas dari Odoo; PI menambah makna.** Produk = `product.template`; pemasok = `res.partner`; pelanggan = `res.partner`; tugas = `project.task`; dokumen = `clickerp.documents.document`.
3. **Versi, bukan timpa.** Penawaran komersial, penawaran pemasok, konten, dan aset memakai versi; versi yang sudah disetujui/terbit tidak dapat diubah.
4. **Snapshot untuk apa pun yang diberikan ke pihak luar** (penawaran pelanggan, publikasi, brosur ber-harga).
5. **Peristiwa dalam transaksi yang sama dengan perubahan** (outbox), diproses idempoten.
6. **Semua keputusan membekas** (`pi.decision`, append-only) bersama bukti kondisi saat memutuskan.

## 2. Peta entitas (ringkas)
```mermaid
erDiagram
    CRM_LEAD ||--o{ PI_INQUIRY : membuka
    PI_INQUIRY ||--o{ PI_INQUIRY_LINE : memiliki
    PI_INQUIRY_LINE ||--o{ PI_INQUIRY_REQUIREMENT : menuntut
    PI_INQUIRY_LINE ||--o{ PI_INQUIRY_MATCH : dicocokkan
    PI_INQUIRY_MATCH }o--|| PRODUCT_TEMPLATE : ke
    PI_INQUIRY_LINE }o--o| PI_DISCOVERY_REQUEST : memicu
    PI_DISCOVERY_REQUEST ||--o{ PRODUCT_TEMPLATE : menghasilkan_kandidat
    PRODUCT_TEMPLATE }o--o| PI_MANUFACTURER : diproduksi_oleh
    PRODUCT_TEMPLATE ||--o{ PI_PRODUCT_SPEC : memiliki
    PRODUCT_TEMPLATE ||--o{ PI_PRODUCT_RELATION : berelasi
    PRODUCT_TEMPLATE ||--o{ PI_OFFER : memiliki
    PI_OFFER ||--o{ PI_OFFER_VERSION : berversi
    PI_OFFER_VERSION }o--o{ PI_SUPPLIER_QUOTATION_LINE : berbasis
    PI_SUPPLIER_QUOTATION ||--o{ PI_SUPPLIER_QUOTATION_LINE : memuat
    PI_SUPPLIER_QUOTATION }o--|| RES_PARTNER : dari_pemasok
    RES_PARTNER ||--o| PI_SUPPLIER_PROFILE : berprofil
    PI_SUPPLIER_QUOTATION_LINE }o--|| PRODUCT_TEMPLATE : untuk
    PI_VALIDITY }o--|| PI_OFFER_VERSION : mengatur
    PI_VALIDITY }o--|| PI_SUPPLIER_QUOTATION : mengatur
    PI_VALIDITY }o--|| PI_PRODUCT_DOCUMENT : mengatur
    SALE_ORDER ||--o{ PI_QUOTE_SNAPSHOT : dibekukan
    PI_QUOTE_SNAPSHOT }o--|| PI_OFFER_VERSION : berasal_dari
    PRODUCT_TEMPLATE }o--o{ PI_CREATIVE_REQUEST : untuk
    PI_CREATIVE_REQUEST ||--o{ PI_ASSET : menghasilkan
    PI_ASSET }o--o{ PRODUCT_TEMPLATE : menampilkan
    PI_CONTENT ||--o{ PI_CONTENT_VERSION : berversi
    PI_CONTENT }o--o{ PRODUCT_TEMPLATE : membahas
    PI_CONTENT_VERSION ||--o{ PI_PUBLICATION : dipublikasikan
    PI_PUBLICATION }o--|| PI_WEBSITE : di
    PRODUCT_TEMPLATE }o--o{ PI_WEBSITE : dipetakan_oleh_PI_PRODUCT_WEBSITE
    PROJECT_TASK }o--|| PI_DOMAIN_EVENT : dipicu_oleh
```

## 3. Daftar entitas, pemilik, dan keputusan pakai-ulang
**Modul pemilik** (kolom 3) menentukan siapa yang berhak menulis; modul lain hanya membaca lewat layanan.
| # | Entitas | Modul pemilik | Pakai-ulang / baru | Tujuan |
|---|---|---|---|---|
| 1 | **Product Master** | `clickerp_pi_core` | ext `product.template` | identitas + `pi_state` + penanda blokir |
| 2 | Product Candidate | `clickerp_pi_core` | `product.template` dengan `pi_state ∈ {candidate, under_review}` (DK-02) | produk yang belum disetujui |
| 3 | Manufacturer | `clickerp_pi_core` | **baru** `pi.manufacturer` | pembuat produk (≠ pemasok) |
| 4 | Supplier / Distributor | `clickerp_pi_sourcing` | `res.partner` + **baru** `pi.supplier.profile` | peran, status persetujuan, risiko |
| 5 | Product Specification | `clickerp_pi_dossier` | **baru** `pi.spec.attribute`, `pi.product.spec` | spesifikasi terstruktur |
| 6 | Product Relationship | `clickerp_pi_dossier` | **baru** `pi.product.relation` | aksesori/alternatif/dll. |
| 7 | Supplier Quotation | `clickerp_pi_sourcing` | **baru** `pi.supplier.quotation` (+`.line`) → sinkron `product.supplierinfo` | kutipan pemasok berversi |
| 8 | Cost Analysis | `clickerp_pi_sourcing` | **baru** `pi.cost.analysis` (+`.component`) | biaya mendarat, kurs |
| 9 | Inquiry | `clickerp_pi_inquiry` | **baru** `pi.inquiry` (+`pi.inquiry.channel`), tautan ke `crm.lead` (DK-01) | permintaan produk (pelanggan atau internal) |
| 10 | Inquiry Requirement | `clickerp_pi_inquiry` | **baru** `pi.inquiry.line`, `pi.inquiry.requirement` | kebutuhan per produk |
| 11 | Inquiry Product Match | `clickerp_pi_inquiry` | **baru** `pi.inquiry.match` | kandidat kecocokan beralasan |
| 12 | Discovery Request | `clickerp_pi_sourcing` | **baru** `pi.discovery.request` | permintaan pencarian ke Purchasing |
| 13 | Supplier / Technical Verification, Commercial Evaluation | `clickerp_pi_core` | **baru** `pi.verification` (+`.item`) kind=`supplier|technical|commercial` | daftar periksa & bukti |
| 14 | Commercial Offer | `clickerp_pi_core` | **baru** `pi.offer` | wadah penawaran komersial per produk (per lingkup) |
| 15 | Commercial Offer Version | `clickerp_pi_core` | **baru** `pi.offer.version` (+`.tier`) | harga/ketentuan berversi |
| 16 | Validity Record | `clickerp_pi_core` | **baru** `pi.validity` | satu mesin masa berlaku |
| 17 | Eligibility Policy / Log / Exception | `clickerp_pi_core` | **baru** `pi.eligibility.policy`, `.log`, `pi.offer.exception` | kebijakan, jejak evaluasi, pengecualian |
| 18 | Product Approval | `clickerp_approvals` | **ext** `clickerp.approval.request`/aturan (kategori PI) | persetujuan |
| 19 | Decision Log | `clickerp_pi_core` | **baru** `pi.decision` | audit keputusan append-only |
| 20 | Product Document | `clickerp_pi_core` (jenis minimal) → diperkaya `clickerp_pi_dossier` | ext `clickerp.documents.document` + **baru** `pi.product.document.type` | datasheet, sertifikat (dengan validitas; dibutuhkan R10 sejak Fase 1) |
| 21 | Product Asset | `clickerp_pi_creative` | ext `clickerp.documents.document` | aset kreatif berversi |
| 22 | Creative Request / Brief / Catalog | `clickerp_pi_creative` | **baru** `pi.creative.request`, `pi.creative.brief`, `pi.catalog` | studio kreatif |
| 23 | Content / Content Version | `clickerp_pi_content` | **baru** `pi.content`, `pi.content.version` | artikel & konten |
| 24 | Website / Product-Website / Publication | `clickerp_pi_content` | **baru** `pi.website`, `pi.product.website`, `pi.publication`, `pi.link.check` | Digital Presence |
| 25 | Customer Quotation Snapshot | `clickerp_pi_core` | **baru** `pi.quote.snapshot` (+`.line`), `pi.quote.impact` | pembekuan penawaran |
| 26 | Workflow / Task | `clickerp_pi_core` | `project.task` ext + **baru** `pi.task.template` | tugas dari peristiwa |
| 27 | Notification | — | `mail` + Insight | tidak ada tabel baru |
| 28 | Domain Event | `clickerp_pi_core` | **baru** `clickerp.domain.event`, `clickerp.domain.event.handled` | outbox idempoten |
| 29 | Audit Log | — | chatter + `pi.decision` + `pi.eligibility.log` | tidak ada tabel "audit" generik baru |
Entitas yang **tidak** dipisah: Workflow (diwujudkan oleh peristiwa + templat tugas + persetujuan), Notification, Audit Log umum, Customer (tetap `res.partner`).

## 4. Definisi entitas inti
> Notasi field: `nama` (tipe, catatan). **Wajib** = required. Semua model ber-`company_id` mendapat aturan perusahaan di `ir.access.csv` (konvensi repo).

### 4.1 `product.template` (ext) — Product Master
| Field | Tipe | Catatan |
|---|---|---|
| `pi_state` | selection | `candidate`, `under_review`, `approved`, `active`, `discontinued`, `archived` (lifecycle) |
| `pi_manufacturer_id` | FK `pi.manufacturer` | *set null* |
| `pi_brand`, `pi_model`, `pi_part_number` | char | normalisasi untuk pencocokan |
| `pi_blocked` / `pi_block_reason` | bool/text | **kill-switch** (recall, risiko) → hard block |
| `pi_owner_id` | FK `res.users` | Product Admin penanggung jawab |
| `pi_eligibility_status` | selection (cache) | `eligible|conditional|blocked|no_offer` — **non-otoritatif**, dihitung ulang saat transaksi |
| `pi_eligibility_checked_at` | datetime | |
| `pi_dossier_score` | float (cache) | kelengkapan 0–100 |
| `pi_spec_revision` | integer | naik saat spesifikasi berubah (dirujuk snapshot) |
**Aturan:** produk dengan `pi_state ∈ {candidate, under_review}` otomatis `sale_ok=False`, `purchase_ok=False`, dan dikecualikan dari domain pemilihan produk bawaan. `Archived` ⇒ `active=False`.
**Keunikan:** `default_code` (SKU) unik per perusahaan (kebijakan baru; saat ini Odoo hanya memperingatkan).

### 4.2 `pi.manufacturer`
`name` (wajib, unik per perusahaan setelah normalisasi), `country_id`, `website`, `aliases` (tag/teks untuk pencocokan), `partner_id` (opsional, bila juga mitra transaksi), `notes`. Relasi: 1 produsen : N produk. Tidak ada siklus hidup rumit (`active`).

### 4.3 `pi.supplier.profile` (satu per `res.partner` pemasok)
| Field | Catatan |
|---|---|
| `partner_id` (PK logis, unik) | FK `res.partner`, *cascade* |
| `roles` | m2m kode: `supplier`, `distributor`, `agent`, `authorized_reseller` |
| `manufacturer_ids` | m2m: merek yang resmi dilayani (dokumen otorisasi disimpan sebagai dokumen bervalidasi) |
| `approval_state` | `draft|under_review|approved|suspended|rejected` (Supplier Approval) |
| `risk_level`, `risk_notes` | penilaian risiko (kriteria dari `pi.verification` kind=supplier) |
| `default_payment_terms`, `default_currency_id` | |
| `performance_*` | **terhitung** (OTD, kualitas, akurasi harga, responsivitas) — bukan input |
Kepemilikan identitas tetap `res.partner` (dedup via `clickerp_partner_dedupe`).

### 4.4 `pi.supplier.quotation` (+ `pi.supplier.quotation.line`)
Header: `name`/`supplier_reference` (unik per pemasok), `partner_id` (FK, wajib), `received_at`, `valid_from`, `valid_until` (lihat Validity), `currency_id`, `incoterm`, `payment_terms`, `state` (`received|verified|valid|expiring|expired|withdrawn|superseded`), `supersedes_id` (versi sebelumnya), `attachment_ids` (dokumen), `owner_id` (Purchasing), `company_id`.
Baris: `quotation_id`, `product_tmpl_id` (FK, boleh kandidat), `description_supplier`, `min_qty`, `unit_price`, `lead_time_days`, `moq`, `warranty_text/months`, `availability_note`, `tier_json`? (harga bertingkat sebagai baris tambahan, bukan JSON).
**Sinkron:** quotation berstatus `valid` ⇒ baris menulis/menutup `product.supplierinfo` (`date_start/date_end` = validitas) sehingga `purchase` memakai harga yang sah. Sinkron satu arah (PI → Odoo).
**Satu produk : banyak pemasok : banyak kutipan** terpenuhi lewat baris kutipan (bukan satu `supplierinfo` tunggal).

### 4.5 `pi.cost.analysis` (+ `.component`)
Merekam bagaimana **purchase cost** (biaya yang dapat dipertanggungjawabkan) dihitung dari satu baris kutipan: `quotation_line_id`, `fx_rate`, `fx_source`, `fx_date`, komponen (freight, asuransi, bea masuk, PPN impor, PPh 22, biaya lokal, lainnya) dengan `kind`, `amount`, `basis`; `landed_cost_per_unit`; `valid_until` (Purchase Cost Validity); `approved_by/at`. Tidak menulis ke akuntansi; hanya dasar margin.

### 4.6 `pi.offer` dan `pi.offer.version`
**`pi.offer`** (Commercial Offer): `product_tmpl_id` (FK), `company_id`, `scope` (opsional: kanal/segmen; bawaan satu per produk-perusahaan), `active_version_id` (FK; cache pointer), `status` (turunan/stored cache: `no_offer|active|expiring|expired|suspended`). Unik: (`product_tmpl_id`, `company_id`, `scope`).
**`pi.offer.version`** (immutable setelah `approved`):
| Field | Catatan |
|---|---|
| `offer_id` (FK), `version_no` | unik (`offer_id`,`version_no`) |
| `state` | `draft → in_review → approved → active → superseded | expired | withdrawn` |
| `quotation_line_id`/`supplier_id` | referensi sumber biaya (m2m ke baris kutipan bila multi-sumber) |
| `purchase_cost`, `cost_currency_id`, `fx_rate`, `cost_analysis_id` | biaya yang dipakai |
| `selling_price`, `currency_id`, `tier_ids` | harga jual & harga bertingkat |
| `margin_abs`, `markup_pct`, `margin_pct` | terhitung & dibekukan saat disetujui |
| `warranty_months`, `warranty_terms` | **terpisah** dari validitas |
| `offer_kind` | `goods|service|subscription` (DK-20): menentukan persyaratan yang berlaku (R11 stok tidak berlaku untuk jasa/langganan) |
| `recurring_plan_id`, `recurring_price` | hanya `subscription`: plan berulang (`clickerp_subscriptions`) dan harga berulang; berlaku pada penagihan pertama dan perpanjangan |
| `lead_time_days`, `availability_mode` | lead time (untuk jasa: waktu mulai layanan); `availability_mode`: `in_stock|indent|dropship|subject_to_availability` (barang) |
| `special_terms` | teks ketentuan khusus |
| `validity_ids` | 1:N ke `pi.validity` (selling price, offer, cost, lead time, special terms, availability) |
| `approval_request_id` | persetujuan (harga) |
| `decision_ids` | `pi.decision` |
| `supersedes_id` | versi yang digantikan |
| `snapshot_hash` | hash isi kanonik (deteksi perubahan tak sah) |
**Efek samping saat `active` (satu transaksi):** menulis/menutup item pricelist (DK-03), memperbarui cermin `list_price`, menerbitkan peristiwa `pi.offer.version.activated`.

### 4.7 `pi.validity` — Validity Record (satu mesin)
| Field | Catatan |
|---|---|
| `kind` | `supplier_quotation`, `purchase_cost`, `selling_price`, `product_offer`, `document`, `availability`, `lead_time`, `special_terms` (8 jenis) |
| `target_model` + `target_id` | rekaman yang diatur (versi penawaran, kutipan, dokumen, dll.); indeks gabungan |
| `valid_from` (datetime UTC, inklusif), `valid_until` (datetime UTC, **eksklusif**) | lihat Spec §3 |
| `end_mode` | `end_of_day_inclusive` (DK-04) atau `exact` |
| `source` | pemilik data (mis. kutipan pemasok #, kebijakan manajemen) |
| `status` | cache: `scheduled|valid|expiring|expired|revoked|renewed` (otoritas = perhitungan waktu, bukan kolom ini) |
| `renewal_rule` | `manual|task|auto_extend_if_unchanged` (hanya untuk jenis tertentu) |
| `responsible_id` | pengguna/peran penanggung jawab |
| `reminder_schedule` | mis. 30/14/7/1 |
| `superseded_by_id` | rantai perpanjangan |
Kendala: `valid_until > valid_from`; satu target boleh punya banyak catatan bersejarah, tetapi tepat satu *aktif* per (`target`,`kind`).

### 4.8 Kebijakan, log, pengecualian eligibility
- `pi.eligibility.policy`: `scope` (perusahaan/kategori produk/semua), `requirement_code`, `severity` (`block|warn|ignore`), `mandatory_locked` (bool; menandai yang **tidak boleh** diturunkan — harga jual, persetujuan komersial, blokir, teknis), `message_template`, `required_clause` (klausa wajib pada penawaran bila kondisional).
- `pi.eligibility.log`: `product_tmpl_id`, `offer_version_id`, `context` (`quotation|confirm|crm|import|api|bulk|portal`), `result`, `reasons_json`, `evaluated_at`, `user_id`, `source_ref` (model/id pemanggil). Ditulis untuk hasil bukan-eligible dan untuk konfirmasi; **bukan** setiap pembacaan.
- `pi.offer.exception`: `product_tmpl_id`, `offer_version_id` (opsional), `target_ref` (pesanan/baris), `violated_codes`, `reason` (wajib), `requested_by`, `approval_request_id`, `valid_until` (pendek), `state`, `used_at`. **Satu pengecualian = satu penggunaan atau jendela waktu pendek**; tidak ada pengecualian permanen.

### 4.9 `pi.quote.snapshot` (+ `.line`) dan `pi.quote.impact`
`sale.order` ↔ snapshot **1:N** (satu per penerbitan/revisi). Snapshot bersifat **immutable**: `order_id`, `revision`, `issued_at`, `issued_by`, `customer_quotation_valid_until`, `terms_text`, `eligibility_result`, `conditions_text` (klausa wajib), `content_hash`.
Baris snapshot: `order_line_id`, `product_tmpl_id`, `offer_version_id`, `product_identity_json` (nama, merek, model, part no., SKU), `spec_revision` + `spec_json` (spesifikasi saat itu), `selling_price`, `currency`, `warranty_months/terms`, `lead_time_days`, `availability_text`.
`pi.quote.impact`: `snapshot_id`, `trigger_event`, `severity`, `status` (`flagged|reviewed_ok|amended|cancelled`), `reviewer_id`, `decided_at`, `note`.

### 4.10 `pi.inquiry` dan turunannya (model sendiri; DK-01)
**Prinsip (keputusan pemilik):** Lead CRM adalah pintu masuk Sales (produk boleh belum ada/valid). Dari lead, Sales dapat (a) **membuat Inquiry** untuk analisis/pencarian produk (boleh banyak per lead), atau (b) **Penawaran Cepat** langsung bila produk sudah layak. Inquiry juga dapat lahir **tanpa pelanggan** atas inisiatif internal.
- **`pi.inquiry`** (header): `name` (INQ-0001), `origin` (`customer|internal`), `lead_id` (FK `crm.lead`; **wajib bila `customer`** — bila dicatat Marketing tanpa lead, sistem membuat lead otomatis setelah cek duplikat pelanggan; *asumsi kerja*), `partner_id` (pelanggan; kosong untuk internal), `contact_id`, `requester_id` (FK `res.users`; **wajib bila `internal`**), `department_id` (`hr.department`; wajib bila internal), `purpose_kind` (internal: `price_check|product_exploration|content_info|internal_procurement`) dan `purpose_text` (wajib bila internal), `channel_id` (FK `pi.inquiry.channel`) + `channel_ref` (pesan asli/URL/ID eksternal), `priority`, `owner_id` (PIC), `deadline`, `budget`, `location`, `state` (`new|analyzing|matched|sourcing|quoted|won|lost|unfulfillable|cancelled`), `company_id`, lampiran (dokumen tersentral).
- **`pi.inquiry.channel`** (registri kanal, dapat diperluas): `code`, `name`, `active`, `connector` (`none|email_alias|web_form|api`). Bawaan: email, telepon/tatap muka (manual), formulir web, **WhatsApp (dicatat manual sampai konektor E4 ada)**, pameran/event, lainnya (DK-19).
- **`pi.inquiry.line`** (satu per produk/jasa yang diminta): `inquiry_id`, `sequence`, `requested_text`, `product_tmpl_id` (pilihan; opsional), `qty`, `uom_id`, `target_price`, `budget`, `match_status` (`ready|incomplete|expired|unmatched|unfulfillable|pending`), `discovery_request_id`, `sale_line_id` (setelah menjadi penawaran), `notes`.
- **`pi.inquiry.requirement`**: `line_id`, `attribute_id` (FK `pi.spec.attribute`, opsional), `name`, `operator`, `value`, `unit`, `mandatory`.
- **`pi.inquiry.match`**: `line_id`, `product_tmpl_id`, `score` (0–100), `matched_by` (`rule|alias|fuzzy|ai|manual`), `reasons_json`, `eligibility_status` (hasil evaluasi saat pencocokan; **bukan** otoritas), `chosen`, `rejected_reason`.
**Cardinality:** lead 1:N inquiry; inquiry 1:N baris; baris 1:N kecocokan; produk ↔ inquiry **N:M** melalui `pi.inquiry.line`/`match`. **Penawaran Cepat** membuat `sale.order` dari baris/produk yang layak (tetap melalui kait penegakan di `sale.order.line`); inquiry **internal tidak** menghasilkan penawaran pelanggan.
**Analitik:** semua metrik permintaan dipisah menurut `origin` ("permintaan pelanggan" vs "inisiatif internal") agar tidak menyesatkan.

### 4.11 `pi.discovery.request`
`name`, `origin_line_ids` (m2m ke baris inquiry — satu permintaan boleh melayani banyak inquiry yang meminta hal serupa), `requirement_summary`, `owner_id` (Purchasing), `state` (`new|searching|candidates_found|verifying|resolved|cannot_fulfill|cancelled`), `candidate_ids` (m2m `product.template` kandidat), `resolution` (`found|alternative|none`), `due_date`.

### 4.12 `pi.verification` (+ `.item`)
`kind` (`supplier|technical|commercial`), `subject_model/id` (pemasok, kandidat produk, versi penawaran), `checklist_template_id`, `items` (kriteria + hasil + bukti dokumen), `result` (`passed|failed|passed_with_conditions`), `verifier_id`, `verified_at`, `valid_until` (verifikasi teknis boleh kedaluwarsa), `approval_request_id`.

### 4.13 Persetujuan & keputusan
- Persetujuan tetap di `clickerp.approval.request` (kategori PI: Supplier, Technical, Cost, Selling Price, Product Activation, Creative, Publication, **Override**). Perluasan: `clickerp.approval.rule` (matriks) — lihat Workflow §5.
- `pi.decision` (append-only; tidak ada write/unlink): `decision_type`, `subject_model/id/version`, `outcome`, `decided_by`, `decided_at`, `reason`, `evidence_json` (harga, validitas, status yang dilihat penyetuju), `approval_request_id`.

### 4.14 Dossier produk (`clickerp_pi_dossier`)
- `pi.spec.attribute`: definisi parameter (nama, tipe, satuan, kategori produk yang memakainya, wajib/tidak, rentang).
- `pi.product.spec`: `product_tmpl_id`, `attribute_id`, `value_*` (number/text/range min–max/enum), `unit_id`, `source` (datasheet/pemasok/uji), `verified` (oleh Technical).
- `pi.product.relation`: `from_tmpl_id`, `to_tmpl_id`, `type` (`accessory|compatible|spare_part|consumable|alternative|complementary`), `notes`; unik (from,to,type).
- `pi.product.application` / `pi.product.faq`: use case, industri, FAQ (sumber pengetahuan untuk konten).
- `pi.product.document.type` (jenis, wajib per kategori?, memiliki validitas?) — **model minimal dibuat di `pi_core` (Fase 1)** karena R10 membutuhkannya; `pi_dossier` memperkaya (kategori, templat). Dokumen sebenarnya tetap di `clickerp.documents.document`.

### 4.15 Studio kreatif
- `pi.creative.request`: `type` (`graphic|photo|video|brochure_catalog|copy|illustration`), `product_ids` (m2m), `brief_id`, `requester_id`, `assignee_id`, `due_date`, `priority`, `commercial_dependency` (`none|technical_only|price|warranty_terms`) → menentukan syarat mulai/rilis, `state` (`new|brief_ready|in_production|review|revision|approved|delivered|cancelled`).
- `pi.creative.brief`: `request_id`, audiens, pesan utama, klaim, larangan, referensi, saluran tujuan, `revision`.
- Aset = `clickerp.documents.document` ext: `pi_asset_type`, `pi_product_ids` (m2m), `pi_request_id`, `pi_usage_rights` (milik sendiri/lisensi pemasok/stok; batas waktu), `pi_creative_state` (`draft|in_review|approved|rejected|retired`), `pi_based_on_offer_version_id` (bila memuat harga), `pi_claims_checked`. Versi melalui `clickerp.documents.version`.
- `pi.catalog` (brosur/katalog tersusun): kumpulan produk + templat + penyematan versi penawaran + `valid_until` (turun dari validitas terkecil).

### 4.16 Konten & kehadiran digital
- `pi.content`: `type` (`product|educational|technical|seo|social`), `title`, `product_ids` (m2m), `inquiry_line_ids` (m2m, asal ide), `asset_ids` (m2m), `owner_id`, `due_date`, `state` (`idea|planned|drafting|review|approved|scheduled|published|update_needed|unpublished|archived`), `keywords`, `commercial_dependency`.
- `pi.content.version`: `content_id`, `version_no`, `body`, `seo_title/description/slug`, `based_on_spec_revision`, `based_on_offer_version_id` (bila memuat harga/klaim), `state`, immutable setelah `approved`.
- `pi.website`: `name`, `base_url` (https), `cms_type` (`manual|wordpress|odoo_website|other`), `integration` (`none|api` + rujukan rahasia di penyimpanan aman), `language`, `active`, `health_status`.
- `pi.product.website`: pemetaan **N:M produk×website** + `intent` (`publish|do_not_publish`), `slug`, `canonical_url`, `state`.
- `pi.publication`: `content_version_id`, `website_id`, `product_ids` (turunan), `url` (diverifikasi milik `website.base_url`), `published_at`, `last_updated_at`, `state` (`scheduled|published|stale|broken|unpublish_requested|unpublished`), `content_hash`, `http_status`, `last_checked_at`, `seo_snapshot_json`. Unik (`content_version_id`,`website_id`,`url`).
- `pi.link.check`: riwayat pemeriksaan tautan (status HTTP, waktu, durasi).

## 5. Relasi kunci yang ditekankan pemilik
| Kebutuhan | Realisasi |
|---|---|
| 1 inquiry → banyak produk | `pi.inquiry` 1:N `pi.inquiry.line` (lead 1:N inquiry) |
| 1 produk ← banyak inquiry | `pi.inquiry.line.product_tmpl_id` / `pi.inquiry.match` (N:M) |
| 1 produk → banyak pemasok | `pi.supplier.quotation.line` (banyak) + `product.supplierinfo` hasil sinkron |
| 1 produk → banyak dokumen | `clickerp.documents.document` (res_model/res_id + `pi_product_ids`) |
| 1 produk → banyak aset kreatif | `pi.asset` (`pi_product_ids` m2m) |
| 1 produk → banyak konten | `pi.content.product_ids` (m2m) |
| 1 produk → banyak website | `pi.product.website` + `pi.publication` |
| 1 produk → banyak tugas lintas departemen | `project.task` dengan `pi_origin_model/id` (+ templat per peristiwa) |
| 1 aset/konten untuk banyak produk | m2m (brosur seri produk, artikel perbandingan) |

## 6. Kepemilikan data (siapa boleh menulis)
| Data | Pemilik tulis | Pembaca |
|---|---|---|
| Identitas & spesifikasi produk | Product Admin/Technical | semua |
| `pi_state`, `pi_blocked` | Product Admin; blokir juga oleh Governance Admin | semua (baca) |
| Penawaran pemasok, biaya | Purchasing | Finance, Management (Sales hanya status, bukan harga beli) |
| Versi penawaran, harga jual | Purchasing (draf) → Pricing Approver (persetujuan) | Sales melihat harga jual & status, **bukan** harga beli/margin |
| Validitas | Layanan validitas (otomatis) + penanggung jawab | semua (baca) |
| Kebijakan eligibility | Governance Admin | audit |
| Inquiry/baris/kecocokan | Marketing/Sales (pelanggan); pemohon internal (internal) | Purchasing (permintaan discovery) |
| Aset kreatif | Markom | Content, Sales (yang disetujui) |
| Konten/publikasi | Content/Web Manager | Markom, Sales |
| Snapshot penawaran | **sistem** saat terbit (tak ada yang menulis manual) | Sales, audit |

## 7. Siklus hidup
| Objek | Status | Transisi & syarat |
|---|---|---|
| **Product Master** | `candidate → under_review → approved → active → discontinued → archived` | `under_review→approved`: verifikasi teknis lulus + (bila produk baru) persetujuan aktivasi; `approved→active`: Product Activation + ≥1 penawaran aktif atau kebijakan "tanpa harga" (DK); `active→discontinued`: Product Admin; tidak mengubah penawaran pelanggan terbuka; `→archived`: tanpa transaksi terbuka |
| **Offer Version** | `draft→in_review→approved→active→superseded|expired|withdrawn` | `approved→active`: validitas harga & penawaran aktif dalam rentang; versi baru `active` otomatis `superseded` versi lama (satu transaksi) |
| **Supplier Quotation** | `received→verified→valid→expiring→expired|withdrawn|superseded` | `valid→expiring` pada ambang pengingat; `expired` oleh waktu |
| **Validity** | `scheduled→valid→expiring→expired` + `revoked|renewed` | status = fungsi waktu; kolom hanya cache |
| **Verification** | `open→in_progress→passed|failed|passed_with_conditions` | `failed` memblokir kemajuan produk |
| **Creative Request** | `new→brief_ready→in_production→review→revision↔review→approved→delivered|cancelled` | syarat mulai tergantung `commercial_dependency` |
| **Aset** | `draft→in_review→approved|rejected→retired` | `retired` otomatis bila penawaran terkait berakhir (aset ber-harga) |
| **Konten** | `idea→planned→drafting→review→approved→scheduled→published→update_needed→unpublished→archived` | `update_needed` otomatis bila spesifikasi/penawaran sumber berubah |
| **Publication** | `scheduled→published→stale|broken→unpublish_requested→unpublished` | |
| **Inquiry** | `new→analyzing→matched|sourcing→quoted→won|lost|unfulfillable|cancelled` (internal berakhir di `matched`/`unfulfillable`/`cancelled`) | tidak otomatis selesai karena produk ditemukan |

## 8. Versioning
| Objek | Mekanisme | Immutability |
|---|---|---|
| Offer | `version_no` + `supersedes_id` | tak dapat diubah setelah `approved` (guard di `write/unlink`) |
| Supplier quotation | revisi = rekaman baru (`supersedes_id`), lampiran tetap | tak dapat diubah setelah `verified` |
| Spesifikasi | `pi_spec_revision` + log perubahan (field-level tracking) | snapshot menyimpan salinan nilai |
| Konten | `pi.content.version` | tak dapat diubah setelah `approved` |
| Aset | `clickerp.documents.version` (ada) | versi lama tetap dapat diunduh |
| Snapshot penawaran | satu per penerbitan | selalu immutable |

## 9. Peristiwa domain (outbox)
**Mekanisme:** `clickerp.domain.event` — baris ditulis **dalam transaksi yang sama** dengan perubahan (jaminan atomik); pemroses (cron + antrean singkat) memanggil penangan terdaftar (`@on_event('kode')`), idempoten lewat `clickerp.domain.event.handled(event_id, handler)` unik; kegagalan → coba ulang berjeda, lalu `dead` + Insight. Kolom: `code`, `aggregate_model/id`, `payload_json` (kecil; ID bukan salinan data), `idempotency_key` (unik), `occurred_at`, `state` (`pending|done|failed|dead`), `attempts`, `company_id`.
| Peristiwa | Produsen | Konsumen (contoh) |
|---|---|---|
| `pi.inquiry.line.matched` / `.unmatched` | inquiry | sourcing (buat discovery), Insight |
| `pi.discovery.resolved` | sourcing | inquiry (tutup baris), tugas |
| `pi.supplier.quotation.received/verified/expiring/expired/superseded` | sourcing | validitas, tugas Purchasing, dampak biaya |
| `pi.cost.changed` | sourcing | offer (tandai revalidasi), dampak penawaran terbuka |
| `pi.verification.passed/failed` | core | produk (kemajuan status), tugas |
| `pi.offer.version.submitted/approved/activated/superseded/expired/withdrawn` | core | pricelist sync, kreatif/konten (aset ber-harga), snapshot impact, notifikasi |
| `pi.validity.expiring/expired/renewed` | core | tugas, notifikasi, Insight, dasbor |
| `pi.eligibility.changed` | core | inquiry (status baris), Product 360°, konten |
| `pi.product.state.changed` | core | semua |
| `pi.quote.snapshot.issued` | core | audit, dampak |
| `pi.quote.impact.flagged` | core | tugas Sales, Insight |
| `pi.asset.approved/retired` | creative | konten, katalog |
| `pi.content.approved/published/update_needed/unpublished` | content | presence, tugas |
| `pi.publication.broken/stale` | content | tugas Web Manager |
**Idempotensi:** kunci = `kode:model:id:versi_atau_tanggal`; penangan boleh dijalankan ulang tanpa efek ganda (mis. pembuatan tugas memeriksa `pi_origin` + `code`).

## 10. Batas transaksi
| Operasi | Satu transaksi mencakup | Di luar transaksi (async via outbox) |
|---|---|---|
| Aktivasi versi penawaran | kunci `pi.offer`; supersede versi lama; set aktif; tulis validitas aktif; sinkron pricelist; tulis `pi.decision`; tulis event | notifikasi, pembaruan konten/aset, penandaan dampak |
| Penerbitan/konfirmasi penawaran | kunci `FOR SHARE` versi aktif tiap baris; evaluasi; tulis snapshot & log; ubah status pesanan | notifikasi, analitik |
| Transisi kedaluwarsa (cron) | per rekaman dengan savepoint; `FOR UPDATE` | tugas, notifikasi |
| Impor/ bulk | per batch ≤ N baris, evaluasi per baris; satu baris gagal ⇒ seluruh batch ditolak dengan laporan (default) | |
| Publikasi | pencatatan `pi.publication` | pemeriksaan tautan |

## 11. Auditability
- `tracking=True` pada field kunci + chatter; **`pi.decision`** menyimpan bukti keputusan; **`pi.eligibility.log`** menyimpan alasan blokir/peringatan; **`pi.offer.exception`** menyimpan pengecualian; log AI (`clickerp.ai.log`) menyimpan alat/usulan.
- Larangan hapus: versi penawaran, snapshot, keputusan, log eligibility, kutipan terverifikasi (arsip, tidak dihapus).

## 12. Indeks dan kinerja (rekomendasi)
- `pi.validity(target_model, target_id, kind, valid_until)`; `pi.offer(product_tmpl_id, company_id)`; `pi.inquiry.line(product_tmpl_id)`; `pi.publication(website_id, state)`; trigram `pg_trgm` pada nama/merek/model/part number produk dan alias produsen untuk pencocokan.
- Cache `pi_eligibility_status` diperbarui oleh peristiwa; **tidak dipercaya** untuk penegakan.

## 13. Tata nama & konvensi
Model `pi.*`; modul `clickerp_pi_*`; kode peristiwa `pi.<agregat>.<kejadian>`; semua teks Indonesia; setiap model berstatus **wajib** aturan panduan pengguna (`STANDAR_PANDUAN_PENGGUNA.md`); setiap model ber-`company_id` wajib aturan perusahaan.
