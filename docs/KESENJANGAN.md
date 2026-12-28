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
| Kontrak/langganan | `clickerp_subscriptions` ✅ | — | Plan, penagihan otomatis, perpanjang, upsell, tutup/churn, MRR/ARR |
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
| A10 ✅ | `clickerp_l10n_id_tax` | Masa PPN & rekap (keluaran/masukan, kredit pajak masukan, PPN dipungut pemungut, kompensasi lebih bayar, jurnal penutup idempoten), PPh 21 (bukan pegawai)/22/23/4(2) otomatis pada tagihan vendor, bukti potong (PDF), laporan & ekspor CSV/XLSX, NPWP/NIK/NITKU pada mitra | `l10n_id` + `l10n_id_efaktur_coretax` (CoA, tarif PPN, XML Faktur Pajak keluaran) ada; PPh, bukti potong, rekap masa tidak ada | L | ⚠ **Tarif/kode objek WAJIB diverifikasi terhadap regulasi berlaku** (riset 2026-12-20, sebagian dari sumber sekunder; lihat `docs/pajak-indonesia.md`). Belum: ekspor impor Coretax resmi (XML bupot/faktur masukan), PPh 21 pegawai (ada di payroll), PPh dipotong pihak lain, SPT resmi, uji UI browser |
| A11 ✅ | `clickerp_invoice_ai` | Digitalisasi faktur/tagihan dari PDF/foto (bisa lewat email alias) | OCR Odoo = IAP berbayar | M | **Diganti AI kita (Claude vision)**, hasil jadi draf tagihan, tetap butuh persetujuan |
| A12 | `clickerp_consolidation` | Konsolidasi multi-perusahaan | mixin ada, fiturnya tidak | L | Tunda sampai ada kebutuhan grup |
| A13 ✅ | `clickerp_account_loan` | Manajemen pinjaman bank | tidak ada | S | Rendah |
| — | (tidak dikerjakan) | Intrastat, Avalara, VIES, Silverfin, snailmail, ESG | n/a Indonesia / layanan eksternal | — | |

## B. Produktivitas & Layanan (nilai tinggi, lintas fungsi)
| # | Modul | Fitur | Ukuran | Catatan |
|---|---|---|---|---|
| B1 ✅ | `clickerp_approvals` | Permintaan persetujuan umum (kategori, approver wajib/minimum, lampiran, paksa/tarik) | M | Selaras infrastruktur persetujuan AI kita |
| B2 ✅ | `clickerp_documents` | Gudang dokumen: folder, berbagi, versi, tag, alias email, pisah/gabung PDF, sortir AI | L | Fondasi untuk Sign, Knowledge, digitalisasi faktur |
| B3 ✅ | `clickerp_sign` | Tanda tangan elektronik: templat, amplop, bidang auto-isi | L | Klaim keabsahan hukum ID perlu telaah (PSrE) ⚠ |
| B4 ✅ | `clickerp_knowledge` | Artikel bersarang, template, hak akses, berbagi web | M | |
| B5 ✅ | `clickerp_helpdesk` | Tim, tiket, SLA, penugasan otomatis, merge, jadi peluang CRM | L | AI: klasifikasi & draf jawaban **(BELUM dibangun; lihat AUDIT_INTEGRASI I-12)** |
| B6 ✅ | `clickerp_planning` | Shift/peran/material, Gantt, jadwal terbuka, tukar shift | L | |
| B7 ✅ | `clickerp_appointment` | Halaman pemesanan janji temu, ketersediaan kalender | M | Kalender (Community) ada |
| B8 ✅ | `clickerp_field_service` ⚠ | Layanan lapangan di atas Project + Planning | L | Setelah B6 |

## C. SDM
| # | Modul | Fitur | Ukuran | Catatan |
|---|---|---|---|---|
| C0 ✅ | `clickerp_hr_contract` | Kontrak karyawan (**`hr_contract` tidak ada di Community 20.0**; prasyarat Payroll) | S–M | **Terpenuhi tanpa modul sendiri:** Odoo 20 memakai `hr.version` (kontrak berversi) sebagai pengganti; Payroll dibangun di atasnya |
| C1 ✅ | `clickerp_payroll_id` | Slip gaji, struktur gaji, BPJS, PPh 21 (TER), THR, aturan berlaku-per-tanggal | L | ⚠ **NEEDS TAX VALIDATION**; keputusan lama B2: aturan konfigurable |
| C2 ✅ | `clickerp_appraisals` | Penilaian kinerja, 360°, tujuan | M | Dibangun; lihat 'Status pembangunan: Appraisal' |
| C3 | `clickerp_referral` | Referral karyawan (butuh Recruitment, ada) | S | |
| C4 | `clickerp_frontdesk` | Kiosk tamu & notifikasi tuan rumah | S–M | |

## D. Supply chain
| # | Modul | Fitur | Ukuran | Catatan |
|---|---|---|---|---|
| D1 ✅ | `clickerp_quality` | Titik kontrol, pemeriksaan, peringatan mutu | M | |
| D2 ✅ | `clickerp_barcode` | Antarmuka pemindaian operasi stok (kamera/pemindai) | L | Dibangun; server teruji, **UI Owl belum diverifikasi di peramban**; lihat 'Status pembangunan: Barcode' dan `docs/barcode.md` |
| D3 ✅ | `clickerp_plm` | ECO, revisi BoM, persetujuan | M | |
| D4 ✅ | `clickerp_mrp_mps` ⚠ | Jadwal induk produksi, shop floor | L | |

## E. Penjualan & Pemasaran
| # | Modul | Fitur | Ukuran | Catatan |
|---|---|---|---|---|
| E1 | `clickerp_subscriptions` | Paket berulang, penagihan otomatis, perpanjang, upsell, laporan MRR | L | ✅ Selesai (18 tes). **Belum:** pembayaran otomatis via token kartu (payment provider), eCommerce/portal self-service penuh, kohort retensi |
| E2 ✅ | `clickerp_rental` | Jadwal per unit alat, serah terima dengan foto, deposit titipan, tarif harian dan mingguan | L | Dibangun 29 Des 2026. **Belum:** sewa per jam, pemesanan di situs |
| E3 ✅ | `clickerp_marketing_automation` | Kampanye bercabang (email/SMS), pemicu, laporan | L | Dibangun; lihat 'Status pembangunan: Otomasi Pemasaran' |
| E4 | `clickerp_whatsapp` | WhatsApp Business (Meta Cloud API), templat, percakapan | M | Dokumen menyebut Enterprise-only; butuh akun Meta pengguna |
| E5 | Konektor marketplace (Shopee/Tokopedia/…) ⚠ | Sinkron pesanan/stok | L | Dokumen Penjualan menyebutnya; modul belum diverifikasi |
| — | (tidak dikerjakan) | Social Marketing (API pihak ketiga), VoIP (butuh penyedia), IoT (perangkat keras) | — | |

