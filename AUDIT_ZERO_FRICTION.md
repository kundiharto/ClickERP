# Audit Zero-Friction Data Entry Standard - ClickERP

> Tanggal audit: **2026-12-22** · Cabang `master` (HEAD `43f6be4`) · Mode: baca-saja (tidak ada kode aplikasi diubah) · Penyusun: sesi audit otonom; pembacaan modul dilakukan 7 subagen paralel, temuan kunci diperiksa ulang langsung ke kode oleh penyusun.

Legenda bukti: `[VERIFIED-CODE]` = pasti dari kode yang dibaca; `[NEEDS-RUNTIME-CHECK]` = perilaku baru pasti saat dijalankan (UI/Owl, onchange, zona waktu, dll.). Tidak ada server/browser yang dijalankan dalam audit ini. Skor 0-100 bersifat heuristik (friksi 30, tier 15, smart entry 20, jalur cepat 15, confidence 10, anti-duplikat 10) dan hanya untuk membandingkan modul.

## 1. Ringkasan Eksekutif

- **Cakupan:** 51 folder `addons/clickerp_*`. Seluruhnya berstatus Selesai/Aktif atau Parsial (satu Parsial: `clickerp_invoice_ai`); audit mendalam dilakukan pada 49 modul yang memiliki form/entri/penghubung (`clickerp_theme`, `clickerp_mrp_panel`, `clickerp_account_reports`, `_extra` hanya dipindai: bukan modul entri data). **Belum dibangun / di luar `master`:** fondasi `clickerp_smartfill` (SmartFillService/SmartPreset/PasteOrDropZone) dan `pi_creative` (Fase 5) sedang dikerjakan di worktree lain; keduanya tidak dinilai. `CLAUDE.md` dan `MASTER_ROADMAP.md` tidak ada di repo (dicatat, dilanjutkan dengan `docs/*`, `PROGRESS_LOG.md`, `PR_TERAKHIR.md`).
- **Distribusi temuan baru (ID `ZF-`):** total **44** - **P0: 5**, **P1: 28**, **P2: 10**, **P3: 1**.
- **Kabar baik:** friksi *field wajib saat Create/Draft* sudah rendah. Tidak ada modul melewati 5 field, kecuali satu kasus mendekati batas (`account_loan`, 5-6) dan `appointment` backend (5). Mayoritas modul 0-3. Pola estafet yang baik sudah ada (BoM->ECO, payslip run->batch payment, tiket->tugas lapangan, dokumen->sign, kutipan bank, `pi.quick.quote`).
- **Kabar buruk:** standar belum ditegakkan secara sistemik - tidak ada satu pun `ui_tier`/`required_on_stage`, tidak ada SmartPreset/last-used, tidak ada kontrak seragam `{value, source, confidence}`, dan **gatekeeper anti-duplikat belum menutup jalur cepat**.

**5 hambatan input terbesar yang paling menyakitkan user:**

1. **Kontak ganda lewat jalur cepat** (ZF-001, ZF-012, ZF-017, ZF-038): ketik nama di many2one, konversi lead, booking/tiket publik, usulan AI, kutipan pemasok - semuanya lolos dari dedupe; hanya `web_save` form utama dan impor yang dijaga, dan modenya default `warn`.
2. **Auto-fill menimpa kerja manual** (ZF-007, ZF-036, ZF-039, ZF-028, ZF-029, ZF-026): digitalisasi faktur menghapus semua baris dan bisa auto-post ke vendor salah; wizard templat kampanye menghapus aktivitas; plan langganan menimpa harga; AI helpdesk menimpa prioritas.
3. **Fitur yang mati tanpa API key AI** (ZF-008, ZF-018, ZF-028, ZF-032, ZF-033, ZF-035, ZF-037): digitalisasi faktur, parser kutipan pemasok, klasifikasi tiket, auto-sort dokumen, Studio, spreadsheet AI, wizard kampanye AI - melanggar syarat 100% jalan tanpa AI.
4. **Ketik ulang antar modul / carry-over putus** (ZF-013, ZF-014, ZF-019, ZF-030, ZF-034, ZF-027): Inquiry->Quotation/Sourcing, Kutipan->Biaya->Versi, Tiket->Tugas Lapangan->Faktur, lampiran di approval, nama/email booking.
5. **Tidak ada jalur tempel/drop** (ZF-013, ZF-020, ZF-023, ZF-032, ZF-009): teks WA/email, datasheet, mutasi bank, dokumen, kode barcode tak dikenal - hanya `AddressInput` yang punya pola paste->parse->konfirmasi.

## 2. Matriks Kepatuhan per Modul

Kolom *Field Wajib Draft* = jumlah field yang benar-benar diketik user (aktual/target 5); daftar nama field per model ada di detail temuan dan berkas kerja. `rendah` = 1-3 pada pembacaan subagen tanpa daftar eksak di matriks.

