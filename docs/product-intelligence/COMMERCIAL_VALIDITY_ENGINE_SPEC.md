# Commercial Validity Engine — Spesifikasi

> Dokumen 5 dari 8. Status: **RANCANGAN untuk persetujuan**. Entitas mengacu `PRODUCT_INTELLIGENCE_DATA_ARCHITECTURE.md` (selanjutnya "Data"); alur mengacu `PRODUCT_INTELLIGENCE_WORKFLOW_BLUEPRINT.md` ("Workflow"). Tanda **[KEPUTUSAN]** = perlu konfirmasi bisnis (nomor DK di Master Blueprint §12).

## 1. Tujuan dan aturan dasar
> **NO VALID COMMERCIAL DATA, NO OFFER.**
Tidak ada pengguna — termasuk Administrator, impor, API, asisten AI, agen, atau otomasi — yang dapat menawarkan produk memakai informasi komersial yang tidak valid, kecuali melalui **pengecualian sah** (§12).
Mesin ini adalah **satu-satunya tempat** aturan kedaluwarsa/kelayakan didefinisikan. Modul lain **memanggil**, tidak menduplikasi.
Dua dimensi yang **tidak boleh dicampur**:
| Dimensi | Contoh nilai | Pemilik |
|---|---|---|
| **Status Product Master** (`pi_state`) | candidate, under_review, approved, active, discontinued, archived | Product Admin |
| **Kelayakan penawaran** (eligibility) | eligible, conditional, blocked (+ `no_offer`) | Mesin ini (dihitung) |
Produk `active` dapat `blocked` (penawaran kedaluwarsa); produk `discontinued` bisa tetap memiliki penawaran pelanggan lama yang dihormati.

## 2. Delapan jenis validitas (dipisah, tidak satu "expiry date")
| # | Jenis (`kind`) | Objek yang diatur | Sumber data | Mulai/Akhir | Pemilik/penanggung jawab | Aturan perpanjangan | Efek default pada kelayakan |
|---|---|---|---|---|---|---|---|
| 1 | `supplier_quotation` | `pi.supplier.quotation` | tanggal pada dokumen kutipan | dari kutipan pemasok | Purchasing | kutipan baru (revisi) | **warn** (kebijakan kategori dapat menaikkan ke block; DK-05) |
| 2 | `purchase_cost` | `pi.cost.analysis` / versi penawaran | asumsi biaya (kurs, freight, bea) | ditetapkan Purchasing/Finance (≤ validitas kutipan, ≤ jendela kurs) | Purchasing + Finance | analisis ulang | **warn** (block bila margin tak dapat dijamin; DK-05) |
| 3 | `selling_price` | `pi.offer.version` | harga yang disetujui | ditetapkan Pricing Approver | Management/Pricing | versi baru disetujui | **BLOCK (terkunci)** |
| 4 | `product_offer` | `pi.offer.version` | keputusan "boleh ditawarkan sampai" | ditetapkan Pricing Approver | Management | versi baru disetujui | **BLOCK (terkunci)** |
| 5 | `document` | dokumen/sertifikat wajib | tanggal dokumen | dari dokumen | Product Admin/Compliance | dokumen baru | per jenis dokumen: **block** (wajib hukum) / warn |
| 6 | `availability` | informasi stok/ketersediaan | konfirmasi pemasok / stok | umur konfirmasi (mis. 7 hari) | Purchasing/Warehouse | konfirmasi ulang | **warn** → klausa "subject to availability" (DK-17) |
| 7 | `lead_time` | estimasi pengiriman | pemasok/pengalaman | ditetapkan Purchasing | Purchasing | konfirmasi ulang | **warn** → klausa estimasi |
| 8 | `special_terms` | ketentuan khusus (promo, volume, bundling) | persetujuan komersial | ditetapkan Pricing Approver | Management | versi baru | **BLOCK bila ketentuan dipakai**; abaikan bila tidak dipakai |
**Warranty bukan validitas.** `warranty_months` + `warranty_terms` adalah atribut versi penawaran (jaminan **setelah** transaksi). Ada requirement terpisah (R09): "ketentuan garansi tersedia" jika diwajibkan.
**Atribut tiap `pi.validity`:** sumber (`source`), `valid_from`, `valid_until`, `end_mode`, status, aturan perpanjangan, penanggung jawab, jadwal pengingat, rantai penerus (lihat Data §4.7).

