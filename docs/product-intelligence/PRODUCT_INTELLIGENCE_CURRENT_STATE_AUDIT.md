# Product Intelligence — Audit Kondisi Aktual ClickERP

> Dokumen 1 dari 8. **Hanya audit; tidak ada kode, migrasi, atau perubahan konfigurasi yang dibuat.**
> Tanggal audit: 2026-12-21. Basis: branch `master`, commit `5949e7e`. Database dev: `clickerp` (Odoo 20.0, 1 perusahaan, mata uang IDR).
> Legenda penanda: **[AKTUAL]** = diperiksa langsung di repositori/database; **[REKOMENDASI]** = usulan arsitektur; **[KEPUTUSAN]** = perlu konfirmasi bisnis (daftar lengkap di Master Blueprint §12).

## 1. Temuan utama (ringkas)
1. **[AKTUAL] Repositori ini adalah ERP berbasis Odoo 20.0 Community**, bukan fondasi kosong: inti Odoo ada sebagai submodul git `./odoo` (tidak diedit), seluruh fitur ClickERP ada di `./addons` (**44 modul `clickerp_*`**, 752 tes otomatis lulus). Prompt meminta tidak mengasumsikan Odoo ada; faktanya ada, sehingga **kosakata, model, dan mesin Odoo menjadi fondasi yang harus dipakai ulang**, bukan sekadar referensi fungsional. Enterprise tidak dipakai (kebijakan proyek).
2. **[AKTUAL] Ekosistem Product Intelligence (PI) belum ada satu baris pun.** Tidak ada modul, model, rancangan kode, atau dokumen PI sebelumnya. Yang ada hanyalah fondasi umum yang relevan (lihat §4).
3. **[AKTUAL] Tidak ada modul yang "sedang dikembangkan"** (tidak ada branch kerja terbuka; semua pekerjaan sudah digabung ke `master`). Yang "baru berupa rencana" tercatat di `docs/KESENJANGAN.md`: E2 Sewa, C3 Referral, C4 Frontdesk, A12 Konsolidasi, E4 WhatsApp (ditunda pemilik), E5 Marketplace. Tidak satu pun bergantung pada PI, dan PI tidak boleh mengasumsikannya selesai.
4. **[AKTUAL] Sudah tersedia mesin bersama yang harus dipakai ulang** (persetujuan, dokumen & versi, tugas/aktivitas, AI berlog, rekomendasi proaktif, panduan pengguna, deduplikasi kontak, alamat, peran). Membangun mesin tugas/persetujuan/dokumen baru untuk PI akan menduplikasi fungsi (§5).
5. **[AKTUAL] Tidak ada *event bus* domain.** Pola yang ada: *hook* sinkron `_clickerp_on_<peristiwa>`, peristiwa pemasaran, dan aturan Insight berbasis polling. Tidak ada log peristiwa yang idempoten dan dapat diaudit. PI membutuhkannya (§6).
6. **[AKTUAL] Tidak ada konsep masa berlaku komersial terpusat.** Yang ada hanya tanggal-tanggal Odoo yang tersebar dan berbeda aturan: `product.supplierinfo.date_start/date_end`, `product.pricelist.item.date_start/date_end` (datetime), `sale.order.validity_date` (date). Tidak ada validitas biaya, dokumen, stok, lead time, atau ketentuan khusus (§7).
7. **[AKTUAL] Penegakan "tidak boleh menawarkan produk" belum ada di mana pun**, dan beberapa jalur menghindari UI sama sekali (§8).
8. **[AKTUAL] Temuan konfigurasi penting:** zona waktu perusahaan **belum diatur** (`res.company.partner_id.tz` kosong). Semua aturan masa berlaku bergantung pada zona waktu perusahaan; ini prasyarat sebelum implementasi (**[KEPUTUSAN] DK-21**).
9. **[AKTUAL] Modul Odoo yang berguna tetapi belum terpasang:** `website`, `website_blog`, `website_sale`, `website_crm`, `purchase_requisition`, `base_automation`, `stock_landed_costs`. Keputusan memasangnya adalah keputusan arsitektur (lihat Integration Matrix §2).
10. **[AKTUAL] Verifikasi antarmuka:** sebagian besar layar Owl ClickERP belum pernah dijalankan di browser; yang sudah dilihat langsung: Pengaturan AI, Paket Tindakan, Kebijakan Agen, Anomali, banner panduan, form pesanan penjualan, daftar tiket. Roadmap PI harus memasukkan uji browser sebagai syarat selesai.

