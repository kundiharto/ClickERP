# Katalog studi kasus

Sumber daftar kasus untuk Pusat Panduan. Satu baris satu kasus; isi lengkapnya ditulis di `roles/` atau `end-to-end/` memakai [templat](_TEMPLATE.md). Setelah mengubah berkas ini, jalankan `python3 tools/tutorials_tool.py build-index`.

- **Fitur** adalah keadaan fiturnya di repo: `active`, `partial`, `stub`, `disabled`, atau `missing`.
- **Tutorial** adalah keadaan tulisannya: `planned`, `draft`, `verified`, atau `deprecated`.
- **Siap ditulis** berisi kasus yang fiturnya sudah ada (`active` atau `partial`). **Menunggu fitur** berisi kasus yang fiturnya belum ada; di Pusat Panduan statusnya tampil sebagai "Menunggu Fitur" (`gap_waiting_feature`) tanpa tautan ke layar mana pun.
- Level: L1 rutin harian, L2 variasi, L3 kasus khusus, L4 kendali dan strategi.

## Sales B2B Industri

### Siap ditulis

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `SLB-L1-01` | Tempel chat pelanggan jadi Inquiry berisi kontak dan daftar alat | ADS | daily_ops | `clickerp_pi_inquiry`, `clickerp_smartfill`, `clickerp_partner_dedupe` | `clickerp_pi_inquiry.menu_pi_workspace`, `clickerp_pi_inquiry.menu_pi_inquiry_all` | active | verified | role_restricted | Pelanggan mengirim daftar alat lewat chat; mengetik ulang satu per satu lama dan mudah salah jumlah. |
| `SLB-L1-02` | Dari Inquiry ke penawaran: Cocokkan Produk lalu Penawaran Cepat | PUR | daily_ops | `clickerp_pi_inquiry`, `clickerp_pi_pricing`, `sale` | `clickerp_pi_inquiry.menu_pi_workspace`, `sale.menu_sale_quotations` | active | verified | role_restricted | Permintaan sudah tercatat, tetapi sales masih menyalin produk dan harga ke penawaran satu per satu. |
| `SLB-L1-03` | Mulai hari dari penawaran yang harus ditindaklanjuti | MGT | daily_ops | `clickerp_insights`, `clickerp_project`, `clickerp_roles` | `clickerp_insights.menu_inbox`, `clickerp_project.menu_root` | active | verified | all_internal | Penawaran yang belum dijawab atau hampir berakhir terlupa karena hanya diingat di kepala. |
| `SLB-L2-01` | Satu penawaran berisi barang ready dan indent | PUR, GDG | variation | `clickerp_quotation`, `sale`, `sale_stock` | `sale.menu_sale_quotations` | partial | verified | role_restricted | Pelanggan mengira semua barang dikirim bersamaan padahal sebagian masih diimpor. |
| `SLB-L2-02` | Pelanggan minta termin lebih panjang atau DP lebih kecil dari standar | MGT, FIN | variation | `clickerp_sale_control`, `clickerp_approvals` | `sale.menu_sale_quotations`, `clickerp_sale_control.menu_exception` | active | verified | role_restricted | Sales menjanjikan termin 60 hari tanpa persetujuan, dan Finance baru tahu saat menagih. |
| `SLB-L2-03` | Jumlah pesanan di bawah minimum pembelian (MOQ) | MGT, PUR | variation | `clickerp_sale_control`, `clickerp_approvals` | `sale.menu_sale_quotations`, `clickerp_sale_control.menu_exception` | active | verified | role_restricted | Pelanggan minta 2 unit, padahal pemasok hanya melayani minimal 5 unit. |
| `SLB-L2-04` | Harga di bawah batas: Ajukan Diskon sebelum mengirim | MGT | variation | `clickerp_quotation`, `clickerp_pi_pricing`, `clickerp_approvals` | `sale.menu_sale_quotations`, `clickerp_quotation.menu_discount` | active | verified | role_restricted | Pelanggan menawar rendah dan sales tidak tahu apakah harganya masih boleh dilepas. |
| `SLB-L3-01` | Pelanggan menawar tiga kali: Buat Revisi tanpa nomor baru | ADS | edge_case | `clickerp_quotation` | `sale.menu_sale_quotations` | active | verified | role_restricted | Beberapa PDF beredar dan pelanggan menyetujui versi yang sudah tidak berlaku. |
| `SLB-L3-02` | Pelanggan minta ubah jumlah atau harga setelah pesanan dikonfirmasi | MGT, GDG, FIN | edge_case | `sale`, `clickerp_quotation`, `clickerp_sale_control` | `sale.menu_sale_order` | partial | verified | role_restricted | Isi pesanan berubah setelah disepakati, dan sales tidak tahu mana yang boleh langsung disimpan dan mana yang harus diajukan. |
| `SLB-L3-03` | Impor mundur: sales harus mengabari pelanggan lebih dulu | PUR, GDG | edge_case | `sale_stock`, `purchase`, `clickerp_roles` | `sale.menu_sale_order`, `clickerp_insights.menu_inbox`, `purchase.menu_purchase_form_action` | partial | verified | role_restricted | Tanggal datang impor diubah Pembelian, tetapi sales baru tahu setelah jadwal kirim lewat. |
| `SLB-L3-04` | Sales cuti: siapa yang membalas WhatsApp pelanggannya | MGT | edge_case | `clickerp_wa_hub` | `clickerp_wa_hub.menu_wa_delegation` | active | verified | role_restricted | Pelanggan menunggu jawaban karena nomor penjualan dipegang orang yang sedang cuti. |
| `SLB-L4-01` | Baca scorecard sendiri lalu pilih penawaran yang dikejar minggu ini | MGT | control_strategy | `clickerp_sales_marketing_report`, `clickerp_insights` | `clickerp_sales_marketing_report.menu_user`, `clickerp_insights.menu_inbox` | active | planned | role_restricted | Target baru dilihat di akhir bulan, ketika penawaran yang bisa menutup kekurangannya sudah dingin. |

## Sales Proyek & Instansi

