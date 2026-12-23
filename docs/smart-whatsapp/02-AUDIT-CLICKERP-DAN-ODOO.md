# 02. Audit ClickERP dan Odoo

> Catatan sejarah dari sebelum pembangunan. Keadaan sekarang ada di [kontrak](11-KONTRAK-OMNICRM.md) dan [roadmap](07-ROADMAP.md).

Kembali ke [ringkasan](README.md).

Diperiksa di `master` `3b02acf`. Status pemasangan dibaca dari database `clickerp` dengan transaksi baca-saja: 55 modul ClickERP terpasang, satu perusahaan. Nomor baris Odoo relatif terhadap `odoo/addons/`, nomor baris ClickERP terhadap `addons/`.

## 1. Kesimpulan

1. **Belum ada kode pengiriman WhatsApp.** WhatsApp baru dicatat manual sebagai kanal inquiry (`clickerp_pi_inquiry/data/inquiry_data.xml:14`). Modul `clickerp_whatsapp` memang sudah direncanakan sebagai E4 dan ditunda menunggu konsep ini (`docs/KESENJANGAN.md:88`, `:221`).
2. **Titik sambungnya sudah baik.** Pengiriman email terpusat, hook persetujuan dan tanda tangan sudah ada, dan pola mixin sudah menjadi konvensi.
3. **Tautan dokumen sebagian besar sudah tersedia**, tetapi tidak semuanya aman dibagikan lewat chat (bagian 4).
4. Odoo Community tidak punya modul WhatsApp. Nama model `whatsapp.*` dihindari agar tidak berbenturan dengan edisi Enterprise; usulan memakai `clickerp.wa.*`.

## 2. Fondasi yang bisa dipakai ulang

| Kebutuhan | Yang sudah ada | Bukti |
|---|---|---|
| Kirim email bermerek | `clickerp_send()` | `clickerp_brand/models/mail_template.py:9` |
| Nomor telepon E.164 | `normalize_phone_e164()` | `clickerp_smartfill/lib/identifiers.py` |
| Nomor telepon per model | `_phone_get_number_fields()` | `phone_validation`; contoh `hr_recruitment/models/hr_applicant.py` |
| Daftar tolak nomor | `phone.blacklist` | `phone_validation/models/phone_blacklist.py:8` |
| Cari atau buat kontak | `res.partner._clickerp_find_or_create` | `docs/KONVENSI_INTEGRASI.md` bagian 2 |
| Cocokkan kontak masuk | `evaluate_incoming_partner()`, sudah menyebut WhatsApp | `clickerp_partner_dedupe/models/dedupe_service.py:288` |
| Hook persetujuan | `_clickerp_on_approval` | `clickerp_approvals/models/gate.py:111` |
| Hook tanda tangan | `_clickerp_on_signed` | `clickerp_sign/models/mixin.py:28` |
| Peristiwa pemasaran | `_trigger_event(kind, partner)` | `clickerp_marketing_automation/models/campaign.py:299` |
| Registri dengan dekorator | `@rule` | `clickerp_insights/models/insight_rules.py` |
| Antrean peristiwa idempoten | `clickerp.domain.event` | `clickerp_pi_core/models/events.py` |
| AI dengan penyamaran data | `clickerp.ai.service` | `clickerp_ai/models/ai_service.py:20-40` |
| Menjalankan cron segera atau pada waktu tertentu | `ir.cron._trigger(at)` | `odoo/addons/base/models/ir_cron.py:750` (relatif `odoo/`) |

Antrean di `clickerp_pi_core` ditiru polanya, bukan dijadikan ketergantungan, karena modul itu membawa seluruh Product Intelligence.

## 3. Inventaris 55 modul ClickERP

Kolom **WA**: **Luar** = perlu pesan ke pihak luar, **Dalam** = pesan ke karyawan, **Dukung** = dipakai mesin WhatsApp, **–** = tidak perlu.

### Keuangan