## 2. Lingkungan teknis [AKTUAL]
| Aspek | Fakta |
|---|---|
| Platform | Odoo 20.0 Community (submodul `./odoo`), Python 3.12, PostgreSQL (`pg_trgm` terpasang), Docker Compose (`web`, `db`) |
| ORM/migrasi | ORM Odoo; skema dikelola lewat definisi model + pembaruan modul (`-u`); skrip pasca-pasang bila perlu. Tidak ada Alembic/Django |
| Frontend | Owl 3 (templat memakai `this.`), bundel aset Odoo, tema ClickERP (`clickerp_theme`, `clickerp_brand`) |
| Pengujian | `TransactionCase`/`HttpCase` Odoo; 752 tes seluruh modul; **tidak ada** browser tanpa kepala di container (tour tidak bisa jalan) |
| Multi-perusahaan | Didukung; pola: aturan global di `ir.access.csv` (`company_id in company_ids`) pada setiap model ber-`company_id` |
| Izin | `res.groups` dengan `privilege_id`; paket peran lintas modul di `clickerp_roles`; `ir.access.csv` (c/r/u/d + domain) |
| Bahasa/UI | Seluruh UI, dokumen, dan kode komentar berbahasa Indonesia (aturan proyek) |
| Audit | Chatter (`mail.thread`) + log AI (`clickerp.ai.log`) + pelacakan field; belum ada log keputusan terstruktur lintas modul |
| Zona waktu perusahaan | **Belum diatur** (kosong) |
| Mata uang | IDR (1 perusahaan di database dev) |

## 3. Inventaris modul ClickERP [AKTUAL]
Kolom **Kematangan**: 🟢 = sudah ada tes server menyeluruh; 🟡 = tes server ada tetapi sebagian besar UI belum dicek di browser; ⚪ = tanpa tes otomatis. Saat ini tidak ada modul berstatus "sedang dikembangkan"; semua sudah digabung ke `master`.

### 3.1 Fondasi, identitas, dan mesin bersama
| Modul | Fungsi | Tes | Kematangan | Relevansi PI |
|---|---|---:|---|---|
| `clickerp_brand`, `clickerp_theme` | Merek & tema antarmuka | 0 | ⚪ | Terpakai semua layar |
| `clickerp_guide` | Panduan kontekstual: banner "Langkah Anda", penyorotan tombol/field, layar kosong | 13 | 🟢 (UI dilihat di browser) | **Wajib** untuk semua layar PI (standar `STANDAR_PANDUAN_PENGGUNA.md`) |
| `clickerp_ai` | Asisten AI multi-penyedia (17), alat baca, usulan tindakan, log audit | 40 | 🟢 (pengaturan & dialog dilihat) | AI berlog + alat; **tidak boleh** menyetujui |
| `clickerp_ai_native` | Anomali yang belajar, prakiraan, paket tindakan, kebijakan agen | 36 | 🟢 (UI dilihat) | Analitik & anomali PI |
| `clickerp_insights` | Umpan rekomendasi proaktif (aturan `@rule`, hak pengguna) | 13 | 🟡 | Rekomendasi PI (kedaluwarsa, produk diminta tapi tak ada) |
| `clickerp_studio` | Laporan & otomasi terjadwal dari AI | 30 | 🟡 | Laporan kustom PI; otomasi terjadwal |
| `clickerp_roles` | Paket peran + adopsi mixin lintas modul + uji integrasi | 67 | 🟢 | Tempat jembatan lintas modul & uji E2E |
| `clickerp_approvals` | Permintaan persetujuan (kategori, approver wajib/minimum, gerbang transaksi, mixin) | 13 | 🟡 | **Mesin persetujuan PI** (perlu diperluas jadi matriks) |
| `clickerp_documents` | Folder, versi, kunci, tag, hak akses, sentralisasi lampiran | 26 | 🟡 | **Dasar DAM/dokumen produk**; ada versi dokumen |
| `clickerp_knowledge` | Artikel bersarang, hak akses, versi | 13 | 🟡 | Basis pengetahuan produk (internal) |
| `clickerp_sign` | Tanda tangan (bukan PSrE) | 15 | 🟡 | Persetujuan formal pemasok/penawaran bila perlu |
| `clickerp_spreadsheet` | Spreadsheet di Dokumen | 19 | 🟡 | Analisis perbandingan pemasok (opsional) |
| `clickerp_address`, `clickerp_partner_dedupe` | Master wilayah, alamat terpadu; anti-duplikat kontak + Safe Merge + adapter Places | 27 / 31 | 🟡 | Identitas pemasok/pelanggan; **deduplikasi** pemasok & pelanggan inquiry |
| `clickerp_subscriptions` | Langganan berulang | 18 | 🟡 | Produk berlangganan (lingkup DK-20) |