### Siap ditulis

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `SLP-L1-01` | Siapkan spesifikasi dan dokumen alat untuk berkas pengadaan | PUR | daily_ops | `clickerp_pi_dossier` | `clickerp_pi_dossier.menu_pi_dossier`, `clickerp_pi_dossier.menu_pi_spec` | active | verified | role_restricted | Panitia pengadaan meminta spesifikasi dan sertifikat, sedangkan berkasnya tersebar di komputer tiap orang. |
| `SLP-L2-01` | Cari alat menurut rentang ukur saat merek tidak disebut | QCK, PUR | variation | `clickerp_pi_capability`, `clickerp_pi_inquiry` | `clickerp_pi_capability.menu_capability_search`, `clickerp_pi_inquiry.menu_pi_workspace` | partial | verified | role_restricted | Instansi hanya menulis spesifikasi, misalnya 0-10 bar, tanpa merek atau tipe. |
| `SLP-L2-02` | Kontrak kalibrasi tahunan: buat, tagih, dan perpanjang | FIN, QCK | variation | `clickerp_subscriptions`, `sale` | `clickerp_subscriptions.menu_sub_all` | active | verified | role_restricted | Kontrak jasa berkala terlewat ditagih atau habis tanpa ada yang menawarkan perpanjangan. |
| `SLP-L3-01` | Alat belum ada di daftar produk: Minta Discovery | PUR, QCK | edge_case | `clickerp_pi_inquiry`, `clickerp_pi_sourcing` | `clickerp_pi_inquiry.menu_pi_workspace`, `clickerp_pi_sourcing.menu_pi_discovery` | active | verified | role_restricted | Sales menanyakan barang langka lewat chat dan tidak tahu siapa yang sedang mencarinya. |
| `SLP-L4-01` | Prakiraan nilai proyek dari peluang yang belum diputuskan | MGT | control_strategy | `crm` | `crm.crm_menu_forecast`, `crm.menu_crm_opportunities` | active | planned | role_restricted | Proyek besar jatuh di bulan yang sama, tetapi tanggal keputusannya tidak pernah diperbarui sehingga prakiraan meleset. |

### Menunggu fitur

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `SLP-L3-02` | Sewa alat ukur per hari dengan deposit dan jadwal kembali | GDG, QCK, FIN | edge_case | `sale`, `stock` | - | missing | planned | role_restricted | Alat sewaan terlambat kembali dan bentrok dengan jadwal penyewa berikutnya. |

## Admin Sales & CS

### Siap ditulis

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `ADS-L1-01` | Kirim penawaran lewat email atau WhatsApp dari satu dokumen | SLB | daily_ops | `clickerp_quotation`, `clickerp_wa_hub`, `sale` | `sale.menu_sale_quotations`, `clickerp_quotation.menu_profile_mine` | active | verified | role_restricted | PDF diunduh lalu dikirim dari ponsel sehingga tidak ada catatan kapan dan ke siapa penawaran dikirim. |
| `ADS-L1-02` | Cek kontak ganda dan alamat sebelum membuat pelanggan baru | SLB, FIN | daily_ops | `clickerp_partner_dedupe`, `clickerp_address`, `contacts` | `contacts.res_partner_menu_contacts` | active | verified | all_internal | Pelanggan yang sama tercatat dua kali, sehingga riwayat dan piutangnya terpecah. |
| `ADS-L1-03` | Terima keluhan alat, balas, dan tutup sebelum target waktu | QCK, SLB | daily_ops | `clickerp_helpdesk` | `clickerp_helpdesk.menu_my_tickets`, `clickerp_helpdesk.menu_all_tickets` | active | verified | role_restricted | Keluhan masuk dari beberapa saluran dan mudah terlewat bila tidak ada penanggung jawab dan tenggat. |
| `ADS-L2-01` | Tagih ke kantor pusat, kirim ke lokasi proyek | GDG, FIN | variation | `clickerp_address`, `sale`, `contacts` | `contacts.res_partner_menu_contacts`, `sale.menu_sale_order` | partial | verified | role_restricted | Barang dikirim ke alamat penagihan karena alamat proyek hanya ditulis di catatan. |
| `ADS-L2-02` | Atur janji demo alat atau kunjungan ke ruang pamer | SLB, QCK | variation | `clickerp_appointment` | `clickerp_appointment.menu_bookings`, `clickerp_appointment.menu_types` | active | verified | role_restricted | Jadwal demo bentrok dan calon pelanggan lupa datang. |
| `ADS-L2-03` | Kirim teknisi ke lokasi pelanggan dari tiket keluhan | QCK, SLB | variation | `clickerp_field_service`, `clickerp_helpdesk` | `clickerp_helpdesk.menu_my_tickets`, `clickerp_field_service.menu_fsm_tasks` | partial | verified | role_restricted | Teknisi butuh keterangan lengkap dari tiket, dan pelanggan butuh bukti pekerjaan selesai. |
| `ADS-L3-01` | PO pelanggan yang sama masuk dua kali | SLB, GDG | edge_case | `clickerp_duplicate_guard`, `sale` | `sale.menu_sale_quotations`, `sale.menu_sale_order` | active | verified | role_restricted | PO dikirim lewat email dan chat, lalu dua admin membuat pesanan dan barang bisa terkirim dua kali. |
| `ADS-L3-02` | Alat pelanggan rusak: cek garansi lalu buka perbaikan | QCK, GDG, FIN | edge_case | `clickerp_helpdesk`, `repair` | `clickerp_helpdesk.menu_my_tickets`, `repair.repair_order_menu` | partial | verified | role_restricted | Pelanggan mengaku masih garansi, tetapi admin harus mencari faktur dan nomor seri untuk memastikannya. |
| `ADS-L4-01` | Cari penyebab tiket terlambat dari analisis SLA | MGT, QCK | control_strategy | `clickerp_helpdesk` | `clickerp_helpdesk.menu_sla_analysis`, `clickerp_helpdesk.menu_analysis` | active | planned | role_restricted | Keluhan sering lewat target, tetapi tidak jelas tahap mana dan jenis keluhan apa yang paling lambat. |

## Finance AR/AP/Tax

