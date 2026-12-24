# Product Intelligence — Blueprint Alur Kerja

> Dokumen 4 dari 8. Status: **RANCANGAN**. Nama entitas mengikuti `PRODUCT_INTELLIGENCE_DATA_ARCHITECTURE.md` (selanjutnya "Data"). Aturan kelayakan rinci ada di `COMMERCIAL_VALIDITY_ENGINE_SPEC.md` (selanjutnya "Spec"). Angka ambang (nilai, margin, hari, SLA) pada dokumen ini adalah **contoh awal** yang harus dikonfirmasi (DK-07).

## 1. Alur ujung ke ujung (14 langkah pemilik → komponen sistem)
```mermaid
flowchart TD
  A0[Lead CRM / inisiatif internal] --> A[1-2 Inquiry dicatat]
  A0 -->|produk sudah layak| Q[Penawaran Cepat]
  A --> B[3 Product Matching]
  B -->|ready| C[Penawaran: pakai EligibilityService]
  B -->|incomplete| D[Tugas lengkapi dossier]
  B -->|expired| E[Revalidasi komersial]
  B -->|unmatched| F[5 Discovery Request ke Purchasing]
  F --> G[6 Identifikasi produk, produsen, distributor, supplier, spek, harga, garansi, lead time]
  G --> H[7 Verifikasi teknis + pemasok + komersial]
  H -->|gagal| G
  H -->|lulus| I[Persetujuan: biaya, harga jual, aktivasi]
  I --> J[8 Product Master: approved → active + Offer Version aktif]
  J --> K[9 Markom: Creative Request]
  K --> L[10 Content production]
  L --> M[11 Publishing Task → website]
  M --> N[12 Publication Record + URL pada Product 360°]
  N --> O[13 Monitoring status, performa, perubahan info]
  O -->|validitas habis / info berubah| P[14 Eligibility→blocked/conditional, revalidasi, konten ditandai update_needed]
  P --> E
  C --> Q[Snapshot penawaran pelanggan]
```
Keterangan pemetaan ke langkah pemilik: 1–2 inquiry; 3–4 matching & evaluasi kelayakan; 5–6 discovery & sourcing; 7 verifikasi; 8 Product Master; 9–10 materi & konten; 11–12 publikasi & URL; 13 monitoring; 14 kedaluwarsa otomatis & reset kelayakan.

## 2. Tahapan rinci
Format: **Pelaku → Masukan → Gerbang → Keluaran → Peristiwa → Tugas → Rekomendasi sistem.**

### Tahap A — Lead & Inquiry (Marketing/Sales/internal)
**Dua pintu masuk (DK-01):**
1. **Pelanggan:** Sales membuat **Lead CRM** lebih dulu — produknya boleh belum ada atau belum valid. Dari lead: **(a)** *Buat Inquiry* (satu lead boleh banyak inquiry) untuk analisis/pencarian produk, atau **(b)** *Penawaran Cepat* bila produk sudah layak (kelayakan tetap diperiksa di tiap baris penawaran). Permintaan yang dicatat Marketing tanpa lead otomatis dibuatkan lead (cek duplikat pelanggan).
2. **Internal (tanpa pelanggan):** siapa pun dengan hak (Sales, Markom, Purchasing, manajemen) membuat Inquiry berasal-**Internal** dengan pemohon, departemen, dan tujuan: *cek harga/ketersediaan terbaru*, *eksplorasi produk baru/riset pasar*, *kebutuhan informasi pemasaran/konten*, *pengadaan untuk kebutuhan internal*. Alur pencocokan, discovery, dan kelayakan sama; **tidak** menghasilkan penawaran pelanggan.
- **Masukan:** kanal (email, formulir web, telepon/manual, WhatsApp — dicatat manual sampai konektor ada, pameran, lainnya; DK-19), kontak (dicek duplikat dengan `clickerp_partner_dedupe`), baris produk/jasa (`pi.inquiry.line`) + requirement, qty/budget/target harga/lokasi/deadline, lampiran (dokumen tersentral).
- **Gerbang G1:** pelanggan: lead + satu baris berteks + qty (atau alasan tak ada qty); internal: pemohon + departemen + tujuan + satu baris.
- **Keluaran:** `pi.inquiry` (asal pelanggan/internal) dengan PIC; status `new`.
- **Rekomendasi:** sistem menyarankan PIC (beban/keahlian/riwayat pelanggan), mendeteksi inquiry mirip yang sedang berjalan (dedup lunak), dan meringkas lampiran (AI baca-saja).

