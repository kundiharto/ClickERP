# Daftar kesenjangan: fitur dokumentasi Odoo 20 yang belum ada di Community (PR kita)

Dibuat 2026-12-19. Cara menyusun dan batas keyakinannya:
- **Bukti utama = kode Community 20.0 di `./odoo`** (apakah addon/model/menunya ada). Dokumentasi Odoo *tidak menandai* edisi per fitur; hanya 3 pernyataan eksplisit yang ditemukan: WhatsApp "Enterprise-only", Sinkronisasi bank "butuh langganan Enterprise", Data Cleaning (penggabungan & pembersihan field "hanya Enterprise", daur ulang data ada di Community).
- Isi fitur diambil dari daftar isi + ringkasan halaman dokumentasi oleh agen pembaca; sebagian sub-halaman **belum dibuka** (ditandai ⚠). Verifikasi detail dilakukan saat tiap modul dikerjakan.
- Kode Enterprise tidak dipakai. Semua modul di bawah ditulis sendiri (nama `clickerp_*`), boleh bertumpu pada modul OCA (lisensi LGPL/AGPL dicek per modul).

## Temuan kunci Akuntansi (terverifikasi di kode)
`account` Community 20 sudah memuat: faktur & tagihan, pembayaran, jurnal, pajak (+kas, posisi fiskal), termin pembayaran + diskon kas, pembulatan kas, analitik (rencana/distribusi), multi-mata-uang, multi-ledger (grup jurnal), kunci tanggal + pengecualian kunci, model rekonsiliasi, e-invoice UBL/Peppol, cek, QR (EMV/SEPA); l10n_id + e-Faktur Coretax.
**Mesin laporan sudah ada** (`account.report`, baris, kolom, ekspresi, nilai eksternal) dan kerangka menu *Pelaporan* (Statement / Partner / Taxes & Fiscal), tetapi **tanpa definisi & tanpa tampilan laporan** (hanya "Generic Tax report", Invoice Analysis, Cashflow Analysis, Analytic Report). Titik kait (hook) untuk batch payment, follow-up, konsolidasi, dan akun deferred ada, tetapi fiturnya tidak.

## Pengecekan OCA untuk Odoo 20.0 (dicek 2026-12-19 langsung ke GitHub)
Cabang `20.0` ada di semua repositori OCA, **tetapi hanya sedikit modul yang sudah dimigrasi** (OCA menyusul rilis Odoo). Yang benar-benar ada dan `installable` di 20.0:

| Kebutuhan | Modul OCA di 20.0 | Lisensi | Keputusan |
|---|---|---|---|
| Laporan keuangan (Neraca, L/R, Buku Besar, Umur…) | `account_financial_report`, `partner_statement`: **belum ada**. `mis_builder`: ada tapi `installable=False` (versi 19.0) | AGPL | **Bangun sendiri** (A1), di atas mesin `account.report` bawaan Community; satu-satunya modul pelaporan di sana: `account_tax_balance` |
| Rekonsiliasi bank | `account_reconcile_oca` **belum ada**; hanya `account_statement_base` | LGPL | Bangun sendiri (A2) |
| Impor mutasi bank | `account_statement_import_base`, `_file` ada; `_ofx`, `_camt`, `_sheet_file` **belum** | LGPL | **Pakai kerangka OCA**, tulis sendiri parser OFX/CAMT/CSV bank Indonesia (A3) |
| Tindak lanjut piutang | `account_credit_control` **ada** (+ `account_financial_risk`) | AGPL | **Adopsi** (A6), tambah lapisan AI (draf pesan) di modul kecil sendiri |
| Aset tetap | `account_asset_management` **belum** | — | Bangun sendiri (A4) |
| Cutoff/deferred | `account_cutoff_*` **belum** | — | Bangun sendiri (A5) |
| Pembayaran batch / payment order | `account_payment_order` **belum** (hanya `account_payment_return*`) | — | Bangun sendiri (A7) |
| Anggaran | `account_move_budget`, `mis_builder_budget` **belum** | — | Bangun sendiri (A8) |
| Dokumen | `dms` **ada** (+ klasifikasi otomatis, field) | LGPL | **Adopsi** sebagai dasar Documents (B2) |
| Knowledge/wiki | `document_page` (+ akses grup, referensi) **ada** | (AGPL, cek) | **Adopsi** sebagai dasar (B4) |
| Helpdesk | `helpdesk_mgmt` (+ `_project`) **ada** | AGPL | **Adopsi** (B5), tambah SLA/AI bila perlu |
| Kontrak/langganan | `contract` **belum** | — | Bangun sendiri (E1) |
| Payroll / kontrak karyawan | `payroll`, `hr_contract` **belum** (repo `hr` kosong di 20.0) | — | Bangun sendiri (C0, C1) |
| e-Faktur ID | `l10n_id_efaktur_oca` **belum** (Community sudah punya `l10n_id_efaktur_coretax`) | — | Tidak perlu |