### Siap ditulis

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `FIN-L1-01` | Catat tagihan pemasok dan cocokkan dengan barang yang sudah datang | PUR, GDG | daily_ops | `account`, `purchase`, `clickerp_purchase_match` | `account.menu_action_move_in_invoice_type` | active | verified | role_restricted | Tagihan datang lebih dulu atau jumlahnya beda dengan barang yang diterima, lalu terlanjur dibayar. |
| `FIN-L1-02` | Impor mutasi rekening rupiah dan cocokkan dengan faktur | - | daily_ops | `clickerp_bank_import`, `clickerp_bank_reconcile` | `clickerp_bank_import.menu_clickerp_bank_import`, `clickerp_bank_reconcile.menu_clickerp_bank_matching` | active | verified | role_restricted | Uang masuk terlihat di rekening, tetapi fakturnya masih tertulis belum dibayar. |
| `FIN-L1-03` | Foto struk perjalanan dan ajukan penggantian biaya | HRG, MGT | daily_ops | `hr_expense`, `clickerp_expense_ai` | `hr_expense.menu_hr_expense_my_expenses_all`, `hr_expense.menu_hr_expense_expenses_to_process` | active | verified | all_internal | Struk tol, bensin, dan hotel menumpuk lalu diketik satu per satu di akhir bulan. |
| `FIN-L2-01` | Tagihan ber-PPN tanpa nomor Faktur Pajak: boleh dikreditkan atau tidak? | PUR | variation | `account`, `clickerp_l10n_id_tax` | `account.menu_action_move_in_invoice_type`, `clickerp_l10n_id_tax.menu_tax_vat_line` | active | verified | role_restricted | PPN masukan tidak ikut dikreditkan karena nomor Faktur Pajak lupa diisi. |
| `FIN-L2-02` | Bayar jasa kalibrasi luar: potong PPh 23 dan terbitkan bukti potong | QCK, PUR | variation | `account`, `clickerp_l10n_id_tax` | `account.menu_action_move_in_invoice_type`, `clickerp_l10n_id_tax.menu_tax_withholding` | active | verified | role_restricted | Jasa dibayar penuh karena bagian keuangan lupa memotong PPh. |
| `FIN-L2-03` | Bayar banyak pemasok sekaligus lewat satu berkas bank | MGT | variation | `clickerp_payment_batch` | `account.menu_action_account_payments_payable`, `clickerp_payment_batch.menu_batch_payment_outbound` | partial | verified | role_restricted | Puluhan transfer diketik satu per satu di situs bank dan nomor rekeningnya rawan salah. |
| `FIN-L3-01` | Tagihan yang sama masuk dua kali lewat email dan kurir | PUR | edge_case | `account`, `clickerp_duplicate_guard` | `account.menu_action_move_in_invoice_type` | active | verified | role_restricted | Satu tagihan dicatat dua orang dan hampir dibayar dua kali. |
| `FIN-L4-01` | Tutup Masa PPN tanpa ada faktur bermasalah yang terlewat | MGT | control_strategy | `clickerp_l10n_id_tax` | `clickerp_l10n_id_tax.menu_tax_vat_period`, `clickerp_l10n_id_tax.menu_tax_vat_line` | active | planned | role_restricted | Rekap PPN disusun mendekati batas lapor dan baru ketahuan ada nomor faktur kosong. |
| `FIN-L4-02` | Tagih piutang lewat jatuh tempo secara bertingkat | SLB, MGT | control_strategy | `clickerp_account_followup`, `clickerp_account_reports` | `clickerp_account_followup.menu_followup_partners`, `clickerp_account_reports.menu_report_aged_receivable` | active | planned | role_restricted | Tidak ada yang tahu pelanggan mana sudah diingatkan dan kapan harus diingatkan lagi. |
| `FIN-L4-03` | Tahan pembayaran tagihan yang tidak cocok sampai ada pengecualian | PUR, MGT | control_strategy | `clickerp_purchase_match`, `clickerp_approvals` | `account.menu_action_move_in_invoice_type`, `clickerp_approvals.menu_review` | active | planned | role_restricted | Tagihan dengan harga lebih tinggi dari order tetap lolos dibayar. |

### Menunggu fitur

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `FIN-L3-02` | Cocokkan mutasi rekening dolar setelah membayar pemasok luar negeri | PUR | edge_case | `clickerp_bank_reconcile` | - | missing | planned | role_restricted | Mutasi rekening dolar ditolak saat dicocokkan, sehingga terus menggantung. |
| `FIN-L3-03` | Pelanggan membayar kurang karena memotong PPh kita | SLP, ADS | edge_case | `clickerp_l10n_id_tax`, `clickerp_bank_reconcile` | - | missing | planned | role_restricted | Faktur jasa dibayar kurang 2 persen dan bukti potong dari pelanggan tidak punya tempat pencatatan. |

## Purchasing & Sourcing

### Siap ditulis

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `PUR-L1-01` | Kejar permintaan harga yang belum dijawab pemasok | - | daily_ops | `purchase`, `clickerp_insights` | `purchase.menu_purchase_rfq`, `clickerp_insights.menu_inbox` | active | verified | role_restricted | Permintaan harga dikirim lalu terlupakan sampai penjualan menanyakannya. |
| `PUR-L2-01` | Harga pemasok bertingkat dan ada pesanan minimum | SLB | variation | `clickerp_pi_sourcing` | `clickerp_pi_sourcing.menu_pi_quotation`, `clickerp_pi_sourcing.menu_pi_quotation_line` | active | verified | role_restricted | Harga untuk 1 unit dan 20 unit berbeda, tetapi yang dipakai harga lama di obrolan. |
| `PUR-L2-02` | Hitung biaya mendarat alat impor dalam dolar | FIN, SLB | variation | `clickerp_pi_sourcing`, `clickerp_currency_rate` | `clickerp_pi_sourcing.menu_pi_cost`, `clickerp_pi_sourcing.menu_pi_quotation` | active | verified | role_restricted | Harga jual dihitung dari harga pabrik saja; ongkos kirim dan bea masuk terlupa. |
| `PUR-L2-03` | Minta harga ke tiga pemasok lalu bandingkan | GDG, MGT | variation | `purchase`, `clickerp_pi_sourcing` | `clickerp_pi_sourcing.menu_pi_discovery`, `purchase.menu_purchase_rfq` | partial | verified | role_restricted | Penawaran tiga pemasok disalin ke lembar kerja hanya untuk melihat mana yang termurah. |
| `PUR-L2-04` | Verifikasi spesifikasi datasheet sebelum alat ditawarkan | ITM | variation | `clickerp_pi_dossier`, `clickerp_pi_core` | `clickerp_pi_dossier.menu_pi_spec`, `clickerp_pi_dossier.menu_pi_dossier`, `clickerp_pi_core.menu_pi_verification` | active | verified | role_restricted | Angka akurasi disalin dari pemasok dan belum dicek; bila salah, brosur dan penawaran ikut salah. |
| `PUR-L2-05` | Sertifikat kalibrasi bawaan produk hampir habis masa berlakunya | ITM | variation | `clickerp_pi_dossier`, `clickerp_pi_core`, `clickerp_documents` | `clickerp_pi_core.menu_pi_validity`, `clickerp_pi_dossier.menu_pi_dossier` | active | verified | role_restricted | Sertifikat contoh untuk satu jenis produk segera kedaluwarsa dan harus diperbarui sebelum dipakai menawar. |
| `PUR-L3-01` | Pemasok menaikkan harga setelah kutipannya dipakai | SLB, FIN | edge_case | `clickerp_pi_sourcing` | `clickerp_pi_sourcing.menu_pi_quotation` | active | verified | role_restricted | Harga beli berubah, tetapi penawaran ke pelanggan masih memakai angka lama. |
| `PUR-L4-01` | Jangan membeli dari pemasok yang belum disetujui | QCK, MGT | control_strategy | `clickerp_pi_sourcing`, `clickerp_insights` | `clickerp_pi_sourcing.menu_pi_supplier`, `clickerp_pi_sourcing.menu_pi_sourcing_settings` | partial | planned | role_restricted | Order dikirim ke pemasok baru sebelum legalitas dan mutunya diperiksa. |

## Gudang & Logistik