| Modul | Status | Field Wajib Draft (Aktual/Target 5) | UI Tier | Smart Entry Tertinggi | Jalur Cepat | Confidence & Safe Overwrite | Anti-Duplicate | Skor | Temuan |
|---|---|---|---|---|---|---|---|---|---|
| clickerp_pi_core | Aktif | 1-2 (name; offer: product_tmpl_id; versi: offer_id, selling_price) | Tidak (tanpa ui_tier; stage-gating baik) | Lapis 1 (derived pi_state) | Tidak ada | n/a | Tidak (SKU/part number) | 52 | ZF-015, 016, 021 |
| clickerp_pi_inquiry | Aktif | 1-3 (partner/customer_name/lead; internal: purpose_kind, purpose_text, department_id) | Tidak | Lapis 2 (find_matches), Lapis 0 sebagian | Penawaran Cepat, Buat Revisi (copy); tanpa paste | Skor tanpa pita; AI dibatasi whitelist | Sebagian (_ensure_lead ya; quick-create tidak) | 63 | ZF-012, 013, 014, 021 |
| clickerp_pi_sourcing | Aktif | 1-2 (+unit_price/baris) | Tidak | Lapis 0 (event inquiry), Lapis 3 AI-only | action_revise, action_new_analysis | Gerbang ai_suggested/ai_checked; tanpa confidence/nilai | Tidak (quick-create pemasok/produk) | 60 | ZF-017, 018, 019, 021 |
| clickerp_pi_dossier | Aktif | 1-2 (spec: product_tmpl_id, attribute_id) | Tidak | Lapis 0/1 sebagian | Product 360 (baca) | n/a | Constraint domain kuat | 56 | ZF-020, 021 |
| clickerp_address | Aktif | 1 (partner: name) | Sebagian (1 widget alamat) | Lapis 3 + Lapis 2 | Smart Paste | Baik (level, badge, needs_review); tanpa diff | Parsial | 82 | ZF-010, 042 |
| clickerp_partner_dedupe | Aktif | 1 (name) | Sebagian (tab sekunder) | Lapis 2/3 | Radar, Safe Merge | Baik (score, match_level) | Gatekeeper - penegakan bolong | 80 | ZF-001, 002, 005 |
| clickerp_brand | Aktif | 0 | n/a | Lapis 2 (email) | - | n/a | Bolong (find_or_create) | 55 | ZF-001, 044 |
| clickerp_barcode | Aktif | 0 | n/a | Lapis 2 + GS1 rule | Scan kamera/wedge | status ok/warning/error | Parsial | 78 | ZF-009, 044 |
| clickerp_guide | Aktif | 3 (admin) | Banner dapat dilipat | Pendukung | Empty-state help | n/a | n/a | 70 | ZF-011 |
| clickerp_ai | Aktif | 0 (sistem) | n/a | Lapis 3 fallback AI BYOK | Usulan + approve | Aman (persetujuan), tanpa confidence | Tidak ada pada propose_create | 72 | ZF-001, 003, 006 |
| clickerp_ai_native | Aktif | 2 (policy) | n/a | Lapis 3 statistik (tanpa AI) | Preview/Undo plan | Baik (otonomi mati default) | create tanpa gatekeeper | 80 | ZF-006 |
| clickerp_invoice_ai | Parsial | 0 (menambah) | n/a | Lapis 3 AI-only | Antrean lampiran | Buruk (menimpa, tanpa confidence) | Tidak (fuzzy) | 48 | ZF-007, 008 |
| clickerp_roles | Aktif | 0 | n/a | Lapis 0 | Payslip run -> batch payment | n/a | Idempoten | 72 | ZF-044 |
| clickerp_theme | Aktif | 0 | n/a | n/a | n/a | n/a | n/a | n/a | - |
| clickerp_account_asset | Aktif | 1 (name) | Sebagian | Lapis 0 (dari tagihan vendor), Lapis 1 (model aset) | Model aset | Onchange menimpa 10 field | n/a | 78 | ZF-026 |
| clickerp_account_loan | Aktif | 5-6 (name, amount, 3 akun, interest_rate) | Tidak | Lapis 5 | Tidak ada | n/a | n/a | 58 | ZF-025 |
| clickerp_account_budget | Aktif | 3 (name, date_from, date_to) | Sebagian | Lapis 1 | Revisi (Duplicate&Modify), wizard generate | n/a | n/a | 80 | ZF-026 |
| clickerp_account_closing | Aktif | 2 (date_from, date_to) | Ya (ringkas) | Lapis 5 | - | n/a | n/a | 75 | ZF-026 |
| clickerp_account_deferred | Aktif | 0 tambahan | Sebagian | Lapis 5 (tanggal/baris) | - | n/a | n/a | 72 | ZF-026 |
| clickerp_account_followup | Aktif | 1 (name) | Ya | Lapis 1 | - | n/a | n/a | 82 | - |
| clickerp_account_reports / _extra | Aktif (laporan) | n/a | n/a | n/a | n/a | AI opsional | n/a | n/a (tidak diaudit mendalam) | - |
| clickerp_bank_import | Aktif | 1 (file) | Ya | Lapis 3 rule (alias ID/EN), preview | Uji parser; duplikat fingerprint | Tanpa source/confidence partner | Duplikat baris kuat | 76 | ZF-023 |
| clickerp_bank_reconcile | Aktif | 0 (saran) | n/a | Lapis 2 (skor + why) | Auto-reconcile massal | Skor tanpa pita | n/a | 74 | ZF-024 |
| clickerp_payment_batch | Aktif | 1 (journal_id) | Ya | Lapis 0/1 | Dari daftar Pembayaran (membawa data) | n/a | n/a | 88 | ZF-026 |
| clickerp_l10n_id_tax | Aktif | 2 (bukti potong: partner_id, tax_object_id) | Sebagian | Lapis 0 (dari tagihan vendor), NPWP derived | Carry-over penuh | NPWP salah diam-diam | Faktur pajak tak dicek unik | 82 | ZF-005, 022, 026 |
| clickerp_payroll | Aktif | 1 (employee_id) | Ya | Lapis 0 (kontrak, struktur, input) | Run wizard | warning_text non-blocking | n/a | 85 | ZF-031 |
| clickerp_payroll_id | Aktif | 0 | n/a | - | - | - | NPWP/NIK/BPJS tak dinormalisasi | 75 | ZF-031 |
| clickerp_appraisals | Aktif | 1 (employee_id) | Ya | Lapis 0 | Kampanye massal (cegah duplikat) | n/a | Ya | 88 | ZF-031 |
| clickerp_planning | Aktif | 2 (start, end) | Ya | Lapis 1 (template shift) bermasalah | Template/wizard kirim | Menimpa manual | n/a | 80 | ZF-029 |
| clickerp_appointment | Aktif | 5 (type, name, email, start, stop) | Sebagian | Lapis 0 kurang (backend) | Booking publik | n/a | Email-only | 70 | ZF-001, 027 |
| clickerp_field_service | Aktif | 1-2 (name, proyek) | Sebagian | Lapis 0 sebagian | Tiket -> tugas | Validasi per tahap (positif) | n/a | 73 | ZF-030 |
| clickerp_helpdesk | Aktif | 1 (name) | Sebagian | Lapis 0 (tim, SLA, nomor) | Merge wizard | AI menimpa tanpa confidence | Email-only (tiket publik) | 72 | ZF-028, 031 |
| clickerp_approvals | Aktif | 1 (category_id) | Sebagian | Lapis 0 (gate/mixin) | Estafet gate | n/a | n/a | 72 | ZF-034 |
| clickerp_documents | Aktif | rendah | Sebagian | Lapis 5 (manual) | Tidak ada drop zone | Auto-sort AI menimpa | Tanpa hash | 55 | ZF-032 |
| clickerp_sign | Aktif | rendah | Sebagian | Lapis 0 (dari dokumen) | Estafet Dokumen -> Sign (PDF+folder) | n/a | n/a | 68 | ZF-035 |
| clickerp_knowledge | Aktif | 0 ketikan | Ya | Lapis 1 (template artikel) | Template artikel | n/a | n/a | 85 | - |
| clickerp_spreadsheet | Aktif | rendah | Sebagian | Lapis 1 (8 template rule) | Template | AI tanpa fallback | n/a | 70 | ZF-035 |
| clickerp_studio | Aktif | - | Tidak | AI-only | Propose-confirm | Baik (konfirmasi) | n/a | 55 | ZF-033 |
| clickerp_insights | Aktif | 0 | n/a | Rule-based 100% | - | n/a | n/a | 90 | - |
| clickerp_mrp_mps | Aktif | rendah | Sebagian | Lapis 1 (usulan vs manual) | - | Pembeda manual vs usulan (positif) | n/a | 78 | ZF-041 |
| clickerp_mrp_panel | Aktif (dasbor) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | - |
| clickerp_mrp_planning | Aktif | rendah | Sebagian | Lapis 1 | - | plan_auto_all mungkin menimpa | n/a | n/a (tidak diskor) | ZF-041 |
| clickerp_mrp_shopfloor | Aktif | rendah | Sebagian | Lapis 0 | - | - | n/a | 82 | ZF-041 |
| clickerp_plm | Aktif | rendah | Sebagian | Lapis 0 (BoM -> ECO) | BoM -> ECO penuh | - | Tanpa pembatas ECO ganda | 84 | ZF-041 |
| clickerp_quality | Aktif | rendah | Sebagian | Lapis 0 (titik -> check -> alert) | Otomatis idempoten | - | n/a | 86 | ZF-040 |
| clickerp_marketing_automation | Aktif | 1-3 | Sebagian | Lapis 1 (templat Python) | Templat/AI wizard | Menimpa kampanye | Tidak | 66 | ZF-036, 037, 038 |
| clickerp_subscriptions | Aktif | rendah | Sebagian | Lapis 1 (plan) | Renewal/upsell copy() | Menimpa harga manual | n/a | 83 | ZF-039 |

Catatan skor: rata-rata modul terskor ≈ 73. Modul terlemah: `invoice_ai` 48, `pi_core` 52, `documents`/`studio`/`brand` 55, `pi_dossier` 56, `account_loan` 58, `pi_sourcing` 60.

## 3. Evaluasi Fondasi Core Engine