## 3. Definisi waktu (menutup ambiguitas)
1. **Penyimpanan:** `valid_from` dan `valid_until` disimpan sebagai `datetime` **UTC**. `valid_from` **inklusif**; `valid_until` **eksklusif**.
2. **Zona waktu:** zona waktu **perusahaan** (`res.company` → wajib terisi; **DK-21**, saat ini kosong, usulan `Asia/Jakarta`). Pengguna memasukkan tanggal dalam zona perusahaan, bukan zona browser.
3. **Mode akhir (DK-04):**
   - `end_of_day_inclusive` (bawaan): pengguna mengisi "berlaku sampai 31 Jan 2027" ⇒ `valid_until = 1 Feb 2027 00:00:00 (zona perusahaan)` dikonversi ke UTC. Pada 31 Jan 23:59:59,999 masih valid; pada 1 Feb 00:00:00 tidak valid.
   - `exact`: pengguna mengisi tanggal+jam (untuk promo jam tertentu); `valid_until` apa adanya.
4. **Evaluasi:** `status(now) = scheduled if now < valid_from; valid if valid_from ≤ now < valid_until; expired if now ≥ valid_until`. `expiring` bila sisa waktu ≤ ambang pengingat tertinggi. **Waktu yang dipakai = `now` server (UTC) yang diambil sekali per transaksi.** Jam klien tidak pernah dipakai.
5. **Perubahan zona waktu perusahaan** setelah data ada: `valid_until` tersimpan dalam UTC absolut; mode inklusif dihitung ulang hanya saat validitas diubah, bukan otomatis (diperingatkan di UI).
6. **Sinkron ke Odoo:** `product.supplierinfo.date_end` (date, inklusif) ← tanggal lokal `valid_until − 1 detik`; `product.pricelist.item.date_end` (datetime UTC) ← `valid_until`. Penyimpangan sinkron (bila seseorang mengubah langsung) dideteksi pemeriksa konsistensi harian (§13).
7. Indonesia tidak menerapkan DST; spesifikasi tetap memakai zona IANA sehingga aman bila perusahaan berzona lain.

## 4. Status dan transisi validitas
| Status | Arti | Dihitung dari |
|---|---|---|
| `scheduled` | belum mulai | waktu |
| `valid` | berlaku | waktu |
| `expiring` | berlaku tetapi masuk jendela pengingat | waktu + jadwal |
| `expired` | habis | waktu |
| `revoked` | dicabut dini (mis. pemasok menarik kutipan) | tindakan eksplisit + alasan |
| `renewed` | digantikan oleh catatan baru (`superseded_by_id`) | tindakan |
**Kolom status adalah cache.** Keputusan penegakan selalu memakai `status(now)` hasil perhitungan; cron hanya menyelaraskan cache, memicu pengingat, dan menerbitkan peristiwa.

