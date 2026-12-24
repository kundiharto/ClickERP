# Product Intelligence — Master Blueprint

> Dokumen 2 dari 8. Status: **RANCANGAN untuk persetujuan. Belum ada implementasi.**
> Rujukan: kondisi aktual di `PRODUCT_INTELLIGENCE_CURRENT_STATE_AUDIT.md` (selanjutnya "Audit"). Semua nama modul/model di bawah adalah **rekomendasi**; konvensi penamaan mengikuti repositori (`clickerp_<area>`, model `pi.*`).

## 1. Visi
Satu ekosistem tempat **permintaan pelanggan menjadi pengetahuan produk, pengetahuan produk menjadi penawaran yang sah, dan penawaran yang sah menjadi komunikasi digital yang terukur** — tanpa ada jalur yang dapat menawarkan informasi komersial yang sudah tidak valid.

```
Inquiry → Requirement → Product Matching → Product Discovery → Supplier Verification
   → Technical Verification → Commercial Evaluation → Product Approval → Product Master
   → Marketing Communication → Content Production → Publishing → Digital Presence Monitoring → Performance Analysis
                                   ▲                                                  │
                                   └──── Commercial Validity Engine (pengawas seluruh rantai) ◄──┘
```

## 2. Prinsip desain (mengikat seluruh dokumen)
| # | Prinsip | Akibat desain |
|---|---|---|
| P1 | **NO VALID COMMERCIAL DATA, NO OFFER** | Penegakan di lapisan model/layanan (ORM), bukan UI; berlaku juga untuk administrator, impor, API, AI, dan otomasi |
| P2 | **Product Master = satu sumber kebenaran identitas & spesifikasi** | Perluas `product.template`; tidak ada katalog paralel |
| P3 | **Status Master ≠ status kelayakan komersial** | Dua dimensi terpisah (lifecycle vs eligibility) |
| P4 | **Setiap data punya satu pemilik** | Product 360° adalah tampilan agregat, bukan salinan |
| P5 | **Jangan menimpa informasi komersial** | Versi tak dapat diubah (immutable) setelah disetujui; revisi = versi baru |
| P6 | **Pelanggan yang sudah diberi penawaran tidak berubah diam-diam** | Snapshot penawaran dibekukan; perubahan pemasok hanya menandai dampak |
| P7 | **Pakai ulang mesin yang ada** | `project.task`, `clickerp_approvals`, `clickerp_documents`, AI, Insight, Panduan |
| P8 | **AI membantu, manusia memutuskan** | AI tidak punya aksi persetujuan/validitas; semua usulan lewat persetujuan berlog |
| P9 | **Sistem harus cerdas, mudah, informatif** | Setiap layar punya: status jelas, "Langkah berikutnya", rekomendasi, alasan, tombol yang disorot (standar `STANDAR_PANDUAN_PENGGUNA.md`) |
| P10 | **Tidak ada dependensi sirkular** | Arah dependensi satu arah (§6) |
| P11 | **Audit dapat dipertanggungjawabkan** | Setiap keputusan mencatat siapa, kapan, versi apa, dan kondisi yang dilihat |
| P12 | **Tidak mengasumsikan yang belum ada** | Roadmap hanya bergantung pada modul yang ada (Audit §3) |

## 3. Ruang lingkup
**Masuk:** Inquiry (pelanggan & internal) & pencocokan; produk **barang, jasa, dan langganan** (DK-20); Product Discovery & sourcing pemasok; verifikasi teknis/komersial; Product Master & Product 360°; **Commercial Validity Engine**, versi penawaran, snapshot penawaran pelanggan, penegakan transaksi; matriks persetujuan; Studio Komunikasi Pemasaran (permintaan kreatif sampai DAM); Konten & Publikasi; Digital Presence Registry; orkestrasi tugas; analitik & AI bantu.
**Tidak masuk (tahap ini):** eCommerce publik penuh; integrasi marketplace (E5); **konektor otomatis** WhatsApp (E4, ditunda; kanal tetap didukung secara manual, DK-19); penagihan/akuntansi di luar kebutuhan biaya; manufaktur produk rakitan; push otomatis ke CMS pihak ketiga — WordPress/Odoo Website/lainnya (Fase 8, DK-10); analitik web real-time (Search Console/Analytics diintegrasikan Fase 7/8, DK-11).