| Komponen | Sudah ada | Parsial / kurang | Rekomendasi |
|---|---|---|---|
| Parser alamat rule-based (`clickerp_address/lib/parser.py`, `AddressService.parse_raw_address`) | Fungsi murni, tanpa AI, `matched_by`, `level` high/medium/low, hasil `resolved/unmatched` | Confidence per hasil, bukan per field; ambang hard-coded | Kontrak referensi SmartFillService; keluarkan `fields:[{value,source,confidence}]` |
| `AddressInput` Owl (`static/src/components/address_input.js`) | Smart Paste -> Urai -> tabel -> Terapkan, badge, sorot tak cocok, `needs_review` | Apply tanpa diff/undo; hanya untuk alamat | Ekstrak jadi `PasteOrDropZone` + `<SmartField>` (ZF-010) |
| `partner.dedupe.service` + `normalizer` | `find_candidates`, `evaluate_incoming_partner`, normalisasi HP/NPWP/NIK, Radar, alias, Safe Merge | Penegakan hanya `web_save`/impor; `evaluate_incoming_partner` tanpa pemanggil; default `warn` | Jadikan gatekeeper tunggal (ZF-001/002); angkat normalizer jadi paket bersama (ZF-004) |
| `clickerp.ai.service` | Satu pintu AI, redaksi PII, kuota, log, BYOK | Respons mentah; tanpa pembungkus confidence; tanpa fallback rule | `ask_fields()` dan Lapis 3 fallback (ZF-003) |
| `clickerp.guide` (`scope=new`, `field_hints`) | Banner kontekstual, penjelasan per field | Hanya satu modul memakai `scope=new` | Kanal transparansi 'kenapa terisi ini' (ZF-011) |
| `clickerp_approvals` gate/mixin, `clickerp.documents.central`, estafet roles | Pola estafet data+lampiran lewat `res_model/res_id` | Lampiran tak terbawa (ZF-034); estafet ditulis 3 kali | Angkat jadi wizard estafet bersama |
| `clickerp_barcode` resolver, `clickerp_ai_native` statistik/umpan balik | Resolver berlapis; adaptasi ambang dari koreksi user | Tanpa confidence/source | Pola urutan lapis & 'belajar dari koreksi' untuk SmartPreset |
| `FieldPolicy` (`ui_tier`, `required_on_stage`) | - | Tidak ada sama sekali (pencarian kosong) | Bangun di engine (ZF-042) |
| `SmartPreset` / last-used | - | Tidak ada; 3 cara preset ad hoc (ZF-043) | Bangun di engine |
| `PasteOrDropZone` generik | Hanya pola `AddressInput` | - | Bangun di engine (sedang dikerjakan di `clickerp_smartfill`, belum di master) |

**Apakah lebih efisien melengkapi Smart Entry Engine terpusat dulu?** Ya, dengan satu pengecualian. Sekitar 60% temuan (kontrak confidence, normalisasi, preset, paste/drop, ui_tier, fallback tanpa-AI) adalah satu kelas masalah yang akan diperbaiki berulang jika dikerjakan per modul. Namun **ZF-001/002 (gatekeeper anti-duplikat) tidak perlu menunggu engine**: komponennya sudah ada di `clickerp_partner_dedupe` dan tinggal dipasang di `name_create`/konversi lead/`_clickerp_find_or_create`/eksekutor AI - kerjakan lebih dulu sebagai Sprint 0. Penimpaan diam-diam (ZF-007, 036, 039) juga mandiri dan murah, kerjakan paralel.

### Duplikasi logika lintas modul yang harus dikonsolidasikan
- Normalisasi identifier: ≥7 salinan (ZF-004); part number PI 4 versi.
- Eksekutor aksi AI kembar (ZF-006); parsing JSON AI di spreadsheet padahal ada `ask_json`.
- `pg_trgm` check kembar (address & dedupe); definisi 'alamat sama' ganda (`detect_duplicate_addresses` vs `address_fingerprint`).
- Pola prefill anak ditulis 4 kali, penomoran 'Baru' 3 kali, toleransi ukur quality vs shopfloor, tiga gaya zona waktu (planning/appointment/payroll), pengecekan bentrok jadwal di 4 tempat.
- Konversi 'berlaku sampai' ke `pi.validity` 4 kali; badge kelayakan disalin 5 kali; penjaga bidang sistem (`SYSTEM_FIELDS`) di ≥5 model.
- Pola copy preset ke record (asset), default jurnal pertama (loan, tax_config), pencocokan label->nomor dokumen (bank_rec ×2 + batch), tiga override `_post` terpisah (asset, tax, deferred).
- Marketing punya dedupe sendiri (`unique_field_id`) terpisah dari `clickerp_partner_dedupe`.

## 4. Detail Temuan per Modul

Urutan: fondasi -> PI -> akuntansi -> SDM/layanan -> dokumen/approval -> manufaktur/marketing/langganan -> lintas. Setiap ID juga terdaftar di `PR_TERAKHIR.md` kecuali yang dinyatakan di bagian 5.

### ZF-001 [P0] `clickerp_partner_dedupe + clickerp_brand + clickerp_ai (+ai_native)` - Gatekeeper anti-duplikat tidak menutup jalur cepat pembuatan kontak

- **Bukti:** `clickerp_partner_dedupe/models/res_partner.py:106-138` (enforce hanya bila ctx `partner_dedupe_enforce`/`import_file`, disetel hanya di `web_save`); tidak ada override `name_create` di addons; `odoo/addons/crm/models/crm_lead.py:1966-1987` (konversi lead->partner hanya cocok email); `clickerp_brand/models/partner.py:9-20` (`_clickerp_find_or_create` hanya cocok email, `create` sudo; dipakai `clickerp_appointment/models/appointment.py:322` dan `clickerp_helpdesk/controllers/main.py:54`); `clickerp_ai/models/ai_core.py:255` dan `clickerp_ai_native/models/agent.py:31-34` (`Model.create(values)` tanpa dedupe); `partner_dedupe/models/dedupe_service.py:285` (`evaluate_incoming_partner` tanpa satu pun pemanggil di addons)
- **Dampak pada user:** Kontak ganda lahir lewat jalur paling sering dipakai: ketik nama di many2one lalu 'Buat', konversi lead, booking/tiket publik beda email tapi HP/nama sama, usulan AI 'Buat Kontak'. Hanya form utama (`web_save`) dan impor yang dijaga.
- **Rekomendasi:** Lapis 2/4: pasang `evaluate_incoming_partner` sebagai gatekeeper tunggal di `res.partner.name_create`, `crm.lead._create_customer`, `_clickerp_find_or_create` (pindahkan helper ke modul dedupe atau balik arah dependensi), dan `execute_step`/`propose_create` (kartu persetujuan menampilkan kandidat). `exact_match` -> pakai yang ada; `review_required` -> buka form lengkap dengan Radar. Aktifkan enforce secara default untuk semua `create` non-sistem (kecuali `skip_dedupe_check`).
- **Dependensi:** Mandiri (modul dedupe); lalu dipakai Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-002 [P1] `clickerp_partner_dedupe` - Mode default `warn` tidak menahan apa pun; Radar tidak ada di quick-create

- **Bukti:** `partner_dedupe/models/dedupe_service.py:27` (mode default `warn`), `:303-307` (`_enforce_override` return awal bila bukan `require_reason`); `views/res_partner_views.xml:10` (Radar `invisible="id"`, hanya form utama); `static/src/radar/radar.js:23` (payload lead memakai `partner_name` saja, server `crm_lead.py:10-11` memakai `partner_name or contact_name`)
- **Dampak pada user:** Peringatan bisa diabaikan sehingga 'gatekeeper' tidak menjaga; lead tanpa nama perusahaan tidak memicu Radar di UI.
- **Rekomendasi:** Default `require_reason` hanya untuk kandidat `high`/exact (`warn` tetap lunak); samakan peta payload lead di `radar.js`; verifikasi Radar pada dialog 'Buat dan Edit'.
- **Dependensi:** ZF-001 · **Status bukti:** `[VERIFIED-CODE] / [NEEDS-RUNTIME-CHECK] (dialog)`

### ZF-003 [P1] `fondasi (lintas modul)` - Kontrak seragam {value, source, confidence} belum ada - 4 dialek berbeda

- **Bukti:** address: `clickerp_address/models/service.py:461-468` (float + `level`); dedupe: `dedupe_service.py:205-207` (`score` + `match_level`); barcode: `clickerp_barcode/models/service.py:93-154` (`type`/`status`); invoice_ai: `clickerp_invoice_ai/models/digitize.py:144-145` (tidak ada); PI inquiry `find_matches` mengembalikan `{product, score, matched_by, reasons}`
- **Dampak pada user:** Tiap modul menafsirkan keyakinan sendiri; UI tidak bisa menyorot low-confidence secara seragam; `clickerp.ai.service` hanya mengembalikan respons mentah (`clickerp_ai/models/ai_service.py:94-126`).
- **Rekomendasi:** Definisikan satu kontrak di SmartFillService (`{value, source: rule|lookup|ai, confidence: high|medium|low}`) dengan adaptor untuk lima dialek di atas; tambah `ask_fields(schema, text)` di `clickerp.ai.service` yang membungkus hasil `source=ai`. Ambil `parse_raw_address` sebagai kontrak referensi.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-004 [P2] `fondasi (lintas modul)` - Normalisasi identifier tersebar >=7 salinan (HP, NPWP/NIK, rekening, GTIN, part number)