## 5. Katalog persyaratan eligibility
Setiap persyaratan memiliki `code`, **severity** (`block|warn|ignore`), apakah **terkunci** (tidak dapat diturunkan oleh kebijakan), dan klausa wajib bila hasilnya peringatan.
| Kode | Persyaratan | Evaluasi | Default | Terkunci | Klausa/pesan bila peringatan |
|---|---|---|---|---|---|
| R01 | Produk `pi_state = active` | lifecycle | block | ✔ | — |
| R02 | Produk tidak `pi_blocked` / pemasok utama tidak `suspended` | flag | block | ✔ | — |
| R03 | Verifikasi teknis `passed` dan belum kedaluwarsa | `pi.verification` | block | ✔ | — |
| R04 | Versi penawaran `active` dan **mandatory commercial approval** ada | `pi.offer.version`, `clickerp.approval.request` | block | ✔ | — |
| R05 | Validitas **selling price** berlaku | `pi.validity(selling_price)` | block | ✔ | — |
| R06 | Validitas **product offer** berlaku | `pi.validity(product_offer)` | block | ✔ | — |
| R07 | Validitas **kutipan pemasok** berlaku | `pi.validity(supplier_quotation)` | warn | ✘ (dapat jadi block per kategori) | "Dasar biaya sedang direvalidasi" |
| R08 | Validitas **purchase cost** berlaku | `pi.validity(purchase_cost)` | warn | ✘ | idem |
| R09 | **Ketentuan garansi** tersedia bila kategori mewajibkan | atribut versi | block bila wajib | ✘ | — |
| R10 | **Dokumen/sertifikat wajib** berlaku | `pi.validity(document)` per jenis dokumen wajib | block | ✘ | per jenis dokumen |
| R11 | Informasi **stok/ketersediaan** terkonfirmasi dan berlaku | `availability` | warn | ✘ | "Subject to availability" (DK-17) |
| R12 | Informasi **lead time** berlaku | `lead_time` | warn | ✘ | "Estimasi pengiriman dapat berubah" |
| R13 | **Ketentuan khusus** (bila dipakai) berlaku | `special_terms` | block | ✔ | — |
| R14 | Harga ≥ **lantai margin** atau ada persetujuan pengecualian harga | margin versi vs kebijakan | block | ✔ | — |
| R15 | Kelengkapan informasi untuk ditawarkan (nama, spek inti, satuan) | dossier minimum | warn | ✘ | "Spesifikasi belum lengkap" |
**Jenis penawaran (`offer_kind`, DK-20):** persyaratan berlaku menurut jenis — *barang*: R01–R15; *jasa*: R11 (stok) **tidak berlaku**, R12 berarti "waktu mulai layanan", R10 berlaku bila ada sertifikasi/izin layanan; *langganan*: sama dengan jasa ditambah validitas **harga berulang** dan plan (`clickerp_subscriptions`); harga baru berlaku pada **perpanjangan** dengan pemberitahuan, dan perpanjangan/upsell tunduk pada kelayakan.
**Agregasi hasil:** `blocked` bila ada R dengan severity `block` yang gagal; selain itu `conditional` bila ada `warn` yang gagal (mengembalikan **daftar klausa wajib**); selain itu `eligible`. Tidak ada versi aktif ⇒ `no_offer` (diperlakukan `blocked` untuk transaksi).
**Pemisahan:** ketidakpastian stok **tidak** membuat produk diblokir; harga jual kedaluwarsa **selalu** memblokir. Kebijakan per kategori (`pi.eligibility.policy`) hanya boleh menaikkan/menurunkan persyaratan **tidak terkunci**.
**Hasil terstruktur:**
```json
{
  "status": "conditional",
  "evaluated_at": "2027-01-12T03:14:15Z",
  "offer_version_id": 481, "offer_version_no": 3,
  "customer_quotation_max_valid_until": "2027-01-31T17:00:00Z",   // min validitas harga & penawaran
  "reasons": [
    {"code": "R11", "severity": "warn", "message": "Ketersediaan belum dikonfirmasi pemasok.",
     "required_clause": "Subject to availability", "validity_id": 902, "next_action": "Minta konfirmasi stok ke pemasok"}
  ],
  "readiness_score": 78
}
```