### Tahap B — Requirement analysis & Product matching
- Sistem menormalkan teks (merek/model/part number, alias), menjalankan pencocokan berurutan: kecocokan eksak (part number/SKU/barcode) → alias produsen/produk → fuzzy `pg_trgm` → kecocokan spesifikasi → (opsional) AI. Setiap kecocokan menyimpan **skor + alasan**.
- Untuk tiap kecocokan sistem memanggil `EligibilityService.evaluate(product, context='crm')` (hasil sementara, bukan otoritas) dan memberi **klasifikasi baris**:
| Kelas baris | Syarat | Tindakan sistem |
|---|---|---|
| `ready` | produk `active`, hasil `eligible` (atau `conditional` dengan klausa) | Tawarkan membuat penawaran; tampilkan klausa wajib |
| `incomplete` | produk ada, dossier/ spesifikasi/ dokumen kurang | Buat tugas pelengkapan (Product Admin/Technical); tampilkan apa yang kurang |
| `expired` | produk `active` tetapi penawaran `blocked` karena validitas | Buat tugas revalidasi (Purchasing) dengan urgensi dari nilai inquiry |
| `unmatched` | tidak ada kecocokan di atas ambang | Tawarkan **Discovery Request**; tampilkan produk mirip/alternatif |
| `unfulfillable` | Technical menyatakan tak dapat dipenuhi (atau diblokir) | Alasan wajib; tawarkan alternatif; catat ke analitik permintaan |
- **Aturan penting:** baris tidak otomatis `selesai` karena produk ditemukan; status inquiry berubah menjadi `quoted` hanya ketika **penawaran terbit lolos Eligibility** (atau ada pengecualian sah).
- **Rekomendasi:** "Produk X cocok 92% (alasan: part number sama), siap ditawarkan sampai 31 Jan; aksesori yang biasa dibeli bersamanya: A, B".

### Tahap C — Product Discovery & Sourcing (Purchasing)
1. **Discovery Request** dibuat dari baris `unmatched` (satu permintaan dapat melayani beberapa inquiry serupa — sistem menyarankan penggabungan).
2. Tugas Purchasing (`project.task`, tipe `pi_discovery`) dengan tenggat dari deadline inquiry.
3. Purchasing mencatat **kandidat** (`product.template` berstatus `candidate`) lengkap dengan produsen, distributor/pemasok, spesifikasi, harga, garansi, lead time, MOQ, lampiran; setiap pemasok baru dicek duplikat; pemasok baru memicu **Supplier Verification** (G4).
4. Penawaran pemasok dicatat sebagai `pi.supplier.quotation` + baris; sistem membuat **validitas kutipan** dan **perbandingan** (matriks pemasok × kriteria: harga mendarat, MOQ, lead time, garansi, syarat bayar, kinerja, risiko, kecocokan spesifikasi).
5. Analisis biaya (`pi.cost.analysis`): kurs, freight, bea, PPN impor, PPh 22 (rujukan `clickerp_l10n_id_tax`), biaya lain → biaya mendarat/unit + validitas biaya.
- **Rekomendasi:** pemasok terbaik beserta alasan terukur, peringatan risiko (pemasok baru, kinerja buruk, kutipan hampir habis), dan "minta kutipan ulang" bila data > N hari.
- **Cabang:** tidak ada kandidat → `cannot_fulfill` dengan alasan; ada alternatif → ditawarkan ke Sales (kembali ke Tahap B dengan produk alternatif).