| Modul | Objek dan status penting | WA | Catatan |
|---|---|---|---|
| `clickerp_account_followup` | Tingkat tindak lanjut per pelanggan | Luar | Titik sisip `_clickerp_execute_level` (`models/followup.py:147`); cron per perusahaan (`:167`) |
| `clickerp_l10n_id_tax` | Bukti potong: draf, diterbitkan, batal | Luar | `action_issue` (`models/withholding.py:101`); belum ada tautan publik |
| `clickerp_payment_batch` | Batch: draf, terkirim, direkonsiliasi | Luar | Pemberitahuan pembayaran ke pemasok |
| `clickerp_invoice_ai` | Digitalisasi tagihan | Luar | Meminta dokumen pendukung ke pemasok |
| `clickerp_account_loan` | Jadwal pinjaman | Dalam | Pengingat cicilan |
| `clickerp_account_asset` | Aset | – | |
| `clickerp_account_budget` | Anggaran | Dalam | Cukup lewat rekomendasi proaktif |
| `clickerp_account_closing` | Penutupan tahun | – | |
| `clickerp_account_deferred` | Ditangguhkan | – | |
| `clickerp_account_reports` | Laporan | – | Data sensitif, tidak dikirim lewat WA |
| `clickerp_account_reports_extra` | Arus kas dan pajak | – | Idem |
| `clickerp_bank_import` | Mutasi bank | – | |
| `clickerp_bank_reconcile` | Rekonsiliasi | – | Pemicu "lunas" datang dari faktur |

### Penjualan, pemasaran, layanan

| Modul | Objek dan status penting | WA | Catatan |
|---|---|---|---|
| `clickerp_subscriptions` | `sale.order.sub_state` (`models/subscription.py:65`) | Luar | Kirim faktur `:193-219`; gagal bayar `:335`; perpanjangan `:346` |
| `clickerp_marketing_automation` | Kampanye bercabang | Luar | Tipe aktivitas baru; pelacakan email memakai `mailing.trace`, WA perlu jejak sendiri |
| `clickerp_helpdesk` | Tiket per tahap | Luar | `_on_stage_entered`; email di `models/ticket.py:173,205` |
| `clickerp_field_service` | `project.task` lapangan | Luar | Jadwal kunjungan, teknisi berangkat, selesai (`models/task.py:248`) |
| `clickerp_appointment` | Menunggu, terkonfirmasi, batal, ditolak | Luar | `models/appointment.py:275,360,390-419`; nomor pada pemesanan |

### Produktivitas

| Modul | Objek dan status penting | WA | Catatan |
|---|---|---|---|
| `clickerp_sign` | Permintaan dan penandatangan | Luar | Undangan `models/request.py:121`; pengingat `:195`; selesai `:209` |
| `clickerp_documents` | Berkas, permintaan berkas | Luar | Tautan `models/document.py:140`; pengingat hanya ke pengguna internal (`:296`) |
| `clickerp_knowledge` | Artikel | Luar | Berbagi tautan artikel |
| `clickerp_approvals` | Permintaan persetujuan | Dalam | `_finish` (`models/request.py:184`). Menyetujui tetap di ERP |
| `clickerp_planning` | Slot draf, terbit | Dalam | `_send_schedule_mail` (`models/planning.py:376`) |
| `clickerp_spreadsheet` | Lembar kerja | – | |

### SDM

| Modul | Objek dan status penting | WA | Catatan |
|---|---|---|---|
| `clickerp_payroll` | Slip: draf, disahkan, dibayar, batal (`models/payslip.py:82`) | Dalam | Hanya pemberitahuan "slip tersedia", **tanpa angka** |
| `clickerp_payroll_id` | Komponen Indonesia | – | Mengikuti payroll |
| `clickerp_appraisals` | Penilaian | Dalam | Undangan mengisi; isi penilaian tidak dikirim |

### Manufaktur, mutu, gudang

| Modul | Objek dan status penting | WA | Catatan |
|---|---|---|---|
| `clickerp_quality` | Pemeriksaan, peringatan mutu | Dalam/Luar | Klaim mutu ke pemasok dikirim manual |
| `clickerp_plm` | Perubahan teknik | Dalam | |
| `clickerp_mrp_mps` | Jadwal induk | – | |
| `clickerp_mrp_panel` | Panel | – | |
| `clickerp_mrp_planning` | Penjadwalan | – | |
| `clickerp_mrp_shopfloor` | Pekerjaan lantai produksi | – | |
| `clickerp_barcode` | Pemindaian | – | Pemicu datang dari `stock.picking` |

### Product Intelligence