### 3.2 Operasional komersial dan layanan
| Modul | Fungsi | Tes | Kematangan | Relevansi PI |
|---|---|---:|---|---|
| `clickerp_helpdesk` | Tiket, SLA, tim, rating, AI klasifikasi | 17 | 🟡 | Keluhan produk → umpan balik Product 360 |
| `clickerp_appointment` | Pemesanan janji temu publik | 15 | 🟡 | Jadwal demo produk |
| `clickerp_planning` | Shift & material | 14 | 🟡 | Kapasitas tim kreatif/konten (opsional) |
| `clickerp_field_service` | Tugas lapangan di atas Project | 9 | 🟡 | Instalasi/komisioning/garansi (hilir) |
| `clickerp_marketing_automation` | Kampanye bercabang email/SMS, pemicu, pelaporan | 34 | 🟡 | **Eksekusi kampanye produk**; bukan studio kreatif |
| `clickerp_quality` | Titik kontrol & peringatan mutu | 7 | 🟡 | Mutu pemasok & penerimaan → kinerja pemasok |
| `clickerp_barcode` | Pemindaian operasi stok | 50 | 🟡 | Barcode master produk |

### 3.3 Keuangan, SDM, manufaktur (tidak terhubung langsung ke PI, kecuali yang dicatat)
Akuntansi (`account_reports`, `account_reports_extra`, `account_asset`, `account_budget`, `account_closing`, `account_deferred`, `account_followup`, `account_loan`, `bank_import`, `bank_reconcile`, `payment_batch`, `invoice_ai`, **`l10n_id_tax`** — relevan untuk biaya impor/PPN/PPh 22), SDM (`payroll`, `payroll_id`, `appraisals`), manufaktur (`mrp_mps`, `mrp_panel`, `mrp_planning`, `mrp_shopfloor`, `plm`). Total tes mereka sudah termasuk dalam 752. Hubungan ke PI: hanya `l10n_id_tax` (komponen biaya pajak impor), `invoice_ai` (membaca penawaran/faktur pemasok), dan `plm` (revisi produk rakitan, bila produk PI berupa rakitan sendiri — di luar lingkup awal).

### 3.4 Modul inti Odoo yang terpasang dan relevan [AKTUAL]
`product`, `crm` (+`sale_crm`, `mass_mailing_crm`, `iap_crm`, `survey_crm`), `sale`, `sale_management`, `sale_pdf_quote_builder`, `sale_margin`, `purchase`, `purchase_stock`, `sale_purchase`, `stock`, `project` (+`project_purchase`, `project_stock`), `mail` (aktivitas, chatter, templat), `utm`, `link_tracker`, `mass_mailing`, `sms`, `social_media`, `survey`, `rating`, `calendar`, `loyalty`, `l10n_id`, `l10n_id_efaktur_coretax`, `hr`, `hr_skills`, `portal`, `spreadsheet`.
**Belum terpasang:** `website`, `website_blog`, `website_sale`, `website_crm`, `purchase_requisition`, `base_automation`, `stock_landed_costs`, `product_email_template`.