- **Bukti:** `clickerp_partner_dedupe/services/normalizer.py`; `clickerp_invoice_ai/models/digitize.py:85-89`; `clickerp_bank_import/models/bank_import.py:92`; `clickerp_l10n_id_tax/models/res_partner.py:22-38`; `clickerp_barcode/models/gs1.py:154`; `clickerp_address/lib/text.py:13-43`; part number PI: `pi_inquiry/models/matching.py` (memakai `nz._plain` privat), `pi_core` manufacturer.py, `pi_sourcing` discovery.py `normalize_key`, `pi_sourcing` extract.py:37 (pencarian `=` pada kode mentah)
- **Dampak pada user:** Aturan beda-beda menyebabkan duplikat karena kapitalisasi/format, dan perbaikan harus berkali-kali.
- **Rekomendasi:** Satu paket normalizer bersama (HP E.164, NPWP/NIK, rekening, GTIN, brand+model+part number) yang diimpor semua modul; migrasikan 4 versi part number PI dan loop `isalnum` di invoice_ai.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-005 [P1] `clickerp_partner_dedupe + clickerp_l10n_id_tax` - Field `clickerp_nik` didefinisikan dua kali dan tampil dua kali di form kontak

- **Bukti:** `clickerp_partner_dedupe/models/res_partner.py:32` (dengan `groups`) vs `clickerp_l10n_id_tax/models/res_partner.py:14` (tanpa grup, tanpa saling depend); `l10n_id_tax/views/inherit_views.xml:8-12` (NIK/NPWP/NITKU di tab utama bawah `vat`) vs `partner_dedupe/views/res_partner_views.xml:13`
- **Dampak pada user:** Pembatasan akses NIK tidak konsisten; tiga field identitas pajak menumpuk di halaman utama kontak.
- **Rekomendasi:** Satu pemilik field; modul lain `_inherit` tanpa redefinisi; pindahkan NIK/NITKU ke grup/tab sekunder (`ui_tier=secondary`).
- **Dependensi:** Mandiri · **Status bukti:** `[NEEDS-RUNTIME-CHECK]`

### ZF-006 [P1] `clickerp_ai + clickerp_ai_native` - Dua eksekutor aksi AI kembar; `create` mode auto tanpa gatekeeper

- **Bukti:** `clickerp_ai/models/ai_core.py:244-266` vs `clickerp_ai_native/models/agent.py:25-52`
- **Dampak pada user:** Perbaikan (mis. dedupe, konfirmasi) harus dibuat dua kali; otonomi `auto` bisa membuat master duplikat.
- **Rekomendasi:** Satu `execute_step` bersama di `clickerp_ai`; blok/rute `create` master lewat ZF-001.
- **Dependensi:** ZF-001 · **Status bukti:** `[VERIFIED-CODE]`

### ZF-007 [P0] `clickerp_invoice_ai` - Digitalisasi menimpa isian manual diam-diam dan memilih vendor fuzzy sebelum auto-post

- **Bukti:** `clickerp_invoice_ai/models/digitize.py:106-138` (menulis `partner_id`, `ref`, tanggal; `invoice_line_ids=[(5,0,0)]+lines` di baris 137); `:82-93` (loop semua partner ber-VAT lalu `=ilike`/`ilike` ambil satu); `:182-194` (cron `auto` + `autopost=always` -> `action_post`)
- **Dampak pada user:** Koreksi user pada draf hilang; 'PT Maju' bisa cocok 'PT Maju Jaya Abadi' lalu tagihan terposting ke vendor salah tanpa jejak per-field.
- **Rekomendasi:** Lapis 0/3: isi hanya field kosong, field terisi jadi saran per-field (Apply/Undo); jangan hapus baris bila sudah ada; vendor dicari via `partner.dedupe.service.find_candidates` - hanya `exact_match` diisi otomatis (`source=lookup, confidence=high`), sisanya low-confidence; tolak auto-post bila confidence < high.
- **Dependensi:** ZF-003 · **Status bukti:** `[VERIFIED-CODE]`

### ZF-008 [P1] `clickerp_invoice_ai` - Fitur wajib API key AI: tanpa fallback rule-based dan tanpa confidence per field

- **Bukti:** `clickerp_invoice_ai/models/digitize.py:69-80` (`_clickerp_call_ai` -> `ai.service.complete`, `NOT_CONFIGURED`), `:144-145` (hanya catatan chatter)
- **Dampak pada user:** Melanggar syarat 100% jalan tanpa AI; user tidak tahu field mana hasil tebakan; vendor baru harus diketik ulang dari dokumen (`:109-110`).
- **Rekomendasi:** Lapis 3: ekstraksi teks PDF + regex (NPWP, tanggal, total, nomor faktur) dulu, AI BYOK hanya fallback; tool-schema AI menambah `confidence`; tombol Lapis 4 'Buat vendor dari dokumen' melalui gatekeeper (ZF-001).
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-009 [P1] `clickerp_barcode` - Pindai kode tak dikenal berhenti buntu; resolver tanpa confidence/source

- **Bukti:** `clickerp_barcode/models/service.py:154,390,887`; `clickerp_barcode/static/src/js/barcode_app.js:306-307`; `service.py:80-97` (`_find_product` hanya `strip()`, normalisasi GTIN baru lewat GS1 opsional `gs1.py:154`)
- **Dampak pada user:** Operator gudang harus keluar aplikasi untuk menautkan barcode ke produk.
- **Rekomendasi:** Lapis 4: aksi 'Tempel ke produk' / quick-create produk minimal lewat gatekeeper produk; bungkus hasil `{type, source: lookup|rule, confidence}`; terapkan `gtin_candidates` juga untuk kode polos 8/12/13/14 digit.
- **Dependensi:** ZF-003, ZF-015 · **Status bukti:** `[VERIFIED-CODE]`

### ZF-010 [P2] `clickerp_address` - 'Terapkan' Smart Paste menimpa semua field alamat tanpa diff/undo; confidence per hasil, bukan per field

- **Bukti:** `clickerp_address/static/src/components/address_input.js:316-335`; `models/service.py:461-468`; `lib/parser.py:157-164`
- **Dampak pada user:** User yang sudah mengetik jalan lalu menempel teks lain kehilangan nilai; ambang hard-coded sehingga tidak reusable.
- **Rekomendasi:** Kolom 'nilai sekarang' vs 'hasil parse' dengan centang per field + Undo; ekstrak sebagai `PasteOrDropZone`; keluarkan `fields:[{value, source, confidence}]` dari `parse_raw_address`.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-011 [P2] `clickerp_guide` - Aturan `scope=new` hanya dipakai satu modul; belum menjelaskan field minimum/required_on_stage

- **Bukti:** `clickerp_guide/models/guide.py:37-60,161-165`; hanya `clickerp_pi_inquiry/data/guide.xml` memakai `scope=new`
- **Dampak pada user:** Tidak ada petunjuk 'cukup isi ini dulu' pada kontak, lead, sale.order.
- **Rekomendasi:** Tambah rule `new` yang menyorot field minimum dan menampilkan sumber auto-fill lewat `field_hints`.
- **Dependensi:** Mandiri · **Status bukti:** `[VERIFIED-CODE]`

### ZF-012 [P0] `clickerp_pi_inquiry` - Pelanggan baru tidak pernah menjadi kontak lewat jalur anti-duplikat; `partner_id` quick-create terbuka