## 6. Service terpusat — `pi.commercial.service`
Satu model abstrak (mengikuti pola `clickerp.ai.service`) dan **satu pintu**. Nama mengikuti konvensi snake_case repositori; padanan nama dari kebutuhan pemilik di kolom kiri.
| Kebutuhan | Metode | Masukan → Keluaran | Catatan |
|---|---|---|---|
| `checkProductOfferEligibility()` | `check_offer_eligibility(products, context, at=None, for_update=False)` | produk/varian, konteks (`quotation|confirm|crm|import|api|bulk|portal|manual`) → peta `produk → hasil` | `for_update=True` memakai `FOR SHARE` pada versi aktif; `at` hanya untuk simulasi/pengujian |
| `validateCommercialValidity()` | `validate_commercial_validity(product, at=None)` | → daftar status delapan jenis | dasar tampilan Product 360° |
| `validateSupplierQuotation()` | `validate_supplier_quotation(quotation)` | → hasil (valid/expiring/expired) + dampak ke versi | |
| `validateSellingPrice()` | `validate_selling_price(offer_version, price=None)` | → valid & ≥ lantai margin | dipakai gerbang harga baris |
| `validateWarrantyRequirement()` | `validate_warranty_requirement(version)` | → terpenuhi/tidak | |
| `validateDocumentValidity()` | `validate_document_validity(product)` | → dokumen wajib & statusnya | |
| `evaluateProductAvailability()` | `evaluate_availability(product, qty)` | → `confirmed|unconfirmed|stale` + klausa | gabungan stok Odoo + konfirmasi pemasok |
| `requestCommercialRevalidation()` | `request_revalidation(target, reason)` | → tugas + peristiwa | idempoten |
| `approveCommercialRevision()` | `submit_revision_for_approval(version)` / hook `_clickerp_on_approval` | → permintaan persetujuan (matriks) | **persetujuan tetap lewat `clickerp_approvals`**; layanan ini tidak menyetujui sendiri |
| `getCommercialOfferVersion()` | `get_offer_version(product, at=None)` | → versi aktif atau `None` | |
Selain itu (internal): `open_validity(target, kind, from, until, …)`, `close_validity(...)`, `renew_validity(...)`, `issue_snapshot(order)`, `flag_impacts(trigger)`.
**Aturan pemanggil:** hanya layanan ini yang boleh menyimpulkan "boleh ditawarkan". Hasil `pi_eligibility_status` pada produk hanyalah cache untuk filter/tampilan.