## F. Sudah ada di Community (BUKAN PR)
Timesheets, Project, CRM, Penjualan, POS (+restoran), eCommerce, eLearning, Forum, Blog, Live Chat, Event, Survei, Email & SMS massal, Inventory (+landed cost, valuation), Manufaktur (+subkontrak), Pembelian, Perbaikan, Maintenance, Fleet, Recruitment, Cuti, Absensi, Lunch, Pengeluaran, Kalender, Diskusi, To-do, Spreadsheet & Dashboard, Daur ulang data, l10n_id + e-Faktur Coretax, Peppol.

## G. Modul pendukung di luar peta awal (sudah dibangun)
| Modul | Isi | Status |
|---|---|---|
| `clickerp_brand`, `clickerp_theme` | Identitas merek, tema antarmuka | ✅ (tanpa tes otomatis) |
| `clickerp_ai` | Asisten AI (alat baca, usulan aksi dengan persetujuan, log audit) | ✅ |
| `clickerp_insights` | Umpan rekomendasi proaktif (11 aturan: 6 inti + 5 manufaktur) | ✅ — perlu aturan untuk modul baru (audit I-05) |
| `clickerp_studio` | Workflow Studio: laporan & otomasi dari AI | ✅ |
| `clickerp_mrp_shopfloor`, `clickerp_mrp_planning`, `clickerp_mrp_panel` | Shop Floor, Gantt produksi, Panel Kontrol (M1, M3, M4) | ✅ |
| `clickerp_spreadsheet` | Editor Spreadsheet di Dokumen (A–E) | ✅ server; UI belum dicek browser |
| `clickerp_account_reports_extra` | Arus Kas dan Laporan Pajak generik | ✅ |
| `clickerp_ai_native` | Analitik anomali yang belajar, prakiraan (penjualan/arus kas/stok/kebiasaan bayar), 9 aturan Insight baru, 6 alat AI, paket tindakan satu-persetujuan, kebijakan agen otonom terbatas, tombol Tanya AI | ✅ server (36 tes); UI belum dicek browser — lihat `docs/ai-native.md` |
| `clickerp_roles` | Paket peran, adopsi mixin lintas modul (persetujuan, tanda tangan, sentralisasi), aturan Insight modul baru, jembatan AI/Pemasaran/Knowledge, 55 tes (izin, isolasi, E2E, uji asap view) | ✅ gelombang 1–6 audit; lihat AUDIT_INTEGRASI.md |

## H. Yang belum dikerjakan (ringkasan 2026-12-20)
A12 konsolidasi · C3 referral · C4 frontdesk · E4 WhatsApp (ditunda pemilik) · E5 marketplace ⚠.
Dan hasil **audit integrasi** (`docs/AUDIT_INTEGRASI.md`, 28 temuan): persetujuan terpecah, AI tanpa log di 4 modul, paket peran, aturan multi-perusahaan, sentralisasi/Sign/Insight yang parsial.

## I. Opsi berlabel Enterprise di Pengaturan (didata 2026-12-23)
Sumber: semua field `widget="upgrade_boolean"` di `./odoo/addons`, dicocokkan dengan kode modul ClickERP. Semuanya disembunyikan oleh `clickerp_roles/models/settings.py`; yang punya pengganti mendapat tombol **Buka** di tempat yang sama.

### Sudah ada penggantinya
| Opsi di Pengaturan | Pengganti |
|---|---|
| Barcode (Inventaris, Manufaktur) | `clickerp_barcode` |
| Kualitas (Inventaris, Manufaktur) | `clickerp_quality` |
| Jadwal Master Produksi | `clickerp_mrp_mps` |
| Anggaran | `clickerp_account_budget` |
| Pembayaran Batch, SEPA/ISO 20022 | `clickerp_payment_batch` (pain.001 dan CSV) |
| Impor QIF | `clickerp_bank_import` |
| Digitalisasi dokumen (tagihan vendor) | `clickerp_invoice_ai` |
| Digitalisasi struk pengeluaran | `clickerp_expense_ai` |
| Pencocokan 3 arah | `clickerp_purchase_match` |
| Kurs otomatis | `clickerp_currency_rate` |