- **Bukti:** `clickerp_pi_inquiry/models/quote.py:38`; `wizard/quick_quote.py` (buntu bila partner kosong); `partner_id` pada inquiry dan wizard Penawaran Cepat tanpa `no_quick_create`; enforce dedupe hanya lewat `web_save` (`partner_dedupe/models/res_partner.py:106-138`); `inquiry.py:141-150` (`_ensure_lead` sudah memakai `find_candidates` - pola yang benar)
- **Dampak pada user:** Quick-create nama-saja menghasilkan kontak ganda; di sisi lain pelanggan baru terpaksa keluar alur untuk membuat kontak.
- **Rekomendasi:** Lapis 4: quick-create kontak dari inquiry lewat gatekeeper (ZF-001) dengan prefill dari lead/WA; pengikatan otomatis `inquiry.py:144` ditampilkan transparan (`source=lookup, confidence`).
- **Dependensi:** ZF-001 · **Status bukti:** `[VERIFIED-CODE] / [NEEDS-RUNTIME-CHECK] (UI)`

### ZF-013 [P1] `clickerp_pi_inquiry` - Tidak ada tempel/parse teks WA/email; `lead.description` tidak dibawa

- **Bukti:** `clickerp_pi_inquiry/models/crm_lead.py:16-23` (hanya partner/email/telepon/nama dibawa); tidak ada JS di `static/src` modul
- **Dampak pada user:** Permintaan mentah pelanggan diketik ulang menjadi baris & requirement.
- **Rekomendasi:** Lapis 3: `PasteOrDropZone` di form inquiry: parser rule-based (qty, satuan, merek/model, part number) -> baris dengan confidence; AI BYOK hanya fallback; kecocokan memakai `find_matches`.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-014 [P1] `clickerp_pi_inquiry` - Carry-over Lead->Inquiry->SO/Sourcing putus (satuan, target harga, anggaran, catatan, kanal, lampiran)

- **Bukti:** `clickerp_pi_inquiry/models/quote.py:29,63` (field tidak masuk `sale.order`); `models/line.py:193` + `clickerp_pi_sourcing/models/discovery.py:195-216` (persyaratan diratakan jadi teks); `crm_lead.py:16-23` (owner, deadline, kanal tidak dibawa)
- **Dampak pada user:** Info yang sudah ada di dokumen induk diketik ulang pada Quotation dan Sourcing.
- **Rekomendasi:** Lapis 0: perluas pemetaan derived (uom_id, target_price, budget, notes, channel_ref, lampiran) dan bawa lampiran lewat `clickerp.documents.central`; satukan default turunan lead->inquiry (kini ditulis di dua tempat).
- **Dependensi:** Mandiri · **Status bukti:** `[VERIFIED-CODE]`

### ZF-015 [P1] `clickerp_pi_core` - Produk baru tidak melewati gatekeeper SKU/part number/merek+model; `pi_part_number` tidak unik

- **Bukti:** `clickerp_pi_core/models/product.py` (`pi_part_number`); `models/manufacturer.py` (cek duplikat produsen tidak memeriksa alias)
- **Dampak pada user:** Produk kembar karena beda kapitalisasi/format SKU; tidak ada deteksi saat quick-create produk kandidat.
- **Rekomendasi:** Lapis 2: gatekeeper produk (normalizer ZF-004 + `pi.matching.service.find_matches`) pada `product.template.create` jalur cepat; peringatan lalu blok `exact`.
- **Dependensi:** ZF-004 · **Status bukti:** `[VERIFIED-CODE]`

### ZF-016 [P1] `clickerp_pi_core` - Penawaran + Versi harga butuh dua form terpisah

- **Bukti:** `clickerp_pi_core/models/offer.py` (`pi.offer.product_tmpl_id`) dan `pi.offer.version` (`offer_id`, `selling_price` wajib)
- **Dampak pada user:** Membuat penawaran pertama = dua kali simpan/navigasi.
- **Rekomendasi:** Lapis 4/0: buat versi pertama inline (one2many editable) atau wizard 'Buat Penawaran' yang menurunkan `valid_until` dari preset.
- **Dependensi:** Mandiri · **Status bukti:** `[VERIFIED-CODE]`

### ZF-017 [P0] `clickerp_pi_sourcing` - Quick-create pemasok dan produk kandidat dari baris kutipan/discovery tidak lewat gatekeeper

- **Bukti:** `clickerp_pi_sourcing` view `partner_id` tanpa `no_create` pada profil pemasok/kutipan; `product_tmpl_id` kandidat quick-create di dua view; `models/supplier.py:102-107` (`duplicate_note` baru muncul setelah simpan); `partner_dedupe/dedupe_service.py:27` (mode `warn`)
- **Dampak pada user:** Pemasok/produk ganda dibuat saat entri kutipan; peringatan datang terlambat.
- **Rekomendasi:** Lapis 4 + gatekeeper: quick-create via ZF-001/ZF-015; cek brand+model+part number pada produk kandidat sebelum buat.
- **Dependensi:** ZF-001, ZF-015 · **Status bukti:** `[VERIFIED-CODE] / [NEEDS-RUNTIME-CHECK] (UI)`

### ZF-018 [P1] `clickerp_pi_sourcing` - Parser kutipan pemasok hanya AI, tanpa rule-based dan tanpa confidence per nilai

- **Bukti:** `clickerp_pi_sourcing/wizard/extract.py` (`pi.quotation.extract`, `ask_json`); gerbang hanya `ai_suggested`/`ai_checked` per baris; `wizard/extract.py:37`
- **Dampak pada user:** Tanpa API key tidak ada jalur tempel teks penawaran; ekstraksi ulang menggandakan baris; user harus memeriksa semua sel tanpa sorotan.
- **Rekomendasi:** Lapis 3: parser rule-based (tabel/CSV/teks 'qty x harga') dengan `{value, source, confidence}`, AI fallback; sorot low-confidence; ekstraksi idempoten (kunci baris).
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-019 [P1] `clickerp_pi_sourcing` - Estafet Discovery -> Kutipan -> Biaya putus; wizard `cost_to_version` meminta ketik ulang masa berlaku & garansi

- **Bukti:** `clickerp_pi_sourcing/models/*` dan `wizard/*` tidak memuat aksi 'buat kutipan dari kandidat', 'buat analisis dari baris kutipan', 'buat profil dari kutipan'; wizard `pi.cost.to.version` mewajibkan `selling_price`, `valid_until_date`
- **Dampak pada user:** Data yang sudah ada di kutipan/biaya diketik ulang saat menuju versi penawaran.
- **Rekomendasi:** Lapis 0: tombol estafet tiga arah yang membawa data+lampiran; default `valid_until_date` = batas kutipan/biaya, `warranty_months` dari kutipan.
- **Dependensi:** Mandiri · **Status bukti:** `[VERIFIED-CODE]`

### ZF-020 [P1] `clickerp_pi_dossier` - Tidak ada preset spesifikasi inti per kategori dan tidak ada tempel/impor dari datasheet

- **Bukti:** `clickerp_pi_dossier/models/spec.py` (`pi.product.spec` butuh `product_tmpl_id`, `attribute_id`; `_applicable` hanya dipakai skor, `:136` nilai 0 dianggap kosong)
- **Dampak pada user:** Spesifikasi produk diketik atribut demi atribut.
- **Rekomendasi:** Lapis 1/3: Apply Preset per kategori (atribut inti terisi baris kosong) + PasteOrDropZone datasheet (rule-based dulu).
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-021 [P2] `clickerp_pi_core + pi_inquiry + pi_sourcing + pi_dossier` - Detail UX PI: skor kecocokan tanpa pita high/medium/low, sumber default 'datasheet', tanpa preset komponen biaya

- **Bukti:** `pi_inquiry/models/matching.py:160` (`ai_suggest` mengirim 60 produk pertama tanpa urutan relevansi); `pi_dossier` `source` default `datasheet`; `pi_sourcing` `_onchange_kind` menimpa isian; tidak ada `ui_tier`/preset di keempat modul
- **Dampak pada user:** Kecocokan eksak 100 tetap perlu klik; label sumber menyatakan bukti yang belum ada; user mengetik ulang komponen biaya impor.
- **Rekomendasi:** Petakan skor ke pita confidence + sorot; kandidat AI = top-N lokal; `default source` kosong; SmartPreset komponen biaya.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-022 [P1] `clickerp_l10n_id_tax` - NPWP salah panjang diam-diam dianggap 'tanpa NPWP' sehingga tarif PPh naik; objek pajak baris tanpa default

