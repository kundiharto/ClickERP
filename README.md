# ClickERP

**ERP berbasis AI yang tidak hanya mencatat: ia menganalisis, merekomendasikan, dan mengeksekusi dengan persetujuan manusia.**

ClickERP dibangun di atas **Odoo 20.0 Community** dengan antarmuka berbahasa Indonesia, lokalisasi Indonesia, dan 51 modul tambahan (`clickerp_*`) yang ditulis sendiri.

| | |
|---|---|
| Basis | Odoo 20.0 Community (submodule, dikunci pada satu commit) |
| Modul ClickERP | 51 |
| Bahasa | Bahasa Indonesia (UI dan dokumentasi) |
| Teknologi | Python 3.12, PostgreSQL 16, Owl 3, Docker |
| Pengujian | 1.070 tes otomatis, 0 gagal (regresi penuh di database kosong, 22 Desember 2026) |
| Lisensi modul | LGPL-3 |
| Status | Pengembangan aktif, belum dipakai untuk produksi |

---

## Daftar isi

1. [Apa itu ClickERP](#apa-itu-clickerp)
2. [Prinsip rancangan](#prinsip-rancangan)
3. [Arsitektur](#arsitektur)
4. [Fitur dan modul](#fitur-dan-modul)
5. [Product Intelligence](#product-intelligence)
6. [AI dan pagar pengaman](#ai-dan-pagar-pengaman)
7. [Memulai](#memulai)
8. [Pengujian](#pengujian)
9. [Struktur repositori](#struktur-repositori)
10. [Dokumentasi](#dokumentasi)
11. [Status, batasan, dan rencana](#status-batasan-dan-rencana)
12. [Lisensi dan atribusi](#lisensi-dan-atribusi)

---

## Apa itu ClickERP

ERP pada umumnya berhenti di pencatatan. ClickERP ditujukan untuk membantu pengguna **mengambil langkah berikutnya**:

- **Menganalisis:** anomali transaksi, prakiraan arus kas, stok, dan penjualan.
- **Merekomendasikan:** rekomendasi proaktif sesuai hak akses tiap pengguna.
- **Mengeksekusi:** asisten AI dan otomasi yang berjalan setelah disetujui.
- **Membimbing:** setiap formulir menunjukkan apa yang harus dilakukan berikutnya.

Fungsi yang umumnya hanya ada di edisi berbayar (akuntansi lengkap, payroll, helpdesk, dokumen, tanda tangan, dan lain-lain) **dibangun sendiri** di atas inti Community. Tidak ada kode Odoo Enterprise di repositori ini.

## Prinsip rancangan

| Prinsip | Wujudnya |
|---|---|
| Mudah dipakai dan informatif | Banner "Langkah Anda", penyorotan tombol berikutnya, bantuan layar kosong ([standar](docs/STANDAR_PANDUAN_PENGGUNA.md)) |
| Isian seringan mungkin | Maksimal 5 isian wajib saat membuat draf, data tidak diketik ulang, jalur tempel/seret ([standar](docs/STANDAR_ZERO_FRICTION.md)) |
| Satu sistem terpadu | Penghubung lintas modul memakai mixin dan hook ([konvensi](docs/KONVENSI_INTEGRASI.md)) |
| Aman secara bawaan | Hak akses per peran, aturan per perusahaan, persetujuan untuk tindakan berisiko ([izin dan peran](docs/IZIN_DAN_PERAN.md)) |
| Inti tetap bisa diperbarui | Semua perubahan ada di `addons/`; inti Odoo tidak disunting |

## Arsitektur

```mermaid
flowchart TB
    U[Pengguna] --> UI[Antarmuka ClickERP<br/>tema, panduan, isian cepat]
    UI --> M[Modul clickerp_*<br/>keuangan, operasi, SDM, penjualan, layanan]
    M --> PI[Product Intelligence]
    M --> AI[Lapisan AI<br/>multi-penyedia, kunci sendiri]
    M --> O[Inti Odoo 20.0 Community<br/>submodule terkunci]
    PI --> O
    AI --> O
    O --> DB[(PostgreSQL 16)]
```

Merek dan tampilan diterapkan lewat modul (`clickerp_brand`, `clickerp_theme`) dan penimpaan aset saat membangun image. Keputusan rancangan dicatat di [docs/DESAIN.md](docs/DESAIN.md).

## Fitur dan modul

### Keuangan dan akuntansi

| Modul | Fungsi |
|---|---|
| `clickerp_account_reports` | Neraca, Laba Rugi, Neraca Saldo, Buku Besar, Umur Piutang/Hutang, Ringkasan Eksekutif |
| `clickerp_account_reports_extra` | Laporan Arus Kas dan Laporan Pajak |
| `clickerp_account_asset` | Aset tetap dan penyusutan |
| `clickerp_account_budget` | Anggaran analitik: dianggarkan, tercapai, teoritis, revisi |
| `clickerp_account_closing` | Penutupan tahun buku dan penguncian periode |
| `clickerp_account_deferred` | Pendapatan dan beban ditangguhkan |
| `clickerp_account_followup` | Pengingat piutang bertingkat |
| `clickerp_account_loan` | Pinjaman dan jadwal angsuran |
| `clickerp_bank_import` | Impor mutasi bank (CAMT.053, CSV, XLSX, OFX, QIF) |
| `clickerp_bank_reconcile` | Rekonsiliasi bank |
| `clickerp_payment_batch` | Pembayaran batch dan file bank |
| `clickerp_invoice_ai` | Digitalisasi faktur vendor dengan AI |

### Lokalisasi Indonesia

| Modul | Fungsi |
|---|---|
| `clickerp_l10n_id_tax` | PPN masa, PPh 21/22/23/4(2), bukti potong ([dokumen](docs/pajak-indonesia.md)) |
| `clickerp_payroll_id` | BPJS, PPh 21 (TER), THR |
| `clickerp_address` | Master wilayah sampai kelurahan dan kode pos ([dokumen](docs/address-engine.md)) |

> Tarif dan aturan pajak adalah data awal hasil riset dan **harus diverifikasi terhadap regulasi yang berlaku** sebelum dipakai untuk pelaporan.

### Penjualan, pemasaran, dan layanan

| Modul | Fungsi |
|---|---|
| `clickerp_subscriptions` | Langganan dan penagihan berulang |
| `clickerp_marketing_automation` | Kampanye bercabang: email, SMS, kondisi, laporan |
| `clickerp_partner_dedupe` | Anti-duplikat kontak 4 lapis dan penggabungan aman ([dokumen](docs/partner-dedupe-and-places.md)) |
| `clickerp_helpdesk` | Tiket, SLA, penugasan otomatis, portal |
| `clickerp_field_service` | Tugas lapangan, material, lembar kerja, tanda tangan pelanggan |
| `clickerp_appointment` | Halaman pemesanan janji temu |

### Produktivitas dan kolaborasi

| Modul | Fungsi |
|---|---|
| `clickerp_documents` | Gudang dokumen, versi, hak akses, pisah/gabung PDF |
| `clickerp_spreadsheet` | Spreadsheet dengan data ClickERP dan edit bersama |
| `clickerp_sign` | Tanda tangan elektronik dengan OTP dan jejak audit berantai |
| `clickerp_approvals` | Permintaan dan gerbang persetujuan |
| `clickerp_knowledge` | Basis pengetahuan |
| `clickerp_planning` | Jadwal shift karyawan dan material |

### SDM

| Modul | Fungsi |
|---|---|
| `clickerp_payroll` | Struktur gaji, slip gaji, pay run, jurnal |
| `clickerp_appraisals` | Penilaian kinerja, sasaran, umpan balik 360° |

### Manufaktur, gudang, dan mutu

| Modul | Fungsi |
|---|---|
| `clickerp_mrp_shopfloor` | Layar operator lantai produksi |
| `clickerp_mrp_planning` | Penjadwalan produksi dalam tampilan Gantt |
| `clickerp_mrp_mps` | Jadwal induk produksi |
| `clickerp_mrp_panel` | Dasbor manufaktur dan OEE |
| `clickerp_plm` | Perubahan teknik (ECO) dan revisi BoM |
| `clickerp_quality` | Titik kontrol dan pemeriksaan mutu |
| `clickerp_barcode` | Pemindaian operasi stok dan hitung stok ([dokumen](docs/barcode.md)) |

### AI, analitik, dan fondasi

| Modul | Fungsi |
|---|---|
| `clickerp_ai` | Asisten AI multi-penyedia ([dokumen](docs/penyedia-ai.md)) |
| `clickerp_ai_native` | Deteksi anomali, prakiraan, agen ([dokumen](docs/ai-native.md)) |
| `clickerp_insights` | Rekomendasi proaktif |
| `clickerp_studio` | Laporan dan otomasi yang dibuat dengan bantuan AI |
| `clickerp_guide` | Panduan pengguna kontekstual |
| `clickerp_smartfill` | Isian cepat: tempel/seret, preset, penanda keyakinan |
| `clickerp_roles` | Paket peran dan integrasi lintas modul |
| `clickerp_dashboard` | Halaman Ringkasan per peran dan sidebar aplikasi ([dokumen](docs/dashboard.md)) |
| `clickerp_brand`, `clickerp_theme` | Merek, design system, tema terang dan gelap |

## Product Intelligence

Ekosistem yang memastikan produk **layak ditawarkan** sebelum sampai ke pelanggan: ada sumbernya, biayanya diketahui, harganya disetujui, dan masih berlaku.

```mermaid
flowchart LR
    I[Inquiry] --> S[Sourcing dan<br/>verifikasi pemasok]
    S --> C[Analisis biaya]
    C --> P[Versi penawaran<br/>dan persetujuan]
    P --> Q[Penawaran penjualan]
    P --> D[Dossier dan<br/>Product 360°]
    D --> K[Studio Komunikasi<br/>Pemasaran]
```

| Fase | Modul | Isi | Status | Dokumen |
|---|---|---|---|---|
| 1 | `clickerp_pi_core` | Siklus hidup produk, versi penawaran, masa berlaku, kelayakan | Tersedia | [Inti & Inquiry](docs/product-intelligence-inti-inquiry.md) |
| 2 | `clickerp_pi_inquiry` | Permintaan produk dan pencocokan beralasan | Tersedia | [Inti & Inquiry](docs/product-intelligence-inti-inquiry.md) |
| 3 | `clickerp_pi_sourcing` | Profil pemasok, kutipan bermasa berlaku, biaya mendarat | Tersedia | [Sourcing](docs/product-intelligence-sourcing.md) |
| 4 | `clickerp_pi_dossier` | Spesifikasi terstruktur, skor kelengkapan, Product 360° | Tersedia | [Dossier](docs/product-intelligence-dossier.md) |
| 5 | `clickerp_pi_creative`, `clickerp_pi_creative_inquiry` | Brief kreatif, aset berversi, katalog PDF, tinjauan A/B, tugas lintas departemen | Tersedia | [Creative](docs/product-intelligence-creative.md) |
| 6 | `clickerp_pi_content` | Konten berversi, kalender, URL publikasi website, pemeriksa tautan, Peta Kehadiran | Tersedia (alur terbit belum diuji di peramban) | [Konten](docs/product-intelligence-content.md) |
| 7 | `clickerp_pi_analytics` | Dasbor berdefinisi (permintaan, sourcing, komersial, konten, kehadiran), prakiraan permintaan, anomali harga dan margin, alat AI baca-saja | Tersedia | [Analitik](docs/product-intelligence-analytics.md) |

Penegakan kelayakan pada penawaran penjualan diluncurkan bertahap: **amati → peringatkan → tegakkan**. Bawaannya *amati*, sehingga pekerjaan yang berjalan tidak terganggu.

## AI dan pagar pengaman

- **Kunci milik sendiri.** Pilih penyedia (Anthropic, OpenAI, Gemini, DeepSeek, Ollama lokal, dan lainnya) di **AI ▸ Pengaturan**.
- **Hak pengguna berlaku.** AI bekerja dengan hak akses pengguna yang sedang masuk, tanpa hak istimewa.
- **Perubahan data butuh persetujuan.** AI mengusulkan, manusia memutuskan.
- **Privasi dan kendali.** Data pribadi disamarkan, pemakaian dibatasi, dan tindakan dicatat.
- **Opsional.** Fungsi inti berjalan tanpa kunci AI; sebagian fitur khusus AI (misalnya digitalisasi faktur) membutuhkannya.

## Memulai

**Prasyarat:** Git, Docker, dan Docker Compose.

```bash
git clone https://github.com/kundiharto/ClickERP.git && cd ClickERP
git submodule update --init --depth 1
cp .env.example .env            # isi POSTGRES_PASSWORD
docker-compose build
docker-compose up -d db
```

Buat database dan pasang seluruh modul ClickERP (sekali saja):

```bash
set -a && . ./.env && set +a
MODS=$(ls addons | grep '^clickerp_' | paste -sd, -)
docker-compose run --rm web -d clickerp --db_host=db --db_user=odoo \
  --db_password="$POSTGRES_PASSWORD" -i "$MODS" \
  --load-language=id_ID --without-demo=all --stop-after-init
```

Jalankan:

```bash
docker-compose up -d web
```

Buka <http://127.0.0.1:8069>. Database baru memakai akun awal bawaan Odoo (`admin` / `admin`); **segera ganti kata sandinya**.

> Konfigurasi Compose yang disertakan ditujukan untuk **pengembangan** (muat ulang otomatis, hanya mendengarkan di `127.0.0.1`). Untuk produksi, siapkan konfigurasi tersendiri: proxy HTTPS, pencadangan, dan tanpa mode `--dev`.

Data wilayah untuk mesin alamat tidak disertakan; cara mengunduh dan mengisinya ada di [docs/address-engine.md](docs/address-engine.md).

### Versi Odoo

Inti Odoo dikunci pada satu commit agar hasil pasang selalu sama. **Jangan jalankan `git submodule update --remote`.** Naikkan versi secara sengaja, lalu jalankan regresi penuh sebelum menggabungkannya.

## Pengujian

Regresi penuh memasang semua modul ke database kosong lalu menjalankan tesnya:

```bash
set -a && . ./.env && set +a
MODS=$(ls addons | grep '^clickerp_' | paste -sd, -)
TAGS=$(ls addons | grep '^clickerp_' | sed 's#^#/#' | paste -sd, -)
docker-compose run --rm web -d clickerp_test --db_host=db --db_user=odoo \
  --db_password="$POSTGRES_PASSWORD" -i "$MODS" --load-language=id_ID \
  --test-enable --test-tags "$TAGS" --stop-after-init
```

Selain tes fungsi, ada tes yang menegakkan standar: panduan pengguna, isian cepat, ikon modul, dan hak akses lintas modul (`addons/clickerp_roles/tests/`).

## Struktur repositori

```
ClickERP/
├── addons/              Modul clickerp_*
├── odoo/                Inti Odoo 20.0 Community (submodule)
├── docs/                Rancangan, standar, dan dokumen modul
├── brand-assets/        Logo dan ikon yang ditimpa saat build
├── config/              Konfigurasi server
├── tools/               Skrip bantu (aset merek, terjemahan)
├── Dockerfile
└── docker-compose.yml
```

## Dokumentasi

### Rancangan dan standar

| Dokumen | Isi |
|---|---|
| [DESAIN](docs/DESAIN.md) | Maksud, pendekatan, dan keputusan teknis |
| [KONVENSI_INTEGRASI](docs/KONVENSI_INTEGRASI.md) | Aturan integrasi antarmodul |
| [IZIN_DAN_PERAN](docs/IZIN_DAN_PERAN.md) | Peran, grup, dan hak akses |
| [STANDAR_PANDUAN_PENGGUNA](docs/STANDAR_PANDUAN_PENGGUNA.md) | Kewajiban petunjuk di layar |
| [STANDAR_ZERO_FRICTION](docs/STANDAR_ZERO_FRICTION.md) | Kewajiban isian ringan |
| [KESENJANGAN](docs/KESENJANGAN.md) | Peta fitur terhadap dokumentasi Odoo dan status pembangunan |
| [AUDIT_INTEGRASI](docs/AUDIT_INTEGRASI.md) | Audit integrasi lintas modul |
| [AUDIT_ZERO_FRICTION](AUDIT_ZERO_FRICTION.md) | Audit kemudahan isian seluruh modul |

### Dokumen modul

[Dashboard](docs/dashboard.md) · [AI-Native](docs/ai-native.md) · [Penyedia AI](docs/penyedia-ai.md) · [Mesin Alamat](docs/address-engine.md) · [Barcode](docs/barcode.md) · [Anti-Duplikat](docs/partner-dedupe-and-places.md) · [Pajak Indonesia](docs/pajak-indonesia.md)

### Product Intelligence

| Blueprint | Isi |
|---|---|
| [Master Blueprint](docs/product-intelligence/PRODUCT_INTELLIGENCE_MASTER_BLUEPRINT.md) | Gambaran utuh dan register keputusan bisnis |
| [Audit Kondisi Awal](docs/product-intelligence/PRODUCT_INTELLIGENCE_CURRENT_STATE_AUDIT.md) | Kondisi sebelum dibangun |
| [Arsitektur Data](docs/product-intelligence/PRODUCT_INTELLIGENCE_DATA_ARCHITECTURE.md) | Model dan relasi |
| [Alur Kerja](docs/product-intelligence/PRODUCT_INTELLIGENCE_WORKFLOW_BLUEPRINT.md) | Tahapan proses |
| [Matriks Integrasi](docs/product-intelligence/PRODUCT_INTELLIGENCE_INTEGRATION_MATRIX.md) | Hubungan antarmodul |
| [Rancangan UI/UX](docs/product-intelligence/PRODUCT_INTELLIGENCE_UI_UX_BLUEPRINT.md) | Tampilan |
| [Mesin Validitas Komersial](docs/product-intelligence/COMMERCIAL_VALIDITY_ENGINE_SPEC.md) | Aturan kelayakan dan masa berlaku |
| [Roadmap](docs/product-intelligence/PRODUCT_INTELLIGENCE_IMPLEMENTATION_ROADMAP.md) | Fase pembangunan |
| [Lembar Isian Fase 0](docs/product-intelligence/FASE_0_LEMBAR_ISIAN.md) | Keputusan operasional sebelum penegakan |

### Catatan pengembangan

[PROGRESS_LOG](PROGRESS_LOG.md) · [PR_TERAKHIR](PR_TERAKHIR.md) (daftar pekerjaan terbuka) · [ATTRIBUTIONS](ATTRIBUTIONS.md)

## Status, batasan, dan rencana

ClickERP **belum siap produksi**. Yang perlu diketahui:

- Tes otomatis terutama menguji sisi server. Sebagian layar belum diuji di peramban, termasuk tampilan ponsel dan tema gelap.
- Fitur AI diuji dengan penyedia tiruan; kualitas jawaban tiap penyedia belum diukur.
- Tarif pajak dan payroll wajib diverifikasi sebelum dipakai.
- Kinerja pada data besar belum diukur.
- WhatsApp belum terintegrasi; kanal itu dicatat secara manual.
- Rincian hal yang belum selesai ada di [PR_TERAKHIR](PR_TERAKHIR.md) dan bagian "belum terverifikasi" tiap dokumen modul.

**Berikutnya:** menyelesaikan temuan [audit kemudahan isian](AUDIT_ZERO_FRICTION.md) dan uji alur terbit Fase 6 di peramban. Product Intelligence Fase 8 (konektor CMS, Google Search Console/Analytics) bersifat opsional.

## Lisensi dan atribusi

- Modul `clickerp_*` berlisensi **LGPL-3** (tercantum di manifest tiap modul).
- Inti Odoo Community mengikuti lisensinya sendiri (LGPL-3); pemberitahuan hak ciptanya dipertahankan.
- Sumber data pihak ketiga dan lisensinya: [ATTRIBUTIONS.md](ATTRIBUTIONS.md).

"Odoo" adalah merek dagang Odoo S.A. ClickERP adalah proyek independen, tidak berafiliasi dengan atau didukung oleh Odoo S.A.