## 7. Penegakan universal (server-side)
### 7.1 Titik sempit (choke points) yang wajib dijaga
| Jalur | Kait penegakan | Perilaku |
|---|---|---|
| Pemilihan produk di penawaran (UI) | `sale.order.line` `create`/`write` (`product_id`, `product_template_id`) | tolak `blocked`/`no_offer`; `conditional` → simpan klausa pada baris |
| Edit harga/diskon | `sale.order.line.write(price_unit, discount)` | harga di bawah versi/lantai ⇒ butuh persetujuan; di atas boleh |
| **Kirim penawaran** | `sale.order.action_quotation_send` / `message_post` kirim | evaluasi ulang; buat **snapshot**; tolak bila ada baris `blocked` |
| **Konfirmasi pesanan** | `sale.order._action_confirm` | evaluasi ulang dengan `FOR SHARE`; aturan §9 |
| Penyalinan/duplikasi, templat, langganan | `copy()`, `sale.order.template` penerapan, `clickerp_subscriptions` perpanjangan | baris ikut tervalidasi karena melalui `create` |
| Opsi produk portal (kini baris biasa) | `sale.order.line.create` | sama |
| **Inquiry/CRM**: pemilihan produk pada baris inquiry; **Penawaran Cepat** dari lead/inquiry | `pi.inquiry.line.write(product_tmpl_id)` & `pi.inquiry.match`; Penawaran Cepat membuat `sale.order` sehingga melewati kait `sale.order.line` yang sama | status kecocokan; **memilih produk `blocked` untuk ditawarkan ditolak** (boleh dicatat sebagai kecocokan informatif) |
| **Impor** (CSV/Excel) | `base_import → create/write` | sama; batch ditolak seluruhnya dengan laporan baris bermasalah |
| **API/ORM/RPC**, `sudo()`, superuser | `create/write` | **kait tidak membaca `env.su`**; tidak ada pengecualian untuk Administrator |
| **Operasi massal** (aksi server, `write` multi-rekaman) | `create/write` | evaluasi per batch |
| **Asisten AI/agen/Studio/Otomasi pemasaran** | memakai ORM | tunduk pada kait yang sama; **plus** daftar tolak: AI/agen tidak memiliki aksi yang mengubah validitas/persetujuan/versi |
| **Faktur manual** (`account.move` pelanggan dengan produk tanpa `sale.order`) | `account.move.line.create` untuk `out_invoice` tanpa `sale_line_ids` | kebijakan: **warn** (bawaan) atau **block** (DK) — mencakup "transaksi manual" |
| **Pricelist** langsung | `product.pricelist.item` create/write | item yang bersumber dari PI dilindungi (hanya layanan yang menulis); item manual diberi peringatan/ditolak untuk produk PI |
| **Materi komunikasi** (aset ber-harga, brosur, konten) | `pi.asset`/`pi.content.version` rilis | memeriksa versi penawaran yang disematkan; kedaluwarsa ⇒ tidak dapat disetujui/dipublikasikan |
| **Pembelian** | `purchase.order.line` | memakai `supplierinfo` valid; kutipan kedaluwarsa ⇒ peringatan (bukan "penawaran" ke pelanggan) |
### 7.2 Pertahanan berlapis
1. **Kait model** (di atas) — pencegahan.
2. **Pemeriksaan ulang saat kirim/konfirmasi** — pencegahan terhadap data berubah.
3. **Pemeriksa deteksi harian** — memindai penawaran terbuka/terbit & faktur manual; pelanggaran ⇒ Insight **kritis** + tugas (kontrol deteksi, menjaga dari SQL langsung/migrasi).
4. **Tes bypass** — satu kelas tes yang menyusun daftar semua model yang menulis `sale.order.line` (via introspeksi registri) dan memastikan tiap jalur menolak; tes statik yang memeriksa tidak ada `cr.execute("INSERT … sale_order_line")` pada kode ClickERP.
5. **Larangan** SQL langsung/`_write` yang melewati ORM pada modul PI (aturan peninjauan kode).
Tidak direkomendasikan trigger basis data (tidak dapat menegakkan logika waktu/zona/persetujuan secara bermakna dan mempersulit pemeliharaan); keputusan ini dicatat untuk ditinjau bila ada kebutuhan audit eksternal.

### 7.3 Konkurensi (race condition)
| Risiko | Pengendalian |
|---|---|
| Konfirmasi terjadi sementara versi kedaluwarsa/digantikan | Evaluasi dan perubahan status pesanan dalam **satu transaksi**; `SELECT … FOR SHARE` pada baris `pi.offer.version` aktif; transisi kedaluwarsa & aktivasi memakai `FOR UPDATE` ⇒ salah satu menunggu |
| Dua versi aktif bersamaan | Kendala unik parsial (`offer_id` ∧ `state='active'`) + kunci `pi.offer` saat aktivasi |
| Jam yang berbeda dalam satu transaksi | Satu `now` per transaksi, disimpan di log/snapshot |
| Cron berhenti lama | Penegakan tidak bergantung cron (status dihitung saat dipakai); cron mengejar ketertinggalan |
| Perubahan harga pemasok saat penawaran disusun | Versi draf ditandai `stale_basis`; kirim ditolak sampai dihitung ulang (bila dasar biaya berubah > ambang) |
| Pengecualian dipakai ganda | Pengecualian "sekali pakai" ditandai `used_at` dalam transaksi yang sama dengan penggunaannya (kunci baris) |