| Modul | Objek dan status penting | WA | Catatan |
|---|---|---|---|
| `clickerp_pi_inquiry` | Baru sampai selesai (`models/inquiry.py:9`) | Luar | Kanal sudah berregistri; "Bagikan Hasil" hanya internal (`:265`) |
| `clickerp_pi_sourcing` | Penawaran pemasok, permintaan pencarian | Luar | Penawaran segera berakhir (`models/quotation.py:13`) |
| `clickerp_pi_core` | Versi penawaran | Luar | Harga beli dan biaya **tidak boleh** menjadi variabel |
| `clickerp_pi_creative` | Permintaan kreatif, katalog | Luar | Katalog setelah `action_release` (`models/catalog.py:157`) |
| `clickerp_pi_content` | Publikasi | Dalam | |
| `clickerp_pi_pricing` | Pengecualian harga | Dalam | Lewat persetujuan |
| `clickerp_pi_dossier` | Produk 360° | – | |
| `clickerp_pi_analytics` | Analitik | – | |
| `clickerp_pi_creative_inquiry` | Jembatan `auto_install` | – | Contoh pola jembatan kecil |

### Fondasi

| Modul | Peran untuk WhatsApp | WA |
|---|---|---|
| `clickerp_brand` | Alamat dasar tautan, gaya email | Dukung |
| `clickerp_theme` | Token `--ck-*` | Dukung |
| `clickerp_guide` | Panduan pengguna wajib | Dukung |
| `clickerp_smartfill` | Normalisasi telepon, isian cepat | Dukung |
| `clickerp_partner_dedupe` | Mencocokkan nomor masuk | Dukung |
| `clickerp_address` | Alamat kirim untuk variabel | Dukung |
| `clickerp_ai` | Bantuan menulis | Dukung |
| `clickerp_ai_native` | Agen; aksi kirim harus disetujui manusia | Dukung |
| `clickerp_insights` | Rekomendasi "belum dihubungi" | Dukung |
| `clickerp_studio` | Tipe aksi baru "Kirim WhatsApp" | Dukung |
| `clickerp_roles` | Peran dan penghubung lintas modul | Dukung |
| `clickerp_dashboard` | Menu (`static/src/sidebar/menu_map.js`) | Dukung |

## 4. Tautan dokumen

| Dokumen | Tautan | Bisa dibuka tanpa masuk | Catatan |
|---|---|---|---|
| Penawaran, pesanan | `/my/orders/<id>` | Ya, dengan token (`sale/controllers/portal.py:132`) | Penerima bisa menyetujui penawaran (`:347`) |
| Faktur | `/my/invoices/<id>` | Ya, dengan token (`account/controllers/portal.py:144`) | |
| RFQ dan PO | `/my/purchase/<id>` | Ya, dengan token (`purchase/controllers/portal.py:137`) | Konfirmasi: `get_confirm_url` (`purchase/models/purchase_order.py:1325`) |
| Surat jalan | `/my/picking/pdf/<id>` | Ya, dengan token (`sale_stock/controllers/portal.py:36-44`) | Langsung berupa PDF |
| Lowongan | `full_url` | Ya, bila diterbitkan (`website_hr_recruitment/models/hr_job.py:71`) | |
| Jadwal wawancara | `/calendar/meeting/view` | Dengan token peserta (`calendar/controllers/main.py:58`) | |
| Tanda tangan | `/sign/<token>` | Ya | Tautan pribadi per penandatangan |
| Janji temu | `/appointment/booking/<token>` | Ya | |
| Berkas | `/documents/share/<token>` | Bila akses tautan dibuka | |
| Artikel | `/knowledge/share/<token>` | Ya | |
| **Tiket** | `/my/tickets/<id>` | **Tidak**, wajib masuk (`clickerp_helpdesk/controllers/main.py:93`) | Jangan dikirim ke pelanggan tanpa akun portal |
| **Penilaian tiket** | `/helpdesk/rate/<token>/<skor>` | Ya | **Menyimpan nilai lewat GET** (`clickerp_helpdesk/controllers/main.py:62-67`) |
| Lamaran, slip gaji, bukti potong | Tidak ada | – | Dikirim tanpa tautan, atau dibuatkan tautan khusus nanti |

Tiga hal yang perlu diperhatikan:

1. **Tautan bertoken berlaku seperti kunci.** Siapa pun yang menerima terusan pesan bisa membukanya, dan token portal Odoo tidak kedaluwarsa (`portal/models/portal_mixin.py:34-39`).
2. **Pratinjau tautan bisa mengisi penilaian tiket.** Aplikasi chat dapat membuka tautan secara otomatis. Tautan penilaian harus diubah menjadi halaman konfirmasi sebelum dipakai di WhatsApp. Masalah serupa bisa terjadi pada pemindai tautan email.
3. **`web.base.url` harus alamat publik HTTPS.** Alamat lokal tidak bisa dibuka pelanggan, jadi pengiriman harus dicegah bila alamatnya lokal.

## 5. Titik kirim di modul Odoo

| Modul | Status atau hook | Bukti |
|---|---|---|
| `sale` | Terkirim, dikonfirmasi, masa berlaku | `sale/models/sale_order.py:1531` (kirim), `:1755` (`_validate_order`), `:169` (`validity_date`), `:1691` (`_action_confirm`) |
| `account` | Terbit, jatuh tempo, lunas | `account/models/account_move.py:6232` (`_post`), `:389`, `:8309` (`_invoice_paid_hook`) |
| `account` pembayaran | Draf, dibayar, direkonsiliasi | `account/models/account_payment.py:37-43` |
| `purchase` | RFQ, PO, pengingat penerimaan | `purchase/models/purchase_order.py:623`, `:704`, `:1128`, `:189` (`receipt_status`) |
| `stock` | Siap, selesai | `stock/models/stock_picking.py:54`, `:1028` (`_action_done`), `:1093` |
| `hr_recruitment` | Tahap lamaran | `hr_recruitment/models/hr_applicant.py:91`; templat email per tahap `hr_recruitment/models/hr_recruitment_stage.py:19` |
| `calendar` | Wawancara lewat `applicant_id` | `hr_recruitment/models/calendar.py:33` |
| `crm`, `project` | Tahap | mixin `mail.thread`; tugas punya `/my/tasks/<id>` (`project/models/project_task.py:643`) |

**Terpasang dan relevan:** account, account_payment, calendar, contacts, crm, hr, hr_expense, hr_holidays, hr_recruitment, website_hr_recruitment, loyalty, maintenance, mass_mailing, project, purchase, purchase_stock, sale_management, sale_stock, stock, survey, phone_validation, portal, utm, link_tracker, sms dan jembatan `*_sms`.

**Belum terpasang tetapi ada di `./odoo`:**

| Modul | Dampak |
|---|---|
| `stock_delivery` | **Nomor resi** (`carrier_tracking_ref`, `stock_delivery/models/stock_picking.py:28-29`) belum tersedia. Templat resi menunggu modul ini |
| `event` | Undangan dan pengingat acara |
| `repair` | Status perbaikan |
| `purchase_requisition` | Tender pembelian |
| `website_sale` | Keranjang tertinggal |
| `point_of_sale` | Struk |

Modul `crm_sms`, `stock_sms`, dan `hr_recruitment_sms` adalah contoh jembatan kecil per aplikasi. Pola ini ditiru, sedangkan mesin `sms.sms` tidak dipakai karena terikat layanan SMS Odoo dan status yang berbeda.

## 6. Izin dan kerahasiaan

- Peran diberikan lewat `clickerp_roles`, bukan grup satu per satu. Setiap model ber-`company_id` wajib punya aturan perusahaan.
- Data yang **tidak boleh** menjadi variabel templat: gaji, isi penilaian kinerja, harga beli, margin, biaya, NIK, NPWP, nomor rekening, kata sandi, dan token mentah.
- Bila pengirim tidak berhak membaca suatu nilai, pesan tidak boleh membocorkannya. Karena itu nilai diambil dengan hak pengirim, bukan `sudo()`.

## 7. Konflik dan pengembangan tambahan