### Siap ditulis

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `GDG-L1-01` | Terima kiriman pemasok dengan memindai barcode | PUR | daily_ops | `stock`, `clickerp_barcode` | `clickerp_barcode.menu_barcode_root`, `stock.in_picking` | active | verified | role_restricted | Barang dihitung di kertas lalu diketik ulang, dan tipe alat yang mirip sering tertukar. |
| `GDG-L2-01` | Barang datang sebagian, sisanya menyusul minggu depan | PUR, FIN | variation | `stock`, `clickerp_barcode` | `stock.in_picking`, `clickerp_barcode.menu_barcode_root` | active | verified | role_restricted | Sepuluh alat dipesan, enam yang datang, dan sisanya tidak tercatat masih ditunggu. |
| `GDG-L3-01` | Alat rusak saat kardusnya dibuka | QCK, PUR | edge_case | `stock`, `clickerp_quality` | `stock.in_picking`, `clickerp_quality.menu_quality_check`, `clickerp_quality.menu_quality_alert`, `stock.menu_stock_scrap` | active | verified | role_restricted | Alat cacat terlanjur masuk stok bagus lalu dijanjikan ke pelanggan. |
| `GDG-L3-02` | Lacak alat ini masuk kapan dan dikirim ke siapa lewat nomor serinya | QCK, ADS | edge_case | `stock`, `clickerp_barcode` | `clickerp_barcode.menu_barcode_root` | partial | verified | role_restricted | Pelanggan menyebut nomor seri untuk klaim, tetapi petugas tidak tahu asal alatnya. |
| `GDG-L4-01` | Opname gudang: hitung dulu, selisihnya diterapkan orang lain | PRD, MGT | control_strategy | `stock`, `clickerp_barcode` | `stock.menu_action_inventory_tree`, `clickerp_barcode.menu_barcode_root` | active | planned | role_restricted | Penghitung langsung mengubah stok, sehingga selisihnya tidak pernah ditanyakan. |

### Menunggu fitur

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `GDG-L4-02` | Masukkan ongkos kirim impor dan bea masuk ke nilai stok | FIN, PUR | control_strategy | `stock_account`, `clickerp_pi_sourcing` | - | missing | planned | role_restricted | Nilai stok alat impor hanya sebesar harga pabrik, sehingga labanya tampak terlalu besar. |

## Teknisi QC & Kalibrasi

### Siap ditulis

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `QCK-L1-01` | Periksa alat datang sebelum masuk stok | GDG, PUR | daily_ops | `clickerp_quality`, `stock` | `stock.in_picking`, `clickerp_quality.menu_quality_check` | active | verified | role_restricted | Penerimaan tidak bisa divalidasi karena pemeriksaan mutu wajib belum diisi, sementara barang sudah ditunggu sales. |
| `QCK-L2-01` | Siapkan titik pemeriksaan untuk kategori alat ukur tertentu | GDG, PRD | variation | `clickerp_quality` | `clickerp_quality.menu_quality_point` | active | verified | role_restricted | Tidak semua barang perlu diuji; alat ukur butuh uji ukur bertoleransi, sedangkan aksesori cukup dilihat. |
| `QCK-L3-01` | Barang impor gagal uji saat diterima: tahan, catat, minta tindakan | GDG, PUR | edge_case | `clickerp_quality`, `stock` | `clickerp_quality.menu_quality_check`, `clickerp_quality.menu_quality_alert`, `stock.in_picking` | partial | verified | role_restricted | Hasil ukur di luar toleransi, tetapi barang tidak boleh tercampur dengan stok siap jual. |
| `QCK-L3-02` | Satu penerimaan berisi 20 unit berseri dan tiap unit harus diukur | GDG | edge_case | `clickerp_quality`, `stock` | `clickerp_quality.menu_quality_check`, `stock.in_picking` | partial | verified | role_restricted | Hasil ukur harus bisa ditelusuri per nomor seri, bukan satu angka untuk seluruh kiriman. |
| `QCK-L4-01` | Jadwalkan kalibrasi ulang alat standar milik sendiri | PRD, GDG | control_strategy | `maintenance` | `maintenance.menu_equipment_form`, `maintenance.menu_m_request_form` | partial | planned | all_internal | Alat standar yang lewat jadwal kalibrasi membuat semua hasil uji diragukan. |

### Menunggu fitur

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `QCK-L3-03` | Buat sertifikat hasil kalibrasi per nomor seri untuk pelanggan | ADS, SLB | edge_case | `clickerp_quality`, `clickerp_pi_dossier` | - | missing | planned | role_restricted | Pelanggan minta sertifikat dengan nomor seri, titik ukur, koreksi, dan ketidakpastian untuk audit mereka. |
| `QCK-L4-02` | Ingatkan pelanggan sebelum kalibrasi tahunan alatnya jatuh tempo | ADS, SLB | control_strategy | `clickerp_marketing_automation`, `stock` | - | missing | planned | role_restricted | Alat yang terjual tahun lalu waktunya dikalibrasi ulang, tetapi tidak ada yang tahu unit mana dan milik siapa. |

## Produksi & Perakitan

### Siap ditulis

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `PRD-L1-01` | Kerjakan perakitan dari layar bengkel sampai produksi ditutup | QCK, GDG | daily_ops | `clickerp_mrp_shopfloor`, `mrp`, `clickerp_quality` | `clickerp_mrp_shopfloor.menu_clickerp_shopfloor`, `mrp.menu_mrp_production_action` | active | verified | role_restricted | Operator perlu tahu urutan langkah, mencatat waktu, dan menyelesaikan uji wajib tanpa membuka banyak layar. |
| `PRD-L2-01` | Catat nomor seri sensor dan unit jadi saat merakit | QCK, GDG | variation | `clickerp_mrp_shopfloor`, `stock` | `clickerp_mrp_shopfloor.menu_clickerp_shopfloor` | partial | verified | role_restricted | Bila sensor bermasalah, tim harus tahu unit mana yang memakainya. |
| `PRD-L3-01` | Bahan kurang atau alat kerja rusak di tengah produksi | PUR, GDG | edge_case | `clickerp_mrp_shopfloor`, `maintenance`, `clickerp_mrp_panel` | `clickerp_mrp_shopfloor.menu_clickerp_shopfloor`, `clickerp_mrp_panel.menu_clickerp_mrp_panel`, `maintenance.menu_m_request_form` | partial | verified | role_restricted | Pekerjaan berhenti dan perencana baru tahu setelah tenggat lewat. |
| `PRD-L3-02` | Komponen diganti padahal order produksi lama masih berjalan | QCK, PUR | edge_case | `clickerp_plm`, `mrp` | `clickerp_plm.menu_eco`, `mrp.menu_mrp_production_action` | partial | verified | role_restricted | Sensor lama tidak diproduksi lagi; resep baru harus berlaku tanpa mengacaukan order yang sudah dibuka. |
| `PRD-L3-03` | Bongkar unit rakitan untuk mengambil kembali komponennya | GDG, QCK | edge_case | `mrp`, `stock` | `mrp.menu_mrp_unbuild`, `mrp.menu_mrp_scrap` | active | verified | role_restricted | Unit demo dibongkar; komponen yang bagus kembali ke stok dan yang rusak harus dibuang tercatat. |
| `PRD-L4-01` | Susun rencana produksi mingguan dari ramalan dan stok pengaman | PUR, GDG, MGT | control_strategy | `clickerp_mrp_mps`, `clickerp_mrp_planning` | `clickerp_mrp_mps.menu_clickerp_mps`, `clickerp_mrp_mps.menu_clickerp_mps_config`, `clickerp_mrp_planning.menu_clickerp_planning_gantt` | active | planned | role_restricted | Produksi dan pembelian dibuat mendadak karena kebutuhan minggu depan tidak pernah dihitung. |

## IT, Digital & Markom

