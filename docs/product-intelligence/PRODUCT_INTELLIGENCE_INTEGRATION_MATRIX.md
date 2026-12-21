# Product Intelligence — Integration Matrix

> Dokumen 6 dari 8. Status: **RANCANGAN**. Memetakan setiap modul ClickERP/Odoo yang **ada** (diaudit, lihat Audit §3) dan yang **direncanakan** terhadap ekosistem PI: peran, data yang dimiliki/dikonsumsi, layanan/API yang dipakai, peristiwa, dan **kesenjangan** beserta tindakannya.
> **Legenda status:** ✅ ada & teruji server · 🟡 ada, UI belum diverifikasi browser · ➕ perlu diperluas · 🆕 perlu dibuat · ⛔ tidak terhubung · 📅 direncanakan (belum ada, **tidak diasumsikan selesai**).
> **Legenda hubungan:** **P** = produsen data/peristiwa; **K** = konsumen; **E** = titik penegakan (harus memanggil `pi.commercial.service`); **R** = rujukan baca-saja.

## 1. Modul PI yang diusulkan (semuanya 🆕) dan ketergantungannya
| Modul PI | Bergantung pada (sudah ada) | Dimiliki | Dikonsumsi oleh |
|---|---|---|---|
| `clickerp_pi_core` | `product`, `sale`, `purchase`, `project`, `mail`, `clickerp_approvals`, `clickerp_documents`, `clickerp_guide`, `clickerp_ai`, `clickerp_insights`, `clickerp_brand` | lifecycle produk, produsen, validitas, penawaran+versi, eligibility, pengecualian, snapshot, dampak, keputusan, event outbox, templat tugas, verifikasi | semua modul PI, `clickerp_roles` (jembatan) |
| `clickerp_pi_sourcing` | `pi_core`, `purchase`, `clickerp_partner_dedupe`, `clickerp_address`, `clickerp_documents` | profil pemasok, kutipan pemasok, analisis biaya, discovery | `pi_inquiry` (via peristiwa), `pi_core` (via peristiwa) |
| `clickerp_pi_inquiry` | `pi_core`, `crm`, `sale_crm`, `utm`, `hr` (departemen pemohon internal), `clickerp_partner_dedupe` | `pi.inquiry`, kanal, baris, requirement, kecocokan | analitik |
| `clickerp_pi_dossier` | `pi_core`, `clickerp_documents`, `clickerp_knowledge` | spesifikasi, relasi, FAQ/aplikasi, skor dossier, Product 360° (layanan agregasi) | creative, content, analytics |
| `clickerp_pi_creative` | `pi_core`, `clickerp_documents`, `clickerp_planning` (opsional) | request/brief/aset/katalog | content |
| `clickerp_pi_content` | `pi_core`, `pi_creative`, `clickerp_knowledge`, `utm`, `link_tracker` | konten, versi, website, pemetaan, publikasi, pemeriksa tautan | analytics |
| `clickerp_pi_analytics` | semua `pi_*`, `clickerp_ai_native`, `clickerp_studio`, `clickerp_insights` | definisi metrik, tampilan laporan, alat AI | — |
**Aturan arah:** panah ketergantungan selalu menuju `pi_core`; tidak ada modul PI yang diimpor oleh `pi_core`. Interaksi sebaliknya memakai peristiwa. Jembatan lintas modul tinggal di `clickerp_roles` **atau** di modul PI yang paling hilir (mengikuti konvensi KONVENSI_INTEGRASI).