## 4. Fondasi umum yang relevan untuk PI [AKTUAL]
### 4.1 Model Odoo yang sudah memuat sebagian konsep PI
| Konsep PI | Model inti saat ini | Yang sudah ada | Kekurangan terhadap kebutuhan |
|---|---|---|---|
| Product Master | `product.template` / `product.product` | identitas, kategori, `default_code`, `barcode`, `seller_ids`, `sale_ok`/`purchase_ok`, dokumen (`product.document`), media | Tidak ada siklus hidup Candidate→Archived, produsen/brand/model/part number terstruktur, spesifikasi teknis terstruktur, relasi aksesori/suku cadang/alternatif, status kelayakan komersial |
| Pemasok–produk & harga beli | `product.supplierinfo` | pemasok, harga, mata uang, `min_qty`, `delay` (lead time), **`date_start`/`date_end`** (dipakai `_select_seller`) | Tidak ada header penawaran pemasok, lampiran, biaya mendarat, garansi, syarat bayar, verifikasi, riwayat versi, kinerja |
| Harga jual | `product.pricelist.item` (**datetime**), `product.template.list_price` | aturan harga berjadwal | Tidak ada persetujuan, versi, margin terkontrol, penegakan di transaksi |
| Penawaran pelanggan | `sale.order` (+`validity_date` **date**), `sale.order.line`, templat (`sale.order.template*`) | status draf/terkirim/pesanan; `sale_margin`; PDF penawaran | Tidak ada snapshot yang dibekukan; tidak ada pemeriksaan kelayakan; opsi produk kini berupa baris biasa (tidak ada `sale.order.option` di Odoo 20) |
| Peluang/permintaan | `crm.lead` (+`order_ids`, utm, aktivitas, alasan kalah) | kontak, pipeline, tim, sumber/medium/kampanye | Satu lead = satu kebutuhan umum; **tidak ada baris produk dengan spesifikasi/pencocokan** |
| Tugas | `project.task` (tahap, penugas, tenggat, prioritas, **`depend_on_ids`/`dependent_ids`**, subtugas, milestone), `mail.activity` | ketergantungan antartugas, notifikasi, kanban | Tidak ada templat tugas per peristiwa bisnis; tidak ada eskalasi bawaan |
| Dokumen produk | `product.document`, `ir.attachment`, `clickerp.documents.document` (+`version`) | folder, versi, kunci, tag, hak akses, sentralisasi lampiran | Belum ada jenis aset, hak guna, status persetujuan kreatif, relasi banyak-produk |
| Pengetahuan | `clickerp.knowledge.article` (+versi) | artikel internal bersarang | Bukan konten publik berjadwal/SEO |
| Kampanye | `marketing.campaign`, `mass_mailing`, `utm.*`, `link.tracker` | eksekusi email/SMS, pelacakan klik | Bukan alur produksi materi |
| Kontak pemasok/pelanggan | `res.partner` + `clickerp_partner_dedupe` + `clickerp_address` | identitas unik, alias, alamat terstruktur | Tidak ada peran pemasok/distributor/produsen terstruktur, penilaian risiko |

### 4.2 Konvensi integrasi yang sudah berlaku [AKTUAL] (`docs/KONVENSI_INTEGRASI.md`, `docs/STANDAR_PANDUAN_PENGGUNA.md`)
- Jembatan lintas modul tinggal di `clickerp_roles`; modul inti tidak saling mengimpor.
- Mixin & hook: `clickerp.approval.mixin` (`_approval_check`, hook `_clickerp_on_approval`), `clickerp.sign.mixin`, `_clickerp_on_signed`.
- Satu pintu: `clickerp.ai.service` (log, kuota, penyamaran data pribadi), `res.partner._clickerp_find_or_create`, `mail.template.clickerp_send`, sentralisasi lampiran (`clickerp.documents.central`), gerbang persetujuan opt-in (`clickerp.approval.gate`).
- Insight: `@rule(code, requires=[model...])`; aksi AI hanya dari `METHOD_WHITELIST` dan selalu butuh persetujuan; **menyetujui/menolak persetujuan tidak ada di daftar putih**.
- Panduan pengguna wajib per modul (ditegakkan tes).
- Tes integrasi lintas modul dan E2E di `clickerp_roles` (67 tes).

