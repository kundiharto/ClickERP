# Audit Petunjuk yang Bisa Diklik

Dibuat oleh `scripts/audit_report.py` dari [actionable_guidance_audit.json](actionable_guidance_audit.json). Jangan disunting dengan tangan.

Semua 120 modul di `addons/` diperiksa: Python, XML, QWeb, dan JavaScript. Tujuannya dicocokkan dengan 1528 aksi serta seluruh menu dan bagian Pengaturan yang dibaca dari database berisi semua modul.

## Ringkasan

| Keadaan | Sebelum | Sesudah |
|---|---:|---:|
| Petunjuk yang menyuruh mencari sendiri, tanpa tombol | 126 | 0 |
| Jalur menu yang tidak ada | 13 | 0 |
| Modul yang terkena | 54 | 0 |

| Status sekarang | Jumlah |
|---|---:|
| `converted` | 242 |
| `no_target_gap` | 10 |
| `already_clickable` | 5 |

Satu petunjuk yang menyebut dua layar dihitung dua kali, karena tombolnya juga dua.

## Menurut tempat tampil

| Tempat | Sudah bertombol | Tanpa tujuan |
|---|---:|---:|
| Galat | 109 | 1 |
| Teks yang disusun kode | 46 | 5 |
| Banner “Langkah Anda” | 23 | 0 |
| Galat hak akses | 17 | 0 |
| Penjelasan di formulir | 11 | 2 |
| Layar kosong | 9 | 0 |
| Banner peringatan | 8 | 0 |
| Bantuan isian | 4 | 2 |
| Pesan dan aktivitas | 6 | 0 |
| Galat bertombol yang sudah ada | 4 | 0 |
| Galat validasi | 3 | 0 |
| Komponen layar | 3 | 0 |
| Pemberitahuan singkat | 3 | 0 |
| Bantuan di Pengaturan | 1 | 0 |

## Menurut prioritas

| Prioritas | Dampaknya | Jumlah | Modul |
|---|---|---:|---:|
| P0 | Pekerjaan berhenti sampai dibereskan | 134 | 55 |
| P1 | Peringatan yang perlu ditindaklanjuti | 62 | 27 |
| P2 | Penuntun langkah dan layar kosong | 48 | 30 |
| P3 | Bantuan isian, pesan, dan aktivitas | 13 | 12 |

## Yang tidak diberi tombol

| Berkas | Petunjuk | Alasan |
|---|---|---|
| `clickerp_customer_protection/security/protection_security.xml` | Manajer Penjualan otomatis termasuk. Orang lain ditunjuk di Penjualan ▸ Konfigurasi ▸ Kend | Keterangan kelompok hak di formulir pengguna bawaan, yang hanya menerima teks. |
| `clickerp_expense_ai/models/hr_expense.py` | Format berkas ini belum bisa dibaca. Pakai foto JPG atau PNG, atau PDF. Di iPhone, pilih P | Pengaturan di ponsel iPhone, bukan di ClickERP. |
| `clickerp_mcp/models/client.py` | Aplikasi ini belum terdaftar. Minta Administrator mendaftarkannya di AI ▸ Aplikasi Terdaft | Jawaban kepada aplikasi AI luar lewat protokol masuk, tidak tampil di layar ClickERP. |
| `clickerp_mcp/models/connection.py` | Koneksi ini dijeda atau dicabut. Buka AI ▸ Aplikasi Tersambung di ClickERP. | Jawaban kepada aplikasi AI luar, tidak tampil di layar ClickERP. |
| `clickerp_publish/models/product.py` | Dihitung dari status, foto, angka teknis, deskripsi, dan datasheet menurut ClickPublish ▸  | Bantuan isian bawaan muncul sebagai tooltip, yang tidak bisa memuat tombol. |
| `clickerp_roles/models/partner_lookup.py` | Pencarian data perusahaan di layanan luar dimatikan. Administrator dapat menyalakannya di  | Jawaban internal kepada pencarian otomatis bawaan, yang tidak menampilkannya. |
| `clickerp_sale_control/security/control_security.xml` | Ditunjuk di Penjualan ▸ Konfigurasi ▸ Kendali Penjualan. Memutuskan pengajuan syarat khusu | Keterangan kelompok hak di formulir pengguna bawaan, yang hanya menerima teks. |
| `clickerp_serial/models/policy.py` | Diatur di Inventaris ▸ Konfigurasi ▸ Nomor Seri. | Isian ini tidak ditampilkan di formulir mana pun. |
| `clickerp_studio/models/ai_integration.py` | Studio (laporan & otomasi): - Laporan: coba dulu dengan preview_report, lalu usulkan penyi | Petunjuk untuk model AI, bukan teks yang dibaca pengguna. |
| `clickerp_studio/models/ai_integration.py` | USULKAN menyimpan laporan milik pengguna ke Studio ▸ Laporan. Belum tersimpan sebelum peng | Petunjuk untuk model AI, bukan teks yang dibaca pengguna. |