## 8. Kedaluwarsa otomatis dan revalidasi
**Pengatur waktu:** cron `pi_validity_tick` setiap 15 menit (idempoten, per rekaman dengan savepoint) + penyelarasan harian pada 00:05 zona perusahaan. Tugasnya: menyelaraskan cache status, memicu pengingat, menerbitkan peristiwa, menutup pricelist/`supplierinfo`.
**Pengingat (konfigurasi per jenis, bawaan H-30, H-14, H-7, H-1 dan saat habis):**
| Ambang | Penerima | Tindakan |
|---|---|---|
| H-30 | penanggung jawab + Purchasing | Insight "info", tugas "rencanakan revalidasi" |
| H-14 | + Product Admin | tugas "minta kutipan terbaru" (bila `supplier_quotation`) |
| H-7 | + Pricing Approver + Finance | tugas **kritis**, notifikasi email |
| H-1 | + manajer fungsi | eskalasi |
| Habis | semua terkait + Sales PIC penawaran terbuka | status `expired`, kelayakan turun (§5), peristiwa `pi.validity.expired` |
**Alur revalidasi:** (1) tugas "Dapatkan kutipan terbaru" → (2) kutipan baru dicatat & diverifikasi → (3) analisis biaya baru → (4) **versi penawaran baru (draf)** → (5) persetujuan sesuai matriks bila harga/ketentuan berubah (kebijakan: tanpa perubahan material boleh persetujuan ringan) → (6) aktivasi: versi lama `superseded`, validitas baru, peristiwa → (7) **reaktivasi kelayakan** otomatis (dihitung, bukan flag manual) → (8) pembaruan materi/konten terkait.
**Perpanjangan tanpa perubahan** (`auto_extend_if_unchanged`) hanya untuk validitas non-harga (mis. dokumen, ketersediaan) dengan konfirmasi pemegang tanggung jawab; **harga jual & penawaran produk tidak pernah diperpanjang otomatis**.
**Dependensi hilir yang ikut berubah saat kedaluwarsa/versi berganti:** aset ber-harga → `retired`; konten memuat harga → `update_needed`; publikasi → `unpublish_requested` bila memuat harga yang berakhir; katalog `pi.catalog` ber-`valid_until` otomatis turun.

## 9. Penawaran pelanggan: snapshot, masa berlaku, dan dampak
**Masa berlaku penawaran pelanggan** (`customer_quotation_valid_until`) = default `min(validitas selling_price, validitas product_offer, validitas special_terms yang dipakai)` dan **tidak boleh melebihi** nilai itu (`sale.order.validity_date` dibatasi sesuai) **[DK-08]**.
**Snapshot (saat kirim; satu per penerbitan/revisi):** identitas produk, spesifikasi + `pi_spec_revision`, harga, garansi, ketentuan, klausa bersyarat, masa berlaku, hash isi. Immutable. PDF penawaran dibuat dari snapshot, bukan dari data produk terkini.
**Saat konfirmasi (pelanggan menerima):**
| Kondisi | Perlakuan |
|---|---|
| Masih dalam masa berlaku penawaran pelanggan; produk tidak diblokir | **Dihormati** pada harga/ketentuan snapshot, walau versi aktif sudah berganti/berakhir (karena masa berlaku penawaran pelanggan ≤ masa berlaku produk, tidak ada celah) |
| Masa berlaku penawaran pelanggan lewat | **Tolak**; wajib amandemen/penawaran baru melalui Eligibility |
| `pi_blocked` (recall/keselamatan) | **Tolak** apa pun snapshot-nya (blokir keselamatan menang) |
| Pelanggaran lain pada produk setelah penerbitan (mis. dokumen kedaluwarsa) | dibuat **`pi.quote.impact`** `flagged`; konfirmasi diperbolehkan hanya setelah ditinjau (kebijakan DK-09) |
**Analisis dampak (`ImpactService`):** pemicu = versi penawaran diganti/habis, kutipan pemasok berubah/ditarik, biaya berubah, produk diblokir/dihentikan, dokumen kedaluwarsa. Mencari snapshot **terbuka** (pesanan `sent`, belum kedaluwarsa) yang bergantung pada objek yang berubah. `severity` dari: arah/persentase perubahan biaya, margin tersisa, sisa waktu penawaran pelanggan, nilai. **Tindakan:** `reviewed_ok` (tetap), `amended` (revisi → snapshot baru), `cancelled`. Snapshot **tidak pernah diubah diam-diam**.