## 4. Peta kapabilitas (dan siapa pemiliknya)
| Domain | Kapabilitas | Pemilik proses | Modul yang direkomendasikan |
|---|---|---|---|
| **Demand** | Inquiry (asal pelanggan/internal), multi-produk, requirement, pencocokan, analitik permintaan | Marketing/Sales/siapa pun (internal) | `clickerp_pi_inquiry` (model sendiri; terhubung ke `crm`) |
| **Sourcing** | Discovery, pemasok/produsen/distributor, penawaran pemasok, perbandingan, biaya mendarat | Purchasing | `clickerp_pi_sourcing` |
| **Product** | Lifecycle, spesifikasi, relasi produk, dokumen, Product 360° | Product Admin/Master Data | `clickerp_pi_core` + `clickerp_pi_dossier` |
| **Commercial Governance** | Validity Engine, Commercial Offer & versi, eligibility, override, snapshot, dampak, dasbor | Management/Finance/Purchasing | `clickerp_pi_core` |
| **Governance Flow** | Verifikasi, matriks persetujuan, SoD, audit keputusan | Semua penyetuju | perluas `clickerp_approvals` + `clickerp_pi_core` |
| **Creative** | Creative request, brief, DAM, brosur/katalog, persetujuan kreatif, versi aset | Markom | `clickerp_pi_creative` (perluas `clickerp_documents`) |
| **Content & Publishing** | Perencanaan, kalender, artikel, SEO, review, jadwal, versi, republish/unpublish | Content/Web Manager | `clickerp_pi_content` |
| **Digital Presence** | Registri website, pemetaan produk-website, publikasi, URL, kesehatan tautan, konten usang | Web Manager | `clickerp_pi_content` (submodul registri) |
| **Orchestration** | Templat tugas berbasis peristiwa, dependensi, eskalasi, notifikasi, outbox peristiwa | Semua | `clickerp_pi_core` (ekstensi `project`, `mail`) |
| **Intelligence** | Metrik, tren, anomali, prakiraan, rekomendasi, bantuan AI | Management | `clickerp_pi_analytics` (+ `clickerp_ai_native`, `clickerp_insights`) |

### 4.1 Studio Komunikasi Pemasaran — cakupan yang diminta pemilik
| Kapabilitas yang diminta | Realisasi | Dokumen rujukan |
|---|---|---|
| Creative Request | `pi.creative.request` (jenis: grafis, foto, video, brosur/katalog, copy, ilustrasi), papan kanban, ketergantungan komersial otomatis | Data §4.15; UI/UX §10 |
| Creative Brief | `pi.creative.brief` terstruktur & berversi (audiens, pesan, klaim terverifikasi, larangan, referensi, saluran) | Data §4.15 |
| Graphic Design | jenis permintaan `graphic`/`illustration`; aset berversi; review A/B | Workflow Tahap H |
| Product Photography | jenis `photo`; syarat mulai: produk `approved`/sampel tersedia; hak guna **opsional** (DK-16) | Workflow Tahap H; DK-16 |
| Video Production | jenis `video`; tugas berdependensi (skrip → produksi → review) | Workflow §4 |
| Brochure & Catalog | `pi.catalog` (komposisi produk + versi penawaran tersemat bila ber-harga; `valid_until` otomatis) | Data §4.15; Spec §8 |
| Digital Asset Management | perluasan `clickerp_documents`: jenis aset, produk banyak, hak guna, status kreatif, pustaka & filter | Data §4.15; Integration §3 |
| Creative Approval | kategori persetujuan "Creative" pada matriks (pembuat ≠ penyetuju; klaim → Technical) | Workflow §3 |
| Asset Versioning | `clickerp.documents.version` (sudah ada) + `pi_creative_state`; aset ber-harga `retired` otomatis saat versi penawaran berakhir | Data §8; Spec §8 |