- **Bukti:** `clickerp_l10n_id_tax/models/res_partner.py:22-34`; `models/withholding.py:66`; `clickerp_tax_object_id` pada baris tagihan tanpa default dari vendor/akun
- **Dampak pada user:** Bukti potong bisa memakai tarif tinggi tanpa peringatan; objek pajak diketik berulang per baris.
- **Rekomendasi:** Lapis 1/2: peringatan (confidence low) untuk NPWP 14/17 digit tidak valid, bukan diam-diam; default `tax_object` dari vendor/akun terakhir (SmartPreset).
- **Dependensi:** Mandiri · **Status bukti:** `[VERIFIED-CODE]`

### ZF-023 [P1] `clickerp_bank_import` - Pencocokan partner tanpa source/confidence dan wildcard `=ilike`; pemetaan kolom tidak tersimpan

- **Bukti:** `clickerp_bank_import/models/bank_import.py:89-116` (pencocokan partner), `:61-76` + `duplicates.py` (deteksi duplikat baris sudah baik)
- **Dampak pada user:** Partner bisa salah cocok tanpa sorotan; `%`/`_` di nama dianggap wildcard; pemetaan kolom diulang tiap impor.
- **Rekomendasi:** Lapis 2/3: `{value, source: lookup, confidence}` via dedupe service; escape wildcard; simpan pemetaan kolom sebagai preset per jurnal; PasteOrDropZone untuk file/teks mutasi.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-024 [P1] `clickerp_bank_reconcile` - Skor saran tidak dipetakan ke pita confidence; auto-reconcile massal tanpa pratinjau

- **Bukti:** `clickerp_bank_reconcile/models/bank_rec.py:53-83` (skor + `why`), `:287-298` (auto massal); `views/matching.xml:77-82`
- **Dampak pada user:** Rekonsiliasi massal bisa salah tanpa pratinjau/laporan rinci.
- **Rekomendasi:** Pita high/medium/low + sorot; wizard pratinjau sebelum auto-reconcile; normalisasi nomor dokumen pada label.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-025 [P1] `clickerp_account_loan` - Pinjaman: 5 field diketik manual (+`interest_rate` tanpa default eksplisit), akun tanpa default last-used, tanpa jalur cepat

- **Bukti:** `clickerp_account_loan/models/loan.py` (`name`, `amount`, 3 akun wajib; `interest_rate` required)
- **Dampak pada user:** Hingga 6 field wajib saat draft; akun diketik tiap pinjaman.
- **Rekomendasi:** Pindahkan 3 akun ke `required_on_stage` (konfirmasi) dengan default last-used/jurnal; tambah Duplicate & Modify / Apply Preset.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-026 [P2] `clickerp_account_asset, budget, closing, deferred, payment_batch` - Penimpaan onchange dan default periode/akun yang belum cerdas

- **Bukti:** `clickerp_account_asset/models/account_asset.py:68-74` (`_onchange_model_id` menimpa 10 field tanpa konfirmasi); `account_budget` & `account_closing` (`date_from`/`date_to` tidak diturunkan dari tahun fiskal); `account_deferred` (tanggal per baris tanpa preset); `l10n_id_tax` nomor Faktur Pajak tak dicek duplikat per vendor; `payment_batch` cocok ke mutasi hanya berdasarkan jumlah
- **Dampak pada user:** Ketik ulang dan risiko menimpa isian manual saat ganti model aset.
- **Rekomendasi:** Hanya isi field kosong atau tampilkan diff; default periode dari tahun fiskal; preset penangguhan per akun/produk; cek unik nomor faktur pajak.
- **Dependensi:** Mandiri · **Status bukti:** `[VERIFIED-CODE]`

### ZF-027 [P1] `clickerp_appointment` - Booking backend memaksa ketik ulang nama/email/akhir waktu (5 field wajib)

- **Bukti:** `clickerp_appointment/views/booking_views.xml:15-24`; model `clickerp.appointment.booking` (`type_id`, `name`, `email`, `start`, `stop` wajib)
- **Dampak pada user:** Memilih kontak tidak mengisi nama/email; `stop` tidak dihitung dari `type.duration`.
- **Rekomendasi:** Lapis 0: onchange `partner_id` -> nama/email; `stop = start + durasi jenis`; field wajib turun jadi `type_id`, `start`, kontak.
- **Dependensi:** Mandiri · **Status bukti:** `[VERIFIED-CODE]`

### ZF-028 [P1] `clickerp_helpdesk` - Klasifikasi AI menimpa prioritas dan tipe diam-diam, tanpa confidence dan tanpa jalur rule-based

- **Bukti:** `clickerp_helpdesk/models/ticket.py:228-233`; `clickerp_ai/models/ai_service.py:117-126` (error tanpa kunci)
- **Dampak pada user:** Pilihan manual agen tertimpa; tombol error tanpa API key.
- **Rekomendasi:** Lapis 3: klasifikasi rule-based (kata kunci/SLA/pelanggan) dulu; AI fallback; hanya isi bila kosong atau sebagai saran dengan confidence.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-029 [P1] `clickerp_planning` - Templat shift: jam templat ditambahkan ke UTC (08:00 jadi 15:00 WIB) dan `_onchange_template` menimpa jam/peran manual

- **Bukti:** `clickerp_planning/models/planning.py:157-173`
- **Dampak pada user:** Jadwal salah zona waktu dan koreksi manual tertimpa.
- **Rekomendasi:** Konversi zona waktu user; hanya isi bila kosong; default peran dari `employee.default_planning_role_id` (`employee.py:9`, kini tidak dipakai).
- **Dependensi:** Mandiri · **Status bukti:** `[NEEDS-RUNTIME-CHECK]`

### ZF-030 [P1] `clickerp_field_service + clickerp_helpdesk` - Carry-over Tiket -> Tugas Lapangan -> Faktur tidak lengkap; risiko stok keluar ganda

- **Bukti:** `clickerp_field_service/models/task.py:355-367,304-324` (lampiran, prioritas, jadwal, analytic, tautan tiket tidak terbawa; proyek FSM `limit=1`); `:263,319-322` (picking FSM dan SO dari material yang sama)
- **Dampak pada user:** Data diketik ulang di tugas dan faktur; potensi pengiriman ganda.
- **Rekomendasi:** Lapis 0: estafet membawa data+lampiran; proyek dari preset; cek idempotensi stok.
- **Dependensi:** Mandiri · **Status bukti:** `[NEEDS-RUNTIME-CHECK]`

### ZF-031 [P2] `clickerp_payroll, payroll_id, appraisals, helpdesk` - Default dan normalisasi SDM/tiket yang belum ada

- **Bukti:** `clickerp_payroll_id/models/hr_version.py:21-25` (NPWP/NIK/BPJS tanpa normalisasi/unik); `clickerp_payroll/wizard/payslip_wizard.py:18` (struktur tanpa default); `clickerp_appraisals/models/appraisal.py:69-71` + `clickerp_appraisals/wizard/wizard.py:17,72` (template `limit=1` tanpa urutan; penerima 360 tanpa default); `clickerp_helpdesk/controllers/main.py:44-58` (tiket publik tanpa anti-duplikat); `clickerp_helpdesk/wizard/wizard.py:22-26` (gabung tiket tak memindahkan lampiran/pengikut/tag)
- **Dampak pada user:** Salah ketik identifier tidak tertangkap; pilihan template tak deterministik.
- **Rekomendasi:** Normalizer bersama (ZF-004) + unik; last-used pada wizard; anti-duplikat tiket (HP+subjek).
- **Dependensi:** ZF-004 · **Status bukti:** `[VERIFIED-CODE]`

### ZF-032 [P1] `clickerp_documents` - Tidak ada drop zone / upload wizard / klasifikasi rule-based; auto-sort AI menimpa folder; tanpa deteksi duplikat file