## 2. Modul inti Odoo (terpasang) ↔ PI
| Modul | Peran dalam PI | Hub. | Data dimiliki/dikonsumsi | Layanan/API dipakai | Peristiwa | **Gap & tindakan** |
|---|---|---|---|---|---|---|
| `product` | **Product Master** | P,K,E | memiliki `product.template/product`, `pricelist`, `supplierinfo`, `product.document`; PI memperluas | ORM `_inherit`; pricelist item ditulis layanan | `pi.product.state.changed` | ➕ tambah lifecycle, blokir, produsen; ➕ cegah `sale_ok` pada kandidat; ➕ item pricelist bersumber PI dilindungi |
| `sale` | Penawaran pelanggan | **E**,K | `sale.order(.line)` | `check_offer_eligibility`, `issue_snapshot` di `create/write/_action_confirm/send` | `pi.quote.snapshot.issued` | 🆕 kait penegakan; ⚠ opsi produk portal & templat melewati `sale.order.line` (tertutup oleh kait yang sama) |
| `sale_management` | Templat penawaran | E | `sale.order.template.line` | sama (lewat `sale.order.line.create`) | — | tes bypass untuk penerapan templat |
| `sale_margin` | Margin baris | K | `margin` | dibaca untuk R14 | — | ✅ cukup; margin resmi tetap dari versi penawaran |
| `sale_pdf_quote_builder` | PDF penawaran | K | templat PDF | PDF dibuat **dari snapshot** | — | ➕ sumber data PDF dialihkan ke snapshot |
| `crm` + `sale_crm` | **Pintu masuk Sales** (lead) | K | `crm.lead` tetap milik CRM; PI menambah tautan `pi.inquiry.lead_id`, tombol *Buat Inquiry*/*Penawaran Cepat*, kartu inquiry pada form lead | `check_offer_eligibility(context=crm)` untuk badge | `pi.inquiry.line.matched/unmatched` | ➕ perluasan **minimal** form `crm.lead` (DK-01: Inquiry model terpisah); pipeline/aktivitas/UTM dipakai ulang |
| `purchase` (+`purchase_stock`) | Sourcing | P,K | `purchase.order(.line)`, memakai `supplierinfo` | PI menulis `supplierinfo`; PO membaca | `pi.supplier.quotation.*` | ➕ peringatan PO memakai kutipan kedaluwarsa; 🆕 sinkron `supplierinfo` |
| `project` | **Mesin tugas** | K,P | `project.task` (dependensi, tahap, penugas) | `TaskOrchestrator` membuat tugas dari templat | — | ➕ field asal (`pi_origin_*`), jenis tugas; 🆕 proyek per departemen |
| `mail` | Notifikasi, chatter, aktivitas, email | K | pesan/aktivitas/templat | `mail.template.clickerp_send`, `activity_schedule` | — | ✅ pakai; 🆕 templat PI bermerek |
| `stock` / `clickerp_barcode` | Ketersediaan | R | `qty_available`, `virtual_available`; barcode produk | `evaluate_availability` membaca stok | — | ✅; barcode master dikelola di PI (satu kolom `barcode`) |
| `account` | Biaya/margin/faktur | R,**E** | faktur, pajak, mata uang, `res.currency.rate` | kurs dari tabel Odoo; faktur manual dijaga | — | 🆕 kebijakan faktur manual (DK); ➕ sumber kurs (DK-12) |
| `l10n_id` / `clickerp_l10n_id_tax` | Komponen biaya (PPN impor, PPh 22) | R | konfigurasi pajak | dibaca analisis biaya | — | ➕ jembatan opsional; DK-13 |
| `utm`, `link_tracker`, `mass_mailing`, `sms` | Atribusi & distribusi | K | UTM, tautan terlacak | UTM pada publikasi; `link.tracker` untuk URL ber-pelacakan | — | ✅ pakai; DK-11 untuk data performa |
| `social_media` | Akun sosial perusahaan | R | tautan sosial | registri kehadiran (informasi) | — | ✅ |
| `survey`, `rating`, `portal` | Umpan balik pelanggan | R | rating tiket | masukan Product 360° (opsional) | — | ⛔ fase lanjut |
| `website`, `website_blog`, `website_sale`, `website_crm` | Digital Presence **(belum terpasang)** | — | — | — | — | **[KEPUTUSAN DK-10]** pasang hanya bila situs perusahaan memang di Odoo; kalau tidak, registri tetap bekerja tanpa modul ini |
| `purchase_requisition` | RFQ multi-pemasok | — | — | — | — | 📅 evaluasi: bila dipasang, hubungkan ke perbandingan kutipan; **tidak diasumsikan** |
| `base_automation` | Aturan otomatis | — | — | — | — | ⛔ tidak dipakai; digantikan templat tugas & peristiwa (hindari dua mesin otomasi) |
| `stock_landed_costs` | Biaya mendarat inventori | — | — | — | — | ⛔ tidak dipakai untuk biaya **penawaran** (PI punya analisis biaya sendiri); tidak bentrok |

## 3. Modul ClickERP (terpasang) ↔ PI
| Modul | Status | Peran dalam PI | Hub. | Data/Layanan | Peristiwa | **Gap & tindakan** |
|---|---|---|---|---|---|---|
| `clickerp_approvals` | ✅🟡 | **Mesin persetujuan** 8 kategori PI | K,P | `clickerp.approval.request/category/gate`, mixin | hook `_clickerp_on_approval` | ➕ **aturan/matriks** multi-dimensi, SoD, SLA/eskalasi, delegasi |
| `clickerp_documents` | ✅🟡 | **DAM & dokumen produk**, versi, hak akses | K | `clickerp.documents.document/version`, sentralisasi | — | ➕ jenis aset, hak guna, status kreatif, m2m produk, validitas dokumen |
| `clickerp_knowledge` | ✅🟡 | Basis pengetahuan produk (sumber ide konten) | K | artikel + properti | — | ➕ penanda produk pada artikel |
| `clickerp_sign` | ✅🟡 | Persetujuan formal (kontrak pemasok/penawaran) | K | `clickerp.sign.mixin` | `_clickerp_on_signed` | opsional; **bukan** PSrE (catatan jujur) |
| `clickerp_spreadsheet` | ✅🟡 | Perbandingan pemasok (ekspor) | K | spreadsheet berbasis data | — | opsional |
| `clickerp_ai` | ✅ | Bantuan pencarian, ringkasan, perbandingan | K | `clickerp.ai.service`, alat, `propose_plan` | — | ➕ **alat PI baca-saja**; ➕ **daftar tolak** aksi validitas/persetujuan/versi/pengecualian |
| `clickerp_ai_native` | ✅ | Anomali harga/biaya, prakiraan, kebijakan agen | K | `clickerp.anomaly`, `clickerp.forecast`, agen | — | ➕ detektor harga beli/margin PI; ➕ pastikan **tidak ada skenario agen** yang memanggil aksi penawaran PI |
| `clickerp_insights` | ✅🟡 | **Rekomendasi proaktif** PI | K | `@rule` | — | ➕ aturan PI (lihat UI/UX §14) |
| `clickerp_studio` | ✅🟡 | Laporan kustom PI; otomasi terjadwal | K | laporan/otomasi dengan hak pembuat | — | ⚠ otomasi Studio dapat menulis rekaman ⇒ tunduk pada kait penegakan (diuji) |
| `clickerp_guide` | ✅ | **Panduan layar PI** (wajib) | K | aturan panduan | — | 🆕 `data/guide.xml` tiap modul PI; ditegakkan tes standar |
| `clickerp_roles` | ✅ | Paket peran & jembatan lintas modul; tes E2E | P | grup, adopsi mixin | — | ➕ grup/peran PI; ➕ tes E2E & **tes bypass** |
| `clickerp_partner_dedupe` | ✅🟡 | Identitas pemasok/pelanggan inquiry; normalizer | K | `find_candidates`, `evaluate_incoming_partner` | — | ➕ gunakan ulang normalizer untuk produk/pemasok-produk |
| `clickerp_address` | ✅🟡 | Alamat pemasok/pengiriman | K | `AddressInput`, master wilayah | — | ✅ cukup |
| `clickerp_marketing_automation` | ✅🟡 | **Eksekusi kampanye** memakai aset/penawaran yang sah | K | `marketing.campaign` | event pemasaran | ➕ kampanye yang menyebut harga wajib menyematkan versi penawaran & berhenti bila kedaluwarsa |
| `clickerp_helpdesk` | ✅🟡 | Umpan balik masalah produk; pertanyaan teknis → FAQ | K | tiket | `ticket_closed` | ➕ tautan tiket ↔ produk (opsional) |
| `clickerp_quality` | ✅🟡 | Kualitas penerimaan → kinerja pemasok | K | pemeriksaan/peringatan | — | ➕ metrik kinerja pemasok |
| `clickerp_appointment` | ✅🟡 | Jadwal demo produk | K | booking | — | opsional |
| `clickerp_planning` | ✅🟡 | Kapasitas tim kreatif/konten | K | shift/peran | — | opsional |
| `clickerp_field_service` | ✅🟡 | Pemasangan/garansi lapangan (hilir) | R | tugas FSM | — | ⛔ fase lanjut |
| `clickerp_subscriptions` | ✅🟡 | Produk berlangganan | E | `sale.order` plan | — | DK-20: lingkup; kait penegakan memengaruhi perpanjangan (`copy`) |
| `clickerp_payment_batch`, `clickerp_bank_*`, `clickerp_account_*`, `clickerp_invoice_ai` | ✅🟡 | Biaya & pembayaran pemasok; AI baca penawaran pemasok | R/K | | | `invoice_ai` dapat membantu ekstraksi kutipan pemasok (hasil tetap diverifikasi manusia) |
| `clickerp_brand`, `clickerp_theme` | ✅ | Identitas visual | K | | | ✅ |
| `clickerp_payroll*`, `clickerp_appraisals`, `clickerp_mrp_*`, `clickerp_plm`, `clickerp_barcode` | ✅🟡 | — | ⛔ | | | tidak terhubung ke PI (barcode: lihat §2) |

## 4. Modul yang direncanakan (📅 — tidak diasumsikan ada)
| Rencana | Keterkaitan dengan PI | Perlakuan |
|---|---|---|
| E2 Sewa | Produk sewa memerlukan eligibility berbeda (tarif per durasi) | Di luar lingkup awal; ekspos `check_offer_eligibility` dengan konteks `rental` **bila** dibangun |
| C3 Referral, C4 Frontdesk | Tidak terkait | ⛔ |
| A12 Konsolidasi | Katalog multi-perusahaan (DK-15) | Pertimbangkan `company_id` sejak awal |
| E4 WhatsApp (ditunda) | Konektor otomatis kanal inquiry | Inquiry netral-kanal (`pi.inquiry.channel`); WhatsApp sudah dapat dipilih sebagai kanal **manual**; tidak ada ketergantungan |
| E5 Marketplace | Pencantuman produk di marketplace = titik penegakan baru | Wajib memakai `pi.commercial.service` bila dibuat; catat di kontrak modul |

## 5. Perubahan yang diperlukan pada modul yang sudah ada (kontrak rinci)
| Modul | Perubahan | Kontrak/antarmuka | Dampak ke modul lain |
|---|---|---|---|
| `clickerp_approvals` | Tambah **`clickerp.approval.rule`**: kondisi (kategori kerja, rentang nilai/margin, kategori produk, risiko, peran pemohon) → penyetuju & minimum; **SoD** (`requester ≠ approver`; pasangan terlarang); **SLA+eskalasi**; **delegasi** ber-batas waktu | `approval_rules_for(request) → approvers`; hook hasil tetap `_clickerp_on_approval` | Kompatibel mundur: kategori tanpa aturan memakai perilaku lama |
| `clickerp_documents` | Field aset (`pi_*` via modul `pi_creative`, bukan di modul inti) + jenis dokumen produk bervalidasi (model minimal `pi.product.document.type` di `pi_core`; diperkaya di `pi_dossier`) | dokumen wajib memicu `pi.validity(document)` | Tidak ada perubahan perilaku untuk pengguna non-PI |
| `clickerp_ai` | `METHOD_DENYLIST` global + alat PI baca-saja; `propose_*` tetap berlaku | Alat memakai hak pengguna | Tidak membuka kemampuan baru yang mengubah validitas |
| `clickerp_ai_native` | Detektor tambahan; **daftar tolak** skenario agen | `PLAYBOOKS` tidak memuat aksi PI | — |
| `clickerp_insights` | Tidak diubah (aturan baru didaftarkan dari `pi_*`) | `@rule` | — |
| `clickerp_marketing_automation` | Syarat penyematan versi penawaran; jeda otomatis bila `product_offer` habis | membaca `get_offer_version` | Kampanye lama tanpa harga tidak terpengaruh |
| `clickerp_roles` | Grup/paket peran PI; tes E2E & bypass | grup `pi_*` | Menambah depends hanya bila modul PI memang dipasang (hindari mewajibkan) |
| `clickerp_partner_dedupe` | Ekspor normalizer sebagai util bersama; peran pemasok | fungsi murni di `services/normalizer.py` | — |
| `clickerp_helpdesk` | (opsional) field produk pada tiket | | |
| `clickerp_subscriptions` | Evaluasi eligibility pada perpanjangan/upsell | pemanggilan layanan | DK-20 |

## 6. Kontrak penegakan (wajib untuk setiap modul yang dapat menawarkan produk)
| Prinsip kontrak | Isi |
|---|---|
| **Satu pintu** | Modul memanggil `pi.commercial.service.check_offer_eligibility` (atau menggunakan model yang sudah dijaga: `sale.order.line`, `pi.inquiry.line`). Dilarang membuat pemeriksaan kedaluwarsa sendiri |
| **Tidak ada bypass** | Dilarang `cr.execute` yang menulis ke tabel penawaran; dilarang konteks/flag untuk mematikan kait; satu-satunya pengecualian adalah `pi.offer.exception` sah |
| **Konteks eksplisit** | Setiap pemanggilan menyebut konteks (`quotation|confirm|crm|import|api|bulk|portal|manual|rental|marketplace`) untuk audit |
| **Gagal tertutup** | Bila layanan gagal/kebijakan tak terbaca ⇒ **blokir** (kecuali baca-saja) dan Insight kritis |
| **Pesan membantu** | Penolakan menjelaskan alasan, kode R, dan tindakan (mis. "Harga jual berakhir 31 Jan. Klik 'Minta revalidasi'"). Mengikuti `STANDAR_PANDUAN_PENGGUNA.md` |
| **Uji** | Tiap modul baru yang menyentuh produk menambah kasus ke **tes bypass** |
**Daftar tolak AI/agen:** `pi.offer.version.*` (approve/activate/withdraw), `pi.validity.*` (renew/revoke), `pi.offer.exception.*`, `clickerp.approval.request.action_approve/refuse/force_approve`, `pi.eligibility.policy.*`, `product.template.pi_blocked`. AI boleh **membaca**, **menyarankan**, dan **membuat tugas/draf** (draf versi penawaran berstatus `draft`) dengan persetujuan pengguna pada paket tindakan.

## 7. Matriks peristiwa (produsen → konsumen)
| Peristiwa | Produsen | Konsumen (modul) |
|---|---|---|
| `pi.inquiry.line.unmatched` | inquiry | sourcing (discovery), core (tugas), Insight |
| `pi.discovery.resolved` | sourcing | inquiry, core (tugas) |
| `pi.supplier.quotation.expiring/expired` | sourcing (via validitas) | core (validitas, tugas), analytics |
| `pi.cost.changed` | sourcing | core (dampak, stale_basis), analytics |
| `pi.verification.passed/failed` | core | core (lifecycle), sourcing (alternatif) |
| `pi.offer.version.activated/superseded/expired` | core | core (pricelist, dampak), creative (aset ber-harga), content (konten ber-harga), marketing_automation (jeda), analytics |
| `pi.validity.expiring/expired` | core | core (tugas, notifikasi), Insight, dashboard |
| `pi.eligibility.changed` | core | inquiry (status baris), dossier (360°), content |
| `pi.product.state.changed` | core | semua modul PI |
| `pi.quote.impact.flagged` | core | sale (tugas PIC), Insight |
| `pi.asset.approved/retired` | creative | content, catalog |
| `pi.content.published/update_needed/unpublished` | content | presence, analytics, tugas |
| `pi.publication.broken/stale` | content | tugas Web Manager, Insight |

## 8. Pemeriksaan kepemilikan data lintas modul
| Fakta | Satu pemilik | Salinan yang **dilarang** |
|---|---|---|
| Identitas produk | `product.template` (PI core) | salinan nama/merek di konten/aset (gunakan relasi) |
| Spesifikasi | `pi.product.spec` | teks spesifikasi di artikel tanpa rujukan revisi |
| Harga beli & biaya | `pi.supplier.quotation` + `pi.cost.analysis` | harga beli di `list_price`, di aset, di Sales |
| Harga jual | `pi.offer.version` | `list_price` manual, harga di brosur tanpa versi tersemat |
| Validitas | `pi.validity` | tanggal berlaku di tempat lain tanpa sinkron |
| Penawaran pelanggan | `pi.quote.snapshot` | PDF yang dibuat ulang dari data produk terkini |
| URL publikasi | `pi.publication` | URL teks bebas di produk/konten |
| Persetujuan | `clickerp.approval.request` + `pi.decision` | status "disetujui" boolean di objek lain |

## 9. Urutan pemasangan dan pemeriksaan siklus
`product/sale/purchase/crm/project` (ada) → `clickerp_guide`, `clickerp_approvals`, `clickerp_documents` (ada) → **`pi_core`** → `pi_sourcing` → `pi_inquiry` → `pi_dossier` → `pi_creative` → `pi_content` → `pi_analytics`. Tes struktur: grafik `depends` PI **harus berupa DAG** dan `pi_core` tidak boleh bergantung pada modul PI lain (tes otomatis di `clickerp_roles`).

## 10. Kesenjangan integrasi (diprioritaskan)
| # | Kesenjangan | Risiko | Prioritas | Fase |
|---|---|---|---|---|
| G1 | Tidak ada penegakan di `sale.order.line`/konfirmasi/kirim | Penawaran dengan data kedaluwarsa | **Kritis** | 1 |
| G2 | Tidak ada Validity Engine & versi penawaran | Inti ekosistem | **Kritis** | 1 |
| G3 | Zona waktu perusahaan kosong | Kesalahan batas validitas | **Kritis (prasyarat)** | 0 |
| G4 | Tidak ada outbox peristiwa | Reaksi tak idempoten, tak teraudit | Tinggi | 1 |
| G5 | Mesin persetujuan tanpa matriks/SoD/SLA | Persetujuan tak sesuai kewenangan | Tinggi | 1–2 |
| G6 | Tidak ada model permintaan produk terstruktur (multi-produk, asal internal, kanal) | Permintaan tak terstruktur; inisiatif internal tak tercatat | Tinggi | 2 |
| G7 | Tidak ada profil pemasok/produsen/kutipan | Sourcing manual | Tinggi | 3 |
| G8 | Dokumen tanpa metadata aset/validitas | DAM & dokumen wajib | Sedang | 4–5 |
| G9 | Tidak ada konten/publikasi/registri | Presence tak terlacak | Sedang | 6 |
| G10 | Normalizer untuk produk belum ada | Kecocokan kurang akurat | Sedang | 2 |
| G11 | Sumber kurs, data performa web | Metrik terbatas | Sedang | 3,7 |
| G12 | AI belum punya daftar tolak PI | Risiko aksi tak berwenang | Tinggi | 1 |
| G13 | Tes bypass & tes DAG belum ada | Kebocoran tak terdeteksi | Tinggi | 1 |

## 11. Daftar periksa "modul baru masuk ekosistem"
1. Apakah modul menampilkan/memilih/menawarkan produk? ⇒ tambahkan kait penegakan & kasus tes bypass.
2. Apakah modul memiliki tanggal berlaku komersial? ⇒ gunakan `pi.validity`, jangan field sendiri.
3. Apakah modul membuat tugas/persetujuan/dokumen? ⇒ gunakan `project.task`/`clickerp_approvals`/`clickerp_documents`.
4. Apakah modul menerbitkan peristiwa penting? ⇒ daftarkan di katalog peristiwa & outbox.
5. Apakah modul memiliki data yang sudah dimiliki modul lain? ⇒ ganti dengan relasi.
6. Panduan pengguna, aturan Insight, hak akses, aturan perusahaan, ikon unik.
7. Daftar tolak AI diperiksa; tidak ada jalur persetujuan/validitas bagi AI.