## 10. Versioning penawaran komersial
- **Perubahan material ⇒ versi baru:** harga jual, biaya, pemasok/kutipan dasar, garansi, ketentuan khusus, lead time/availability mode, validitas, tier harga. **Bukan material (catatan, bukan versi):** salah ketik deskripsi, label internal.
- Versi `approved` **tidak dapat ditulis/dihapus** (guard di `write/unlink`); `snapshot_hash` memverifikasi isi kanonik; pemeriksa harian membandingkan hash.
- Satu versi `active` per (`produk`, `perusahaan`, `lingkup`); aktivasi atomik (§7.3). Riwayat lengkap + riwayat persetujuan tampil di Product 360°.
- Perubahan harga pemasok **tidak** mengubah versi aktif; hanya memicu dampak dan saran revalidasi.

## 11. Kebijakan eligibility (konfigurasi)
`pi.eligibility.policy` per perusahaan/kategori: menurunkan/menaikkan severity persyaratan **tidak terkunci**, mengatur dokumen wajib per kategori, ambang stok/umur konfirmasi, jadwal pengingat, ambang dampak (DK-09), kebijakan faktur manual, dan batas "melewati garansi wajib". Perubahan kebijakan = **keputusan terdaftar** (`pi.decision`) dan berlaku sejak saat itu (tidak surut). Validasi: kebijakan tidak dapat menurunkan R01–R06, R13, R14.

## 12. Pengecualian (override) yang sah
| Aspek | Aturan |
|---|---|
| Siapa | Hanya peran **Override Approver** (izin khusus). **Administrator tidak otomatis** (DK-06). Pemohon ≠ penyetuju |
| Apa yang boleh | Hanya persyaratan **tidak terkunci** (R07–R12, R15) dan pelanggaran R14 bernilai kecil dengan persetujuan harga. **R01, R02 (blokir keselamatan), R03, R05, R06, R13 tidak dapat di-override** — jalurnya adalah revalidasi |
| Syarat | Alasan tertulis; pelanggaran spesifik terpilih; dampak; batas nilai; **masa berlaku pendek** (mis. 7 hari) atau satu transaksi |
| Persetujuan | Kategori "Override Eligibility" pada matriks (nilai/margin/jenis pelanggaran) |
| Pemakaian | Baris pesanan menyimpan `pi_exception_id`; klausa wajib dicantumkan; satu pemakaian per pengecualian "sekali pakai" |
| Audit | `pi.offer.exception` + `pi.decision` + `pi.eligibility.log`; laporan pengecualian per periode (jumlah, pengguna, nilai) dengan Insight bila melonjak |
| Catatan pelanggaran | Teks pelanggaran disimpan pada snapshot dan pada penawaran |

## 13. Pemeriksa konsistensi & deteksi
Harian: (a) versi aktif tanpa validitas aktif; (b) dua versi aktif; (c) `supplierinfo`/pricelist tidak sinkron dengan validitas; (d) baris penawaran terbit dengan produk `blocked` tanpa pengecualian; (e) snapshot dengan `content_hash` berubah; (f) faktur manual yang melanggar; (g) peristiwa `dead`. Hasil = Insight kritis + tugas Governance Admin.

## 14. Readiness Score (pendukung, **bukan** penegak)
Nilai 0–100 untuk membantu prioritas tindakan; **tidak pernah membuka blokir**.
| Komponen | Bobot | Penilaian |
|---|---:|---|
| Kelengkapan spesifikasi & dossier | 20 | persen field kunci terisi |
| Sisa waktu penawaran produk (runway) | 20 | 100 bila > 60 hari; menurun linear sampai 0 pada hari habis |
| Dokumen/sertifikat wajib | 15 | semua valid=100; kurang = proporsional |
| Kutipan pemasok & biaya | 15 | runway kutipan dan umur analisis biaya |
| Ketentuan garansi, lead time, ketersediaan | 10 | terisi & terkonfirmasi |
| Verifikasi teknis berlaku | 5 | |
| Aset pemasaran disetujui | 5 | |
| Cakupan publikasi (situs target) | 5 | |
| Kinerja pemasok | 5 | |
Tampilan: skor + **tiga penyebab teratas penurun skor** + tindakan; pada kartu produk tertulis jelas "Skor tinggi tidak berarti boleh ditawarkan — status kelayakan di sebelahnya yang menentukan."

