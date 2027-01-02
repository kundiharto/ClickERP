# Peta menu aktual

> Dibuat oleh `tools/tutorials_tool.py` dari `actual_menu_map.json`. Jangan disunting langsung. Cara mengaudit ulang: [README](../README.md#mengaudit-ulang-menu).

Dibaca dari registry menu, aksi, izin, dan tampilan pada server uji berisi semua modul, lalu dicocokkan dengan berkas sumbernya. Terlihat atau tidaknya sebuah menu diuji dengan satu pengguna contoh per paket peran pada pengaturan bawaan. Yang diperiksa adalah menu, izin, dan tombol; isi alurnya baru dijalankan untuk temuan P0 dan tiga artikel pilot.

**927 menu yang membuka layar** dari 179 modul, 840 alamat berbeda: 747 `active`, 19 `partial`, 161 `disabled`.

- `active`: tampil untuk sedikitnya satu peran pada pengaturan bawaan. `partial`: layarnya ada, tetapi sebagian fungsinya belum ada atau belum terbukti; alasannya di kolom Catatan.
- `disabled`: menunya ada di kode, tetapi tertutup oleh opsi fitur, mode pengembang, atau diarsipkan.
- Izin: salah satu grup itu cukup. Kolom Peran menghitung paket peran yang benar-benar melihat menunya, diuji dengan pengguna contoh per peran. Daftar lengkap grup, peran, tombol, dan berkas sumber ada di berkas JSON.

## Gap / Belum Tersedia

| Yang dicari | Status | Yang ada sekarang | Bukti |
|---|---|---|---|
| **sales_marketing_report** | `active` | Ada sebagai `clickerp_sales_marketing_report` (Laporan Penjualan): dasbor eksekutif, laporan tim, scorecard sales, target, dan laporan terkunci. Komisi sales belum ada. | `addons/clickerp_sales_marketing_report/views/menus.xml` |
| **work_sla_scorecard** | `active` | Ada dengan nama lain: `clickerp_performance` (Kinerja), berisi SLA, scorecard, beban kerja, dan peta hambatan. | `addons/clickerp_performance/models/sla.py`, `addons/clickerp_performance/models/scorecard.py` |
| **insight_action_engine** | `active` | Ada dengan nama lain: `clickerp_insights` (Insights), berisi rekomendasi, aturan, uji coba, tindakan yang diizinkan, dan catatan tindakan. | `addons/clickerp_insights/models/engine.py`, `addons/clickerp_insights/models/action.py` |
| **clickerp_sale_control** | `active` | Ada: standar termin, DP, dan minimum pesanan, beserta Pengajuan Syarat Khusus. Berhenti memeriksa setelah pesanan dikonfirmasi. | `addons/clickerp_sale_control/models/sale_order.py:145` |
| **Order Confirmation Gate** | `active` | Ada sebagai `clickerp_order_confirm` (Konfirmasi Order): pesanan menunggu persetujuan pelanggan sebelum dikonfirmasi, bawaannya mati. Batas harga, syarat khusus, dan pesanan dobel juga diperiksa saat konfirmasi. DP yang belum diterima dan piutang lewat tempo belum ikut diperiksa. | `addons/clickerp_order_confirm/models/sale_order.py:109`, `addons/clickerp_quotation/models/price_hold.py:173`, `addons/clickerp_duplicate_guard/models/sale_order.py:17` |
| **omni_wa_hub** | `partial` | Ada dengan nama lain: `clickerp_wa_hub` dan `clickerp_wa_marketing`. Membutuhkan OmniCRM dan belum dicoba dengan nomor nyata. | `docs/smart-whatsapp/README.md` |
| **catalog_enrichment_pipeline** | `partial` | Tidak ada jalur otomatis dengan nama ini. Yang ada: Dossier Produk, verifikasi spesifikasi, katalog, dan konten, semuanya dijalankan orang per produk. | `addons/clickerp_pi_dossier/models`, `addons/clickerp_pi_content/models` |
| **Kalibrasi berkala unit pelanggan** | `missing` | Daftar alat pelanggan per nomor seri, tanggal kalibrasi berikutnya, pengingat, dan cetak sertifikat hasil belum ada. Masa berlaku dokumen hanya di tingkat produk. | `addons/clickerp_pi_dossier/wizard/document_validity.py:20` |
| **Biaya impor ke nilai stok** | `missing` | Ongkos kirim dan bea hanya dihitung untuk harga jual, tidak dibagi ke nilai barang yang diterima. | `addons/clickerp_pi_sourcing/models/cost.py:3` |
| **Sewa alat** | `missing` | Produk sewa, jadwal kembali, deposit, dan harga per durasi belum ada. | `tutorial/alat/aplikasi.txt` |
| **Peran khusus QC dan Kalibrasi** | `missing` | Tidak ada paket peran QC. Pemeriksaan mutu dipegang peran Pembelian & Gudang, Produksi, dan Administrator. | `addons/clickerp_roles/security/roles.xml` |

## Modul tanpa menu sendiri

Bekerja di layar modul lain atau di belakang layar.

- `clickerp_bank_tax`: ClickERP — Rekonsiliasi Bank dan PPh Pelanggan
- `clickerp_barcode_quality`: ClickERP — Pemeriksaan Mutu di Barcode
- `clickerp_brand`: ClickERP — Merek
- `clickerp_doc_links`: ClickERP — Tautan Dokumen
- `clickerp_dropship`: ClickERP — Kirim Langsung dari Pemasok
- `clickerp_duplicate_guard`: ClickERP — Cegah Data Ganda
- `clickerp_expense_ai`: ClickERP — Baca Struk Pengeluaran
- `clickerp_helpdesk_repair`: ClickERP — Perbaikan dari Tiket
- `clickerp_helpdesk_stock`: ClickERP — Tiket: Barang dan Garansi
- `clickerp_invoice_ai`: ClickERP — Digitalisasi Faktur dengan AI
- `clickerp_pi_creative_inquiry`: ClickERP — PI: Jembatan Inquiry ↔ Studio Kreatif
- `clickerp_po_match`: ClickERP — Cocokkan PO Pelanggan
- `clickerp_purchase_match`: ClickERP — Pencocokan Tagihan Vendor
- `clickerp_smartfill`: ClickERP — Smart Fill (Zero-Friction Data Entry)
- `clickerp_theme`: ClickERP — Tema
- `clickerp_vault`: ClickERP — Pustaka Sandi
- `clickerp_website`: ClickERP — Situs Web

## Menu per aplikasi

### Aplikasi

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Aplikasi ▸ Aplikasi Utama | `/odoo/apps` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru, Aktifkan, Upgrade | `odoo/odoo/addons/base/views/ir_module_views.xml:149` | - |
| Aplikasi ▸ Toko Tema | `https://apps.odoo.com/apps/themes` | disabled | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | - | `odoo/odoo/addons/base/views/base_menus.xml:13` | Menunjuk alamat di luar aplikasi. |
| Aplikasi ▸ App Pihak Ketiga | `https://apps.odoo.com/apps/modules` | disabled | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | - | `odoo/odoo/addons/base/views/base_menus.xml:15` | Menunjuk alamat di luar aplikasi. |
| Import Module | `/odoo/action-base_import_module.action_view_base_module_import` | disabled | - | Baru | `odoo/addons/base_import_module/views/base_import_module_view.xml:3` | Hanya tampil dalam mode pengembang. |
| Perbarui Daftar Aplikasi | `/odoo/action-base.action_view_base_module_update` | disabled | - | Baru | `odoo/odoo/addons/base/wizard/base_module_update_views.xml:5` | Hanya tampil dalam mode pengembang. |
| Terapkan Upgrade Jadwal | `/odoo/action-base.action_view_base_module_upgrade` | disabled | - | Baru | `odoo/odoo/addons/base/wizard/base_module_upgrade_views.xml:5` | Hanya tampil dalam mode pengembang. |

### ClickPublish

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Beranda | `/odoo/action-clickerp_publish.action_home` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Segarkan, Minta Layanan, Coba lagi, Buka semua | `addons/clickerp_publish/static/src/home/home.js` | - |
| Permintaan ▸ Minta Layanan | `/odoo/action-clickerp_publish.action_service_request` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru | `addons/clickerp_publish/wizard/wizard_views.xml:3` | - |
| Permintaan ▸ Permintaan Saya | `/odoo/action-clickerp_publish.action_my_request` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Tarik Permintaan, Buka Konten, Tetapkan Rencana Tampil, Mulai Produksi | `addons/clickerp_publish/views/request_views.xml:41` | - |
| Permintaan ▸ Permintaan Layanan | `/odoo/action-clickerp_pi_creative.action_pi_creative_request` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Tarik Permintaan, Buka Konten, Tetapkan Rencana Tampil, Mulai Produksi | `addons/clickerp_pi_creative/views/request_views.xml:22` | - |
| Kalender | `/odoo/action-clickerp_publish.action_agenda` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | - | `addons/clickerp_publish/views/agenda_views.xml:14` | - |
| Materi ▸ Pustaka Aset | `/odoo/action-clickerp_pi_creative.action_pi_asset` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Minta Tanda Tangan, Buka Spreadsheet, Sisipkan Data, Tanya AI | `addons/clickerp_pi_creative/views/asset_views.xml:75` | - |
| Materi ▸ Brosur & Katalog | `/odoo/action-clickerp_pi_creative.action_pi_catalog` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Susun, Buat PDF sebagai Aset, Unduh PDF, Minta Tanda Tangan | `addons/clickerp_pi_creative/views/catalog_views.xml:3` | - |
| Konten ▸ Konten | `/odoo/action-clickerp_pi_content.action_pi_content` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Rencanakan, Mulai Menulis, Buka Isi, Ajukan | `addons/clickerp_pi_content/views/content_views.xml:18` | - |
| Konten ▸ Kalender Konten | `/odoo/action-clickerp_pi_content.action_pi_content_calendar` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Rencanakan, Mulai Menulis, Buka Isi, Ajukan, Jadwalkan | `addons/clickerp_pi_content/views/content_views.xml:72` | - |
| Konten ▸ Publikasi | `/odoo/action-clickerp_pi_content.action_pi_publication` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Salin Paket Terbit, Catat Terbit, Periksa Sekarang, Terbitkan Versi Terbaru | `addons/clickerp_pi_content/views/publication_views.xml:3` | - |
| Website ▸ Produk × Website | `/odoo/action-clickerp_publish.action_matrix` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Periksa Sekarang, Ganti Alamat | `addons/clickerp_publish/views/matrix_views.xml:3` | - |
| Website ▸ Tetapkan Rencana Tampil | `/odoo/action-clickerp_publish.action_plan` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `addons/clickerp_publish/wizard/wizard_views.xml:37` | - |
| Website ▸ Peta Kehadiran | `/odoo/action-clickerp_pi_content.action_pi_presence_map` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Semua, Tautan rusak (), Usang (), Belum tampil (), Muat ulang | `addons/clickerp_pi_content/static/src/presence/presence.js` | - |
| Website ▸ Daftar Website | `/odoo/action-clickerp_pi_content.action_pi_website` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Periksa Tautan Sekarang | `addons/clickerp_pi_content/views/website_views.xml:3` | - |
| Kesiapan Produk | `/odoo/action-clickerp_publish.action_readiness` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Buka Produk, Hitung Ulang | `addons/clickerp_publish/views/readiness_views.xml:3` | - |
| Pengaturan | `/odoo/action-clickerp_publish.action_policy` | active | Administrator ClickERP | - | `addons/clickerp_publish/views/menus.xml:34` | Aksi server: tujuannya ditentukan saat diklik. |

### Laporan Penjualan

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Dasbor Eksekutif | `/odoo/action-clickerp_sales_marketing_report.action_page_executive` | active | Manajer Penjualan, Direktur atau Pemilik, Administrator ClickERP | Kembali, Perbarui, PDF, XLSX, CSV | `addons/clickerp_sales_marketing_report/static/src/report/report.js` | - |
| Laporan Tim | `/odoo/action-clickerp_sales_marketing_report.action_page_team` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Kembali, Perbarui, PDF, XLSX, CSV | `addons/clickerp_sales_marketing_report/static/src/report/report.js` | - |
| Scorecard Sales | `/odoo/action-clickerp_sales_marketing_report.action_page_user` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Kembali, Perbarui, PDF, XLSX, CSV | `addons/clickerp_sales_marketing_report/static/src/report/report.js` | - |
| Target | `/odoo/action-clickerp_sales_marketing_report.action_target` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Isi dari Hasil Periode Lalu, Salin dari Periode Lalu | `addons/clickerp_sales_marketing_report/views/target_views.xml:21` | - |
| Laporan Terkunci | `/odoo/action-clickerp_sales_marketing_report.action_report` | active | Manajer Penjualan, Direktur atau Pemilik, Administrator ClickERP | Baru, Minta Persetujuan, Kunci Sekarang, Buka Laporan, Minta Tanda Tangan | `addons/clickerp_sales_marketing_report/views/report_views.xml:3` | - |
| Konfigurasi ▸ Pengaturan Laporan | `/odoo/action-clickerp_sales_marketing_report.action_policy` | active | Direktur atau Pemilik, Administrator ClickERP | - | `addons/clickerp_sales_marketing_report/views/menus.xml:26` | Aksi server: tujuannya ditentukan saat diklik. |
| Konfigurasi ▸ Catatan Tindakan | `/odoo/action-clickerp_sales_marketing_report.action_log` | active | Direktur atau Pemilik, Administrator ClickERP | Baru | `addons/clickerp_sales_marketing_report/views/report_views.xml:69` | - |
| Performa dan Beban | `/odoo/action-clickerp_sales_allocation.action_capacity` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | - | `addons/clickerp_sales_allocation/views/capacity_views.xml:80` | Aksi server: tujuannya ditentukan saat diklik. |
| Kontribusi ▸ Per Orang | `/odoo/action-clickerp_sales_attribution.action_contribution` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | - | `addons/clickerp_sales_attribution/views/attribution_views.xml:95` | - |
| Kontribusi ▸ Per Pesanan | `/odoo/action-clickerp_sales_attribution.action_attribution` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Setujui, Tolak, Ajukan Pembagian, Tinjau Ulang | `addons/clickerp_sales_attribution/views/attribution_views.xml:3` | - |

### Kalender

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Kalender | `/odoo/calendar` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Kirim email, Konfirmasi, Kirim SMS | `odoo/addons/calendar/views/calendar_views.xml:124` | - |
| Konfigurasi | `/odoo/calendar` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Kirim email, Konfirmasi, Kirim SMS | `odoo/addons/calendar/views/calendar_views.xml:124` | - |
| Konfigurasi ▸ Pengaturan | `/odoo/action-calendar.calendar_settings_action` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | - |
| Konfigurasi ▸ Pengingat | `/odoo/action-calendar.action_calendar_alarm` | active | Administrator ClickERP | Baru | `odoo/addons/calendar/views/calendar_views.xml:61` | - |
| Konfigurasi ▸ Label | `/odoo/action-calendar.action_calendar_event_type` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/addons/calendar/views/calendar_views.xml:5` | - |
| Konfigurasi ▸ Kalender | `/odoo/action-calendar.action_calendar_calendar` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/addons/calendar/views/calendar_calendar_views.xml:21` | - |
| Konfigurasi ▸ Lokasi Kerja | `/odoo/action-hr.hr_work_location_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/addons/hr/views/hr_work_location_views.xml:4` | - |

### Kontak

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Pengaturan Profil ▸ Jenis Hubungan | `/odoo/action-clickerp_contact_profile.action_type` | active | Manajer Penjualan, Administrator ClickERP | Baru | `addons/clickerp_contact_profile/views/config_views.xml:3` | - |
| Pengaturan Profil ▸ Peran Kontak | `/odoo/action-clickerp_contact_profile.action_role` | active | Manajer Penjualan, Administrator ClickERP | Baru | `addons/clickerp_contact_profile/views/config_views.xml:32` | - |
| Pengaturan Profil ▸ Penerima Dokumen | `/odoo/action-clickerp_contact_profile.action_recipient` | active | Manajer Penjualan, Administrator ClickERP | - | `addons/clickerp_contact_profile/views/config_views.xml:86` | Aksi server: tujuannya ditentukan saat diklik. |
| Kontak | `/odoo/contacts` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/odoo/addons/base/views/res_partner_views.xml:13` | - |
| Konfigurasi ▸ Tanda kontak | `/odoo/action-base.action_partner_category_form` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_partner_views.xml:526` | - |
| Konfigurasi ▸ Industri | `/odoo/action-base.res_partner_industry_action` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_partner_views.xml:586` | - |
| Konfigurasi ▸ Rekening Bank | `/odoo/action-base.action_res_partner_bank_account_form` | disabled | - | Baru | `odoo/odoo/addons/base/views/res_partner_bank_views.xml:61` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Lokalisasi ▸ Negara | `/odoo/action-base.action_country` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_country_views.xml:4` | - |
| Konfigurasi ▸ Lokalisasi ▸ Negara Bagian/Provinsi | `/odoo/action-base.action_country_state` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_country_state_views.xml:4` | - |
| Konfigurasi ▸ Lokalisasi ▸ Kota | `/odoo/action-base_address_extended.action_res_city_tree` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/addons/base_address_extended/views/res_city_view.xml:4` | - |
| Konfigurasi ▸ Lokalisasi ▸ Grup Negara | `/odoo/action-base.action_country_group` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_country_group_views.xml:4` | - |
| Kebersihan Duplikat ▸ Kandidat Duplikat | `/odoo/action-clickerp_partner_dedupe.action_candidates` | active | Administrator ClickERP | Baru, Bandingkan & Gabung, Tandai Bukan Duplikat, Buka kembali, Pindai Sekarang | `addons/clickerp_partner_dedupe/views/candidate_views.xml:3` | - |
| Kebersihan Duplikat ▸ Jejak Penggabungan | `/odoo/action-clickerp_partner_dedupe.action_merge_logs` | active | Administrator ClickERP | Baru | `addons/clickerp_partner_dedupe/views/candidate_views.xml:65` | - |

### Maintenance

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Dashboard | `/odoo/maintenance` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/addons/maintenance/views/maintenance_views.xml:815` | - |
| Maintenance ▸ Permintaan Maintenance | `/odoo/maintenance-requests` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru, Batal, Membuka Kembali Permintaan | `odoo/addons/maintenance/views/maintenance_views.xml:173` | - |
| Peralatan | `/odoo/equipments` | partial | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru, Serah Terima | `odoo/addons/maintenance/views/maintenance_views.xml:438` | Tidak ada tanggal jatuh tempo kalibrasi atau pengingat sebelum jatuh tempo. |
| Laporan ▸ Analisis Permintaan Maintenance | `/odoo/maintenance-requests-analysis` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Batal, Membuka Kembali Permintaan | `odoo/addons/maintenance/views/maintenance_views.xml:74` | - |
| Konfigurasi ▸ Tim Maintenance | `/odoo/maintenance-teams` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/maintenance/views/maintenance_views.xml:789` | - |
| Konfigurasi ▸ Kategori Peralatan | `/odoo/equipement-categories` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/maintenance/views/maintenance_views.xml:614` | - |
| Konfigurasi ▸ Tahapan Maintenance | `/odoo/maintenance-stages` | disabled | - | Baru | `odoo/addons/maintenance/views/maintenance_views.xml:685` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Jenis Aktivitas | `/odoo/maintenance-activity-types` | disabled | - | Baru | `odoo/addons/mail/views/mail_activity_views.xml:61` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Pengaturan | `/odoo/action-maintenance.action_maintenance_configuration` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | - |

### Knowledge

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Knowledge | `/odoo/action-clickerp_knowledge.action_article` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Favorit, Artikel Anak Baru, Gunakan Templat, Tambah ke Templat | `addons/clickerp_knowledge/views/article_views.xml:72` | - |
| Artikel | `/odoo/action-clickerp_knowledge.action_article` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Favorit, Artikel Anak Baru, Gunakan Templat, Tambah ke Templat | `addons/clickerp_knowledge/views/article_views.xml:72` | - |
| Templat | `/odoo/action-clickerp_knowledge.action_template` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Favorit, Artikel Anak Baru, Gunakan Templat, Tambah ke Templat | `addons/clickerp_knowledge/views/article_views.xml:72` | - |
| Sampah | `/odoo/action-clickerp_knowledge.action_article_trash` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Favorit, Artikel Anak Baru, Gunakan Templat, Tambah ke Templat | `addons/clickerp_knowledge/views/article_views.xml:72` | - |
| Pengaturan | `/odoo/action-clickerp_knowledge.action_knowledge_settings` | active | Administrator ClickERP | Baru, Simpan | `addons/clickerp_knowledge/views/settings_views.xml:3` | - |

### Keuangan & Akuntansi

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Dashboard | `/odoo/accounting` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru, Impor file | `odoo/addons/account/views/account_journal_dashboard_view.xml:2` | Judul aplikasi di bilah atas: Penagihan. |
| Pelanggan ▸ Konfirmasi Order | `/odoo/action-clickerp_order_confirm.action_confirmation` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru, Buka Pesanan | `addons/clickerp_order_confirm/views/confirmation_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Pelanggan ▸ Tahap Pembayaran | `/odoo/action-clickerp_payment_stage.action_stage` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru | `addons/clickerp_payment_stage/views/stage_views.xml:59` | Judul aplikasi di bilah atas: Penagihan. |
| Pelanggan ▸ Faktur | `/odoo/customer-invoices` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Minta Persetujuan, Rekam, Konfirmasi, Kirim | `odoo/addons/account/views/account_move_views.xml:667` | Judul aplikasi di bilah atas: Penagihan. |
| Pelanggan ▸ Nota Kredit | `/odoo/customer-credit-notes` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Minta Persetujuan, Rekam, Konfirmasi, Kirim | `odoo/addons/account/views/account_move_views.xml:682` | Judul aplikasi di bilah atas: Penagihan. |
| Pelanggan ▸ Pembayaran | `/odoo/customer-payments` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Minta Persetujuan, Konfirmasi, Tolak, Reset ke Draft | `odoo/addons/account/views/account_payment_view.xml:7` | Judul aplikasi di bilah atas: Penagihan. |
| Pelanggan ▸ Produk | `/odoo/customer-products` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Verifikasi Teknis, Ajukan Tinjauan, Setujui Produk, Aktifkan Produk | `odoo/addons/account/views/product_view.xml:4` | Judul aplikasi di bilah atas: Penagihan. |
| Pelanggan ▸ Pelanggan | `/odoo/customers` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru | `odoo/odoo/addons/base/views/res_partner_views.xml:13` | Judul aplikasi di bilah atas: Penagihan. |
| Pelanggan ▸ Tindak Lanjut | `/odoo/action-clickerp_account_followup.action_partner_followup` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Proses Tindak Lanjut | `addons/clickerp_account_followup/views/followup_views.xml:109` | Judul aplikasi di bilah atas: Penagihan. |
| Pelanggan ▸ Piutang Dihapus | `/odoo/action-clickerp_account_followup.action_bad_debt` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Minta Persetujuan, Pulihkan | `addons/clickerp_account_followup/views/bad_debt_views.xml:56` | Judul aplikasi di bilah atas: Penagihan. |
| Pelanggan ▸ Pembayaran Batch | `/odoo/action-clickerp_payment_batch.action_batch_payment_inbound` | active | Akuntan, Manajer Keuangan, Direktur atau Pemilik, +1 | Baru, Minta Persetujuan, Validasi, Cetak, Buat Ulang File Ekspor | `addons/clickerp_payment_batch/views/batch_views.xml:10` | Judul aplikasi di bilah atas: Penagihan. |
| Vendor ▸ Tagihan | `/odoo/vendor-bills` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Minta Persetujuan, Rekam, Konfirmasi, Kirim | `odoo/addons/account/views/account_move_views.xml:712` | Judul aplikasi di bilah atas: Penagihan. |
| Vendor ▸ Pengembalian | `/odoo/vendor-refunds` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Minta Persetujuan, Rekam, Konfirmasi, Kirim | `odoo/addons/account/views/account_move_views.xml:724` | Judul aplikasi di bilah atas: Penagihan. |
| Vendor ▸ Pembayaran | `/odoo/vendor-payments` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Minta Persetujuan, Konfirmasi, Tolak, Reset ke Draft | `odoo/addons/account/views/account_payment_view.xml:35` | Judul aplikasi di bilah atas: Penagihan. |
| Vendor ▸ Produk | `/odoo/vendor-products` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Verifikasi Teknis, Ajukan Tinjauan, Setujui Produk, Aktifkan Produk | `odoo/addons/account/views/product_view.xml:15` | Judul aplikasi di bilah atas: Penagihan. |
| Vendor ▸ Vendor | `/odoo/vendors` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru | `odoo/odoo/addons/base/views/res_partner_views.xml:13` | Judul aplikasi di bilah atas: Penagihan. |
| Vendor ▸ Pembayaran Batch | `/odoo/action-clickerp_payment_batch.action_batch_payment_outbound` | partial | Akuntan, Manajer Keuangan, Direktur atau Pemilik, +1 | Baru, Minta Persetujuan, Validasi, Cetak, Buat Ulang File Ekspor | `addons/clickerp_payment_batch/views/batch_views.xml:10` | Judul aplikasi di bilah atas: Penagihan. Berkas tersedia dalam ISO 20022 dan CSV umum; templat khusus tiap bank lokal belum ada. |
| Vendor ▸ Jadwal Pembayaran | `/odoo/jadwal-pembayaran` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Bayar | `addons/clickerp_cash_forecast/views/cash_views.xml:79` | Judul aplikasi di bilah atas: Penagihan. |
| Vendor ▸ Biaya Impor | `/odoo/action-clickerp_landed_cost.action_landed_cost` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru, Bukukan ke Stok, Isi dari Analisis Biaya, Batalkan Draf, Batalkan Pembagian | `odoo/addons/stock_landed_costs/views/stock_landed_cost_views.xml:123` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Rekap Setoran Gaji | `/odoo/action-clickerp_hcm_payroll.action_deposit` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru, Sudah Disetor, Batalkan Tanda Setor, Unduh Excel | `addons/clickerp_hcm_payroll/views/deposit_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Transaksi ▸ Jaminan Tender | `/odoo/action-clickerp_tender_bond.action_bond` | active | Akuntan, Manajer Keuangan, Direktur atau Pemilik, +1 | Baru, Nyatakan Berlaku, Sudah Dikembalikan, Perpanjang, Boleh Ditarik | `addons/clickerp_tender_bond/views/bond_views.xml:71` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Transaksi ▸ Uang Jaminan Belum Kembali | `/odoo/action-clickerp_tender_bond.action_bond_money` | active | Akuntan, Manajer Keuangan, Direktur atau Pemilik, +1 | Baru, Nyatakan Berlaku, Sudah Dikembalikan, Perpanjang, Boleh Ditarik | `addons/clickerp_tender_bond/views/bond_views.xml:82` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Transaksi ▸ Entri Jurnal | `/odoo/entries` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Minta Persetujuan, Rekam, Konfirmasi, Kirim | `odoo/addons/account/views/account_move_views.xml:508` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Transaksi ▸ Analytic Items | `/odoo/analytic-items` | disabled | - | Baru | `odoo/addons/analytic/views/analytic_line_views.xml:3` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Transaksi ▸ Impor Mutasi Bank | `/odoo/action-clickerp_bank_import.action_clickerp_bank_import` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru | `addons/clickerp_bank_import/views/bank_import_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Transaksi ▸ Temukan Transaksi Duplikat | `/odoo/action-clickerp_bank_import.action_clickerp_bank_duplicate` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru | `addons/clickerp_bank_import/views/bank_import_views.xml:89` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Transaksi ▸ Riwayat Impor Mutasi | `/odoo/action-clickerp_bank_import.action_clickerp_bank_import_batch` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru | `addons/clickerp_bank_import/views/bank_import_views.xml:58` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Transaksi ▸ Rekonsiliasi | `/odoo/action-clickerp_bank_reconcile.action_clickerp_bank_matching` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Impor file, Temukan Transaksi Duplikat, Rekonsiliasi otomatis, Rekonsiliasi transaksi, Batal | `addons/clickerp_bank_reconcile/static/src/matching.js` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Transaksi ▸ Kas Kecil | `/odoo/kas-kecil` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Catat Pengeluaran, Isi Ulang, Hitung Laci, Atur Laci | `addons/clickerp_petty_cash/views/petty_views.xml:84` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Transaksi ▸ Pengeluaran Rutin | `/odoo/action-clickerp_cash_forecast.action_cash_routine` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru | `addons/clickerp_cash_forecast/views/cash_views.xml:45` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Menutup ▸ Amankan Entri | `/odoo/action-account.action_view_account_secure_entries_wizard` | disabled | - | Baru | `odoo/addons/account/wizard/account_secure_entries_wizard.xml:4` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Aset | `/odoo/action-clickerp_account_asset.action_account_asset` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru, Konfirmasi, Hitung Penyusutan, Posting Penyusutan Jatuh Tempo, Ubah Penyusutan | `addons/clickerp_account_asset/views/account_asset_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Anggaran Analitik | `/odoo/action-clickerp_account_budget.action_budget` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru, Buka, Revisi, Hasilkan, Setel Ulang ke Draf | `addons/clickerp_account_budget/views/budget_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Akuntansi ▸ Pinjaman | `/odoo/action-clickerp_account_loan.action_loan` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +1 | Baru, Hitung, Validasi, Tutup, Setel Ulang ke Draf | `addons/clickerp_account_loan/views/loan_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Tinjauan ▸ Kontrol ▸ Log Perubahan | `/odoo/action-clickerp_change_log.action_change_log` | active | Manajer Keuangan, Auditor (hanya baca), Direktur atau Pemilik, +1 | Baru, Buka Datanya, Semua Perubahan Data Ini, Periksa Keutuhan | `addons/clickerp_change_log/views/log_views.xml:31` | Judul aplikasi di bilah atas: Penagihan. |
| Tinjauan ▸ Kontrol ▸ Item Jurnal | `/odoo/items` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru | `odoo/addons/account/views/account_move_views.xml:155` | Judul aplikasi di bilah atas: Penagihan. |
| Tinjauan ▸ Kontrol ▸ Audit Trail | `/odoo/action-account.action_account_audit_trail_report` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Baru | `odoo/addons/account/views/mail_message_views.xml:4` | Judul aplikasi di bilah atas: Penagihan. |
| Tinjauan ▸ Penutupan Buku | `/odoo/action-clickerp_account_closing.action_closing` | partial | Akuntan, Manajer Keuangan, Auditor (hanya baca), +1 | Baru, Tinjau, Kunci Bulan Ini, Periksa Ulang, Validasi | `addons/clickerp_account_closing/views/closing_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. Hanya untuk tahun buku. Tutup bulan dan layar tanggal kunci belum ada. |
| Laporan ▸ Laporan Partner ▸ Buku Besar Mitra | `/odoo/action-clickerp_account_reports.action_report_partner_ledger` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Laporan Partner ▸ Umur Piutang | `/odoo/action-clickerp_account_reports.action_report_aged_receivable` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Laporan Partner ▸ Umur Hutang | `/odoo/action-clickerp_account_reports.action_report_aged_payable` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Laporan Partner ▸ Laporan Tindak Lanjut | `/odoo/action-clickerp_account_followup.action_report_followup` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Manajemen ▸ Analisis Faktur | `/odoo/customer-invoices-analysis` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | - | `odoo/addons/account/views/account_menuitem.xml:40` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Manajemen ▸ Analisis Arus Kas | `/odoo/cashflow-analysis` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | - | `odoo/addons/account/views/account_menuitem.xml:41` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Manajemen ▸ Laporan Analitik | `/odoo/analytic-report` | active | Akuntan, Manajer Keuangan, Direktur atau Pemilik, +1 | Baru | `odoo/addons/analytic/views/analytic_line_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Manajemen ▸ Ringkasan Eksekutif | `/odoo/action-clickerp_account_reports.action_report_ringkasan` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Manajemen ▸ Laporan Anggaran | `/odoo/action-clickerp_account_budget.action_report_budget` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Manajemen ▸ Beban Dibayar di Muka | `/odoo/action-clickerp_account_deferred.action_report_deferred_expense` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Manajemen ▸ Pendapatan Diterima di Muka | `/odoo/action-clickerp_account_deferred.action_report_deferred_revenue` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Manajemen ▸ Analisis Pinjaman | `/odoo/action-clickerp_account_loan.action_loan_analysis` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | - | `addons/clickerp_account_loan/views/loan_views.xml:152` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Manajemen ▸ Prakiraan Arus Kas | `/odoo/prakiraan-arus-kas` | active | Akuntan, Manajer Keuangan, Direktur atau Pemilik, +1 | Kembalikan, Keluarkan, Tampilkan lainnya, Pengeluaran Rutin, Pengaturan | `addons/clickerp_cash_forecast/static/src/cash_forecast.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Laporan Statement ▸ Neraca | `/odoo/action-clickerp_account_reports.action_report_neraca` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Laporan Statement ▸ Laba Rugi | `/odoo/action-clickerp_account_reports.action_report_laba_rugi` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Laporan Statement ▸ Neraca Saldo | `/odoo/action-clickerp_account_reports.action_report_trial_balance` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Laporan Statement ▸ Buku Besar | `/odoo/action-clickerp_account_reports.action_report_general_ledger` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Laporan Statement ▸ Laporan Arus Kas | `/odoo/action-clickerp_account_reports_extra.action_report_cash_flow` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Laporan ▸ Laporan Statement ▸ Laporan Pajak | `/odoo/action-clickerp_account_reports_extra.action_report_tax` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Cetak, Ekspor XLSX, Analisis dengan AI, Terapkan | `addons/clickerp_account_reports/static/src/viewer.js` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Jenis Jaminan | `/odoo/action-clickerp_tender_bond.action_type` | active | Manajer Keuangan, Administrator ClickERP | Baru | `addons/clickerp_tender_bond/views/bond_views.xml:118` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Jaminan Tender | `/odoo/action-clickerp_tender_bond.action_rule` | active | Manajer Keuangan, Administrator ClickERP | - | `addons/clickerp_tender_bond/views/rule_views.xml:25` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Kendali Keuangan | `/odoo/action-clickerp_finance_control.action_finance_control` | active | Manajer Keuangan, Administrator ClickERP | - | `addons/clickerp_finance_control/views/control_views.xml:60` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Pengaturan | `/odoo/action-account.action_account_config` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi ▸ Bagan Akun | `/odoo/action-account.action_account_form` | active | Manajer Keuangan, Administrator ClickERP | Baru | `odoo/addons/account/views/account_account_views.xml:96` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi ▸ Pajak | `/odoo/taxes` | active | Manajer Keuangan, Administrator ClickERP | Baru | `odoo/addons/account/views/account_tax_views.xml:5` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi ▸ Jurnal | `/odoo/action-account.action_account_journal_form` | active | Manajer Keuangan, Administrator ClickERP | Baru, Impor file | `odoo/addons/account/views/account_journal_views.xml:5` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi ▸ Mata Uang | `/odoo/currencies` | active | Manajer Keuangan, Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_currency_views.xml:83` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi ▸ Posisi Fiskal | `/odoo/fiscal-positions` | active | Manajer Keuangan, Administrator ClickERP | Baru | `odoo/addons/account/views/partner_view.xml:101` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi ▸ Multi-Ledger | `/odoo/multi-ledger` | active | Manajer Keuangan, Administrator ClickERP | Baru | `odoo/addons/account/views/account_journal_views.xml:271` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi ▸ Kelompok Pajak | `/odoo/action-account.action_tax_group` | disabled | - | Baru | `odoo/addons/account/views/account_tax_views.xml:305` | Hanya tampil dalam mode pengembang. Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi ▸ Metode Pembulatan | `/odoo/action-account.rounding_list_action` | active | Manajer Keuangan, Administrator ClickERP | Baru | `odoo/addons/account/views/account_cash_rounding_view.xml:65` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi ▸ Model Penyusutan | `/odoo/action-clickerp_account_asset.action_account_asset_model` | active | Manajer Keuangan, Administrator ClickERP | Baru | `addons/clickerp_account_asset/views/account_asset_views.xml:149` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi ▸ Kurs Otomatis | `/odoo/action-clickerp_currency_rate.action_feed_current` | active | Manajer Keuangan, Administrator ClickERP | - | `addons/clickerp_currency_rate/views/feed_views.xml:106` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Penagihan ▸ Termin Pembayaran | `/odoo/payment-terms` | active | Manajer Keuangan, Administrator ClickERP | Baru | `odoo/addons/account/views/account_payment_term_views.xml:18` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Penagihan ▸ Incoterm | `/odoo/action-account.action_incoterms_tree` | disabled | - | Baru | `odoo/addons/account/views/account_incoterms_view.xml:5` | Hanya tampil dalam mode pengembang. Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Penagihan ▸ Kategori Produk | `/odoo/product-categories` | active | Manajer Keuangan, Administrator ClickERP | Baru, Peraturan Penyimpanan | `odoo/addons/product/views/product_category_views.xml:37` | Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi Analitik ▸ Model Distribusi Analitik | `/odoo/analytic-distribution-models` | disabled | - | Baru | `odoo/addons/analytic/views/analytic_distribution_model_views.xml:3` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi Analitik ▸ Akun Analitik | `/odoo/analytic-accounts` | disabled | - | Baru | `odoo/addons/analytic/views/analytic_account_views.xml:47` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Akuntansi Analitik ▸ Rencana Analitik | `/odoo/analytic-plans` | disabled | - | Baru | `odoo/addons/analytic/views/analytic_plan_views.xml:53` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Penagihan. |
| Konfigurasi ▸ Online Payments | `/odoo/payment-providers` | active | Administrator ClickERP | Baru | `odoo/addons/payment/views/payment_provider_views.xml:276` | Judul aplikasi di bilah atas: Penagihan. |
| Pajak Indonesia ▸ Masa PPN | `/odoo/action-clickerp_l10n_id_tax.action_tax_vat_period` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +1 | Baru, Minta Persetujuan, Hitung Ulang dari Pembukuan, Tutup Masa PPN, Buka Kembali | `addons/clickerp_l10n_id_tax/views/tax_views.xml:195` | Judul aplikasi di bilah atas: Penagihan. |
| Pajak Indonesia ▸ Faktur Pajak | `/odoo/action-clickerp_l10n_id_tax.action_tax_vat_line` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +1 | Baru, Impor Nomor dari Coretax | `addons/clickerp_l10n_id_tax/views/tax_views.xml:183` | Judul aplikasi di bilah atas: Penagihan. |
| Pajak Indonesia ▸ Faktur Pajak yang Ditarik | `/odoo/action-clickerp_l10n_id_tax.action_tax_fp_change` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +1 | Baru | `addons/clickerp_l10n_id_tax/views/fp_change_views.xml:24` | Judul aplikasi di bilah atas: Penagihan. |
| Pajak Indonesia ▸ Bukti Potong PPh | `/odoo/action-clickerp_l10n_id_tax.action_tax_withholding` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +1 | Baru, Terbitkan, Cetak PDF, Batalkan, Impor Nomor dari Coretax | `addons/clickerp_l10n_id_tax/views/tax_views.xml:100` | Judul aplikasi di bilah atas: Penagihan. |
| Pajak Indonesia ▸ Laporan PPh | `/odoo/action-clickerp_l10n_id_tax.action_tax_report_wizard` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru | `addons/clickerp_l10n_id_tax/views/tax_views.xml:286` | Judul aplikasi di bilah atas: Penagihan. |
| Pajak Indonesia ▸ Objek Pajak PPh | `/odoo/action-clickerp_l10n_id_tax.action_tax_object` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru | `addons/clickerp_l10n_id_tax/views/tax_views.xml:4` | Judul aplikasi di bilah atas: Penagihan. |
| Pajak Indonesia ▸ Konfigurasi | `/odoo/action-clickerp_l10n_id_tax.action_tax_config` | active | Manajer Keuangan, Administrator ClickERP | Baru, Isi Akun PPN dari Pajak l10n_id | `addons/clickerp_l10n_id_tax/views/tax_views.xml:87` | Judul aplikasi di bilah atas: Penagihan. |
| Pajak Indonesia ▸ Impor Nomor Coretax | `/odoo/action-clickerp_l10n_id_tax.action_number_import` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru, Isi Nomor yang Dicentang, Batalkan Impor, Impor Nomor dari Coretax | `addons/clickerp_l10n_id_tax/views/number_import_views.xml:90` | Judul aplikasi di bilah atas: Penagihan. |
| Pajak Indonesia ▸ Bukti Potong dari Pelanggan | `/odoo/action-clickerp_l10n_id_tax.action_withheld` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +1 | Baru | `addons/clickerp_l10n_id_tax/views/withheld_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Uang Masuk & Pengembalian ▸ Ringkasan | `/odoo/action-clickerp_money_control.action_summary` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | Selidiki, Coba Lagi, Hapus saringan | `addons/clickerp_money_control/static/src/summary.js` | Judul aplikasi di bilah atas: Penagihan. |
| Uang Masuk & Pengembalian ▸ Dana Belum Dikenal | `/odoo/action-clickerp_money_control.action_fund_case` | active | Akuntan, Manajer Keuangan, Direktur atau Pemilik, +1 | Baru, Jawab, Cocokkan, Buka di Rekonsiliasi, Konfirmasi Pemilik | `addons/clickerp_money_control/views/fund_case_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Uang Masuk & Pengembalian ▸ Kelebihan Bayar | `/odoo/action-clickerp_money_control.action_credit` | active | Akuntan, Manajer Keuangan, Auditor (hanya baca), +2 | - | `addons/clickerp_money_control/views/credit_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Uang Masuk & Pengembalian ▸ Pengajuan Pengembalian | `/odoo/action-clickerp_money_control.action_refund_request` | active | Akuntan, Manajer Keuangan, Direktur atau Pemilik, +1 | Baru, Hubungkan Uangnya, Pastikan Pelanggannya, Minta Persetujuan, Bayar | `addons/clickerp_money_control/views/refund_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Uang Masuk & Pengembalian ▸ Kontak Portal | `/odoo/action-clickerp_money_control.action_refund_contact` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru, Benarkan, Cabut, Undang Pelanggan | `addons/clickerp_money_control/views/refund_views.xml:167` | Judul aplikasi di bilah atas: Penagihan. |
| Uang Masuk & Pengembalian ▸ Di Luar Pengajuan | `/odoo/action-clickerp_money_control.action_outside_request` | active | Akuntan, Manajer Keuangan, Direktur atau Pemilik, +1 | Baru, Buka Dokumennya, Periksa Keutuhan | `addons/clickerp_money_control/views/event_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Uang Masuk & Pengembalian ▸ Jejak Kejadian | `/odoo/action-clickerp_money_control.action_money_event` | active | Akuntan, Manajer Keuangan, Direktur atau Pemilik, +1 | Baru, Buka Dokumennya, Periksa Keutuhan | `addons/clickerp_money_control/views/event_views.xml:3` | Judul aplikasi di bilah atas: Penagihan. |
| Uang Masuk & Pengembalian ▸ Jenis Pengembalian | `/odoo/action-clickerp_money_control.action_refund_type` | active | Manajer Keuangan, Administrator ClickERP | Baru | `addons/clickerp_money_control/views/refund_views.xml:235` | Judul aplikasi di bilah atas: Penagihan. |
| Uang Masuk & Pengembalian ▸ Aturan Persetujuan | `/odoo/action-clickerp_money_control.action_refund_rule` | active | Manajer Keuangan, Administrator ClickERP | Baru | `addons/clickerp_money_control/views/refund_views.xml:252` | Judul aplikasi di bilah atas: Penagihan. |
| Uang Masuk & Pengembalian ▸ Pengaturan | `/odoo/action-clickerp_money_control.action_setup_open` | active | Manajer Keuangan, Administrator ClickERP | - | `addons/clickerp_money_control/views/menus.xml:19` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Penagihan. |

### CRM

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Penjualan ▸ PJ Pelanggan ▸ Pergantian PJ | `/odoo/action-clickerp_customer_protection.action_transfer` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Setujui, Tolak, Tarik Pengajuan | `addons/clickerp_customer_protection/views/transfer_views.xml:43` | - |
| Penjualan ▸ PJ Pelanggan ▸ Pelanggan Terlindungi | `/odoo/action-clickerp_customer_protection.action_protection` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `addons/clickerp_customer_protection/views/protection_views.xml:3` | - |
| Penjualan ▸ PJ Pelanggan ▸ Pendampingan | `/odoo/action-clickerp_customer_protection.action_delegate` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `addons/clickerp_customer_protection/views/protection_views.xml:42` | - |
| Penjualan ▸ PJ Pelanggan ▸ PJ Perlu Ditinjau | `/odoo/action-clickerp_customer_protection.action_interim` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_partner_views.xml:13` | - |
| Penjualan ▸ PJ Pelanggan ▸ Penawaran ke Pelanggan Sales Lain | `/odoo/action-clickerp_customer_protection.action_crossed` | active | Manajer Penjualan, Administrator ClickERP | Baru, Cetak Transaksi, Batalkan Transaksi, Buat Faktur, Kirim | `odoo/addons/sale/views/sale_order_views.xml:190` | - |
| Penjualan ▸ Proyek Pasar ▸ Proyek | `/odoo/action-clickerp_market_project.action_project` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Verifikasi, Perlu Bukti Tambahan, Tolak, Ajukan Pemeriksaan | `addons/clickerp_market_project/views/project_views.xml:84` | - |
| Penjualan ▸ Proyek Pasar ▸ Kecocokan | `/odoo/action-clickerp_market_project.action_match` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `addons/clickerp_market_project/views/project_views.xml:147` | - |
| Penjualan ▸ Proyek Pasar ▸ Daftar Proyek Perusahaan | `/odoo/action-clickerp_market_project.action_board` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `addons/clickerp_market_project/views/project_views.xml:133` | - |
| Penjualan ▸ Proyek Pasar ▸ Jaminan Tender | `/odoo/action-clickerp_tender_bond.action_bond` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Nyatakan Berlaku, Sudah Dikembalikan, Perpanjang, Boleh Ditarik | `addons/clickerp_tender_bond/views/bond_views.xml:71` | - |
| Penjualan ▸ Pipeline Saya | `/odoo/crm` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Penawaran Baru, Berhasil, Konversi Menjadi Peluang, Enrich | `odoo/addons/crm/views/crm_lead_views.xml:498` | - |
| Penjualan ▸ Aktivitas Saya | `/odoo/action-crm.crm_lead_action_my_activities` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Penawaran Baru, Berhasil, Konversi Menjadi Peluang, Enrich | `odoo/addons/crm/views/crm_lead_views.xml:801` | - |
| Penjualan ▸ Tim | `/odoo/action-sales_team.crm_team_action_pipeline` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Tugaskan Lead | `odoo/addons/sales_team/views/crm_team_views.xml:127` | - |
| Penjualan ▸ Pelanggan | `/odoo/action-base.action_partner_form` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru | `odoo/odoo/addons/base/views/res_partner_views.xml:13` | - |
| Penjualan ▸ Penawaran Saya | `/odoo/action-sale.action_quotations` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Cetak Transaksi, Batalkan Transaksi, Buat Faktur, Kirim | `odoo/addons/sale/views/sale_order_views.xml:223` | - |
| Lead | `/odoo/action-crm.crm_lead_all_leads` | disabled | - | Baru, Penawaran Baru, Berhasil, Konversi Menjadi Peluang, Enrich | `odoo/addons/crm/views/crm_lead_views.xml:315` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Laporan ▸ Usulan Pembagian | `/odoo/action-clickerp_sales_allocation.action_decision` | active | Manajer Penjualan, Administrator ClickERP | Baru, Serahkan ke Usulannya, Biarkan, Buat Aturan Khusus, Buka Aturan Khususnya | `addons/clickerp_sales_allocation/views/allocation_views.xml:3` | - |
| Laporan ▸ Perbandingan Pembagian | `/odoo/action-clickerp_sales_allocation.action_compare` | active | Manajer Penjualan, Administrator ClickERP | - | `addons/clickerp_sales_allocation/views/allocation_views.xml:80` | - |
| Laporan ▸ Simulasi Pembagian | `/odoo/action-clickerp_sales_allocation.action_simulation` | active | Manajer Penjualan, Administrator ClickERP | Baru, Jalankan, Jadikan Aturan yang Berlaku, Bandingkan Beberapa Susunan | `addons/clickerp_sales_allocation/views/allocation_views.xml:98` | - |
| Laporan ▸ Prakiraan | `/odoo/action-crm.crm_lead_action_forecast` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Penawaran Baru, Berhasil, Konversi Menjadi Peluang, Enrich | `odoo/addons/crm/views/crm_lead_views.xml:565` | - |
| Laporan ▸ Pipeline | `/odoo/action-crm.crm_opportunity_report_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Penawaran Baru, Berhasil, Konversi Menjadi Peluang, Enrich, Pulihkan | `odoo/addons/crm/views/crm_lead_views.xml:3` | - |
| Laporan ▸ Lead | `/odoo/action-crm.crm_opportunity_report_action_lead` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Penawaran Baru, Berhasil, Konversi Menjadi Peluang, Enrich, Pulihkan | `odoo/addons/crm/views/crm_lead_views.xml:3` | - |
| Laporan ▸ Aktivitas | `/odoo/action-crm.crm_activity_report_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | - | `odoo/addons/crm/report/crm_activity_report_views.xml:26` | - |
| Laporan ▸ Riwayat PJ | `/odoo/action-clickerp_ownership.action_ownership_history` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru | `addons/clickerp_ownership/views/ownership_views.xml:82` | - |
| Konfigurasi | `/odoo/crm` | active | Manajer Penjualan, Administrator ClickERP | Baru, Penawaran Baru, Berhasil, Konversi Menjadi Peluang, Enrich | `odoo/addons/crm/views/crm_lead_views.xml:498` | - |
| Konfigurasi ▸ Proyek Pasar | `/odoo/action-clickerp_market_project.action_rule` | active | Manajer Penjualan, Administrator ClickERP | - | `addons/clickerp_market_project/views/rule_views.xml:23` | Aksi server: tujuannya ditentukan saat diklik. |
| Konfigurasi ▸ Performa dan Beban Sales | `/odoo/action-clickerp_sales_allocation.action_policy` | active | Manajer Penjualan, Administrator ClickERP | - | `addons/clickerp_sales_allocation/views/policy_views.xml:47` | Aksi server: tujuannya ditentukan saat diklik. |
| Konfigurasi ▸ Aturan Khusus Pembagian | `/odoo/action-clickerp_sales_allocation.action_rule` | active | Manajer Penjualan, Administrator ClickERP | Baru | `addons/clickerp_sales_allocation/views/allocation_views.xml:136` | - |
| Konfigurasi ▸ Kontribusi Penjualan | `/odoo/action-clickerp_sales_attribution.action_policy` | active | Manajer Penjualan, Administrator ClickERP | - | `addons/clickerp_sales_attribution/views/policy_views.xml:24` | Aksi server: tujuannya ditentukan saat diklik. |
| Konfigurasi ▸ Jenis Jaminan | `/odoo/action-clickerp_tender_bond.action_type` | active | Manajer Penjualan, Administrator ClickERP | Baru | `addons/clickerp_tender_bond/views/bond_views.xml:118` | - |
| Konfigurasi ▸ Jaminan Tender | `/odoo/action-clickerp_tender_bond.action_rule` | active | Manajer Penjualan, Administrator ClickERP | - | `addons/clickerp_tender_bond/views/rule_views.xml:24` | Aksi server: tujuannya ditentukan saat diklik. |
| Konfigurasi ▸ Pengaturan | `/odoo/action-crm.crm_config_settings_action` | active | Administrator ClickERP | Baru | `odoo/addons/crm/views/res_config_settings_views.xml:4` | - |
| Konfigurasi ▸ Tim Penjualan | `/odoo/action-sales_team.crm_team_action_config` | active | Manajer Penjualan, Administrator ClickERP | Baru, Tugaskan Lead | `odoo/addons/sales_team/views/crm_team_views.xml:95` | - |
| Konfigurasi ▸ Anggota Tim | `/odoo/action-sales_team.crm_team_member_action` | disabled | - | Baru | `odoo/addons/sales_team/views/crm_team_member_views.xml:43` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Aktivitas ▸ Jenis Aktivitas | `/odoo/action-sales_team.mail_activity_type_action_config_sales` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/addons/mail/views/mail_activity_views.xml:61` | - |
| Konfigurasi ▸ Aktivitas ▸ Rencana Aktivitas | `/odoo/action-crm.mail_activity_plan_action_lead` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/addons/mail/views/mail_activity_plan_views.xml:17` | - |
| Konfigurasi ▸ Rencana Berulang | `/odoo/action-crm.crm_recurring_plan_action` | disabled | - | Baru | `odoo/addons/crm/views/crm_recurring_plan_views.xml:4` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Pipeline ▸ Tahap | `/odoo/action-crm.crm_stage_action` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/addons/crm/views/crm_stage_views.xml:18` | - |
| Konfigurasi ▸ Pipeline ▸ Label | `/odoo/action-sales_team.sales_team_crm_tag_action` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/addons/sales_team/views/crm_tag_views.xml:28` | - |
| Konfigurasi ▸ Pipeline ▸ Alasan Gagal | `/odoo/action-crm.crm_lost_reason_action` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/addons/crm/views/crm_lost_reason_views.xml:45` | - |
| Konfigurasi ▸ Pembuatan Lead ▸ Permintaan Lead Mining | `/odoo/action-crm_iap_mine.crm_iap_lead_mining_request_action` | active | Manajer Penjualan, Administrator ClickERP | Baru, Menyerahkan, Ulangi | `odoo/addons/crm_iap_mine/views/crm_iap_lead_mining_request_views.xml:111` | - |

### Karyawan

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Wawasan ▸ Lima Hal Minggu Ini | `/odoo/action-clickerp_hcm_insight.action_brief` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Buka Datanya, Saya Kerjakan, Selesai, Lewati | `addons/clickerp_hcm_insight/views/brief_views.xml:3` | - |
| Wawasan ▸ Survei Karyawan | `/odoo/action-clickerp_hcm_insight.action_pulse` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Buka Survei, Tutup Survei | `addons/clickerp_hcm_insight/views/pulse_views.xml:3` | - |
| Wawasan ▸ Simulasi Tim | `/odoo/action-clickerp_hcm_insight.action_scenario` | active | Manajer SDM, Administrator ClickERP | Baru, Ajukan, Setujui, Tolak, Siapkan Permintaan | `addons/clickerp_hcm_insight/views/scenario_views.xml:3` | - |
| Manajemen | `/odoo/employees` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Undang, Perjalanan, Rencana Peluncuran | `odoo/addons/hr/views/hr_employee_views.xml:616` | - |
| Direktori | `/odoo/action-hr.hr_employee_public_action` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru | `odoo/addons/hr/views/hr_employee_public_views.xml:166` | - |
| Laporan ▸ Inventaris Ketrampilan | `/odoo/action-hr_skills.hr_employee_skill_report_action` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_skills/report/hr_employee_skill_report_views.xml:28` | - |
| Departemen | `/odoo/departments` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru | `odoo/addons/hr/views/hr_department_views.xml:75` | - |
| Konfigurasi ▸ Karyawan ▸ Onboarding / Offboarding | `/odoo/action-hr.mail_activity_plan_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/mail/views/mail_activity_plan_views.xml:17` | - |
| Konfigurasi ▸ Karyawan ▸ Tipe Karyawan | `/odoo/action-hr.hr_contract_type_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr/views/hr_employee_type_views.xml:4` | - |
| Konfigurasi ▸ Karyawan ▸ Lokasi Kerja | `/odoo/action-hr.hr_work_location_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr/views/hr_work_location_views.xml:4` | - |
| Konfigurasi ▸ Karyawan ▸ Alasan Resign | `/odoo/action-hr.hr_departure_reason_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr/views/hr_departure_reason_views.xml:4` | - |
| Konfigurasi ▸ Karyawan ▸ Label | `/odoo/action-hr.open_view_categ_form` | disabled | - | Baru | `odoo/addons/hr/views/hr_employee_category_views.xml:17` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Karyawan ▸ Tipe-Tipe Ketrampilan | `/odoo/action-hr_skills.hr_skill_type_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_skills/views/hr_views.xml:484` | - |
| Konfigurasi ▸ Karyawan ▸ Jenis Dokumen | `/odoo/action-clickerp_hcm.action_document_type` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_hcm/views/document_views.xml:60` | - |
| Konfigurasi ▸ Manajemen Waktu ▸ Jadwal Kerja | `/odoo/action-resource.action_resource_calendar_form` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/resource/views/resource_calendar_views.xml:87` | - |
| Konfigurasi ▸ Manajemen Waktu ▸ Time Types | `/odoo/action-hr_work_entry.hr_work_entry_type_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_work_entry/views/hr_work_entry_type_views.xml:33` | - |
| Konfigurasi ▸ Perekrutan ▸ Jabatan Kerja | `/odoo/action-hr.action_hr_job` | active | Manajer SDM, Administrator ClickERP | Baru, Matching Talents | `odoo/addons/hr/views/hr_job_views.xml:50` | - |
| Konfigurasi ▸ Perekrutan ▸ Templat Kontrak | `/odoo/action-hr.action_hr_contract_templates` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr/views/hr_contract_template_views.xml:60` | - |
| Konfigurasi ▸ Pengaturan | `/odoo/action-hr.hr_config_settings_action` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | - |
| Konfigurasi ▸ Tantangan ▸ Lencana | `/odoo/badges` | active | Manajer SDM, Administrator ClickERP | Baru, Hibah Badge ini | `odoo/addons/gamification/views/gamification_badge_views.xml:113` | - |
| Konfigurasi ▸ Tantangan ▸ Tantangan | `/odoo/action-hr_gamification.challenge_list_action2` | active | Manajer SDM, Administrator ClickERP | Baru, Mulai Tantangan, Segarkan Tantangan, Kirimkan Laporan | `odoo/addons/gamification/views/gamification_challenge_views.xml:126` | - |
| Konfigurasi ▸ Tantangan ▸ Gol Riwayat | `/odoo/action-hr_gamification.goals_menu_groupby_action2` | active | Manajer SDM, Administrator ClickERP | Baru, Mulai tujuan, Tujuan Tercapai, Tujuan Gagal, Atur ulang Penyelesaian | `odoo/addons/gamification/views/gamification_goal_views.xml:35` | - |
| Konfigurasi ▸ Resume ▸ Bagian | `/odoo/action-hr_skills.hr_resume_type_action` | disabled | - | Baru | `odoo/addons/hr_skills/views/hr_views.xml:226` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Kebijakan SDM | `/odoo/action-clickerp_hcm.action_policy` | active | Manajer SDM, Administrator ClickERP | - | `addons/clickerp_hcm/views/menus.xml:17` | Aksi server: tujuannya ditentukan saat diklik. |
| Konfigurasi ▸ Panduan Pengaturan | `/odoo/action-clickerp_hcm.action_policy_setup` | active | Manajer SDM, Administrator ClickERP | - | `addons/clickerp_hcm/views/menus.xml:18` | Aksi server: tujuannya ditentukan saat diklik. |
| Keahlian dan Pelatihan ▸ Peta Keahlian | `/odoo/action-clickerp_hcm_growth.action_skill` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Siapkan Pelatihan, Orangnya | `addons/clickerp_hcm_growth/views/skill_views.xml:3` | - |
| Keahlian dan Pelatihan ▸ Pelatihan | `/odoo/action-clickerp_hcm_growth.action_training` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Rencanakan, Selesai, Batalkan | `addons/clickerp_hcm_growth/views/training_views.xml:3` | - |
| Keahlian dan Pelatihan ▸ Sertifikasi | `/odoo/action-hr_skills.action_server_hr_employee_skill_certification` | active | Staf SDM, Manajer SDM, Administrator ClickERP | - | `odoo/addons/hr_skills/views/hr_views.xml:617` | Aksi server: tujuannya ditentukan saat diklik. |
| Keahlian dan Pelatihan ▸ Melatih Peserta | `/odoo/action-hr_skills.hr_resume_lines_training_action` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_skills/views/hr_views.xml:244` | - |
| Masuk dan Keluar ▸ Hak Akhir | `/odoo/action-clickerp_hcm_severance.action_severance` | active | Manajer SDM, Administrator ClickERP | Baru, Minta Persetujuan, Ajukan, Cetak Rincian, Hitung Ulang | `addons/clickerp_hcm_severance/views/severance_views.xml:54` | - |
| Masuk dan Keluar ▸ Masuk Kerja | `/odoo/action-clickerp_hcm.action_onboarding` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Selesaikan, Batalkan, Buka Lagi | `addons/clickerp_hcm/views/onboarding_views.xml:41` | - |
| Masuk dan Keluar ▸ Keluar Kerja | `/odoo/action-clickerp_hcm.action_offboarding` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Lanjut, Jadwalkan Keluar, Alihkan dan Selesaikan, Kembali | `addons/clickerp_hcm/views/offboarding_views.xml:59` | - |
| Berkas dan Aset ▸ Penghargaan dan Peringatan | `/odoo/action-clickerp_hcm_growth.action_note` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_hcm_growth/views/journey_views.xml:22` | - |
| Berkas dan Aset ▸ Dokumen | `/odoo/action-clickerp_hcm.action_document` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Perbarui, Buka Berkas | `addons/clickerp_hcm/views/document_views.xml:29` | - |
| Berkas dan Aset ▸ Serah Terima Aset | `/odoo/action-clickerp_hcm.action_handover` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Catat Kembali, Lepas Kewajiban | `addons/clickerp_hcm/views/asset_views.xml:30` | - |
| Berkas dan Aset ▸ Perubahan Rekening | `/odoo/action-clickerp_hcm.action_bank_change` | active | Manajer Keuangan, Staf SDM, Manajer SDM, +1 | Baru, Ajukan, Setujui, Tolak | `addons/clickerp_hcm/views/bank_change_views.xml:37` | - |
| Berkas dan Aset ▸ Jejak Akses | `/odoo/action-clickerp_hcm.action_audit` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_hcm/views/audit_views.xml:3` | - |

### Email Marketing

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Surat | `/odoo/email-marketing` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Gunakan, Kirim, Kirim Sekarang, Jadwal | `odoo/addons/mass_mailing/views/mailing_mailing_views.xml:33` | - |
| Penerima ▸ Milis | `/odoo/mailing-lists` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Impor Kontak, Gabung | `odoo/addons/mass_mailing/views/mailing_list_views.xml:130` | - |
| Penerima ▸ Kontak-Kontak Email | `/odoo/action-mass_mailing.action_view_mass_mailing_contacts` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Tempel, Unggah, Tambahkan ke List, Impor | `odoo/addons/mass_mailing/views/mailing_contact_views.xml:43` | - |
| Penerima ▸ Daftar Dinamis | `/odoo/action-mass_mailing.mailing_filter_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `odoo/addons/mass_mailing/views/mailing_filter_views.xml:35` | - |
| Template | `/odoo/action-mass_mailing.mailing_mailing_action_templates` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Gunakan, Kirim, Kirim Sekarang, Jadwal | `odoo/addons/mass_mailing/views/mailing_mailing_views.xml:566` | - |
| Kampanye | `/odoo/action-mass_mailing.action_view_utm_campaigns` | disabled | - | Baru, Email Baru, New SMS | `odoo/addons/utm/views/utm_campaign_views.xml:85` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Laporan ▸ Analisis Mailing | `/odoo/action-mass_mailing.mailing_trace_report_action_mail` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | - | `odoo/addons/mass_mailing/report/mailing_trace_report_views.xml:3` | - |
| Laporan ▸ Opt-Out Laporan | `/odoo/action-mass_mailing.mailing_subscription_action_report_optout` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | - | `odoo/addons/mass_mailing/views/mailing_subscription_views.xml:3` | - |
| Konfigurasi ▸ Pengaturan | `/odoo/action-mass_mailing.action_mass_mailing_configuration` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | - |
| Konfigurasi ▸ Tahap-Tahap Kampanye | `/odoo/action-utm.action_view_utm_stage` | disabled | - | Baru | `odoo/addons/utm/views/utm_stage_views.xml:13` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Tag Kampanye | `/odoo/action-utm.action_view_utm_tag` | disabled | - | Baru | `odoo/addons/utm/views/utm_tag_views.xml:3` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Pelacak Link | `/odoo/action-link_tracker.link_tracker_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Download QR Code, Kunjungi Halaman | `odoo/addons/link_tracker/views/link_tracker_views.xml:73` | - |
| Konfigurasi ▸ Alamat-Alamat Email yang di-Blacklist | `/odoo/action-mail.mail_blacklist_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Hapus dari blacklist, Blacklist | `odoo/addons/mail/views/mail_blacklist_views.xml:3` | - |
| Konfigurasi ▸ Alasan Optout | `/odoo/action-mass_mailing.mailing_subscription_optout_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `odoo/addons/mass_mailing/views/mailing_subscription_optout_views.xml:19` | - |

### Proyek

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Project | `/odoo/project` | active | Agen Layanan Pelanggan, Manajer Layanan, Administrator ClickERP | Baru | `odoo/addons/project/views/project_project_views.xml:607` | Judul aplikasi di bilah atas: Project. |
| Project | `/odoo/action-project.open_view_project_all_group_stage` | disabled | - | Baru | `odoo/addons/project/views/project_project_views.xml:640` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Project. |
| Tugas ▸ Tugas Saya | `/odoo/my-tasks` | active | Agen Layanan Pelanggan, Manajer Layanan, Administrator ClickERP | Baru, Mulai Timer, Hentikan Timer, Navigasi, Tandai Selesai | `odoo/addons/project/views/project_task_views.xml:992` | Judul aplikasi di bilah atas: Project. |
| Tugas ▸ Semua Tugas | `/odoo/all-tasks` | active | Agen Layanan Pelanggan, Manajer Layanan, Administrator ClickERP | Baru, Mulai Timer, Hentikan Timer, Navigasi, Tandai Selesai | `odoo/addons/project/views/project_task_views.xml:1041` | Judul aplikasi di bilah atas: Project. |
| Laporan ▸ Forecast Margins | `/odoo/project-projected-margins` | active | Administrator ClickERP | Baru | `odoo/addons/sale_margin/report/sale_report_views.xml:4` | Judul aplikasi di bilah atas: Project. |
| Laporan ▸ Analisis Tugas | `/odoo/tasks-analysis` | active | Manajer Layanan, Administrator ClickERP | - | `odoo/addons/project/views/project_menus.xml:49` | Judul aplikasi di bilah atas: Project. |
| Laporan ▸ Rating Pelanggan | `/odoo/task-ratings` | active | Manajer Layanan, Administrator ClickERP | Baru | `odoo/addons/rating/views/rating_rating_views.xml:72` | Judul aplikasi di bilah atas: Project. |
| Laporan ▸ Margins | `/odoo/project-actual-margins` | active | Manajer Layanan, Administrator ClickERP | - | `odoo/addons/analytic/views/analytic_line_views.xml:70` | Judul aplikasi di bilah atas: Project. |
| Konfigurasi ▸ Pengaturan | `/odoo/action-project.project_config_settings_action` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | Judul aplikasi di bilah atas: Project. |
| Konfigurasi ▸ Project | `/odoo/action-project.open_view_project_all_config_group_stage` | disabled | - | Baru | `odoo/addons/project/views/project_project_views.xml:354` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Project. |
| Konfigurasi ▸ Project | `/odoo/project-configuration` | active | Manajer Layanan, Administrator ClickERP | Baru | `odoo/addons/project/views/project_project_views.xml:338` | Judul aplikasi di bilah atas: Project. |
| Konfigurasi ▸ Template Project | `/odoo/project-template` | active | Manajer Layanan, Administrator ClickERP | Baru | `odoo/addons/project/views/project_project_views.xml:842` | Judul aplikasi di bilah atas: Project. |
| Konfigurasi ▸ Peran Project | `/odoo/action-project.project_roles_action` | active | Manajer Layanan, Administrator ClickERP | Baru | `odoo/addons/project/views/project_role_views.xml:3` | Judul aplikasi di bilah atas: Project. |
| Konfigurasi ▸ Tahap Project | `/odoo/project-stages` | active | Manajer Layanan, Administrator ClickERP | Baru | `odoo/addons/project/views/project_project_stage_views.xml:3` | Judul aplikasi di bilah atas: Project. |
| Konfigurasi ▸ Tahap Tugas | `/odoo/task-stages` | disabled | - | Baru | `odoo/addons/project/views/project_task_type_views.xml:78` | Hanya tampil dalam mode pengembang. Judul aplikasi di bilah atas: Project. |
| Konfigurasi ▸ Label | `/odoo/task-tags` | active | Manajer Layanan, Administrator ClickERP | Baru | `odoo/addons/project/views/project_tags_views.xml:28` | Judul aplikasi di bilah atas: Project. |
| Konfigurasi ▸ Jenis Aktivitas | `/odoo/project-activity-types` | active | Manajer Layanan, Administrator ClickERP | Baru | `odoo/addons/mail/views/mail_activity_views.xml:61` | Judul aplikasi di bilah atas: Project. |
| Konfigurasi ▸ Rencana Aktivitas | `/odoo/project-activity-plans` | active | Manajer Layanan, Administrator ClickERP | Baru | `odoo/addons/mail/views/mail_activity_plan_views.xml:17` | Judul aplikasi di bilah atas: Project. |

### Analitik

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Analitik | `/odoo/dashboards` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Open sidebar, Close sidebar | `odoo/addons/spreadsheet_dashboard/static/src/bundle/dashboard_action/dashboard_action.js` | Judul aplikasi di bilah atas: Dashboard. |
| Dashboard | `/odoo/dashboards` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Open sidebar, Close sidebar | `odoo/addons/spreadsheet_dashboard/static/src/bundle/dashboard_action/dashboard_action.js` | Judul aplikasi di bilah atas: Dashboard. |
| Konfigurasi ▸ Dashboard | `/odoo/action-spreadsheet_dashboard.spreadsheet_dashboard_action_configuration_dashboards` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/addons/spreadsheet_dashboard/views/spreadsheet_dashboard_views.xml:4` | Judul aplikasi di bilah atas: Dashboard. |
| Konfigurasi ▸ Bagian | `/odoo/action-spreadsheet_dashboard.spreadsheet_dashboard_group_action_configuration_sections` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/addons/spreadsheet_dashboard/views/spreadsheet_dashboard_views.xml:34` | Judul aplikasi di bilah atas: Dashboard. |
| Konfigurasi ▸ Share links | `/odoo/action-spreadsheet_dashboard.spreadsheet_dashboard_share_action_configuration_share_links` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/addons/spreadsheet_dashboard/views/spreadsheet_dashboard_views.xml:84` | Judul aplikasi di bilah atas: Dashboard. |

### Inventaris

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Operasi ▸ Sewa Alat | `/odoo/sewa` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +2 | Baru, Serahkan, Terima Kembali, Tagihkan Hari Tambahan, Tidak Ditagih | `addons/clickerp_rental/views/rental_views.xml:68` | - |
| Operasi ▸ Transfer ▸ Pinjaman Demo | `/odoo/action-clickerp_demo_loan.action_loan` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +2 | Baru, Siapkan, Unit Kembali, Jadi Dibeli, Cetak Tanda Terima | `addons/clickerp_demo_loan/views/loan_views.xml:38` | - |
| Operasi ▸ Transfer ▸ Titipan ke Pelanggan | `/odoo/action-clickerp_consignment.action_note` | partial | - | Baru, Siapkan Transfer, Buat Pesanan, Batalkan | `addons/clickerp_consignment/views/point_views.xml:81` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Menunya tampil setelah arahnya dinyalakan di Pengaturan ▸ Inventaris ▸ Titip Jual. |
| Operasi ▸ Transfer ▸ Packing List | `/odoo/action-clickerp_order_supply.action_packing_list` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +2 | Baru, Terima Barang, Ubah Isi, Biaya Impor, Cetak | `addons/clickerp_order_supply/views/packing_views.xml:11` | - |
| Operasi ▸ Transfer ▸ Penerimaan | `/odoo/action-stock.method_action_picking_tree_incoming` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +3 | - | `odoo/addons/stock/views/stock_picking_views.xml:653` | Aksi server: tujuannya ditentukan saat diklik. |
| Operasi ▸ Transfer ▸ Pengiriman | `/odoo/action-stock.method_action_picking_tree_outgoing` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +3 | - | `odoo/addons/stock/views/stock_picking_views.xml:656` | Aksi server: tujuannya ditentukan saat diklik. |
| Operasi ▸ Transfer ▸ Internal | `/odoo/action-stock.method_action_picking_tree_internal` | disabled | - | - | `odoo/addons/stock/views/stock_picking_views.xml:659` | Aksi server: tujuannya ditentukan saat diklik. Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Operasi ▸ Transfer ▸ Manufaktur | `/odoo/manufacturings` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +2 | Baru, Selesaikan Produksi, Konfirmasi, Rencana, Batalkan rencana | `odoo/addons/mrp/views/mrp_production_views.xml:40` | - |
| Operasi ▸ Transfer ▸ Dropship | `/odoo/dropships` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +2 | Baru, Tandai sebagai To Do, Reservasi, Validasi, Cetak | `odoo/addons/stock/views/stock_picking_views.xml:66` | - |
| Operasi ▸ Penyesuaian ▸ Inventaris Fisik | `/odoo/physical-inventory` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +3 | - | `odoo/addons/stock/views/stock_quant_views.xml:362` | Aksi server: tujuannya ditentukan saat diklik. |
| Operasi ▸ Penyesuaian ▸ Pembuangan | `/odoo/action-stock.stock_scrapped_moves_action` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +3 | Baru, Konfirmasi | `odoo/addons/stock/views/stock_move_views.xml:408` | - |
| Operasi ▸ Pengadaan ▸ Replenishment | `/odoo/replenishment` | active | Manajer Pembelian & Gudang, Manajer Produksi, Administrator ClickERP | - | `odoo/addons/stock/views/stock_orderpoint_views.xml:227` | Aksi server: tujuannya ditentukan saat diklik. |
| Operasi ▸ Pengadaan ▸ Referensi | `/odoo/action-stock.action_stock_reference` | disabled | - | Baru | `odoo/addons/stock/views/stock_reference_views.xml:32` | Hanya tampil dalam mode pengembang. |
| Operasi ▸ Pekerjaan ▸ Transfer Batch | `/odoo/batch-transfers` | disabled | - | Baru, Konfirmasi, Validasi, Reservasi, Cetak | `odoo/addons/stock/views/stock_picking_batch_views.xml:99` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Operasi ▸ Pengadaan: jalankan penjadwal | `/odoo/action-stock.ir_cron_scheduler_action_ir_actions_server` | disabled | - | - | `odoo/addons/stock/views/stock_rule_views.xml:119` | Aksi server: tujuannya ditentukan saat diklik. Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Manajemen Gudang ▸ Peraturan Penyimpanan | `/odoo/action-stock.action_putaway_tree` | disabled | - | Baru | `odoo/addons/stock/views/product_strategy_views.xml:3` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Manajemen Gudang ▸ Gudang | `/odoo/action-stock.action_warehouse_form` | active | Manajer Pembelian & Gudang, Manajer Produksi, Administrator ClickERP | Baru, Rute, Lokasi | `odoo/addons/stock/views/stock_warehouse_views.xml:89` | - |
| Konfigurasi ▸ Manajemen Gudang ▸ Tipe operasi | `/odoo/action-stock.action_picking_type_list` | active | Manajer Pembelian & Gudang, Manajer Produksi, Administrator ClickERP | Baru | `odoo/addons/stock/views/stock_picking_type_views.xml:58` | - |
| Konfigurasi ▸ Manajemen Gudang ▸ Lokasi | `/odoo/action-stock.action_location_form` | disabled | - | Baru, Peraturan Penyimpanan, Produk | `odoo/addons/stock/views/stock_location_views.xml:101` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Manajemen Gudang ▸ Rute | `/odoo/action-stock.action_routes_form` | disabled | - | Baru | `odoo/addons/stock/views/stock_location_views.xml:175` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Manajemen Gudang ▸ Kategori Storage | `/odoo/action-stock.action_storage_category` | disabled | - | Baru, Lokasi | `odoo/addons/stock/views/stock_storage_category_views.xml:53` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Manajemen Gudang ▸ Aturan | `/odoo/action-stock.action_rules_form` | disabled | - | Baru | `odoo/addons/stock/views/stock_rule_views.xml:23` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Produk ▸ Tatanama Barcode | `/odoo/action-barcodes.action_barcode_nomenclature_form` | disabled | - | Baru | `odoo/addons/barcodes/views/barcodes_view.xml:43` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Produk ▸ Kategori | `/odoo/product-categories` | active | Manajer Pembelian & Gudang, Manajer Produksi, Administrator ClickERP | Baru, Peraturan Penyimpanan | `odoo/addons/product/views/product_category_views.xml:37` | - |
| Konfigurasi ▸ Produk ▸ Atribut | `/odoo/attributes` | disabled | - | Baru | `odoo/addons/product/views/product_attribute_views.xml:3` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Produk ▸ Unit & Pemaketan | `/odoo/action-uom.uom_uom_action_list` | disabled | - | Baru | `odoo/addons/uom/views/uom_uom_views.xml:3` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Pengaturan | `/odoo/action-stock.action_stock_config_settings` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | - |
| Konfigurasi ▸ Pengiriman ▸ Tipe-Tipe Paket | `/odoo/action-stock.action_package_type_view` | disabled | - | Baru | `odoo/addons/stock/views/stock_package_type_view.xml:70` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Nomor Seri | `/odoo/action-clickerp_serial.action_serial_policy` | active | Manajer Pembelian & Gudang, Manajer Produksi, Administrator ClickERP | - | `addons/clickerp_serial/views/policy_views.xml:57` | Aksi server: tujuannya ditentukan saat diklik. |
| Produk ▸ Nomor Seri / Lot | `/odoo/lots` | disabled | - | Baru | `odoo/addons/stock/views/stock_lot_views.xml:75` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Produk ▸ Produk | `/odoo/action-stock.product_template_action_product` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +3 | Baru, Verifikasi Teknis, Ajukan Tinjauan, Setujui Produk, Aktifkan Produk | `odoo/addons/product/views/product_template_views.xml:132` | - |
| Produk ▸ Kemasan | `/odoo/action-stock.action_package_view` | disabled | - | Baru, Bongkar, Transfer Kemasan | `odoo/addons/stock/views/stock_package_views.xml:80` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Laporan ▸ Stok per Lokasi | `/odoo/stock-locations` | disabled | - | - | `odoo/addons/stock/views/stock_quant_views.xml:363` | Aksi server: tujuannya ditentukan saat diklik. Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Laporan ▸ Riwayat Pergerakan | `/odoo/moves-history` | active | Manajer Pembelian & Gudang, Manajer Produksi, Direktur atau Pemilik, +1 | Baru | `odoo/addons/stock/views/stock_move_line_views.xml:3` | - |
| Laporan ▸ Analisis Pergerakan | `/odoo/moves-analysis` | active | Manajer Pembelian & Gudang, Manajer Produksi, Direktur atau Pemilik, +1 | Baru | `odoo/addons/stock/views/stock_move_views.xml:31` | - |
| Laporan ▸ Stok | `/odoo/stock-report` | active | Manajer Pembelian & Gudang, Manajer Produksi, Direktur atau Pemilik, +1 | Baru, Verifikasi Teknis, Ajukan Tinjauan, Setujui Produk, Aktifkan Produk | `odoo/addons/stock/views/product_views.xml:549` | - |
| Laporan ▸ Penyesuaian Penilaian | `/odoo/action-stock_account.product_value_list_action` | disabled | - | Baru | `odoo/addons/stock_account/views/product_value_views.xml:32` | Hanya tampil dalam mode pengembang. |
| Laporan ▸ Pengembalian | `/odoo/action-sale_stock.action_stock_picking_return_report` | active | Manajer Pembelian & Gudang, Manajer Produksi, Direktur atau Pemilik, +1 | Tandai sebagai To Do, Reservasi, Validasi, Cetak, Retur | `odoo/addons/stock/views/stock_picking_views.xml:169` | - |
| Laporan ▸ Barang Tanpa Nomor Seri | `/odoo/action-clickerp_serial.action_serial_skipped` | disabled | - | Baru | `addons/clickerp_serial/views/picking_views.xml:21` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Overview | `/odoo/inventory` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +3 | Baru | `odoo/addons/stock/views/stock_picking_type_views.xml:237` | - |

### Survei

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Pertanyaan & Jawaban ▸ Pertanyaan | `/odoo/action-survey.action_survey_question_form` | active | Administrator ClickERP | Baru | `odoo/addons/survey/views/survey_question_views.xml:232` | - |
| Pertanyaan & Jawaban ▸ Value yang Disarankan | `/odoo/action-survey.survey_question_answer_action` | active | Administrator ClickERP | Baru | `odoo/addons/survey/views/survey_question_views.xml:277` | - |
| Pertanyaan & Jawaban ▸ Jawaban Detail | `/odoo/action-survey.survey_user_input_line_action` | active | Administrator ClickERP | Baru | `odoo/addons/survey/views/survey_user_views.xml:218` | - |
| Survei | `/odoo/surveys` | active | Administrator ClickERP | Baru, Bagikan, Lihat hasil, Buat Sesi Live, Buka Manajer Sesi | `odoo/addons/survey/views/survey_survey_views.xml:251` | - |
| Partisipan | `/odoo/action-survey.action_survey_user_input` | active | Administrator ClickERP | Baru, Kirim Ulang Undangan, Cetak | `odoo/addons/survey/views/survey_user_views.xml:115` | - |

### Website

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Situs ▸ Beranda | `/odoo/website` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Close, Edit, New | `odoo/addons/website/static/src/client_actions/website_preview/website_builder_action.js` | - |
| Situs ▸ Editor Menu | `/odoo/website` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Close, Edit, New | `odoo/addons/website/static/src/client_actions/website_preview/website_builder_action.js` | - |
| Situs ▸ Konten ▸ Halaman Sistem | `/odoo/system-pages` | active | Administrator ClickERP | Baru | `odoo/addons/website/views/website_technical_views.xml:4` | - |
| Situs ▸ Konten ▸ Halaman | `/odoo/website-pages` | active | Administrator ClickERP | Baru | `odoo/addons/website/views/website_pages_views.xml:111` | - |
| Situs ▸ Konten ▸ Halaman-Halaman Model | `/odoo/action-website.action_website_controller_pages_list` | disabled | - | Baru | `odoo/addons/website/views/website_controller_pages_views.xml:45` | Menu diarsipkan. |
| Situs ▸ Konten ▸ Pekerjaan | `/odoo/job-pages` | active | Manajer SDM, Administrator ClickERP | Baru, Matching Talents | `odoo/addons/website_hr_recruitment/views/website_pages_views.xml:4` | - |
| Situs ▸ Halaman ini ▸ Properti | `/odoo/website` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Close, Edit, New | `odoo/addons/website/static/src/client_actions/website_preview/website_builder_action.js` | - |
| Situs ▸ Halaman ini ▸ Optimalkan SEO | `/odoo/website` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Close, Edit, New | `odoo/addons/website/static/src/client_actions/website_preview/website_builder_action.js` | - |
| Situs ▸ Halaman ini ▸ Editor HTML / CSS | `/odoo/website` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Close, Edit, New | `odoo/addons/website/static/src/client_actions/website_preview/website_builder_action.js` | - |
| Situs ▸ Halaman ini ▸ Menu Edit | `/odoo/website` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Close, Edit, New | `odoo/addons/website/static/src/client_actions/website_preview/website_builder_action.js` | - |
| Situs ▸ Halaman ini ▸ Pelacak Link | `/odoo/website` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Close, Edit, New | `odoo/addons/website/static/src/client_actions/website_preview/website_builder_action.js` | - |
| Laporan ▸ eCommerce | `/odoo/action-website.ir_actions_server_website_dashboard` | disabled | - | - | `odoo/addons/website/views/website_views.xml:403` | Aksi server: tujuannya ditentukan saat diklik. Menu diarsipkan. |
| Laporan ▸ Analitik | `/odoo/action-website.ir_actions_server_website_analytics` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | - | `odoo/addons/website/views/website_views.xml:411` | Aksi server: tujuannya ditentukan saat diklik. |
| Laporan ▸ Pengunjung | `/odoo/visitors` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Kirim Email, Kirim SMS | `odoo/addons/website/views/website_visitor_views.xml:78` | - |
| Laporan ▸ Views Halaman | `/odoo/website-page-views` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | - | `odoo/addons/website/views/website_visitor_views.xml:277` | - |
| Laporan ▸ Halaman yang Berujung Permintaan | `/odoo/action-clickerp_website_crm.action_page_report` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | - | `addons/clickerp_website_crm/views/menus.xml:3` | Aksi server: tujuannya ditentukan saat diklik. |
| Laporan ▸ Berkas Search Console | `/odoo/action-clickerp_website_crm.action_search_batch` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `addons/clickerp_website_crm/views/search_console_views.xml:25` | - |
| Konfigurasi ▸ Pengaturan | `/odoo/action-website.action_website_configuration` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | - |
| Konfigurasi ▸ Aplikasi | `/odoo/action-website.action_website_add_features` | active | Administrator ClickERP | Baru, Aktifkan, Upgrade | `odoo/odoo/addons/base/views/ir_module_views.xml:149` | - |
| Konfigurasi ▸ Website | `/odoo/websites` | disabled | - | Baru | `odoo/addons/website/views/website_views.xml:67` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Menu-Menu | `/odoo/website-menu` | disabled | - | Baru | `odoo/addons/website/views/website_views.xml:133` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Redirect | `/odoo/website-rewrite` | active | Administrator ClickERP | Baru, Daftar rute refresh | `odoo/addons/website/views/website_rewrite.xml:36` | - |

### AI

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Usulan Tindakan | `/odoo/action-clickerp_ai.action_ai_action` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Setujui & Jalankan, Tolak, Batalkan Hasilnya | `addons/clickerp_ai/views/ai_views.xml:69` | - |
| Log Audit | `/odoo/action-clickerp_ai.action_ai_log` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Buka Dokumen | `addons/clickerp_ai/views/ai_views.xml:3` | - |
| Pengaturan | `/odoo/action-clickerp_ai.action_ai_settings` | active | Administrator ClickERP | Baru, Simpan | `addons/clickerp_ai/views/ai_views.xml:126` | - |
| Aplikasi Tersambung | `/odoo/action-clickerp_mcp.action_connection` | active | Administrator ClickERP | Baru, Cabut Akses, Jeda, Lanjutkan, Riwayat | `addons/clickerp_mcp/views/connection_views.xml:3` | - |
| Aplikasi Terdaftar | `/odoo/action-clickerp_mcp.action_client` | active | Administrator ClickERP | Baru, Cabut Semua Koneksi | `addons/clickerp_mcp/views/client_views.xml:3` | - |
| Pengaturan Sambungan | `/odoo/action-clickerp_mcp.action_mcp_settings` | active | Administrator ClickERP | Baru, Simpan | `addons/clickerp_mcp/views/settings_views.xml:3` | - |
| Paket Tindakan | `/odoo/action-clickerp_ai_native.action_plans` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Setujui & Jalankan, Tolak, Batalkan Hasilnya | `addons/clickerp_ai_native/views/agent_views.xml:55` | - |
| Anomali | `/odoo/action-clickerp_ai_native.action_anomaly` | active | Manajer Penjualan, Manajer Pembelian & Gudang, Akuntan, +2 | Baru, Buka Rekaman, Tanya AI, Konfirmasi, Bukan Anomali | `addons/clickerp_ai_native/views/anomaly_views.xml:3` | - |
| Kebijakan Agen | `/odoo/action-clickerp_ai_native.action_policy` | active | Manajer Penjualan, Manajer Pembelian & Gudang, Akuntan, +2 | Baru, Pratinjau Kandidat, Jalankan Sekarang | `addons/clickerp_ai_native/views/agent_views.xml:3` | - |

### Janji Temu

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Janji Temu | `/odoo/action-clickerp_appointment.action_type` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +3 | Baru, Publikasikan, Batalkan Publikasi | `addons/clickerp_appointment/views/type_views.xml:72` | - |
| Janji Temu | `/odoo/action-clickerp_appointment.action_type` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +3 | Baru, Publikasikan, Batalkan Publikasi | `addons/clickerp_appointment/views/type_views.xml:72` | - |
| Pemesanan | `/odoo/action-clickerp_appointment.action_booking` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +3 | Baru, Konfirmasi, Tolak, Batalkan | `addons/clickerp_appointment/views/booking_views.xml:35` | - |
| Pelaporan ▸ Analisis | `/odoo/action-clickerp_appointment.action_booking_report` | active | Manajer Layanan, Administrator ClickERP | Konfirmasi, Tolak, Batalkan | `addons/clickerp_appointment/views/booking_views.xml:3` | - |
| Konfigurasi ▸ Resource | `/odoo/action-clickerp_appointment.action_resource` | active | Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_appointment/views/type_views.xml:103` | - |

### Planning

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Planning | `/odoo/action-clickerp_planning.action_grid` | active | Supervisor Produksi, Manajer Produksi, Staf SDM, +4 | Sebelumnya, Hari Ini, Berikutnya, Kabarkan Perubahan (), Terbitkan & Kirim | `addons/clickerp_planning/static/src/grid.js` | - |
| Jadwal ▸ Jadwal per Sumber Daya | `/odoo/action-clickerp_planning.action_grid` | active | Supervisor Produksi, Manajer Produksi, Staf SDM, +4 | Sebelumnya, Hari Ini, Berikutnya, Kabarkan Perubahan (), Terbitkan & Kirim | `addons/clickerp_planning/static/src/grid.js` | - |
| Jadwal ▸ Jadwal Saya | `/odoo/action-clickerp_planning.action_slot_mine` | active | Supervisor Produksi, Manajer Produksi, Staf SDM, +4 | Terbitkan, Kabarkan Perubahan, Jadikan Draf, Rencana Otomatis, Terapkan Preset | `addons/clickerp_planning/views/planning_views.xml:3` | - |
| Jadwal ▸ Semua Shift | `/odoo/action-clickerp_planning.action_slot` | active | Manajer SDM, Manajer Layanan, Administrator ClickERP | Terbitkan, Kabarkan Perubahan, Jadikan Draf, Rencana Otomatis, Terapkan Preset | `addons/clickerp_planning/views/planning_views.xml:3` | - |
| Jadwal ▸ Shift Terbuka | `/odoo/action-clickerp_planning.action_slot_open` | active | Supervisor Produksi, Manajer Produksi, Staf SDM, +4 | Baru, Terbitkan, Kabarkan Perubahan, Jadikan Draf, Rencana Otomatis | `addons/clickerp_planning/views/planning_views.xml:61` | - |
| Jadwal ▸ Terbitkan & Kirim | `/odoo/action-clickerp_planning.action_send_wizard` | active | Manajer SDM, Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_planning/wizard/wizard_views.xml:3` | - |
| Pelaporan ▸ Analisis | `/odoo/action-clickerp_planning.action_slot_analysis` | active | Manajer SDM, Manajer Layanan, Administrator ClickERP | Terbitkan, Kabarkan Perubahan, Jadikan Draf, Rencana Otomatis, Terapkan Preset | `addons/clickerp_planning/views/planning_views.xml:3` | - |
| Konfigurasi ▸ Peran | `/odoo/action-clickerp_planning.action_role` | active | Manajer SDM, Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_planning/views/config_views.xml:3` | - |
| Konfigurasi ▸ Templat Shift | `/odoo/action-clickerp_planning.action_template` | active | Manajer SDM, Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_planning/views/config_views.xml:17` | - |
| Konfigurasi ▸ Material | `/odoo/action-clickerp_planning.action_material` | active | Manajer SDM, Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_planning/views/config_views.xml:25` | - |
| Konfigurasi ▸ Pengaturan | `/odoo/action-clickerp_planning.action_settings` | active | Manajer SDM, Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_planning/views/config_views.xml:40` | - |

### Pengeluaran

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Pengeluaran Saya ▸ Pengeluaran Saya | `/odoo/expenses` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Ajukan, Setujui, Baca Struk, Tolak | `odoo/addons/hr_expense/views/hr_expense_views.xml:83` | - |
| Pengeluaran Saya ▸ Pengeluaran untuk Diproses | `/odoo/expenses-to-process` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Ajukan, Setujui, Baca Struk, Tolak | `odoo/addons/hr_expense/views/hr_expense_views.xml:3` | - |
| Laporan ▸ Analisis Pengeluaran | `/odoo/expenses-analysis` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Ajukan, Setujui, Baca Struk, Tolak, Reset | `odoo/addons/hr_expense/views/hr_expense_views.xml:97` | - |
| Konfigurasi ▸ Produk Pengeluaran | `/odoo/action-hr_expense.hr_expense_product` | disabled | - | Baru | `odoo/addons/hr_expense/views/product_product_views.xml:138` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Jenis Aktivitas | `/odoo/action-hr_expense.mail_activity_type_action_config_hr_expense` | disabled | - | Baru | `odoo/addons/mail/views/mail_activity_views.xml:61` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Pengaturan | `/odoo/action-hr_expense.action_hr_expense_configuration` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | - |

### Perekrutan

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Lamaran ▸ Lembar Wawancara | `/odoo/action-clickerp_hcm_recruit.action_scorecard` | active | Manajer SDM, Administrator ClickERP | Baru, Kirim Penilaian | `addons/clickerp_hcm_recruit/views/scorecard_views.xml:3` | - |
| Lamaran ▸ Berdasarkan Jabatan Kerja | `/odoo/recruitment` | active | Manajer SDM, Administrator ClickERP | Baru, Matching Talents | `odoo/addons/hr_recruitment/views/hr_job_views.xml:10` | - |
| Lamaran ▸ Berdasarkan Jabatan Kerja | `/odoo/action-hr_recruitment.action_hr_job_interviewer` | active | Manajer SDM, Administrator ClickERP | Matching Talents | `odoo/addons/hr_recruitment/views/hr_job_views.xml:10` | - |
| Lamaran ▸ Berdasarkan Kelompok Talenta | `/odoo/talent-pool` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_recruitment/views/hr_talent_pool_views.xml:41` | - |
| Lamaran ▸ Semua Aplikasi | `/odoo/recruitment-applications` | active | Manajer SDM, Administrator ClickERP | Baru, Terima sebagai Karyawan, Isi Lembar Wawancara, Tolak, Pulihkan | `odoo/addons/hr_recruitment/views/hr_applicant_views.xml:380` | - |
| Laporan ▸ Analisis Perekrutan | `/odoo/action-hr_recruitment.hr_applicant_action_analysis` | active | Manajer SDM, Administrator ClickERP | Terima sebagai Karyawan, Isi Lembar Wawancara, Tolak, Pulihkan, Lamar Pekerjaan | `odoo/addons/hr_recruitment/views/hr_applicant_views.xml:79` | - |
| Konfigurasi ▸ Pengaturan | `/odoo/action-hr_recruitment.action_hr_recruitment_configuration` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | - |
| Konfigurasi ▸ Jabatan Kerja ▸ Tahap | `/odoo/action-hr_recruitment.hr_recruitment_stage_act` | disabled | - | Baru | `odoo/addons/hr_recruitment/views/hr_recruitment_stage_views.xml:20` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Jabatan Kerja ▸ Tipe Karyawan | `/odoo/action-hr.hr_contract_type_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr/views/hr_employee_type_views.xml:4` | - |
| Konfigurasi ▸ Jabatan Kerja ▸ Tag Kerja | `/odoo/action-hr_recruitment.hr_job_tag_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_recruitment/views/hr_job_tag_views.xml:19` | - |
| Konfigurasi ▸ UTMs ▸ Sumber | `/odoo/action-utm.utm_source_action` | disabled | - | Baru | `odoo/addons/utm/views/utm_source_views.xml:3` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ UTMs ▸ Medium | `/odoo/action-utm.utm_medium_action` | disabled | - | Baru | `odoo/addons/utm/views/utm_medium_views.xml:3` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ UTMs ▸ Kampanye | `/odoo/action-utm.utm_campaign_action` | disabled | - | Baru, Email Baru, New SMS | `odoo/addons/utm/views/utm_campaign_views.xml:54` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Lamaran ▸ Gelar | `/odoo/action-hr_recruitment.hr_recruitment_degree_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_recruitment/views/hr_recruitment_degree_views.xml:4` | - |
| Konfigurasi ▸ Lamaran ▸ Tolak Alasan | `/odoo/action-hr_recruitment.hr_applicant_refuse_reason_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_recruitment/views/hr_applicant_refuse_reason_views.xml:28` | - |
| Konfigurasi ▸ Lamaran ▸ Label | `/odoo/action-hr_recruitment.hr_applicant_category_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_recruitment/views/hr_applicant_category_views.xml:19` | - |
| Konfigurasi ▸ Karyawan ▸ Departemen | `/odoo/action-hr_recruitment.action_hr_department` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr/views/hr_department_views.xml:45` | - |
| Konfigurasi ▸ Karyawan ▸ Tipe-Tipe Ketrampilan | `/odoo/action-hr_skills.hr_skill_type_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_skills/views/hr_views.xml:484` | - |
| Konfigurasi ▸ Aktivitas ▸ Jenis Aktivitas | `/odoo/action-hr_recruitment.mail_activity_type_action_config_hr_applicant` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/mail/views/mail_activity_views.xml:61` | - |
| Konfigurasi ▸ Aktivitas ▸ Rencana Aktivitas | `/odoo/action-hr_recruitment.mail_activity_plan_action_config_hr_applicant` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/mail/views/mail_activity_plan_views.xml:17` | - |
| Konfigurasi ▸ Job Boar ▸ Email-Email | `/odoo/action-hr_recruitment.action_hr_job_platforms` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_recruitment/views/hr_job_views.xml:507` | - |

### SMS Marketing

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| SMS Marketing | `/odoo/sms-marketing` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Gunakan, Kirim, Kirim Sekarang, Jadwal | `odoo/addons/mass_mailing_sms/views/mailing_mailing_views.xml:221` | - |
| Milis ▸ Milis | `/odoo/action-mass_mailing_sms.mailing_list_action_sms` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Impor Kontak, Gabung | `odoo/addons/mass_mailing/views/mailing_list_views.xml:130` | - |
| Milis ▸ Mailing Contacts | `/odoo/action-mass_mailing_sms.mailing_contact_action_sms` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Tempel, Unggah, Tambahkan ke List | `odoo/addons/mass_mailing_sms/views/mailing_contact_views.xml:31` | - |
| Kampanye | `/odoo/action-mass_mailing.action_view_utm_campaigns` | disabled | - | Baru, Email Baru, New SMS | `odoo/addons/utm/views/utm_campaign_views.xml:85` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Laporan | `/odoo/action-mass_mailing_sms.mailing_trace_report_action_sms` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | - | `odoo/addons/mass_mailing_sms/report/mailing_trace_report_views.xml:3` | - |
| Konfigurasi ▸ Nomor Telepon yang Di-blacklist | `/odoo/action-phone_validation.phone_blacklist_action` | active | Administrator ClickERP | Baru, Hapus dari blacklist, Blacklist | `odoo/addons/phone_validation/views/phone_blacklist_views.xml:3` | - |
| Konfigurasi ▸ Pelacak Link | `/odoo/action-link_tracker.link_tracker_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Download QR Code, Kunjungi Halaman | `odoo/addons/link_tracker/views/link_tracker_views.xml:73` | - |

### Manufaktur

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Operasi ▸ Pembuangan | `/odoo/action-stock.stock_scrapped_moves_action` | active | Supervisor Produksi, Manajer Produksi, Direktur atau Pemilik, +1 | Baru, Konfirmasi | `odoo/addons/stock/views/stock_move_views.xml:408` | - |
| Operasi ▸ Order Produksi | `/odoo/manufacturing` | active | Supervisor Produksi, Manajer Produksi, Direktur atau Pemilik, +1 | Baru, Selesaikan Produksi, Konfirmasi, Rencana, Batalkan rencana | `odoo/addons/mrp/views/mrp_production_views.xml:40` | - |
| Operasi ▸ SPK | `/odoo/work-orders` | disabled | - | Baru | `odoo/addons/mrp/views/mrp_workorder_views.xml:157` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Operasi ▸ Order Pembongkaran | `/odoo/unbuild-orders` | active | Supervisor Produksi, Manajer Produksi, Direktur atau Pemilik, +1 | Baru, Bongkar | `odoo/addons/mrp/views/mrp_unbuild_views.xml:134` | - |
| Operasi ▸ Shop Floor | `/odoo/action-clickerp_mrp_shopfloor.action_clickerp_shopfloor` | active | Supervisor Produksi, Manajer Produksi, Administrator ClickERP | Ringkasan, WO Saya, Aktifkan work center, Hapus pencarian, Segarkan | `addons/clickerp_mrp_shopfloor/static/src/shopfloor.js` | - |
| Perencanaan ▸ Pengadaan: jalankan penjadwal | `/odoo/action-stock.ir_cron_scheduler_action_ir_actions_server` | disabled | - | - | `odoo/addons/mrp/views/stock_move_views.xml:110` | Aksi server: tujuannya ditentukan saat diklik. Hanya tampil dalam mode pengembang. |
| Perencanaan ▸ Jadwal Induk Produksi (MPS) | `/odoo/action-clickerp_mrp_mps.action_clickerp_mps` | active | Supervisor Produksi, Manajer Produksi, Administrator ClickERP | Isi Produk, Batal, Periode sebelumnya, Sekarang, Periode berikutnya | `addons/clickerp_mrp_mps/static/src/mps.js` | "Isi Usulan" mengisi ramalan dari rata-rata penjualan. "Replenish Semua" menampilkan pratinjau lebih dulu; hasilnya bernomor dan bisa dibatalkan selama belum berjalan. |
| Perencanaan ▸ Jadwal Produksi (Gantt) | `/odoo/action-clickerp_mrp_planning.action_clickerp_planning` | active | Supervisor Produksi, Manajer Produksi, Administrator ClickERP | Sebelumnya, Hari ini, Berikutnya, Jadwalkan Otomatis (Maju), Jadwalkan Mundur dari Tenggat | `addons/clickerp_mrp_planning/static/src/planning.js` | - |
| Produk ▸ Nomor Seri/Lot | `/odoo/lots` | disabled | - | Baru | `odoo/addons/stock/views/stock_lot_views.xml:75` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Produk ▸ Daftar Kebutuhan Material (BOM) | `/odoo/boms` | active | Supervisor Produksi, Manajer Produksi, Direktur atau Pemilik, +1 | Baru, Ajukan ECO | `odoo/addons/mrp/views/mrp_bom_views.xml:227` | - |
| Produk ▸ Produk | `/odoo/manufacturing-products` | active | Supervisor Produksi, Manajer Produksi, Direktur atau Pemilik, +1 | Baru, Verifikasi Teknis, Ajukan Tinjauan, Setujui Produk, Aktifkan Produk | `odoo/addons/product/views/product_template_views.xml:132` | - |
| Produk ▸ Perubahan Teknik (ECO) | `/odoo/action-clickerp_plm.action_eco` | active | Supervisor Produksi, Manajer Produksi, Administrator ClickERP | Baru, Minta Persetujuan, Buat / Buka Revisi BoM, Bandingkan Perubahan, Tahap Berikutnya | `addons/clickerp_plm/views/plm_views.xml:3` | Order produksi dan pembelian yang masih terbuka diputuskan satu per satu sebelum perubahannya berlaku. |
| Laporan ▸ Efektivitas Peralatan Keseluruhan | `/odoo/equipement-effectiveness` | disabled | - | - | `odoo/addons/mrp/views/mrp_workcenter_views.xml:512` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Laporan ▸ SPK | `/odoo/work-orders-analysis` | disabled | - | - | `odoo/addons/mrp/views/mrp_workorder_views.xml:343` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Laporan ▸ Panel Kontrol | `/odoo/action-clickerp_mrp_panel.action_clickerp_mrp_panel` | active | Supervisor Produksi, Manajer Produksi, Administrator ClickERP | hari, Shop Floor, Jadwal, Muat ulang, Analisis dengan AI | `addons/clickerp_mrp_panel/static/src/panel.js` | - |
| Konfigurasi ▸ Pusat kerja | `/odoo/workcenters` | disabled | - | Baru | `odoo/addons/mrp/views/mrp_workcenter_views.xml:22` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Operasi | `/odoo/action-mrp.mrp_routing_action` | disabled | - | Baru | `odoo/addons/mrp/views/mrp_routing_views.xml:5` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Konfigurasi ▸ Pengaturan | `/odoo/action-mrp.action_mrp_configuration` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | - |
| Konfigurasi ▸ Produk Jadwal Induk | `/odoo/action-clickerp_mrp_mps.action_mps_line` | active | Manajer Produksi, Administrator ClickERP | Baru | `addons/clickerp_mrp_mps/views/mps_views.xml:3` | - |
| Konfigurasi ▸ PLM ▸ Tipe ECO | `/odoo/action-clickerp_plm.action_eco_type` | active | Manajer Produksi, Administrator ClickERP | Baru | `addons/clickerp_plm/views/plm_views.xml:133` | - |
| Konfigurasi ▸ PLM ▸ Tahap dan Persetujuan ECO | `/odoo/action-clickerp_plm.action_eco_stage` | active | Manajer Produksi, Administrator ClickERP | Baru | `addons/clickerp_plm/views/plm_views.xml:137` | - |

### Daftar Tugas

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Daftar Tugas | `/odoo/to-do` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/addons/project_todo/views/project_task_views.xml:5` | Judul aplikasi di bilah atas: Tugas Pribadi. |

### Pembelian

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Order ▸ Klaim Pemasok | `/odoo/action-clickerp_return_claim.action_vendor_claims` | active | Staf Pembelian, Manajer Pembelian & Gudang, Administrator ClickERP | Baru, Lepas dari Karantina | `addons/clickerp_quality/views/quality_views.xml:260` | Judul aplikasi di bilah atas: Purchase. |
| Order ▸ Titipan Pemasok ▸ Pemasok Penitip | `/odoo/action-clickerp_consignment.action_vendor` | partial | - | Baru, Tagihkan yang Laku, Terima Barang | `addons/clickerp_consignment/views/vendor_views.xml:32` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Purchase. Menunya tampil setelah arahnya dinyalakan di Pengaturan ▸ Inventaris ▸ Titip Jual. |
| Order ▸ Titipan Pemasok ▸ Barang Laku | `/odoo/action-clickerp_consignment.action_sold` | partial | - | Baru | `addons/clickerp_consignment/views/vendor_views.xml:54` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Purchase. Menunya tampil setelah arahnya dinyalakan di Pengaturan ▸ Inventaris ▸ Titip Jual. |
| Order ▸ Titipan Pemasok ▸ Riwayat Penagihan | `/odoo/action-clickerp_consignment.action_settlement` | partial | - | Baru, Buka Dokumennya, Cetak Laporan, Batalkan | `addons/clickerp_consignment/views/vendor_views.xml:105` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Purchase. Menunya tampil setelah arahnya dinyalakan di Pengaturan ▸ Inventaris ▸ Titip Jual. |
| Order ▸ Perlu Dipesan Ulang | `/odoo/action-clickerp_roles.action_buyer_reorder` | active | Staf Pembelian, Manajer Pembelian & Gudang, Administrator ClickERP | Baru, Buat Permintaan Pembelian | `addons/clickerp_roles/views/buyer_reorder_views.xml:3` | Judul aplikasi di bilah atas: Purchase. |
| Order ▸ Kebutuhan Pesanan | `/odoo/action-clickerp_order_supply.action_supply_need` | active | Staf Pembelian, Manajer Pembelian & Gudang, Direktur atau Pemilik, +1 | Baru, Buat Permintaan Pembelian | `addons/clickerp_order_supply/views/need_views.xml:3` | Judul aplikasi di bilah atas: Purchase. |
| Order ▸ Stok Sudah Ada | `/odoo/action-clickerp_order_supply.action_supply_release` | active | Staf Pembelian, Manajer Pembelian & Gudang, Direktur atau Pemilik, +1 | Baru, Ambil dari Stok | `addons/clickerp_order_supply/views/need_views.xml:50` | Judul aplikasi di bilah atas: Purchase. |
| Order ▸ Packing List | `/odoo/action-clickerp_order_supply.action_packing_list` | active | Staf Pembelian, Manajer Pembelian & Gudang, Direktur atau Pemilik, +1 | Baru, Terima Barang, Ubah Isi, Biaya Impor, Cetak | `addons/clickerp_order_supply/views/packing_views.xml:11` | Judul aplikasi di bilah atas: Purchase. |
| Order ▸ Vendor | `/odoo/vendors` | active | Staf Pembelian, Manajer Pembelian & Gudang, Direktur atau Pemilik, +1 | Baru | `odoo/odoo/addons/base/views/res_partner_views.xml:13` | Judul aplikasi di bilah atas: Purchase. |
| Order ▸ Permintaan Penawaran | `/odoo/purchase` | active | Staf Pembelian, Manajer Pembelian & Gudang, Direktur atau Pemilik, +1 | Baru, Minta Persetujuan, Kiriman ke Pelanggan, Kirim PPw, Terima | `odoo/addons/purchase/views/purchase_views.xml:618` | Judul aplikasi di bilah atas: Purchase. |
| Order ▸ Order Pembelian | `/odoo/purchase-orders` | active | Staf Pembelian, Manajer Pembelian & Gudang, Direktur atau Pemilik, +1 | Baru, Minta Persetujuan, Kiriman ke Pelanggan, Kirim PPw, Terima | `odoo/addons/purchase/views/purchase_views.xml:663` | Judul aplikasi di bilah atas: Purchase. |
| Order ▸ Biaya Impor | `/odoo/action-clickerp_landed_cost.action_landed_cost` | active | Staf Pembelian, Manajer Pembelian & Gudang, Administrator ClickERP | Baru, Bukukan ke Stok, Isi dari Analisis Biaya, Batalkan Draf, Batalkan Pembagian | `odoo/addons/stock_landed_costs/views/stock_landed_cost_views.xml:123` | Judul aplikasi di bilah atas: Purchase. |
| Order ▸ Penerimaan Perlu Biaya Impor | `/odoo/action-clickerp_landed_cost.action_receipts_need_cost` | active | Staf Pembelian, Manajer Pembelian & Gudang, Administrator ClickERP | Tandai sebagai To Do, Reservasi, Validasi, Cetak, Retur | `odoo/addons/stock/views/stock_picking_views.xml:66` | Judul aplikasi di bilah atas: Purchase. |
| Konfigurasi ▸ Format Order Pembelian | `/odoo/action-clickerp_purchase_print.action_purchase_layout` | active | Manajer Pembelian & Gudang, Administrator ClickERP | - | `addons/clickerp_purchase_print/views/layout_views.xml:39` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Purchase. |
| Konfigurasi ▸ Kaitkan PO Berjalan | `/odoo/action-clickerp_order_supply.server_supply_backfill` | active | Administrator ClickERP | - | `addons/clickerp_order_supply/views/settings_views.xml:57` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Purchase. |
| Konfigurasi ▸ Daftar Harga Vendor | `/odoo/action-product.product_supplierinfo_type_action` | active | Manajer Pembelian & Gudang, Administrator ClickERP | Baru | `odoo/addons/product/views/product_supplierinfo_views.xml:106` | Judul aplikasi di bilah atas: Purchase. |
| Konfigurasi ▸ Produk ▸ Atribut | `/odoo/attributes` | disabled | - | Baru | `odoo/addons/product/views/product_attribute_views.xml:3` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Purchase. |
| Konfigurasi ▸ Produk ▸ Kategori | `/odoo/product-categories` | active | Manajer Pembelian & Gudang, Administrator ClickERP | Baru, Peraturan Penyimpanan | `odoo/addons/product/views/product_category_views.xml:37` | Judul aplikasi di bilah atas: Purchase. |
| Konfigurasi ▸ Produk ▸ Unit & Pemaketan | `/odoo/action-uom.uom_uom_action_list` | disabled | - | Baru | `odoo/addons/uom/views/uom_uom_views.xml:3` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Purchase. |
| Konfigurasi ▸ Pengaturan | `/odoo/action-purchase.action_purchase_configuration` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | Judul aplikasi di bilah atas: Purchase. |
| Produk ▸ Produk | `/odoo/purchase-products` | active | Staf Pembelian, Manajer Pembelian & Gudang, Direktur atau Pemilik, +1 | Baru, Verifikasi Teknis, Ajukan Tinjauan, Setujui Produk, Aktifkan Produk | `odoo/addons/account/views/product_view.xml:15` | Judul aplikasi di bilah atas: Purchase. |
| Laporan ▸ Biaya Garansi | `/odoo/action-clickerp_warranty.action_cost` | active | Staf Pembelian, Manajer Pembelian & Gudang, Direktur atau Pemilik, +1 | Catat Ongkos, Buka Dokumennya | `addons/clickerp_warranty/views/cost_views.xml:27` | Judul aplikasi di bilah atas: Purchase. |
| Laporan ▸ Purchase | `/odoo/purchase-analysis` | active | Manajer Pembelian & Gudang, Direktur atau Pemilik, Administrator ClickERP | - | `odoo/addons/purchase/report/purchase_report_views.xml:109` | Judul aplikasi di bilah atas: Purchase. |

### Appraisal

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Appraisal | `/odoo/action-clickerp_appraisals.action_appraisal` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Konfirmasi, Tandai Selesai, Perbarui Angka, Sesuaikan Nilai | `addons/clickerp_appraisals/views/appraisal_views.xml:108` | - |
| Luncurkan Kampanye | `/odoo/action-clickerp_appraisals.action_campaign` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_appraisals/wizard/wizard_views.xml:3` | - |
| Sasaran | `/odoo/action-clickerp_appraisals.action_goal` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Tandai sebagai Selesai | `addons/clickerp_appraisals/views/goal_views.xml:3` | - |
| Pelaporan ▸ Analisis Appraisal | `/odoo/action-clickerp_appraisals.action_appraisal_report` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Konfirmasi, Tandai Selesai, Perbarui Angka, Sesuaikan Nilai, Buat Rencana Pelatihan | `addons/clickerp_appraisals/views/appraisal_views.xml:3` | - |
| Konfigurasi ▸ Pengaturan | `/odoo/action-clickerp_appraisals.action_settings` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_appraisals/views/config_views.xml:3` | - |
| Konfigurasi ▸ Templat Appraisal | `/odoo/action-clickerp_appraisals.action_template` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_appraisals/views/config_views.xml:36` | - |
| Konfigurasi ▸ Umpan Balik 360 | `/odoo/action-clickerp_appraisals.action_feedback_surveys` | active | Administrator ClickERP | Baru, Bagikan, Lihat hasil, Buat Sesi Live, Buka Manajer Sesi | `odoo/addons/survey/views/survey_survey_views.xml:251` | - |
| Konfigurasi ▸ Permintaan Umpan Balik | `/odoo/action-clickerp_appraisals.action_feedback_inputs` | active | Administrator ClickERP | Baru, Kirim Ulang Undangan, Cetak, Kirim Ulang | `addons/clickerp_appraisals/views/config_views.xml:98` | - |
| Konfigurasi ▸ Skala Evaluasi | `/odoo/action-clickerp_appraisals.action_note` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_appraisals/views/config_views.xml:72` | - |
| Konfigurasi ▸ Perpustakaan Sasaran | `/odoo/action-clickerp_appraisals.action_goal_template` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_appraisals/views/goal_views.xml:84` | - |
| Konfigurasi ▸ Tag Sasaran | `/odoo/action-clickerp_appraisals.action_goal_tag` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_appraisals/views/config_views.xml:84` | - |

### Persetujuan

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Persetujuan | `/odoo/action-clickerp_approvals.action_category_dashboard` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru | `addons/clickerp_approvals/views/category_views.xml:96` | - |
| Persetujuan Saya ▸ Permintaan Saya | `/odoo/action-clickerp_approvals.action_request_mine` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Buka Rekaman, Kirim, Setujui, Tolak | `addons/clickerp_approvals/views/request_views.xml:159` | - |
| Persetujuan Saya ▸ Pengganti Penyetuju | `/odoo/action-clickerp_approvals.action_delegation` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Batalkan | `addons/clickerp_approvals/views/delegation_views.xml:33` | - |
| Manajer ▸ Persetujuan untuk Ditinjau | `/odoo/action-clickerp_approvals.action_request_review` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Buka Rekaman, Kirim, Setujui, Tolak | `addons/clickerp_approvals/views/request_views.xml:159` | - |
| Manajer ▸ Semua Persetujuan | `/odoo/action-clickerp_approvals.action_request_all` | active | Administrator ClickERP | Baru, Buka Rekaman, Kirim, Setujui, Tolak | `addons/clickerp_approvals/views/request_views.xml:159` | - |
| Pelaporan ▸ Analisis | `/odoo/action-clickerp_approvals.action_request_report` | active | Administrator ClickERP | Buka Rekaman, Kirim, Setujui, Tolak, Delegasikan | `addons/clickerp_approvals/views/request_views.xml:46` | - |
| Konfigurasi ▸ Kategori Persetujuan | `/odoo/action-clickerp_approvals.action_category` | active | Administrator ClickERP | Baru | `addons/clickerp_approvals/views/category_views.xml:81` | - |
| Konfigurasi ▸ Gerbang Persetujuan | `/odoo/action-clickerp_approvals.action_gate` | partial | Administrator ClickERP | Baru | `addons/clickerp_approvals/views/category_views.xml:137` | Semua gerbang mati bawaan. |

### Barcode

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Barcode | `/odoo/action-clickerp_barcode.action_barcode_app` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +2 | - | `addons/clickerp_barcode/static/src/js/barcode_app.js` | - |
| Konfigurasi ▸ Pengaturan | `/odoo/action-clickerp_barcode.action_barcode_settings` | active | Administrator ClickERP | - | `addons/clickerp_barcode/views/menus.xml:6` | Aksi server: tujuannya ditentukan saat diklik. |
| Konfigurasi ▸ Log Pindaian | `/odoo/action-clickerp_barcode.action_barcode_scan_log` | active | Manajer Pembelian & Gudang, Manajer Produksi, Administrator ClickERP | Baru | `addons/clickerp_barcode/views/barcode_views.xml:10` | - |

### Dokumen

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Dokumen | `/odoo/action-clickerp_documents.action_document` | active | semua | Baru, Minta Tanda Tangan, Buka Spreadsheet, Sisipkan Data, Tanya AI | `addons/clickerp_documents/views/document_views.xml:38` | - |
| Dokumen | `/odoo/action-clickerp_documents.action_document` | active | semua | Baru, Minta Tanda Tangan, Buka Spreadsheet, Sisipkan Data, Tanya AI | `addons/clickerp_documents/views/document_views.xml:38` | - |
| Unggah | `/odoo/action-clickerp_documents.action_upload_wizard` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru | `addons/clickerp_documents/views/central_views.xml:19` | - |
| Minta File | `/odoo/action-clickerp_documents.action_request_wizard` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru | `addons/clickerp_documents/wizard/wizard_views.xml:32` | - |
| Sampah | `/odoo/action-clickerp_documents.action_document_trash` | active | semua | Baru, Minta Tanda Tangan, Buka Spreadsheet, Sisipkan Data, Tanya AI | `addons/clickerp_documents/views/document_views.xml:71` | - |
| Konfigurasi ▸ Folder | `/odoo/action-clickerp_documents.action_folder` | active | semua | Baru, Beri / Hapus Bintang, Urutkan dengan AI, Unduh (.zip), Pindah ke Sampah | `addons/clickerp_documents/views/folder_views.xml:75` | - |
| Konfigurasi ▸ Sentralisasi File | `/odoo/action-clickerp_documents.action_central` | active | Administrator ClickERP | Baru | `addons/clickerp_documents/views/central_views.xml:3` | - |
| Konfigurasi ▸ Label | `/odoo/action-clickerp_documents.action_tag` | active | Administrator ClickERP | Baru | `addons/clickerp_documents/views/folder_views.xml:112` | - |
| Konfigurasi ▸ Pengaturan | `/odoo/action-clickerp_documents.action_settings` | active | Administrator ClickERP | Baru | `addons/clickerp_documents/views/folder_views.xml:127` | - |
| Spreadsheet Baru | `/odoo/action-clickerp_spreadsheet.action_new_wizard` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru | `addons/clickerp_spreadsheet/wizard/wizard_views.xml:38` | - |

### Helpdesk

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Helpdesk | `/odoo/action-clickerp_helpdesk.action_team_dashboard` | active | Direktur atau Pemilik, Agen Layanan Pelanggan, Manajer Layanan, +1 | Baru | `addons/clickerp_helpdesk/views/team_views.xml:71` | - |
| Kalibrasi ▸ Alat Pelanggan | `/odoo/action-clickerp_customer_calibration.action_unit` | active | Direktur atau Pemilik, Agen Layanan Pelanggan, Manajer Layanan, +1 | Baru, Buat Penawaran Kalibrasi, Isi Hasil Kalibrasi, Catat Sertifikat, Tunda atau Hentikan | `addons/clickerp_customer_calibration/views/unit_views.xml:3` | - |
| Kalibrasi ▸ Hasil Kalibrasi | `/odoo/action-clickerp_customer_calibration.action_result` | active | Direktur atau Pemilik, Agen Layanan Pelanggan, Manajer Layanan, +1 | Baru, Ajukan, Terbitkan, Kembalikan ke Teknisi, Tarik Kembali | `addons/clickerp_customer_calibration/views/result_views.xml:3` | - |
| Kartu Garansi | `/odoo/action-clickerp_warranty.action_warranty` | active | Direktur atau Pemilik, Agen Layanan Pelanggan, Manajer Layanan, +1 | Baru, Buat Penawaran Kalibrasi, Isi Hasil Kalibrasi, Catat Sertifikat, Tunda atau Hentikan | `addons/clickerp_warranty/views/unit_views.xml:52` | - |
| Tiket ▸ Tiket Saya | `/odoo/action-clickerp_helpdesk.action_ticket_mine` | partial | Direktur atau Pemilik, Agen Layanan Pelanggan, Manajer Layanan, +1 | Baru, Tutup Tiket, Kirim Laporan Kerja, Gabungkan, Artikel Bantu | `addons/clickerp_helpdesk/views/ticket_views.xml:65` | Tiket belum menyimpan produk, nomor seri, pesanan, atau garansi. |
| Tiket ▸ Semua Tiket | `/odoo/action-clickerp_helpdesk.action_ticket` | partial | Direktur atau Pemilik, Agen Layanan Pelanggan, Manajer Layanan, +1 | Baru, Tutup Tiket, Kirim Laporan Kerja, Gabungkan, Artikel Bantu | `addons/clickerp_helpdesk/views/ticket_views.xml:65` | Tiket belum menyimpan produk, nomor seri, pesanan, atau garansi. |
| Pelaporan ▸ Riwayat Klaim Garansi | `/odoo/action-clickerp_warranty.action_claims` | active | Direktur atau Pemilik, Agen Layanan Pelanggan, Manajer Layanan, +1 | Baru, Tutup Tiket, Kirim Laporan Kerja, Gabungkan, Artikel Bantu | `addons/clickerp_warranty/views/claim_views.xml:3` | - |
| Pelaporan ▸ Biaya Garansi | `/odoo/action-clickerp_warranty.action_cost` | active | Direktur atau Pemilik, Administrator ClickERP | Catat Ongkos, Buka Dokumennya | `addons/clickerp_warranty/views/cost_views.xml:27` | - |
| Pelaporan ▸ Analisis Tiket | `/odoo/action-clickerp_helpdesk.action_ticket_analysis` | active | Direktur atau Pemilik, Agen Layanan Pelanggan, Manajer Layanan, +1 | Tutup Tiket, Kirim Laporan Kerja, Gabungkan, Artikel Bantu, Klasifikasi AI | `addons/clickerp_helpdesk/views/ticket_views.xml:3` | - |
| Pelaporan ▸ Analisis Status SLA | `/odoo/action-clickerp_helpdesk.action_ticket_sla` | active | Direktur atau Pemilik, Agen Layanan Pelanggan, Manajer Layanan, +1 | - | `addons/clickerp_helpdesk/views/ticket_views.xml:183` | - |
| Pelaporan ▸ Rating Pelanggan | `/odoo/action-clickerp_helpdesk.action_ticket_rating` | active | Direktur atau Pemilik, Agen Layanan Pelanggan, Manajer Layanan, +1 | Baru, Tutup Tiket, Kirim Laporan Kerja, Gabungkan, Artikel Bantu | `addons/clickerp_helpdesk/views/ticket_views.xml:169` | - |
| Konfigurasi ▸ Templat Titik Ukur | `/odoo/action-clickerp_customer_calibration.action_template` | active | Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_customer_calibration/views/result_views.xml:170` | - |
| Konfigurasi ▸ Alasan Penolakan Garansi | `/odoo/action-clickerp_warranty.action_reason` | active | Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_warranty/views/term_views.xml:3` | - |
| Konfigurasi ▸ Aturan Garansi | `/odoo/action-clickerp_warranty.action_policy` | active | Manajer Layanan, Administrator ClickERP | - | `addons/clickerp_warranty/views/policy_views.xml:69` | Aksi server: tujuannya ditentukan saat diklik. |
| Konfigurasi ▸ Tim Helpdesk | `/odoo/action-clickerp_helpdesk.action_team` | active | Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_helpdesk/views/team_views.xml:88` | - |
| Konfigurasi ▸ Tahap | `/odoo/action-clickerp_helpdesk.action_stage` | active | Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_helpdesk/views/team_views.xml:105` | - |
| Konfigurasi ▸ Kebijakan SLA | `/odoo/action-clickerp_helpdesk.action_sla` | active | Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_helpdesk/views/team_views.xml:113` | - |
| Konfigurasi ▸ Tipe Tiket | `/odoo/action-clickerp_helpdesk.action_type` | active | Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_helpdesk/views/team_views.xml:121` | - |
| Konfigurasi ▸ Label | `/odoo/action-clickerp_helpdesk.action_tag` | active | Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_helpdesk/views/team_views.xml:124` | - |

### Insights

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Rekomendasi | `/odoo/action-clickerp_insights.action_page_inbox` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Sebelumnya, Berikutnya, Batal, Tutup, Buka daftarnya | `addons/clickerp_insights/static/src/workspace/workspace.js` | - |
| Prioritas | `/odoo/action-clickerp_insights.action_page_priority` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Sebelumnya, Berikutnya, Batal, Tutup, Buka daftarnya | `addons/clickerp_insights/static/src/workspace/workspace.js` | - |
| Analitik | `/odoo/action-clickerp_insights.action_page_analytics` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Sebelumnya, Berikutnya, Batal, Tutup, Buka daftarnya | `addons/clickerp_insights/static/src/workspace/workspace.js` | - |
| Riwayat | `/odoo/action-clickerp_insights.action_page_history` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Sebelumnya, Berikutnya, Batal, Tutup, Buka daftarnya | `addons/clickerp_insights/static/src/workspace/workspace.js` | - |
| Aturan | `/odoo/action-clickerp_insights.action_insight_rule` | active | Manajer SDM, Direktur atau Pemilik, Administrator ClickERP | Baru, Aktifkan, Buat Contoh Uji, Jalankan Uji, Coba pada Data Nyata | `addons/clickerp_insights/views/rule_views.xml:3` | - |
| Konfigurasi ▸ Bidang dan Pemilik Proses | `/odoo/action-clickerp_insights.action_insight_domain` | active | Direktur atau Pemilik, Administrator ClickERP | Baru | `addons/clickerp_insights/views/config_views.xml:3` | - |
| Konfigurasi ▸ Tindakan yang Diizinkan | `/odoo/action-clickerp_insights.action_insight_action` | active | Direktur atau Pemilik, Administrator ClickERP | Baru | `addons/clickerp_insights/views/config_views.xml:17` | - |
| Konfigurasi ▸ Catatan Tindakan | `/odoo/action-clickerp_insights.action_insight_run` | active | Direktur atau Pemilik, Administrator ClickERP | Baru | `addons/clickerp_insights/views/config_views.xml:32` | - |

### Studio

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Laporan | `/odoo/action-clickerp_studio.action_studio_report` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Buka laporan, Laporan Baru | `addons/clickerp_studio/views/studio_views.xml:4` | - |
| Otomasi | `/odoo/action-clickerp_studio.action_studio_automation` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Jalankan sekarang, Jeda, Aktifkan lagi, Otomasi Baru | `addons/clickerp_studio/views/studio_views.xml:41` | - |
| Kolom Kustom | `/odoo/action-clickerp_studio.action_studio_field` | active | Administrator ClickERP | Baru, Kolom Baru | `addons/clickerp_studio/views/field_views.xml:40` | - |

### Absensi

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Mode Kios | `/odoo/attendance-kiosk` | active | Staf SDM, Manajer SDM, Administrator ClickERP | - | `odoo/addons/hr_attendance/views/hr_attendance_view.xml:591` | Aksi server: tujuannya ditentukan saat diklik. |
| Laporan ▸ Absensi | `/odoo/attendance-report` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Validate, Tolak, Reset to Draft | `odoo/addons/hr_attendance/views/hr_attendance_view.xml:78` | - |
| Laporan ▸ Buku Cuti | `/odoo/absence-report` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_holidays_attendance/views/hr_leave_attendance_report_views.xml:4` | - |
| Absensiku | `/odoo/action-hr_attendance.hr_attendance_my_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Validate, Tolak, Reset to Draft | `odoo/addons/hr_attendance/views/hr_attendance_view.xml:78` | - |
| Manajemen ▸ Dashboard | `/odoo/attendances` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Validate, Tolak, Reset to Draft | `odoo/addons/hr_attendance/views/hr_attendance_view.xml:6` | - |
| Manajemen ▸ Absensi | `/odoo/action-hr_attendance.hr_attendance_management_action` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Validate, Tolak, Reset to Draft | `odoo/addons/hr_attendance/views/hr_attendance_view.xml:516` | - |
| Manajemen ▸ Karyawan | `/odoo/action-hr_attendance.action_attendance_employee_view_access` | active | Staf SDM, Manajer SDM, Administrator ClickERP | - | `odoo/addons/hr_attendance/views/hr_employee_view.xml:108` | Aksi server: tujuannya ditentukan saat diklik. |
| Manajemen ▸ Masalah Absensi | `/odoo/action-clickerp_hcm_time.action_issue` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Perbaiki, Biarkan, Buka Lagi | `addons/clickerp_hcm_time/views/issue_views.xml:3` | - |
| Manajemen ▸ Impor Mesin Absen | `/odoo/action-clickerp_hcm_time.action_import` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Masukkan ke Absensi, Periksa Ulang, Unduh Baris Bermasalah | `addons/clickerp_hcm_time/views/import_views.xml:39` | - |
| Konfigurasi ▸ Onboarding | `/odoo/action-hr_attendance.action_try_kiosk` | active | Manajer SDM, Administrator ClickERP | - | `odoo/addons/hr_attendance/views/hr_attendance_view.xml:647` | Aksi server: tujuannya ditentukan saat diklik. |
| Konfigurasi ▸ Time Types | `/odoo/action-hr_work_entry.hr_work_entry_type_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_work_entry/views/hr_work_entry_type_views.xml:33` | - |
| Konfigurasi ▸ Automatic Rules | `/odoo/action-hr_work_entry.hr_time_rule_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_work_entry/views/hr_time_rule_views.xml:138` | - |
| Konfigurasi ▸ Pengaturan | `/odoo/action-hr_attendance.action_hr_attendance_settings` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | - |
| Lembur | `/odoo/action-clickerp_payroll_policy.action_overtime_mine` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Ajukan, Setujui, Tolak, Kembalikan ke Draf | `addons/clickerp_payroll_policy/views/overtime_views.xml:3` | - |
| Koreksi Absensi | `/odoo/action-clickerp_hcm_time.action_correction` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Ajukan, Setujui, Tolak, Tarik ke Draf | `addons/clickerp_hcm_time/views/correction_views.xml:39` | - |

### Cuti

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Waktu Saya ▸ Hari Libur | `/odoo/time-off` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Setujui, Validasi, Kembali ke Persetujuan, Tolak, Batal | `odoo/addons/hr_holidays/views/hr_leave_views.xml:351` | - |
| Waktu Saya ▸ Permintaan | `/odoo/action-hr_holidays.hr_leave_allocation_action_my` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru, Setujui, Validasi, Tolak, Alokasi Kelompok Baru | `odoo/addons/hr_holidays/views/hr_leave_allocation_views.xml:350` | - |
| Overview | `/odoo/time-off-overview` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | - | `odoo/addons/hr_holidays/report/hr_leave_report_calendar.xml:3` | - |
| Manajemen ▸ Cuti | `/odoo/time-off-approval` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Setujui, Validasi, Kembali ke Persetujuan, Tolak | `odoo/addons/hr_holidays/views/hr_leave_views.xml:734` | - |
| Manajemen ▸ Alokasi | `/odoo/action-hr_holidays.hr_leave_allocation_action_approve_department` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Setujui, Validasi, Tolak, Alokasi Kelompok Baru | `odoo/addons/hr_holidays/views/hr_leave_allocation_views.xml:411` | - |
| Laporan ▸ berdasarkan Karyawan | `/odoo/action-hr_holidays.action_hr_leave_employee_report` | active | Staf SDM, Manajer SDM, Administrator ClickERP | - | `odoo/addons/hr_holidays/views/hr_holidays_views.xml:68` | - |
| Laporan ▸ berdasarkan Tipe | `/odoo/action-hr_holidays.action_hr_leave_report` | active | Staf SDM, Manajer SDM, Administrator ClickERP | - | `odoo/addons/hr_holidays/report/hr_leave_reports.xml:35` | - |
| Laporan ▸ Saldo | `/odoo/action-hr_holidays.action_hr_holidays_by_employee_and_type_report` | active | Manajer SDM, Administrator ClickERP | - | `odoo/addons/hr_holidays/views/hr_holidays_views.xml:82` | Aksi server: tujuannya ditentukan saat diklik. |
| Konfigurasi ▸ Tipe Waktu | `/odoo/action-hr_holidays.open_view_work_entry_type` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_work_entry/views/hr_work_entry_type_views.xml:33` | - |
| Konfigurasi ▸ Rencana Akrual | `/odoo/action-hr_holidays.open_view_accrual_plans` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_holidays/views/hr_leave_accrual_views.xml:141` | - |
| Konfigurasi ▸ Libur Perusahaan | `/odoo/action-hr_holidays.open_view_public_holiday` | active | Manajer SDM, Administrator ClickERP | Baru, Muat Hari Libur Nasional | `odoo/addons/hr_holidays/views/resource_views.xml:25` | - |
| Konfigurasi ▸ Hari Libur Wajib | `/odoo/action-hr_holidays.hr_leave_mandatory_day_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_holidays/views/hr_leave_mandatory_day_views.xml:24` | - |
| Konfigurasi ▸ Jenis Aktivitas | `/odoo/action-hr_holidays.mail_activity_type_action_config_hr_holidays` | disabled | - | Baru | `odoo/addons/mail/views/mail_activity_views.xml:61` | Hanya tampil dalam mode pengembang. |
| Konfigurasi ▸ Aturan Otomatis | `/odoo/action-hr_work_entry.hr_time_rule_action` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_work_entry/views/hr_time_rule_views.xml:138` | - |
| Konfigurasi ▸ Isi Hari Libur | `/odoo/action-clickerp_hcm_time.action_holiday_load` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_hcm_time/wizard/holiday_views.xml:3` | - |

### Penjualan

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Sewa Alat ▸ Kalender Sewa | `/odoo/kalender-sewa` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +4 | Serahkan, Terima Kembali, Tagihkan Hari Tambahan, Tidak Ditagih, Kembalikan Deposit | `addons/clickerp_rental/views/rental_views.xml:3` | Judul aplikasi di bilah atas: Sales. |
| Sewa Alat ▸ Jadwal Sewa | `/odoo/sewa` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +4 | Baru, Serahkan, Terima Kembali, Tagihkan Hari Tambahan, Tidak Ditagih | `addons/clickerp_rental/views/rental_views.xml:68` | Judul aplikasi di bilah atas: Sales. |
| Sewa Alat ▸ Alat dan Tarif | `/odoo/action-clickerp_rental.action_rental_equipment` | active | Manajer Penjualan, Administrator ClickERP | Baru, Serah Terima | `addons/clickerp_rental/views/equipment_views.xml:28` | Judul aplikasi di bilah atas: Sales. |
| Order ▸ Pengajuan Diskon | `/odoo/action-clickerp_quotation.action_discount` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Setujui, Tolak, Buka Penawaran, Tarik Pengajuan | `addons/clickerp_quotation/views/discount_views.xml:109` | Judul aplikasi di bilah atas: Sales. |
| Order ▸ Profil Sales Saya | `/odoo/action-clickerp_quotation.action_profile_mine` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | - | `addons/clickerp_quotation/views/menus.xml:5` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Sales. |
| Order ▸ Pinjaman Demo | `/odoo/action-clickerp_demo_loan.action_loan` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Siapkan, Unit Kembali, Jadi Dibeli, Cetak Tanda Terima | `addons/clickerp_demo_loan/views/loan_views.xml:38` | Judul aplikasi di bilah atas: Sales. |
| Order ▸ Pengajuan Syarat Khusus | `/odoo/action-clickerp_sale_control.action_exception` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Setujui, Tolak, Buka Penawaran, Tarik Pengajuan | `addons/clickerp_sale_control/views/exception_views.xml:71` | Judul aplikasi di bilah atas: Sales. |
| Order ▸ Alat Pelanggan | `/odoo/action-clickerp_customer_calibration.action_unit_sale` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | - | `addons/clickerp_customer_calibration/views/menus.xml:3` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Sales. |
| Order ▸ Konfirmasi Order | `/odoo/action-clickerp_order_confirm.action_confirmation` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +4 | Baru, Buka Pesanan | `addons/clickerp_order_confirm/views/confirmation_views.xml:3` | Judul aplikasi di bilah atas: Sales. |
| Order ▸ Titipan ke Pelanggan ▸ Penerima Titipan | `/odoo/action-clickerp_consignment.action_point` | partial | - | Baru, Catat yang Laku, Kirim Barang, Tarik Kembali | `addons/clickerp_consignment/views/point_views.xml:30` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Sales. Menunya tampil setelah arahnya dinyalakan di Pengaturan ▸ Inventaris ▸ Titip Jual. |
| Order ▸ Titipan ke Pelanggan ▸ Barang di Titipan | `/odoo/action-clickerp_consignment.action_stock` | partial | - | Baru | `addons/clickerp_consignment/views/point_views.xml:101` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Sales. Menunya tampil setelah arahnya dinyalakan di Pengaturan ▸ Inventaris ▸ Titip Jual. |
| Order ▸ Titipan ke Pelanggan ▸ Catatan Titipan | `/odoo/action-clickerp_consignment.action_note` | partial | - | Baru, Siapkan Transfer, Buat Pesanan, Batalkan | `addons/clickerp_consignment/views/point_views.xml:81` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Sales. Menunya tampil setelah arahnya dinyalakan di Pengaturan ▸ Inventaris ▸ Titip Jual. |
| Order ▸ Kartu Garansi | `/odoo/action-clickerp_warranty.action_warranty` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Buat Penawaran Kalibrasi, Isi Hasil Kalibrasi, Catat Sertifikat, Tunda atau Hentikan | `addons/clickerp_warranty/views/unit_views.xml:52` | Judul aplikasi di bilah atas: Sales. |
| Order ▸ Barang Pesanan | `/odoo/action-clickerp_order_supply.action_order_line_supply` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru | `addons/clickerp_order_supply/views/sale_views.xml:16` | Judul aplikasi di bilah atas: Sales. |
| Order ▸ Tahap Pembayaran | `/odoo/action-clickerp_payment_stage.action_stage` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `addons/clickerp_payment_stage/views/stage_views.xml:59` | Judul aplikasi di bilah atas: Sales. |
| Order ▸ Penawaran | `/odoo/sales` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Cetak Transaksi, Batalkan Transaksi, Buat Faktur, Kirim | `odoo/addons/sale/views/sale_order_views.xml:1199` | Judul aplikasi di bilah atas: Sales. |
| Order ▸ Order | `/odoo/orders` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Cetak Transaksi, Batalkan Transaksi, Buat Faktur, Kirim | `odoo/addons/sale/views/sale_order_views.xml:1199` | Judul aplikasi di bilah atas: Sales. Setelah konfirmasi, harga di bawah batas dan termin yang lebih berisiko harus diajukan dulu. |
| Order ▸ Layanan & Material | `/odoo/action-sale.action_service_material` | disabled | - | Baru | `odoo/addons/sale/views/account_analytic_line_views.xml:27` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Sales. |
| Order ▸ Pelanggan | `/odoo/customers` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru | `odoo/odoo/addons/base/views/res_partner_views.xml:13` | Judul aplikasi di bilah atas: Sales. |
| Produk ▸ Produk | `/odoo/products` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Verifikasi Teknis, Ajukan Tinjauan, Setujui Produk, Aktifkan Produk | `odoo/addons/account/views/product_view.xml:4` | Judul aplikasi di bilah atas: Sales. |
| Produk ▸ Atribut | `/odoo/attributes` | disabled | - | Baru | `odoo/addons/product/views/product_attribute_views.xml:3` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. Judul aplikasi di bilah atas: Sales. |
| Produk ▸ Daftar Harga | `/odoo/pricelists` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Cetak | `odoo/addons/product/views/product_pricelist_views.xml:16` | Judul aplikasi di bilah atas: Sales. |
| Produk ▸ Produk Ganda ▸ Produk | `/odoo/action-clickerp_product_dedupe.action_product_pairs` | active | Administrator ClickERP | Baru, Bandingkan & Gabung, Bukan Duplikat, Tinjau Lagi, Pindai Sekarang | `addons/clickerp_product_dedupe/views/pair_views.xml:3` | Judul aplikasi di bilah atas: Sales. |
| Produk ▸ Produk Ganda ▸ Kategori | `/odoo/action-clickerp_product_dedupe.action_category_pairs` | active | Administrator ClickERP | Baru, Bandingkan & Gabung, Bukan Duplikat, Tinjau Lagi, Pindai Sekarang | `addons/clickerp_product_dedupe/views/pair_views.xml:62` | Judul aplikasi di bilah atas: Sales. |
| Produk ▸ Produk Ganda ▸ Jejak Penggabungan | `/odoo/action-clickerp_product_dedupe.action_merge_logs` | active | Administrator ClickERP | Baru, Buka yang Dipertahankan | `addons/clickerp_product_dedupe/views/pair_views.xml:121` | Judul aplikasi di bilah atas: Sales. |
| Laporan ▸ Biaya Garansi | `/odoo/action-clickerp_warranty.action_cost` | active | Manajer Penjualan, Direktur atau Pemilik, Administrator ClickERP | Catat Ongkos, Buka Dokumennya | `addons/clickerp_warranty/views/cost_views.xml:27` | Judul aplikasi di bilah atas: Sales. |
| Laporan ▸ Sales | `/odoo/action-sale.action_order_report_all` | active | Manajer Penjualan, Direktur atau Pemilik, Administrator ClickERP | - | `odoo/addons/sale/report/sale_report_views.xml:52` | Judul aplikasi di bilah atas: Sales. |
| Laporan ▸ Salesperson | `/odoo/action-sale.action_order_report_salesperson` | active | Manajer Penjualan, Direktur atau Pemilik, Administrator ClickERP | - | `odoo/addons/sale/views/sale_menus.xml:78` | Judul aplikasi di bilah atas: Sales. |
| Laporan ▸ Produk | `/odoo/action-sale.action_order_report_products` | active | Manajer Penjualan, Direktur atau Pemilik, Administrator ClickERP | - | `odoo/addons/sale/views/sale_menus.xml:82` | Judul aplikasi di bilah atas: Sales. |
| Laporan ▸ Pelanggan | `/odoo/action-sale.action_order_report_customers` | active | Manajer Penjualan, Direktur atau Pemilik, Administrator ClickERP | - | `odoo/addons/sale/views/sale_menus.xml:86` | Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Format Penawaran | `/odoo/action-clickerp_quotation.action_layout_current` | active | Manajer Penjualan, Administrator ClickERP | - | `addons/clickerp_quotation/views/menus.xml:3` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Profil Sales | `/odoo/action-clickerp_quotation.action_profile` | active | Manajer Penjualan, Administrator ClickERP | Baru | `addons/clickerp_quotation/views/profile_views.xml:42` | Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Pinjaman Demo | `/odoo/action-clickerp_demo_loan.action_rule` | active | Manajer Penjualan, Administrator ClickERP | - | `addons/clickerp_demo_loan/views/loan_views.xml:82` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Aturan Sewa | `/odoo/action-clickerp_rental.action_rental_rule` | active | Manajer Penjualan, Administrator ClickERP | - | `addons/clickerp_rental/views/menus.xml:7` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Kendali Penjualan | `/odoo/action-clickerp_sale_control.action_control_current` | active | Manajer Penjualan, Administrator ClickERP | - | `addons/clickerp_sale_control/views/control_views.xml:65` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Sales. Standar berlaku untuk penawaran draf dan terkirim; pesanan yang sudah dikonfirmasi tidak diperiksa ulang. |
| Konfigurasi ▸ Kalibrasi Ulang | `/odoo/action-clickerp_customer_calibration.action_policy` | active | Manajer Penjualan, Administrator ClickERP | - | `addons/clickerp_customer_calibration/views/menus.xml:4` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Kurir dan Ekspedisi | `/odoo/action-clickerp_order_confirm.action_expedition` | active | Manajer Penjualan, Administrator ClickERP | Baru | `addons/clickerp_order_confirm/views/confirmation_views.xml:88` | Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Aturan Garansi | `/odoo/action-clickerp_warranty.action_policy` | active | Manajer Penjualan, Administrator ClickERP | - | `addons/clickerp_warranty/views/policy_views.xml:70` | Aksi server: tujuannya ditentukan saat diklik. Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Termin Bertahap | `/odoo/action-clickerp_payment_stage.action_staged_terms` | active | Administrator ClickERP | Baru | `odoo/addons/account/views/account_payment_term_views.xml:18` | Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Pengaturan | `/odoo/action-sale.action_sale_config_settings` | active | Administrator ClickERP | Baru | `odoo/addons/sale/wizard/res_config_settings_views.xml:4` | Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Tim | `/odoo/action-sales_team.crm_team_action_config` | active | Manajer Penjualan, Administrator ClickERP | Baru, Tugaskan Lead | `odoo/addons/sales_team/views/crm_team_views.xml:95` | Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Pembayaran | `/odoo/payment-providers` | active | Administrator ClickERP | Baru | `odoo/addons/payment/views/payment_provider_views.xml:276` | Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Order Penjualan ▸ Template | `/odoo/action-sale_management.sale_order_template_action` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/addons/sale_management/views/sale_order_template_views.xml:281` | Judul aplikasi di bilah atas: Sales. |
| Konfigurasi ▸ Order Penjualan ▸ Header/Footer | `/odoo/action-sale_pdf_quote_builder.quotation_document_action` | active | Manajer Penjualan, Administrator ClickERP | Baru | `odoo/addons/sale_pdf_quote_builder/views/quotation_document_views.xml:72` | Judul aplikasi di bilah atas: Sales. |
| Promotions ▸ Diskon & Loyalitas | `/odoo/discount-loyalty` | active | Manajer Penjualan, Administrator ClickERP | Baru, Buat Kupon, Buat Gift Card, Buat eWallet | `odoo/addons/loyalty/views/loyalty_program_views.xml:216` | Judul aplikasi di bilah atas: Sales. |
| Promotions ▸ Gift card & eWallet | `/odoo/gift-cards-ewallet` | active | Manajer Penjualan, Administrator ClickERP | Baru, Buat Kupon, Buat Gift Card, Buat eWallet | `odoo/addons/loyalty/views/loyalty_program_views.xml:216` | Judul aplikasi di bilah atas: Sales. |

### Ringkasan

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Ringkasan | `/odoo/ringkasan` | active | semua | Coba lagi, Buka laporan sumber, Tampilkan sebagai tabel, Lihat semua, Cara memakai dashboard | `addons/clickerp_dashboard/static/src/dashboard/dashboard.js` | - |

### Layanan Lapangan

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Layanan Lapangan | `/odoo/action-clickerp_field_service.action_fsm_task` | active | Agen Layanan Pelanggan, Manajer Layanan, Administrator ClickERP | Baru, Mulai Timer, Hentikan Timer, Navigasi, Tandai Selesai | `addons/clickerp_field_service/views/task_views.xml:62` | - |
| Tugas | `/odoo/action-clickerp_field_service.action_fsm_task` | partial | Agen Layanan Pelanggan, Manajer Layanan, Administrator ClickERP | Baru, Mulai Timer, Hentikan Timer, Navigasi, Tandai Selesai | `addons/clickerp_field_service/views/task_views.xml:62` | Produk dan nomor seri tidak terbawa dari tiket, dan tiketnya tidak ikut selesai. |
| Rute Hari Ini | `/odoo/action-clickerp_field_service.action_fsm_route` | active | Agen Layanan Pelanggan, Manajer Layanan, Administrator ClickERP | Baru, Mulai Timer, Hentikan Timer, Navigasi, Tandai Selesai | `addons/clickerp_field_service/views/task_views.xml:62` | - |
| Konfigurasi ▸ Proyek | `/odoo/action-clickerp_field_service.action_fsm_project` | active | Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_field_service/views/task_views.xml:135` | - |
| Konfigurasi ▸ Templat Lembar Kerja | `/odoo/action-clickerp_field_service.action_wtpl` | active | Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_field_service/views/task_views.xml:159` | - |

### Otomasi Pemasaran

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Kampanye | `/odoo/action-clickerp_marketing_automation.action_campaign` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Mulai, Hentikan, Tes, Daftarkan Peserta | `addons/clickerp_marketing_automation/views/campaign_views.xml:113` | - |
| Pelaporan ▸ Pelacak Tautan | `/odoo/action-clickerp_marketing_automation.action_link_tracker` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Download QR Code, Kunjungi Halaman | `odoo/addons/link_tracker/views/link_tracker_views.xml:73` | - |
| Pelaporan ▸ Jejak | `/odoo/action-clickerp_marketing_automation.action_trace` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | - | `addons/clickerp_marketing_automation/views/report_views.xml:3` | - |
| Pelaporan ▸ Peserta | `/odoo/action-clickerp_marketing_automation.action_participant` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru, Reset | `addons/clickerp_marketing_automation/views/activity_views.xml:130` | - |
| Pelaporan ▸ Statistik Pesan | `/odoo/action-clickerp_marketing_automation.action_activity_stats` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `addons/clickerp_marketing_automation/views/activity_views.xml:81` | - |
| Konfigurasi ▸ Filter Favorit | `/odoo/action-clickerp_marketing_automation.action_favorite_filters` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/ir_filters_views.xml:43` | - |

### Payroll

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Komisi ▸ Komisi Bulanan | `/odoo/action-clickerp_hcm_commission.action_period` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru, Kirim untuk Diperiksa, Hitung Ulang, Setujui dan Kunci, Tarik untuk Diperbaiki | `addons/clickerp_hcm_commission/views/period_views.xml:3` | - |
| Komisi ▸ Total Komisi | `/odoo/action-clickerp_hcm_commission.action_total` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru | `addons/clickerp_hcm_commission/views/total_views.xml:3` | - |
| Komisi ▸ Komisi per Karyawan | `/odoo/action-clickerp_hcm_commission.action_statement` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru | `addons/clickerp_hcm_commission/views/period_views.xml:68` | - |
| Komisi ▸ Pembagian Komisi | `/odoo/action-clickerp_hcm_commission.action_split` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_hcm_commission/views/split_views.xml:3` | - |
| Dashboard | `/odoo/action-clickerp_payroll.action_dashboard` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_payroll/views/warning_views.xml:3` | - |
| Karyawan ▸ Karyawan | `/odoo/action-clickerp_payroll.action_payroll_employees` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Undang, Perjalanan, Rencana Peluncuran | `odoo/addons/hr/views/hr_employee_views.xml:526` | - |
| Slip Gaji ▸ Kejanggalan | `/odoo/action-clickerp_hcm_payroll.action_finding` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru, Terima Penjelasannya, Buka Sumbernya, Buka Lagi | `addons/clickerp_hcm_payroll/views/finding_views.xml:3` | - |
| Slip Gaji ▸ Kasbon | `/odoo/action-clickerp_hcm_payroll.action_advance` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru, Ajukan, Setujui, Tolak, Bayarkan | `addons/clickerp_hcm_payroll/views/advance_views.xml:3` | - |
| Slip Gaji ▸ Rekap Setoran | `/odoo/action-clickerp_hcm_payroll.action_deposit` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru, Sudah Disetor, Batalkan Tanda Setor, Unduh Excel | `addons/clickerp_hcm_payroll/views/deposit_views.xml:3` | - |
| Slip Gaji ▸ Pay Run | `/odoo/action-clickerp_payroll.action_payslip_run` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru, Minta Persetujuan, Kirim untuk Diperiksa, Setujui Gaji, Kunci | `addons/clickerp_payroll/views/payslip_run_views.xml:3` | - |
| Slip Gaji ▸ Mulai Pay Run | `/odoo/action-clickerp_payroll.action_run_wizard` | partial | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_payroll/wizard/payslip_wizard_views.xml:3` | Karyawan yang sudah diarsipkan ikut pay run bulan terakhirnya bila kontraknya punya tanggal akhir. |
| Slip Gaji ▸ Slip Gaji | `/odoo/action-clickerp_payroll.action_payslip` | partial | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru, Kirim untuk Diperiksa, Setujui Gaji, Kunci, Tarik untuk Diperbaiki | `addons/clickerp_payroll/views/payslip_views.xml:3` | Karyawan belum punya menu untuk membuka slipnya sendiri. |
| Slip Gaji ▸ Penyesuaian Slip Gaji | `/odoo/action-clickerp_payroll.action_attachment` | partial | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru, Selesai, Berjalan | `addons/clickerp_payroll/views/attachment_views.xml:3` | THR dan sisa kasbon tidak dihitung; jumlahnya diketik. Lembur dihitung lewat Kebijakan Penggajian bila diberlakukan. |
| Slip Gaji ▸ Siapkan THR | `/odoo/action-clickerp_payroll_policy.action_thr_wizard` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_payroll_policy/wizard/thr_wizard_views.xml:3` | - |
| Cuti | `/odoo/action-clickerp_payroll.action_payroll_leaves` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru, Setujui, Validasi, Kembali ke Persetujuan, Tolak | `odoo/addons/hr_holidays/views/hr_leave_views.xml:734` | - |
| Laporan ▸ Slip Gaji ▸ Slip Gaji | `/odoo/action-clickerp_payroll.action_report_payslip_lines` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | - | `addons/clickerp_payroll/views/report_views.xml:9` | - |
| Laporan ▸ Slip Gaji ▸ Hari Kerja | `/odoo/action-clickerp_payroll.action_report_worked_days` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | - | `addons/clickerp_payroll/views/report_views.xml:43` | - |
| Laporan ▸ Slip Gaji ▸ Input Lain | `/odoo/action-clickerp_payroll.action_report_inputs` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | - | `addons/clickerp_payroll/views/report_views.xml:60` | - |
| Laporan ▸ Log ▸ Potret Gaji | `/odoo/action-clickerp_hcm_payroll.action_snapshot` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_hcm_payroll/views/snapshot_views.xml:3` | - |
| Laporan ▸ Log ▸ Jejak Audit | `/odoo/action-clickerp_payroll.action_audit_trail` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_payroll/views/report_views.xml:70` | - |
| Laporan ▸ Rekap Pajak Tahunan | `/odoo/action-clickerp_payroll_id.action_tax_recap` | active | Manajer SDM, Administrator ClickERP | Baru, Unduh Excel, Hitung Ulang | `addons/clickerp_payroll_id/views/tax_recap_views.xml:3` | - |
| Konfigurasi ▸ Aturan Hak Akhir | `/odoo/action-clickerp_hcm_severance.action_severance_rule` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_hcm_severance/views/severance_views.xml:107` | - |
| Konfigurasi ▸ Dashboard ▸ Peringatan | `/odoo/action-clickerp_payroll.action_warning` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_payroll/views/warning_views.xml:24` | - |
| Konfigurasi ▸ Gaji ▸ Pemeriksaan Tarif | `/odoo/action-clickerp_hcm_payroll.action_tariff` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_hcm_payroll/views/regulation_views.xml:3` | - |
| Konfigurasi ▸ Gaji ▸ Skema Komisi | `/odoo/action-clickerp_hcm_commission.action_plan` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_hcm_commission/views/plan_views.xml:3` | - |
| Konfigurasi ▸ Gaji ▸ Tipe Struktur | `/odoo/action-clickerp_payroll.action_structure_type` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_payroll/views/structure_views.xml:3` | - |
| Konfigurasi ▸ Gaji ▸ Struktur | `/odoo/action-clickerp_payroll.action_structure` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_payroll/views/structure_views.xml:38` | - |
| Konfigurasi ▸ Gaji ▸ Aturan | `/odoo/action-clickerp_payroll.action_salary_rule` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_payroll/views/salary_rule_views.xml:3` | - |
| Konfigurasi ▸ Gaji ▸ Kategori Aturan | `/odoo/action-clickerp_payroll.action_category` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_payroll/views/structure_views.xml:81` | - |
| Konfigurasi ▸ Gaji ▸ Parameter Aturan | `/odoo/action-clickerp_payroll.action_rule_parameter` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_payroll/views/salary_rule_views.xml:74` | - |
| Konfigurasi ▸ Manajemen Waktu ▸ Tipe Waktu | `/odoo/action-clickerp_payroll.action_time_type` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr_work_entry/views/hr_work_entry_type_views.xml:33` | - |
| Konfigurasi ▸ Manajemen Waktu ▸ Jadwal Kerja | `/odoo/action-clickerp_payroll.action_working_schedule` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/resource/views/resource_calendar_views.xml:87` | - |
| Konfigurasi ▸ Manajemen Waktu ▸ Hari Libur Perusahaan | `/odoo/action-clickerp_payroll.action_company_holidays` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/resource/views/resource_calendar_leaves_views.xml:58` | - |
| Konfigurasi ▸ Kontrak ▸ Tipe Karyawan | `/odoo/action-clickerp_payroll.action_employee_type` | active | Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/hr/views/hr_employee_type_views.xml:4` | - |
| Konfigurasi ▸ Kebijakan Penggajian | `/odoo/action-clickerp_payroll_policy.action_policy` | active | Manajer SDM, Administrator ClickERP | Baru, Coba Hitung, Berlakukan, Ubah Mulai Bulan Depan, Hentikan | `addons/clickerp_payroll_policy/views/policy_views.xml:3` | - |
| Konfigurasi ▸ Aturan THR | `/odoo/action-clickerp_payroll_policy.action_thr_policy` | active | Manajer SDM, Administrator ClickERP | - | `addons/clickerp_payroll_policy/views/menus.xml:7` | Aksi server: tujuannya ditentukan saat diklik. |
| Kehadiran ▸ Pengajuan Lembur | `/odoo/action-clickerp_payroll_policy.action_overtime_all` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru, Ajukan, Setujui, Tolak, Kembalikan ke Draf | `addons/clickerp_payroll_policy/views/overtime_views.xml:3` | - |
| Kehadiran ▸ Terlambat dan Tidak Hadir | `/odoo/action-clickerp_payroll_policy.action_exception` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru, Dipotong, Dinas Luar, Lupa Absen, Tidak Dipotong | `addons/clickerp_payroll_policy/views/attendance_exception_views.xml:3` | - |

### Pelacak Link

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Pelacak Link | `/odoo/action-link_tracker.link_tracker_action` | disabled | - | Baru, Download QR Code, Kunjungi Halaman | `odoo/addons/link_tracker/views/link_tracker_views.xml:73` | Hanya tampil dalam mode pengembang. |
| UTMs ▸ Kampanye | `/odoo/action-utm.utm_campaign_action` | disabled | - | Baru, Email Baru, New SMS | `odoo/addons/utm/views/utm_campaign_views.xml:54` | Hanya tampil dalam mode pengembang. |
| UTMs ▸ Medium | `/odoo/action-utm.utm_medium_action` | disabled | - | Baru | `odoo/addons/utm/views/utm_medium_views.xml:3` | Hanya tampil dalam mode pengembang. |
| UTMs ▸ Sumber | `/odoo/action-utm.utm_source_action` | disabled | - | Baru | `odoo/addons/utm/views/utm_source_views.xml:3` | Hanya tampil dalam mode pengembang. |

### Produk Intelijen

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Kehadiran Digital ▸ Peta Kehadiran | `/odoo/action-clickerp_pi_content.action_pi_presence_map` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Semua, Tautan rusak (), Usang (), Belum tampil (), Muat ulang | `addons/clickerp_pi_content/static/src/presence/presence.js` | - |
| Kehadiran Digital ▸ Website | `/odoo/action-clickerp_pi_content.action_pi_website` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Periksa Tautan Sekarang | `addons/clickerp_pi_content/views/website_views.xml:3` | - |
| Kehadiran Digital ▸ Halaman Produk per Website | `/odoo/action-clickerp_pi_content.action_pi_product_website` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Periksa Sekarang, Ganti Alamat | `addons/clickerp_pi_content/views/website_views.xml:84` | - |
| Kehadiran Digital ▸ Tempel Daftar URL | `/odoo/action-clickerp_pi_content.action_pi_content_url_wizard` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `addons/clickerp_pi_content/wizard/wizard_views.xml:3` | - |
| Kehadiran Digital ▸ Publikasi | `/odoo/action-clickerp_pi_content.action_pi_publication` | partial | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Salin Paket Terbit, Catat Terbit, Periksa Sekarang, Terbitkan Versi Terbaru | `addons/clickerp_pi_content/views/publication_views.xml:3` | Alamat halaman dicatat, tetapi isinya disalin manual ke website. |
| Kehadiran Digital ▸ Riwayat Alamat | `/odoo/action-clickerp_pi_content.action_pi_url_history` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `addons/clickerp_pi_content/views/url_history_views.xml:3` | - |
| Kehadiran Digital ▸ Pemeriksa Tautan | `/odoo/action-clickerp_pi_content.action_pi_link_check` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru | `addons/clickerp_pi_content/views/website_views.xml:162` | - |
| Analitik ▸ Permintaan | `/odoo/action-clickerp_pi_analytics.action_pi_analytics_demand` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +3 | Muat ulang, Arti angka ini, Buka | `addons/clickerp_pi_analytics/static/src/dashboard/dashboard.js` | - |
| Analitik ▸ Sourcing | `/odoo/action-clickerp_pi_analytics.action_pi_analytics_sourcing` | active | Manajer Penjualan, Staf Pembelian, Manajer Pembelian & Gudang, +4 | Muat ulang, Arti angka ini, Buka | `addons/clickerp_pi_analytics/static/src/dashboard/dashboard.js` | - |
| Analitik ▸ Komersial | `/odoo/action-clickerp_pi_analytics.action_pi_analytics_commercial` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Muat ulang, Arti angka ini, Buka | `addons/clickerp_pi_analytics/static/src/dashboard/dashboard.js` | - |
| Analitik ▸ Konten | `/odoo/action-clickerp_pi_analytics.action_pi_analytics_content` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Muat ulang, Arti angka ini, Buka | `addons/clickerp_pi_analytics/static/src/dashboard/dashboard.js` | - |
| Analitik ▸ Kehadiran Digital | `/odoo/action-clickerp_pi_analytics.action_pi_analytics_presence` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Muat ulang, Arti angka ini, Buka | `addons/clickerp_pi_analytics/static/src/dashboard/dashboard.js` | - |
| Analitik ▸ Katalog Metrik | `/odoo/action-clickerp_pi_analytics.action_pi_metric` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru | `addons/clickerp_pi_analytics/views/metric_views.xml:3` | - |
| Produk ▸ Produk & Kelayakan | `/odoo/action-clickerp_pi_core.action_pi_products` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Verifikasi Teknis, Ajukan Tinjauan, Setujui Produk, Aktifkan Produk | `odoo/addons/product/views/product_template_views.xml:3` | - |
| Produk ▸ Kandidat Produk | `/odoo/action-clickerp_pi_core.action_pi_candidates` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Verifikasi Teknis, Ajukan Tinjauan, Setujui Produk, Aktifkan Produk | `odoo/addons/product/views/product_template_views.xml:3` | - |
| Produk ▸ Verifikasi Teknis | `/odoo/action-clickerp_pi_core.action_pi_verification` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Nyatakan Lulus, Lulus Bersyarat, Nyatakan Gagal | `addons/clickerp_pi_core/views/product_views.xml:110` | - |
| Produk ▸ Produsen | `/odoo/action-clickerp_pi_core.action_pi_manufacturer` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru | `addons/clickerp_pi_core/views/config_views.xml:59` | - |
| Produk ▸ Dossier Produk | `/odoo/action-clickerp_pi_dossier.action_pi_dossier_products` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Verifikasi Teknis, Ajukan Tinjauan, Setujui Produk, Aktifkan Produk | `addons/clickerp_pi_dossier/views/product_views.xml:45` | - |
| Produk ▸ Spesifikasi Produk | `/odoo/action-clickerp_pi_dossier.action_pi_product_spec` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Verifikasi, Batalkan Verifikasi | `addons/clickerp_pi_dossier/views/spec_views.xml:80` | - |
| Produk ▸ Relasi Produk | `/odoo/action-clickerp_pi_dossier.action_pi_product_relation` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru | `addons/clickerp_pi_dossier/views/relation_views.xml:3` | - |
| Produk ▸ Dampak Perubahan Spesifikasi | `/odoo/action-clickerp_pi_dossier.action_pi_spec_impact` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Buka Penawaran, Tandai Sudah Diperiksa | `addons/clickerp_pi_dossier/views/impact_views.xml:3` | - |
| Produk ▸ Aplikasi Produk | `/odoo/action-clickerp_pi_dossier.action_pi_product_application` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru | `addons/clickerp_pi_dossier/views/knowledge_views.xml:3` | - |
| Produk ▸ FAQ Produk | `/odoo/action-clickerp_pi_dossier.action_pi_product_faq` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru | `addons/clickerp_pi_dossier/views/knowledge_views.xml:21` | - |
| Produk ▸ Kategori Produk | `/odoo/action-clickerp_pi_measure.action_catalog_category` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Peraturan Penyimpanan | `addons/clickerp_pi_measure/views/category_views.xml:25` | - |
| Produk ▸ Usulkan Kategori | `/odoo/action-clickerp_pi_measure.action_category_proposal` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Buat Kategori, Gabungkan, Tolak | `addons/clickerp_pi_measure/views/category_views.xml:64` | - |
| Produk ▸ Merek | `/odoo/action-clickerp_pi_measure.action_pi_brand` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Setujui, Gabungkan Merek, Tolak, Tidak Diproduksi Lagi | `addons/clickerp_pi_measure/views/brand_views.xml:3` | - |
| Produk ▸ Konversi Satuan | `/odoo/action-clickerp_pi_measure.action_unit_converter` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru | `addons/clickerp_pi_measure/wizard/wizard_views.xml:45` | - |
| Produk ▸ Cari Alat Menurut Kemampuan | `/odoo/action-clickerp_pi_capability.action_capability_search` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Cari | `addons/clickerp_pi_capability/wizard/search_views.xml:3` | - |
| Produk ▸ Kemampuan Produk | `/odoo/action-clickerp_pi_capability.action_capability` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Verifikasi, Dikonfirmasi Pabrikan, Batalkan Verifikasi | `addons/clickerp_pi_capability/views/capability_views.xml:3` | - |
| Komersial ▸ Penawaran Komersial | `/odoo/action-clickerp_pi_core.action_pi_offer` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru | `addons/clickerp_pi_core/views/offer_views.xml:119` | - |
| Komersial ▸ Versi Penawaran | `/odoo/action-clickerp_pi_core.action_pi_version` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Ajukan Persetujuan, Buka Persetujuan, Aktifkan, Minta Revalidasi | `addons/clickerp_pi_core/views/offer_views.xml:85` | - |
| Komersial ▸ Masa Berlaku & Revalidasi | `/odoo/action-clickerp_pi_core.action_pi_validity` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Perbarui, Cabut | `addons/clickerp_pi_core/views/validity_views.xml:3` | - |
| Komersial ▸ Hasil Pengamatan (Log Kelayakan) | `/odoo/action-clickerp_pi_core.action_pi_log` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru | `addons/clickerp_pi_core/views/config_views.xml:88` | - |
| Komersial ▸ Jejak Keputusan | `/odoo/action-clickerp_pi_core.action_pi_decision` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru | `addons/clickerp_pi_core/views/config_views.xml:116` | - |
| Komersial ▸ Override Harga | `/odoo/action-clickerp_pi_pricing.action_override` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Setujui, Tolak, Buka Inquiry | `addons/clickerp_pi_pricing/views/override_views.xml:49` | - |
| Komersial ▸ Profil Harga | `/odoo/action-clickerp_pi_pricing.action_pricing_profile` | active | Manajer Penjualan, Staf Pembelian, Manajer Pembelian & Gudang, +4 | Baru | `addons/clickerp_pi_pricing/views/config_views.xml:57` | - |
| Komersial ▸ Aturan Penyesuaian Harga | `/odoo/action-clickerp_pi_pricing.action_pricing_rule` | active | Manajer Penjualan, Staf Pembelian, Manajer Pembelian & Gudang, +4 | Baru | `addons/clickerp_pi_pricing/views/config_views.xml:126` | - |
| Komersial ▸ Lembar Biaya Mendarat | `/odoo/action-clickerp_pi_pricing.action_cost_sheet` | active | Manajer Penjualan, Staf Pembelian, Manajer Pembelian & Gudang, +4 | Baru | `addons/clickerp_pi_pricing/views/config_views.xml:184` | - |
| Komersial ▸ Log Perhitungan Harga | `/odoo/action-clickerp_pi_pricing.action_recommendation` | active | Manajer Penjualan, Staf Pembelian, Manajer Pembelian & Gudang, +4 | Baru | `addons/clickerp_pi_pricing/views/config_views.xml:239` | - |
| Konfigurasi ▸ Kebijakan Kelayakan | `/odoo/action-clickerp_pi_core.action_pi_policy` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_core/views/config_views.xml:3` | - |
| Konfigurasi ▸ Jenis Dokumen Produk | `/odoo/action-clickerp_pi_core.action_pi_doctype` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_core/views/config_views.xml:36` | - |
| Konfigurasi ▸ Peristiwa Sistem | `/odoo/action-clickerp_pi_core.action_pi_event` | active | Administrator ClickERP | Baru, Coba Lagi | `addons/clickerp_pi_core/views/config_views.xml:129` | - |
| Konfigurasi ▸ Atribut Spesifikasi | `/odoo/action-clickerp_pi_dossier.action_pi_spec_attribute` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_dossier/views/spec_views.xml:4` | - |
| Konfigurasi ▸ Kanal Inquiry | `/odoo/action-clickerp_pi_inquiry.action_pi_channel` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_inquiry/views/inquiry_views.xml:258` | - |
| Konfigurasi ▸ Master Pengukuran ▸ Parameter Ukur | `/odoo/action-clickerp_pi_measure.action_measurement_parameter` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_measure/views/master_views.xml:231` | - |
| Konfigurasi ▸ Master Pengukuran ▸ Satuan Teknis | `/odoo/action-clickerp_pi_measure.action_measurement_unit` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_measure/views/unit_views.xml:9` | - |
| Konfigurasi ▸ Master Pengukuran ▸ Skala Pengukuran | `/odoo/action-clickerp_pi_measure.action_measurement_scale` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_measure/views/unit_views.xml:79` | - |
| Konfigurasi ▸ Master Pengukuran ▸ Hubungan Antar-Skala | `/odoo/action-clickerp_pi_measure.action_measurement_scale_link` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_measure/views/unit_views.xml:129` | - |
| Konfigurasi ▸ Master Pengukuran ▸ Tabel Konversi Kekerasan | `/odoo/action-clickerp_pi_measure.action_measurement_lookup` | active | Administrator ClickERP | Baru, Impor Tabel | `addons/clickerp_pi_measure/views/unit_views.xml:150` | - |
| Konfigurasi ▸ Master Pengukuran ▸ Metode Ukur | `/odoo/action-clickerp_pi_measure.action_measurement_method` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_measure/views/master_views.xml:3` | - |
| Konfigurasi ▸ Master Pengukuran ▸ Material | `/odoo/action-clickerp_pi_measure.action_material` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_measure/views/master_views.xml:60` | - |
| Konfigurasi ▸ Master Pengukuran ▸ Aplikasi Penggunaan | `/odoo/action-clickerp_pi_measure.action_application` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_measure/views/master_views.xml:116` | - |
| Konfigurasi ▸ Master Pengukuran ▸ Standar & Sertifikasi | `/odoo/action-clickerp_pi_measure.action_standard` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_measure/views/master_views.xml:172` | - |
| Konfigurasi ▸ Master Pengukuran ▸ Industri | `/odoo/action-clickerp_pi_measure.action_industry` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_measure/views/master_views.xml:299` | - |
| Konfigurasi ▸ Master Pengukuran ▸ Baris Siap Isi per Kategori | `/odoo/action-clickerp_pi_capability.action_capability_preset` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_capability/views/capability_views.xml:114` | - |
| Konfigurasi ▸ Peran Pemasok | `/odoo/action-clickerp_pi_sourcing.action_pi_supplier_role` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_sourcing/views/supplier_views.xml:102` | - |
| Konfigurasi ▸ Daftar Periksa Verifikasi | `/odoo/action-clickerp_pi_sourcing.action_pi_vtemplate` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_sourcing/views/verification_views.xml:87` | - |
| Konfigurasi ▸ Jenis Aset Kreatif | `/odoo/action-clickerp_pi_creative.action_pi_asset_type` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_creative/views/asset_type_views.xml:3` | - |
| Konfigurasi ▸ Templat Tugas Kreatif | `/odoo/action-clickerp_pi_creative.action_pi_creative_task_template` | active | Administrator ClickERP | Baru | `addons/clickerp_pi_creative/views/asset_type_views.xml:25` | - |
| Inquiry ▸ Ruang Kerja Inquiry | `/odoo/action-clickerp_pi_inquiry.action_pi_workspace` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Cocokkan Produk, Penawaran Cepat, Hitung Ulang Harga, Terapkan Preset | `addons/clickerp_pi_inquiry/views/inquiry_views.xml:211` | - |
| Inquiry ▸ Semua Inquiry | `/odoo/action-clickerp_pi_inquiry.action_pi_inquiry` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Cocokkan Produk, Penawaran Cepat, Hitung Ulang Harga, Terapkan Preset | `addons/clickerp_pi_inquiry/views/inquiry_views.xml:200` | - |
| Inquiry ▸ Permintaan Tak Terpenuhi | `/odoo/action-clickerp_pi_inquiry.action_pi_unmet` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Cocokkan Produk, Usulan AI, Minta Discovery, Minta Revalidasi | `addons/clickerp_pi_inquiry/views/inquiry_views.xml:69` | - |
| Inquiry ▸ Ambil dari WhatsApp | `/odoo/action-clickerp_inquiry_chat.action_inquiry_chat` | disabled | - | Sudah ada, Percakapan Lain, Buka Inquiry Itu, Tetap Buat Baru, Buat Inquiry | `addons/clickerp_inquiry_chat/static/src/inquiry_chat.js` | Tidak tampil untuk peran mana pun pada pengaturan bawaan; menunggu opsi fitur atau grup khusus. |
| Sourcing ▸ Permintaan Discovery | `/odoo/action-clickerp_pi_sourcing.action_pi_discovery` | active | Staf Pembelian, Manajer Pembelian & Gudang, Akuntan, +2 | Baru, Mulai Cari, Kandidat Ditemukan, Mulai Verifikasi Teknis, Selesaikan | `addons/clickerp_pi_sourcing/views/discovery_views.xml:91` | - |
| Sourcing ▸ Kutipan Pemasok | `/odoo/action-clickerp_pi_sourcing.action_pi_quotation` | active | Staf Pembelian, Manajer Pembelian & Gudang, Akuntan, +2 | Baru, Verifikasi, Ekstrak dengan AI, Buat Permintaan Pembelian, Buka Permintaan Pembelian | `addons/clickerp_pi_sourcing/views/quotation_views.xml:83` | - |
| Sourcing ▸ Harga Beli per Produk | `/odoo/action-clickerp_pi_sourcing.action_pi_quotation_line` | active | Staf Pembelian, Manajer Pembelian & Gudang, Akuntan, +2 | Baru | `addons/clickerp_pi_sourcing/views/quotation_views.xml:117` | - |
| Sourcing ▸ Analisis Biaya | `/odoo/action-clickerp_pi_sourcing.action_pi_cost` | active | Staf Pembelian, Manajer Pembelian & Gudang, Akuntan, +2 | Baru, Ajukan ke Finance, Buka Persetujuan, Pakai di Versi Penawaran, Buat Analisis Baru | `addons/clickerp_pi_sourcing/views/cost_views.xml:93` | - |
| Sourcing ▸ Profil Pemasok | `/odoo/action-clickerp_pi_sourcing.action_pi_supplier` | active | Staf Pembelian, Manajer Pembelian & Gudang, Akuntan, +2 | Baru, Mulai Tinjauan, Buka Verifikasi, Ajukan Persetujuan, Buka Persetujuan | `addons/clickerp_pi_sourcing/views/supplier_views.xml:65` | - |
| Sourcing ▸ Pengaturan Sourcing | `/odoo/action-clickerp_pi_sourcing.action_pi_sourcing_settings` | active | Akuntan, Manajer Keuangan, Administrator ClickERP | Baru | `addons/clickerp_pi_sourcing/views/settings_views.xml:3` | - |
| Kreatif ▸ Papan Permintaan Kreatif | `/odoo/action-clickerp_pi_creative.action_pi_creative_request` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Tarik Permintaan, Buka Konten, Tetapkan Rencana Tampil, Mulai Produksi | `addons/clickerp_pi_creative/views/request_views.xml:22` | - |
| Kreatif ▸ Tempel Permintaan (WA/Email) | `/odoo/action-clickerp_pi_creative.action_pi_creative_paste` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `addons/clickerp_pi_creative/wizard/wizard_views.xml:3` | - |
| Kreatif ▸ Pustaka Aset | `/odoo/action-clickerp_pi_creative.action_pi_asset` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Minta Tanda Tangan, Buka Spreadsheet, Sisipkan Data, Tanya AI | `addons/clickerp_pi_creative/views/asset_views.xml:75` | - |
| Kreatif ▸ Katalog & Brosur | `/odoo/action-clickerp_pi_creative.action_pi_catalog` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Susun, Buat PDF sebagai Aset, Unduh PDF, Minta Tanda Tangan | `addons/clickerp_pi_creative/views/catalog_views.xml:3` | - |
| Konten ▸ Antrean Publikasi | `/odoo/action-clickerp_pi_content.action_pi_publication_queue` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Salin Paket Terbit, Catat Terbit, Periksa Sekarang, Terbitkan Versi Terbaru | `addons/clickerp_pi_content/views/publication_views.xml:3` | - |
| Konten ▸ Kalender Konten | `/odoo/action-clickerp_pi_content.action_pi_content_calendar` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Rencanakan, Mulai Menulis, Buka Isi, Ajukan, Jadwalkan | `addons/clickerp_pi_content/views/content_views.xml:72` | - |
| Konten ▸ Konten | `/odoo/action-clickerp_pi_content.action_pi_content` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Rencanakan, Mulai Menulis, Buka Isi, Ajukan | `addons/clickerp_pi_content/views/content_views.xml:18` | - |
| Konten ▸ Ide Konten | `/odoo/action-clickerp_pi_content.action_pi_content_idea_wizard` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +1 | Baru | `addons/clickerp_pi_content/wizard/wizard_views.xml:73` | - |

### Mutu

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Kontrol ▸ Hasil Kalibrasi | `/odoo/action-clickerp_customer_calibration.action_result` | active | Supervisor Produksi, Manajer Produksi, Administrator ClickERP | Baru, Ajukan, Terbitkan, Kembalikan ke Teknisi, Tarik Kembali | `addons/clickerp_customer_calibration/views/result_views.xml:3` | - |
| Kontrol ▸ Pemeriksaan Mutu | `/odoo/action-clickerp_quality.action_quality_check` | partial | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +3 | Baru, Lulus, Konfirmasi Hasil Ukur, Gagal, Periksa Ulang | `addons/clickerp_quality/views/quality_views.xml:103` | Pemeriksaan dibuat per produk, bukan per nomor seri. |
| Kontrol ▸ Peringatan Mutu | `/odoo/action-clickerp_quality.action_quality_alert` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +3 | Baru, Lepas dari Karantina | `addons/clickerp_quality/views/quality_views.xml:241` | - |
| Kontrol ▸ Alat Standar | `/odoo/action-clickerp_calibration.action_standard_equipment` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +3 | Baru, Serah Terima | `addons/clickerp_calibration/views/equipment_views.xml:21` | - |
| Pelaporan ▸ Analisis Pemeriksaan | `/odoo/action-clickerp_quality.action_quality_check_report` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +3 | Lulus, Konfirmasi Hasil Ukur, Gagal, Periksa Ulang | `addons/clickerp_quality/views/quality_views.xml:122` | - |
| Konfigurasi ▸ Templat Titik Ukur | `/odoo/action-clickerp_customer_calibration.action_template` | active | Manajer Produksi, Administrator ClickERP | Baru | `addons/clickerp_customer_calibration/views/result_views.xml:170` | - |
| Konfigurasi ▸ Titik Kontrol | `/odoo/action-clickerp_quality.action_quality_point` | active | Manajer Produksi, Administrator ClickERP | Baru, Terapkan Preset, Simpan sebagai Preset | `addons/clickerp_quality/views/quality_views.xml:4` | - |
| Konfigurasi ▸ Tim Mutu | `/odoo/action-clickerp_quality.action_quality_team` | active | Manajer Produksi, Administrator ClickERP | Baru | `addons/clickerp_quality/views/quality_views.xml:334` | - |
| Konfigurasi ▸ Penyebab Masalah | `/odoo/action-clickerp_quality.action_quality_reason` | active | Manajer Produksi, Administrator ClickERP | Baru | `addons/clickerp_quality/views/quality_views.xml:339` | - |
| Konfigurasi ▸ Tahap Peringatan | `/odoo/action-clickerp_quality.action_quality_stage` | active | Manajer Produksi, Administrator ClickERP | Baru | `addons/clickerp_quality/views/quality_views.xml:344` | - |
| Konfigurasi ▸ Aturan Kalibrasi | `/odoo/action-clickerp_calibration.action_calibration_rules` | active | Manajer Produksi, Administrator ClickERP | Baru | `addons/clickerp_calibration/views/equipment_views.xml:59` | - |

### Sign

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Sign | `/odoo/action-clickerp_sign.action_request` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Kirim, Kirim Ulang / Ingatkan, Batalkan, Kembali ke Draf | `addons/clickerp_sign/views/request_views.xml:62` | - |
| Dokumen | `/odoo/action-clickerp_sign.action_request` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Kirim, Kirim Ulang / Ingatkan, Batalkan, Kembali ke Draf | `addons/clickerp_sign/views/request_views.xml:62` | - |
| Templat | `/odoo/action-clickerp_sign.action_template` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +6 | Baru, Minta Tanda Tangan, Duplikat | `addons/clickerp_sign/views/template_views.xml:60` | - |
| Konfigurasi ▸ Peran | `/odoo/action-clickerp_sign.action_role` | active | Administrator ClickERP | Baru | `addons/clickerp_sign/views/template_views.xml:77` | - |
| Konfigurasi ▸ Label | `/odoo/action-clickerp_sign.action_tag` | active | Administrator ClickERP | Baru | `addons/clickerp_sign/views/template_views.xml:88` | - |

### Biaya Pengiriman

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Biaya Pengiriman | `/odoo/landed-costs` | disabled | - | Baru, Bukukan ke Stok, Isi dari Analisis Biaya, Batalkan Draf, Batalkan Pembagian | `odoo/addons/stock_landed_costs/views/stock_landed_cost_views.xml:123` | Menu diarsipkan. |

### Pusat Panduan

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Pusat Panduan | `/odoo/help` | active | semua | Panduan untuk layar ini, Tutup, Usulkan Penyederhanaan / Laporkan Ribet, Batal, Coba lagi | `addons/clickerp_help/static/src/help_center.js` | - |

### Diskusi

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Diskusi | `/odoo/discuss` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | - | `odoo/addons/mail/static/src/core/public_web/discuss_app/client_action.js` | - |
| Riwayat Panggilan | `/odoo/action-mail.discuss_call_history_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/addons/mail/views/discuss/discuss_call_history_views.xml:4` | - |
| Diskusi | `/odoo/discuss` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | - | `odoo/addons/mail/static/src/core/public_web/discuss_app/client_action.js` | - |
| Channel | `/odoo/action-mail.discuss_channel_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru, Gabung, Tampilan, Keluar | `odoo/addons/mail/views/discuss_channel_views.xml:5` | - |
| Konfigurasi ▸ Pengaturan | `/odoo/settings#discuss_setting` | active | Administrator ClickERP | - | `odoo/addons/mail/views/mail_menus.xml:31` | - |
| Konfigurasi ▸ Kategori | `/odoo/action-mail.discuss_category_settings_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/addons/mail/views/discuss_category_views.xml:16` | - |
| Konfigurasi ▸ Tanggapan Otomatis | `/odoo/action-mail.mail_canned_response_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/addons/mail/views/mail_canned_response_views.xml:21` | - |
| Konfigurasi ▸ Peran | `/odoo/action-mail.res_role_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Baru | `odoo/addons/mail/views/res_role_views.xml:20` | - |
| Konfigurasi ▸ Pengaturan User ▸ Notifikasi | `/odoo/action-mail.discuss_notification_settings_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | Close panel, Unselect person, Copy Invitation Link, Generate new invite link, Member Actions | `odoo/addons/mail/static/src/discuss/core/common/discuss_notification_settings_client_action.js` | - |
| Konfigurasi ▸ Pengaturan User ▸ Suara & Video | `/odoo/action-mail.discuss_call_settings_action` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +13 | UnpinPin, Remove from call, Select Actions, Show My Screen Anyway, Stop Presenting | `odoo/addons/mail/static/src/discuss/call/common/discuss_call_settings_client_action.js` | - |

### Kinerja

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Kinerja Saya | `/odoo/action-clickerp_performance.action_page_my` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Cara menghitung, Kembali, Coba lagi | `addons/clickerp_performance/static/src/perf/perf.js` | - |
| Tim ▸ Radar Beban | `/odoo/action-clickerp_hcm_growth.action_workload` | active | Manajer SDM, Direktur atau Pemilik, Administrator ClickERP | Baru, Lihat Pekerjaannya, Minta Atasan Meninjau, Ajukan Tambahan Orang, Tandai Sudah Ditinjau | `addons/clickerp_hcm_growth/views/workload_views.xml:3` | - |
| Tim ▸ Tambahan Orang | `/odoo/action-clickerp_hcm_growth.action_manpower` | active | Manajer SDM, Direktur atau Pemilik, Administrator ClickERP | Baru, Ajukan, Setujui, Tolak, Tarik Kembali | `addons/clickerp_hcm_growth/views/manpower_views.xml:3` | - |
| Tim ▸ Anggota Tim | `/odoo/action-clickerp_performance.action_page_team` | active | Manajer SDM, Direktur atau Pemilik, Administrator ClickERP | Cara menghitung, Kembali, Coba lagi | `addons/clickerp_performance/static/src/perf/perf.js` | - |
| Tim ▸ Peta Hambatan | `/odoo/action-clickerp_performance.action_page_radar` | active | Manajer SDM, Direktur atau Pemilik, Administrator ClickERP | Cara menghitung, Kembali, Coba lagi | `addons/clickerp_performance/static/src/perf/perf.js` | - |
| Tim ▸ Beban Kerja | `/odoo/action-clickerp_performance.action_page_workload` | active | Manajer SDM, Direktur atau Pemilik, Administrator ClickERP | Cara menghitung, Kembali, Coba lagi | `addons/clickerp_performance/static/src/perf/perf.js` | - |
| Organisasi ▸ Ringkasan | `/odoo/action-clickerp_performance.action_page_overview` | active | Manajer SDM, Direktur atau Pemilik, Administrator ClickERP | Cara menghitung, Kembali, Coba lagi | `addons/clickerp_performance/static/src/perf/perf.js` | - |
| Organisasi ▸ Departemen | `/odoo/action-clickerp_performance.action_page_departments` | active | Manajer SDM, Direktur atau Pemilik, Administrator ClickERP | Cara menghitung, Kembali, Coba lagi | `addons/clickerp_performance/static/src/perf/perf.js` | - |
| Organisasi ▸ Analisis Proses | `/odoo/action-clickerp_performance.action_page_processes` | active | Manajer SDM, Direktur atau Pemilik, Administrator ClickERP | Cara menghitung, Kembali, Coba lagi | `addons/clickerp_performance/static/src/perf/perf.js` | - |
| Organisasi ▸ Tren dan Riwayat | `/odoo/action-clickerp_performance.action_page_trends` | active | Manajer SDM, Direktur atau Pemilik, Administrator ClickERP | Cara menghitung, Kembali, Coba lagi | `addons/clickerp_performance/static/src/perf/perf.js` | - |
| Pekerjaan ▸ Penjelajah SLA | `/odoo/action-clickerp_performance.action_instance` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Lihat Garis Waktu, Buka Dokumen, Alihkan / Delegasikan, Ajukan Klarifikasi | `addons/clickerp_performance/views/sla_views.xml:3` | - |
| Pekerjaan ▸ Persetujuan | `/odoo/action-clickerp_performance.action_page_approvals` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Cara menghitung, Kembali, Coba lagi | `addons/clickerp_performance/static/src/perf/perf.js` | - |
| Pekerjaan ▸ Klarifikasi dan Koreksi | `/odoo/action-clickerp_performance.action_adjustment` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Setujui, Tolak | `addons/clickerp_performance/views/sla_views.xml:161` | - |
| Pekerjaan ▸ Riwayat Hasil | `/odoo/action-clickerp_performance.action_snapshot` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Ajukan Koreksi | `addons/clickerp_performance/views/kpi_views.xml:155` | - |
| Pekerjaan ▸ Riwayat Beban | `/odoo/action-clickerp_performance.action_workload` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | - | `addons/clickerp_performance/views/policy_views.xml:209` | - |
| Penilaian ▸ Penilaian | `/odoo/action-clickerp_performance.action_review` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Konfirmasi, Tandai Selesai, Perbarui Angka, Sesuaikan Nilai | `addons/clickerp_appraisals/views/appraisal_views.xml:88` | - |
| Penilaian ▸ Catatan Pendampingan | `/odoo/action-clickerp_performance.action_coaching` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Buat Rencana Perbaikan, Selesai, Buka Lagi | `addons/clickerp_performance/views/review_views.xml:27` | - |
| Penilaian ▸ Rencana Perbaikan | `/odoo/action-clickerp_performance.action_improvement` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Baru, Tandai sebagai Selesai | `addons/clickerp_appraisals/views/goal_views.xml:3` | - |
| Penilaian ▸ Tanggapan Karyawan | `/odoo/action-clickerp_performance.action_acknowledgement` | active | Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_performance/views/review_views.xml:13` | - |
| Konfigurasi ▸ Kebijakan SLA | `/odoo/action-clickerp_performance.action_policy` | active | Direktur atau Pemilik, Administrator ClickERP | Baru, Buat Versi Baru | `addons/clickerp_performance/views/policy_views.xml:3` | - |
| Konfigurasi ▸ Riwayat Kebijakan | `/odoo/action-clickerp_performance.action_policy_version` | active | Direktur atau Pemilik, Administrator ClickERP | Baru, Aktifkan | `addons/clickerp_performance/views/policy_views.xml:91` | - |
| Konfigurasi ▸ Profil KPI | `/odoo/action-clickerp_performance.action_profile` | active | Manajer SDM, Direktur atau Pemilik, Administrator ClickERP | Baru, Buat Versi Baru | `addons/clickerp_performance/views/kpi_views.xml:3` | - |
| Konfigurasi ▸ Target | `/odoo/action-clickerp_performance.action_target` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru, Setujui, Tolak | `addons/clickerp_performance/views/kpi_views.xml:69` | - |
| Konfigurasi ▸ Periode | `/odoo/action-clickerp_performance.action_period` | active | Manajer SDM, Direktur atau Pemilik, Administrator ClickERP | Baru, Kunci Periode, Hitung Ulang | `addons/clickerp_performance/views/kpi_views.xml:102` | - |
| Konfigurasi ▸ Kapasitas | `/odoo/action-clickerp_performance.action_capacity` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru | `addons/clickerp_performance/views/policy_views.xml:184` | - |
| Konfigurasi ▸ Bobot Kerumitan | `/odoo/action-clickerp_performance.action_complexity` | active | Staf SDM, Manajer SDM, Direktur atau Pemilik, +1 | Baru | `addons/clickerp_performance/views/policy_views.xml:105` | - |
| Konfigurasi ▸ Jadwal Kerja | `/odoo/action-clickerp_performance.action_calendar` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/resource/views/resource_calendar_views.xml:87` | - |
| Konfigurasi ▸ Penetapan Kalender | `/odoo/action-clickerp_performance.action_calendar_assignment` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_performance/views/policy_views.xml:134` | - |
| Konfigurasi ▸ Hari Libur | `/odoo/action-clickerp_performance.action_holiday` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `odoo/addons/resource/views/resource_calendar_leaves_views.xml:58` | - |
| Konfigurasi ▸ Riwayat Kalender | `/odoo/action-clickerp_performance.action_calendar_version` | active | Staf SDM, Manajer SDM, Administrator ClickERP | Baru | `addons/clickerp_performance/views/policy_views.xml:148` | - |
| Konfigurasi ▸ Proses yang Diukur | `/odoo/action-clickerp_performance.action_process` | active | Direktur atau Pemilik, Administrator ClickERP | Baru | `addons/clickerp_performance/views/policy_views.xml:119` | - |
| Konfigurasi ▸ Integrasi OmniCRM | `/odoo/action-clickerp_performance.action_omni_sync` | active | Direktur atau Pemilik, Administrator ClickERP | Baru, Selaraskan Sekarang | `addons/clickerp_performance/views/kpi_views.xml:206` | - |

### Pengaturan

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| User & Perusahaan ▸ User | `/odoo/users` | active | Administrator ClickERP | Baru, Mengirim Email undangan, Buat karyawan | `odoo/odoo/addons/base/views/res_users_views.xml:253` | - |
| User & Perusahaan ▸ Kelompok | `/odoo/action-base.action_res_groups` | disabled | - | Baru | `odoo/odoo/addons/base/views/res_groups_views.xml:98` | Hanya tampil dalam mode pengembang. |
| User & Perusahaan ▸ Perusahaan | `/odoo/companies` | active | Administrator ClickERP | Baru, Cabang | `odoo/odoo/addons/base/views/res_company_views.xml:70` | - |
| User & Perusahaan ▸ Panduan Pengguna | `/odoo/action-clickerp_guide.action_guide_rule` | active | Administrator ClickERP | Baru | `addons/clickerp_guide/views/rule_views.xml:3` | - |
| User & Perusahaan ▸ Log Perubahan | `/odoo/action-clickerp_change_log.action_change_log` | active | Administrator ClickERP | Baru, Buka Datanya, Semua Perubahan Data Ini, Periksa Keutuhan | `addons/clickerp_change_log/views/log_views.xml:31` | - |
| User & Perusahaan ▸ Data yang Dicatat | `/odoo/action-clickerp_change_log.action_change_rule` | active | Administrator ClickERP | Baru | `addons/clickerp_change_log/views/rule_views.xml:3` | - |
| User & Perusahaan ▸ Keamanan Masuk | `/odoo/action-clickerp_login_security.action_login_policy` | active | Administrator ClickERP | - | `addons/clickerp_login_security/views/policy_views.xml:81` | Aksi server: tujuannya ditentukan saat diklik. |
| ClickERP ▸ Pengguna & Peran | `/odoo/users` | active | Administrator ClickERP | Baru, Mengirim Email undangan, Buat karyawan | `odoo/odoo/addons/base/views/res_users_views.xml:253` | - |
| ClickERP ▸ AI | `/odoo/action-clickerp_ai.action_ai_settings` | active | Administrator ClickERP | Baru, Simpan | `addons/clickerp_ai/views/ai_views.xml:126` | - |
| ClickERP ▸ Gerbang Persetujuan | `/odoo/action-clickerp_approvals.action_gate` | active | Administrator ClickERP | Baru | `addons/clickerp_approvals/views/category_views.xml:137` | - |
| ClickERP ▸ Dokumen | `/odoo/action-clickerp_documents.action_settings` | active | Administrator ClickERP | Baru | `addons/clickerp_documents/views/folder_views.xml:127` | - |
| ClickERP ▸ Sentralisasi File | `/odoo/action-clickerp_documents.action_central` | active | Administrator ClickERP | Baru | `addons/clickerp_documents/views/central_views.xml:3` | - |
| ClickERP ▸ Planning | `/odoo/action-clickerp_planning.action_settings` | active | Administrator ClickERP | Baru | `addons/clickerp_planning/views/config_views.xml:40` | - |
| ClickERP ▸ Isian Cepat | `/odoo/action-clickerp_smartfill.action_smartfill_settings` | active | Administrator ClickERP | Baru, Simpan | `addons/clickerp_smartfill/views/preset_views.xml:55` | - |
| ClickERP ▸ Preset Isian | `/odoo/action-clickerp_smartfill.action_smartfill_preset` | active | Administrator ClickERP | Baru | `addons/clickerp_smartfill/views/preset_views.xml:33` | - |
| ClickERP ▸ WhatsApp | `/odoo/action-clickerp_wa_hub.action_wa_inbox` | active | Administrator ClickERP | Baru, Kembalikan Cakupan Bawaan, Sinkronkan dari OmniCRM | `addons/clickerp_wa_hub/views/admin_views.xml:12` | - |
| ClickERP ▸ Kurs Otomatis | `/odoo/action-clickerp_currency_rate.action_feed_current` | active | Administrator ClickERP | - | `addons/clickerp_roles/views/settings_menu.xml:14` | Aksi server: tujuannya ditentukan saat diklik. |
| ClickERP ▸ Baca Struk | `/odoo/action-hr_expense.action_hr_expense_configuration` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | - |
| ClickERP ▸ Format Penawaran | `/odoo/action-clickerp_quotation.action_layout_current` | active | Administrator ClickERP | - | `addons/clickerp_roles/views/settings_menu.xml:16` | Aksi server: tujuannya ditentukan saat diklik. |
| ClickERP ▸ Kendali Penjualan | `/odoo/action-clickerp_sale_control.action_control_current` | active | Administrator ClickERP | - | `addons/clickerp_roles/views/settings_menu.xml:17` | Aksi server: tujuannya ditentukan saat diklik. |
| ClickERP ▸ Kebijakan Penggajian | `/odoo/action-clickerp_payroll_policy.action_policy` | active | Administrator ClickERP | Baru, Coba Hitung, Berlakukan, Ubah Mulai Bulan Depan, Hentikan | `addons/clickerp_payroll_policy/views/policy_views.xml:3` | - |
| ClickERP ▸ Kebijakan SDM | `/odoo/action-clickerp_hcm.action_policy` | active | Administrator ClickERP | - | `addons/clickerp_roles/views/settings_menu.xml:19` | Aksi server: tujuannya ditentukan saat diklik. |
| ClickERP ▸ Uang Masuk & Pengembalian | `/odoo/action-clickerp_money_control.action_setup_open` | active | Administrator ClickERP | - | `addons/clickerp_roles/views/settings_menu.xml:20` | Aksi server: tujuannya ditentukan saat diklik. |
| ClickERP ▸ ClickPublish | `/odoo/action-clickerp_publish.action_policy` | active | Administrator ClickERP | - | `addons/clickerp_roles/views/settings_menu.xml:21` | Aksi server: tujuannya ditentukan saat diklik. |
| Privasi Kontak | `/odoo/action-clickerp_partner_privacy.action_privacy` | active | Administrator ClickERP | - | `addons/clickerp_partner_privacy/views/privacy_views.xml:28` | Aksi server: tujuannya ditentukan saat diklik. |
| Terjemahan ▸ Bahasa | `/odoo/action-base.res_lang_act_window` | disabled | - | Baru, Aktifkan | `odoo/odoo/addons/base/views/res_lang_views.xml:4` | Hanya tampil dalam mode pengembang. |
| Terjemahan ▸ Impor / Ekspor ▸ Impor Terjemahan | `/odoo/action-base.action_view_base_import_language` | disabled | - | Baru | `odoo/odoo/addons/base/wizard/base_import_language_views.xml:5` | Hanya tampil dalam mode pengembang. |
| Terjemahan ▸ Impor / Ekspor ▸ Ekspor Terjemahan | `/odoo/action-base.action_wizard_lang_export` | disabled | - | Baru | `odoo/odoo/addons/base/wizard/base_export_language_views.xml:4` | Hanya tampil dalam mode pengembang. |
| Gamification Alat ▸ Tantangan | `/odoo/action-gamification.challenge_list_action` | disabled | - | Baru, Mulai Tantangan, Segarkan Tantangan, Kirimkan Laporan | `odoo/addons/gamification/views/gamification_challenge_views.xml:126` | Hanya tampil dalam mode pengembang. |
| Gamification Alat ▸ Tujuan | `/odoo/action-gamification.goal_list_action` | disabled | - | Baru, Mulai tujuan, Tujuan Tercapai, Tujuan Gagal, Atur ulang Penyelesaian | `odoo/addons/gamification/views/gamification_goal_views.xml:35` | Hanya tampil dalam mode pengembang. |
| Gamification Alat ▸ Definisi tujuan | `/odoo/action-gamification.goal_definition_list_action` | disabled | - | Baru | `odoo/addons/gamification/views/gamification_goal_definition_views.xml:17` | Hanya tampil dalam mode pengembang. |
| Gamification Alat ▸ Lencana | `/odoo/badges` | disabled | - | Baru, Hibah Badge ini | `odoo/addons/gamification/views/gamification_badge_views.xml:113` | Hanya tampil dalam mode pengembang. |
| Gamification Alat ▸ Peringkat | `/odoo/ranks` | disabled | - | Baru | `odoo/addons/gamification/views/gamification_karma_rank_views.xml:34` | Hanya tampil dalam mode pengembang. |
| Gamification Alat ▸ Penelusuran Karma | `/odoo/action-gamification.gamification_karma_tracking_action` | disabled | - | Baru | `odoo/addons/gamification/views/gamification_karma_tracking_views.xml:30` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Pesan | `/odoo/action-mail.action_view_mail_message` | disabled | - | Baru | `odoo/addons/mail/views/mail_message_views.xml:5` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Pesan yang Dijadwalkan | `/odoo/action-mail.mail_message_schedule_action` | disabled | - | Baru, Paksa Kirim | `odoo/addons/mail/views/mail_message_schedule_views.xml:24` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Subtipe | `/odoo/action-mail.action_view_message_subtype` | disabled | - | Baru | `odoo/addons/mail/views/mail_message_subtype_views.xml:5` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Notifikasi | `/odoo/action-mail.mail_notification_action` | disabled | - | Baru | `odoo/addons/mail/views/mail_notification_views.xml:3` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Follower | `/odoo/action-mail.action_view_followers` | disabled | - | Baru | `odoo/addons/mail/views/mail_followers_views.xml:6` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Email Blacklist | `/odoo/action-mail.mail_blacklist_action` | disabled | - | Baru, Hapus dari blacklist, Blacklist | `odoo/addons/mail/views/mail_blacklist_views.xml:3` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Pengaturan User | `/odoo/action-mail.res_users_settings_action` | disabled | - | Baru | `odoo/addons/mail/views/res_users_settings_views.xml:4` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Tamu | `/odoo/action-mail.mail_guest_action` | disabled | - | Baru | `odoo/addons/mail/views/mail_guest_views.xml:4` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Sesi-sesi RTC | `/odoo/action-mail.discuss_channel_rtc_session_action` | disabled | - | Baru, Disconnect | `odoo/addons/mail/views/discuss_channel_rtc_session_views.xml:15` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Server ICE | `/odoo/action-mail.action_ice_servers` | disabled | - | Baru | `odoo/addons/mail/views/mail_ice_server_views.xml:13` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Reaksi Pesan | `/odoo/action-mail.mail_message_reaction_action` | disabled | - | Baru | `odoo/addons/mail/views/mail_message_reaction_views.xml:25` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Pratinjau-Pratinjau Link | `/odoo/action-mail.mail_link_preview_action` | disabled | - | Baru | `odoo/addons/mail/views/mail_link_preview_views.xml:32` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ GIF favorit | `/odoo/action-mail.discuss_gif_favorite_action` | disabled | - | Baru | `odoo/addons/mail/views/discuss/discuss_gif_favorite_views.xml:20` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Diskusi ▸ Rating | `/odoo/action-rating.rating_rating_action` | disabled | - | Baru | `odoo/addons/rating/views/rating_rating_views.xml:72` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Aktivitas ▸ Gambaran Umum Kegiatan | `/odoo/action-mail.mail_activity_action` | disabled | - | Baru, Selesai, Hari Ini, Besok, Minggu depan | `odoo/addons/mail/views/mail_activity_views.xml:296` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Aktivitas ▸ Jenis Aktivitas | `/odoo/action-mail.mail_activity_type_action` | disabled | - | Baru | `odoo/addons/mail/views/mail_activity_views.xml:61` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Aktivitas ▸ Rencana Aktivitas | `/odoo/action-mail.mail_activity_plan_action` | disabled | - | Baru | `odoo/addons/mail/views/mail_activity_plan_views.xml:30` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Kalender ▸ Label | `/odoo/action-calendar.action_calendar_event_type` | disabled | - | Baru | `odoo/addons/calendar/views/calendar_views.xml:5` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Kalender ▸ Pengingat | `/odoo/action-calendar.action_calendar_alarm` | disabled | - | Baru | `odoo/addons/calendar/views/calendar_views.xml:61` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Telepon / SMS ▸ Blacklist Telepon | `/odoo/action-phone_validation.phone_blacklist_action` | disabled | - | Baru, Hapus dari blacklist, Blacklist | `odoo/addons/phone_validation/views/phone_blacklist_views.xml:3` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Telepon / SMS ▸ SMS | `/odoo/action-sms.sms_sms_action` | disabled | - | Baru, Kirim Sekarang, Ulangi, Batal | `odoo/addons/sms/views/sms_sms_views.xml:35` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Telepon / SMS ▸ Templat SMS | `/odoo/action-sms.sms_template_action` | disabled | - | Baru, Reset Templat | `odoo/addons/sms/views/sms_template_views.xml:65` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Privasi ▸ Log-Log Privasi | `/odoo/action-privacy_lookup.privacy_log_action` | disabled | - | - | `odoo/addons/privacy_lookup/views/privacy_log_views.xml:3` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Email ▸ Channel | `/odoo/action-mail.discuss_channel_action_view` | disabled | - | Baru, Gabung, Tampilan, Keluar | `odoo/addons/mail/views/discuss_channel_views.xml:5` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Email ▸ Channel/Anggota | `/odoo/action-mail.discuss_channel_member_action` | disabled | - | Baru | `odoo/addons/mail/views/discuss_channel_member_views.xml:4` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Email ▸ Email Gateway Diizinkan | `/odoo/action-mail.mail_gateway_allowed_action` | disabled | - | Baru | `odoo/addons/mail/views/mail_gateway_allowed_views.xml:3` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Email ▸ Email Digest | `/odoo/action-digest.digest_digest_action` | disabled | - | Baru, Aktifkan, Kirim Sekarang, Uji Coba, Nonaktifkan | `odoo/addons/digest/views/digest_views.xml:3` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Email ▸ Tips Digest | `/odoo/action-digest.digest_tip_action` | disabled | - | Baru | `odoo/addons/digest/views/digest_views.xml:108` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Email ▸ Server - Surat Keluar | `/odoo/action-base.action_ir_mail_server_list` | disabled | - | Baru, Tes Koneksi | `odoo/odoo/addons/base/views/ir_mail_server_views.xml:62` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Email ▸ Email | `/odoo/action-mail.action_view_mail_mail` | disabled | - | Baru, Kirim & Tutup, Ulangi, Batal | `odoo/addons/mail/views/mail_mail_views.xml:89` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Email ▸ Alias | `/odoo/action-mail.mail_alias_action` | disabled | - | Baru, Buka Dokumen | `odoo/addons/mail/views/mail_alias_views.xml:69` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Email ▸ Alias Domain | `/odoo/action-mail.mail_alias_domain_action` | disabled | - | Baru | `odoo/addons/mail/views/mail_alias_domain_views.xml:39` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Email ▸ Mail Server masuk | `/odoo/action-mail.action_email_server_tree` | disabled | - | Baru, Test & Konfirmasi, Ambil Sekarang, Reset Confirmation | `odoo/addons/mail/views/fetchmail_views.xml:4` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Email ▸ Templat Email | `/odoo/email-templates` | disabled | - | Baru, Pratinjau, Reset Templat, Tambahkan Konteks Action, Hapus Konteks Action | `odoo/addons/mail/views/mail_template_views.xml:4` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Email ▸ Notifikasi Sistem | `/odoo/action-mail.ir_ui_view_action_usage_mail_post` | disabled | - | Baru, Pergi ke Pengelola Halaman | `odoo/odoo/addons/base/views/ir_ui_view_views.xml:62` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Action ▸ Action | `/odoo/action-base.ir_sequence_actions` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_actions_views.xml:23` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Action ▸ Tindakan Laporan | `/odoo/action-base.ir_action_report` | disabled | - | Baru, Tambahkan ke menu 'Cetak', Hapus dari menu 'Cetak' | `odoo/odoo/addons/base/views/ir_actions_views.xml:146` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Action ▸ Aksi Jendela | `/odoo/action-base.ir_action_window` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_actions_views.xml:218` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Action ▸ Action-Action Klien | `/odoo/action-base.ir_client_actions_report` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_actions_views.xml:325` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Action ▸ Server Action | `/odoo/server-actions` | disabled | - | Baru, Buat Tindakan Kontekstual, Hapus Action Kontekstual, Jalankan, Sejarah Kode | `odoo/odoo/addons/base/views/ir_actions_views.xml:606` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Action ▸ Action-Action Diembed | `/odoo/action-base.ir_embedded_action` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_actions_views.xml:677` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Action ▸ Wisaya Konfigurasi | `/odoo/action-base.act_ir_actions_todo_form` | disabled | - | Baru, Luncurkan, Tetapkan sebagai To-do | `odoo/odoo/addons/base/views/ir_actions_views.xml:697` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Action ▸ Default yang didefinisikan user | `/odoo/action-base.ir_default_menu_action` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_default_views.xml:26` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Pengiriman Massal ▸ Jejak-Jejak Mailing | `/odoo/action-mass_mailing.mailing_trace_action` | disabled | - | Baru | `odoo/addons/mass_mailing/views/mailing_trace_views.xml:37` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Dashboard ▸ User-defined Dashboard Filters | `/odoo/action-spreadsheet_dashboard.actions_spreadsheet_dashboard_favorite_filters_view` | disabled | - | Baru | `odoo/addons/spreadsheet_dashboard/views/spreadsheet_dashboard_views.xml:151` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Antamuka User ▸ Item Menu | `/odoo/action-base.grant_menu_access` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_ui_menu_views.xml:39` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Antamuka User ▸ Tampilan | `/odoo/action-base.action_ui_view` | disabled | - | Baru, Pergi ke Pengelola Halaman | `odoo/odoo/addons/base/views/ir_ui_view_views.xml:62` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Antamuka User ▸ Tampilan yang Dikustomisasi | `/odoo/action-base.action_ui_view_custom` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_ui_view_views.xml:173` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Antamuka User ▸ Filter yang ditentukan pengguna | `/odoo/action-base.actions_ir_filters_view` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_filters_views.xml:43` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Antamuka User ▸ Sequence & Pengidentifikasi ▸ Pengidentifikasi Eksternal | `/odoo/action-base.action_model_data` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_model_views.xml:501` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Antamuka User ▸ Sequence & Pengidentifikasi ▸ Penomoran | `/odoo/action-base.ir_sequence_form` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_sequence_views.xml:78` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Antamuka User ▸ Onboardings | `/odoo/action-onboarding.action_view_onboarding_onboarding` | disabled | - | Baru, Toggle visibilitas | `odoo/addons/onboarding/views/onboarding_views.xml:3` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Antamuka User ▸ Onboardings Steps | `/odoo/action-onboarding.action_view_onboarding_step` | disabled | - | Baru | `odoo/addons/onboarding/views/onboarding_views.xml:49` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Antamuka User ▸ Tur | `/odoo/action-web_tour.tour_action` | disabled | - | Baru | `odoo/addons/web_tour/views/tour_views.xml:45` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Struktur Database ▸ Tingkat Akurasi Desimal | `/odoo/action-base.action_decimal_precision_form` | disabled | - | Baru | `odoo/odoo/addons/base/views/decimal_precision_views.xml:19` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Struktur Database ▸ Aktiva | `/odoo/action-base.action_asset` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_asset_views.xml:26` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Struktur Database ▸ Model | `/odoo/action-base.action_model_model` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_model_views.xml:189` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Struktur Database ▸ Kolom | `/odoo/action-base.action_model_fields` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_model_views.xml:379` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Struktur Database ▸ Pemilihan Field | `/odoo/action-base.action_model_fields_selection` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_model_views.xml:442` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Struktur Database ▸ Model Constraints | `/odoo/action-base.action_model_constraint` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_model_views.xml:554` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Struktur Database ▸ Relasi ManyToMany | `/odoo/action-base.action_model_relation` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_model_views.xml:604` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Struktur Database ▸ Lampiran | `/odoo/action-base.action_attachment` | disabled | - | Baru | `odoo/addons/mail/views/mail_message_views.xml:135` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Struktur Database ▸ Logging | `/odoo/action-base.ir_logging_all_act` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_logging_views.xml:26` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Struktur Database ▸ Profiling | `/odoo/action-base.action_menu_ir_profile` | disabled | - | Baru, Lihat di speedscope | `odoo/odoo/addons/base/views/ir_profile_views.xml:16` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Otomatisasi ▸ Action yang Dijadwalkan | `/odoo/crons` | disabled | - | Baru, Jalankan Manual | `odoo/odoo/addons/base/views/ir_cron_views.xml:39` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Otomatisasi ▸ Pemicu Action yang Dijadwalkan | `/odoo/action-base.ir_cron_trigger_action` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_cron_trigger_views.xml:18` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Laporan ▸ Format Kertas | `/odoo/action-base.paper_format_action` | disabled | - | Baru | `odoo/odoo/addons/base/views/report_paperformat_views.xml:5` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Laporan ▸ Laporan | `/odoo/action-base.reports_action` | disabled | - | Baru, Tambahkan ke menu 'Cetak', Hapus dari menu 'Cetak' | `odoo/odoo/addons/base/views/ir_actions_views.xml:146` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Parameter ▸ Parameter Sistem | `/odoo/system-parameters` | disabled | - | Baru | `odoo/odoo/addons/base/views/ir_config_parameter_views.xml:12` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Keamanan ▸ Cakupan | `/odoo/action-base.action_res_groups_privilege` | disabled | - | Baru | `odoo/odoo/addons/base/views/res_groups_views.xml:16` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Keamanan ▸ Hak Akses | `/odoo/access` | disabled | - | Baru, Kustomisasi | `odoo/odoo/addons/base/views/ir_access_views.xml:5` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Keamanan ▸ Sesi User | `/odoo/user-session` | disabled | - | Baru | `odoo/odoo/addons/base/views/res_device_views.xml:83` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Keamanan ▸ Perangkat-perangkat User | `/odoo/user-device` | disabled | - | Baru | `odoo/odoo/addons/base/views/res_device_views.xml:30` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Sumber Daya ▸ Jadwal Kerja | `/odoo/action-resource.action_resource_calendar_form` | disabled | - | Baru | `odoo/addons/resource/views/resource_calendar_views.xml:87` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Sumber Daya ▸ Sumber daya Cuti | `/odoo/action-resource.action_resource_calendar_leave_tree` | disabled | - | Baru | `odoo/addons/resource/views/resource_calendar_leaves_views.xml:58` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ Sumber Daya ▸ Sumber Daya | `/odoo/action-resource.action_resource_resource_tree` | disabled | - | Baru | `odoo/addons/resource/views/resource_resource_views.xml:56` | Hanya tampil dalam mode pengembang. |
| Teknis ▸ IAP ▸ Akun In-App Purchase | `/odoo/iap-accounts` | disabled | - | Baru, Buy Credits | `odoo/addons/iap/views/iap_views.xml:52` | Hanya tampil dalam mode pengembang. |
| Pengaturan Umum | `/odoo/settings` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_config_settings_views.xml:4` | - |
| Mesin Alamat ▸ Address Hygiene | `/odoo/action-clickerp_address.action_hygiene` | active | Administrator ClickERP | - | `addons/clickerp_address/static/src/hygiene/hygiene.js` | - |
| Mesin Alamat ▸ Semua Alamat | `/odoo/action-clickerp_address.action_partner_address` | active | Administrator ClickERP | Baru | `addons/clickerp_address/views/partner_address_views.xml:3` | - |
| Mesin Alamat ▸ Provinsi | `/odoo/action-clickerp_address.action_state` | active | Administrator ClickERP | Baru | `odoo/odoo/addons/base/views/res_country_state_views.xml:4` | - |
| Mesin Alamat ▸ Kota/Kabupaten | `/odoo/action-clickerp_address.action_city` | active | Administrator ClickERP | Baru | `odoo/addons/base_address_extended/views/res_city_view.xml:4` | - |
| Mesin Alamat ▸ Kecamatan | `/odoo/action-clickerp_address.action_district` | active | Administrator ClickERP | Baru | `addons/clickerp_address/views/region_views.xml:3` | - |
| Mesin Alamat ▸ Kelurahan/Desa | `/odoo/action-clickerp_address.action_subdistrict` | active | Administrator ClickERP | Baru | `addons/clickerp_address/views/region_views.xml:17` | - |
| Mesin Alamat ▸ Kode Pos | `/odoo/action-clickerp_address.action_postal` | active | Administrator ClickERP | Baru | `addons/clickerp_address/views/region_views.xml:31` | - |
| Mesin Alamat ▸ Alias Wilayah | `/odoo/action-clickerp_address.action_alias` | active | Administrator ClickERP | Baru | `addons/clickerp_address/views/region_views.xml:55` | - |
| Mesin Alamat ▸ Pengaturan Alamat | `/odoo/action-clickerp_address.action_address_settings` | active | Administrator ClickERP | Baru, Simpan | `addons/clickerp_address/views/hygiene_views.xml:7` | - |
| Pencadangan | `/odoo/pencadangan` | active | Administrator ClickERP | Baru, Cadangkan Sekarang, Uji Pemulihan | `addons/clickerp_backup/views/backup_views.xml:17` | - |

### Pekerjaan Saya

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Pekerjaan Saya | `/odoo/pekerjaan-saya` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Segarkan, Coba lagi, Tandai selesai, +1 hari, +7 hari | `addons/clickerp_project/static/src/my_work/my_work.js` | - |

### Pemandu Persiapan

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Pemandu Persiapan | `/odoo/pemandu-persiapan` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Terapkan semua…, Unduh contoh, Simpan yang sekarang, Buang, Buang berkasnya | `addons/clickerp_setup/static/src/setup.js` | - |

### WhatsApp

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Log Pesan | `/odoo/action-clickerp_wa_hub.action_wa_log` | active | Administrator ClickERP | Baru, Batalkan, Hapus dari Riwayat | `addons/clickerp_wa_hub/views/admin_views.xml:281` | - |
| Ringkasan Dokumen | `/odoo/action-clickerp_wa_hub.action_document_summary` | active | Agen Layanan Pelanggan, Manajer Layanan, Administrator ClickERP | Baru | `addons/clickerp_wa_hub/views/admin_views.xml:413` | - |
| Delegasi | `/odoo/action-clickerp_wa_hub.action_wa_delegation` | active | Manajer Penjualan, Administrator ClickERP | Baru, Akhiri Sekarang | `addons/clickerp_wa_hub/views/admin_views.xml:129` | - |
| Permintaan STOP | `/odoo/action-clickerp_wa_hub.action_wa_preference` | active | Administrator ClickERP | Baru | `addons/clickerp_wa_hub/views/admin_views.xml:386` | - |
| Konfigurasi ▸ Nomor WhatsApp | `/odoo/action-clickerp_wa_hub.action_wa_inbox` | active | Administrator ClickERP | Baru, Kembalikan Cakupan Bawaan, Sinkronkan dari OmniCRM | `addons/clickerp_wa_hub/views/admin_views.xml:12` | - |
| Konfigurasi ▸ Pasangan Pengguna | `/odoo/action-clickerp_wa_hub.action_wa_mapping` | active | Administrator ClickERP | Baru, Verifikasi & Aktifkan, Sinkronkan dari OmniCRM | `addons/clickerp_wa_hub/views/admin_views.xml:93` | - |
| Konfigurasi ▸ Izin Nomor | `/odoo/action-clickerp_wa_hub.action_wa_permission` | active | Administrator ClickERP | Baru, Akhiri Sekarang | `addons/clickerp_wa_hub/views/admin_views.xml:129` | - |
| Konfigurasi ▸ Mode Kirim per Dokumen | `/odoo/action-clickerp_wa_hub.action_wa_binding` | active | Administrator ClickERP | Baru, Periksa Modul Terpasang | `addons/clickerp_wa_hub/views/admin_views.xml:198` | - |
| Konfigurasi ▸ Template Pesan | `/odoo/action-clickerp_wa_hub.action_wa_template` | active | Administrator ClickERP | Baru | `addons/clickerp_wa_hub/views/admin_views.xml:235` | - |
| Konfigurasi ▸ Antrean Kirim | `/odoo/action-clickerp_wa_hub.action_wa_outbox` | active | Administrator ClickERP | Baru, Coba Lagi | `addons/clickerp_wa_hub/views/admin_views.xml:339` | - |
| Konfigurasi ▸ Kabar dari OmniCRM | `/odoo/action-clickerp_wa_hub.action_wa_webhook` | active | Administrator ClickERP | Baru, Proses Ulang | `addons/clickerp_wa_hub/views/admin_views.xml:364` | - |
| Persetujuan Promosi | `/odoo/action-clickerp_wa_marketing.action_wa_approval` | active | Administrator ClickERP | Baru, Setujui Promosi, Kembalikan ke Uji Coba | `addons/clickerp_wa_marketing/views/campaign_views.xml:73` | - |
| Kendali Kirim Otomatis | `/odoo/action-clickerp_wa_marketing.action_wa_auto_control` | active | Administrator ClickERP | - | `addons/clickerp_wa_marketing/wizard/control_views.xml:32` | Aksi server: tujuannya ditentukan saat diklik. |

### Perbaikan

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Order | `/odoo/repairs` | active | Staf Gudang, Manajer Pembelian & Gudang, Supervisor Produksi, +3 | Baru, Konfirmasi Perbaikan, Selesaikan Perbaikan, Reserve, Quote | `odoo/addons/repair/views/repair_views.xml:25` | - |
| Laporan ▸ Perbaikan | `/odoo/repair-orders-analysis` | active | Manajer Pembelian & Gudang, Manajer Produksi, Administrator ClickERP | Baru, Konfirmasi Perbaikan, Selesaikan Perbaikan, Reserve, Quote | `odoo/addons/repair/views/repair_views.xml:25` | - |
| Konfigurasi ▸ Produk | `/odoo/action-stock.product_template_action_product` | active | Manajer Pembelian & Gudang, Manajer Produksi, Administrator ClickERP | Baru, Verifikasi Teknis, Ajukan Tinjauan, Setujui Produk, Aktifkan Produk | `odoo/addons/product/views/product_template_views.xml:132` | - |
| Konfigurasi ▸ Tag Order Perbaikan | `/odoo/action-repair.action_repair_order_tag` | disabled | - | Baru | `odoo/addons/repair/views/repair_views.xml:392` | Hanya tampil dalam mode pengembang. |

### Kepegawaian Saya

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Kepegawaian Saya | `/odoo/kepegawaian-saya` | active | Peran / Light User, Staf Penjualan & Pemasaran, Admin Penjualan, +14 | Muat Ulang | `addons/clickerp_hcm/static/src/my_space/my_space.js` | - |

### Langganan

| Menu | Alamat | Status | Peran | Tombol utama | Sumber | Catatan |
|---|---|---|---|---|---|---|
| Langganan ▸ Langganan | `/odoo/action-clickerp_subscriptions.action_subscription_all` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Cetak Transaksi, Batalkan Transaksi, Buat Faktur, Kirim | `addons/clickerp_subscriptions/views/order_views.xml:80` | - |
| Langganan ▸ Penawaran | `/odoo/action-clickerp_subscriptions.action_subscription_quotes` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Baru, Cetak Transaksi, Batalkan Transaksi, Buat Faktur, Kirim | `odoo/addons/sale/views/sale_order_views.xml:190` | - |
| Laporan ▸ Rincian MRR | `/odoo/action-clickerp_subscriptions.action_mrr_snapshot` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Cetak Transaksi, Batalkan Transaksi, Buat Faktur, Kirim, Kirim Faktur PRO FORMA | `odoo/addons/sale/views/sale_order_views.xml:270` | - |
| Laporan ▸ Analisis MRR | `/odoo/action-clickerp_subscriptions.action_mrr_analysis` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | - | `addons/clickerp_subscriptions/views/report_views.xml:26` | - |
| Laporan ▸ Retensi & Churn | `/odoo/action-clickerp_subscriptions.action_retention` | active | Staf Penjualan & Pemasaran, Admin Penjualan, Manajer Penjualan, +2 | Cetak Transaksi, Batalkan Transaksi, Buat Faktur, Kirim, Kirim Faktur PRO FORMA | `odoo/addons/sale/views/sale_order_views.xml:270` | - |
| Konfigurasi ▸ Plan Berulang | `/odoo/action-clickerp_subscriptions.action_plan` | active | Administrator ClickERP | Baru | `addons/clickerp_subscriptions/views/plan_views.xml:3` | - |
| Konfigurasi ▸ Alasan Penutupan | `/odoo/action-clickerp_subscriptions.action_reason` | active | Administrator ClickERP | Baru | `addons/clickerp_subscriptions/views/plan_views.xml:61` | - |
| Konfigurasi ▸ Pengaturan | `/odoo/action-clickerp_subscriptions.action_policy` | active | Administrator ClickERP | - | `addons/clickerp_subscriptions/views/menus.xml:14` | Aksi server: tujuannya ditentukan saat diklik. |

## Alamat HTTP modul ClickERP

Bukan menu: halaman publik, unduhan, dan titik akhir yang dipanggil layar.

| Alamat | Jenis | Masuk | Sumber |
|---|---|---|---|
| `/clickerp/address/config` | jsonrpc | user | `addons/clickerp_address/controllers/main.py:15` |
| `/clickerp/address/lookup` | jsonrpc | user | `addons/clickerp_address/controllers/main.py:21` |
| `/clickerp/address/reverse_zip` | jsonrpc | user | `addons/clickerp_address/controllers/main.py:25` |
| `/clickerp/address/validate` | jsonrpc | user | `addons/clickerp_address/controllers/main.py:29` |
| `/clickerp/address/parse` | jsonrpc | user | `addons/clickerp_address/controllers/main.py:37` |
| `/clickerp/address/external_parse` | jsonrpc | user | `addons/clickerp_address/controllers/main.py:41` |
| `/clickerp/address/hygiene/summary` | jsonrpc | user | `addons/clickerp_address/controllers/main.py:45` |
| `/clickerp/address/hygiene/review` | jsonrpc | user | `addons/clickerp_address/controllers/main.py:49` |
| `/clickerp/address/hygiene/duplicates` | jsonrpc | user | `addons/clickerp_address/controllers/main.py:53` |
| `/appointment` | http | public | `addons/clickerp_appointment/controllers/main.py:27` |
| `/appointment/<int:type_id>` | http | public | `addons/clickerp_appointment/controllers/main.py:34` |
| `/appointment/<int:type_id>/slots` | jsonrpc | public | `addons/clickerp_appointment/controllers/main.py:57` |
| `/appointment/<int:type_id>/book` | jsonrpc | public | `addons/clickerp_appointment/controllers/main.py:76` |
| `/appointment/booking/<string:token>` | http | public | `addons/clickerp_appointment/controllers/main.py:90` |
| `/appointment/booking/<string:token>/cancel` | jsonrpc | public | `addons/clickerp_appointment/controllers/main.py:106` |
| `/clickerp_barcode/rpc/<string:method>` | jsonrpc | user | `addons/clickerp_barcode/controllers/main.py:16` |
| `/documents/share/<string:token>` | http | public | `addons/clickerp_documents/controllers/main.py:34` |
| `/documents/share/<string:token>/<int:doc_id>` | http | public | `addons/clickerp_documents/controllers/main.py:50` |
| `/documents/zip/<int:folder_id>` | http | user | `addons/clickerp_documents/controllers/main.py:61` |
| `/my/documents` | http | user | `addons/clickerp_documents/controllers/portal.py:22` |
| `/my/documents/<int:doc_id>/download` | http | user | `addons/clickerp_documents/controllers/portal.py:27` |
| `/help` | http | user | `addons/clickerp_help/controllers/main.py:33` |
| `/help/<string:code>` | http | user | `addons/clickerp_help/controllers/main.py:37` |
| `/clickerp_help/catalog` | http | user | `addons/clickerp_help/controllers/main.py:42` |
| `/clickerp_help/case/<string:code>` | http | user | `addons/clickerp_help/controllers/main.py:46` |
| `/clickerp_help/route` | http | user | `addons/clickerp_help/controllers/main.py:50` |
| `/clickerp_help/onboarding` | http | user | `addons/clickerp_help/controllers/main.py:54` |
| `/clickerp_help/friction` | http | user | `addons/clickerp_help/controllers/main.py:58` |
| `/clickerp_help/feedback` | http | user | `addons/clickerp_help/controllers/main.py:62` |
| `/helpdesk/<int:team_id>` | http | public | `addons/clickerp_helpdesk/controllers/main.py:45` |
| `/helpdesk/<int:team_id>/submit` | http | public | `addons/clickerp_helpdesk/controllers/main.py:59` |
| `/helpdesk/rate/<string:token>/<int:score>` | http | public | `addons/clickerp_helpdesk/controllers/main.py:78` |
| `/helpdesk/rate/<string:token>` | http | public | `addons/clickerp_helpdesk/controllers/main.py:91` |
| `/my/tickets` | http | user | `addons/clickerp_helpdesk/controllers/main.py:117` |
| `/my/tickets/<int:ticket_id>` | http | user | `addons/clickerp_helpdesk/controllers/main.py:123` |
| `/my/tickets/<int:ticket_id>/reply` | http | user | `addons/clickerp_helpdesk/controllers/main.py:140` |
| `/my/tickets/<int:ticket_id>/close` | http | user | `addons/clickerp_helpdesk/controllers/main.py:150` |
| `/knowledge/share/<string:token>` | http | public | `addons/clickerp_knowledge/controllers/main.py:21` |
| `/my/knowledge/<int:article_id>` | http | user | `addons/clickerp_knowledge/controllers/main.py:29` |
| `/marketing_automation/webhook/<string:token>` | http | public | `addons/clickerp_marketing_automation/controllers/main.py:11` |
| `/mcp` | http | none | `addons/clickerp_mcp/controllers/main.py:45` |
| `/.well-known/oauth-protected-resource` | http | none | `addons/clickerp_mcp/controllers/oauth.py:46` |
| `/.well-known/oauth-protected-resource/mcp` | http | none | `addons/clickerp_mcp/controllers/oauth.py:46` |
| `/.well-known/oauth-authorization-server` | http | none | `addons/clickerp_mcp/controllers/oauth.py:55` |
| `/mcp/oauth/authorize` | http | user | `addons/clickerp_mcp/controllers/oauth.py:112` |
| `/mcp/oauth/token` | http | none | `addons/clickerp_mcp/controllers/oauth.py:144` |
| `/mcp/oauth/revoke` | http | none | `addons/clickerp_mcp/controllers/oauth.py:185` |
| `/mcp/oauth/register` | http | none | `addons/clickerp_mcp/controllers/oauth.py:196` |
| `/uang-masuk/berkas/<int:evidence_id>` | http | user | `addons/clickerp_money_control/controllers/portal.py:205` |
| `/clickerp_dedupe/candidates` | jsonrpc | user | `addons/clickerp_partner_dedupe/controllers/main.py:9` |
| `/clickerp_dedupe/place/autocomplete` | jsonrpc | user | `addons/clickerp_partner_dedupe/controllers/main.py:15` |
| `/clickerp_dedupe/place/details` | jsonrpc | user | `addons/clickerp_partner_dedupe/controllers/main.py:19` |
| `/clickerp_publish/hasil/<int:request_id>/<int:document_id>` | http | user | `addons/clickerp_publish/controllers/main.py:12` |
| `/clickerp/laporan-penjualan/<string:page>.<string:file_type>` | http | user | `addons/clickerp_sales_marketing_report/controllers/main.py:12` |
| `/sign/<string:token>` | http | public | `addons/clickerp_sign/controllers/main.py:35` |
| `/sign/<string:token>/pdf` | http | public | `addons/clickerp_sign/controllers/main.py:82` |
| `/sign/<string:token>/otp/send` | jsonrpc | public | `addons/clickerp_sign/controllers/main.py:101` |
| `/sign/<string:token>/otp/verify` | jsonrpc | public | `addons/clickerp_sign/controllers/main.py:105` |
| `/sign/<string:token>/submit` | jsonrpc | public | `addons/clickerp_sign/controllers/main.py:113` |
| `/sign/<string:token>/decline` | jsonrpc | public | `addons/clickerp_sign/controllers/main.py:122` |
| `/my/clickerp/subscription/<int:order_id>/close` | http | public | `addons/clickerp_subscriptions/controllers/portal.py:21` |
| `/clickerp_wa/webhook` | http | public | `addons/clickerp_wa_hub/controllers/main.py:34` |
| `/wa/l/<string:token>` | http | public | `addons/clickerp_wa_hub/controllers/main.py:66` |
| `/wa/l/<string:token>/open` | http | public | `addons/clickerp_wa_hub/controllers/main.py:75` |
| `/wa/f/<string:token>` | http | public | `addons/clickerp_wa_hub/controllers/main.py:87` |
| `/my/units` | http | user | `addons/clickerp_warranty/controllers/portal.py:95` |
| `/my/units/<int:unit_id>/complaint` | http | user | `addons/clickerp_warranty/controllers/portal.py:111` |
| `/my/units/<int:unit_id>/complaint/send` | http | user | `addons/clickerp_warranty/controllers/portal.py:120` |