**Catatan lisensi:** modul ClickERP kita LGPL-3. Modul OCA berlisensi AGPL-3 boleh dipakai di instalasi sendiri; kewajiban AGPL (menyediakan kode sumber ke pengguna jaringan) muncul bila kita **mengubah** kode AGPL tersebut. Aturan kita: modul ClickERP **tidak meng-import kode AGPL** (hanya `depends`), dan perubahan atas modul AGPL dibuat sebagai modul turunan terpisah. Tinjau ulang sebelum ClickERP didistribusikan atau dijual ke pihak lain.
**Cara memasang OCA:** submodule git per repositori di `./oca/<repo>` dengan commit terkunci, ditambahkan ke `addons_path`; hanya modul yang dipilih yang dipasang. Belum dikerjakan; dilakukan saat modul OCA pertama diadopsi.

## A. Keuangan / Akuntansi (prioritas pertama)
| # | Modul usulan | Fitur (rujukan dokumen) | Bukti belum ada | Ukuran | Catatan |
|---|---|---|---|---|---|
| A1 ✅ | `clickerp_account_reports` | Neraca, Laba Rugi, Buku Besar, Neraca Saldo, Arus Kas, Umur Piutang/Hutang, Buku Besar Mitra, Ringkasan Eksekutif, perbandingan periode, drill-down, ekspor XLSX/PDF | `account_reports` tidak ada; menu kosong | L | Memakai mesin `account.report` yang sudah ada → risiko rendah, nilai tertinggi. Fondasi untuk A5–A8 |
| A2 ✅ | `clickerp_bank_reconcile` | Widget rekonsiliasi bank, saran otomatis dari model rekonsiliasi, Ringkasan Rekonsiliasi Bank | `bank_rec_widget` tidak ada | L | Model rekonsiliasi & `account.bank.statement.line` sudah ada |
| A3 ✅ | `clickerp_bank_import` | Impor mutasi: CSV, XLSX, OFX, QIF, CAMT.053, CODA; deteksi duplikat; **format bank Indonesia (BCA/Mandiri/BNI/BRI) via templat** | `account_bank_statement_import_*` tidak ada | M | Sinkronisasi bank otomatis (Plaid/Yodlee/Basiq…) = layanan pihak ketiga berbayar → **di luar cakupan** (alternatif: impor + AI) |
| A4 ✅ | `clickerp_account_asset` | Aset tetap & tidak lancar, model penyusutan, jurnal penyusutan otomatis, pelepasan, dari tagihan vendor | `account_asset` tidak ada | M | Penyusutan fiskal ID ⚠ butuh validasi pajak |
| A5 ✅ | `clickerp_account_deferred` | Pendapatan ditangguhkan & beban dibayar di muka, jadwal pengakuan, laporan | hanya kolom akun deferred di COA | M | |
| A6 ✅ | `clickerp_account_followup` | Tindak lanjut piutang: level, email/WA/SMS/surat, aktivitas, proses massal | field `followup` ada, fiturnya tidak | M | **Nilai tambah AI:** draf pesan penagihan oleh AI (persetujuan manusia) |
| A7 ✅ | `clickerp_payment_batch` | Pembayaran batch, file bank keluar (CSV/ISO 20022; templat BCA/Mandiri/BNI/BRI), slip setoran, rekonsiliasi per batch | `account_batch_payment` tidak ada | M | Pernah dirancang di proyek TypeScript lama (T614) |
| A8 ✅ | `clickerp_account_budget` | Anggaran per akun/analitik, realisasi vs anggaran | `account_budget` tidak ada | M | Sekaligus membuka aturan rekomendasi "batas budget" yang ditunda |
| A9 ✅ | `clickerp_account_closing` (dulu `clickerp_year_end`) | Tahun fiskal, penutupan akhir tahun, laba ditahan, pemeriksaan sebelum tutup | kunci tanggal ada; penutupan tidak | S–M | Lihat T195 proyek lama |
| A10 | `clickerp_tax_id` | Laporan PPN masa (SPT), PPh 21/22/23/4(2), bukti potong, kompensasi pajak | `l10n_id_reports` tidak ada | L | ⚠ **NEEDS TAX VALIDATION**; butuh konsultan pajak sebelum dianggap siap produksi |
| A11 ✅ | `clickerp_invoice_ai` | Digitalisasi faktur/tagihan dari PDF/foto (bisa lewat email alias) | OCR Odoo = IAP berbayar | M | **Diganti AI kita (Claude vision)**, hasil jadi draf tagihan, tetap butuh persetujuan |
| A12 | `clickerp_consolidation` | Konsolidasi multi-perusahaan | mixin ada, fiturnya tidak | L | Tunda sampai ada kebutuhan grup |
| A13 ✅ | `clickerp_account_loan` | Manajemen pinjaman bank | tidak ada | S | Rendah |
| — | (tidak dikerjakan) | Intrastat, Avalara, VIES, Silverfin, snailmail, ESG | n/a Indonesia / layanan eksternal | — | |