### Tahap D — Verifikasi teknis, pemasok, dan komersial
| Verifikasi | Pelaku | Isi | Hasil | Efek |
|---|---|---|---|---|
| Supplier Verification | Purchasing (verifikator) | legalitas, otorisasi merek, referensi, risiko | `passed/failed/passed_with_conditions` | pemasok `approved/suspended/rejected`; kutipan dari pemasok tak disetujui tidak boleh jadi dasar penawaran (kecuali kebijakan sementara) |
| Technical Verification | Technical Specialist | spesifikasi vs kebutuhan, datasheet, kompatibilitas, uji sampel bila ada | lulus/gagal/lulus bersyarat | produk `under_review → approved` bila lulus; **gagal** ⇒ kembali ke Tahap C (alternatif) |
| Commercial Evaluation | Purchasing + Finance | biaya, margin target, risiko kurs, garansi, ketentuan | usulan versi penawaran (draf) | memicu persetujuan biaya & harga |
Tiap verifikasi punya `valid_until` opsional (mis. verifikasi pemasok berkala) dan memakai dokumen bukti.

### Tahap E — Persetujuan produk (lihat §3)
Urutan default: **Supplier → Technical → Cost → Selling Price → Product Activation**. Persetujuan dapat berjalan paralel bila independen (Technical ‖ Supplier), tetapi **Cost sebelum Price** dan **Activation terakhir**. Setiap persetujuan menulis `pi.decision` dengan bukti.

### Tahap F — Product Master & Offer aktif
- `approved → active` ketika: verifikasi teknis lulus **dan** ada Offer Version `approved` yang diaktifkan (validitas jelas) **atau** kebijakan menyatakan produk boleh aktif tanpa penawaran (mis. hanya katalog; DK).
- Aktivasi Offer Version (satu transaksi): supersede versi lama → aktifkan → sinkron pricelist/`supplierinfo` → peristiwa `pi.offer.version.activated` → tugas/pembaruan konten ber-harga → penandaan dampak pada penawaran terbuka bila harga berubah.

### Tahap G — Penawaran pelanggan
1. Sales memilih produk pada penawaran: **hanya produk eligible/conditional** dapat dipilih (penegakan ORM; Spec §7).
2. Harga default dari versi penawaran aktif; perubahan harga di bawah lantai margin ⇒ wajib persetujuan (gerbang).
3. Saat **kirim**: sistem membuat **Customer Quotation Snapshot** (identitas, spesifikasi saat itu, harga, garansi, ketentuan, klausa bersyarat, masa berlaku penawaran pelanggan ≤ masa berlaku produk).
4. Saat **konfirmasi**: evaluasi ulang pada waktu transaksi — lihat Spec §9 (penawaran yang valid saat terbit tetap dihormati selama masa berlaku penawaran pelanggan, kecuali ada **blokir keselamatan** `pi_blocked`).

### Tahap H — Studio kreatif (Markom)
Ketergantungan menurut jenis materi (tidak semua menunggu persetujuan komersial):
| Jenis materi | Syarat mulai | Syarat rilis/publikasi |
|---|---|---|
| Konten teknis/edukasi tanpa harga | `technical approval` | creative/editorial review |
| Brosur tanpa harga | `technical approval` | creative review |
| Foto/video produk | produk `approved` atau sampel tersedia | creative review (hak guna dicatat bila ada; tidak diwajibkan, DK-16) |
| Daftar harga / materi ber-harga | `selling price approval` (versi aktif) | creative review + **cek versi penawaran saat rilis** |
| Materi dengan garansi/ketentuan komersial | `commercial approval` (versi aktif) | creative review + cek versi |
| Klaim performa/sertifikasi | dokumen/sertifikat valid | review klaim pemasaran opsional (DK-16); angka dan sertifikasi teknis wajib terverifikasi (DK-30) |
Alur permintaan: `new → brief_ready → in_production → review → revision → approved → delivered`. **Revisi** dikelola sebagai putaran terbatas (maks N putaran sebelum eskalasi ke Markom Manager), versi aset terpisah.