### Siap ditulis

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `ITM-L1-01` | Ubah chat permintaan brosur dari sales menjadi brief siap kerja | SLB, ADS | daily_ops | `clickerp_pi_creative`, `clickerp_pi_creative_inquiry` | `clickerp_pi_creative.menu_pi_creative_paste`, `clickerp_pi_creative.menu_pi_creative_request` | active | verified | role_restricted | Permintaan datang lewat chat tanpa produk, ukuran, atau tenggat yang jelas. |
| `ITM-L1-02` | Akun karyawan baru dengan peran yang pas | HRG | daily_ops | `clickerp_roles` | `clickerp_roles.menu_clickerp_settings_users` | active | verified | admin_only | Akun baru diberi hak administrator supaya cepat, lalu orangnya bisa membuka data yang bukan urusannya. |
| `ITM-L2-01` | Buat katalog berharga tanpa memakai harga yang sudah kedaluwarsa | PUR, SLB, MGT | variation | `clickerp_pi_creative`, `clickerp_pi_core` | `clickerp_pi_creative.menu_pi_catalog`, `clickerp_pi_creative.menu_pi_asset`, `clickerp_pi_creative.menu_pi_creative_request` | active | verified | role_restricted | Harga di brosur sering tertinggal, lalu pelanggan menagih harga lama. |
| `ITM-L2-02` | Terbitkan artikel produk lalu catat alamat halamannya | QCK, SLB | variation | `clickerp_pi_content` | `clickerp_pi_content.menu_pi_content_calendar`, `clickerp_pi_content.menu_pi_content_all`, `clickerp_pi_content.menu_pi_publication` | partial | verified | role_restricted | Artikel sudah disetujui, tetapi tim harus memindahkannya ke website dan memastikan catatannya cocok. |
| `ITM-L2-03` | Akun hasil impor tidak bisa mengajukan cuti atau absen | HRG | variation | `clickerp_roles`, `hr_holidays`, `hr_attendance` | `base.menu_action_res_users` | partial | verified | admin_only | Setelah impor pengguna, sebagian karyawan tidak menemukan menu Cuti padahal perannya sudah benar. |
| `ITM-L2-04` | Menyambungkan aplikasi AI luar dengan data yang dibatasi | MGT | variation | `clickerp_mcp` | `clickerp_mcp.menu_settings`, `clickerp_mcp.menu_connections`, `clickerp_mcp.menu_clients` | active | verified | admin_only | Karyawan ingin memakai aplikasi AI sendiri, tetapi perusahaan perlu membatasi data yang dibacanya. |
| `ITM-L2-05` | Lampiran faktur dan karyawan terkumpul sendiri di folder | FIN, HRG | variation | `clickerp_documents` | `clickerp_documents.menu_central`, `clickerp_documents.menu_documents`, `clickerp_documents.menu_request` | partial | verified | admin_only | Berkas tersebar di tiap transaksi dan harus dicari satu per satu saat pemeriksaan. |
| `ITM-L3-01` | Satu alat tercatat sebagai dua produk | GDG, PUR | edge_case | `clickerp_product_dedupe` | `clickerp_product_dedupe.menu_products`, `clickerp_product_dedupe.menu_logs` | active | verified | admin_only | Stok terlihat habis padahal tersimpan di produk kembar dengan ejaan berbeda. |
| `ITM-L3-02` | Halaman produk rusak atau memuat spesifikasi lama | QCK, PUR | edge_case | `clickerp_pi_content`, `clickerp_pi_dossier` | `clickerp_pi_content.menu_pi_product_website`, `clickerp_pi_content.menu_pi_link_check`, `clickerp_pi_content.menu_pi_publication`, `clickerp_pi_dossier.menu_pi_spec_impact` | active | verified | role_restricted | Pelanggan membuka tautan mati atau membaca spesifikasi yang sudah direvisi. |
| `ITM-L3-03` | Mencabut akses karyawan pada hari terakhirnya | HRG, MGT | edge_case | `hr`, `clickerp_mcp`, `clickerp_studio` | `base.menu_action_res_users`, `clickerp_mcp.menu_connections`, `clickerp_studio.menu_studio_automations` | partial | verified | admin_only | Orangnya sudah keluar, tetapi akun, aplikasi AI, dan otomasi atas namanya belum tentu berhenti. |
| `ITM-L4-01` | Promo WhatsApp: uji coba, persetujuan orang kedua, lalu kirim | SLB, MGT | control_strategy | `clickerp_wa_marketing`, `clickerp_marketing_automation` | `clickerp_marketing_automation.menu_ma_campaign`, `clickerp_wa_marketing.menu_wa_approval`, `clickerp_wa_marketing.menu_wa_auto_control` | active | planned | admin_only | Salah kirim promo ke ribuan kontak bisa membuat nomor diblokir dan pelanggan kesal. |
| `ITM-L4-02` | Memeriksa perubahan data yang diusulkan asisten AI | MGT | control_strategy | `clickerp_ai`, `clickerp_ai_native` | `clickerp_ai.menu_ai_log`, `clickerp_ai.menu_ai_actions`, `clickerp_ai.menu_ai_settings` | active | planned | admin_only | Manajemen bertanya data apa yang pernah diubah lewat AI dan siapa yang menyetujuinya. |

### Menunggu fitur

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `ITM-L4-03` | Lihat kata kunci dan kunjungan web yang berujung inquiry | MGT, SLB | control_strategy | `clickerp_pi_analytics`, `clickerp_pi_content` | - | missing | planned | role_restricted | Tim konten tidak tahu artikel mana yang benar-benar mendatangkan permintaan dari mesin pencari. |

## HR & GA