## B. Produktivitas & Layanan (nilai tinggi, lintas fungsi)
| # | Modul | Fitur | Ukuran | Catatan |
|---|---|---|---|---|
| B1 | `clickerp_approvals` | Permintaan persetujuan umum (kategori, approver wajib/minimum, lampiran, paksa/tarik) | M | Selaras infrastruktur persetujuan AI kita |
| B2 | `clickerp_documents` | Gudang dokumen: folder, berbagi, versi, tag, alias email, pisah/gabung PDF, sortir AI | L | Fondasi untuk Sign, Knowledge, digitalisasi faktur |
| B3 | `clickerp_sign` | Tanda tangan elektronik: templat, amplop, bidang auto-isi | L | Klaim keabsahan hukum ID perlu telaah (PSrE) ⚠ |
| B4 | `clickerp_knowledge` | Artikel bersarang, template, hak akses, berbagi web | M | |
| B5 | `clickerp_helpdesk` | Tim, tiket, SLA, penugasan otomatis, merge, jadi peluang CRM | L | AI: klasifikasi & draf jawaban |
| B6 | `clickerp_planning` | Shift/peran/material, Gantt, jadwal terbuka, tukar shift | L | |
| B7 | `clickerp_appointment` | Halaman pemesanan janji temu, ketersediaan kalender | M | Kalender (Community) ada |
| B8 | `clickerp_field_service` ⚠ | Layanan lapangan di atas Project + Planning | L | Setelah B6 |

## C. SDM
| # | Modul | Fitur | Ukuran | Catatan |
|---|---|---|---|---|
| C0 | `clickerp_hr_contract` | Kontrak karyawan (**`hr_contract` tidak ada di Community 20.0**; prasyarat Payroll) | S–M | |
| C1 | `clickerp_payroll_id` | Slip gaji, struktur gaji, BPJS, PPh 21 (TER), THR, aturan berlaku-per-tanggal | L | ⚠ **NEEDS TAX VALIDATION**; keputusan lama B2: aturan konfigurable |
| C2 | `clickerp_appraisals` | Penilaian kinerja, 360°, tujuan | M | |
| C3 | `clickerp_referral` | Referral karyawan (butuh Recruitment, ada) | S | |
| C4 | `clickerp_frontdesk` | Kiosk tamu & notifikasi tuan rumah | S–M | |

## D. Supply chain
| # | Modul | Fitur | Ukuran |
|---|---|---|---|
| D1 | `clickerp_quality` | Titik kontrol, pemeriksaan, peringatan mutu | M |
| D2 | `clickerp_barcode` | Antarmuka pemindaian operasi stok (kamera/pemindai) | L |
| D3 | `clickerp_plm` | ECO, revisi BoM, persetujuan | M |
| D4 | `clickerp_mrp_mps` ⚠ | Jadwal induk produksi, shop floor | L |