## 5. Arsitektur logis
```
┌────────────────────────────── Lapisan Pengalaman (Owl/Odoo views + Panduan) ───────────────────────────────┐
│ Inquiry Workspace │ Sourcing Workbench │ Product 360° │ Commercial Monitor │ Creative Board │ Content/Presence │
└───────────────┬───────────────────────────────────────────────────────────────────────────────────────────┘
                │ memakai
┌───────────────▼────────── Lapisan Layanan Domain (satu pintu per kapabilitas) ──────────────────────────────┐
│ CommercialValidityService │ EligibilityService │ OfferVersionService │ MatchingService │ SourcingService      │
│ SnapshotService │ ImpactService │ PublishingService │ TaskOrchestrator │ MetricsService │ DomainEventService  │
└───────────────┬──────────────────────────────┬──────────────────────────────────────┬───────────────────────┘
                │ model & transaksi             │ mesin bersama                          │ AI (hanya membantu)
┌───────────────▼────────────┐     ┌───────────▼───────────────────┐     ┌──────────────▼──────────────────┐
│ product.template (+pi_*)   │     │ clickerp_approvals (matriks)  │     │ clickerp.ai.service + alat baca │
│ product.supplierinfo       │     │ project.task / mail.activity  │     │ Insight @rule, ai_native anomali│
│ crm.lead (+inquiry lines)  │     │ clickerp_documents (aset/ver) │     │ propose_plan (dengan persetujuan)│
│ sale.order(.line) (+hook)  │     │ clickerp_guide (panduan)      │     └─────────────────────────────────┘
│ pi.* (entitas baru)        │     │ clickerp_partner_dedupe       │
└────────────────────────────┘     └───────────────────────────────┘
```
**Aturan emas:** semua kode yang memengaruhi "boleh ditawarkan" memanggil **satu** pintu, `pi.commercial.service` (nama-nama di diagram — CommercialValidityService, EligibilityService, OfferVersionService — adalah fasetnya, satu model abstrak; lihat Spec §6). Modul lain tidak membuat aturan kedaluwarsa sendiri.

## 6. Dekomposisi modul & arah dependensi (rekomendasi)
```
clickerp_pi_core ─────────────► product, sale, purchase, project, clickerp_approvals, clickerp_documents, clickerp_guide, clickerp_ai, clickerp_insights
   ▲        ▲        ▲        ▲
   │        │        │        └── clickerp_pi_analytics   (membaca semua pi_*)
   │        │        └─────────── clickerp_pi_content     (konten, publikasi, registri)  ← juga bergantung pi_creative (aset)
   │        └──────────────────── clickerp_pi_creative    (studio kreatif; memperluas documents)
   ├───────────────────────────── clickerp_pi_sourcing    (pemasok, penawaran pemasok, discovery)
   ├───────────────────────────── clickerp_pi_inquiry     (model sendiri; tautan ke crm.lead; berkomunikasi dengan sourcing lewat peristiwa)
   └───────────────────────────── clickerp_pi_dossier     (spesifikasi, relasi, Product 360°)
```
- **Tidak ada siklus:** `core` tidak mengimpor modul PI lain. `inquiry`↔`sourcing` berkomunikasi lewat **peristiwa domain** (`inquiry.line.unmatched` → permintaan discovery) dan jembatan di `core`/`roles`, bukan impor timbal-balik.
- **Jembatan lintas modul** mengikuti konvensi yang ada (`clickerp_roles`), mis. adopsi mixin persetujuan, sentralisasi lampiran, aturan Insight.
- **Product 360°:** versi ringkas (tab Komersial + antrean revalidasi) lahir di `core` (Fase 1); versi lengkap (semua tab) di `dossier` (Fase 4).
- Modul dipasang bertahap (Roadmap); `core` berdiri sendiri dan bernilai penuh sebelum modul lain ada (Validity Engine melindungi penawaran sejak fase 1).