### Siap ditulis

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `HRG-L1-01` | Memulai pay run bulanan sampai slip gaji disahkan | FIN | daily_ops | `clickerp_payroll`, `clickerp_payroll_id` | `clickerp_payroll.menu_payroll_dashboard`, `clickerp_payroll.menu_payroll_run_new`, `clickerp_payroll.menu_payroll_runs` | active | verified | role_restricted | Gaji satu perusahaan harus selesai sebelum akhir bulan tanpa ada rekening kosong, slip ganda, atau kontrak yang terlewat. |
| `HRG-L1-02` | Memutuskan pengajuan cuti sebelum hari mulainya | MGT | daily_ops | `hr_holidays`, `clickerp_insights`, `clickerp_planning` | `hr_holidays.menu_open_department_leave_approve`, `hr_holidays.menu_hr_holidays_dashboard` | active | verified | role_restricted | Cuti yang belum diputuskan sampai hari H membuat tim tidak sempat mencari pengganti. |
| `HRG-L1-03` | Menyusun dan menerbitkan jadwal shift mingguan | GDG, PRD | daily_ops | `clickerp_planning` | `clickerp_planning.menu_grid`, `clickerp_planning.menu_open`, `clickerp_planning.menu_publish` | active | verified | role_restricted | Shift yang dibagikan lewat pesan pribadi sering bentrok dengan cuti atau tidak ada yang mengisi. |
| `HRG-L1-04` | Karyawan baru siap bekerja di hari pertamanya | ITM, MGT | daily_ops | `clickerp_hcm`, `hr` | `clickerp_hcm.menu_onboarding` | active | verified | role_restricted | Karyawan baru datang, tetapi akun, laptop, dan kontraknya belum siap karena tiap bagian mengira sudah diurus yang lain. |
| `HRG-L1-05` | Jam absen yang salah dibetulkan tanpa menghapus catatannya | MGT | daily_ops | `clickerp_hcm`, `clickerp_hcm_time`, `hr_attendance` | `clickerp_hcm.menu_my_space`, `clickerp_hcm_time.menu_correction`, `clickerp_hcm_time.menu_issue` | active | verified | all_internal | Mesin absen mati, karyawannya terhitung terlambat, dan potongannya baru ketahuan di slip gaji. |
| `HRG-L2-01` | THR menjelang hari raya untuk semua karyawan | FIN | variation | `clickerp_payroll`, `clickerp_payroll_id` | `clickerp_payroll.menu_payroll_attachments`, `clickerp_payroll.menu_payroll_runs` | partial | verified | role_restricted | THR tiap orang berbeda menurut masa kerja, sehingga HR menghitungnya di luar sistem lalu mengetik satu per satu. |
| `HRG-L2-02` | Jam lembur sebulan masuk ke slip gaji | GDG, PRD | variation | `clickerp_payroll_policy`, `hr_attendance`, `clickerp_payroll` | `clickerp_payroll_policy.menu_attendance_overtime`, `clickerp_payroll_policy.menu_payroll_overtime`, `clickerp_payroll.menu_payroll_runs` | active | verified | role_restricted | Jam lembur ada di absensi, tetapi rupiahnya harus dihitung sendiri dan diketik ulang ke penggajian. |
| `HRG-L2-03` | Kasbon karyawan dicicil lewat potongan gaji | FIN | variation | `clickerp_hcm_payroll` | `clickerp_hcm.menu_my_space`, `clickerp_hcm_payroll.menu_advance` | active | verified | role_restricted | Kasbon dicicil beberapa bulan, lalu tidak ada yang tahu sisa utangnya saat karyawan bertanya atau keluar. |
| `HRG-L2-04` | Naik gaji di tengah bulan | MGT, FIN | variation | `hr`, `clickerp_payroll` | `hr.menu_hr_employee_payroll`, `clickerp_payroll.menu_payroll_runs` | active | verified | role_restricted | Gaji baru berlaku mulai tanggal 16, tetapi slip bulan itu harus memuat dua tarif. |
| `HRG-L2-05` | Kontrak kerja ditandatangani dari jarak jauh | ITM | variation | `clickerp_sign`, `hr`, `clickerp_hcm` | `clickerp_sign.menu_templates`, `clickerp_sign.menu_requests`, `hr.menu_hr_employee_payroll`, `clickerp_hcm.menu_document` | active | verified | role_restricted | Kontrak kertas bolak-balik ke cabang, dan salinan yang sudah ditandatangani sering tidak tersimpan. |
| `HRG-L2-06` | Penilaian kinerja serentak satu departemen | MGT | variation | `clickerp_appraisals` | `clickerp_appraisals.menu_campaign`, `clickerp_appraisals.menu_appraisal`, `clickerp_hcm.menu_my_space` | active | verified | role_restricted | Penilaian tahunan molor karena formulir dibuat satu per satu dan sebagian orang belum punya atasan di sistem. |
| `HRG-L2-07` | Slip gaji sampai ke setiap karyawan tanpa dikirim satu per satu | MGT | variation | `clickerp_hcm`, `clickerp_payroll`, `clickerp_payroll_policy` | `clickerp_hcm.menu_my_space`, `clickerp_payroll.menu_payroll_runs` | active | verified | role_restricted | Setelah gaji dibayar, HR masih mencetak dan mengirim slip satu per satu karena karyawan tidak punya menu untuk membukanya. |
| `HRG-L2-08` | Data mesin absen masuk ke Absensi tanpa diketik ulang | ITM | variation | `clickerp_hcm_time`, `hr_attendance` | `clickerp_hcm_time.menu_import`, `clickerp_hcm_time.menu_issue` | active | verified | role_restricted | Ratusan baris dari mesin absen disalin tangan setiap akhir bulan, dan sebagian tersalin dua kali. |
| `HRG-L2-09` | Rekening gaji berganti setelah diperiksa orang kedua | FIN | variation | `clickerp_hcm` | `clickerp_hcm.menu_my_space`, `clickerp_hcm.menu_bank_change` | active | verified | role_restricted | Rekening diubah menjelang gajian karena pesan yang ternyata bukan dari karyawannya. |
| `HRG-L2-10` | Dokumen karyawan diperbarui sebelum masa berlakunya habis | MGT | variation | `clickerp_hcm` | `clickerp_hcm.menu_document` | active | verified | role_restricted | Kontrak habis tanpa ada yang ingat, dan orangnya tetap bekerja tanpa kontrak yang berlaku. |
| `HRG-L2-11` | Nilai kinerja yang bisa dijelaskan asal angkanya | MGT | variation | `clickerp_hcm_growth`, `clickerp_appraisals` | `clickerp_appraisals.menu_appraisal`, `clickerp_appraisals.menu_template`, `clickerp_hcm_growth.menu_training` | active | verified | role_restricted | Karyawan menanyakan asal nilainya, dan penilainya hanya bisa menjawab menurut pengamatan. |
| `HRG-L2-12` | Keahlian penting tidak bergantung pada satu orang | MGT | variation | `clickerp_hcm_growth` | `clickerp_hcm_growth.menu_skill`, `clickerp_hcm_growth.menu_training`, `clickerp_hcm_growth.menu_workload` | active | verified | role_restricted | Pekerjaan berhenti saat satu-satunya orang yang bisa mengerjakannya tidak masuk. |
| `HRG-L2-13` | Pelamar dinilai dengan kriteria yang sama sampai masuk kerja | MGT, ITM | variation | `clickerp_hcm_recruit`, `clickerp_hcm` | `hr_recruitment.menu_crm_case_categ_all_app`, `clickerp_hcm_recruit.menu_scorecard` | active | verified | role_restricted | Tiap pewawancara menilai dengan ukuran sendiri, dan alasannya tidak tersimpan. |
| `HRG-L3-01` | Cuti baru disetujui setelah slip gaji disahkan | FIN | edge_case | `clickerp_payroll`, `hr_holidays` | `clickerp_payroll.menu_payroll_dashboard`, `clickerp_payroll.menu_payroll_payslips` | active | verified | role_restricted | Cuti tanpa gaji yang terlambat dicatat membuat slip yang sudah disahkan salah bayar. |
| `HRG-L3-02` | Gaji terakhir karyawan yang keluar di tengah bulan | FIN, ITM | edge_case | `hr`, `clickerp_payroll`, `clickerp_payroll_id` | `hr.menu_hr_employee_payroll`, `clickerp_payroll.menu_payroll_run_new` | partial | verified | role_restricted | Karyawan keluar tanggal 10, akunnya diarsipkan esok harinya, sementara gaji 7 hari kerjanya masih harus masuk pay run akhir bulan. |
| `HRG-L3-04` | Karyawan keluar dengan pekerjaan, aset, dan akun yang beres | ITM, MGT | edge_case | `clickerp_hcm`, `clickerp_ownership` | `clickerp_hcm.menu_offboarding`, `clickerp_hcm.menu_handover` | active | verified | role_restricted | Orangnya sudah keluar, tetapi pekerjaannya tetap atas namanya dan laptopnya belum ada yang menagih. |
| `HRG-L3-05` | Gaji yang janggal tertahan sebelum sempat dibayar | FIN, MGT | edge_case | `clickerp_hcm_payroll`, `clickerp_payroll` | `clickerp_payroll.menu_payroll_runs`, `clickerp_hcm_payroll.menu_finding`, `clickerp_hcm_payroll.menu_tariff` | active | verified | role_restricted | Rekening baru diganti atau tarifnya masih lama, dan baru ketahuan setelah gajinya terkirim. |
| `HRG-L3-06` | Komisi penjualan dihitung dari uang yang sudah diterima | FIN, SLB | control_strategy | `clickerp_hcm_commission`, `clickerp_payroll` | `clickerp_hcm_commission.menu_period`, `clickerp_hcm_commission.menu_plan` | active | verified | role_restricted | Komisi dibayar saat pesanan masuk, lalu pelanggannya tidak membayar atau barangnya diretur. |
| `HRG-L4-01` | Periksa siapa mengubah data gaji lewat Jejak Audit | MGT, FIN | control_strategy | `clickerp_payroll` | `clickerp_payroll.menu_audit_trail` | active | verified | management_only | Angka slip berbeda dari bulan lalu dan tidak ada yang ingat komponen apa yang diubah, oleh siapa, dan kapan. |
| `HRG-L4-02` | Aturan SDM yang mengikuti kebiasaan tiap perusahaan | MGT, ITM | control_strategy | `clickerp_hcm`, `clickerp_hcm_time` | `clickerp_hcm.menu_policy_setup`, `clickerp_hcm.menu_policy` | active | verified | role_restricted | Dua perusahaan dalam satu grup punya aturan berbeda soal siapa boleh melihat data pribadi dan menyetujui rekening. |