## Celah yang tidak terbaca skrip

| Hal | Keadaan |
|---|---|
| Alasan hambatan produksi (`clickerp_mrp_shopfloor`) | Belum ada layar untuk menambahkannya, jadi galatnya tetap tanpa tombol. |
| Galat yang meminta seseorang bertindak tanpa menyebut layarnya, mis. “Minta rekan lain menyetujuinya” | Tidak ada tujuan yang bisa dibuka. Tidak dihitung di audit ini. |
| Pesan bawaan aplikasi inti | Di luar modul ClickERP. Dialognya tetap menampilkan tombol bila pesannya memuat jalur menu yang dikenali. |
| Isi Pusat Panduan (`/help`) | Setiap kasus sudah punya tombol menuju layarnya di bagian atas, dijaga `tools/tutorials_tool.py`. Jalur di dalam ceritanya tetap teks. |

## Tujuan yang dipakai

| Aksi | Dipakai | Jalur |
|---|---:|---|
| `base_setup.action_general_configuration` | 23 | Pengaturan, bagian yang dimaksud tersorot |
| `base.action_res_users` | 21 | Pengaturan ▸ ClickERP ▸ Pengguna & Peran |
| `clickerp_hcm.action_policy` | 17 | Karyawan ▸ Konfigurasi ▸ Kebijakan SDM |
| `account.action_account_journal_form` | 12 | Keuangan & Akuntansi ▸ Konfigurasi ▸ Akuntansi ▸ Jurnal |
| `clickerp_ai.action_ai_settings` | 8 | AI ▸ Pengaturan |
| `clickerp_sale_control.action_control_current` | 6 | Penjualan ▸ Konfigurasi ▸ Kendali Penjualan |
| `base.action_partner_form` | 6 | CRM ▸ Penjualan ▸ Pelanggan |
| `clickerp_approvals.action_category` | 5 | Persetujuan ▸ Konfigurasi ▸ Kategori Persetujuan |
| `hr.open_view_employee_list_my` | 4 | Karyawan ▸ Manajemen |
| `clickerp_consignment.action_vendor` | 4 | Pembelian ▸ Order ▸ Pemasok Penitip |
| `base.action_currency_form` | 4 | Keuangan & Akuntansi ▸ Konfigurasi ▸ Mata Uang |
| `clickerp_l10n_id_tax.action_tax_vat_period` | 4 | Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Masa PPN |
| `clickerp_l10n_id_tax.action_tax_config` | 4 | Keuangan & Akuntansi ▸ Pajak Indonesia ▸ Konfigurasi |
| `clickerp_money_control.action_setup_open` | 4 | Keuangan & Akuntansi ▸ Uang Masuk & Pengembalian ▸ Pengaturan |
| `clickerp_money_control.action_refund_rule` | 4 | Keuangan & Akuntansi ▸ Uang Masuk & Pengembalian ▸ Aturan Persetujuan |
| `clickerp_ai_native.action_plans` | 3 | AI ▸ Paket Tindakan |
| `clickerp_hcm.action_offboarding` | 3 | Karyawan ▸ Masuk dan Keluar ▸ Keluar Kerja |
| `base.action_ir_mail_server_list` | 3 | Pengaturan ▸ Teknis ▸ Email ▸ Server - Surat Keluar |
| `clickerp_bank_reconcile.action_clickerp_bank_matching` | 3 | Keuangan & Akuntansi ▸ Akuntansi ▸ Rekonsiliasi |
| `clickerp_sales_allocation.action_capacity` | 3 | Laporan Penjualan ▸ Performa dan Beban |
| `clickerp_studio.action_studio_automation` | 3 | Studio ▸ Otomasi |
| `stock.action_view_inventory_tree` | 2 | Inventaris ▸ Operasi ▸ Inventaris Fisik |
| `clickerp_currency_rate.action_feed_current` | 2 | Keuangan & Akuntansi ▸ Konfigurasi ▸ Akuntansi ▸ Kurs Otomatis |
| `clickerp_customer_calibration.action_policy` | 2 | Penjualan ▸ Konfigurasi ▸ Kalibrasi Ulang |
| `product.product_template_action_all` | 2 | Tanpa menu; dibuka langsung |
| `clickerp_wa_hub.action_wa_permission` | 2 | WhatsApp ▸ Konfigurasi ▸ Izin Nomor |
| `clickerp_mcp.action_mcp_settings` | 2 | AI ▸ Pengaturan Sambungan |
| `clickerp_mcp.action_connection` | 2 | AI ▸ Aplikasi Tersambung |
| `clickerp_money_control.action_refund_request` | 2 | Keuangan & Akuntansi ▸ Uang Masuk & Pengembalian ▸ Pengajuan Pengembalian |
| `stock.action_location_form` | 2 | Inventaris ▸ Konfigurasi ▸ Lokasi |
| `clickerp_pi_content.action_pi_website` | 2 | Produk Intelijen ▸ Kehadiran Digital ▸ Website |
| `clickerp_pi_content.action_pi_content_url_wizard` | 2 | Produk Intelijen ▸ Kehadiran Digital ▸ Tempel Daftar URL |
| `clickerp_pi_core.action_pi_candidates` | 2 | Produk Intelijen ▸ Produk ▸ Kandidat Produk |
| `clickerp_publish.action_matrix` | 2 | ClickPublish ▸ Website ▸ Produk × Website |
| `clickerp_approvals.action_request_mine` | 2 | Persetujuan ▸ Persetujuan Saya ▸ Permintaan Saya |
| `clickerp_sales_allocation.action_rule` | 2 | CRM ▸ Konfigurasi ▸ Aturan Khusus Pembagian |
| `clickerp_sales_allocation.action_compare` | 2 | CRM ▸ Laporan ▸ Perbandingan Pembagian |
| `clickerp_sales_marketing_report.action_page_team` | 2 | Laporan Penjualan ▸ Laporan Tim |
| `clickerp_sales_marketing_report.action_page_user` | 2 | Laporan Penjualan ▸ Scorecard Sales |
| `clickerp_smartfill.action_smartfill_preset` | 2 | Pengaturan ▸ ClickERP ▸ Preset Isian |
| `clickerp_studio.action_studio_report` | 2 | Studio ▸ Laporan |
| `clickerp_wa_marketing.action_wa_approval` | 2 | WhatsApp ▸ Persetujuan Promosi |
| `clickerp_wa_hub.action_wa_binding` | 2 | WhatsApp ▸ Konfigurasi ▸ Mode Kirim per Dokumen |
| `clickerp_address.action_address_settings` | 1 | Pengaturan ▸ Mesin Alamat ▸ Pengaturan Alamat |
| `clickerp_appraisals.action_settings` | 1 | Appraisal ▸ Konfigurasi ▸ Pengaturan |
| `clickerp_approvals.action_gate` | 1 | Pengaturan ▸ ClickERP ▸ Gerbang Persetujuan |
| `clickerp_backup.action_backup` | 1 | Pengaturan ▸ Pencadangan |
| `clickerp_calibration.action_calibration_rules` | 1 | Mutu ▸ Konfigurasi ▸ Aturan Kalibrasi |
| `clickerp_cash_forecast.action_pay_schedule` | 1 | Keuangan & Akuntansi ▸ Vendor ▸ Jadwal Pembayaran |
| `product.product_category_action_form` | 1 | Inventaris ▸ Konfigurasi ▸ Produk ▸ Kategori |
| `account.action_move_journal_line` | 1 | Keuangan & Akuntansi ▸ Akuntansi ▸ Entri Jurnal |
| `clickerp_finance_control.action_finance_control` | 1 | Keuangan & Akuntansi ▸ Konfigurasi ▸ Kendali Keuangan |
| `clickerp_hcm.action_handover` | 1 | Karyawan ▸ Berkas dan Aset ▸ Serah Terima Aset |
| `clickerp_payroll.action_structure` | 1 | Payroll ▸ Konfigurasi ▸ Gaji ▸ Struktur |
| `clickerp_hcm_payroll.action_advance` | 1 | Payroll ▸ Slip Gaji ▸ Kasbon |
| `clickerp_payroll.action_salary_rule` | 1 | Payroll ▸ Konfigurasi ▸ Gaji ▸ Aturan |
| `hr_recruitment.hr_recruitment_stage_act` | 1 | Perekrutan ▸ Konfigurasi ▸ Jabatan Kerja ▸ Tahap |
| `clickerp_hcm_severance.action_severance_rule` | 1 | Payroll ▸ Konfigurasi ▸ Aturan Hak Akhir |
| `clickerp_hcm_severance.action_severance` | 1 | Karyawan ▸ Masuk dan Keluar ▸ Hak Akhir |
| `clickerp_hcm.action_my_space` | 1 | Kepegawaian Saya |
| `clickerp_helpdesk.action_stage` | 1 | Helpdesk ▸ Konfigurasi ▸ Tahap |
| `clickerp_wa_hub.action_wa_mapping` | 1 | WhatsApp ▸ Konfigurasi ▸ Pasangan Pengguna |
| `clickerp_insights.action_insight_domain` | 1 | Insights ▸ Konfigurasi ▸ Bidang dan Pemilik Proses |
| `clickerp_money_control.action_refund_contact` | 1 | Keuangan & Akuntansi ▸ Uang Masuk & Pengembalian ▸ Kontak Portal |
| `account.action_account_payments` | 1 | Keuangan & Akuntansi ▸ Pelanggan ▸ Pembayaran |
| `clickerp_payment_batch.action_batch_payment_outbound` | 1 | Keuangan & Akuntansi ▸ Vendor ▸ Pembayaran Batch |
| `clickerp_payroll_policy.action_exception` | 1 | Payroll ▸ Kehadiran ▸ Terlambat dan Tidak Hadir |
| `clickerp_payroll_policy.action_thr_wizard` | 1 | Payroll ▸ Slip Gaji ▸ Siapkan THR |
| `clickerp_payroll.action_company_holidays` | 1 | Payroll ▸ Konfigurasi ▸ Hari Libur Perusahaan |
| `clickerp_performance.action_instance` | 1 | Kinerja ▸ Pekerjaan ▸ Penjelajah SLA |
| `clickerp_petty_cash.action_petty_drawers` | 1 | Keuangan & Akuntansi ▸ Akuntansi ▸ Kas Kecil |
| `clickerp_pi_content.action_pi_product_website` | 1 | Produk Intelijen ▸ Kehadiran Digital ▸ Halaman Produk per Website |
| `clickerp_pi_content.action_pi_content_idea_wizard` | 1 | Produk Intelijen ▸ Konten ▸ Ide Konten |
| `clickerp_pi_content.action_pi_publication` | 1 | ClickPublish ▸ Konten ▸ Publikasi |
| `clickerp_pi_core.action_pi_version` | 1 | Produk Intelijen ▸ Komersial ▸ Versi Penawaran |
| `clickerp_pi_dossier.action_pi_spec_attribute` | 1 | Produk Intelijen ▸ Konfigurasi ▸ Atribut Spesifikasi |
| `clickerp_pi_core.action_pi_offer` | 1 | Produk Intelijen ▸ Komersial ▸ Penawaran Komersial |
| `clickerp_pi_sourcing.action_pi_quotation` | 1 | Produk Intelijen ▸ Sourcing ▸ Kutipan Pemasok |
| `clickerp_pi_measure.action_category_proposal` | 1 | Produk Intelijen ▸ Produk ▸ Usulkan Kategori |
| `clickerp_pi_pricing.action_pricing_profile` | 1 | Produk Intelijen ▸ Komersial ▸ Profil Harga |
| `clickerp_pi_sourcing.action_pi_supplier` | 1 | Produk Intelijen ▸ Sourcing ▸ Profil Pemasok |
| `clickerp_plm.action_eco_stage` | 1 | Manufaktur ▸ Konfigurasi ▸ PLM ▸ Tahap dan Persetujuan ECO |
| `clickerp_publish.action_policy` | 1 | ClickPublish ▸ Pengaturan |
| `clickerp_quality.action_quality_alert` | 1 | Mutu ▸ Kontrol ▸ Peringatan Mutu |
| `clickerp_rental.action_rental_equipment` | 1 | Penjualan ▸ Sewa Alat ▸ Alat dan Tarif |
| `maintenance.hr_equipment_action` | 1 | Maintenance ▸ Peralatan |
| `clickerp_sales_allocation.action_decision` | 1 | CRM ▸ Laporan ▸ Usulan Pembagian |
| `sales_team.crm_team_action_config` | 1 | CRM ▸ Konfigurasi ▸ Tim Penjualan |
| `crm.crm_lost_reason_action` | 1 | CRM ▸ Konfigurasi ▸ Alasan Gagal |
| `clickerp_hcm_commission.action_plan` | 1 | Payroll ▸ Konfigurasi ▸ Gaji ▸ Skema Komisi |
| `clickerp_sales_marketing_report.action_policy` | 1 | Laporan Penjualan ▸ Konfigurasi ▸ Pengaturan Laporan |
| `clickerp_sales_marketing_report.action_target` | 1 | Laporan Penjualan ▸ Target |
| `clickerp_serial.action_serial_skipped` | 1 | Inventaris ▸ Laporan ▸ Barang Tanpa Nomor Seri |
| `clickerp_tender_bond.action_rule` | 1 | CRM ▸ Konfigurasi ▸ Jaminan Tender |
| `clickerp_warranty.action_warranty` | 1 | Helpdesk ▸ Kartu Garansi |
| `clickerp_warranty.action_policy` | 1 | Helpdesk ▸ Konfigurasi ▸ Aturan Garansi |
| `clickerp_website_crm.action_page_report` | 1 | Website ▸ Laporan ▸ Halaman yang Berujung Permintaan |