## 7. Keputusan pakai-ulang vs bangun-baru
| Kebutuhan | Keputusan | Alasan |
|---|---|---|
| Product Master | **Perluas** `product.template` | identitas tunggal; `supplierinfo`, dokumen, penjualan sudah menempel |
| Product Candidate | **Status `candidate`/`under_review` pada `product.template`** (DK-02) | menghindari tabel ganda & pemetaan; terblokir dari transaksi |
| Inquiry | **Model baru `pi.inquiry`** (+baris, requirement, kecocokan), terhubung ke `crm.lead` bila asalnya pelanggan (DK-01) | permintaan produk terstruktur & asal internal tanpa pelanggan; lead tetap pintu masuk Sales |
| Pemasok | **`res.partner` + `pi.supplier.profile`** | identitas & dedup sudah ada; profil menambah peran/risiko/persetujuan |
| Produsen | **Model baru `pi.manufacturer`** | bukan mitra transaksi; sering tak punya kontak |
| Penawaran pemasok | **Model baru** (header+baris) → sinkron ke `product.supplierinfo` | Odoo membutuhkan `supplierinfo` untuk harga beli |
| Harga jual | **`pi.offer.version`** sebagai sumber; menulis ke pricelist | satu sumber kebenaran, mesin harga Odoo tetap dipakai (DK-03) |
| Validitas | **Model baru `pi.validity`** + layanan | tak ada padanan di Odoo |
| Tugas | **`project.task`** + templat peristiwa | dependensi, kanban, aktivitas sudah ada |
| Persetujuan | **Perluas `clickerp_approvals`** (aturan/matriks) | sudah ada gerbang, hook, jejak |
| Aset/dokumen | **Perluas `clickerp_documents`** | versi, kunci, tag, hak akses |
| Pengetahuan | **Pakai `clickerp_knowledge`** sebagai sumber ide | internal; konten publik terpisah |
| Konten & publikasi | **Model baru** | tak ada padanan |
| Peristiwa | **Outbox minimal baru** | tak ada padanan; harus idempoten & dapat diaudit |
| Notifikasi | **`mail` + Insight + panduan** | sudah ada |
| Analitik | **`ai_native` + Insight + Studio** | sudah ada pola |

## 8. Cara sistem menjadi "cerdas" (bukan sekadar pencatat)
Setiap domain wajib punya tiga kemampuan, selain pencatatan:
| Domain | Menganalisis | Merekomendasikan | Mengeksekusi (dengan persetujuan/aturan) |
|---|---|---|---|
| Inquiry | skor kecocokan produk, status kelayakan tiap kecocokan, kelengkapan requirement | produk terbaik/alternatif/aksesori; "minta discovery"; PIC yang cocok | membuat discovery request, draf penawaran dari kecocokan layak (paket tindakan) |
| Sourcing | perbandingan spesifikasi & total biaya mendarat, tren harga, risiko pemasok | pemasok terbaik + alasan; kapan harus meminta kutipan baru | membuat tugas permintaan kutipan, draf versi penawaran |
| Validity | umur data, kedekatan kedaluwarsa, drift kurs, perubahan harga pemasok | prioritas revalidasi (nilai transaksi terdampak) | membuat tugas H-30/14/7/1, menandai penawaran pelanggan terdampak, mengubah status kelayakan |
| Product | kelengkapan dossier, kualitas spesifikasi | field yang harus dilengkapi berikutnya | tugas pelengkapan |
| Creative/Content | produk tanpa materi, konten usang, celah topik | ide konten dari spesifikasi/aplikasi/FAQ; urutan produksi | tugas, jadwal publikasi, republish/unpublish saat penawaran berubah |
| Presence | cakupan publikasi per website, tautan rusak | produk yang belum dipublikasikan di website target | tugas publikasi/pembaruan |
Mekanisme penyampaian: **banner "Langkah Anda"** (aturan panduan per status), **Insight** (lonceng, sudah ada), **kartu rekomendasi** pada Product 360°/Inquiry Workspace, **alat AI** (baca-saja) dan **paket tindakan** (butuh persetujuan). Seluruh rekomendasi harus mencantumkan **alasan dan sumber data** (Blueprint Analitik §11).

## 9. Peran dan izin (usulan; selaras paket peran di `clickerp_roles`)
| Peran | Tanggung jawab | Hak utama |
|---|---|---|
| PI Marketing/Sales | Mencatat inquiry, pencocokan, penawaran | membaca produk; membuat inquiry; memakai produk yang **eligible/conditional** |
| PI Purchasing | Discovery, pemasok, penawaran pemasok, biaya | mengelola sourcing; mengajukan verifikasi/biaya |
| PI Technical Specialist | Verifikasi teknis | menyetujui spesifikasi/teknis |
| PI Finance | Cost approval, margin | menyetujui biaya |
| PI Pricing Approver (Management) | Selling price approval | menyetujui harga jual & margin |
| PI Product Admin | Aktivasi produk, data master, relasi | mengaktifkan/menghentikan produk |
| PI Creative (Markom) | Brief, aset | membuat/menyetujui kreatif |
| PI Content Editor / Web Manager | Konten, review, publikasi | menyetujui publikasi |
| PI Governance Admin | Kebijakan eligibility, matriks, override | mengelola kebijakan; **tidak otomatis boleh override** |
| PI Override Approver | Menyetujui pengecualian | izin khusus; wajib alasan tertulis |
**Pemisahan tugas (SoD)** default: pemohon tidak boleh menyetujui permintaannya sendiri; pemberi persetujuan biaya ≠ pemberi persetujuan harga bila nilai di atas ambang (DK-22).