### Menunggu fitur

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `HRG-L3-03` | Pesangon dan bukti potong pajak karyawan yang berhenti | FIN | edge_case | `clickerp_payroll_id` | - | missing | planned | role_restricted | Karyawan yang berhenti menagih uang pisah dan bukti potong 1721-A1, dan keduanya masih dibuat di luar sistem. |

## Manajer & Direksi

### Siap ditulis

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `MGT-L1-01` | Memutuskan persetujuan yang menunggu setiap pagi | PUR, FIN, HRG | daily_ops | `clickerp_project`, `clickerp_approvals` | `clickerp_project.menu_root`, `clickerp_approvals.menu_review` | active | verified | all_internal | Order dan pembayaran tertahan karena penyetuju tidak tahu ada permintaan yang menunggunya. |
| `MGT-L2-01` | Penyetuju cuti panjang: alihkan keputusan ke rekan | PUR, FIN | variation | `clickerp_approvals` | `clickerp_approvals.menu_review` | active | verified | all_internal | Penyetuju sedang berhalangan, sementara pembelian mendesak menunggu keputusannya. |
| `MGT-L3-01` | Karyawan keberatan karena pekerjaannya dihitung terlambat | HRG | edge_case | `clickerp_performance` | `clickerp_performance.menu_my`, `clickerp_performance.menu_work_adjustment` | active | verified | all_internal | Pekerjaan lewat target karena menunggu pemasok, tetapi nilai karyawannya yang turun. |
| `MGT-L4-01` | Atur standar termin, DP, dan siapa yang boleh menyetujui | FIN, SLB | control_strategy | `clickerp_sale_control`, `clickerp_approvals` | `clickerp_sale_control.menu_control`, `clickerp_approvals.menu_review` | active | planned | management_only | Setiap sales memberi syarat pembayaran sendiri, sehingga risiko piutang tidak terkendali. |
| `MGT-L4-02` | Pelanggan masih menunggak tetapi minta penawaran baru | SLB, FIN | control_strategy | `clickerp_roles`, `clickerp_sale_control`, `clickerp_account_followup` | `clickerp_insights.menu_inbox`, `clickerp_sale_control.menu_exception` | partial | planned | management_only | Pesanan baru dilepas ke pelanggan yang tagihan lamanya sudah lewat jatuh tempo. |
| `MGT-L4-03` | Target, scorecard, dan kunci laporan penjualan bulanan | SLB, SLP | control_strategy | `clickerp_sales_marketing_report` | `clickerp_sales_marketing_report.menu_target`, `clickerp_sales_marketing_report.menu_team`, `clickerp_sales_marketing_report.menu_user`, `clickerp_sales_marketing_report.menu_report` | active | planned | management_only | Angka bulan lalu berubah saat rapat karena laporannya tidak pernah dikunci. |
| `MGT-L4-04` | Pembelian di atas batas nilai wajib disetujui dulu | PUR, ITM | control_strategy | `clickerp_approvals`, `purchase`, `clickerp_roles` | `clickerp_approvals.menu_gate`, `clickerp_approvals.menu_category`, `purchase.menu_purchase_rfq` | partial | planned | management_only | Order pembelian besar terlanjur dikonfirmasi sebelum manajemen melihat nilainya. |
| `MGT-L4-05` | Mencari bagian mana yang membuat pesanan tersendat | HRG, PUR, SLB | control_strategy | `clickerp_performance` | `clickerp_performance.menu_team_radar`, `clickerp_performance.menu_org_processes`, `clickerp_performance.menu_team_workload` | active | planned | management_only | Semua merasa sibuk, tetapi tidak jelas apakah masalahnya beban, proses, atau menunggu pihak lain. |
| `MGT-L4-06` | Mengunci nilai kinerja bulanan supaya tidak berubah lagi | HRG | control_strategy | `clickerp_performance`, `clickerp_appraisals` | `clickerp_performance.menu_config_period`, `clickerp_performance.menu_work_adjustment` | active | planned | management_only | Nilai yang dipakai untuk bonus masih bisa bergeser karena koreksi datang setelah dibahas. |
| `MGT-L4-07` | Membuat aturan peringatan sendiri dan mengujinya dulu | ITM, HRG | control_strategy | `clickerp_insights` | `clickerp_insights.menu_rules`, `clickerp_insights.menu_inbox` | active | planned | role_restricted | Manajer ingin diingatkan pada kondisi khusus timnya, tetapi takut aturannya membanjiri orang dengan pesan. |

### Menunggu fitur

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `MGT-L4-08` | Hitung komisi sales dari faktur yang sudah lunas | SLB, HRG, FIN | control_strategy | `sale`, `account` | - | missing | planned | management_only | Komisi dihitung di lembar kerja terpisah dan diperdebatkan setiap akhir bulan. |
| `MGT-L4-09` | Catat pesaing yang memenangkan penawaran kita | SLB, SLP | control_strategy | `crm`, `sale`, `clickerp_sales_marketing_report` | - | missing | planned | management_only | Penawaran kalah berulang kali, tetapi tidak diketahui kalah dari siapa dan karena harga atau waktu. |