- **Bukti:** `clickerp_documents/views/document_views.xml:38-67` (kanban tanpa area unggah); `models/document.py:306` (`save_attachment_to_documents` tanpa pemanggil); `models/folder.py:233-258` (auto-sort AI memindahkan dokumen tanpa konfirmasi/confidence); `clickerp_ai/models/ai_service.py:92` (UserError tanpa kunci); `default_tag_ids` hanya dipakai alias email
- **Dampak pada user:** Unggah dokumen = banyak klik + klasifikasi manual; tanpa kunci AI auto-sort mati; berkas sama bisa diunggah ganda.
- **Rekomendasi:** Lapis 3/4: `PasteOrDropZone` di kanban + klasifikasi rule-based (nama berkas, tipe, pemasok) dengan confidence; auto-sort = saran, bukan pindah otomatis; hash berkas untuk anti-duplikat.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-033 [P1] `clickerp_studio` - Seluruh pembuatan laporan/otomasi/kolom kustom bergantung pada AI

- **Bukti:** `clickerp_studio/models/ai_integration.py`; `views/studio_views.xml:27` (form manual hanya menampilkan definisi readonly); `models/customize.py:97-103` (semua kolom kustom di satu group tanpa tier)
- **Dampak pada user:** Tanpa API key modul tidak bisa dipakai.
- **Rekomendasi:** Form manual terbatas (preset otomasi/laporan) sebagai jalur utama, AI fallback; pola propose-confirm dipertahankan.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-034 [P1] `clickerp_approvals` - Permintaan persetujuan tidak membawa lampiran dari transaksi induk; aturan wajib ganda sejak Draft

- **Bukti:** `clickerp_approvals/models/gate.py` (`action_request_approval`); `data/approval_data.xml` (kategori `contract`/`payment`: `has_document=required`); `views/request_views.xml:44-60` (`required=` di XML aktif sejak Draft padahal `_check_ready` sudah menjaga saat kirim)
- **Dampak pada user:** Pemohon unggah ulang berkas yang sudah ada di transaksi.
- **Rekomendasi:** Lapis 0: bawa lampiran induk via `res_model/res_id`; pindahkan `required` XML ke `required_on_stage` (Submit).
- **Dependensi:** Mandiri · **Status bukti:** `[VERIFIED-CODE]`

### ZF-035 [P2] `clickerp_spreadsheet + clickerp_sign` - Spreadsheet: 3 mode AI tanpa fallback; Sign: tanda tangan tak dapat dipakai ulang dan estafet PDF belum penuh

- **Bukti:** `clickerp_spreadsheet/models/document.py:398-490` (8 template rule-based sudah ada untuk fallback; filter wizard sisip diketik sebagai teks Python); `clickerp_sign/static/src/public/sign_page.js:24-62`; `clickerp_sign/wizard/wizard.py:38-43` (hanya penandatangan pertama terisi), `_onchange_template_id` menimpa semua baris
- **Dampak pada user:** Ketik ulang filter/tanda tangan; kehilangan penandatangan saat ganti template.
- **Rekomendasi:** Fallback rule-based ke 8 template; simpan tanda tangan (opt-in); onchange hanya isi bila kosong.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-036 [P0] `clickerp_marketing_automation` - Wizard Templat dan wizard AI menimpa kampanye diam-diam dan menghapus semua aktivitas

- **Bukti:** `clickerp_marketing_automation/models/templates.py:132-138` (`campaign.write(model_id, trigger_type, domain)` lalu `campaign.activity_ids.unlink()`); `views/campaign_views.xml:13-14` (tombol hanya disembunyikan saat kampanye berjalan)
- **Dampak pada user:** Kampanye yang sudah disusun user hilang tanpa konfirmasi.
- **Rekomendasi:** Konfirmasi dengan ringkasan diff; terapkan sebagai kampanye baru (Duplicate & Modify) atau hanya pada kampanye kosong.
- **Dependensi:** Mandiri · **Status bukti:** `[VERIFIED-CODE]`

### ZF-037 [P1] `clickerp_marketing_automation` - Wizard AI tanpa fallback tanpa kunci; pembuatan mailing list dan program diskon 10% tanpa konfirmasi

- **Bukti:** `clickerp_ai/models/ai_service.py:90-92`; `templates.py:119-127,161`; tombol 'Tanya AI' selalu tampil
- **Dampak pada user:** Efek samping tak diminta; fitur mati tanpa API key.
- **Rekomendasi:** Templat rule-based dari Python dipindah ke data/preset; AI fallback; tampilkan efek samping sebagai opsi centang.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-038 [P1] `clickerp_marketing_automation` - Enroll kampanye tidak melewati gatekeeper kontak; dedupe sendiri

- **Bukti:** `clickerp_marketing_automation/models/campaign.py:179-200` (hanya `unique_field_id`, opsional dan default kosong); `events.py:11-12` (`email =ilike` `limit=1`); manifest tidak bergantung `clickerp_partner_dedupe`
- **Dampak pada user:** Kontak ganda ikut menerima pesan ganda; pemicu event memilih partner ambigu.
- **Rekomendasi:** Pakai `partner.dedupe.service` untuk resolusi kontak; default `unique_field_id` = email ternormalisasi.
- **Dependensi:** ZF-001 · **Status bukti:** `[VERIFIED-CODE]`

### ZF-039 [P1] `clickerp_subscriptions` - `plan_id` menimpa `price_unit` manual pada baris SO; plan tak membawa harga/duplikat

- **Bukti:** `clickerp_subscriptions/models/subscription.py:112-126`; `plan.py:25` (harga `copy=False`); `subscription.py:346-353` (upsell tidak membawa alamat, fiscal position, team)
- **Dampak pada user:** Harga manual tertimpa; ketik ulang harga plan dan alamat saat upsell.
- **Rekomendasi:** Hanya isi harga bila kosong; prefill dari `list_price`; salin harga pada duplikat; carry-over alamat/FP/team.
- **Dependensi:** Mandiri · **Status bukti:** `[VERIFIED-CODE]`

### ZF-040 [P1] `clickerp_quality` - Titik kontrol tanpa scope berlaku untuk semua produk (default `required=True`) sehingga bisa memblokir validasi picking

- **Bukti:** `clickerp_quality/models/` `_matches_product` mengembalikan True bila scope kosong; tidak ada preset titik
- **Dampak pada user:** Titik baru tanpa scope diam-diam menjadi blokade global.
- **Rekomendasi:** Wajib scope atau konfirmasi eksplisit; preset titik per kategori.
- **Dependensi:** Mandiri · **Status bukti:** `[NEEDS-RUNTIME-CHECK]`

### ZF-041 [P2] `clickerp_plm, mrp_mps, mrp_shopfloor, mrp_planning` - Pengisian silang dan penimpaan jadwal yang belum cerdas

- **Bukti:** `clickerp_plm` (ECO manual: `product_tmpl_id`/`bom_id` tak saling terisi, tanpa pembatas ECO ganda pada BoM); `clickerp_mrp_mps` (parameter tak diambil dari reorder rule, tanpa tambah massal); `clickerp_mrp_shopfloor` (tak bisa salin langkah antar operasi); `clickerp_mrp_planning` `plan_auto_all` mungkin menimpa jadwal manual
- **Dampak pada user:** Ketik ulang BoM/produk, parameter MPS, langkah operasi.
- **Rekomendasi:** Onchange dua arah; parameter MPS dari reorder rule; 'Salin langkah dari operasi'; jangan timpa jadwal manual.
- **Dependensi:** Mandiri · **Status bukti:** `[NEEDS-RUNTIME-CHECK]`

### ZF-042 [P2] `fondasi (seluruh repo)` - Tidak ada klasifikasi `ui_tier`/`required_on_stage` sama sekali