## Rincian per modul

| Modul | Jumlah |
|---|---:|
| `clickerp_account_closing` | 2 |
| `clickerp_account_deferred` | 1 |
| `clickerp_account_followup` | 3 |
| `clickerp_address` | 1 |
| `clickerp_ai` | 3 |
| `clickerp_ai_native` | 3 |
| `clickerp_appraisals` | 1 |
| `clickerp_approvals` | 3 |
| `clickerp_backup` | 1 |
| `clickerp_bank_reconcile` | 2 |
| `clickerp_barcode` | 1 |
| `clickerp_calibration` | 1 |
| `clickerp_cash_forecast` | 1 |
| `clickerp_consignment` | 6 |
| `clickerp_currency_rate` | 4 |
| `clickerp_customer_calibration` | 3 |
| `clickerp_customer_protection` | 2 |
| `clickerp_dashboard` | 1 |
| `clickerp_documents` | 1 |
| `clickerp_dropship` | 1 |
| `clickerp_duplicate_guard` | 1 |
| `clickerp_expense_ai` | 5 |
| `clickerp_field_service` | 1 |
| `clickerp_finance_control` | 2 |
| `clickerp_hcm` | 7 |
| `clickerp_hcm_commission` | 3 |
| `clickerp_hcm_growth` | 2 |
| `clickerp_hcm_insight` | 2 |
| `clickerp_hcm_payroll` | 5 |
| `clickerp_hcm_recruit` | 1 |
| `clickerp_hcm_severance` | 7 |
| `clickerp_hcm_time` | 4 |
| `clickerp_helpdesk` | 1 |
| `clickerp_helpdesk_repair` | 1 |
| `clickerp_inquiry_chat` | 3 |
| `clickerp_insights` | 1 |
| `clickerp_invoice_ai` | 1 |
| `clickerp_l10n_id_tax` | 9 |
| `clickerp_landed_cost` | 4 |
| `clickerp_login_security` | 3 |
| `clickerp_mcp` | 7 |
| `clickerp_money_control` | 28 |
| `clickerp_order_confirm` | 4 |
| `clickerp_payment_batch` | 1 |
| `clickerp_payment_stage` | 2 |
| `clickerp_payroll_policy` | 3 |
| `clickerp_performance` | 1 |
| `clickerp_petty_cash` | 4 |
| `clickerp_pi_content` | 8 |
| `clickerp_pi_core` | 5 |
| `clickerp_pi_creative` | 1 |
| `clickerp_pi_dossier` | 4 |
| `clickerp_pi_measure` | 1 |
| `clickerp_pi_pricing` | 2 |
| `clickerp_pi_sourcing` | 7 |
| `clickerp_plm` | 2 |
| `clickerp_product_dedupe` | 1 |
| `clickerp_project` | 1 |
| `clickerp_publish` | 5 |
| `clickerp_purchase_print` | 2 |
| `clickerp_quality` | 1 |
| `clickerp_quotation` | 1 |
| `clickerp_rental` | 5 |
| `clickerp_roles` | 14 |
| `clickerp_sale_control` | 3 |
| `clickerp_sales_allocation` | 10 |
| `clickerp_sales_attribution` | 1 |
| `clickerp_sales_marketing_report` | 6 |
| `clickerp_serial` | 2 |
| `clickerp_smartfill` | 4 |
| `clickerp_studio` | 7 |
| `clickerp_tender_bond` | 1 |
| `clickerp_wa_hub` | 1 |
| `clickerp_wa_marketing` | 5 |
| `clickerp_warranty` | 2 |
| `clickerp_website_crm` | 1 |