### 4.3 Mesin bersama yang sudah ada dan kemampuannya
| Mesin | Modul | Kemampuan saat ini | Kesenjangan untuk PI |
|---|---|---|---|
| Persetujuan | `clickerp_approvals` | kategori, approver (wajib/opsional), minimum persetujuan, lampiran, tautan ke rekaman (`res_model/res_id`), hook hasil, **gerbang** per model dengan batas nominal, jejak di chatter | Matriks multi-dimensi (nilai × margin × kategori × risiko × peran), pemisahan tugas (SoD), eskalasi/SLA, delegasi |
| Dokumen & versi | `clickerp_documents` | folder bersarang, versi, kunci, tag, favorit, permintaan dokumen, hak per pengguna/tautan, aturan sentralisasi per model | Metadata aset (jenis, hak guna, produk terkait banyak), status persetujuan kreatif, penghubung ke versi komersial |
| Tugas | `project.task` + `mail.activity` | tahap, penugas, tenggat, prioritas, dependensi, subtugas, aktivitas terjadwal | Templat tugas berbasis peristiwa, eskalasi, pelacakan SLA lintas departemen, notifikasi terkonsolidasi |
| Notifikasi | `mail` (pesan, aktivitas, email), Insight (lonceng), bus | pengikut, aktivitas, email bermerek | Pengingat bertingkat H-30/14/7/1, kebijakan penerima per peran |
| Rekomendasi | `clickerp_insights` + `clickerp_ai_native` | aturan proaktif, anomali, prakiraan | Aturan khusus PI |
| Audit | chatter + `clickerp.ai.log` + `tracking=True` | jejak per rekaman | Log keputusan terstruktur (siapa/kapan/apa yang dilihat saat memutuskan) lintas modul |
| Dedup | `clickerp_partner_dedupe` | normalizer nama/telepon/email/NPWP, pg_trgm, Duplicate Radar | Belum untuk produk/pemasok-produk (normalizer dapat dipakai ulang) |

## 5. Tumpang tindih dan risiko duplikasi [AKTUAL → REKOMENDASI]
| # | Potensi duplikasi | Fakta | Rekomendasi |
|---|---|---|---|
| T1 | Mesin tugas baru untuk Inquiry/Purchasing/Markom/Publishing | `project.task` + `mail.activity` sudah ada dengan dependensi | **Pakai `project.task`** (satu proyek per departemen); tambahkan templat tugas berbasis peristiwa |
| T2 | Mesin persetujuan baru | `clickerp_approvals` sudah ada | **Perluas** menjadi aturan/matriks; jangan buat baru |
| T3 | Penyimpanan aset kreatif baru | `clickerp_documents` punya versi/kunci/tag | **Perluas** model dokumen (jenis aset, hak guna, produk terkait) |
| T4 | "Inquiry" terpisah dari CRM | `crm.lead` sudah punya pipeline, utm, aktivitas, penawaran | **Keputusan pemilik (DK-01): Inquiry model terpisah** (`pi.inquiry`), karena perlu asal Internal tanpa pelanggan dan multi-produk terstruktur; **lead CRM tetap pintu masuk Sales** (tautan lead→inquiry, Penawaran Cepat). Pipeline/aktivitas/UTM dipakai ulang dari CRM, tidak digandakan |
| T5 | Katalog produk kedua | `product.template` sudah Product Master | **Perluas** `product.template` (DK-02), jangan buat tabel produk paralel |
| T6 | Harga beli kedua | `product.supplierinfo` | **Header penawaran pemasok** menyinkronkan ke `supplierinfo`; pemilik masa berlaku = validity engine |
| T7 | Tanggal berlaku tersebar | `supplierinfo`, `pricelist.item`, `validity_date` | Satu **Validity Engine**; tanggal Odoo menjadi turunan yang disinkronkan |
| T8 | Kampanye vs Studio kreatif | `marketing_automation` mengeksekusi pengiriman | Studio kreatif = produksi materi; kampanye mengonsumsi aset yang disetujui |
| T9 | Basis pengetahuan vs konten publik | `knowledge` internal | Pisahkan: pengetahuan internal (sumber ide) vs konten publikasi |
| T10 | Normalisasi/dedup nama | `partner_dedupe.normalizer` | Gunakan ulang untuk pemasok/produk/inquiry |