### Tahap I — Konten & publikasi
`idea → planned → drafting → review → approved → scheduled → published`. Saat `scheduled→published`, **PublishingService** memeriksa ulang: versi spesifikasi sumber masih terkini; versi penawaran (bila memuat harga) masih aktif; aset masih `approved`; jika tidak, publikasi ditolak dengan alasan dan konten kembali `update_needed`. Hasil: `pi.publication` (URL, tanggal, versi, SEO) tampil di Product 360°.

### Tahap J — Pemantauan & kedaluwarsa otomatis
- Pemeriksaan tautan berkala, deteksi konten usang (sumber berubah/ penawaran berakhir), perubahan informasi produk → `update_needed`.
- Ketika validitas berakhir: lihat §6 (revalidasi) dan Spec §8.

## 3. Matriks persetujuan (konfigurable)
**Kategori persetujuan** (memperluas `clickerp_approvals`): Supplier, Technical, Cost, Selling Price, Product Activation, Creative, Publication, **Override Eligibility**.
| Persetujuan | Pemohon | Penyetuju default | Masukan wajib (bukti) | Dimensi matriks | Pemisahan tugas |
|---|---|---|---|---|---|
| Supplier Approval | Purchasing | Purchasing Manager / pihak berwenang | verifikasi pemasok, dokumen otorisasi | risiko, nilai potensial | pemohon ≠ penyetuju |
| Technical Approval | Purchasing/Product Admin | Technical Specialist | verifikasi teknis, datasheet, spesifikasi | kategori, risiko | penyetuju bukan pencari kandidat |
| Cost Approval | Purchasing | Finance (Purchasing Manager bila di bawah ambang) | analisis biaya, kurs, kutipan valid | nilai biaya, mata uang | ≠ Selling Price approver di atas ambang |
| Selling Price Approval | Sales/Product Admin | Pejabat sesuai margin & nilai | versi penawaran draf (harga, margin, garansi, validitas) | **margin**, nilai, kategori | ≠ Cost approver di atas ambang |
| Product Activation | Product Admin | Product Admin/Master Data Lead | verifikasi teknis lulus + versi aktif siap + dokumen wajib valid | kategori | pemohon ≠ penyetuju |
| Creative Approval | Markom | Markom Manager (+ Technical untuk klaim) | aset + brief + klaim | jenis materi, ada harga/klaim? | pembuat ≠ penyetuju |
| Publication Approval | Content | Content Reviewer / Web Manager | konten + aset + cek versi | situs, jenis | penulis ≠ penyetuju |
| Override Eligibility | Sales/pengguna | Override Approver (izin khusus) | pelanggaran spesifik, alasan tertulis, dampak | jenis pelanggaran, nilai | pemohon ≠ penyetuju; **Administrator tidak otomatis** |
**Contoh pita (ilustrasi, bukan keputusan):** margin ≥ 25% & nilai < Rp 50 jt → Sales Manager; margin 15–25% atau nilai Rp 50–250 jt → Pricing Approver; margin < 15% atau nilai > Rp 250 jt → Direksi. Aturan disimpan sebagai data (`clickerp.approval.rule`), bukan kode.
**Fitur mesin persetujuan yang perlu ditambah** (Integration Matrix §5): evaluasi aturan (kondisi → penyetuju/minimum), SoD, SLA & eskalasi, delegasi dengan batas waktu, jejak `pi.decision`.
**AI:** boleh menyiapkan ringkasan bukti dan rekomendasi; **tidak ada** aksi AI untuk menyetujui/menolak persetujuan atau mengubah validitas (daftar tolak eksplisit; Integration §6).