## 10. Persyaratan non-fungsional
- **Penegakan di server:** pemeriksaan di `create/write/confirm` ORM, berlaku untuk `sudo()` dan superuser; satu-satunya jalur pengecualian adalah rekaman *exception* yang sah.
- **Waktu & zona:** semua perhitungan masa berlaku memakai waktu server (UTC) dikonversi ke **zona waktu perusahaan** (wajib diatur; DK-21).
- **Konkurensi:** evaluasi dan konfirmasi dalam satu transaksi dengan kunci baris pada versi penawaran (`FOR SHARE`), transisi kedaluwarsa memakai `FOR UPDATE`; satu `now` per transaksi.
- **Kinerja:** evaluasi per baris O(1) dengan tabel hasil terhitung per versi + validitas; pemeriksaan massal (impor/ratusan baris) dibatch.
- **Idempotensi:** semua penerima peristiwa idempoten (kunci idempotensi unik).
- **Keamanan data:** harga beli, margin, dan penawaran pemasok = data sensitif (grup khusus; tidak tampil ke Sales biasa); AI melihat sesuai hak pengguna.
- **Aksesibilitas informasi:** setiap layar mengikuti `STANDAR_PANDUAN_PENGGUNA.md`.
- **Pengujian:** tes server per aturan; E2E lintas modul di `clickerp_roles`; uji browser manual terdokumentasi (container tanpa browser).

## 11. Metrik keberhasilan produk
| Metrik | Definisi | Sumber |
|---|---|---|
| Penawaran melanggar kelayakan | jumlah baris penawaran terbit dengan status `blocked` tanpa override sah | `pi.quote.snapshot` + log eligibility (**target 0**) |
| Waktu revalidasi | hari dari "mendekati kedaluwarsa" sampai versi baru aktif | `pi.validity`, `pi.offer.version` |
| Cakupan Product 360° | % produk aktif dengan skor dossier ≥ ambang | `product.template.pi_dossier_score` (cache terhitung) |
| Inquiry → penawaran layak | % inquiry yang menghasilkan penawaran terbit tanpa kelayakan `blocked` | inquiry + snapshot |
| Permintaan tak terpenuhi | produk diminta tetapi tak tersedia, per periode | `pi.inquiry.line` |