## 6. Peristiwa, alur kerja, dan integrasi event [AKTUAL]
- **Tidak ada event bus domain atau outbox.** Reaksi lintas modul dilakukan dengan hook sinkron (`_clickerp_on_approval`, `_clickerp_on_signed`) dan `_trigger_event` milik kampanye (jenis peristiwa tetap).
- Otomasi terjadwal: cron Odoo, `clickerp.studio.automation` (jadwal per jam/hari, berjalan dengan hak pembuatnya), kebijakan agen.
- Konsekuensi: peristiwa seperti "penawaran pemasok mendekati kedaluwarsa" tidak punya jalur standar yang idempoten, dapat diulang, dan dapat diaudit. **[REKOMENDASI]** tambahkan lapisan peristiwa domain minimal (Data Architecture §9).

## 7. Audit tanggal/masa berlaku yang ada [AKTUAL]
| Tempat | Tipe | Semantik akhir | Catatan |
|---|---|---|---|
| `product.supplierinfo.date_start/date_end` | `date` | dibandingkan `seller.date_end < date` → akhir **inklusif** | dipakai `_select_seller`; tidak ada status/penanggung jawab |
| `product.pricelist.item.date_start/date_end` | `datetime` | presisi detik (zona UTC) | berbeda tipe dari `supplierinfo` |
| `sale.order.validity_date` | `date` | tanggal | tidak terkait masa berlaku harga/produk |
| `clickerp_sign` kedaluwarsa, `clickerp_subscriptions` tanggal | `date` | beragam | di luar PI |
Tiga tipe berbeda untuk konsep serupa = sumber bug zona waktu. **[REKOMENDASI]** satu definisi (Commercial Validity Engine Spec §3).

## 8. Jalur yang melewati (atau akan melewati) penegakan kelayakan [AKTUAL]
Karena belum ada penegakan sama sekali, daftar ini adalah **jalur yang harus ditutup**. Semuanya akhirnya bermuara pada `create/write` `sale.order.line` dan `action_confirm`/`action_quotation_send` `sale.order`, kecuali yang ditandai ⚠:
| Jalur | Fakta | Risiko |
|---|---|---|
| Formulir penawaran & pemilihan produk | `sale.order.line` | UI hanya menyembunyikan, tidak menolak |
| **Impor** CSV/Excel | `base_import` memanggil `create` | Melewati UI; ORM tetap dilalui |
| **API** JSON-RPC/ORM, `sudo()`, administrator | ORM | Tidak ada pemeriksaan sama sekali; `sudo` tidak menghentikan logika bila ada di `create/write` |
| **Asisten AI & agen** (`propose_create/update/plan`, kebijakan agen) | memakai ORM dengan hak pengguna | Dapat membuat baris pesanan; agen "konfirmasi penawaran kecil" memanggil `action_confirm` |
| **Studio automation**, `marketing.activity` "Perbarui Rekaman" | memakai ORM | Dapat menulis harga/produk |
| **Templat penawaran** (`sale.order.template.line`) dan **perpanjangan langganan** (`copy()`) | menyalin baris | Menyalin produk yang sudah kedaluwarsa |
| **Opsi produk di portal** | kini baris biasa (`sale.order.line`) | Pelanggan dapat menambah produk yang tidak layak |
| ⚠ **Faktur manual** (`account.move` pelanggan dengan produk tanpa pesanan) | tidak melalui `sale.order` | Transaksi manual menawarkan harga lama |
| ⚠ **Kampanye pemasaran** dan **PDF/Brosur** | berisi harga/klaim | Materi memuat harga kedaluwarsa (bukan transaksi, tetapi komunikasi) |
| ⚠ **Pricelist langsung** | `product.pricelist.item` | Harga berlaku tanpa persetujuan |
| ⚠ **Pembelian** (`purchase.order.line`) | memakai `supplierinfo` | Menggunakan kutipan pemasok kedaluwarsa (kebijakan peringatan) |
| Race condition | konfirmasi bersamaan dengan kedaluwarsa | Tidak ada penguncian |