- **Bukti:** Pencarian `ui_tier`/`required_on_stage` di `addons/` kosong; progressive disclosure hanya notebook/`invisible` kondisional (mis. `clickerp_address/views/host_views.xml:8-26`)
- **Dampak pada user:** Tiap modul menyusun sendiri; tidak bisa diaudit/diatur seragam.
- **Rekomendasi:** `FieldPolicy` di SmartFill (metadata `ui_tier` + `required_on_stage` per field, penerapan ke `required`/`invisible` view); adopsi bertahap mulai modul transaksional.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-043 [P2] `fondasi (seluruh repo)` - Tidak ada SmartPreset / memori nilai terakhir

- **Bukti:** Pencarian `ir.default`/`last_used`/preset di `addons/` (python) kosong; tiga cara preset berbeda ditulis sendiri (asset model, planning/worksheet template, subscription plan)
- **Dampak pada user:** Akun, pajak, template, struktur diketik ulang tiap dokumen.
- **Rekomendasi:** `SmartPreset` (last-used per user/perusahaan + preset bernama) dipakai loan, asset, payslip wizard, planning, quality, dll.
- **Dependensi:** Butuh Smart Entry Engine · **Status bukti:** `[VERIFIED-CODE]`

### ZF-044 [P3] `clickerp_address, brand, barcode, roles` - Poles: parser alamat eksternal lewat `ai.service`, dependensi terbalik brand<->dedupe, PasteOrDrop daftar kode barcode, mixin sign pada partner

- **Bukti:** `clickerp_address/models/service.py:475-483`; `clickerp_partner_dedupe` manifest `depends clickerp_brand`; `clickerp_barcode/static/src/xml/barcode_app.xml`; `clickerp_roles/models/adoption.py:74-77`
- **Dampak pada user:** Mikro-friksi dan pemeliharaan.
- **Rekomendasi:** Rute parser eksternal lewat `clickerp.ai.service`; pindahkan helper ke dedupe; verifikasi field mixin sign pada form kontak.
- **Dependensi:** Mandiri · **Status bukti:** `[NEEDS-RUNTIME-CHECK]`

## 5. Temuan Duplikat / Sudah Tercatat

Dibandingkan dengan seluruh isi `PR_TERAKHIR.md` (dua bagian lama: *Anti-Duplicate Engine* dan *Mesin Alamat*; tidak ada ID item, hanya butir prosa). Tidak ada ID lama berformat `[XX-NNN]` yang bisa dirujuk; rujukan di bawah memakai judul bagian + butir.

| Butir lama di `PR_TERAKHIR.md` | Hubungan dengan audit ini | Perlakuan |
|---|---|---|
| Anti-Duplicate: 'Penegakan alasan hanya saat pembuatan lewat UI/impor; edit kontak lama tidak memaksa alasan' | Sebagian = bagian dari ZF-001/002 (penegakan hanya `web_save`/impor) | Tetap ditulis sebagai ZF-001 karena cakupan audit jauh lebih luas (name_create, konversi lead, AI, find_or_create); ZF-001 mencantumkan rujukan butir lama |
| Anti-Duplicate: 'Queue WhatsApp eksternal: `evaluate_incoming_partner` siap dipakai, penghubung belum dibuat' | Memperkuat ZF-001 (fungsi gerbang belum punya pemanggil) | Dirujuk dari ZF-001, tidak ditulis ulang |
| Anti-Duplicate: 'Alat batch lanjutan... penggabungan otomatis' dan 'Optimasi UI Radar' | Bukan temuan zero-friction | Dibiarkan sebagai item lama |
| Anti-Duplicate: 'Instal `phonenumbers` di Dockerfile' | Mendukung normalisasi HP (ZF-004) | Dirujuk, tidak ditulis ulang |
| Mesin Alamat: 'Konversi lead->kontak membawa `clickerp_*`... alur gabung lead tidak ditangani' | Berbeda dari ZF-001 (carry-over alamat vs gatekeeper dedupe) | Tidak menimpa; ZF-001 hanya menyentuh gatekeeper saat konversi |
| Mesin Alamat: 'Parser eksternal (libpostal/Photon)' | Terkait ZF-044 (rute lewat `ai.service`) | Dirujuk; tidak diduplikasi |
| Anti-Duplicate: `is_company` dari NPWP; Safe Merge >2 kontak | Bukan zero-friction | Dibiarkan |

Item lain dari catatan serah-terima sesi PI (`pi-sourcing-handover.md`, `barcode-d2.md`) - mis. `clickerp_roles` tidak mendeklarasikan `clickerp_quality` di `depends` - **bukan temuan zero-friction** dan tidak dimasukkan (disebutkan agar tidak hilang).

## 6. Rekomendasi Urutan Eksekusi Sprint

**Sprint 0 - Tambal cepat (mandiri, tanpa menunggu engine):** ZF-001 (gatekeeper di `name_create`/konversi lead/`_clickerp_find_or_create`/eksekutor AI), ZF-002, ZF-007 (invoice_ai tidak menimpa + vendor via dedupe + larang auto-post low-confidence), ZF-036 (konfirmasi sebelum timpa kampanye), ZF-039 (jangan timpa `price_unit`), ZF-005.

**Fase 1 - Fondasi/Core (Smart Entry Engine):** ZF-003 (kontrak `{value, source, confidence}`), ZF-004 (normalizer bersama), ZF-042 (`FieldPolicy`: `ui_tier`, `required_on_stage`), ZF-043 (`SmartPreset`/last-used), `PasteOrDropZone` + `<SmartField>` (ekstrak dari `AddressInput`, ZF-010), ZF-006, ZF-011. Hasil harus 100% jalan tanpa API key dan memakai gatekeeper ZF-001.

**Fase 2 - P0/P1 modul utama (memakai engine):** PI: ZF-012, 013, 014, 015, 016, 017, 018, 019, 020; Akuntansi/faktur: ZF-008, 022, 023, 024, 025; dokumen/approval: ZF-032, 034; jadwal/layanan: ZF-027, 028, 029, 030; marketing/langganan/mutu: ZF-037, 038, 040; ZF-009, ZF-033.

**Fase 3 - P2/P3 dan konsolidasi:** ZF-021, 026, 031, 035, 041, 044; adopsi `ui_tier` bertahap ke form partner/lead/sale/purchase/faktur; hapus duplikasi logika yang tercantum di bagian 3.

**Yang perlu diverifikasi runtime lebih dulu (browser):** dialog quick-create/Radar (ZF-002/012/017), merge atribut `clickerp_nik` (ZF-005), zona waktu template shift (ZF-029), stok ganda FSM (ZF-030), dampak titik kualitas tanpa scope (ZF-040), serta seluruh UI Owl yang oleh pemilik sendiri belum diverifikasi di browser (`PR_TERAKHIR.md`).

## 7. Hal yang Tidak Sempat / Tidak Bisa Diaudit
- **Tanpa runtime:** tidak ada server/browser/DB yang dijalankan (aturan audit; port 8069 milik pemilik tidak disentuh). Perilaku UI Owl, onchange, tampilan view, dan angka waktu-jalan hanya dari pembacaan kode.
- **Dibaca dangkal/tidak:** isi laporan `account_reports`/`_extra`, `vat_period.py` & eksportir pajak, `account_closing` checks, perhitungan budget, `hr_version_views.xml`, controller/JS publik appointment, aturan pajak/BPJS, laporan PDF field service, template email/SLA helpdesk, `seeder.py` & data wilayah address, merge wizard & place provider dedupe, `ai_provider.py`, forecast, layar hitung stok barcode, view `knowledge`/`insights`/spreadsheet Owl, wizard sign & portal, portal langganan, webhook marketing, seluruh folder `tests/`.
- **Skor** heuristik; daftar nama field wajib per model dan skor rinci per modul ada pada berkas kerja subagen (sementara, di luar repo), dan seluruh nilai yang dikutip di sini sudah diambil dari sana. Beberapa temuan subagen diverifikasi ulang langsung oleh penyusun (ZF-001, 002, 005-sebagian, 007, 036, ketiadaan `ui_tier`/preset); sisanya bergantung pada pembacaan subagen dan diberi status sesuai.
- Fondasi `clickerp_smartfill` dan Fase 5 `pi_creative` (worktree lain) tidak dinilai.