## 4. Orkestrasi tugas (satu mesin: `project.task` + `mail.activity`)
**Prinsip:** peristiwa bisnis → `TaskOrchestrator` memilih **templat tugas** (`pi.task.template`) → membuat tugas idempoten (kunci `kode peristiwa + objek + versi`). Departemen = proyek (Marketing, Purchasing, Product, Creative, Content/Web, Finance). Dependensi memakai `depend_on_ids`.
| Peristiwa | Tugas yang dibuat (pelaku, tenggat) | Dependensi/eskalasi |
|---|---|---|
| `inquiry.line.unmatched` | Discovery (Purchasing, deadline inquiry − 3 hari) | eskalasi ke Purchasing Manager bila lewat 50% waktu |
| `supplier.quotation.received` | Verifikasi pemasok bila baru; ekstraksi data (AI bantu) | |
| `supplier.quotation.expiring` (H-30/14/7/1) | Minta kutipan terbaru (Purchasing), H-7 ke atas: tugas **kritis** + notifikasi Finance | H-1 tanpa tindak lanjut → eskalasi ke manajer |
| `supplier.quotation.expired` | Revalidasi komersial; tandai versi penawaran terkait | blok kelayakan sesuai kebijakan (warn/block) |
| `offer.version.submitted` | Persetujuan Cost → Price → Activation (berurutan) | Price bergantung Cost |
| `offer.version.expiring` | Revalidasi harga jual (Pricing Approver) | |
| `offer.version.expired` | Revalidasi + konfirmasi penarikan materi ber-harga (Markom/Content) | |
| `product.state.changed → discontinued` | Review konten & penawaran terbuka; unpublish bila perlu | |
| `quote.impact.flagged` | Review penawaran terdampak (PIC Sales) | batas waktu keputusan; auto-eskalasi |
| `verification.failed` | Cari alternatif (Purchasing) | |
| `asset.retired` / `content.update_needed` | Perbarui konten/aset (Creative/Content) | |
| `publication.broken` | Perbaiki tautan (Web Manager) | |
| `document.expiring` | Perbarui sertifikat/izin (Product Admin) | |
**Penugasan & delegasi:** aturan penugasan (peran → pengguna aktif dengan beban terendah; cuti diperhitungkan lewat `hr.leave`), delegasi dengan batas waktu dan jejak. **Eskalasi:** tangga 3 tingkat (penugas → manajer fungsi → pemilik proses) dengan batas waktu tiap tingkat. **Notifikasi:** pengingat bertingkat (kanal: lonceng Insight, aktivitas, email), disatukan agar satu pengguna tidak menerima banyak pesan serupa (digest).

## 5. Revalidasi dan revisi (siklus perubahan)
```mermaid
stateDiagram-v2
  [*] --> Active
  Active --> Expiring: ambang pengingat (H-30/14/7/1)
  Expiring --> RevalidationRequested: otomatis (tugas)
  RevalidationRequested --> NewQuotation: Purchasing mendapat kutipan baru
  NewQuotation --> DraftVersion: analisis biaya + harga
  DraftVersion --> InReview: ajukan persetujuan
  InReview --> DraftVersion: ditolak / revisi
  InReview --> Approved: lolos matriks
  Approved --> Active: aktivasi (versi lama → superseded)
  Expiring --> Expired: waktu habis tanpa versi baru
  Expired --> RevalidationRequested: tugas kritis
  Active --> Suspended: pi_blocked / recall
  Suspended --> Active: dicabut oleh Governance Admin
```
**Revisi karena ditolak:** versi tetap `draft` dengan catatan penolakan; riwayat putaran disimpan; lebih dari N putaran ⇒ eskalasi. **Perubahan harga pemasok di tengah jalan:** versi draf ditandai `stale_basis`, wajib dihitung ulang sebelum diajukan.