## E. Penjualan & Pemasaran
| # | Modul | Fitur | Ukuran | Catatan |
|---|---|---|---|---|
| E1 | `clickerp_subscriptions` | Paket berulang, penagihan otomatis, perpanjang, upsell, laporan MRR | L | Memakai A-modul untuk faktur |
| E2 | `clickerp_rental` | Produk sewa, jadwal ambil/kembali, deposit, harga per durasi | L | |
| E3 | `clickerp_marketing_automation` | Kampanye bercabang (email/SMS), pemicu, laporan | L | Email & SMS massal ada di Community |
| E4 | `clickerp_whatsapp` | WhatsApp Business (Meta Cloud API), templat, percakapan | M | Dokumen menyebut Enterprise-only; butuh akun Meta pengguna |
| E5 | Konektor marketplace (Shopee/Tokopedia/…) ⚠ | Sinkron pesanan/stok | L | Dokumen Penjualan menyebutnya; modul belum diverifikasi |
| — | (tidak dikerjakan) | Social Marketing (API pihak ketiga), VoIP (butuh penyedia), IoT (perangkat keras) | — | |

## F. Sudah ada di Community (BUKAN PR)
Timesheets, Project, CRM, Penjualan, POS (+restoran), eCommerce, eLearning, Forum, Blog, Live Chat, Event, Survei, Email & SMS massal, Inventory (+landed cost, valuation), Manufaktur (+subkontrak), Pembelian, Perbaikan, Maintenance, Fleet, Recruitment, Cuti, Absensi, Lunch, Pengeluaran, Kalender, Diskusi, To-do, Spreadsheet & Dashboard, Daur ulang data, l10n_id + e-Faktur Coretax, Peppol.

## Usulan urutan
1. **A1 Laporan keuangan** → 2. A2+A3 Bank → 3. A4+A5 Aset & deferred → 4. A6+A7 Follow-up & batch → 5. A8+A9 Anggaran & tutup tahun → 6. A11 Faktur AI → 7. B1 Approvals → 8. B2→B3 Documents/Sign → … → A10 & C1 (pajak/payroll) dikerjakan dengan konsultan.


## Status pembangunan modul akuntansi (diperbarui 2026-12-19)
Selesai & lulus tes (195 tes seluruh proyek): A1 laporan (+ `clickerp_account_reports_extra`: **Laporan Arus Kas** metode langsung & **Laporan Pajak** per kode pajak), A2 rekonsiliasi bank, A3 impor mutasi (CSV/XLSX/OFX/QIF/CAMT.053 + duplikat), A4 aset tetap, A5 beban/pendapatan ditangguhkan, A6 tindak lanjut piutang, A7 pembayaran batch (ISO 20022 pain.001 + CSV), A8 anggaran analitik, A9 penutupan tahunan, A11 digitalisasi faktur Claude vision, A13 pinjaman.

**Belum / sengaja ditunda (jujur):**
- **A10 pajak Indonesia** (PPN masa/SPT, PPh 21/22/23/4(2), bukti potong, kompensasi): ⚠ butuh validasi konsultan pajak. Yang ada baru Laporan Pajak generik per kode pajak.
- **A12 konsolidasi** multi-perusahaan: ditunda sampai ada kebutuhan grup.
- **Sinkronisasi bank otomatis** (Plaid/Yodlee), PDF laporan (wkhtmltopdf tidak ada di image; memakai cetak browser/qweb-html), format CODA, templat file bank per bank (BCA/Mandiri/BNI/BRI) untuk batch.
- **Batas v1 yang diketahui:** rekonsiliasi bank belum mendukung mata uang asing; Arus Kas mengklasifikasikan pelunasan lewat akun transit sebagai Operasi; komitmen anggaran hanya dari PO yang belum ditagih (butuh modul pembelian); Laporan Ringkasan Eksekutif belum memuat ROI/DSO/DPO/prakiraan kas.
- **Kecocokan label dengan dokumentasi Odoo:** diambil dari ringkasan daftar isi + model halaman dokumentasi oleh agen pembaca, bukan salinan tampilan Enterprise; label dapat sedikit berbeda dan perlu diperiksa dengan membandingkan layar langsung.
- **Adopsi OCA** (credit-control, dms, helpdesk_mgmt, document_page) belum dilakukan; A6 dibangun sendiri agar tidak menyentuh kode AGPL.