## 9. Kesenjangan integrasi dengan kemampuan PI [AKTUAL]
| Kebutuhan PI | Ada? | Catatan |
|---|---|---|
| Baris produk pada inquiry + spesifikasi + pencocokan | ❌ | `crm.lead` tanpa baris |
| Pencarian pencocokan produk (fuzzy/alias/spek) | ◐ | `pg_trgm` ada; normalizer partner ada; belum untuk produk |
| Siklus hidup produk + status kelayakan komersial | ❌ | |
| Spesifikasi teknis terstruktur per kategori | ❌ | atribut produk Odoo hanya untuk varian |
| Relasi produk (aksesori, alternatif, suku cadang, konsumabel) | ❌ | produk opsional/aksesori Odoo hanya untuk penawaran |
| Pemasok vs produsen vs distributor | ❌ | hanya `res.partner` + `supplier_rank` |
| Penawaran pemasok (header+versi+lampiran+validitas) | ◐ | hanya `supplierinfo` per baris |
| Biaya mendarat/impor/kurs | ◐ | `stock_landed_costs` tidak terpasang; pajak impor ada di `l10n_id_tax` (bukan biaya produk) |
| Versi Commercial Offer + persetujuan + penegakan | ❌ | |
| Snapshot penawaran pelanggan | ❌ | PDF dapat dibuat ulang; tidak dibekukan |
| Matriks persetujuan | ◐ | gerbang nominal sederhana |
| Event/outbox | ❌ | |
| Studio kreatif (request/brief/DAM) | ◐ | `documents` ada sebagian |
| Konten + kalender + publikasi | ❌ | |
| Registri website, pemetaan, URL, pemantauan tautan | ❌ | `website` tidak terpasang |
| Analitik inquiry/penawaran | ◐ | `ai_native` punya pola; belum metrik PI |

## 10. Ketergantungan yang belum diimplementasikan atau berisiko
1. **Zona waktu perusahaan kosong** — blokir untuk Validity Engine (DK-21).
2. **Sumber kurs mata uang** tidak ada (hanya tabel kurs manual Odoo `res.currency.rate`; tidak ada pembaruan otomatis) — DK-12.
3. **Tidak ada koneksi ke website perusahaan mana pun**; daftar website dan CMS target tidak diketahui (DK-10).
4. **Data produk lama** belum diaudit isinya (jumlah produk aktif di produksi tidak diketahui; database dev berisi data demo) — kebijakan *grandfathering* diperlukan (DK-14).
5. `clickerp_roles` bergantung pada hampir semua modul; modul PI baru harus menambah jembatan di sana **atau** modul `clickerp_pi_*` sendiri yang menjadi jembatan, agar tidak membuat sirkular.
6. Hak akses: belum ada grup PI; peran baru harus masuk paket peran (dokumen izin).

## 11. Modul lama yang perlu diperbarui agar terintegrasi
| Modul | Perubahan yang diperlukan (rekomendasi) |
|---|---|
| `clickerp_approvals` | Tambahkan aturan/matriks, SoD, eskalasi, kategori PI |
| `clickerp_documents` | Metadata aset kreatif, relasi banyak-produk, status persetujuan kreatif |
| `clickerp_insights` | Aturan PI (dibuat di modul PI, memakai ekstensi aturan yang ada) |
| `clickerp_ai` | Alat PI (baca-saja), larangan eksplisit atas aksi validitas/persetujuan (daftar tolak) |
| `clickerp_ai_native` | Kebijakan agen **tidak boleh** memiliki skenario yang memanggil aksi penawaran PI; tambahkan daftar tolak |
| `clickerp_subscriptions` | Produk berlangganan dan validitas penawaran (DK-20) |
| `clickerp_partner_dedupe` | Peran pemasok/produsen; normalizer produk |
| `clickerp_helpdesk` | Tautan tiket ↔ produk untuk umpan balik masalah produk |
| `clickerp_quality` | Hasil mutu → kinerja pemasok |
| `clickerp_roles` | Grup & paket peran PI, tes E2E PI |
| `clickerp_marketing_automation` | Kampanye hanya boleh memakai aset/penawaran berstatus layak |

## 12. Hal yang SENGAJA tidak diasumsikan
- Tidak diasumsikan ada website perusahaan yang berbasis Odoo, WordPress, atau lainnya.
- Tidak diasumsikan WhatsApp tersedia sebagai kanal inquiry (ditunda pemilik).
- Tidak diasumsikan modul E2/C3/C4/A12/E5 selesai.
- Tidak diasumsikan data produk produksi bersih atau lengkap.
- Tidak diasumsikan sumber data performa web (analitik/Search Console) dapat diakses.