## 15. Dasbor Commercial Monitoring (definisi metrik)
| Panel | Definisi | Sumber |
|---|---|---|
| Harga jual kedaluwarsa | produk `active` dengan `selling_price` expired | `pi.validity` |
| Kutipan pemasok mendekati habis | `supplier_quotation` dalam ≤ 30 hari (dapat difilter) | `pi.validity` |
| Produk diblokir untuk ditawarkan | hasil `blocked` (dengan alasan utama) | evaluasi massal terjadwal |
| Perlu revalidasi | `no_offer`, `expired`, `stale_basis` | |
| Persetujuan komersial tertunda | permintaan kategori Cost/Price/Activation/Override berstatus menunggu, umur | `clickerp.approval.request` |
| Dokumen wajib kedaluwarsa | dokumen wajib `expired` | `pi.validity(document)` |
| Perubahan harga pemasok | kutipan baru vs sebelumnya per produk (%, arah) | `pi.supplier.quotation.line` |
| Perubahan margin | versi baru vs sebelumnya | `pi.offer.version` |
| Penawaran pelanggan terdampak | `pi.quote.impact` `flagged` (jumlah, nilai) | |
| Pengecualian dipakai | per periode, per pengguna | `pi.offer.exception` |
Setiap panel dapat diklik ke daftar tindakan; setiap angka mencantumkan definisi dan waktu hitung.

## 16. Strategi pengujian (kriteria penerimaan inti)
| Area | Skenario wajib |
|---|---|
| Batas waktu | tepat `valid_until − 1 ms` valid; tepat `valid_until` expired; mode inklusif/eksak; zona perusahaan ≠ zona pengguna; perubahan zona |
| Penegakan | tiap jalur §7.1 menolak produk `blocked` — termasuk `sudo`, Administrator, impor, API, AI, agen, Studio, salin, templat, portal; faktur manual |
| Hasil | eligible/conditional/blocked untuk setiap R01–R15 dan kombinasi; kebijakan tidak dapat menurunkan persyaratan terkunci |
| Versi | versi `approved` tak dapat diubah; aktivasi atomik; satu aktif |
| Snapshot | perubahan harga pemasok tak mengubah snapshot; konfirmasi dalam/di luar masa berlaku; blokir keselamatan menang |
| Konkurensi | konfirmasi paralel dengan kedaluwarsa/aktivasi (uji dua koneksi); pengecualian sekali pakai |
| Revalidasi | pengingat tepat waktu & idempoten; cron mati lalu hidup mengejar; reaktivasi setelah persetujuan |
| Override | peran, alasan, batas, kedaluwarsa pengecualian, persyaratan tak dapat dioverride |
| Kinerja | evaluasi 500 baris < target (ditetapkan di roadmap) |
| AI | tidak ada alat/aksi yang dapat mengubah validitas/persetujuan; hasil pencocokan AI tetap dievaluasi layanan |

## 17. Konsistensi dengan dokumen lain
- Entitas & kolom: `pi.validity`, `pi.offer.version`, `pi.offer.exception`, `pi.quote.snapshot`, `pi.quote.impact` identik dengan Data §4.6–4.9.
- Alur kedaluwarsa: identik dengan Workflow §4–§5.
- Titik integrasi (Integration Matrix §6) menurunkan §7.1 menjadi kontrak per modul.
- Keputusan terbuka: DK-03, 04, 05, 06, 08, 09, 12, 14, 17, 21, 22.