## 12. Register keputusan bisnis
> **Status: seluruh 23 keputusan telah dijawab pemilik pada 2026-12-22.** Tiga hal masih membutuhkan **angka/isian** (bukan keputusan arah): matriks persetujuan (DK-07), ambang dampak harga & drift kurs (DK-09, DK-12), dan daftar kategori produk beserta kebijakannya (DK-05). Ketiganya disimpan sebagai **data yang dapat diubah**, bukan kode, dan diisi pada Fase 0.
| ID | Keputusan | **Jawaban pemilik** | Catatan penerapan |
|---|---|---|---|
| DK-01 | Inquiry | **Model Inquiry terpisah** (`pi.inquiry`), bukan perluasan `crm.lead`. **Lead CRM adalah pintu masuk** Sales; dari lead: *Buat Inquiry* (analisis/pencarian produk, boleh banyak per lead) **atau** *Penawaran Cepat* bila produk sudah layak. Inquiry punya **asal**: **Pelanggan** (terhubung ke lead/pelanggan) atau **Internal** (tanpa pelanggan; wajib pemohon, departemen, tujuan) | Data §4.10; Workflow Tahap A; Integration §2 |
| DK-02 | Product Candidate | **Produk berstatus `candidate`/`under_review`** pada `product.template` (otomatis tak dapat dijual/dibeli) | Data §4.1 |
| DK-03 | Sumber harga jual | **Versi penawaran** → menulis pricelist; `list_price` cermin hanya-baca | Data §4.6 |
| DK-04 | Akhir masa berlaku | **Akhir hari inklusif** zona perusahaan; jam eksak tersedia untuk promo jam tertentu | Spec §3 |
| DK-05 | Kebijakan per kategori | Kutipan pemasok kedaluwarsa → **boleh ditawarkan dengan peringatan (Bersyarat)**; harga jual/persetujuan komersial tetap blokir. Daftar kategori & kebijakan lain diisi pada Fase 0 | Spec §5 |
| DK-06 | Override | **Peran khusus + persetujuan**; Administrator tidak otomatis; persyaratan terkunci tak dapat di-override | Spec §12 |
| DK-07 | Matriks persetujuan | **Angka & pejabat ditentukan manajemen nanti.** Sistem dibangun dengan matriks kosong; **penegakan tidak diaktifkan sebelum matriks terisi** (selama itu mode pengamatan) | Workflow §3; Roadmap Fase 0 |
| DK-08 | Penawaran terbit saat produk berakhir | **Dihormati sampai masa berlaku penawaran pelanggan**; blokir keselamatan selalu menang | Spec §9 |
| DK-09 | Dampak perubahan harga pemasok | **Berjenjang menurut besar kenaikan**: kecil → tinjau; di atas ambang atau margin < lantai → wajib amandemen. Ambang % ditentukan nanti | Spec §9 |
| DK-10 | Website | **WordPress, Odoo Website, dan platform lain** (campuran). Awal: pencatatan URL manual + pemeriksa tautan; adaptor per platform di Fase 8; modul `website` Odoo dipasang hanya bila situs Odoo ingin terhubung langsung | Data §4.16; Roadmap Fase 6/8 |
| DK-11 | Data performa web | **Google Search Console dan Google Analytics** (diintegrasikan Fase 7/8; sebelum itu tampil "tidak tersedia") | Roadmap Fase 7 |
| DK-12 | Kurs | **Tabel kurs Odoo, diisi manual oleh Finance**; setiap analisis mencatat kurs+sumber+tanggal; peringatan drift (ambang ditentukan nanti) | Data §4.5 |
| DK-13 | Biaya impor | **Bertahap**: sederhana dulu (harga + kurs + freight + bea + biaya lain, berlabel asumsi); PPN impor & PPh 22 dirinci pada Fase 3 | Roadmap Fase 3 |
| DK-14 | Produk lama | **Aktif + Bersyarat sementara** dengan tenggat validasi; antrean validasi menurut frekuensi pemakaian | Roadmap §5 |
| DK-15 | Multi-perusahaan | **Satu perusahaan, siap multi** (`company_id` sejak awal) | Data §1 |
| DK-16 | Hak guna aset & klaim | **Tidak diwajibkan.** Field hak guna/verifikasi klaim tetap tersedia sebagai opsi; Insight menyarankan bila aset memuat klaim tanpa verifikasi. **Risiko diterima pemilik** (klaim keliru/hak cipta). **Diperjelas 24 Des 2026 oleh DK-30:** berlaku untuk hak guna aset dan klaim pemasaran saja, **tidak** untuk angka dan fakta teknis | UI/UX §10; Roadmap Fase 5; DK-30 |
| DK-17 | Subject to availability | **Boleh, Bersyarat dengan klausa wajib** | Spec §5 (R11) |
| DK-18 | Retensi | **Permanen**; kontak pribadi dapat **dianonimkan** atas permintaan sah tanpa merusak angka/riwayat | Data §11 |
| DK-19 | Kanal inquiry | **Email, input manual, formulir web, dan banyak kanal lain termasuk WhatsApp.** Rancangan **netral-kanal** (registri kanal yang dapat diperluas). Konektor otomatis WhatsApp tetap menunggu modul E4 (ditunda) — sampai itu, pesan WhatsApp dicatat manual/ditempel | Data §4.10; Roadmap Fase 2 |
| DK-20 | Jasa & langganan | **Termasuk sejak awal.** Mesin kelayakan dirancang untuk **barang, jasa, dan langganan** (`offer_kind`); R11 (stok) tak berlaku untuk jasa; langganan memakai harga berulang & plan; perpanjangan/upsell melewati kelayakan | Spec §5; Data §4.6; Roadmap Fase 1 |
| DK-21 | Zona waktu | **WIB — Asia/Jakarta** (konfigurasi diubah setelah blueprint disetujui) | Spec §3 |
| DK-22 | SoD | **Harus berbeda di atas ambang** (biaya vs harga jual); pemohon tak pernah menyetujui sendiri | Workflow §3 |
| DK-23 | Peluncuran | **Bertahap per kategori**: pengamatan → peringatan → blokir | Roadmap §1, §5 |
| DK-24 | Kategori & master katalog instrumen | **Seed lengkap sekali jalan dan idempoten** (`seed_catalog_master`), 2–3 tingkat, berkode dan bersinonim. Hanya Admin Produk yang menambah kategori langsung; yang lain lewat **Usulkan Kategori**. Satu kategori utama, boleh banyak kategori sekunder | [Katalog instrumen](../product-intelligence-capability.md) |
| DK-25 | Konversi satuan teknis | Semua konversi terbuka (SI) **diisi otomatis**, tanpa `eval()`. Yang bergantung kondisi **dikunci dengan alasan**. Tabel kekerasan (ASTM E140, ISO 18265) dikirim **kosong**; pemilik mengimpor dari salinan berlisensi, hasilnya selalu berlabel perkiraan | sda. |
| DK-26 | `%WB` dan `%DB` | **Tetap terkunci.** Pencarian tanpa basis menampilkan semua produk kadar air dengan lencana basis; nilainya tidak disamakan. Kalkulator teoretis ditunda | sda. |
| DK-27 | Verifikasi data teknis (*Smart Four-Eyes*) | Data dari sistem (aturan, AI, impor berkas) cukup **satu pemeriksa**. Data yang diketik manusia tidak boleh diverifikasi pengisinya sendiri, **kecuali Admin Produk atau Direktur/Pemilik** dengan alasan cepat yang tercatat | sda. |
| DK-28 | Industri | **Memakai master industri kontak** (`res.partner.industry`) yang diperluas; produk terhubung Many2many. Pencocokan industri pelanggan dan produk di Inquiry: P3 | sda. |
| DK-29 | Merek (P1) | **Master merek tersendiri**; kolom teks lama diisi otomatis satu arah. Ada nama ternormalisasi, alias, negara, status, migrasi idempoten, **Gabungkan Merek** untuk Admin Produk, dan **Usulkan Merek** untuk staf | Katalog P1 |
| DK-30 | Verifikasi angka teknis vs klaim (P1) | **Memperjelas DK-16.** Angka dan fakta teknis (rentang, akurasi, resolusi, satuan, standar, kondisi probe) **wajib** terverifikasi beserta rujukan dokumen sebelum tampil sebagai fakta resmi di penawaran, tender, atau situs publik. Selama draf tetap bisa dicari internal dengan lencana **"Draft — Cek Datasheet"**. Klaim pemasaran **tetap opsional**: ditandai `unverified_claim`, tidak memblokir, dan tidak otomatis masuk dokumen tender | DK-16; Katalog P1 |
| DK-31 | Log pencarian kosong (P2) | Log mentah **12 bulan**, tanpa identitas pengguna. Telepon, email, NIK, dan NPWP disamarkan; teks panjang dipotong; hanya kanal yang dicatat. Setelah itu diringkas per bulan (disimpan permanen), lalu log mentahnya dihapus. Menjadi **pengecualian** atas DK-18 (retensi permanen) | DK-18; Katalog P2 |
| DK-32 | Data produk di OmniCRM (P3) | **ClickERP satu-satunya pemilik data.** OmniCRM hanya membaca lewat API bertoken terbatas, dengan cache ringan dan sinkron `updated_since`, tanpa AI. Muatan wajib: `verification_status`, `is_eol` beserta pengganti, dan `stock_as_of`. Koreksi dari CS masuk sebagai usulan ke antrean ClickERP | Katalog P3 |
| DK-33 | Katalog di situs publik (P3) | Toko online **ditunda**. Penanda otomatis `web_publishable` (angka teknis terverifikasi, berkategori, berfoto, bukan EOL tanpa pengganti) dan umpan JSON baca-saja, supaya situs yang ada bisa tayang bertahap | DK-10; Katalog P3 |

## 13. Peta dokumen
| Dokumen | Isi |
|---|---|
| 1 Audit | kondisi aktual |
| **2 Master Blueprint (ini)** | visi, prinsip, arsitektur, keputusan |
| 3 Data Architecture | entitas, relasi, kepemilikan, siklus, peristiwa |
| 4 Workflow Blueprint | alur ujung ke ujung, gerbang, cabang |
| 5 Commercial Validity Engine Spec | validitas, kelayakan, penegakan, versi, revalidasi |
| 6 Integration Matrix | keterhubungan modul, kontrak, kesenjangan |
| 7 UI/UX Blueprint | halaman, dasbor, Product 360°, inquiry workspace |
| 8 Implementation Roadmap | fase, dependensi, kriteria penerimaan, risiko |