## Lintas Peran

### Siap ditulis

| Kode | Judul | Peran terkait | Kategori | Modul | Menu | Fitur | Tutorial | Akses | Masalah lapangan |
|---|---|---|---|---|---|---|---|---|---|
| `E2E-L2-01` | Pelamar diterima sampai menerima gaji pertama | HRG, ITM, MGT, FIN | end_to_end | `hr_recruitment`, `clickerp_hcm_recruit`, `clickerp_hcm`, `hr`, `clickerp_roles`, `clickerp_sign`, `clickerp_payroll` | `hr_recruitment.menu_crm_case_categ_all_app`, `hr.menu_hr_employee_payroll`, `clickerp_roles.menu_clickerp_settings_users`, `clickerp_sign.menu_templates`, `clickerp_payroll.menu_payroll_run_new`, `clickerp_payment_batch.menu_batch_payment_outbound` | active | verified | role_restricted | Data pelamar diketik ulang di tiap bagian, lalu karyawan baru tidak punya akun, atasan, atau rekening saat gajian. |
| `E2E-L3-01` | Ready + indent: syarat khusus, PO impor, kirim parsial, pelunasan | SLB, MGT, PUR, GDG, FIN | end_to_end | `clickerp_quotation`, `clickerp_sale_control`, `sale_stock`, `purchase`, `stock`, `account` | `sale.menu_sale_quotations`, `clickerp_sale_control.menu_exception`, `sale.menu_sale_order`, `purchase.menu_purchase_form_action`, `stock.stock_picking_type_menu`, `account.menu_action_move_out_invoice_type`, `account.menu_action_account_payments_receivable` | partial | verified | role_restricted | Sebagian barang siap kirim dan sebagian diimpor; tiap bagian memegang jadwal dan tagihan berbeda. |
| `E2E-L3-02` | Alat belum terdaftar: cari pemasok, hitung biaya, sampai penawaran | SLB, PUR, FIN, MGT | end_to_end | `clickerp_pi_inquiry`, `clickerp_pi_sourcing`, `clickerp_pi_pricing`, `sale` | `clickerp_pi_inquiry.menu_pi_workspace`, `clickerp_pi_sourcing.menu_pi_discovery`, `clickerp_pi_sourcing.menu_pi_quotation`, `clickerp_pi_sourcing.menu_pi_cost`, `sale.menu_sale_quotations` | active | verified | role_restricted | Permintaan instansi mandek karena spesifikasi, harga pemasok, dan biaya impor dicek orang berbeda. |
| `E2E-L3-03` | Kapal terlambat dua minggu: dari pemasok sampai pelanggan dan kurs tagihan | PUR, GDG, SLB, FIN | end_to_end | `purchase`, `stock`, `sale`, `clickerp_insights`, `clickerp_currency_rate` | `purchase.menu_purchase_form_action`, `stock.in_picking`, `sale.menu_sale_order`, `clickerp_insights.menu_inbox`, `account.menu_action_move_in_invoice_type` | partial | verified | role_restricted | Pemasok mengabari barang mundur, tetapi penjualan baru tahu saat pelanggan menagih janji. |
| `E2E-L3-04` | Alat cacat kembali dari pelanggan: retur, nota kredit, lalu klaim pemasok | ADS, GDG, QCK, FIN, PUR | end_to_end | `clickerp_helpdesk`, `stock`, `clickerp_quality`, `account`, `purchase` | `clickerp_helpdesk.menu_all_tickets`, `stock.out_picking`, `clickerp_quality.menu_quality_alert`, `account.menu_action_move_out_refund_type`, `account.menu_action_move_in_refund_type` | partial | verified | role_restricted | Barang sudah kembali, tetapi nota kredit dan klaim ke pemasok terlupa karena dibuat terpisah. |
| `E2E-L3-05` | Permintaan yang sering tak terpenuhi: dari pemasok sampai konten dan penawaran | SLB, PUR, QCK, ITM | end_to_end | `clickerp_pi_inquiry`, `clickerp_pi_sourcing`, `clickerp_pi_core`, `clickerp_pi_dossier`, `clickerp_pi_content`, `clickerp_pi_analytics`, `sale` | `clickerp_pi_inquiry.menu_pi_unmet`, `clickerp_pi_sourcing.menu_pi_discovery`, `clickerp_pi_core.menu_pi_verification`, `clickerp_pi_dossier.menu_pi_dossier`, `clickerp_pi_content.menu_pi_content_idea`, `clickerp_pi_inquiry.menu_pi_workspace`, `sale.menu_sale_quotations` | partial | verified | role_restricted | Beberapa pelanggan meminta alat yang sama, tetapi belum ada produknya dan permintaan mereka tercecer. |
| `E2E-L3-06` | Sales resign: pelanggan, penawaran, dan tagihannya tidak telantar | HRG, ITM, MGT, SLB, FIN | end_to_end | `hr`, `clickerp_ownership`, `crm`, `sale`, `clickerp_approvals`, `clickerp_payroll` | `hr.menu_hr_employee_payroll`, `contacts.res_partner_menu_contacts`, `crm.crm_opportunity_report_menu`, `sale.menu_sale_quotations`, `clickerp_ownership.menu_ownership_history`, `clickerp_payroll.menu_payroll_run_new` | partial | verified | role_restricted | Setelah sales keluar, pelanggan dan penawarannya tetap atas nama akun yang sudah mati dan tidak ada yang menindaklanjuti. |
| `E2E-L4-01` | Tutup bulan: stok, tagihan, bank, lalu laporan untuk direksi | GDG, PUR, FIN, MGT | end_to_end | `stock`, `account`, `clickerp_bank_reconcile`, `clickerp_account_reports`, `clickerp_account_closing` | `stock.menu_action_inventory_tree`, `purchase.menu_purchase_form_action`, `clickerp_bank_reconcile.menu_clickerp_bank_matching`, `clickerp_account_reports.menu_report_laba_rugi` | partial | verified | role_restricted | Laporan bulan lalu berubah lagi karena masih ada yang mencatat tagihan mundur. |
| `E2E-L4-02` | Kalibrasi tahunan alat pelanggan dari pengingat sampai faktur | ADS, SLB, QCK, GDG, FIN | end_to_end | `clickerp_marketing_automation`, `sale`, `clickerp_helpdesk`, `clickerp_field_service`, `repair`, `account` | `clickerp_marketing_automation.menu_ma_campaign`, `sale.menu_sale_quotations`, `clickerp_helpdesk.menu_my_tickets`, `clickerp_field_service.menu_fsm_tasks`, `account.menu_action_move_out_invoice_type` | partial | verified | role_restricted | Kalibrasi ulang adalah pendapatan berulang, tetapi hari ini bergantung pada ingatan sales dan catatan terpisah. |