| Hal | Penjelasan | Sisi |
|---|---|---|
| Pesan ganda | Email dan WA bisa terkirim untuk peristiwa yang sama | ClickERP: pilihan kanal per aturan |
| Dua sumber persetujuan | ClickERP punya `phone.blacklist`, OmniCRM punya status sendiri | Keduanya: aturan paling ketat yang berlaku |
| Nomor kembar | Satu nomor bisa dipakai beberapa kontak | ClickERP: riwayat menempel ke dokumen, bukan hanya nomor |
| Kontak tanpa nomor ponsel | Odoo 20 hanya punya `phone`; bisa berisi nomor kantor | ClickERP: tampilkan nomor sebelum kirim dan izinkan diganti |
| Kanal inquiry | Kanal WA berjenis manual | ClickERP: konektor pada tahap balasan |
| Penilaian tiket lewat GET | Lihat bagian 4 | ClickERP: halaman konfirmasi |
| Referensi pengirim, status massal | Lihat [audit OmniCRM](01-AUDIT-OMNICRM.md) | OmniCRM: tambahan kontrak |

## 8. Kontak, kepemilikan, dan transaksi

### Kontak dan duplikat

| Kebutuhan | Keadaan | Bukti |
|---|---|---|
| Nomor dan email ternormalisasi | Ada | `clickerp_partner_dedupe/models/res_partner.py:57-59` |
| Banyak nomor dan email per kontak | Ada lewat alias | `clickerp_partner_dedupe/models/partner_alias.py:5` |
| Alias ikut diperiksa saat mencari duplikat | Ada | `clickerp_partner_dedupe/models/dedupe_service.py:221` |
| Keputusan masuk: cocok, tinjau, aman dibuat | Ada, beserta kandidat dan alasannya | `clickerp_partner_dedupe/models/dedupe_service.py:287` |
| Antrean kandidat duplikat dan log penggabungan | Ada | `clickerp_partner_dedupe/models/duplicate_candidate.py:11` |
| Individu dan perusahaan | Ada, `parent_id` | Odoo |
| Tautan ke identitas di aplikasi lain | **Belum ada** | – |

### Kepemilikan dan atribusi

| Fakta | Keadaan |
|---|---|
| PJ akun | `res.partner.user_id`. Kontak orang mewarisi PJ perusahaannya bila kosong |
| Sales pada lead | `crm.lead.user_id` dan tim (`crm/models/crm_lead.py:107`) |
| Sumber lead | Sumber, medium, kampanye pada lead; **tidak ada pada kontak** |
| Pencatat pertama | Hanya pembuat catatan secara teknis; menjadi pengguna sistem bila dari impor atau formulir |
| Pemprospek pertama | **Tidak ada** |
| Riwayat PJ | **Hanya teks di chatter.** Modul `mail_tracking` yang menyimpan nilainya belum terpasang (`mail_tracking/models/mail_tracking_value.py:5`) |
| Saat lead digabung | Nilai pertama yang terisi dipertahankan, yang lain hilang (`crm/models/crm_lead.py:1461`) |

Database berisi 22 kontak dan belum ada lead maupun kontak dengan PJ. Tidak ada riwayat lama yang perlu diselamatkan.

### Transaksi yang bisa dibaca dan dijalankan

| Kebutuhan | Sumber |
|---|---|
| Status tagihan pesanan | `invoice_status` (`sale/models/sale_order.py:367`) |
| Sisa dan status bayar | `amount_residual`, `payment_state` (`account/models/account_move.py:578`, `:619`) |
| Pengiriman | `delivery_status` (`sale_stock/models/sale_order.py:80-98`) |
| Produksi per pesanan | `mrp_production_ids` (`sale_mrp/models/sale_order.py:14`) |
| Stok bebas | `free_qty` (`stock/models/product.py:72`) |
| Retur stok | `action_return` pada pengiriman (`stock/models/stock_picking.py:842`); pelanggan bisa mengajukan lewat portal bila diaktifkan (`sale_stock/models/sale_order.py:274`) |
| Inquiry dengan kanal dan referensi pesan | `pi.inquiry` (`clickerp_pi_inquiry/models/inquiry.py:33`) |
| Tiket | `clickerp.helpdesk.ticket` (`clickerp_helpdesk/models/ticket.py:43`) |
| Persetujuan | Gerbang per model (`clickerp_approvals/models/gate.py:87`) |

**API yang ada** hanya JSON-2 bawaan Odoo (`rpc/controllers/json2.py:49`), yang bisa memanggil metode publik apa pun sesuai hak pengguna. Belum ada API ClickERP dengan daftar tindakan terbatas.

**Yang belum ada:** API untuk aplikasi luar, tautan pengguna antarsistem, atribusi, riwayat hubungan gabungan, dan peran CS yang boleh melihat ringkasan transaksi.