### Belum ada: calon PR, urut prioritas
P1 ([pencocokan 3 arah](modul/keuangan.md#pencocokan-tagihan-vendor)), P2 ([kurs otomatis](modul/keuangan.md#kurs-otomatis)), dan P4 ([baca struk](modul/keuangan.md#baca-struk-pengeluaran)) sudah dibangun.

| PR | Fitur | Isi | Ukuran | Prasyarat |
|---|---|---|---|---|
| P3 | Komisi dan target sales | Target per sales/tim, skema komisi, perhitungan dari penjualan/faktur/pembayaran, persetujuan, masuk ke slip gaji | M–L | Aturan komisi perusahaan |
| P5 | Ganti biaya lewat slip gaji | Pengeluaran yang disetujui masuk ke slip gaji berikutnya | S | `clickerp_payroll` |
| P6 | Transaksi antar-perusahaan | PO di satu perusahaan otomatis menjadi SO/faktur di perusahaan lain | M | Lebih dari satu perusahaan |
| P7 | Digitalisasi CV pelamar | Nama, email, dan telepon terisi dari berkas CV | S | Penyedia AI |
| P8 | Lembar kerja pemeriksaan | Templat lembar kerja untuk perawatan mesin dan pemeriksaan mutu | S–M | — |
| P9 | Marketplace (Shopee, lalu lainnya) | Tarik pesanan dan sinkron stok; sama dengan E5 | L | Akses API penjual |
| P10 | Data produk dari barcode | Isi nama dan gambar produk dari basis data barcode | S | Layanan pihak ketiga |
| P11 | Pengingat timesheet | Email berkala untuk timesheet yang belum diisi atau disahkan | S | Aplikasi Timesheet dipasang |

### Tidak direncanakan
AvaTax, Intrastat, SEPA Direct Debit, CPA005, dan Wise (aturan atau bank negara lain); kartu pengeluaran Stripe; Amazon; opsi khusus India dan Filipina; pemesanan tempat, dan kiosk bayar-nanti di POS (POS belum dipakai).

### Aplikasi Enterprise di menu Aplikasi
Dari 20 aplikasi, 14 sudah punya padanan ClickERP: akuntansi, janji temu, helpdesk, appraisal, knowledge, otomasi pemasaran, PLM, shop floor, planning, kualitas, langganan, tanda tangan, barcode, dan studio. Yang belum: media sosial, telepon (VoIP), kisi timesheet, aplikasi seluler, Amazon, dan SEPA Direct Debit.

## Usulan urutan
1. **A1 Laporan keuangan** → 2. A2+A3 Bank → 3. A4+A5 Aset & deferred → 4. A6+A7 Follow-up & batch → 5. A8+A9 Anggaran & tutup tahun → 6. A11 Faktur AI → 7. B1 Approvals → 8. B2→B3 Documents/Sign → … → A10 & C1 (pajak/payroll) dikerjakan dengan konsultan.


## Status pembangunan modul akuntansi (diperbarui 2026-12-19)
Selesai & lulus tes (195 tes seluruh proyek): A1 laporan (+ `clickerp_account_reports_extra`: **Laporan Arus Kas** metode langsung & **Laporan Pajak** per kode pajak), A2 rekonsiliasi bank, A3 impor mutasi (CSV/XLSX/OFX/QIF/CAMT.053 + duplikat), A4 aset tetap, A5 beban/pendapatan ditangguhkan, A6 tindak lanjut piutang, A7 pembayaran batch (ISO 20022 pain.001 + CSV), A8 anggaran analitik, A9 penutupan tahunan, A11 digitalisasi faktur Claude vision, A13 pinjaman.

**Belum / sengaja ditunda (jujur):**
- **A10 pajak Indonesia** ✅ dibangun (`clickerp_l10n_id_tax`, 2026-12-20) dengan batasan jujur: tarif/kode objek dari riset web yang belum divalidasi konsultan (pemilik memutuskan membangun lebih dulu) — wajib diverifikasi; tidak mengirim ke Coretax; UI belum diuji di browser. Rincian di `docs/pajak-indonesia.md`.
- **A12 konsolidasi** multi-perusahaan: ditunda sampai ada kebutuhan grup.
- **Sinkronisasi bank otomatis** (Plaid/Yodlee), format CODA, templat file bank per bank (BCA/Mandiri/BNI/BRI) untuk batch.
- **Batas v1 yang diketahui:** rekonsiliasi bank belum mendukung mata uang asing; Arus Kas mengklasifikasikan pelunasan lewat akun transit sebagai Operasi; komitmen anggaran hanya dari PO yang belum ditagih (butuh modul pembelian); Laporan Ringkasan Eksekutif belum memuat ROI/DSO/DPO/prakiraan kas.
- **Kecocokan label dengan dokumentasi Odoo:** diambil dari ringkasan daftar isi + model halaman dokumentasi oleh agen pembaca, bukan salinan tampilan Enterprise; label dapat sedikit berbeda dan perlu diperiksa dengan membandingkan layar langsung.
- **Adopsi OCA** (credit-control, dms, helpdesk_mgmt, document_page) belum dilakukan; A6 dibangun sendiri agar tidak menyentuh kode AGPL.

---

## Status pembangunan: Payroll (gelombang B)

Dasar: dokumentasi Odoo 20 *Payroll* (dashboard, kontrak, gaji-gaji, aturan gaji, waktu kerja, jadwal kerja,
cuti & slip gaji, penyesuaian slip gaji, slip gaji, pay run, komisi, laporan, lokalisasi) dan halaman aplikasi Payroll.
Dibangun dari nol (LGPL-3), memakai fondasi Community Odoo 20: `hr.version` (kontrak berversi), tipe waktu
(`hr.work.entry.type`), jadwal kerja, dan cuti.

| Modul | Isi | Tes |
|---|---|---|
| `clickerp_payroll` | Tipe struktur, struktur, aturan gaji (kondisi/perhitungan: tetap, persentase, input, kode Python), kategori, parameter aturan berversi tanggal, slip gaji (waktu kerja dari jadwal + libur umum + cuti, input, perhitungan, ubah total manual), pay run (kanban, wizard, validasi, bayar, setel ke draf), penyesuaian slip gaji (sekali/berulang, massal), koreksi slip gaji bila cuti disetujui setelah validasi, jurnal akuntansi per aturan, file transfer bank (CSV), peringatan dashboard, laporan pivot (slip, hari kerja, input), jejak audit, cetak PDF, hak akses per karyawan | 20 |
| `clickerp_payroll_id` | Lokalisasi Indonesia: BPJS Kesehatan, JHT, JP, JKK, JKM; PPh 21 dengan TER (PP 58/2023) untuk masa Januari–November dan penghitungan Pasal 17 untuk masa pajak terakhir (Desember / berhenti kerja), tambahan 20% tanpa NPWP, pro-rata untuk karyawan masuk di tengah tahun; THR sebagai input; status PTKP, NPWP, nomor BPJS di data karyawan | 9 |

**Wajib divalidasi konsultan pajak sebelum dipakai untuk penggajian sungguhan.** Status sumber data:
- Terverifikasi dari teks resmi: tabel TER A/B/C dan pemetaan PTKP→kategori (PP 58/2023), biaya jabatan (PMK 168/2023),
  aturan masa pajak terakhir, tarif JHT/JP/JKK/JKM (situs BPJS Ketenagakerjaan).
- Sumber sekunder (perlu dicek ke teks resmi): nilai PTKP, lapisan tarif Pasal 17, tarif/plafon BPJS Kesehatan,
  batas upah JP (Rp 10.547.400 sejak Maret 2025; Rp 11.086.300 sejak Maret 2026).
- Semua angka disimpan sebagai **Parameter Aturan** berversi tanggal (Payroll ▸ Konfigurasi ▸ Gaji ▸ Parameter Aturan),
  jadi bisa diperbarui tanpa mengubah kode.

Belum dibangun / batasan v1:
- Aturan gaji terhubung ke satu struktur (di Odoo bisa banyak struktur).
- Pengaturan jadwal gaji (bulan pertama, tanggal penutupan), kartu "Mulai Pay Run" di dashboard, tata letak slip gaji
  yang bisa diatur, kirim slip gaji otomatis ke email, anonimkan jurnal per pay run, kolom Year-to-Date di slip.
- Laporan jumlah karyawan (headcount), integrasi absensi/kehadiran, komisi dari modul Penjualan.
- Indonesia: THR dihitung manual lewat input; tidak ada pelaporan SPT/e-Bupot, PPh 21 pegawai tidak tetap harian
  (Lampiran D), bukti potong 1721-A1, lembur otomatis, pajak bonus/THR di luar TER, JKP.
- Tampilan dicek di browser untuk dashboard, pay run, daftar/form slip gaji, dan tab karyawan; layar konfigurasi
  (aturan, parameter, struktur) belum dicek visual.
- Label dan menu mengikuti dokumentasi sebaik mungkin, belum dibandingkan satu per satu.

## Status pembangunan: Manufaktur (gelombang D)

Dasar Community Odoo 20: `mrp` (BoM, MO, work order, work center, kapasitas, catatan waktu, OEE dasar, ketergantungan
work order, penjadwalan kapasitas terbatas), `mrp_account`, `maintenance`, `mrp_subcontracting`. Yang **tidak ada** di Community
dan dibangun dari nol (LGPL-3) — enam modul, 38 tes:

| Modul | Padanan Enterprise | Isi | Tes |
|---|---|---|---|
| `clickerp_mrp_shopfloor` (M1) | Shop Floor | Dirancang ulang mengikuti dokumentasi Odoo (ringkasan dokumentasi, bukan kutipan): bilah tab **Ringkasan** / **WO Saya** / satu tab per work center (+ aktifkan work center, tersimpan per workstation), pencarian MO/produk/barcode work center dengan filter **MO Siap**; panel operator kiri (login PIN keypad, pindah operator, Edit Operator); kartu MO (status, baris WO, Tutup Produksi); kartu WO (klik judul = mulai/jeda, timer, baris langkah, jumlah dikerjakan, Tandai Selesai, tombol Jeda/Lanjutkan, menu Opsi: Blokir, Peringatan Mutu, Minta Perawatan, Tambah Komponen, Tambah By-product, Ubah Rute, Perbarui Instruksi, Scrap, Catat, Buka Pesanan Produksi; Tambah Work Order dan Registrasi Produksi lot/serial di kartu MO; Catat Lot komponen (mengganti nomor yang dipesankan, bisa dilepas, menolak nomor yang tidak ada di stok); pencarian barcode produk/WO/work center); dialog langkah (instruksi, gambar, ukur, unggah foto, validasi/lewati/ulangi, lanjut otomatis ke langkah berikutnya) | 15 |
| `clickerp_quality` (M2) | Quality | Titik kontrol (produk/kategori, tipe operasi stok, operasi produksi; lulus-gagal, ukur dengan toleransi, foto, teks), pemeriksaan otomatis saat konfirmasi transfer & pembuatan work order, validasi transfer diblokir bila ada pemeriksaan wajib belum selesai, peringatan mutu (kanban tahap), tim, penyebab, analisis. Pemeriksaan tampil sebagai langkah di Shop Floor | 6 |
| `clickerp_mrp_planning` (M3) | Planning (Gantt) | Gantt per work center (hari/minggu/bulan), seret-lepas antar work center asli/alternatif, deteksi bentrok mesin, pelanggaran urutan pendahulu, melewati tenggat, beban work center, jadwal otomatis maju & mundur dari tenggat, "Selesaikan Bentrok", daftar belum terjadwal | 7 |
| `clickerp_mrp_panel` (M4) | Dasbor produksi | KPI (terlambat, bahan belum tersedia, berjalan, terblokir, lewat jadwal, OEE, selesai), throughput, waktu henti per alasan, tabel work center, pesanan terlambat, mutu; aturan rekomendasi proaktif manufaktur ke `clickerp_insights`; tombol "Analisis dengan AI" | 4 |
| `clickerp_mrp_mps` (M5) | Master Production Schedule | Periode harian/mingguan/bulanan, peramalan, permintaan aktual (gerakan keluar terbuka), kebutuhan tidak langsung dari BoM antar-tingkat, pasokan terjadwal, stok pengaman, usulan dengan min/maks, replenish manual, tombol Replenish membuat MO/pembelian lewat aturan rute | 6 |
| `clickerp_plm` (M6) | PLM | ECO (tipe, tahap, persetujuan wajib/opsional/komentar), revisi BoM berversi (salinan nonaktif), perbandingan komponen & operasi, penerapan segera atau terjadwal (cron), tombol ECO di BoM | 7 |

Batasan / belum dibangun:
- **Antarmuka OWL (Shop Floor, Gantt, Panel, MPS) belum pernah dijalankan di browser**: sesi pengujian tidak punya akses login ke
  peramban; yang terverifikasi hanya logika sisi server (38 tes), sintaks JS, dan XML. Perlu uji visual & interaksi oleh pengguna.
- Shop Floor: pemindaian barcode hanya lewat pemindai gaya keyboard di kolom cari/dialog (tanpa kamera ponsel); tanpa Tambah Work Order dari tab
  work center (hanya dari kartu MO); lot komponen dicatat manual tanpa validasi ketersediaan stok per lot; tanpa perangkat IoT.
- Quality: tanpa sampling statistik, tanpa pemeriksaan per lot/serial otomatis, tanpa SPC.
- Planning: tanpa garis ketergantungan antar bar, tanpa pengelompokan per produk/MO.
- MPS: periode pertama memakai stok saat ini (bukan stok historis); tanpa peramalan otomatis dari penjualan lampau.
- PLM: hanya ECO + revisi BoM (tanpa dokumen/CAD, tanpa ECO untuk rute terpisah, tanpa perbandingan visual).

## Status pembangunan: Appraisal (gelombang C2)

Dasar: halaman aplikasi Appraisals dan dokumentasi Odoo 20 (jadwal appraisal, appraisal baru, templat, 360, sasaran, analisis).
**Sumber:** isi halaman dokumentasi terbaca sebagai ringkasan model, bukan kutipan; label UI diikuti sebaik mungkin dan belum
dicocokkan di instans Odoo. Halaman "Evolusi keterampilan" tidak terbaca.

| Modul | Isi | Tes |
|---|---|---|
| `clickerp_appraisals` | Appraisal (Draft → Sedang Berlangsung → Selesai; Konfirmasi, Tandai Selesai, Buka Kembali, Reset, Jadwalkan Rapat, Kirim Melalui Email, aksi massal), penilai ganda, umpan balik karyawan & manajer yang saling tersembunyi sampai dibagikan, rating akhir (Skala Evaluasi) dan catatan pribadi tak terlihat karyawan, tab Keterampilan (level saat ini, target pekerjaan, justifikasi, rekomendasi sasaran, level baru diterapkan ke karyawan saat selesai), Sasaran (progres 0-100%, sub-sasaran dengan rata-rata, Perpustakaan templat, tetapkan ke banyak karyawan, simpan sebagai templat, tag), Kampanye, siklus otomatis (rencana bulan: pertama/kedua/seterusnya; cron harian membuat & mengonfirmasi appraisal 8 hari setelah Tanggal Appraisal Berikutnya), Umpan Balik 360 via Survey (Minta Umpan Balik, kirim ulang, hitungan selesai/total), Analisis Appraisal (graph/pivot per departemen & rating; filter Selesai, Tim Saya, 365 hari), Pengaturan, Templat per departemen | 16 |

Keputusan perancangan (dokumentasi tidak menjelaskan; ini pilihan ClickERP):
- Hak akses: karyawan melihat appraisal sendiri; penilai & atasan langsung melihat bawahannya; Petugas Appraisal melihat semua; Administrator Appraisal mengatur konfigurasi.
  Penyembunyian rating/catatan pribadi/umpan balik belum dibagikan ditegakkan di sisi server (`_read_format`), bukan hanya di tampilan.
- Karyawan hanya boleh mengubah umpan balik & toggle bagikan miliknya; penilai hanya umpan balik manajer, rating, catatan, keterampilan.
- Appraisal selesai terkunci kecuali oleh Petugas; "Buka Kembali" untuk mengubah.
- 360: survei dikirim lewat pesan di appraisal; anonimitas, pengingat otomatis, dan hasil untuk karyawan tidak dijelaskan dokumentasi — tidak dibangun.

Belum dibangun: laporan Evolusi Keterampilan, tampilan hierarki sasaran, pengingat otomatis 360, statistik Dashboard khusus, pemilihan responden otomatis menurut hierarki,
formulir PDF cetak, status Dibatalkan. Tampilan belum dicek di browser.

## Status pembangunan: Otomasi Pemasaran (gelombang E3)

Dasar: halaman aplikasi Marketing Automation dan dokumentasi Odoo 20 (kampanye, target audiens, aktivitas workflow, uji & menjalankan,
metrik, templat Double Opt-in). **Sumber:** badan dokumentasi terbaca sebagai ringkasan model, bukan kutipan; halaman Konfigurasi dan
indeks templat kampanye tidak dibuka. Label UI mengikuti sebaik mungkin dan belum dicocokkan di instans Odoo.

| Modul | Isi | Tes |
|---|---|---|
| `clickerp_marketing_automation` | Kampanye (Baru/Berjalan/Dihentikan; Mulai, Hentikan, Tes, Muat Templat, Daftarkan Peserta); pemicu **Filter** (+Daftar Dinamis = filter favorit), **Tanggal** (kolom+jeda), **Hari Jadi**, **Manual**, **Webhook** (URL token); opsi daftar ulang & Deduplikasi via; aktivitas **Kirim Email**, **Kirim SMS** (lewat mass mailing/SMS Community sehingga buka/klik/balas/bounce dilacak), **Log Catatan**, **Jeda**, **Jalur Baru**, **Pemisahan If/Else** (filter atau interaksi buka/klik/balas/bounce), **Jeda Kondisi** (+batas waktu), **Perbarui Langganan**, **Buat Aktivitas**, **Perbarui Rekaman**, **Tindakan Server**; filter per aktivitas; peserta (Berjalan/Selesai/Ditolak/Berhenti Berlangganan/Uji) + Reset; jejak per langkah (Sukses/Ditolak/Terjadwal/Galat) dengan satu kegagalan tidak menghentikan peserta lain; Uji satu record dengan tombol Jalankan per langkah; alur kerja visual (pohon, metrik Terkirim/Dibuka/Dibalas/Klik/Bounce, Sukses/Ditolak per langkah, tambah/ubah/hapus langkah); 6 templat (Alur Sambutan, Double Opt-in, Tandai Kontak Hangat, Panggilan Terjadwal, Prioritaskan Prospek Hangat, Ucapan Hari Jadi); Pelaporan (Pelacak Tautan, Jejak pivot/grafik, Peserta, Statistik Pesan); Filter Favorit; cron sinkron peserta (1 jam) & eksekusi (15 menit) | 23 |

Ditambahkan kemudian (34 tes total): pemicu **Peristiwa** untuk target Kontak (Berlangganan ke Daftar, Produk di Keranjang = produk ditambahkan ke
penawaran, Produk Dibeli = pesanan dikonfirmasi; dengan filter daftar/produk), aktivitas **Kupon** (program kupon Loyalty, kode disisipkan lewat `{coupon_code}`),
**Gunakan Kalender** (jejak digeser ke jam kerja berikutnya), **Rancang Email** (membuka editor drag-and-drop mass mailing; subjek & isi tersinkron dua arah),
**Tanya AI** (rancangan dari `clickerp_ai`, divalidasi ketat: hanya tipe aman, maks 20 langkah, tanpa tindakan server/pembaruan rekaman), templat eCommerce
(Diskon Ulang Tahun, Tindak Lanjut Pembelian, Ciptakan Pelanggan Berulang), tampilan **Diagram** bergaya kanvas selain Daftar.

Aktivitas **Kirim WhatsApp** dibangun di `clickerp_wa_marketing`. Belum dibangun: peristiwa **Halaman Dikunjungi** dan **Formulir Dikirim**
(butuh modul Website, belum terpasang), peristiwa untuk target Prospek (CRM), seret-lepas node pada diagram. Tampilan belum dicek di browser.

## Status pembangunan: Persetujuan (gelombang B1)

**Sumber:** halaman `documentation/20.0/applications/hr/approvals.html` (jalur `productivity/approvals` memberi 404). Isinya terbaca sebagai
**ringkasan model, bukan kutipan**; label tombol dan nilai Wajib/Opsional/Tidak ada diikuti sebaik mungkin dan belum dicocokkan di instans Odoo.

`clickerp_approvals` (depends hr, product, purchase, mail; **13 tes lulus**, view terbaca):
- Kategori persetujuan: field Tanggal/Periode/Barang/Jumlah/Nominal/Referensi/Kontak/Lokasi (Wajib/Opsional/Tidak ada), Dokumen (Wajib/Opsional),
  urutan otomatis + kode awalan, Manajer Karyawan (approver wajib otomatis), daftar approver default (+Wajib), Persetujuan Minimum (+peringatan), Buat RFQ.
  Sembilan kategori bawaan (Umum, Perjalanan Dinas, Pinjam Barang, Kontrak, Pembayaran, Sewa Mobil, Hadiah Rujukan, Pengadaan, Buat RFQ).
- Permintaan: Ajukan, Setujui, Tolak, Tarik Keputusan, Batalkan, Kembali ke Draf, Setujui Paksa (petugas); approver bertindak dalam urutan bebas;
  disetujui bila semua approver wajib setuju dan jumlah mencapai minimum; satu penolakan = Ditolak; aktivitas untuk approver; chatter; dokumen.
- Saat disetujui + kategori "Buat RFQ": RFQ dibuat dari baris produk untuk kontak (pemasok).
- Hak akses: pemilik/approver hanya melihat permintaannya; petugas melihat semua; approver non-pemilik tidak bisa mengubah isi permintaan.
- Menu: Persetujuan Saya, Manajer (Perlu Ditinjau, Semua), Pelaporan ▸ Analisis (pivot/grafik), Konfigurasi ▸ Kategori. Dasbor kanban kategori.

- Properti kustom per kategori (Edit Properti). Aktivitas "Persetujuan" di chatter: menandainya selesai = menyetujui (Tolak tetap lewat formulir; tombol Setujui/Tolak khusus di chatter butuh JS, belum dibuat). Label disamakan dengan dokumentasi (Kirim, Terkirim, Untuk Disetujui, Kembali ke Draft).

Belum dibangun: integrasi Pengeluaran/Pembelian (blokir konfirmasi PO tanpa persetujuan),
aturan persetujuan Studio. Tampilan belum dicek di browser.

## Status pembangunan: Dokumen (gelombang B2)

**Sumber:** `documentation/20.0/applications/productivity/documents.html` (tanpa sub-halaman). Judul bagian terbaca persis, isinya **ringkasan model, bukan kutipan**;
label UI belum dicocokkan di instans Odoo.

`clickerp_documents` (depends mail, portal; **26 tes lulus**, view terbaca):
- Folder bersarang (bagian Perusahaan dan Drive Saya yang privat per pengguna), sub-folder, pindah dengan pencegahan siklus, bintang, sampah (kaskade ke isi) dengan jeda hapus permanen (cron, default 30 hari, bisa diatur).
- Dokumen bertipe File, Tautan URL, Pintasan, Permintaan; label; pemilik; rekaman tertaut; duplikat; kunci (hanya pengunci atau manajer); versi (kelola, unduh, pulihkan).
- Berbagi: akses pengguna internal per folder/dokumen (mewarisi dari folder induk), izin per kontak/pengguna dengan peran Penampil/Editor + kedaluwarsa (cron) + beri tahu, tautan publik (token) untuk dokumen dan folder (halaman daftar), hanya yang punya hak edit boleh berbagi.
- Meminta file: dokumen placeholder + aktivitas ke peminta; unggahan mengubahnya menjadi file dan menutup aktivitas; pengingat.
- Alias email per folder (email masuk menjadi dokumen, label bawaan; perlu domain alias terkonfigurasi), simpan lampiran ke Dokumen (`save_attachment_to_documents`).
- Pisah PDF per rentang halaman dan gabung PDF (PyPDF2 bawaan Odoo); aksi pilihan (server action) per folder lewat wizard "Jalankan Aksi"; unduh folder .zip.
- Tampilan: kanban/daftar dengan panel pencarian pohon folder + label, filter Dibagikan ke Saya / Berbintang / Terbaru / Terkunci / Sampah.

Ditambahkan setelahnya: **Sentralisasi File** (lampiran di Faktur/Jurnal, Karyawan, Penjualan, Pembelian otomatis menjadi dokumen di folder & sub-folder yang diatur; dihapus di aplikasi sumber = dokumen ke Sampah; aturan bisa ditambah di Konfigurasi),
**Urutkan dengan AI** (AI memilih folder tujuan + label dari cuplikan teks; hasil divalidasi, hanya folder yang boleh Anda edit), **Unggah** banyak file sekaligus, tab **Pratinjau** (PDF/gambar),
halaman portal **/my/documents** untuk dokumen yang dibagikan ke kontak (tanpa kartu di beranda portal).

Belum dibangun: penjelajah khusus (seret-lepas unggah, pemisah halaman visual), Spreadsheet sebagai tipe dokumen (rencana: lihat catatan di bawah), kata sandi pada tautan,
aturan otomasi per folder (butuh Studio), tombol "Tambah ke Dokumen" di chatter, kartu Dokumen di beranda portal. Tampilan belum dicek di browser.

**Catatan Spreadsheet:** Community memuat mesin `spreadsheet` (pustaka o_spreadsheet, `spreadsheet.mixin`, pivot/list/grafik/filter, rumus ODOO.*) dan dasbor baca-saja `spreadsheet_dashboard`.
Yang tidak ada hanyalah *editor* (dimiliki `spreadsheet_edition` + `documents_spreadsheet` Enterprise). Editor dapat dibangun sendiri di atas komponen Community.

## Status pembangunan: Spreadsheet (lanjutan B2, tahap A–E)

`clickerp_spreadsheet` (depends clickerp_documents, spreadsheet, bus, clickerp_ai; **19 tes lulus**, bundel JS terbaca): memakai mesin spreadsheet **Community** (pustaka o_spreadsheet, pivot/list/grafik/rumus `ODOO.*`); yang dibangun sendiri adalah aplikasi editornya.
- **A. Editor:** dokumen bertipe Spreadsheet; aksi klien `clickerp_spreadsheet_editor` (komponen Owl yang membungkus `SpreadsheetComponent`), simpan otomatis 1,5 detik dengan deteksi bentrok per nomor revisi, ganti nama, Simpan Versi (+versi otomatis tiap 10 menit), pulihkan versi, kunci/hak akses dokumen, mode baca, unduh .xlsx (aksi bawaan `action_download_spreadsheet`).
- **B. Data ClickERP:** wizard "Sisipkan Data" (model, filter domain, kolom; daftar `=ODOO.LIST` atau pivot `=PIVOT`, kolom tanggal per bulan) menulis definisi ke berkas lembar di server, divalidasi (model/field ada, hak baca, tipe didukung); data hidup dievaluasi mesin Community.
- **C. Templat:** Kosong, RAB Sederhana, Anggaran vs Realisasi (rumus), serta Penjualan per Pelanggan, Faktur Belum Lunas, Pembelian per Pemasok, Stok per Produk, Karyawan per Departemen (muncul hanya bila aplikasi terpasang dan Anda berhak membaca modelnya).
- **D. AI:** "Buat Sheet dari Deskripsi" (isi divalidasi ketat: maks 200 baris x 26 kolom, sel teks/angka/rumus, blok data lewat validator yang sama), "Tulis Rumus", "Jelaskan Rumus". Perlu kunci API AI.
- **E. Edit bersama:** per dokumen, dinyalakan manual (tombol di form). Protokol revisi mengikuti sesi kolaborasi pustaka (REMOTE_REVISION/UNDONE/REDONE/SNAPSHOT, CLIENT_*), disimpan di `clickerp.spreadsheet.revision`, disiarkan lewat bus pada kanal bertoken tak tertebak; revisi basi ditolak; perubahan dari server (sisip data, AI, pulihkan versi) memulai riwayat baru.

**BELUM DIUJI DI BROWSER.** Server (logika, keamanan, protokol, bundel JS bisa dikompilasi) diuji; **seluruh antarmuka editor dan kolaborasi waktu nyata belum pernah dijalankan**. Perilaku mesin spreadsheet (misalnya apakah format data yang ditulis server diterima persis oleh versi pustaka ini, tampilan kursor pengguna lain) baru terbukti setelah dicoba.
Belum ada: impor .xlsx, sisip data langsung dari tombol di daftar mana pun (diganti wizard), filter global dan grafik lewat antarmuka sisip kita (tetap bisa dari fitur bawaan pustaka), pratinjau lembar di kanban.

## Status pembangunan: B3–B8 (Sign, Knowledge, Helpdesk, Planning, Appointment, Field Service)

**Semua server-side teruji (tes modul B3–B8 + B1–B2: 141 tes lulus); antarmuka JavaScript/tampilan BELUM dicek di browser.** Sumber dokumentasi: ringkasan model (bukan kutipan); halaman Field Service **gagal dibaca** (0 karakter), sehingga modul B8 mengikuti halaman Planning, Helpdesk (after-sales), dan pengetahuan umum — label dan alur belum dicocokkan.

| Modul | Isi | Tes | Belum ada / batas |
|---|---|---|---|
| `clickerp_sign` (B3) | Templat PDF + bidang berposisi (tanda tangan, inisial, teks, banyak baris, centang, pilihan, tanggal; isi otomatis dari kontak), peran, banyak penandatangan (berurutan opsional), halaman penandatanganan publik bertoken (kanvas tanda tangan/ketik nama), kode OTP email, tolak + alasan, pengingat & kedaluwarsa, ganti penandatangan, jejak audit berantai hash, hash penandatangan, PDF bertanda tangan (overlay reportlab) + sertifikat penyelesaian, salinan ke Dokumen, tombol dari Dokumen | 15 | **Bukan TTE tersertifikasi (PSrE)**: kekuatan pembuktian perlu telaah hukum per jenis dokumen; penempatan bidang lewat koordinat persen (tanpa editor seret-lepas di atas PDF); tanpa SMS/Aadhaar/itsme, tanpa tanda tangan kriptografis .p12, tanpa delegasi, tanpa integrasi Penjualan/HR |
| `clickerp_knowledge` (B4) | Artikel bersarang, ruang kerja/dibagikan/pribadi, akses umum (edit/baca/hanya anggota) + anggota + blokir eksplisit, pewarisan, favorit, templat (4 bawaan), riwayat versi + pulihkan, properti artikel anak, arsip & sampah 30 hari, berbagi web publik, akses pembaca portal, pencarian judul/isi | 13 | Tanpa perintah slash khusus Knowledge (Index, Item Kanban/Kartu, Clipboard), sematan view dari aplikasi lain, sampul/Unsplash, pencarian semantik |
| `clickerp_helpdesk` (B5) | Tim (visibilitas, anggota, pengikut), tahap (terlipat = tertutup, templat email, minta rating), prioritas bintang, tag, tipe, SLA (kriteria prioritas/tag/pelanggan, tahap target, jam kerja, berhasil/gagal/berjalan), penugasan manual/bergiliran/seimbang/keahlian, alias email, formulir web publik (anti-spam honeypot), rating 3 tingkat via tautan, tutup otomatis, pelanggan menutup sendiri, portal tiket (lihat/balas/tutup), gabung tiket, jadikan peluang (bila CRM), laporan tiket/SLA/rating | 17 | Waktu cuti belum diperhitungkan saat penugasan; tahap yang dikecualikan SLA belum menahan waktu; live chat; pisah tiket; after-sales (refund/retur/perbaikan) |
| `clickerp_planning` (B6) | Peran, templat shift, shift (karyawan/material/terbuka), alokasi %, bentrok dicegah, pengulangan (lewati bentrok), draf/terbit, terbitkan & kirim jadwal (email), tukar shift, pelepasan shift ("tidak bisa hadir"), ambil shift terbuka, rencana otomatis (peran, bebas, jam kerja, cuti bila ada, beban terendah), tampilan Jadwal per sumber daya (Owl) + kalender + pivot | 14 | Tampilan Jadwal (grid) belum diuji di browser dan **bukan Gantt** (Gantt Community tidak ada); jadwal dari pesanan penjualan; portal "Planning Saya" |
| `clickerp_appointment` (B7) | Jenis janji temu (pengguna/resource, kapasitas, jadwal mingguan, interval slot, batas pesan, pertanyaan, konfirmasi otomatis/manual, pengingat, zona waktu), halaman publik (pilih tanggal → slot → pesan), event kalender, notifikasi email, pembatalan oleh tamu (batas waktu), peluang CRM bila terpasang, laporan | 15 | Pembayaran di muka, undangan pengguna, sinkron Google/Outlook, SMS, batasan negara |
| `clickerp_field_service` (B8) | Proyek Layanan Lapangan, jadwal tugas, pekerja, alamat + tautan navigasi, timer, material, lembar kerja bertemplat, tanda tangan pelanggan, validasi (tanda tangan/lembar wajib), pesanan penjualan dari material + jam kerja, jadwal ke Planning, tiket Helpdesk → tugas, laporan kerja (HTML), rute hari ini | 9 | Peta/rute bermap (view peta Enterprise tidak ada), PDF laporan (memakai HTML), timesheet resmi |

## Status pembangunan: Barcode (D2, `clickerp_barcode`)
Ringkas; rincian dan checklist uji manual di `docs/barcode.md`.
- **Selesai & teruji di server** (tes `clickerp_barcode`): resolusi semua jenis barcode, GS1-128 dasar, penerimaan/pengiriman/transfer internal penuh lewat layanan, backorder, lot/serial, paket, batch, konsumsi komponen MO, hitung stok + penyesuaian inventaris, izin, isolasi perusahaan, laporan label, rute JSON-RPC, bundel aset (SCSS & templat terbangun).
- **Belum diverifikasi:** layar Owl 3 (home, operasi, hitung, cetak), pemindai keyboard-wedge, kamera `BarcodeDetector`, bunyi/getar — peramban tidak tersedia di container. Wajib uji manual sebelum dipakai di gudang.
- **Batasan jujur:** GS1 hanya AI 00/01/02/10/11/13/15/17/21/30/37/310x–315x (tanpa AI harga/kontainer/lokasi 41x); pemisah FNC1 (GS) harus diteruskan pemindai, bila tidak lot/serial panjang-variabel yang diikuti AI lain bisa salah urai; tanpa mode offline/antrean saat jaringan putus; tanpa "scrap", tanpa kartu "wave" khusus (wave diperlakukan sebagai batch), tanpa cluster picking, tanpa RFID, tanpa penugasan tugas hitung per pengguna, tanpa barcode lookup database eksternal, tanpa opsi "Mandatory Scan" per tipe operasi (hanya opsi perusahaan "Izinkan masukan manual"), konsumsi MO tidak mencatat produk jadi per lot.


## Status pembangunan: Product Intelligence — inti & inquiry (`clickerp_pi_core`, `clickerp_pi_inquiry`)
Rincian, daftar uji manual, dan penyimpangan dari blueprint: `docs/product-intelligence-inti-inquiry.md`.
- **Selesai & teruji di server:** siklus produk, versi penawaran terkunci, delapan jenis masa berlaku, kelayakan R01–R15, penegakan bertahap pada baris penjualan (bawaan `observe`), outbox peristiwa, peran, inquiry pelanggan/internal, pencocokan lokal, Penawaran Cepat.
- **Belum dibangun:** snapshot & dampak penawaran, kait kirim/konfirmasi/faktur/pricelist, sinkron pricelist/`supplierinfo`, pengecualian (override), matriks persetujuan, sourcing, dossier/Product 360°, kreatif, konten, analitik, konektor WhatsApp/CMS.
- **Belum diverifikasi:** konkurensi dua koneksi, kinerja evaluasi massal, mode `enforce` pada operasi nyata (tidak diaktifkan).

## Status pembangunan: Product Intelligence — Sourcing, verifikasi & biaya (`clickerp_pi_sourcing`)
Rincian, daftar uji manual, dan penyimpangan dari blueprint: `docs/product-intelligence-sourcing.md`.
- **Selesai & teruji di server:** profil pemasok + persetujuan, kutipan pemasok bermasa berlaku yang menulis/menutup `product.supplierinfo`, analisis biaya mendarat deterministik (kurs tabel Odoo/manual, freight, bea, PPN impor, PPh 22 — berlabel asumsi) dengan persetujuan Finance dan pemisahan Biaya↔Harga, jembatan ke versi penawaran, perubahan dasar biaya memicu revalidasi, Discovery dari Inquiry dengan perbandingan kandidat, verifikasi pemasok/komersial, ekstraksi kutipan oleh AI sebagai draf, peringatan PO bagi kutipan kedaluwarsa.
- **Belum dibangun:** snapshot & dampak penawaran pelanggan (`pi.quote.*`), sinkron pricelist, matriks persetujuan berjenjang, hubungan ke `clickerp_l10n_id_tax`, responsivitas pemasok, ekstraksi dari lampiran/PDF.
- **Belum diverifikasi:** konkurensi dua koneksi, kinerja data besar, ekstraksi AI dengan penyedia nyata, persetujuan lewat layar Persetujuan di peramban, peran selain Administrator di peramban.

## Status pembangunan: Product Intelligence — Konten & Kehadiran Digital (`clickerp_pi_content`)

Dibangun (Fase 6). Belum ada: konektor CMS, Search Console/Analytics, bantuan AI menulis, pemeriksaan isi halaman tayang, uji alur terbit di peramban. Rincian: [product-intelligence-content.md](product-intelligence-content.md).

## Status pembangunan: Product Intelligence — Analitik (`clickerp_pi_analytics`)

Dibangun (Fase 7). Belum ada: data trafik dan posisi pencarian (Search Console/Analytics), metrik pengecualian dan lama pembaruan harga (sumbernya belum dicatat), pengukuran kinerja pada data besar. Rincian: [product-intelligence-analytics.md](product-intelligence-analytics.md).

## Status pembangunan: WhatsApp dan Riwayat PJ (`clickerp_wa_hub`, `clickerp_ownership`)

Tahap 1 dan H1 dibangun dan diuji di server dengan OmniCRM tiruan. Kirim otomatis dan ke banyak penerima tersedia lewat kampanye (`clickerp_wa_marketing`). Belum ada: uji dengan WhatsApp nyata, kirim langsung dari daftar, panel ERP di OmniCRM. Rincian: [smart-whatsapp](smart-whatsapp/README.md) dan [roadmap](smart-whatsapp/07-ROADMAP.md).

## Status pembangunan: Kinerja Kerja (`clickerp_performance`)

Dibangun: SLA, nilai kinerja, kapasitas, peta hambatan, analisis persetujuan, penilaian, dan API. Belum ada: metrik percakapan OmniCRM (OmniCRM belum menyediakan alamatnya), ekspor laporan PDF, pengukuran kinerja pada data besar. Rincian: [work-performance.md](work-performance.md).

## Status pembangunan: Laporan Penjualan (`clickerp_sales_marketing_report`)

Dibangun: target, skor, funnel, laba, piutang, retensi, konsentrasi, penguncian periode, tanda tangan, dan ekspor. Belum ada: pesaing pada penawaran yang kalah, kepuasan pelanggan per sales, saran di Insights, pengukuran kinerja pada data besar. Rincian: [laporan-penjualan.md](laporan-penjualan.md).