## 6. Cabang dan pengecualian
| Situasi | Perlakuan |
|---|---|
| Produk ditemukan tetapi penawaran `blocked` | Baris `expired`; tidak boleh masuk penawaran; tugas revalidasi; opsi pengecualian sah (Spec §12) |
| Inquiry meminta produk yang sudah `discontinued` | Tampilkan alternatif (`pi.product.relation=alternative`); baris `unfulfillable` bila tak ada |
| Teknis gagal pada satu kandidat | Kandidat ditutup `rejected` (alasan); lanjut kandidat lain/ discovery lanjutan |
| Pemasok menarik kutipan | Kutipan `withdrawn` → validitas dicabut → versi penawaran bergantung ditandai; dampak ke penawaran terbuka |
| Harga pemasok naik setelah penawaran pelanggan terbit | `pi.quote.impact` dibuat (severity menurut ambang, DK-09); Sales memutuskan: tetap (dihormati) / amend / cancel; snapshot tidak berubah |
| Pelanggan membatalkan inquiry | Baris `cancelled`; discovery terkait tetap berjalan bila ada inquiry lain (banyak-ke-satu) atau ditutup |
| Satu produk, banyak inquiry bersamaan | Discovery digabung; ketika selesai, semua baris mendapat notifikasi & status baru |
| Spesifikasi produk berubah | `pi_spec_revision` naik; konten/aset terkait `update_needed`; penawaran terbuka ditandai bila spesifikasi relevan |
| Pemakaian di luar kewenangan | Ditolak di server; pesan menjelaskan alasan dan langkah (mis. "minta revalidasi") |
| Kegagalan penangan peristiwa | Coba ulang berjeda → `dead` + Insight untuk Governance Admin |
| Aset memuat harga lama setelah versi berganti | Aset ber-harga `retired` otomatis; publikasi terkait `update_needed`/`unpublish_requested` |
| Recall / risiko (`pi_blocked`) | Blok seketika (termasuk atas snapshot); tugas unpublish; notifikasi Sales untuk penawaran terbuka |

## 7. Rekomendasi sistem per tahap (sumber: Insight, `ai_native`, panduan)
| Tahap | Rekomendasi proaktif | Aturan |
|---|---|---|
| Inquiry | "5 inquiry belum dicocokkan > 24 jam"; "pelanggan ini punya inquiry serupa terbuka" | Insight |
| Matching | produk terbaik + alasan + klausa wajib; aksesori sering dibeli bersama | MatchingService |
| Sourcing | pemasok terbaik; kutipan akan kedaluwarsa sebelum penawaran pelanggan berakhir | Insight/ai_native |
| Validity | "12 produk kedaluwarsa dalam 14 hari; nilai inquiry terkait Rp X" (prioritas revalidasi) | Insight |
| Product | "dossier 62% — kurang: sertifikat, rentang pengukuran" | dossier score |
| Creative/Content | "produk aktif tanpa materi"; "6 artikel perlu pembaruan karena spesifikasi berubah" | Insight |
| Presence | "produk belum dipublikasikan di website X"; "3 tautan rusak" | Insight |
Setiap rekomendasi menampilkan **alasan, sumber data, dan tombol tindakan** (aksi nyata dibuat sebagai tugas atau paket tindakan yang disetujui pengguna).

## 8. SLA & eskalasi default (contoh, DK-07)
| Item | Target | Eskalasi |
|---|---|---|
| Inquiry baru dicocokkan | ≤ 4 jam kerja | PIC → Sales Manager |
| Discovery selesai | ≤ 5 hari kerja (atau deadline inquiry − 3 hari) | Purchasing → Purchasing Manager |
| Persetujuan (tiap jenis) | ≤ 2 hari kerja | pengingat 1 hari → atasan penyetuju |
| Revalidasi H-7 | versi baru disetujui ≤ H-2 | tugas kritis + Finance |
| Review kreatif / publikasi | ≤ 2 hari kerja | Manajer fungsi |

## 9. Pelacakan jejak lintas proses
Setiap objek menyimpan tautan balik (`pi_origin_model/id`) ke asalnya (inquiry line → discovery → kandidat → versi → aset → konten → publikasi) sehingga **Product Timeline** pada Product 360° dapat disusun dari peristiwa dan keputusan tanpa menyalin data.
