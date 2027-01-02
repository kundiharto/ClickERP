# Audit Penjelasan Tindakan

Dibuat oleh `scripts/check_action_explanations.py --audit` dari katalog `action_info.py` tiap modul dan tampilannya. Jangan disunting dengan tangan. Bentuk mesinnya di [contextual_action_audit.json](contextual_action_audit.json). Cara menulisnya di [STANDAR_PANDUAN_PENGGUNA.md](../STANDAR_PANDUAN_PENGGUNA.md#8-penjelasan-tindakan).

## Ringkasan

| | Sebelum | Sesudah |
|---|---:|---:|
| Tindakan yang punya penjelasan | 53 | 1187 |
| Tindakan yang ditanyakan lebih dulu | 145 | 268 |
| … di antaranya hanya pada keadaan tertentu | 0 | 21 |
| … di antaranya menyebut angka dokumennya | 0 | 124 |

Sebelumnya diperiksa 2350 tombol berbeda dan 239 tindakan di menu Tindakan pada database berisi semua modul. 420 tombol di tampilan ClickERP hanya membuka layar, mencari, atau menghitung; namanya sudah cukup, jadi tidak diberi penjelasan tambahan.

| Risiko | Artinya | Jumlah |
|---|---|---:|
| Kritis | Tidak bisa dibatalkan. Dialognya menaruh fokus di “Batal”; untuk banyak data harus dicentang dulu. | 35 |
| Tinggi | Berdampak ke stok, uang, pesan keluar, atau orang lain. Ditanyakan lebih dulu. | 276 |
| Sedang | Mengubah data, tetapi mudah dikoreksi. Dijelaskan saat ditunjuk. | 807 |
| Rendah | Membuka, mencari, atau menyiapkan. Dijelaskan bila namanya kurang jelas. | 69 |

Hapus dan Arsipkan di semua daftar dan formulir juga memakai dialog yang sama: jumlah datanya, data lain yang ikut terhapus, dan apakah bisa dikembalikan.

## Yang berisiko tinggi dan kritis

### clickerp_account_asset

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Batalkan · `account.asset` `action_cancel`](../../addons/clickerp_account_asset/views/account_asset_views.xml) | Tinggi | Membatalkan aset yang belum pernah disusutkan. | Entri penyusutan draf dihapus. Tidak ada tombol untuk mengaktifkannya lagi; buat aset baru. | dialog konfirmasi: “Ya, Batalkan Aset” |
| [Posting Penyusutan Jatuh Tempo · `account.asset` `action_post_due`](../../addons/clickerp_account_asset/views/account_asset_views.xml) | Tinggi | Memposting penyusutan yang jatuh tempo sampai hari ini. | Entrinya bisa dikembalikan ke draf selama periodenya belum dikunci, tetapi jadwal harian akan mempostingnya lagi. | dialog konfirmasi: “Ya, Posting Penyusutan” |
| [Ubah · `account.asset.modify` `action_modify`](../../addons/clickerp_account_asset/views/wizard_views.xml) | Tinggi | Mengubah sisa durasi dan nilai sisa, lalu menyusun ulang penyusutannya. | Penyusutan yang jatuh tempo sampai tanggal itu diposting. Ubah lagi lewat “Ubah Penyusutan”; yang sudah diposting tetap. | jendela isian |
| [Konfirmasi · `account.asset.sell` `action_confirm`](../../addons/clickerp_account_asset/views/wizard_views.xml) | Tinggi | Menjual atau melepas aset dan memposting jurnalnya. | Penyusutan sampai tanggal pelepasan diposting. Asetnya ditutup. Tidak ada tombol pembatalnya di aset. | jendela isian |

### clickerp_account_closing

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Kunci Tahun Buku · `clickerp.closing` `action_submit`](../../addons/clickerp_account_closing/views/closing_views.xml) | Kritis | Mengunci tahun buku supaya pembukuannya tidak bisa diubah lagi. | Pembukuan terkunci sampai akhir tahun buku itu. Bila belum ada entri penutup, ditanyakan dulu lewat jendela kunci. Manajer Akuntansi bisa klik “Buka Kembali” dengan menulis alasannya. | dialog konfirmasi: “Ya, Kunci Tahun Buku” |
| [Kunci / Buka Kembali · `clickerp.closing.lock` `action_confirm`](../../addons/clickerp_account_closing/views/closing_views.xml) | Tinggi | Mengunci pembukuan periode ini, atau membukanya kembali. | Tanggal kunci perusahaan diubah sesuai yang tertulis di jendela ini. Kuncian dibuka lewat “Buka Kembali” di penutupannya; yang sudah dibuka bisa ditinjau dan dikunci lagi. | jendela isian |

### clickerp_account_followup

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Pulihkan · `account.move` `action_clickerp_bad_debt_restore`](../../addons/clickerp_account_followup/views/bad_debt_views.xml) | Tinggi | Membalik jurnal penghapusan supaya piutangnya kembali harus dibayar. | Jurnal pembaliknya diposting bertanggal hari ini. Bila perlu dihapus lagi, ajukan lewat “Hapus Piutang”. | dialog konfirmasi: “Ya, Pulihkan Piutang” |
| [Pulihkan · `clickerp.bad.debt` `action_restore`](../../addons/clickerp_account_followup/views/bad_debt_views.xml) | Tinggi | Membalik jurnal penghapusan supaya piutangnya kembali harus dibayar. | Jurnal pembaliknya diposting bertanggal hari ini. Bila perlu dihapus lagi, ajukan lewat “Hapus Piutang”. | dialog konfirmasi: “Ya, Pulihkan Piutang” |
| [Kirim · `clickerp.followup.send` `action_send`](../../addons/clickerp_account_followup/views/followup_views.xml) | Tinggi | Mengirim surat pengingat tagihan ke email pelanggan. | Suratnya tercatat di riwayat pelanggan dan dihitung sebagai pengingat yang sudah dikirim. Tidak bisa ditarik setelah terkirim. | jendela isian |
| [Proses Tindak Lanjut · `res.partner` `action_clickerp_followup_run`](../../addons/clickerp_account_followup/views/followup_views.xml) | Tinggi | Menjalankan tingkat pengingat yang sudah waktunya untuk pelanggan yang dipilih. | Bila tingkatnya memakai email, pengingatnya dikirim ke pelanggan. Yang belum waktunya dilewati dan disebut jumlahnya. Email yang sudah terkirim tidak bisa ditarik. | dialog konfirmasi: “Ya, Proses Pengingat” |
| [Proses Tindak Lanjut · `res.partner` `clickerp_followup_process`](../../addons/clickerp_account_followup/views/followup_views.xml) | Tinggi | Menjalankan tingkat pengingat yang sudah waktunya untuk pelanggan ini. | Bila tingkatnya memakai email, pengingatnya dikirim ke pelanggan. Bila tingkatnya membuat tugas, tugasnya dijadwalkan. Email yang sudah terkirim tidak bisa ditarik. | dialog konfirmasi: “Ya, Proses Pengingat” |

### clickerp_account_loan

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Cocokkan · `account.bank.statement.line` `action_book_loan_disbursement`](../../addons/clickerp_account_loan/views/loan_views.xml) | Tinggi | Membukukan mutasi bank ini sebagai pencairan pinjaman. | Di Rekonsiliasi, klik “Batalkan” pada mutasinya. | dialog konfirmasi: “Ya, Cocokkan Pencairan” |
| [Cocokkan · `account.bank.statement.line` `action_book_loan_installment`](../../addons/clickerp_account_loan/views/loan_views.xml) | Tinggi | Membukukan mutasi bank ini sebagai pembayaran angsuran. | Pokok masuk ke akun utang dan bunga ke akun beban. Di Rekonsiliasi, klik “Batalkan” pada mutasinya. | dialog konfirmasi: “Ya, Cocokkan Angsuran” |
| [Catat Tanpa Mutasi · `account.loan` `action_book_disbursement`](../../addons/clickerp_account_loan/views/loan_views.xml) | Tinggi | Membukukan pencairan ke akun bank atau kas tanpa menunggu mutasi. | Jurnalnya langsung diposting bertanggal pinjaman. Klik “Setel Ulang ke Draf” selama belum ada angsuran yang diposting. | dialog konfirmasi: “Ya, Catat Pencairan” |
| [Catat Tanpa Mutasi · `account.loan` `action_book_installments`](../../addons/clickerp_account_loan/views/loan_views.xml) | Tinggi | Memposting semua angsuran yang menunggu tanpa mutasi bank. | Angsuran yang mutasinya sudah ada dilewati. Jurnalnya bisa dikembalikan ke draf selama periodenya belum dikunci. | dialog konfirmasi: “Ya, Catat Angsuran” |
| [Validasi · `account.loan` `action_confirm`](../../addons/clickerp_account_loan/views/loan_views.xml) | Tinggi | Menjalankan pinjaman: menyiapkan entri angsuran dan mencatat pencairannya. | Entri angsuran dibuat sebagai draf; yang jatuh tempo diposting atau menunggu mutasi bank. Pencairan langsung dibukukan kecuali menunggu mutasi bank atau sudah tercatat. Klik “Setel Ulang ke Draf” selama belum ada angsuran yang diposting. | dialog konfirmasi: “Ya, Validasi Pinjaman” |
| [Setel Ulang ke Draf · `account.loan` `action_draft`](../../addons/clickerp_account_loan/views/loan_views.xml) | Tinggi | Mengembalikan pinjaman ke draf dan membongkar entri yang dibuatnya. | Jurnal pencairan dan entri angsuran dihapus atau dibatalkan. Mutasi bank yang sudah dicocokkan dilepas lagi. Klik “Validasi” lagi. | dialog konfirmasi: “Ya, Kembalikan ke Draf” |
| [Catat Tanpa Mutasi · `account.loan.line` `action_book_without_mutation`](../../addons/clickerp_account_loan/views/loan_views.xml) | Tinggi | Memposting angsuran ini ke akun bank pinjaman tanpa mutasi. | Jurnalnya bisa dikembalikan ke draf selama periodenya belum dikunci. | dialog konfirmasi: “Ya, Catat Angsuran” |
| [Sudah Dibukukan · `account.loan.line` `action_mark_booked`](../../addons/clickerp_account_loan/views/loan_views.xml) | Tinggi | Menutup angsuran yang sudah ada di pembukuan dengan jumlah lain, tanpa entri baru. | Entri draf angsurannya dibuang. Klik “Setel Ulang ke Draf” selama belum ada angsuran yang diposting. | dialog konfirmasi: “Ya, Tandai Dibukukan” |

### clickerp_ai

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui & Jalankan / Setujui · `clickerp.ai.action` `action_approve`](../../addons/clickerp_ai/views/ai_views.xml) | Tinggi | Menjalankan usulan AI ini sekarang dengan hak akses Anda. | Yang dikerjakan sesuai isi usulan yang tampil. Bila gagal atau tidak lagi sah, tidak ada yang berubah dan alasannya dicatat. Tidak ada satu tombol batal untuk semua usulan; koreksi di dokumen yang dihasilkan. | dialog konfirmasi: “Ya, Jalankan Usulan” |

### clickerp_ai_native

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Jalankan Sekarang · `clickerp.agent.policy` `action_run_now`](../../addons/clickerp_ai_native/views/agent_views.xml) | Tinggi | Menjalankan agen ini sekarang. | Mode usulan: agen menyusun paket langkah untuk disetujui pemiliknya. Mode otomatis: langkahnya langsung dikerjakan sampai batas harian. Paket yang terlaksana hanya sebagian bisa dibalik lewat “Batalkan Hasilnya”. | dialog konfirmasi: “Ya, Jalankan Agen” |
| [Batalkan / Batalkan Hasilnya · `clickerp.ai.action` `action_undo_plan`](../../addons/clickerp_ai_native/views/agent_views.xml) | Tinggi | Membalikkan hasil paket langkah yang sudah dijalankan agen. | Pesanan penjualan yang dikonfirmasi dibatalkan dan faktur yang diposting dikembalikan ke draf. Langkah jenis lain tidak dibalik. Tidak bisa diulang. Kerjakan lagi dokumennya satu per satu. | dialog konfirmasi: “Ya, Batalkan Hasilnya” |

### clickerp_appointment

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Batalkan · `clickerp.appointment.booking` `action_cancel`](../../addons/clickerp_appointment/views/booking_views.xml) | Tinggi | Membatalkan janji temu dan mengabari pemesannya lewat email. | Jadwalnya di kalender dihapus. Email pembatalan masuk antrean kirim ke pemesan. Tidak bisa dibatalkan. Bila tetap bertemu, buat pemesanan baru. | dialog konfirmasi: “Ya, Batalkan Janji Temu” |
| [Tolak · `clickerp.appointment.booking` `action_decline`](../../addons/clickerp_appointment/views/booking_views.xml) | Tinggi | Menolak permintaan janji temu dan mengabari pemesannya lewat email. | Email penolakan masuk antrean kirim ke pemesan. Tidak bisa dibatalkan. Bila jadi diterima, buat pemesanan baru. | dialog konfirmasi: “Ya, Tolak Janji Temu” |

### clickerp_appraisals

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Reset · `hr.appraisal` `action_reset`](../../addons/clickerp_appraisals/views/appraisal_views.xml) | Tinggi | Mengembalikan penilaian ke draf dan mengosongkan isinya. | Catatan dan umpan balik yang sudah diketik diganti teks awal templat. Indikator dan penyesuaian nilai, bila ada, dihapus. Tidak bisa dibatalkan. Isinya harus diketik ulang. | dialog konfirmasi: “Ya, Reset Penilaian” |
| [Kirim · `hr.appraisal.feedback.wizard` `action_send`](../../addons/clickerp_appraisals/wizard/wizard_views.xml) | Tinggi | Mengirim permintaan umpan balik 360 kepada orang yang dipilih. | Tiap orang menerima tautan survei. Nama penerimanya dicatat di riwayat penilaian. Tidak bisa ditarik setelah terkirim. | jendela isian |
| [Kirim Ulang · `survey.user_input` `action_resend_appraisal_feedback`](../../addons/clickerp_appraisals/views/config_views.xml) | Tinggi | Mengirim ulang undangan umpan balik kepada yang belum selesai mengisi. | Tidak bisa ditarik setelah terkirim. | dialog konfirmasi: “Ya, Kirim Ulang Undangan” |

### clickerp_approvals

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui / Setujui dengan Perubahan · `clickerp.approval.request` `action_approve`](../../addons/clickerp_approvals/views/request_views.xml) | Tinggi | Menyetujui permintaan ini atas nama Anda. | Bila persetujuan yang dibutuhkan sudah lengkap, dokumennya dinyatakan disetujui dan bisa dilanjutkan. Sebagian jenis permintaan langsung menerapkan perubahannya. Selama masih menunggu penyetuju lain, klik “Tarik Keputusan”. Sesudah disetujui penuh, “Batalkan” tidak membalik yang sudah diterapkan. | dialog konfirmasi: “Ya, Setujui Permintaan”, bila perlu |
| [Batalkan · `clickerp.approval.request` `action_cancel`](../../addons/clickerp_approvals/views/request_views.xml) | Tinggi | Membatalkan permintaan persetujuan ini. | Semua keputusan dan tugas meninjaunya dibatalkan. Yang sudah terlanjur diterapkan dari persetujuannya tidak dibalik. Permintaan biasa bisa dibuka lagi dengan “Kembali ke Draft”; yang dari dokumen diajukan ulang dari dokumennya. | dialog konfirmasi: “Ya, Batalkan Permintaan”, bila perlu |
| [Setujui Paksa · `clickerp.approval.request` `action_force_approve`](../../addons/clickerp_approvals/views/request_views.xml) | Tinggi | Menyetujui permintaan ini tanpa menunggu penyetuju lain. | Semua keputusan yang masih menunggu diisi “setuju”. Persetujuan paksa dicatat beserta nama Anda. “Batalkan” tidak membalik yang sudah diterapkan. | dialog konfirmasi: “Ya, Setujui Paksa” |
| [Tolak · `clickerp.approval.request` `action_refuse`](../../addons/clickerp_approvals/views/request_views.xml) | Tinggi | Menolak permintaan ini atas nama Anda. | Permintaannya berstatus Ditolak, tanpa menunggu penyetuju lain. Pemohon diberi tahu, dan dokumen terkaitnya ikut dinyatakan ditolak. “Tarik Keputusan” membuka lagi permintaan biasa; sebagian jenis penolakan harus diajukan ulang. | dialog konfirmasi: “Ya, Tolak Permintaan”, bila perlu |

### clickerp_bank_import

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Hapus yang Dipilih · `clickerp.bank.duplicate` `action_delete_selected`](../../addons/clickerp_bank_import/views/bank_import_views.xml) | Kritis | Menghapus transaksi bank yang dicentang. | Transaksi yang sudah direkonsiliasi ditolak. Tidak bisa dibatalkan; impor lagi berkasnya bila terhapus keliru. | dialog konfirmasi: “Ya, Hapus Transaksi” |
| [Impor · `clickerp.bank.import` `action_import`](../../addons/clickerp_bank_import/views/bank_import_views.xml) | Tinggi | Memasukkan mutasi dari berkas ke rekening ini; yang sudah pernah diimpor dilewati. | Transaksinya tercatat di jurnal banknya dan menunggu dicocokkan. Transaksi yang keliru bisa dihapus lewat “Hapus” di Rekonsiliasi selama belum dicocokkan. | jendela isian |

### clickerp_consignment

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Buat Pesanan · `clickerp.consign.note` `action_sell`](../../addons/clickerp_consignment/views/point_views.xml) | Tinggi | Membuat pesanan untuk barang titipan yang laku lalu mencoba mengonfirmasinya. | Catatan hitungan ditutup. Bila ada yang menahan, pesanannya tetap draf. Sesuai pengaturan, barang bisa langsung dikeluarkan dari lokasi titipan. Pesanan draf atau terkonfirmasi dibatalkan lewat “Batal”; barang yang sudah dikeluarkan dikoreksi lewat retur. | dialog konfirmasi: “Ya, Buat Pesanan Laku” |

### clickerp_currency_rate

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Terima Kurs Ditahan · `clickerp.currency.feed` `action_accept_held`](../../addons/clickerp_currency_rate/views/feed_views.xml) | Tinggi | Menerima kurs yang ditahan karena berbeda jauh dari kurs terakhir. | Kurs langsung dipakai untuk dokumen dan harga baru. Kurs yang keliru bisa diubah di Mata Uang. | dialog konfirmasi: “Ya, Terima Kurs” |

### clickerp_customer_calibration

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan Sertifikat · `clickerp.calibration.certificate` `action_save`](../../addons/clickerp_customer_calibration/wizard/wizard_views.xml) | Tinggi | Mencatat sertifikat laboratorium luar sebagai hasil kalibrasi yang langsung terbit. | Jatuh tempo kalibrasi alatnya dihitung dari tanggal ini. Baris yang berisi beberapa alat dipecah menjadi satu baris per alat. Tidak bisa diubah atau dihapus setelah disimpan. | jendela isian |
| [Terbitkan · `clickerp.calibration.result` `action_issue`](../../addons/clickerp_customer_calibration/views/result_views.xml) | Tinggi | Menerbitkan hasil kalibrasi: nomornya diberikan dan isinya dikunci. | Bila ini pengganti, hasil yang lama ditandai “Diganti”. Bila alatnya sudah terdaftar, jatuh tempo kalibrasinya dihitung dari tanggal ini. Tidak bisa diubah lagi. Bila ada yang salah, klik “Buat Pengganti” lalu terbitkan yang baru. | dialog konfirmasi: “Ya, Terbitkan Hasil” |

### clickerp_customer_protection

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui · `clickerp.customer.transfer` `action_approve`](../../addons/clickerp_customer_protection/views/transfer_views.xml) | Tinggi | Menyetujui pergantian PJ pelanggan dan langsung menerapkannya. | PJ pelanggan berganti. Bila dipilih pada pengajuan, peluang, Inquiry, dan penawaran terbuka ikut pindah. PJ lama, PJ baru, dan pemohon diberi tahu. Keputusan tidak bisa ditarik. Ajukan lagi lewat “Ganti PJ” untuk mengembalikannya. | dialog konfirmasi: “Ya, Setujui Ganti PJ” |

### clickerp_documents

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Urutkan dengan AI · `clickerp.documents.folder` `action_ai_sort`](../../addons/clickerp_documents/views/folder_views.xml) | Tinggi | Memindahkan berkas di folder ini ke folder yang cocok, dibantu AI. | Bila AI aktif, nama dan cuplikan isi berkas dikirim ke penyedia AI. Paling banyak 30 berkas diproses sekali jalan, dan labelnya bisa ditambah. Tidak ada tombol batal. Pindahkan kembali berkasnya satu per satu. | dialog konfirmasi: “Ya, Urutkan Berkas” |
| [Pindah ke Sampah · `clickerp.documents.folder` `action_trash`](../../addons/clickerp_documents/views/folder_views.xml) | Tinggi | Memindahkan folder ini beserta seluruh isinya ke sampah. | Semua subfolder dan dokumen di dalamnya ikut pindah. Sesudah masa simpan sampah habis, isinya dihapus permanen. Klik “Pulihkan” selama belum terhapus permanen. | dialog konfirmasi: “Ya, Buang Folder ke Sampah” |

### clickerp_dropship

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Sudah Diterima Pelanggan · `clickerp.dropship.receive` `action_received`](../../addons/clickerp_dropship/views/views.xml) | Tinggi | Mencatat barang sudah diterima pelanggan dan menyelesaikan kirimannya. | Jumlah dan nomor seri dicatat sebagai terkirim. Sales diberi kabar di pesanannya. Tidak bisa dibatalkan. Koreksi lewat retur pengiriman. | jendela isian |

### clickerp_duplicate_guard

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan dan Konfirmasi · `clickerp.bill.number` `action_confirm`](../../addons/clickerp_duplicate_guard/views/views.xml) | Tinggi | Menyimpan nomor tagihan pemasok lalu membukukan tagihannya. | Klik “Set ke Rancangan” pada tagihannya, selama belum dibayar atau dikunci. | jendela isian |
| [Konfirmasi Tanpa Nomor · `clickerp.bill.number` `action_confirm_without`](../../addons/clickerp_duplicate_guard/views/views.xml) | Tinggi | Membukukan tagihan tanpa nomor dari pemasok. | Di riwayatnya dicatat bahwa tagihan dikonfirmasi tanpa nomor. Klik “Set ke Rancangan” pada tagihannya, selama belum dibayar atau dikunci. | jendela isian |

### clickerp_field_service

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Buat Pesanan/Faktur · `project.task` `action_fsm_create_invoice`](../../addons/clickerp_field_service/views/task_views.xml) | Tinggi | Membuat pesanan penjualan dari material dan jam kerja tugas ini. Belum membuat faktur. | Bila proyeknya diatur demikian, pesanannya langsung dikonfirmasi. Pesanannya bisa dibatalkan dari formulir pesanan. | dialog konfirmasi: “Ya, Buat Pesanan”, bila perlu |
| [Tandai Selesai · `project.task` `action_fsm_validate`](../../addons/clickerp_field_service/views/task_views.xml) | Tinggi | Menyelesaikan tugas lapangan: timer dihentikan, material dicatat, dan laporannya dikunci. | Bila proyeknya mencatat stok, material disiapkan sebagai pengiriman; stok berkurang setelah divalidasi. Material dan tanda tangan pelanggan tidak bisa diubah lagi. Bila berasal dari tiket, laporannya dilampirkan di tiket dan agennya diingatkan. Status tugas bisa dibuka lagi, tetapi pengiriman material dan catatan biaya yang sudah dibuat tetap ada. | dialog konfirmasi: “Ya, Selesaikan Tugas” |

### clickerp_finance_control

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Nyalakan yang Disarankan · `clickerp.finance.control` `action_suggested`](../../addons/clickerp_finance_control/views/control_views.xml) | Tinggi | Menyalakan persetujuan uang keluar dan penguncian riwayat jurnal dengan batas saran. | Pembayaran satuan dan jurnal manual mulai Rp10 juta, nota kredit mulai Rp5 juta, dan semua batch keluar perlu disetujui. Jurnal yang pernah diposting tidak bisa dihapus. Batas yang sudah Anda isi sendiri tidak ditimpa. Matikan atau ubah batasnya di halaman ini. | dialog konfirmasi: “Ya, Nyalakan Kendali” |

### clickerp_hcm

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Lepas Kewajiban · `hcm.asset.handover` `action_waive`](../../addons/clickerp_hcm/views/asset_views.xml) | Tinggi | Melepas kewajiban karyawan untuk mengembalikan aset ini. | Aset tidak lagi tercatat dipegang karyawan ini. Alasannya dicatat di riwayat akses. Tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Lepas Kewajiban” |
| [Setujui · `hcm.bank.change` `action_approve`](../../addons/clickerp_hcm/views/bank_change_views.xml) | Tinggi | Menyetujui perubahan sehingga rekening gaji karyawan diganti dengan yang baru. | Rekening lama tidak lagi dipakai untuk gaji. Karyawan dan pengaju yang punya akun diberi tahu. Tidak bisa dibatalkan. Ajukan perubahan rekening baru. | dialog konfirmasi: “Ya, Ganti Rekening Gaji” |
| [Alihkan dan Selesaikan · `hcm.offboarding` `action_finish_late`](../../addons/clickerp_hcm/views/offboarding_views.xml) | Tinggi | Mengalihkan sisa pekerjaan karyawan yang sudah keluar, lalu menyelesaikan prosesnya. | Yang ditandai Dibiarkan tidak disentuh. Bila ada yang tidak bisa dialihkan, prosesnya belum diselesaikan. Tidak bisa dibatalkan sekaligus. Pekerjaan yang pindah diatur lagi satu per satu. | dialog konfirmasi: “Ya, Alihkan dan Selesaikan” |
| [Jadwalkan Keluar · `hcm.offboarding` `action_schedule`](../../addons/clickerp_hcm/views/offboarding_views.xml) | Tinggi | Menjadwalkan karyawan ini keluar pada hari terakhirnya. | Aset yang masih dipegang harus kembali paling lambat hari terakhirnya. Bila harinya sudah tiba, akses dan data karyawannya langsung ditutup. Klik “Batalkan” selama ia belum keluar. Pekerjaan yang sudah dialihkan tidak dikembalikan. | dialog konfirmasi: “Ya, Jadwalkan Keluar” |
| [Alihkan Semua yang Belum · `hcm.offboarding` `action_transfer_all`](../../addons/clickerp_hcm/views/offboarding_views.xml) | Tinggi | Mengalihkan semua pekerjaan yang belum diputuskan kepada penerimanya. | Penerima yang punya akun aktif mendapat tugas berisi ringkasannya. Tidak bisa dibatalkan sekaligus. Pekerjaan yang pindah diatur lagi satu per satu. | dialog konfirmasi: “Ya, Alihkan Semua” |
| [Batalkan · `hcm.onboarding` `action_cancel`](../../addons/clickerp_hcm/views/onboarding_views.xml) | Tinggi | Membatalkan proses masuk kerja ini. | Bila karyawannya belum mulai bekerja, tanggal kontraknya dikosongkan supaya tidak ikut digaji. Klik “Buka Lagi”. Tanggal kontrak yang dikosongkan harus diisi ulang. | dialog konfirmasi: “Ya, Batalkan Masuk Kerja” |
| [Aktifkan Sandi / Pindahkan ke Kunci Terbaru · `hcm.policy` `action_activate_vault`](../../addons/clickerp_hcm/views/policy_views.xml) | Kritis | Menyandikan data pribadi karyawan, atau memindahkannya ke kunci terbaru. | Tanpa kuncinya, data itu tidak bisa dibuka lagi. Tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Sandikan Data Pribadi” |

### clickerp_hcm_commission

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui dan Kunci · `hcm.commission.period` `action_lock`](../../addons/clickerp_hcm_commission/views/period_views.xml) | Tinggi | Menyetujui komisi dan menguncinya untuk dibayarkan lewat slip gaji. | Komisi yang bisa dibayar menjadi penyesuaian slip gaji tiap karyawan. Angkanya tidak bisa diubah lagi. Tidak bisa dibuka lagi. Selisihnya dicatat sebagai penyesuaian di periode berikutnya. | dialog konfirmasi: “Ya, Setujui dan Kunci Komisi” |

### clickerp_hcm_growth

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui / Setujui dengan Perubahan · `hcm.manpower.request` `action_approve`](../../addons/clickerp_hcm_growth/views/manpower_views.xml) | Tinggi | Menyetujui permintaan dan menambah target rekrutmen pada jabatannya. | Lowongannya tidak langsung diumumkan. Tidak bisa dibatalkan. Target rekrutmen bisa diubah di data jabatan. | dialog konfirmasi: “Ya, Setujui Tambahan Orang” |

### clickerp_hcm_insight

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Tutup Survei · `hcm.pulse` `action_close`](../../addons/clickerp_hcm_insight/views/pulse_views.xml) | Kritis | Menutup survei, menghitung hasilnya, dan menghapus jawaban angka mentahnya. | Survei tidak bisa diisi lagi. Tidak bisa dibuka lagi. | dialog konfirmasi: “Ya, Tutup Survei” |

### clickerp_hcm_payroll

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui / Setujui dengan Perubahan · `hcm.cash.advance` `action_approve`](../../addons/clickerp_hcm_payroll/views/advance_views.xml) | Tinggi | Menyetujui kasbon ini supaya bisa dibayarkan. | Bila kas dan akun kasbon sudah diatur, draf pembayarannya dibuat. Uang belum keluar. Klik “Batalkan” selama uangnya belum dibayarkan. | dialog konfirmasi: “Ya, Setujui Kasbon” |
| [Batalkan · `hcm.cash.advance` `action_cancel`](../../addons/clickerp_hcm_payroll/views/advance_views.xml) | Tinggi | Membatalkan kasbon yang uangnya belum keluar. | Draf pembayarannya ikut dibatalkan. Tidak bisa dibatalkan. Ajukan kasbon baru. | dialog konfirmasi: “Ya, Batalkan Kasbon” |
| [Setujui Gaji · `hr.payslip` `action_approve_pay`](../../addons/clickerp_hcm_payroll/views/payslip_views.xml) | Tinggi | Menyetujui gaji yang sedang diperiksa. | Bila Kebijakan SDM mengunci saat disetujui, slip langsung disahkan dan tidak bisa dibuka lagi. Selama belum dikunci, klik “Tarik untuk Diperbaiki”. | dialog konfirmasi: “Ya, Setujui Gaji” |
| [Kunci · `hr.payslip` `action_lock_pay`](../../addons/clickerp_hcm_payroll/views/payslip_views.xml) | Tinggi | Mengunci gaji yang sudah disetujui dan mengesahkan slipnya. | Slip mendapat nomor, dan draf jurnal gaji dibuat bila aturannya punya akun. Data slip dipotret sebagai bukti. Tidak bisa dibuka lagi. Koreksi lewat “Perbarui Slip Gaji”, yang membuat slip koreksi. | dialog konfirmasi: “Ya, Kunci Gaji” |
| [Setujui Gaji · `hr.payslip.run` `action_approve_pay`](../../addons/clickerp_hcm_payroll/views/payslip_run_views.xml) | Tinggi | Menyetujui gaji yang sedang diperiksa. | Bila Kebijakan SDM mengunci saat disetujui, slip langsung disahkan dan tidak bisa dibuka lagi. Selama belum dikunci, klik “Tarik untuk Diperbaiki”. | dialog konfirmasi: “Ya, Setujui Gaji” |
| [Kunci · `hr.payslip.run` `action_lock_pay`](../../addons/clickerp_hcm_payroll/views/payslip_run_views.xml) | Tinggi | Mengunci gaji yang sudah disetujui dan mengesahkan slipnya. | Slip mendapat nomor, dan draf jurnal gaji dibuat bila aturannya punya akun. Data slip dipotret sebagai bukti. Tidak bisa dibuka lagi. Koreksi lewat “Perbarui Slip Gaji”, yang membuat slip koreksi. | dialog konfirmasi: “Ya, Kunci Gaji” |

### clickerp_hcm_recruit

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [`hr.applicant` `create_employee_from_applicant`](../../addons/clickerp_hcm_recruit/action_info.py) | Tinggi | Menerima pelamar ini dan membuat data karyawannya. | Lamarannya pindah ke tahap Diterima. Gaji yang disepakati diisikan ke data karyawannya. Daftar masuk kerjanya dibuat. Tidak ada tombol untuk membatalkannya. Data karyawan dan daftar masuk kerjanya diurus sendiri-sendiri. | dialog konfirmasi: “Ya, Terima Pelamar”, bila perlu |

### clickerp_hcm_time

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan Hari Libur · `hcm.holiday.load` `action_save`](../../addons/clickerp_hcm_time/wizard/holiday_views.xml) | Tinggi | Menyimpan hari libur yang terbaca ke kalender perusahaan. | Tanggal yang sudah tercatat hanya diperbarui. Bila cuti bersama diatur memotong jatah, cuti yang langsung disetujui dibuat untuk karyawan. Tidak ada tombol untuk membatalkan sekaligus. Libur dan cuti yang terbentuk diurus satu per satu. | jendela isian |

### clickerp_helpdesk

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Gabungkan · `clickerp.helpdesk.merge.wizard` `action_merge`](../../addons/clickerp_helpdesk/wizard/wizard_views.xml) | Kritis | Menggabungkan tiket yang dipilih ke satu tiket tujuan. | Pesan, lampiran, pengikut, label, dan uraian tiket lain dipindahkan ke tiket tujuan. Tiket lainnya diarsipkan. Tidak bisa dipisahkan lagi. | dialog konfirmasi: “Ya, Gabungkan Tiket” |
| [Tutup Tiket · `clickerp.helpdesk.ticket` `action_close`](../../addons/clickerp_helpdesk/views/ticket_views.xml) | Tinggi | Menutup tiket dengan memindahkannya ke tahap penutup timnya. | Waktu tutup dicatat dan target SLA-nya dinilai. Bila tahap penutupnya diatur, pelanggan dikirimi email atau permintaan penilaian. Pindahkan lagi tahapnya untuk membuka tiket; email yang sudah dikirim tidak bisa ditarik. | dialog konfirmasi: “Ya, Tutup Tiket”, bila perlu |

### clickerp_knowledge

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Pindah ke Sampah · `clickerp.knowledge.article` `action_trash`](../../addons/clickerp_knowledge/views/article_views.xml) | Tinggi | Memindahkan artikel ini beserta semua artikel di bawahnya ke sampah. | Setelah 30 hari di sampah, semuanya dihapus permanen. Klik “Pulihkan dari Sampah” selama belum 30 hari. | dialog konfirmasi: “Ya, Pindahkan ke Sampah” |

### clickerp_l10n_id_tax

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Kembalikan ke Draf · `clickerp.tax.fp.answer` `action_confirm`](../../addons/clickerp_l10n_id_tax/views/fp_change_views.xml) | Tinggi | Mengembalikan faktur ke draf sambil mencatat keadaan Faktur Pajaknya di Coretax. | Bila belum diurus, Anda akan diingatkan. Konfirmasi fakturnya lagi. | jendela isian |
| [Tetap Tutup · `clickerp.tax.vat.close` `action_confirm`](../../addons/clickerp_l10n_id_tax/views/tax_views.xml) | Tinggi | Tetap menutup Masa PPN walau masih ada faktur bermasalah, lalu memposting jurnal penutupnya. | Alasannya dicatat di riwayat masa itu. Administrator Pajak bisa klik “Buka Kembali”. | jendela isian |
| [Tutup Masa PPN · `clickerp.tax.vat.period` `action_close`](../../addons/clickerp_l10n_id_tax/views/tax_views.xml) | Tinggi | Menutup Masa PPN dan memposting jurnal penutupnya. | Masa sebelumnya harus sudah ditutup. Rekapnya dihitung ulang lebih dulu. Administrator Pajak bisa klik “Buka Kembali”. | jendela isian |
| [Buka Kembali · `clickerp.tax.vat.period` `action_reopen`](../../addons/clickerp_l10n_id_tax/views/tax_views.xml) | Tinggi | Membuka kembali Masa PPN yang sudah ditutup. | Jurnal penutupnya dibatalkan. Masa yang lebih baru harus dibuka lebih dulu. Klik “Tutup Masa PPN” lagi. | dialog konfirmasi: “Ya, Buka Masa PPN” |
| [Batalkan · `clickerp.tax.withholding` `action_cancel`](../../addons/clickerp_l10n_id_tax/views/tax_views.xml) | Tinggi | Membatalkan bukti potong ini. | Bila punya jurnal utang pajak, jurnalnya ikut dibatalkan dan pelunasannya ke utang vendor dilepas. Tidak bisa dibatalkan; buat bukti potong baru bila masih diperlukan. | dialog konfirmasi: “Ya, Batalkan Bukti Potong” |

### clickerp_landed_cost

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Batalkan Pembagian · `stock.landed.cost` `action_reverse`](../../addons/clickerp_landed_cost/views/landed_cost_views.xml) | Tinggi | Membatalkan biaya impor yang sudah dibukukan dengan pembagian lawan. | Nilai stok dan jurnalnya dikembalikan. Tagihannya bisa dibagi lagi. Bagi lagi tagihannya lewat biaya impor baru. | dialog konfirmasi: “Ya, Batalkan Pembagian” |

### clickerp_login_security

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Wajibkan · `clickerp.login.policy` `action_preset_required`](../../addons/clickerp_login_security/views/policy_views.xml) | Tinggi | Mewajibkan kode masuk bagi peran sensitif. | Berlaku untuk peran sensitif seperti Administrator, direktur, keuangan, dan SDM. Termasuk Anda bila memegang peran itu; yang belum menyiapkan dituntun saat masuk. Ubah lagi aturan per perannya di layar ini. | dialog konfirmasi: “Ya, Wajibkan Kode Masuk” |
| [`res.users` `action_totp_disable`](../../addons/clickerp_login_security/action_info.py) | Tinggi | Mematikan kode masuk, sehingga akun ini cukup memakai kata sandi. | Perangkat yang diingat dilupakan. Ditolak bila perannya wajib memakai kode masuk, kecuali oleh administrator. Siapkan kode masuknya lagi dari awal. | jendela isian |

### clickerp_market_project

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui / Setujui dengan Perubahan · `clickerp.market.handover` `action_approve`](../../addons/clickerp_market_project/views/handover_views.xml) | Tinggi | Menyetujui pergantian PJ proyek dan langsung menerapkannya. | PJ proyeknya menjadi orang di “PJ yang Ditetapkan”. PJ lama tetap menjadi anggota proyek, dan semua pihak dikabari. Ganti lagi lewat “Ganti PJ” di proyeknya. | dialog konfirmasi: “Ya, Ganti PJ Proyek” |
| [Termasuk / Termasuk Proyek Ini · `clickerp.market.match` `action_link`](../../addons/clickerp_market_project/views/project_views.xml) | Kritis | Menautkan ke proyek ini, atau menggabungkan dua proyek bila keduanya diduga ganda. | Pada dugaan ganda, satu proyek dipertahankan dan yang lain ditutup sebagai digabung. PJ pelanggan tidak berubah. Penggabungan proyek tidak bisa dibatalkan. Tautan permintaan bisa diubah di isian “Proyek Pasar”. | dialog konfirmasi: “Ya, Tautkan ke Proyek”, bila perlu |
| [Tutup · `clickerp.market.project` `action_close`](../../addons/clickerp_market_project/views/project_views.xml) | Tinggi | Menutup proyek untuk seterusnya. | Tidak bisa dibuka lagi. | dialog konfirmasi: “Ya, Tutup Proyek” |
| [Verifikasi · `clickerp.market.project` `action_verify`](../../addons/clickerp_market_project/views/project_views.xml) | Tinggi | Menyatakan proyek terverifikasi dan layak dikerjakan. | Pendaftar dan pihak terkait diberi tahu. Tidak ada tombol menarik verifikasi; proyek yang dibatalkan lalu dibuka lagi diperiksa ulang. | dialog konfirmasi: “Ya, Verifikasi Proyek” |

### clickerp_marketing_automation

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Mulai · `marketing.campaign` `action_start`](../../addons/clickerp_marketing_automation/views/campaign_views.xml) | Tinggi | Menjalankan kampanye dan mendaftarkan kontak yang memenuhi syaratnya. | Langkahnya berjalan otomatis sesuai jadwalnya, termasuk mengirim pesan. Langkah yang dulu tertahan karena kampanye dihentikan dilanjutkan. Klik “Hentikan” untuk menahan langkah yang masih menunggu. Pesan yang sudah terkirim tidak bisa ditarik. | dialog konfirmasi: “Ya, Mulai Kampanye” |
| [Buat Kampanye · `marketing.campaign.ai.wizard` `action_generate`](../../addons/clickerp_marketing_automation/wizard/wizard_views.xml) | Tinggi | Menyusun langkah kampanye dari permintaan Anda, dibantu AI bila aktif. | Bila AI aktif, permintaan Anda dikirim ke penyedia AI. Bila diminta mengganti, langkah yang sudah ada dihapus. Langkah yang dihapus tidak bisa dikembalikan. | dialog konfirmasi: “Ya, Ganti Langkah Kampanye”, bila perlu |
| [Daftarkan · `marketing.campaign.enroll.wizard` `action_enroll`](../../addons/clickerp_marketing_automation/wizard/wizard_views.xml) | Tinggi | Mendaftarkan semua kontak yang cocok dengan saringan sebagai peserta. | Paling banyak 10.000 data diperiksa sekali jalan. Peserta baru akan menjalani langkah kampanye, termasuk pesannya. Menghentikan kampanye membatalkan langkah terjadwal; yang sudah terkirim tidak bisa ditarik. | dialog konfirmasi: “Ya, Daftarkan Peserta” |
| [Gunakan Templat Ini · `marketing.campaign.template.wizard` `action_apply`](../../addons/clickerp_marketing_automation/wizard/wizard_views.xml) | Tinggi | Mengisi kampanye dengan langkah-langkah dari templat. | Bila diminta mengganti, langkah yang sudah ada dihapus. Sebagian templat juga membuat program kupon atau daftar baru. Langkah yang dihapus tidak bisa dikembalikan. | dialog konfirmasi: “Ya, Ganti Langkah Kampanye”, bila perlu |
| [Reset · `marketing.participant` `action_reset`](../../addons/clickerp_marketing_automation/views/activity_views.xml) | Tinggi | Mengulang peserta ini dari langkah pertama kampanye. | Riwayat langkahnya dihapus. Pesan yang masih antre dibatalkan. Langkah yang sudah pernah dikirim bisa terkirim lagi. Tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Ulang dari Awal” |
| [Jalankan · `marketing.trace` `action_execute`](../../addons/clickerp_marketing_automation/views/activity_views.xml) | Tinggi | Menjalankan langkah kampanye ini sekarang, tanpa menunggu jadwalnya. | Bila langkahnya berupa pesan, pesannya bisa langsung dikirim ke kontaknya. Tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Jalankan Sekarang” |

### clickerp_mcp

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Cabut Semua Koneksi · `clickerp.mcp.client` `action_revoke_connections`](../../addons/clickerp_mcp/views/client_views.xml) | Kritis | Mencabut akses semua pengguna aplikasi AI ini. | Kunci aksesnya dihapus. Usulannya yang belum diputuskan ditutup. Tidak bisa dibatalkan. Aplikasinya harus disambungkan lagi. | dialog konfirmasi: “Ya, Cabut Semua Koneksi” |
| [Cabut Akses · `clickerp.mcp.connection` `action_revoke`](../../addons/clickerp_mcp/views/connection_views.xml) | Tinggi | Mencabut akses aplikasi AI ini ke data Anda. | Kunci aksesnya dihapus. Usulannya yang belum diputuskan ditutup. Tidak bisa dibatalkan. Aplikasinya harus disambungkan lagi. | dialog konfirmasi: “Ya, Cabut Akses” |

### clickerp_money_control

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Cocokkan · `clickerp.fund.case` `action_match_best`](../../addons/clickerp_money_control/views/fund_case_views.xml) | Tinggi | Membukukan uang masuk ini ke dokumen kandidat terbaiknya. | Pelanggannya dicatat sebagai pemilik uang. Kelebihan bayar menjadi kredit pelanggan; potongan yang dikenali dibukukan sesuai saran. Di Rekonsiliasi, klik “Batalkan” pada mutasinya. | dialog konfirmasi: “Ya, Cocokkan Uang” |
| [Pindahkan untuk Tutup Buku · `clickerp.fund.case` `action_park`](../../addons/clickerp_money_control/views/fund_case_views.xml) | Tinggi | Memindahkan uang tanpa pemilik dari akun penampung ke akun dana belum teridentifikasi. | Jurnalnya langsung dibukukan. Kasusnya tetap terbuka. Di Rekonsiliasi, klik “Batalkan” pada mutasinya. | dialog konfirmasi: “Ya, Pindahkan Dana” |
| [Kirim / Simpan · `clickerp.fund.note` `action_confirm`](../../addons/clickerp_money_control/wizard/fund_wizard_views.xml) | Tinggi | Menyimpan pertanyaan, sengketa, pembatalan pemilik, atau pengembalian lewat bank pada kasus ini. | Pertanyaan menjadi tugas orang yang ditanya. Pengembalian lewat bank memindahkan uangnya ke akun dana belum teridentifikasi. Sengketa ditutup lewat “Sengketa Selesai”; pemindahan uang dibatalkan di Rekonsiliasi. | jendela isian |
| [Simpan · `clickerp.fund.owner` `action_confirm`](../../addons/clickerp_money_control/wizard/fund_wizard_views.xml) | Tinggi | Menyimpan pemilik uang ini beserta buktinya, lalu memperlakukan uangnya sesuai pilihan. | Pilihan kredit atau titipan langsung membukukan jurnalnya. Pilihan “Catat pemiliknya saja” tidak membukukan apa pun. Klik “Batalkan Pemilik”; bila sudah dibukukan, batalkan dulu pencocokannya di Rekonsiliasi. | jendela isian |
| [Bayar lewat Berkas Bank · `clickerp.refund.confirm` `action_bank_file`](../../addons/clickerp_money_control/wizard/refund_wizard_views.xml) | Tinggi | Membukukan pembayaran sekarang supaya bisa dimasukkan ke berkas bank. | Pembayaran keluar diposting bertanggal hari ini. Pengajuan tetap menunggu konfirmasi setelah bank memprosesnya. Manajer Keuangan bisa klik “Pembayaran Gagal” selama uangnya belum terlihat keluar di mutasi bank. | dialog konfirmasi: “Ya, Bukukan Pembayaran” |
| [Konfirmasi Pembayaran · `clickerp.refund.confirm` `action_confirm`](../../addons/clickerp_money_control/wizard/refund_wizard_views.xml) | Tinggi | Mencatat transfer yang sudah Anda kirim beserta referensi dan buktinya. | Bila belum dibukukan, pembayaran keluar diposting dan melunasi sumber uangnya. Pengajuannya menjadi Dibayar. Pelanggan yang punya alamat portal dikabari lewat email. Manajer Keuangan bisa klik “Pembayaran Gagal” selama uangnya belum terlihat keluar di mutasi bank. | jendela isian |
| [Nyatakan Gagal · `clickerp.refund.fail` `action_confirm`](../../addons/clickerp_money_control/wizard/refund_wizard_views.xml) | Tinggi | Menyatakan pembayaran ini gagal supaya bisa dibayar ulang. | Pembayaran yang sudah dibukukan dibatalkan. Pengajuan kembali Disetujui, atau ditinjau ulang bila uangnya tidak tersedia lagi. Tidak bisa dibatalkan; bayar lagi lewat “Bayar”. | jendela isian |
| [Undang · `clickerp.refund.invite` `action_confirm`](../../addons/clickerp_money_control/wizard/refund_wizard_views.xml) | Tinggi | Mendaftarkan email orang ini untuk mengajukan pengembalian lewat portal. | Bila belum punya akun portal, akunnya dibuat dan undangan dikirim ke emailnya. Alamat baru pengganti alamat lama menunggu dibenarkan rekan Keuangan lain. Cabut alamatnya lewat “Cabut” di Kontak Portal. | jendela isian |
| [Kirim · `clickerp.refund.reply` `action_confirm`](../../addons/clickerp_money_control/wizard/refund_wizard_views.xml) | Tinggi | Mengirim pesan ke pelanggan, meminta kelengkapan, atau menolak pengajuannya. | Pelanggan yang punya alamat portal menerima pesannya lewat email. Penolakan menutup pengajuan. Pesan yang terkirim tidak bisa ditarik; pengajuan yang ditolak harus diajukan baru. | jendela isian |
| [Bayar / Lanjutkan Pembayaran · `clickerp.refund.request` `action_pay`](../../addons/clickerp_money_control/views/refund_views.xml) | Tinggi | Memulai pembayaran pengembalian dan mengunci pengajuannya atas nama Anda. | Nomor rekening tujuan ditampilkan dan pembukaannya dicatat. Pembayaran baru dibukukan setelah Anda mengonfirmasinya. Bila transfernya tidak jadi, klik “Pembayaran Gagal”. | jendela isian |

### clickerp_mrp_mps

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Batalkan yang Belum Berjalan · `clickerp.mps.run` `action_cancel_open`](../../addons/clickerp_mrp_mps/views/mps_views.xml) | Tinggi | Membatalkan semua pasokan di kelompok ini yang belum dikerjakan. | Order produksi, transfer, atau baris pembeliannya dibatalkan atau dikurangi. Jumlahnya kembali muncul di jadwal induk. Yang sudah berjalan tidak diubah. Tidak bisa dibatalkan; pasokannya harus dibuat lagi dari jadwal induk. | dialog konfirmasi: “Ya, Batalkan Pasokan” |
| [Batalkan · `clickerp.mps.run.line` `action_cancel`](../../addons/clickerp_mrp_mps/views/mps_views.xml) | Tinggi | Membatalkan pasokan ini dan mengembalikan jumlahnya ke jadwal induk. | Order produksi, transfer, atau baris pembeliannya dibatalkan atau dikurangi. Tidak bisa dibatalkan; pasokannya harus dibuat lagi dari jadwal induk. | dialog konfirmasi: “Ya, Batalkan Pasokan” |

### clickerp_order_confirm

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Pelanggan Setuju · `sale.order` `action_order_confirm_yes`](../../addons/clickerp_order_confirm/views/sale_views.xml) | Tinggi | Mencatat bahwa pelanggan menyetujui Konfirmasi Order. | Bila konfirmasi otomatis dinyalakan, pesanannya langsung dikonfirmasi. Bila belum dikonfirmasi, klik “Buat Revisi” untuk menggugurkannya. Bila sudah, klik “Batal” di pesanan. | dialog konfirmasi: “Ya, Catat Persetujuan” |

### clickerp_order_supply

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Tetapkan Harga Jual / Tetapkan · `clickerp.price.check` `action_set_price`](../../addons/clickerp_order_supply/views/price_check_views.xml) | Tinggi | Menetapkan harga jual baru untuk produk ini. | Harga di produk berganti dan produknya bisa ditawarkan. Draf penawaran yang bertanya ikut memakai harga baru bila harganya belum diubah orang. Semua yang bertanya dikabari. Ganti harganya lagi di produk. | dialog konfirmasi: “Ya, Tetapkan Harga” |
| [Terima Barang · `stock.picking.batch` `action_done`](../../addons/clickerp_order_supply/views/packing_views.xml) | Tinggi | Memvalidasi transfer di batch ini sekaligus dan mencatatnya di stok. | Transfer yang belum ada jumlahnya dilepas dari batch, tidak ikut divalidasi. Tidak bisa dibatalkan. Untuk mengembalikan barangnya, klik “Retur” di transfernya. | dialog konfirmasi: “Ya, Validasi Batch” |

### clickerp_partner_dedupe

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Gabungkan · `partner.safe.merge.wizard` `action_merge`](../../addons/clickerp_partner_dedupe/views/merge_wizard_views.xml) | Kritis | Menggabungkan dua kontak menjadi satu. | Transaksi dan data terkait dipindahkan ke kontak yang dipertahankan. Kontak satunya diarsipkan. Tidak bisa dibatalkan. | jendela isian |

### clickerp_payment_batch

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Validasi · `account.batch.payment` `validate_batch`](../../addons/clickerp_payment_batch/views/batch_views.xml) | Tinggi | Mengesahkan batch dan menandainya terkirim ke bank. | Pembayaran draf yang disetujui bersama batch ini diposting. Bila batch memakai berkas bank, berkasnya dibuat. Klik “Kembali ke Draf” selama bank belum memprosesnya; batch keluar hanya oleh Administrator Akuntansi. | dialog konfirmasi: “Ya, Validasi Batch” |
| [Kembalikan ke Draf · `account.batch.payment.reset` `action_confirm`](../../addons/clickerp_payment_batch/views/batch_views.xml) | Tinggi | Mengembalikan batch keluar ke draf dan menyatakan berkasnya belum diproses bank. | Berkas bank yang lama dihapus dari batch. Alasannya dicatat di riwayat batch. Klik “Validasi” lagi; berkas baru dibuat. | jendela isian |

### clickerp_payment_stage

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Tandai Tercapai · `clickerp.sale.stage` `action_mark_reached`](../../addons/clickerp_payment_stage/views/stage_views.xml) | Tinggi | Menandai tahap pembayaran tercapai sehingga siap ditagih. | Nama Anda dicatat. Bila tahapnya siap ditagih, Keuangan diberi tugas menagih. Pelanggan bisa langsung dikirimi email, sesuai pengaturan perusahaan. Tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Tandai Tercapai” |

### clickerp_payroll

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Batalkan · `hr.payslip` `action_payslip_cancel`](../../addons/clickerp_payroll/views/payslip_views.xml) | Tinggi | Membatalkan slip gaji sehingga tidak dibayarkan. | Draf jurnal gajinya dihapus atau dibatalkan. Klik “Setel ke Draf”, lalu “Validasi” lagi. | dialog konfirmasi: “Ya, Batalkan Slip Gaji” |
| [Validasi · `hr.payslip` `action_validate`](../../addons/clickerp_payroll/views/payslip_views.xml) | Tinggi | Mengesahkan slip gaji supaya siap dibayar dan tidak bisa diubah langsung. | Slip mendapat nomor. Bila aturan gajinya punya akun, draf jurnal gaji dibuat. Bila Kebijakan Penggajian diatur begitu, slipnya masuk antrean email karyawan. Klik “Setel ke Draf”, selama slip belum dibayar atau dikunci dan jurnalnya belum diposting. | dialog konfirmasi: “Ya, Validasi Slip Gaji” |
| [Koreksi · `hr.payslip.correction.wizard` `action_correct`](../../addons/clickerp_payroll/wizard/payslip_wizard_views.xml) | Tinggi | Membuat slip pembalik dari slip lama dan slip pengganti yang dihitung ulang. | Slip pembalik langsung divalidasi. Slip pengganti masih draf. Tidak ada tombol untuk membatalkannya. Periksa slip pengganti sebelum divalidasi. | jendela isian |
| [Hanya Balikkan · `hr.payslip.correction.wizard` `action_revert`](../../addons/clickerp_payroll/wizard/payslip_wizard_views.xml) | Tinggi | Membuat slip pembalik dari slip lama tanpa membuat slip pengganti. | Slip pembalik langsung divalidasi. Tidak ada tombol untuk membatalkannya. | jendela isian |
| [Bayar · `hr.payslip.pay.wizard` `action_pay`](../../addons/clickerp_payroll/wizard/payslip_wizard_views.xml) | Tinggi | Menandai slip yang divalidasi sebagai dibayar; mode file bank juga membuat file transfernya. | Aplikasi tidak mentransfer uang. Bonus dan potongan pada slip dicatat sudah terpakai. Klik “Tandai Belum Dibayar” pada slip atau pay run. | jendela isian |
| [Validasi · `hr.payslip.run` `action_validate`](../../addons/clickerp_payroll/views/payslip_run_views.xml) | Tinggi | Mengesahkan semua slip draf di pay run ini. | Tiap slip mendapat nomor; bila aturan gajinya punya akun, draf jurnal gaji dibuat. Bila Kebijakan Penggajian diatur begitu, slipnya masuk antrean email karyawan. Tiap slip bisa “Setel ke Draf”, selama belum dibayar atau dikunci dan jurnalnya belum diposting. | dialog konfirmasi: “Ya, Validasi Semua Slip” |

### clickerp_payroll_policy

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Berlakukan · `hr.payroll.policy` `action_activate`](../../addons/clickerp_payroll_policy/views/policy_views.xml) | Tinggi | Memberlakukan kebijakan ini untuk perhitungan gaji sejak tanggal mulainya. | Slip yang dihitung sesudah ini memakainya. Slip yang sudah divalidasi tidak berubah. Klik “Hentikan”. | dialog konfirmasi: “Ya, Berlakukan Kebijakan” |
| [Hentikan · `hr.payroll.policy` `action_deactivate`](../../addons/clickerp_payroll_policy/views/policy_views.xml) | Tinggi | Menghentikan kebijakan ini sehingga tidak dipakai lagi saat menghitung gaji. | Slip yang dihitung sesudah ini tidak memakainya, termasuk untuk bulan yang lalu. Klik “Berlakukan” lagi. | dialog konfirmasi: “Ya, Hentikan Kebijakan” |
| [Kirim lewat Email · `hr.payslip` `action_send_slip`](../../addons/clickerp_payroll_policy/views/payslip_views.xml) | Tinggi | Mengirim slip gaji ini ke email karyawannya. | Emailnya masuk antrean kirim. Bila alamat email atau sandi berkasnya belum lengkap, slip tidak dikirim dan namanya disebutkan. Tidak bisa ditarik setelah email terkirim. | dialog konfirmasi: “Ya, Kirim Slip Gaji” |
| [Kirim Slip lewat Email · `hr.payslip.run` `action_send_slips`](../../addons/clickerp_payroll_policy/views/payslip_views.xml) | Tinggi | Mengirim slip gaji di pay run ini ke email masing-masing karyawan. | Yang sudah terkirim atau masih dalam antrean tidak dikirim lagi. Yang datanya belum lengkap disebutkan dan tidak dikirim. Tidak bisa ditarik setelah email terkirim. | dialog konfirmasi: “Ya, Kirim Slip Gaji” |

### clickerp_performance

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Kunci Sekarang · `clickerp.kpi.period.lock` `action_lock`](../../addons/clickerp_performance/views/kpi_views.xml) | Tinggi | Menghitung terakhir kali, lalu mengunci hasil periode ini. | Periode tidak dihitung ulang lagi. Tidak bisa dibuka lagi. Perbaikan lewat “Ajukan Koreksi” pada hasilnya. | jendela isian |
| [Setujui dan Berlakukan · `clickerp.kpi.profile.version` `action_approve`](../../addons/clickerp_performance/views/kpi_views.xml) | Tinggi | Menyetujui bobot dan batas ini dan memberlakukannya mulai hari ini. | Versi lama dipensiunkan. Periode berjalan tetap memakai versi awal periodenya. Tidak bisa dibatalkan. Buat versi baru untuk mengoreksinya. | dialog konfirmasi: “Ya, Berlakukan Profil” |
| [Setujui · `clickerp.kpi.target` `action_approve`](../../addons/clickerp_performance/views/kpi_views.xml) | Tinggi | Menyetujui target ini dan memberlakukannya. | Target lama untuk sasaran yang sama digantikan, tanpa berlaku mundur. Tidak bisa dibatalkan. Usulkan target baru untuk mengoreksinya. | dialog konfirmasi: “Ya, Berlakukan Target” |
| [Aktifkan · `clickerp.sla.policy.version` `action_activate`](../../addons/clickerp_performance/views/policy_views.xml) | Tinggi | Memberlakukan versi ini sekarang dan memensiunkan versi yang berlaku. | Pekerjaan baru memakai aturan ini; yang sudah berjalan tetap memakai versi lama. Tidak bisa dibatalkan. Buat versi baru untuk mengoreksinya. | dialog konfirmasi: “Ya, Aktifkan Versi Ini” |
| [Setujui / Setujui dengan Perubahan · `clickerp.work.adjustment` `action_approve`](../../addons/clickerp_performance/views/sla_views.xml) | Tinggi | Menyetujui koreksi ini dan menerapkannya pada angka kinerja. | Angka mentahnya tetap tersimpan. Pihak terkait diberi tahu keputusannya. Keputusannya tidak dapat dibatalkan. | dialog konfirmasi: “Ya, Setujui Koreksi” |

### clickerp_petty_cash

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui Selisih · `clickerp.petty.count` `action_approve`](../../addons/clickerp_petty_cash/views/petty_views.xml) | Tinggi | Menyetujui selisih kas dan membukukannya sebagai kerugian atau pendapatan selisih. | Tidak ada tombol pembatalnya di layar Kas Kecil; koreksi lewat transaksi jurnal kasnya. | dialog konfirmasi: “Ya, Bukukan Selisih” |
| [Simpan Hitungan · `clickerp.petty.count` `action_submit`](../../addons/clickerp_petty_cash/views/petty_views.xml) | Tinggi | Menyimpan hasil hitung laci dan membandingkannya dengan pembukuan. | Selisih dalam batas langsung dibukukan. Selisih di atas batas menunggu persetujuan Manajer Keuangan. Yang masih menunggu bisa dibatalkan lewat “Hitung Ulang”; selisih yang sudah dibukukan tidak. | jendela isian |
| [Simpan · `clickerp.petty.expense` `action_save`](../../addons/clickerp_petty_cash/views/petty_views.xml) | Tinggi | Membukukan pengeluaran kas kecil dan mengurangi saldo laci. | Transaksinya langsung dibukukan. Tidak ada tombol pembatalnya di layar Kas Kecil; koreksi lewat transaksi jurnal kasnya. | jendela isian |
| [Simpan & Catat Lagi · `clickerp.petty.expense` `action_save_new`](../../addons/clickerp_petty_cash/views/petty_views.xml) | Tinggi | Membukukan pengeluaran ini, lalu membuka isian kosong untuk yang berikutnya. | Transaksinya langsung dibukukan. Tidak ada tombol pembatalnya di layar Kas Kecil; koreksi lewat transaksi jurnal kasnya. | jendela isian |
| [Simpan · `clickerp.petty.refill` `action_save`](../../addons/clickerp_petty_cash/views/petty_views.xml) | Tinggi | Membukukan uang yang dimasukkan ke laci. | Lawannya akun transfer internal, yang tertutup saat penarikannya muncul di mutasi bank. Tidak ada tombol pembatalnya di layar Kas Kecil; koreksi lewat transaksi jurnal kasnya. | jendela isian |

### clickerp_pi_core

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Aktifkan · `pi.offer.version` `action_activate`](../../addons/clickerp_pi_core/views/offer_views.xml) | Tinggi | Menjadikan versi ini harga yang berlaku untuk penawaran ke pelanggan. | Versi yang lebih lama digantikan. Konten, aset, dan katalog yang memuat harga lama, bila ada, ditandai atau dipensiunkan. Klik “Tarik” bila keliru. Versi lama tidak hidup lagi; buat revisi baru. | dialog konfirmasi: “Ya, Aktifkan Harga” |
| [Tarik · `pi.offer.version` `action_withdraw`](../../addons/clickerp_pi_core/views/offer_views.xml) | Tinggi | Menarik versi ini sehingga produk tidak lagi dapat ditawarkan memakainya. | Konten website yang memuatnya, bila ada, ditandai perlu ditarik. Aset dan katalog yang memuat harganya, bila ada, dipensiunkan. Tidak bisa dibatalkan. Klik “Buat Revisi” untuk menyusun versi baru. | dialog konfirmasi: “Ya, Tarik Versi” |
| [Cabut · `pi.validity` `action_revoke`](../../addons/clickerp_pi_core/views/validity_views.xml) | Tinggi | Mencabut masa berlaku sekarang juga, sebelum tanggal akhirnya. | Data ini langsung dianggap tidak berlaku. Kelayakan produk terkait dihitung ulang dan tugas revalidasi dibuat. Tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Cabut Masa Berlaku” |
| [Nyatakan Gagal · `pi.verification` `action_fail`](../../addons/clickerp_pi_core/views/product_views.xml) | Tinggi | Menyatakan hasil verifikasi ini gagal atas nama Anda. | Verifikasi teknis gagal: produk tidak dapat disetujui dan kandidat discovery-nya ditolak. Verifikasi pemasok gagal: pemasok yang sedang ditinjau menjadi Ditolak. Hasil tidak bisa diubah atau dihapus. Bila keliru, buat verifikasi baru. | dialog konfirmasi: “Ya, Nyatakan Gagal” |
| [Nyatakan Lulus · `pi.verification` `action_pass`](../../addons/clickerp_pi_core/views/product_views.xml) | Tinggi | Menyatakan hasil verifikasi ini lulus atas nama Anda. | Hasil tidak bisa diubah atau dihapus. Bila keliru, buat verifikasi baru. | dialog konfirmasi: “Ya, Nyatakan Lulus” |
| [Lulus Bersyarat · `pi.verification` `action_pass_conditional`](../../addons/clickerp_pi_core/views/product_views.xml) | Tinggi | Menyatakan hasil verifikasi ini lulus dengan syarat, atas nama Anda. | Hasil tidak bisa diubah atau dihapus. Bila keliru, buat verifikasi baru. | dialog konfirmasi: “Ya, Lulus Bersyarat” |
| [`product.product` `action_pi_approve`](../../addons/clickerp_pi_core/action_info.py) | Tinggi | Menyetujui produk sehingga boleh dijual dan dibeli. | Status menjadi “Disetujui”; pilihan dapat dijual dan dapat dibeli dinyalakan. Ditolak bila verifikasi teknisnya belum lulus atau sudah kedaluwarsa. Tidak bisa dikembalikan ke tinjauan. Bila keliru, klik “Hentikan Produk”. | dialog konfirmasi: “Ya, Setujui Produk” |
| [`product.product` `action_pi_archive`](../../addons/clickerp_pi_core/action_info.py) | Kritis | Mengarsipkan produk untuk seterusnya: tidak dijual, tidak dibeli, dan disembunyikan. | Pilihan dapat dijual dan dapat dibeli dimatikan. Konten website yang memakai produk ini, bila ada, ditandai perlu ditinjau. Tidak bisa dibatalkan: status “Diarsipkan” tidak bisa dibuka lagi dengan tombol mana pun. | dialog konfirmasi: “Ya, Arsipkan Produk” |
| [`product.product` `action_pi_discontinue`](../../addons/clickerp_pi_core/action_info.py) | Tinggi | Menghentikan produk: tidak dapat ditawarkan atau dibeli lagi. | Pilihan dapat dijual dan dapat dibeli dimatikan. Konten website yang memakai produk ini, bila ada, ditandai perlu ditinjau. Klik “Aktifkan Produk” untuk menjual dan membelinya lagi. | dialog konfirmasi: “Ya, Hentikan Produk” |
| [Setujui Produk · `product.template` `action_pi_approve`](../../addons/clickerp_pi_core/views/product_views.xml) | Tinggi | Menyetujui produk sehingga boleh dijual dan dibeli. | Status menjadi “Disetujui”; pilihan dapat dijual dan dapat dibeli dinyalakan. Ditolak bila verifikasi teknisnya belum lulus atau sudah kedaluwarsa. Tidak bisa dikembalikan ke tinjauan. Bila keliru, klik “Hentikan Produk”. | dialog konfirmasi: “Ya, Setujui Produk” |
| [Arsipkan Siklus · `product.template` `action_pi_archive`](../../addons/clickerp_pi_core/views/product_views.xml) | Kritis | Mengarsipkan produk untuk seterusnya: tidak dijual, tidak dibeli, dan disembunyikan. | Pilihan dapat dijual dan dapat dibeli dimatikan. Konten website yang memakai produk ini, bila ada, ditandai perlu ditinjau. Tidak bisa dibatalkan: status “Diarsipkan” tidak bisa dibuka lagi dengan tombol mana pun. | dialog konfirmasi: “Ya, Arsipkan Produk” |
| [Hentikan Produk · `product.template` `action_pi_discontinue`](../../addons/clickerp_pi_core/views/product_views.xml) | Tinggi | Menghentikan produk: tidak dapat ditawarkan atau dibeli lagi. | Pilihan dapat dijual dan dapat dibeli dimatikan. Konten website yang memakai produk ini, bila ada, ditandai perlu ditinjau. Klik “Aktifkan Produk” untuk menjual dan membelinya lagi. | dialog konfirmasi: “Ya, Hentikan Produk” |

### clickerp_pi_creative

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Rilis · `pi.catalog` `action_release`](../../addons/clickerp_pi_creative/views/catalog_views.xml) | Tinggi | Merilis katalog untuk dipakai dan mengunci isinya. | Bila versi penawaran yang disematkan berakhir atau diganti, katalog dipensiunkan otomatis. Isinya tidak bisa diubah. Klik “Pensiunkan”, lalu “Buka Kembali sebagai Draf”. | dialog konfirmasi: “Ya, Rilis Katalog” |
| [Serahkan Hasil · `pi.creative.request` `action_deliver`](../../addons/clickerp_pi_creative/views/request_views.xml) | Tinggi | Menyerahkan hasil yang sudah disetujui sebagai selesai. | Untuk materi berharga, versi penawarannya diperiksa lagi; bila tidak aktif, penyerahan ditolak. Tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Serahkan Hasil” |

### clickerp_pi_inquiry

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [`crm.lead.lost` `action_lost_reason_apply`](../../addons/clickerp_pi_inquiry/action_info.py) | Tinggi | Menutup dokumen yang dicentang beserta alasannya. | Penawarannya dibatalkan, inquiry-nya ditandai gagal atau batal, dan peluangnya ditutup. Inquiry dibuka lagi dengan “Buka Kembali”; peluang dan penawarannya dipulihkan di halaman masing-masing. | jendela isian |

### clickerp_pi_measure

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Gabungkan · `pi.brand.merge` `action_merge`](../../addons/clickerp_pi_measure/wizard/wizard_views.xml) | Kritis | Menggabungkan merek ke satu merek yang dipertahankan. | Produknya pindah ke merek yang dipertahankan. Nama merek lama menjadi Nama Lain dan mereknya diarsipkan. Tidak bisa dibatalkan dengan satu tombol. | dialog konfirmasi: “Ya, Gabungkan Merek” |

### clickerp_pi_pricing

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui / Setujui dengan Perubahan · `pi.price.override` `action_approve`](../../addons/clickerp_pi_pricing/views/override_views.xml) | Tinggi | Menyetujui harga khusus yang diajukan untuk baris inquiry ini. | Harga di baris inquiry dihitung ulang dengan keputusan ini. Keputusan Anda dicatat dan pemohon diberi tahu. Tidak bisa dibatalkan. Bila keliru, ubah harga di baris inquiry lalu ajukan ulang. | dialog konfirmasi: “Ya, Setujui Harga Khusus” |

### clickerp_pi_sourcing

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Batalkan · `pi.discovery.request` `action_cancel`](../../addons/clickerp_pi_sourcing/views/discovery_views.xml) | Tinggi | Membatalkan pencarian produk ini. | Tugas terkait ditutup sebagai batal. Penanggung jawab inquiry yang menunggu, bila ada, dikabari. Tidak bisa dibuka lagi. Buat permintaan discovery baru bila perlu. | dialog konfirmasi: “Ya, Batalkan Pencarian” |
| [Tidak Bisa Dipenuhi · `pi.discovery.request` `action_cannot_fulfill`](../../addons/clickerp_pi_sourcing/views/discovery_views.xml) | Tinggi | Menutup pencarian karena kebutuhannya tidak bisa dipenuhi. | Tugas terkait ditutup. Inquiry yang menunggu, bila ada, ditandai tidak bisa dipenuhi. Tidak bisa dibuka lagi. Buat permintaan discovery baru bila perlu. | dialog konfirmasi: “Ya, Tandai Tidak Terpenuhi” |
| [Selesaikan · `pi.discovery.request` `action_resolve`](../../addons/clickerp_pi_sourcing/views/discovery_views.xml) | Tinggi | Menutup pencarian dengan kandidat terpilih sebagai hasilnya. | Tugas terkait ditutup sebagai selesai. Inquiry yang menunggu, bila ada, dicocokkan ulang dan penanggung jawabnya dikabari. Tidak bisa dibuka lagi. Buat permintaan discovery baru bila perlu. | dialog konfirmasi: “Ya, Selesaikan Pencarian” |
| [Tarik · `pi.supplier.quotation` `action_withdraw`](../../addons/clickerp_pi_sourcing/views/quotation_views.xml) | Tinggi | Menarik kutipan pemasok karena harganya tidak berlaku lagi. | Harga beli dari kutipan ini ditutup. Versi penawaran yang memakainya diminta diperiksa ulang. Tidak bisa dibatalkan. Catat harga baru dengan “Duplikat & Ubah”. | dialog konfirmasi: “Ya, Tarik Kutipan” |

### clickerp_planning

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Terbitkan & Kirim · `clickerp.planning.send.wizard` `action_publish_send`](../../addons/clickerp_planning/wizard/wizard_views.xml) | Tinggi | Menerbitkan shift pada rentang tanggal ini dan mengirim jadwalnya lewat email. | Bila dipilih, shift yang bentrok dengan cuti menjadi shift terbuka. Email tidak bisa ditarik setelah terkirim. | jendela isian |
| [Kabarkan Perubahan · `clickerp.planning.slot` `action_send_changes`](../../addons/clickerp_planning/views/planning_views.xml) | Tinggi | Mengirim email perubahan jadwal kepada karyawan yang terdampak. | Yang email kerjanya kosong tidak dikirimi dan tetap ditandai belum dikabarkan. Tidak bisa ditarik setelah terkirim. | dialog konfirmasi: “Ya, Kabarkan Perubahan” |

### clickerp_plm

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Terapkan Perubahan · `clickerp.eco` `action_apply`](../../addons/clickerp_plm/views/impact_views.xml) | Tinggi | Memberlakukan resep baru menggantikan resep lama. | Bila tanggal berlakunya masih nanti, diterapkan otomatis pada tanggal itu. Saat diterapkan, resep lama diarsipkan dan keputusan untuk order berjalan dilaksanakan. Tidak bisa dibatalkan. Untuk mengoreksinya, buat perubahan resep baru. | dialog konfirmasi: “Ya, Terapkan Perubahan”, bila perlu |
| [Batalkan · `clickerp.eco` `action_cancel`](../../addons/clickerp_plm/views/plm_views.xml) | Tinggi | Membatalkan perubahan teknik ini. | Revisi resep yang belum berlaku dan belum dipakai order produksi dihapus. Daftar order terdampaknya dikosongkan. “Kembalikan ke Draf” membuka ECO lagi, tetapi revisi resep yang terhapus harus dibuat ulang. | dialog konfirmasi: “Ya, Batalkan ECO”, bila perlu |

### clickerp_product_dedupe

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Gabungkan · `clickerp.merge.wizard` `action_merge`](../../addons/clickerp_product_dedupe/views/wizard_views.xml) | Kritis | Menggabungkan dua data menjadi satu; yang tidak dipertahankan diarsipkan. | Isi data yang diarsipkan dipindahkan ke yang dipertahankan. Untuk produk, draf, harga pemasok, dokumen, dan sisa stoknya ikut pindah. Tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Gabungkan Data” |

### clickerp_purchase_match

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Terima Semuanya · `clickerp.over.receipt` `action_take_all`](../../addons/clickerp_purchase_match/views/over_receipt_views.xml) | Tinggi | Menerima seluruh barang yang datang, termasuk kelebihannya, lalu melanjutkan validasi. | Alasannya dicatat untuk dibaca bagian Pembelian. Penerimaan yang sudah divalidasi dikoreksi lewat retur. | jendela isian |
| [Terima Sesuai Pesanan · `clickerp.over.receipt` `action_take_ordered`](../../addons/clickerp_purchase_match/views/over_receipt_views.xml) | Tinggi | Menerima barang sebanyak yang dipesan saja, lalu melanjutkan validasi. | Kelebihannya tidak masuk stok dan tidak ditagihkan. Kelebihannya dicatat di order pembeliannya. Penerimaan yang sudah divalidasi dikoreksi lewat retur. | jendela isian |

### clickerp_quality

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Masukkan ke Karantina · `clickerp.quality.fail.wizard` `action_quarantine`](../../addons/clickerp_quality/views/quarantine_views.xml) | Tinggi | Menahan jumlah yang gagal di karantina, lalu melanjutkan validasinya. | Jumlah yang gagal masuk lokasi karantina, sisanya mengikuti tujuan semula. Catatannya ditulis di dokumen dan peringatan mutunya. Setelah divalidasi, barang karantina hanya bisa dilepas, diretur, atau dibuang. | jendela isian |
| [Lepas dari Karantina / Lepas Walau Gagal · `clickerp.quality.fail.wizard` `action_release`](../../addons/clickerp_quality/views/quarantine_views.xml) | Tinggi | Melepas barang yang gagal pemeriksaan ke stok, atas keputusan Manajer Mutu. | Dari jendela validasi, validasi dokumennya dilanjutkan. Dari karantina, barangnya langsung dipindahkan ke stok gudang. Alasannya dicatat di riwayat. Tidak bisa dibatalkan dari sini. | jendela isian |

### clickerp_quotation

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui · `clickerp.quotation.discount` `action_approve`](../../addons/clickerp_quotation/views/discount_views.xml) | Tinggi | Menyetujui diskon yang diajukan dengan angka yang tertulis di kolom disetujui. | Harganya masuk ke penawaran bila jumlahnya memenuhi syarat. Penawaran yang sudah terkirim kembali ke draf sebagai revisi baru. Pesanan yang sudah dikonfirmasi langsung memakai harga baru. Persetujuan tidak bisa ditarik. Bila keliru, ubah lagi harganya di penawaran atau pesanan. | dialog konfirmasi: “Ya, Setujui Diskon” |

### clickerp_rental

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Batalkan Sewa · `clickerp.rental` `action_cancel_rental`](../../addons/clickerp_rental/views/rental_views.xml) | Tinggi | Membatalkan sewa satu alat; tanggalnya kosong lagi. | Baris sewanya di pesanan menjadi nol. Pesanan lainnya tetap jalan. Tidak bisa dibatalkan. Tambahkan sewa baru bila jadi disewa. | dialog konfirmasi: “Ya, Batalkan Sewa” |
| [Catat · `clickerp.rental.deposit` `action_confirm`](../../addons/clickerp_rental/wizard/wizard_views.xml) | Tinggi | Mencatat deposit diterima dan langsung memposting penerimaannya. | Uangnya masuk ke akun titipan. Tidak ada tombol batal di sewa ini; koreksi lewat dokumen pembayarannya. | dialog konfirmasi: “Ya, Catat Deposit” |

### clickerp_return_claim

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Terima Pengganti · `stock.picking` `action_exchange`](../../addons/clickerp_return_claim/views/picking_views.xml) | Tinggi | Membuat transfer pengganti untuk barang yang diretur, langsung siap dikerjakan. | Stok yang tersedia langsung ditahan untuk penggantinya. Stok baru berkurang setelah transfer penggantinya divalidasi. Klik “Batal” di transfer penggantinya selama belum divalidasi. | dialog konfirmasi: “Ya, Buat Pengganti” |

### clickerp_roles

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [`account.account` `account.action_unmerge_accounts`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Memisahkan akun gabungan kembali menjadi satu akun per perusahaan. | Gabungkan lagi akunnya. | jendela isian |
| [`account.accrued.orders.wizard` `create_entries`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Merekam jurnal biaya atau pendapatan yang belum ditagih, beserta jurnal baliknya. | Jurnal pertamanya langsung direkam. Jurnal baliknya direkam otomatis pada tanggal balik yang dipilih. Klik “Reset ke Draft” pada kedua jurnalnya, lalu batalkan. | jendela isian |
| [`account.automatic.entry.wizard` `do_action`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Memindahkan nilai baris jurnal yang dipilih ke periode atau akun lain. | Jurnal pemindahannya langsung direkam. Pemindahan senilai batas persetujuan ditolak dan harus dibuat sebagai entri jurnal. Klik “Reset ke Draft” di jurnal yang dibuatnya, lalu batalkan. | jendela isian |
| [`account.fiscal.position` `action_create_foreign_taxes`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Membuat pajak dan akun untuk negara di posisi fiskal ini. | Modul pajak negara itu dipasang bila belum ada. Tidak ada tombol pembatal. Pajak yang belum dipakai bisa diarsipkan. | dialog konfirmasi: “Ya, Buat Pajak Negara Itu” |
| [`account.journal` `action_post_all_entries`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Merekam semua dokumen draf di jurnal ini sekaligus. | Yang perlu diperiksa dulu, misalnya bertanggal nanti, ditanyakan dalam jendela tersendiri. Lainnya langsung direkam. Klik “Reset ke Draft” di tiap dokumen selama tanggalnya belum dikunci. | dialog konfirmasi: “Ya, Rekam Semua Draf” |
| [`account.merge.wizard` `action_merge`](../../addons/clickerp_roles/action_info/pembukuan.py) | Kritis | Menggabungkan akun yang dicentang. Semua jurnalnya dipindahkan ke akun pertama. | Akun lainnya dihapus setelah isinya dipindahkan. Tidak bisa dibatalkan. | jendela isian |
| [`account.move` `account.action_validate_account_moves`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Merekam semua entri draf terpilih ke pembukuan. | Yang perlu dikonfirmasi ditampilkan dulu di jendela terpisah. “Reset ke Draft” selama tanggalnya belum dikunci. | dialog konfirmasi: “Ya, Rekam Entri” |
| [`account.move` `action_delete_duplicates`](../../addons/clickerp_roles/action_info/pembukuan.py) | Kritis | Menghapus dokumen lain yang tampak sama dengan dokumen ini. | Dokumen yang sedang dibuka tidak dihapus. Lampiran di dokumen kembarannya ikut terhapus. Tidak bisa dikembalikan dari aplikasi. | dialog konfirmasi: “Ya, Hapus Dokumen Kembar” |
| [`account.move` `action_post`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Merekam dokumen ini ke pembukuan sebagai jurnal resmi. | Barisnya masuk ke laporan keuangan. Dokumennya tidak terkirim sendiri ke pelanggan atau pemasok. Bila nilainya perlu persetujuan, ditolak sampai disetujui. Klik “Reset ke Draft” selama tanggalnya belum dikunci. Bila sudah diterima pelanggan, buat “Nota Kredit”. | dialog konfirmasi: “Ya, Rekam ke Pembukuan” |
| [`account.move` `action_reload_imported_data`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Mengisi ulang dokumen dari berkas aslinya. | Baris, tanggal, mitra, dan nomor yang sekarang dikosongkan dulu, termasuk yang Anda ubah sendiri. Tidak bisa dibatalkan. Isian yang hilang harus diketik lagi. | dialog konfirmasi: “Ya, Isi Ulang dari Berkas” |
| [`account.move` `button_cancel`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Membatalkan dokumen ini. Nomor dan isinya tetap tersimpan, tetapi tidak dihitung. | Bila ini jurnal sebuah pembayaran, pembayarannya ikut dibatalkan. Pasangannya dengan pembayaran atau dokumen lain dilepas. Klik “Reset ke Draft”. Tagihan barang titipan harus dibuat baru. | dialog konfirmasi: “Ya, Batalkan Dokumen”, bila perlu |
| [`account.move` `button_hash`](../../addons/clickerp_roles/action_info/pembukuan.py) | Kritis | Mengunci dokumen untuk seterusnya, sehingga isinya tidak bisa diubah lagi. | Dokumen sebelumnya dalam urutan nomor yang sama ikut dikunci. Penguncian ini ditulis di riwayatnya. Tidak bisa dibatalkan. Kesalahan hanya bisa dikoreksi lewat nota kredit atau jurnal balik. | dialog konfirmasi: “Ya, Kunci Dokumen” |
| [`account.move` `payment_action_capture`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Menarik uang pelanggan yang baru ditahan oleh penyedia pembayaran. | Permintaannya langsung dikirim ke penyedia pembayaran. Tidak bisa dibatalkan dari sini. Uangnya hanya bisa dikembalikan lewat “Pengembalian Dana” di pembayarannya. | dialog konfirmasi: “Ya, Tarik Pembayaran” |
| [`account.move` `payment_action_void`](../../addons/clickerp_roles/action_info/manufaktur.py) | Kritis | Melepas uang pelanggan yang baru ditahan, tanpa menariknya. | Permintaannya langsung dikirim ke penyedia pembayaran. Tidak bisa dibatalkan. Pelanggan harus membayar ulang. | dialog konfirmasi: “Ya, Batalkan Penahanan Dana” |
| [`account.move.line` `account.action_account_unreconcile`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Melepas pencocokan item terpilih beserta semua pasangannya. | Cocokkan lagi item-itemnya. | dialog konfirmasi: “Ya, Batalkan Rekonsiliasi” |
| [`account.move.line` `clickerp_bank_reconcile.action_clickerp_reconcile_lines`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mencocokkan item jurnal terpilih satu sama lain. | Bila jumlahnya tidak sama, selisihnya tetap terbuka. Ditolak bila pembayaran tagihannya sedang ditahan. Pilih “Batalkan Rekonsiliasi” di menu Tindakan. | dialog konfirmasi: “Ya, Rekonsiliasi” |
| [`account.move.reversal` `modify_moves`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Menutup faktur ini dengan nota kredit, lalu membuat faktur draf baru untuk diperbaiki. | Nota kreditnya langsung direkam dan dipasangkan dengan faktur lama. Faktur baru belum masuk pembukuan sampai dikonfirmasi. Nota kreditnya bisa dikembalikan dengan “Reset ke Draft”, dan faktur barunya dihapus. | jendela isian |
| [`account.move.reversal` `refund_moves`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Membuat dokumen pembalik: nota kredit untuk faktur, atau jurnal balik untuk jurnal. | Nota kredit dibuat sebagai draf dan perlu dikonfirmasi. Jurnal balik langsung direkam, kecuali tanggalnya masih nanti. Nota kredit draf bisa dihapus. Jurnal balik dikembalikan dengan “Reset ke Draft”. | jendela isian |
| [`account.move.send.batch.wizard` `action_send_and_print`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Mengirim semua faktur yang dipilih ke pelanggannya masing-masing. | Pengirimannya dikerjakan di belakang layar, jadi bisa selesai beberapa saat lagi. Tidak bisa ditarik setelah terkirim. | jendela isian |
| [`account.move.send.wizard` `action_send_and_print`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Membuat PDF fakturnya, lalu mengirimnya lewat cara yang dicentang. | Pilihan cara kirimnya diingat untuk pelanggan ini. Bila tidak ada email yang dicentang, berkasnya hanya dibuat atau diunduh. Email yang sudah terkirim tidak bisa ditarik. Kirim lagi yang benar. | jendela isian |
| [`account.payment` `action_cancel`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Membatalkan catatan pembayaran ini. | Jurnal yang masih draf dihapus; jurnal yang sudah direkam dibatalkan. Uang yang sudah berpindah di bank tidak kembali sendiri. Klik “Reset ke Draft”, lalu konfirmasi lagi. | dialog konfirmasi: “Ya, Batalkan Pembayaran”, bila perlu |
| [`account.payment` `action_post`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Mencatat pembayaran ini sebagai sudah dibayar atau sudah diterima. | Uangnya tidak dipindahkan oleh aplikasi, kecuali pembayaran dengan kartu tersimpan yang langsung ditagih. Pembayaran yang perlu persetujuan ditolak sampai disetujui. Klik “Reset ke Draft” selama belum masuk berkas bank dan tanggalnya belum dikunci. | dialog konfirmasi: “Ya, Konfirmasi Pembayaran” |
| [`account.payment.register` `action_create_payments`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Mencatat pembayaran untuk faktur atau tagihan yang dipilih. | Dokumennya berkurang sisa tagihannya, atau menjadi lunas. Pembayaran yang perlu persetujuan disimpan sebagai draf dan dikirim ke penyetujunya. Uangnya sendiri tidak dipindahkan oleh aplikasi. Buka pembayarannya, klik “Reset ke Draft”, lalu “Batal”. | jendela isian |
| [`account.resequence.wizard` `resequence`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Memberi nomor baru pada semua dokumen yang dipilih. | Nomor lama diganti. Dokumen yang sudah diterima pelanggan atau pemasok tetap memakai nomor lamanya. Tidak ada tombol pembatal. Jalankan lagi dengan nomor awal yang lama. | jendela isian |
| [`account.secure.entries.wizard` `action_secure_entries`](../../addons/clickerp_roles/action_info/pembukuan.py) | Kritis | Mengunci semua jurnal sampai tanggal yang dipilih, untuk seterusnya. | Jurnal yang dikunci tidak bisa diubah atau dikembalikan ke draf. Tidak bisa dibatalkan. Kesalahan hanya bisa dikoreksi lewat jurnal balik. | jendela isian |
| [`applicant.get.refuse.reason` `action_refuse_reason_apply`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menolak lamaran dengan alasannya dan mengarsipkannya. | Bila “kirim email” dicentang, pelamar dikirimi email penolakan. Klik “Pulihkan” di lamarannya. Email yang terkirim tidak bisa ditarik. | jendela isian |
| [`applicant.refuse.single` `action_refuse_reason_apply`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menolak lamaran dengan alasannya dan mengarsipkannya. | Bila “kirim email” dicentang, pelamar dikirimi email penolakan. Klik “Pulihkan” di lamarannya. Email yang terkirim tidak bisa ditarik. | jendela isian |
| [`base.module.uninstall` `action_uninstall`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Mencopot modul ini beserta yang bergantung padanya, termasuk datanya. | Tidak bisa dikembalikan kecuali dari cadangan. | jendela isian |
| [`base.module.upgrade` `upgrade_module`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menjalankan pemasangan dan pembaruan modul yang sedang menunggu. | Tidak bisa dibatalkan. | jendela isian |
| [`base.partner.merge.automatic.wizard` `action_merge`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Menggabungkan kontak terpilih menjadi satu. | Data yang terkait dipindahkan ke kontak tujuan. Kontak yang digabung dihapus. Tidak bisa dipisahkan lagi. | jendela isian |
| [`base.partner.merge.automatic.wizard` `action_start_automatic_process`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Menggabungkan semua kelompok kontak kembar tanpa diperiksa satu per satu. | Data yang terkait dipindahkan ke kontak tujuan. Kontak yang digabung dihapus. Tidak bisa dipisahkan lagi. | dialog konfirmasi: “Ya, Gabungkan Otomatis” |
| [`base.partner.merge.automatic.wizard` `action_update_all_process`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Menggabungkan otomatis semua kontak dengan NPWP, email, dan nama sama. | Kontak yang digabung dihapus. Tidak bisa dipisahkan lagi. | dialog konfirmasi: “Ya, Gabungkan Semua” |
| [`calendar.event` `action_confirm`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengonfirmasi acara draf, menandai waktunya sibuk, dan mengabari pesertanya. | Undangan dikirim bila waktu acaranya belum lewat. Undangan yang sudah terkirim tidak bisa ditarik. Jadwalnya masih bisa diubah atau diarsipkan. | dialog konfirmasi: “Ya, Konfirmasi Acara” |
| [`calendar.event.archive.or.unlink.wizard` `action_send_mail_and_archive`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengirim email pembatalan, lalu mengarsipkan acaranya. | Acaranya bisa dikembalikan dari daftar yang diarsipkan. Email yang terkirim tidak bisa ditarik. | jendela isian |
| [`calendar.event.archive.or.unlink.wizard` `action_send_mail_and_unlink`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Mengirim email pembatalan, lalu menghapus acaranya. | Tidak bisa dikembalikan. | jendela isian |
| [`calendar.event.archive.or.unlink.wizard` `action_unlink`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Menghapus acara sesuai pilihan pengulangannya, tanpa mengirim pemberitahuan. | Tidak bisa dikembalikan. | jendela isian |
| [`calendar.event.multi.archive.or.unlink.wizard` `action_send_mails_and_archive`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengirim email pembatalan, lalu mengarsipkan acara terpilih. | Acaranya bisa dikembalikan dari daftar yang diarsipkan. Email yang terkirim tidak bisa ditarik. | jendela isian |
| [`calendar.event.multi.archive.or.unlink.wizard` `action_send_mails_and_unlink`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Mengirim email pembatalan, lalu menghapus acara terpilih. | Tidak bisa dikembalikan. | jendela isian |
| [`calendar.event.multi.archive.or.unlink.wizard` `action_unlink`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Menghapus semua acara terpilih, tanpa mengirim pemberitahuan. | Tidak bisa dikembalikan. | jendela isian |
| [`crm.lead2opportunity.partner.mass` `action_apply`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menjadikan lead terpilih peluang, dan bila dipilih, menggabungkan duplikatnya. | Penggabungan tidak bisa dibatalkan. | jendela isian |
| [`crm.team` `action_assign_leads`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Membagikan lead ke anggota tim sesuai kapasitasnya. | Lead duplikat yang ditemukan digabungkan. Hasil pembagiannya dicatat di riwayat tim. Penanggung jawab bisa diganti lagi per lead; penggabungan duplikat tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Tugaskan Lead” |
| [`hr.appraisal` `clickerp_appraisals.server_action_reset`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengembalikan penilaian ke draf dan mengosongkan isinya. | Catatan dan umpan balik yang sudah diketik diganti teks awal templat. Indikator dan penyesuaian nilai, bila ada, dihapus. Tidak bisa dibatalkan. Isinya harus diketik ulang. | dialog konfirmasi: “Ya, Reset Penilaian” |
| [`hr.employee` `action_cancel_departure`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Membatalkan proses keluar: karyawannya aktif lagi dan akhir kontraknya dikembalikan. | Catatan proses keluarnya dihapus. Versi data karyawan yang terhapus saat proses keluar tidak dikembalikan. Buat lagi lewat “Akhir Kerja Sama” di menu Tindakan. | dialog konfirmasi: “Ya, Batalkan Proses Keluar” |
| [`hr.employee` `action_toggle_primary_bank_account_trust`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menandai rekening utama karyawan tepercaya atau tidak untuk pembayaran keluar. | Klik tombol yang sama sekali lagi. | dialog konfirmasi: “Ya, Ubah Status Rekening”, bila perlu |
| [`hr.expense.approve.duplicate` `action_approve`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menyetujui pengeluaran walau tampak ganda dan membuat draf pembukuannya. | Klik “Reset” di pengeluarannya selama dokumen pembukuannya masih draf. | jendela isian |
| [`hr.expense.approve.duplicate` `action_refuse`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menolak pengeluaran yang diajukan karena ganda. | Alasannya dicatat di riwayat pengeluarannya. Klik “Reset” di pengeluarannya. | jendela isian |
| [`hr.expense.refuse.wizard` `action_refuse`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menolak pengeluaran dengan alasan yang Anda tulis. | Alasannya dicatat di riwayat pengeluaran. Draf dokumen pembukuannya dihapus atau dibalik. Klik “Reset” di pengeluarannya. | jendela isian |
| [`hr.leave.allocation.generate.multi.wizard` `action_generate_allocations`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Membuat jatah cuti untuk banyak karyawan sekaligus. | Yang berhak Anda setujui langsung disetujui. Tolak jatah yang dibuat. | jendela isian |
| [`hr.leave.generate.multi.wizard` `action_generate_time_off`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Membuat cuti untuk banyak karyawan sekaligus. | Cuti sehari yang bentrok ditolak; yang lebih panjang dipecah. Tolak cuti yang dibuat; cuti lama yang tertolak atau terpecah diperbaiki satu per satu. | jendela isian |
| [`hr.payslip` `clickerp_payroll.server_action_payslip_validate`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengesahkan slip gaji supaya siap dibayar dan tidak bisa diubah langsung. | Slip mendapat nomor. Bila aturan gajinya punya akun, draf jurnal gaji dibuat. Bila Kebijakan Penggajian diatur begitu, slipnya masuk antrean email karyawan. Klik “Setel ke Draf”, selama slip belum dibayar atau dikunci dan jurnalnya belum diposting. | dialog konfirmasi: “Ya, Validasi Slip Gaji” |
| [`hr.payslip.run` `clickerp_roles.action_server_payslip_run_batch`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Membuat dan merekam pembayaran gaji bersih, lalu mengumpulkannya dalam satu batch. | Uangnya belum dikirim ke bank oleh aplikasi. Batalkan pembayaran dan batchnya lewat Akuntansi. | dialog konfirmasi: “Ya, Buat Pembayaran Gaji” |
| [`ir.actions.server` `run`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menjalankan tindakan server ini sekarang. | Tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Jalankan Tindakan” |
| [`ir.cron` `method_direct_trigger`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menjalankan tugas otomatis ini sekarang, seperti bila jadwalnya tiba. | Apa pun yang biasa dilakukannya, termasuk mengirim pesan, langsung terjadi. Tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Jalankan Sekarang” |
| [`ir.demo` `install_demo`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Mengisi basis data ini dengan data contoh. | Tidak bisa dibatalkan. | jendela isian |
| [`ir.module.module` `button_immediate_install`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Memasang modul ini beserta modul yang dibutuhkannya, untuk semua pengguna. | Bisa dicopot lewat “Uninstal”, tetapi data modulnya ikut terhapus. | dialog konfirmasi: “Ya, Pasang Modul” |
| [`ir.module.module` `button_immediate_upgrade`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Memperbarui modul ini sekarang untuk semua pengguna. | Tidak bisa dibatalkan. Pastikan cadangan data tersedia. | dialog konfirmasi: “Ya, Perbarui Modul” |
| [`mail.compose.message` `action_send_mail`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengirim pesan ini ke semua penerima yang tertulis. | Pesan yang sudah terkirim tidak bisa ditarik. | jendela isian |
| [`mail.template.reset` `reset_template`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengembalikan templat email terpilih ke isi aslinya. | Tidak bisa dibatalkan. Perubahan Anda harus diketik ulang. | jendela isian |
| [`mailing.mailing` `action_launch`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Memasukkan kiriman massal ini ke antrean supaya dikirim ke semua penerimanya. | Klik “Batal” selama masih di antrean. Yang sudah terkirim tidak bisa ditarik. | dialog konfirmasi: “Ya, Kirim Email Massal” |
| [`mailing.mailing` `action_put_in_queue`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Memasukkan kiriman massal ini ke antrean supaya dikirim ke semua penerimanya. | Klik “Batal” selama masih di antrean. Yang sudah terkirim tidak bisa ditarik. | dialog konfirmasi: “Ya, Kirim Sekarang” |
| [`mailing.mailing` `action_select_as_winner`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menjadikan satu versi uji sebagai pemenang dan mengirimnya ke penerima lainnya. | Tidak bisa ditarik setelah terkirim. | dialog konfirmasi: “Ya, Kirim Versi Ini” |
| [`mailing.mailing` `action_send_winner_mailing`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menjadikan satu versi uji sebagai pemenang dan mengirimnya ke penerima lainnya. | Tidak bisa ditarik setelah terkirim. | dialog konfirmasi: “Ya, Kirim Versi Pemenang” |
| [`mrp.account.wip.accounting` `confirm`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Merekam jurnal nilai barang yang masih dalam proses, beserta jurnal baliknya. | Jurnal pertamanya langsung direkam. Jurnal baliknya direkam pada tanggal balik yang dipilih. Klik “Reset ke Draft” pada kedua jurnalnya, lalu batalkan. | jendela isian |
| [`mrp.consumption.warning` `action_confirm`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Menyelesaikan produksi dengan komponen yang tercatat, walau berbeda dari resep. | Klik “Atur ke Sedang Berlangsung” (Manajer Manufaktur). | jendela isian |
| [`mrp.consumption.warning` `action_set_qty`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Mengganti jumlah komponen dengan jumlah menurut resep, lalu menyelesaikan produksi. | Klik “Atur ke Sedang Berlangsung” (Manajer Manufaktur). | jendela isian |
| [`mrp.production` `action_cancel`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Membatalkan produksi ini. Barangnya tidak jadi dibuat. | Komponen yang ditahan untuknya dilepas. Operasi kerja dan transfer komponennya yang belum selesai ikut dibatalkan. Komponen yang sudah telanjur dipakai tidak kembali sendiri ke stok. Klik “Reset ke Draft” (Manajer Manufaktur), lalu konfirmasi lagi. Catatan waktu kerjanya terhapus. | dialog konfirmasi: “Ya, Batalkan Produksi” |
| [`mrp.production` `action_reset_to_progress`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Membuka lagi produksi yang sudah selesai supaya bisa dikoreksi. | Barang jadinya keluar lagi dari stok, dan komponennya kembali. Jurnal persediaan dari produksi ini dihapus. Klik “Selesaikan Produksi” lagi setelah dikoreksi. | dialog konfirmasi: “Ya, Buka Lagi Produksi” |
| [`mrp.production` `button_mark_done`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Menyelesaikan produksi: barang jadinya masuk stok, komponennya keluar dari stok. | Operasi kerja yang belum selesai ikut diselesaikan. Bila jumlah atau komponennya berbeda dari rencana, Anda bisa ditanya dulu. Nomor lot atau seri yang belum diisi dibuatkan otomatis, kecuali diwajibkan diisi sendiri. Klik “Atur ke Sedang Berlangsung” (Manajer Manufaktur). Stok dan jurnalnya dikembalikan. | dialog konfirmasi: “Ya, Selesaikan Produksi” |
| [`mrp.production` `mrp.action_production_order_merge`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Menggabungkan produksi terpilih menjadi satu perintah baru. | Perintah produksi asalnya dibatalkan. Tidak bisa dipisahkan kembali seperti semula. | dialog konfirmasi: “Ya, Gabungkan Produksi” |
| [`mrp.production.backorder` `action_backorder`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Menyelesaikan jumlah yang sudah jadi, dan membuat produksi susulan untuk sisanya. | Klik “Atur ke Sedang Berlangsung” (Manajer Manufaktur), lalu batalkan produksi susulannya. | jendela isian |
| [`mrp.production.backorder` `action_close_mo`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Menyelesaikan jumlah yang sudah jadi. Sisanya tidak dilanjutkan. | Klik “Atur ke Sedang Berlangsung” (Manajer Manufaktur). | jendela isian |
| [`mrp.unbuild` `action_validate`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Membongkar barang jadi: barangnya keluar dari stok, komponennya masuk lagi. | Bila stok barang jadinya tidak cukup, Anda ditanya sekali lagi. Tidak bisa dibatalkan. Bila keliru, buat produksi baru. | dialog konfirmasi: “Ya, Bongkar Barang” |
| [`payment.refund.wizard` `action_refund`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Mengembalikan uang pelanggan lewat penyedia pembayarannya. | Permintaannya langsung dikirim ke penyedia pembayaran. Tidak bisa dibatalkan dari sini. | jendela isian |
| [`payment.transaction` `payment.action_confirm_payment_transaction`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menandai transaksi berhasil secara manual dan memprosesnya. | Tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Tandai Berhasil” |
| [`portal.share` `action_send_mail`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengirim email undangan berisi tautan ke dokumen ini. | Pembagiannya dicatat di riwayat dokumen. Tidak bisa ditarik setelah terkirim. | jendela isian |
| [`privacy.lookup.wizard.line` `privacy_lookup.ir_actions_server_unlink_all`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Menghapus data terpilih yang ditemukan untuk seterusnya. | Tidak bisa dikembalikan. | dialog konfirmasi: “Ya, Hapus Data Terpilih” |
| [`product.product` `mrp_account.action_compute_price_bom_product`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengganti harga pokok produk dengan hitungan dari resepnya. | Produk tanpa resep dilewati. Tidak ada tombol pembatal. Ketik lagi harga pokok lamanya. | dialog konfirmasi: “Ya, Ganti Harga Pokok” |
| [`product.template` `mrp_account.action_compute_price_bom_template`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengganti harga pokok produk dengan hitungan dari resepnya. | Produk tanpa resep dilewati. Tidak ada tombol pembatal. Ketik lagi harga pokok lamanya. | dialog konfirmasi: “Ya, Ganti Harga Pokok” |
| [`project.project.stage.delete.wizard` `action_archive`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengarsipkan tahap ini beserta semua proyek di dalamnya. | Kembalikan tahap dan proyeknya dari daftar yang diarsipkan. | jendela isian |
| [`project.project.stage.delete.wizard` `action_unlink`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Menghapus tahap ini untuk seterusnya. | Tidak bisa dikembalikan. | jendela isian |
| [`project.share.wizard` `action_share_record`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Membagikan proyek ke orang yang dipilih dan mengirim undangannya. | Cabut aksesnya di pengaturan berbagi proyek; email yang terkirim tidak bisa ditarik. | jendela isian |
| [`project.task.type.delete.wizard` `action_archive`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengarsipkan tahap ini beserta tugas di dalamnya. | Kembalikan tahap dan tugasnya dari daftar yang diarsipkan. | jendela isian |
| [`project.task.type.delete.wizard` `action_unlink`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Menghapus tahap ini untuk seterusnya. | Tidak bisa dikembalikan. | jendela isian |
| [`purchase.order` `button_approve`](../../addons/clickerp_roles/action_info/pembelian.py) | Tinggi | Menyetujui PO sehingga pembeliannya resmi berjalan. | Tanggal persetujuannya dicatat. Barangnya mulai ditunggu di gudang; layanan tidak. Bila PO diatur terkunci sesudah disetujui, isinya tidak bisa diubah lagi. Klik “Batal” selama tagihannya belum direkam. PO yang terkunci dibuka dulu dengan “Buka”. | dialog konfirmasi: “Ya, Setujui PO” |
| [`purchase.order` `button_cancel`](../../addons/clickerp_roles/action_info/pembelian.py) | Tinggi | Membatalkan permintaan harga atau PO ini. | Penerimaan yang belum selesai ikut dibatalkan. Barang yang sudah diterima tetap di stok. PO yang tagihannya sudah direkam tidak bisa dibatalkan. Pemasok tidak diberi tahu otomatis. Klik “Set ke Rancangan”, lalu konfirmasi lagi. PO dari barang titipan pemasok harus dibuat baru. | dialog konfirmasi: “Ya, Batalkan PO”, bila perlu |
| [`purchase.order` `button_confirm`](../../addons/clickerp_roles/action_info/pembelian.py) | Tinggi | Menjadikan permintaan harga ini PO resmi. | Bila nilainya perlu persetujuan manajer, PO menunggu disetujui dan penerimaannya belum dibuat. Tagihan pemasoknya belum dibuat. PO tidak terkirim sendiri ke pemasok; untuk itu ada tombol “Kirim PO”. Klik “Batal”, lalu “Set ke Rancangan”, selama tagihannya belum direkam. | dialog konfirmasi: “Ya, Konfirmasi PO” |
| [`purchase.order` `purchase.action_merger`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Menggabungkan permintaan harga yang sejenis ke yang paling lama. | Barisnya dipindahkan dan permintaan harga lainnya dibatalkan. Tidak bisa dipisahkan lagi. | dialog konfirmasi: “Ya, Gabungkan RFQ” |
| [`repair.consumption.warning` `action_confirm`](../../addons/clickerp_roles/action_info/perbaikan.py) | Tinggi | Menyelesaikan perbaikan dengan suku cadang yang tercatat, walau berbeda dari rencana. | Tidak bisa dibatalkan. Koreksi lewat hitung stok. | jendela isian |
| [`repair.consumption.warning` `action_set_qty`](../../addons/clickerp_roles/action_info/perbaikan.py) | Tinggi | Mengganti jumlah suku cadang dengan jumlah rencananya, lalu menyelesaikan perbaikan. | Tidak bisa dibatalkan. Koreksi lewat hitung stok. | jendela isian |
| [`repair.order` `action_repair_cancel`](../../addons/clickerp_roles/action_info/perbaikan.py) | Tinggi | Membatalkan perbaikan ini. Suku cadangnya tidak jadi dipakai. | Stok yang ditahan untuknya dilepas. Bila dibuat dari pesanan penjualan, jumlah jasa perbaikannya di sana menjadi nol. Bila penawarannya sudah disetujui, suku cadang di pesanan tetap; Penjualan mendapat tugas menyesuaikannya. Klik “Set ke Rancangan”. Jumlah jasa perbaikan di pesanannya perlu diisi lagi. | dialog konfirmasi: “Ya, Batalkan Perbaikan”, bila perlu |
| [`repair.order` `action_repair_end`](../../addons/clickerp_roles/action_info/perbaikan.py) | Tinggi | Menyelesaikan perbaikan dan mencatat suku cadang yang dipakai di stok. | Suku cadang yang jumlahnya nol dibatalkan. Bila jumlahnya berbeda dari rencana, Anda ditanya dulu. Fakturnya belum dibuat. Tidak bisa dibatalkan. Suku cadang yang keliru dikoreksi lewat hitung stok. | dialog konfirmasi: “Ya, Selesaikan Perbaikan” |
| [`res.config.settings` `action_crm_assign_leads`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Membagikan lead ke anggota semua tim yang ikut pembagian otomatis. | Lead duplikat yang ditemukan digabungkan. Penanggung jawab bisa diganti lagi per lead; penggabungan duplikat tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Tugaskan Lead” |
| [`res.config.settings` `action_eu_oss_tax_mapping`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Memasang aturan pajak penjualan antarnegara Uni Eropa untuk perusahaan ini. | Modulnya dipasang bila belum ada, lalu pajaknya dipetakan. Tidak ada tombol pembatal. Pajak yang belum dipakai bisa diarsipkan. | dialog konfirmasi: “Ya, Pasang Pajak Uni Eropa” |
| [`res.config.settings` `regenerate_kiosk_key`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Membuat alamat kios absensi yang baru. | Alamat kios yang lama tidak bisa dipakai lagi. Tidak bisa dibatalkan. Buka alamat barunya di perangkat kios. | dialog konfirmasi: “Ya, Buat Alamat Baru” |
| [`res.config.settings` `reload_template`](../../addons/clickerp_roles/action_info/pembukuan.py) | Kritis | Memuat ulang bagan akun bawaan ke perusahaan ini. | Akun, pajak, dan jurnal bawaan yang belum ada ditambahkan. Pajak bawaan yang pernah diubah bisa digantikan versi bawaannya. Tidak bisa dibatalkan. Perubahannya harus dikembalikan satu per satu. | dialog konfirmasi: “Ya, Muat Ulang Bagan Akun” |
| [`res.partner` `clickerp_account_followup.action_clickerp_followup_process`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menjalankan tingkat tindak lanjut bagi pelanggan yang menunggak. | Bila tingkatnya berkirim email, suratnya masuk antrean kirim. Catatan dan aktivitas penagihan bisa dibuat. Email yang terkirim tidak bisa ditarik. | dialog konfirmasi: “Ya, Proses Tindak Lanjut” |
| [`res.users` `action_reset_password`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengirim email berisi tautan untuk membuat atau mengganti kata sandi. | Tidak bisa ditarik setelah terkirim. | dialog konfirmasi: “Ya, Kirim Tautan Kata Sandi” |
| [`res.users` `auth_signup.action_send_password_reset_instructions`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengirim email tautan ganti kata sandi ke pengguna terpilih. | Tidak bisa ditarik setelah terkirim. | dialog konfirmasi: “Ya, Kirim Tautan Kata Sandi” |
| [`res.users` `auth_totp.action_disable_totp`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mematikan autentikasi dua faktor pengguna terpilih. | Akunnya hanya dilindungi kata sandi. Pengguna itu harus menyalakannya lagi dari profilnya. | dialog konfirmasi: “Ya, Matikan Dua Faktor” |
| [`res.users.apikeys` `remove`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Menghapus kunci API ini. | Sambungan yang memakainya berhenti bekerja. Tidak bisa dikembalikan. Buat kunci baru. | dialog konfirmasi: “Ya, Hapus Kunci API” |
| [`reset.view.arch.wizard` `reset_view_button`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengganti isi tampilan ini dengan versi pembanding yang dipilih. | Perubahan yang ditimpa bisa hilang. | jendela isian |
| [`sale.mass.cancel.orders` `action_mass_cancel`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Membatalkan semua pesanan yang tadi dipilih. | Pengiriman yang belum selesai dan faktur yang masih draf ikut dibatalkan. Bila ada satu saja yang terkunci, tidak ada yang dibatalkan. Buka pesanannya satu per satu, lalu klik “Tetapkan jadi Penawaran”. | jendela isian |
| [`sale.order` `action_cancel`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Membatalkan penawaran atau pesanan ini. | Pengiriman yang belum selesai ikut dibatalkan. Faktur yang masih draf ikut dibatalkan; yang sudah direkam tidak berubah. Barang yang sudah dikirim tidak kembali sendiri ke stok. Klik “Tetapkan jadi Penawaran”, lalu konfirmasi lagi. Pengirimannya dibuat ulang. | dialog konfirmasi: “Ya, Batalkan Pesanan” |
| [`sale.order` `action_confirm`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Mengubah penawaran menjadi pesanan jualan yang siap dikerjakan dan ditagih. | Tanggal pesanannya menjadi hari ini, saat tombol ini diklik. Barang yang perlu dikirim diteruskan ke gudang; layanan tidak. Fakturnya belum dibuat. Itu langkah tersendiri. Klik “Batal”, lalu “Tetapkan jadi Penawaran”, selama barangnya belum dikirim. | dialog konfirmasi: “Ya, Konfirmasi Pesanan” |
| [`sale.order` `payment_action_capture`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Menarik uang pelanggan yang baru ditahan oleh penyedia pembayaran. | Permintaannya langsung dikirim ke penyedia pembayaran. Tidak bisa dibatalkan dari sini. Uangnya hanya bisa dikembalikan lewat “Pengembalian Dana” di pembayarannya. | dialog konfirmasi: “Ya, Tarik Pembayaran” |
| [`sale.order` `payment_action_void`](../../addons/clickerp_roles/action_info/manufaktur.py) | Kritis | Melepas uang pelanggan yang baru ditahan, tanpa menariknya. | Permintaannya langsung dikirim ke penyedia pembayaran. Tidak bisa dibatalkan. Pelanggan harus membayar ulang. | dialog konfirmasi: “Ya, Batalkan Penahanan Dana” |
| [`sms.sms` `sms.ir_actions_server_sms_sms_resend`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengirim ulang SMS terpilih yang gagal. | Tidak bisa ditarik setelah terkirim. | dialog konfirmasi: “Ya, Kirim Ulang SMS” |
| [`stock.backorder.confirmation` `process`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Mencatat barang yang ada sekarang, dan membuat transfer susulan untuk sisanya. | Transfer yang tidak dicentang tidak dibuatkan susulan, sisanya dibatalkan. Tidak bisa dibatalkan. Barang yang tercatat dikembalikan lewat “Retur”. | jendela isian |
| [`stock.backorder.confirmation` `process_cancel_backorder`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Mencatat barang yang ada sekarang, dan membatalkan sisanya. | Tidak ada transfer susulan. Kekurangannya ditulis di riwayat transfer. Tidak bisa dibatalkan. Bila sisanya jadi datang, buat transfer baru. | jendela isian |
| [`stock.inventory.adjustment.name` `action_apply`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Mengubah stok semua barang yang dipilih menjadi sama dengan hasil hitungannya. | Hanya barang yang hitungannya sudah diisi yang berubah. Tidak bisa dibatalkan. Bila keliru, hitung ulang lalu terapkan lagi. | jendela isian |
| [`stock.inventory.conflict` `action_keep_counted_quantity`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Memakai angka hitungan Anda, walau stoknya sempat berubah sesudah dihitung. | Tidak bisa dibatalkan. Bila keliru, hitung ulang lalu terapkan lagi. | jendela isian |
| [`stock.inventory.conflict` `action_keep_difference`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Memakai selisih yang Anda temukan, ditambahkan ke stok yang sekarang. | Tidak bisa dibatalkan. Bila keliru, hitung ulang lalu terapkan lagi. | jendela isian |
| [`stock.landed.cost` `button_validate`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Menambahkan biaya ini ke nilai stok barangnya, sesuai Pratinjau. | Pembagiannya dihitung ulang dulu dari isian terakhir. Jurnalnya langsung direkam untuk barang yang nilai persediaannya otomatis. Jumlah stoknya tidak berubah. Klik “Batalkan Pembagian”. Nilai stok dan jurnalnya dikembalikan lewat pembagian lawan. | dialog konfirmasi: “Ya, Bukukan ke Stok” |
| [`stock.move` `action_scrap`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Mengeluarkan barang rusak ini dari stok. | Bila stoknya tidak cukup, Anda ditanya sekali lagi. Bila pengisian ulangnya dicentang, barang penggantinya langsung diminta. Tidak bisa dibatalkan. Bila keliru, kembalikan jumlahnya lewat hitung stok. | dialog konfirmasi: “Ya, Buang Barang” |
| [`stock.move.line` `stock.action_revert_move_line`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Membalik penyesuaian stok atau pembuangan yang dipilih. | Stoknya langsung berpindah kembali. Baris selain penyesuaian dan pembuangan dilewati. Buat penyesuaian stok lagi. | dialog konfirmasi: “Ya, Balikkan Pergerakan” |
| [`stock.picking` `action_cancel`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Membatalkan transfer ini. Barangnya tidak jadi berpindah. | Stok yang ditahan untuknya dilepas. Transfer lanjutan yang menunggu barang ini bisa ikut batal. Pesanan penjualan atau pembeliannya sendiri tidak dibatalkan. Transfer yang batal tidak bisa dibuka lagi. Buat transfer baru bila barangnya jadi dipindahkan. | dialog konfirmasi: “Ya, Batalkan Transfer” |
| [`stock.picking` `button_validate`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Menyatakan barangnya sudah benar-benar berpindah, lalu mencatatnya di stok. | Yang dicatat adalah jumlah yang diproses, bukan jumlah yang diminta. Tidak bisa dibatalkan. Untuk mengembalikan barangnya, klik “Retur”. | dialog konfirmasi: “Ya, Validasi Transfer” |
| [`stock.picking.batch` `stock.action_merge_batch_picking`](../../addons/clickerp_roles/action_info/inti_lain.py) | Kritis | Menggabungkan batch terpilih menjadi satu. | Batch lainnya dihapus setelah isinya dipindahkan. Tidak bisa dipisahkan lagi. | dialog konfirmasi: “Ya, Gabungkan Batch” |
| [`stock.quant` `action_apply_inventory`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Mengubah jumlah stok menjadi sama dengan hasil hitungan. | Selisihnya dicatat sebagai penyesuaian stok di riwayat barang. Jadwal hitung berikutnya diperbarui. Tidak bisa dibatalkan. Bila keliru, hitung ulang, isi jumlah yang benar, lalu terapkan lagi. | dialog konfirmasi: “Ya, Terapkan Hitungan” |
| [`stock.quant` `stock.action_view_set_to_zero_quants_tree`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengisi hitungan baris terpilih dengan nol. | Di laporan stok, penyesuaiannya langsung diterapkan dan stoknya berubah. Bila sudah diterapkan, buat penyesuaian stok lagi. | dialog konfirmasi: “Ya, Isi Nol” |
| [`stock.quant.relocate` `action_relocate_quants`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Memindahkan stok yang dipilih ke lokasi atau kemasan baru saat ini juga. | Jumlah stoknya tetap, hanya tempatnya yang berubah. Hitungan yang belum diterapkan untuk stok itu dihapus. Pindahkan lagi ke lokasi semula dengan “Relokasi”. | jendela isian |
| [`stock.warn.insufficient.qty.scrap` `action_done`](../../addons/clickerp_roles/action_info/manufaktur.py) | Tinggi | Tetap membuang barang ini walau stok tercatatnya kurang. | Stoknya bisa menjadi minus. Tidak bisa dibatalkan. Bila keliru, perbaiki lewat hitung stok. | jendela isian |
| [`survey.invite` `action_invite`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengirim undangan survei ke penerima yang diisi. | Tidak bisa ditarik setelah terkirim. | jendela isian |
| [`task.share.wizard` `action_send_mail`](../../addons/clickerp_roles/action_info/inti_lain.py) | Tinggi | Mengirim email undangan berisi tautan ke dokumen ini. | Pembagiannya dicatat di riwayat dokumen. Tidak bisa ditarik setelah terkirim. | jendela isian |
| [`update.product.attribute.value` `action_confirm`](../../addons/clickerp_roles/action_info/perbaikan.py) | Tinggi | Menerapkan nilai atribut ini ke semua produk yang memakai atributnya. | Pilihan “tambahkan” membuat varian baru di produk-produk itu, bila variannya dibuat langsung. Pilihan “harga ekstra” menimpa harga ekstra yang pernah diubah per produk. Tidak ada tombol pembatal. Koreksinya satu per satu di tiap produk. | jendela isian |
| [`validate.account.move` `validate_move`](../../addons/clickerp_roles/action_info/pembukuan.py) | Tinggi | Merekam semua dokumen yang dipilih ke pembukuan. | Yang tanggalnya masih nanti direkam otomatis pada tanggalnya, kecuali Anda memilih merekam sekarang. Peringatan yang dicentang untuk diabaikan tidak muncul lagi bagi mitra itu. Klik “Reset ke Draft” di tiap dokumen selama tanggalnya belum dikunci. | jendela isian |

### clickerp_sale_control

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui Diskon / Setujui Syarat Khusus · `clickerp.approval.request` `action_pair_approve`](../../addons/clickerp_sale_control/views/joint_request_views.xml) | Tinggi | Menyetujui pengajuan yang diajukan bersama ini, yaitu diskon atau syarat khususnya. | Penawaran atau pesanannya memakai harga atau syarat yang disetujui. Keputusan tidak bisa ditarik. Harga atau syarat hanya bisa diubah lewat penawaran atau pesanannya. | dialog konfirmasi: “Ya, Setujui Pengajuan” |
| [Setujui Syarat Khusus / Setujui Diskon · `clickerp.quotation.discount` `action_pair_approve`](../../addons/clickerp_sale_control/views/joint_request_views.xml) | Tinggi | Menyetujui pengajuan yang diajukan bersama ini, yaitu diskon atau syarat khususnya. | Penawaran atau pesanannya memakai harga atau syarat yang disetujui. Keputusan tidak bisa ditarik. Harga atau syarat hanya bisa diubah lewat penawaran atau pesanannya. | dialog konfirmasi: “Ya, Setujui Pengajuan” |
| [Beri Kode Sekarang · `clickerp.sale.control` `action_code_missing`](../../addons/clickerp_sale_control/views/control_views.xml) | Tinggi | Memberi kode berurutan kepada pelanggan lama yang belum punya kode. | Kode yang sudah ada tidak berubah. Tidak bisa dibatalkan sekaligus; kode hanya bisa diubah satu per satu di kontak. | dialog konfirmasi: “Ya, Beri Kode Pelanggan” |
| [Setujui · `clickerp.sale.exception` `action_approve`](../../addons/clickerp_sale_control/views/exception_views.xml) | Tinggi | Menyetujui syarat khusus: termin, DP, atau minimum pesanan yang diajukan. | Penawaran atau pesanannya memakai syarat yang disetujui. Pemohon diberi tahu. Keputusan tidak bisa ditarik. Persetujuan gugur bila isi penawaran berubah menjadi lebih berisiko. | dialog konfirmasi: “Ya, Setujui Syarat Khusus” |
| [`clickerp.sale.exception` `action_pair_approve`](../../addons/clickerp_sale_control/action_info.py) | Tinggi | Menyetujui pengajuan yang diajukan bersama ini, yaitu diskon atau syarat khususnya. | Penawaran atau pesanannya memakai harga atau syarat yang disetujui. Keputusan tidak bisa ditarik. Harga atau syarat hanya bisa diubah lewat penawaran atau pesanannya. | dialog konfirmasi: “Ya, Setujui Pengajuan” |
| [Boleh Ditahan · `sale.order` `action_dp_settled`](../../addons/clickerp_sale_control/views/down_payment_views.xml) | Tinggi | Menyatakan uang muka pesanan yang batal boleh ditahan sesuai perjanjian. | Peringatan uang belum selesai di pesanan ini ditutup. Dicatat di riwayat sebagai sudah diperiksa Keuangan. Tidak bisa dibatalkan. Keputusan uang muka hanya terhapus bila pesanan dikembalikan ke draf. | dialog konfirmasi: “Ya, Uang Muka Boleh Ditahan” |

### clickerp_sales_attribution

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui · `clickerp.attribution` `action_approve`](../../addons/clickerp_sales_attribution/views/attribution_views.xml) | Tinggi | Menyetujui pembagian komisi pesanan sesuai persentase yang tertera. | Diterapkan ke faktur yang sudah terbit, kecuali yang komisinya sudah diperiksa. Penerima bagian dan penjualnya diberi tahu. Manajer Penjualan bisa meminta keputusan baru lewat “Tinjau Ulang”; sampai itu, pembagian ini berlaku. | dialog konfirmasi: “Ya, Setujui Pembagian” |

### clickerp_sales_marketing_report

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Kunci Sekarang · `clickerp.sales.report` `action_lock`](../../addons/clickerp_sales_marketing_report/views/report_views.xml) | Kritis | Menyimpan angka periode ini secara permanen dan memberinya nomor laporan. | Angka perusahaan, tiap tim, dan tiap sales dihitung dan disimpan. Tidak bisa dibatalkan. Bila angkanya salah, buat revisinya lewat “Buat Revisi”. | dialog konfirmasi: “Ya, Kunci Periode” |

### clickerp_serial

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan dan Validasi · `clickerp.serial.entry` `action_confirm`](../../addons/clickerp_serial/views/entry_views.xml) | Tinggi | Menyimpan nomor seri, lalu memvalidasi dokumennya. | Bila dokumennya tertahan hal lain, nomornya tetap tersimpan tanpa divalidasi. Stok yang sudah divalidasi hanya bisa dikoreksi lewat retur. | jendela isian |
| [Mulai · `clickerp.serial.policy` `action_start`](../../addons/clickerp_serial/views/policy_views.xml) | Tinggi | Mulai meminta nomor seri di dokumen gudang sesuai aturan di layar ini. | Barang yang Anda pilih ditandai dilacak per nomor seri. Dokumen yang belum selesai ikut diminta nomornya. Pelacakan lot dan nomor seri dinyalakan untuk semua pengguna internal. Klik “Hentikan” untuk berhenti meminta nomor; barangnya tetap ditandai dilacak. | dialog konfirmasi: “Ya, Mulai Nomor Seri” |

### clickerp_sign

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Kembali ke Draf · `clickerp.sign.request` `action_back_to_draft`](../../addons/clickerp_sign/views/request_views.xml) | Tinggi | Mengembalikan permintaan ke draf supaya bisa dikirim lagi dari awal. | Tanda tangan dan isian yang sudah dikumpulkan dihapus. Tidak bisa dikembalikan. Semua orang harus menandatangani lagi. | dialog konfirmasi: “Ya, Hapus Tanda Tangan Lama”, bila perlu |
| [Batalkan · `clickerp.sign.request` `action_cancel`](../../addons/clickerp_sign/views/request_views.xml) | Tinggi | Membatalkan permintaan tanda tangan ini. | Semua tautan tanda tangan yang sudah dikirim tidak berlaku lagi. “Kembali ke Draf” lalu “Kirim” memulai dari awal; tanda tangan yang sudah ada dihapus. | dialog konfirmasi: “Ya, Batalkan Permintaan” |
| [Kirim · `clickerp.sign.send.wizard` `action_send`](../../addons/clickerp_sign/wizard/wizard_views.xml) | Tinggi | Membuat permintaan tanda tangan dan langsung mengirimnya lewat email. | Tiap penerima mendapat tautan tanda tangan pribadi. Permintaannya bisa dibatalkan, tetapi email yang terkirim tidak bisa ditarik. | jendela isian |

### clickerp_spreadsheet

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Aktif/Nonaktifkan Edit Bersama · `clickerp.documents.document` `action_toggle_collab`](../../addons/clickerp_spreadsheet/views/document_views.xml) | Tinggi | Menyalakan atau mematikan edit bersama pada spreadsheet ini. | Riwayat perubahan edit bersama dihapus dan dimulai dari awal. Tombol yang sama mengubah modenya lagi, tetapi riwayat yang dihapus tidak kembali. | dialog konfirmasi: “Ya, Ubah Mode Edit” |

### clickerp_studio

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Jalankan sekarang · `clickerp.studio.automation` `action_run_now`](../../addons/clickerp_studio/views/studio_views.xml) | Tinggi | Menjalankan otomasi ini sekarang tanpa menunggu jadwalnya. | Tindakannya diterapkan ke data yang cocok, paling banyak 100 sekali jalan. Hasilnya dicatat di riwayat otomasi. Tidak bisa dibatalkan. Perubahan data dan pemberitahuan yang terjadi harus dikoreksi satu per satu. | dialog konfirmasi: “Ya, Jalankan Sekarang” |

### clickerp_subscriptions

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Tagih Lebih Awal · `clickerp.subscription.invoice.wizard` `action_invoice`](../../addons/clickerp_subscriptions/views/billing_wizard_views.xml) | Tinggi | Menagih periode yang belum dimulai dengan faktur yang langsung diposting. | Email faktur dikirim bila paketnya mengatur begitu. Koreksi lewat nota kredit pada fakturnya. | jendela isian |
| [Tagih Sekarang · `sale.order` `action_invoice_now`](../../addons/clickerp_subscriptions/views/order_views.xml) | Tinggi | Membuat dan langsung memposting faktur periode langganan ini. | Tanggal tagihan berikutnya maju. Bila paketnya mengatur begitu dan email pelanggan ada, faktur dikirim lewat email. Periode yang belum dimulai ditanyakan dulu di jendela terpisah. Tidak bisa dibatalkan dari sini; koreksi lewat nota kredit pada fakturnya. | dialog konfirmasi: “Ya, Tagih Sekarang” |

### clickerp_wa_hub

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Kirim / Catat Uji Coba · `clickerp.wa.composer` `action_send`](../../addons/clickerp_wa_hub/views/composer_views.xml) | Tinggi | Mengirim pesan WhatsApp ini, atau mencatatnya saja bila masih uji coba. | Pesan masuk antrean kirim; di luar jam kerja bisa dijadwalkan dulu. Hanya pesan yang masih antre yang bisa dibatalkan dari riwayat WhatsApp. | jendela isian |
| [Catat Permintaan Berhenti · `res.partner` `action_wa_stop`](../../addons/clickerp_wa_hub/views/document_views.xml) | Tinggi | Mencatat bahwa nomor kontak ini tidak mau dikirimi promosi WhatsApp. | Promosi WhatsApp ke nomor ini diblokir, dan permintaannya dicatat di riwayat kontak. Hanya pengelola WhatsApp yang bisa mencabutnya. | dialog konfirmasi: “Ya, Catat Berhenti” |

### clickerp_wa_marketing

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Lanjutkan · `clickerp.wa.auto.control` `action_resume`](../../addons/clickerp_wa_marketing/wizard/control_views.xml) | Tinggi | Menyalakan lagi semua kiriman WhatsApp otomatis. | Pesan dan langkah yang tertahan dijadwalkan untuk dikirim sekarang atau pada jamnya. “Hentikan Semua” menahan sisanya; yang sudah terkirim tidak bisa ditarik. | dialog konfirmasi: “Ya, Lanjutkan Kiriman” |
| [Setujui Promosi · `marketing.campaign` `action_wa_approve`](../../addons/clickerp_wa_marketing/views/campaign_views.xml) | Tinggi | Menyetujui promosi WhatsApp ini untuk dikirim. | Setelah kampanye dimulai, pesannya dikirim ke pelanggan. Pesan yang sudah terkirim tidak bisa ditarik; “Kembali ke Uji Coba” menghentikan kiriman sungguhan. | dialog konfirmasi: “Ya, Setujui Promosi” |
| [Kembali ke Uji Coba / Kembalikan ke Uji Coba · `marketing.campaign` `action_wa_dry_run`](../../addons/clickerp_wa_marketing/views/campaign_views.xml) | Tinggi | Mengembalikan WhatsApp kampanye ini ke uji coba. | Pesan WhatsApp yang masih antre dibatalkan. Persetujuan promosinya gugur. Aktifkan lagi dengan “Aktifkan Kirim WhatsApp”; pesan yang dibatalkan tidak diantrekan ulang. | dialog konfirmasi: “Ya, Kembali ke Uji Coba”, bila perlu |
| [Aktifkan Kirim WhatsApp · `marketing.campaign` `action_wa_go_live`](../../addons/clickerp_wa_marketing/views/campaign_views.xml) | Tinggi | Mengaktifkan kirim WhatsApp sungguhan untuk kampanye ini. | Promosi yang belum disetujui diajukan dulu ke Pengelola WhatsApp. Peserta yang baru sampai uji coba dihapus supaya didaftarkan lagi saat kampanye dimulai. Setelah kampanye dimulai, pesan dikirim ke pelanggan atas nama Anda. Pesan yang sudah terkirim tidak bisa ditarik; “Kembali ke Uji Coba” menghentikan kiriman sungguhan. | dialog konfirmasi: “Ya, Aktifkan Kirim WhatsApp” |

### clickerp_warranty

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Kirim Pengganti · `clickerp.quality.alert` `action_send_replacement`](../../addons/clickerp_warranty/views/link_views.xml) | Tinggi | Menyiapkan pengiriman unit pengganti tanpa tagihan dan memesankan stoknya. | Transfer keluarnya langsung dikonfirmasi; stoknya dipesankan bila tersedia. Stok baru berkurang setelah Gudang memvalidasinya. Bila penggantinya sudah disiapkan, transfer itu yang dibuka. Batalkan transfer penggantinya di Gudang selama belum divalidasi. | dialog konfirmasi: “Ya, Siapkan Pengganti”, bila perlu |
| [Perpanjang · `clickerp.warranty.grant` `action_confirm`](../../addons/clickerp_warranty/views/unit_views.xml) | Tinggi | Memperpanjang garansi alat ini tanpa biaya, dengan alasan yang dicatat. | Perpanjangannya tercatat atas nama Anda. Tidak bisa dibatalkan. | jendela isian |

## Yang berisiko sedang dan rendah

### clickerp_account_asset

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Jeda · `account.asset` `action_pause`](../../addons/clickerp_account_asset/views/account_asset_views.xml) | Sedang | Menghentikan sementara penyusutan aset ini. | Semua entri penyusutan yang masih draf dihapus. Klik “Lanjutkan Penyusutan”. | tooltip |
| [Lanjutkan Penyusutan · `account.asset` `action_resume`](../../addons/clickerp_account_asset/views/account_asset_views.xml) | Sedang | Melanjutkan penyusutan dengan menyusun entri baru dari sisa nilai. | Klik “Jeda”. | tooltip |
| [Setel ke Draf · `account.asset` `action_set_to_draft`](../../addons/clickerp_account_asset/views/account_asset_views.xml) | Sedang | Mengembalikan aset ke draf supaya isiannya bisa diubah. | Entri penyusutan draf dihapus. Klik “Konfirmasi” lagi. | tooltip |
| [Hitung Penyusutan · `account.asset` `compute_depreciation_board`](../../addons/clickerp_account_asset/views/account_asset_views.xml) | Sedang | Menyusun ulang entri penyusutan yang masih draf. | Entri yang sudah diposting dipertahankan. Ubah isian asetnya lalu hitung lagi. | tooltip |
| [Konfirmasi · `account.asset` `validate`](../../addons/clickerp_account_asset/views/account_asset_views.xml) | Sedang | Menjalankan aset ini dan menyusun entri penyusutannya sebagai draf. | Entri yang sudah jatuh tempo diposting oleh jadwal harian. Klik “Setel ke Draf” selama belum ada penyusutan yang diposting. | tooltip |

### clickerp_account_budget

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Batalkan · `clickerp.budget` `action_budget_cancel`](../../addons/clickerp_account_budget/views/budget_views.xml) | Sedang | Membatalkan anggaran ini. | Klik “Setel Ulang ke Draf”. | tooltip |
| [Buka · `clickerp.budget` `action_budget_confirm`](../../addons/clickerp_account_budget/views/budget_views.xml) | Sedang | Membuka anggaran ini supaya mulai dipakai memantau realisasi. | Klik “Setel Ulang ke Draf”. | tooltip |
| [Setel Ulang ke Draf · `clickerp.budget` `action_budget_draft`](../../addons/clickerp_account_budget/views/budget_views.xml) | Sedang | Mengembalikan anggaran ke draf. | Klik “Buka” lagi. | tooltip |
| [Revisi · `clickerp.budget` `action_budget_revise`](../../addons/clickerp_account_budget/views/budget_views.xml) | Sedang | Menyimpan anggaran ini sebagai versi lama dan membuat salinan draf untuk diubah. | Tidak ada tombol untuk mengaktifkan versi lamanya lagi. | tooltip |
| [Hasilkan · `clickerp.budget.generate` `action_generate`](../../addons/clickerp_account_budget/views/budget_views.xml) | Sedang | Membuat anggaran per periode dari anggaran dasar, dibagi menurut jumlah harinya. | Hapus atau batalkan anggaran hasilnya yang tidak dipakai. | tooltip |

### clickerp_account_closing

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Catat di · `account.move` `action_clickerp_book_this_month`](../../addons/clickerp_account_closing/views/account_move_views.xml) | Sedang | Mencatat dokumen draf ini di bulan berjalan, bukan di bulan tanggalnya. | Tanggal pada tagihan atau fakturnya tidak berubah. Ubah tanggal pencatatannya lagi selama masih draf. | tooltip |
| [Buat Entri Penutup · `clickerp.closing` `action_closing_entry`](../../addons/clickerp_account_closing/views/closing_views.xml) | Sedang | Membuat draf entri penutup yang memindahkan laba rugi ke laba ditahan. | Entrinya belum diposting. Selama masih draf, entrinya bisa dihapus lalu dibuat lagi. | tooltip |
| [Periksa Ulang · `clickerp.closing` `action_refresh_checks`](../../addons/clickerp_account_closing/views/closing_views.xml) | Rendah | Menjalankan ulang pemeriksaan dengan data pembukuan terbaru. | Tidak mengubah data lain. | tooltip |
| [Setel Ulang ke Draf · `clickerp.closing` `action_reset`](../../addons/clickerp_account_closing/views/closing_views.xml) | Sedang | Mengembalikan penutupan yang belum dikunci ke draf. | Klik “Tinjau” lagi. | tooltip |
| [Tinjau · `clickerp.closing` `action_review`](../../addons/clickerp_account_closing/views/closing_views.xml) | Sedang | Menjalankan pemeriksaan pembukuan periode ini dan menandainya sudah ditinjau. | Klik “Setel Ulang ke Draf”. | tooltip |
| [Validasi · `clickerp.closing` `action_validate`](../../addons/clickerp_account_closing/views/closing_views.xml) | Sedang | Mengesahkan penutupan tahunan bila tidak ada temuan bertanda Galat. | Pembukuan belum dikunci. Klik “Setel Ulang ke Draf” selama belum dikunci. | tooltip |

### clickerp_account_followup

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Lanjutkan Penagihan · `account.move` `action_clickerp_followup_resume`](../../addons/clickerp_account_followup/views/hold_views.xml) | Sedang | Mencabut penundaan supaya faktur ini ditagih lagi. | Klik “Tunda Penagihan” lagi. | tooltip |
| [Minta Persetujuan · `clickerp.bad.debt` `action_submit`](../../addons/clickerp_account_followup/views/bad_debt_views.xml) | Sedang | Mengajukan penghapusan piutang ini ke penyetuju. | Piutangnya belum berubah sampai pengajuannya disetujui. Pengajuannya dicatat di riwayat fakturnya. Batalkan permintaannya lewat “Batalkan” di halaman persetujuan. | tooltip |
| [Tunda · `clickerp.followup.hold` `action_hold`](../../addons/clickerp_account_followup/views/hold_views.xml) | Sedang | Menunda penagihan faktur ini sampai tanggal yang dipilih. | Alasannya dicatat di riwayat faktur. Klik “Lanjutkan Penagihan” di fakturnya. | tooltip |

### clickerp_account_loan

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Batalkan · `account.loan` `action_cancel`](../../addons/clickerp_account_loan/views/loan_views.xml) | Sedang | Membatalkan pinjaman yang masih draf. | Klik “Setel Ulang ke Draf”. | tooltip |
| [Tutup · `account.loan` `action_close`](../../addons/clickerp_account_loan/views/loan_views.xml) | Sedang | Menandai pinjaman selesai setelah semua angsurannya dibukukan. | Tidak ada tombol untuk membukanya lagi. | tooltip |
| [Hitung · `account.loan` `action_compute`](../../addons/clickerp_account_loan/views/loan_views.xml) | Sedang | Menyusun ulang jadwal angsuran dari jumlah, bunga, tenor, dan metodenya. | Jadwal yang ada diganti seluruhnya. Jadwal lama tidak disimpan; ubah isiannya lalu klik “Hitung” lagi. | tooltip |
| [Sudah Dicatat Sebelumnya · `account.loan` `action_disbursement_before`](../../addons/clickerp_account_loan/views/loan_views.xml) | Sedang | Menandai pencairannya sudah ada di pembukuan, tanpa jurnal baru. | Hilangkan centang “Pencairan Sudah Dicatat” di pinjamannya. | tooltip |
| [Terapkan Preset · `account.loan` `action_zf_apply_preset`](../../addons/clickerp_account_loan/views/loan_views.xml) | Sedang | Mengisi kolom yang masih kosong dari preset yang cocok. | Isian yang sudah Anda tulis tidak diubah. Ubah lagi isiannya. | tooltip |
| [Simpan sebagai Preset · `account.loan` `action_zf_save_preset`](../../addons/clickerp_account_loan/views/loan_views.xml) | Sedang | Menyimpan isian dokumen ini sebagai preset untuk dipakai lagi. | Ubah atau hapus presetnya di daftar Preset Isian. | tooltip |

### clickerp_address

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan · `res.config.settings` `execute`](../../addons/clickerp_address/views/hygiene_views.xml) | Sedang | Menyimpan pengaturan. | Modul yang baru dicentang dipasang; yang dilepas centangnya ditanyakan dulu. Ubah lagi pengaturannya. | tooltip |

### clickerp_ai

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Tolak · `clickerp.ai.action` `action_reject`](../../addons/clickerp_ai/views/ai_views.xml) | Sedang | Menolak usulan AI ini sehingga tidak dijalankan. | Tidak bisa dibuka lagi. Minta lagi kepada AI bila diperlukan. | tooltip |
| [Uji Koneksi · `res.config.settings` `action_clickerp_ai_test`](../../addons/clickerp_ai/views/ai_views.xml) | Rendah | Mengirim pesan uji singkat ke penyedia AI untuk memastikan sambungannya. | Tidak mengubah data lain. | tooltip |

### clickerp_ai_native

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Konfirmasi · `clickerp.anomaly` `action_confirm`](../../addons/clickerp_ai_native/views/anomaly_views.xml) | Sedang | Menandai temuan ini memang anomali. | Nama Anda dicatat sebagai peninjau. Klik “Buka Kembali”. | tooltip |
| [Bukan Anomali · `clickerp.anomaly` `action_false_positive`](../../addons/clickerp_ai_native/views/anomaly_views.xml) | Sedang | Menandai temuan ini bukan anomali. | Temuan sejenis dari kelompok yang sama diredam selama 90 hari. “Buka Kembali” membuka temuannya, tetapi peredamannya tetap berlaku. | tooltip |
| [Buka Kembali · `clickerp.anomaly` `action_reopen`](../../addons/clickerp_ai_native/views/anomaly_views.xml) | Sedang | Membuka lagi temuan ini untuk ditinjau. | Tandai lagi setelah ditinjau. | tooltip |

### clickerp_appointment

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Konfirmasi · `clickerp.appointment.booking` `action_confirm`](../../addons/clickerp_appointment/views/booking_views.xml) | Sedang | Menerima janji temu ini dan mengabari pemesannya lewat email. | Bila pemesanannya punya petugas, acaranya dibuat di kalender. Email konfirmasi masuk antrean kirim. “Batalkan” membatalkan janji temunya dan mengirim email pembatalan. | tooltip |
| [Publikasikan / Batalkan Publikasi · `clickerp.appointment.type` `action_toggle_published`](../../addons/clickerp_appointment/views/type_views.xml) | Sedang | Membuka atau menutup halaman pemesanan jenis janji temu ini untuk publik. | Klik tombol yang sama lagi (“Publikasikan” atau “Batalkan Publikasi”). | tooltip |

### clickerp_appraisals

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Konfirmasi · `hr.appraisal` `action_confirm`](../../addons/clickerp_appraisals/views/appraisal_views.xml) | Sedang | Memulai penilaian yang masih draf dan menugaskan penilainya. | Karyawan dan penilai mendapat pesan di aplikasi atau email. Penilai yang punya akun mendapat tugas mengisi umpan balik. Klik “Reset” selama penilaiannya belum selesai. | tooltip |
| [Tandai Selesai · `hr.appraisal` `action_done`](../../addons/clickerp_appraisals/views/appraisal_views.xml) | Sedang | Menandai penilaian selesai dan menerapkan hasil keahlian ke data karyawan. | Tugas penilaian yang masih terbuka ditutup. Klik “Buka Kembali”. Keahlian yang sudah diterapkan tetap di data karyawan. | tooltip |
| [Buka Kembali · `hr.appraisal` `action_reopen`](../../addons/clickerp_appraisals/views/appraisal_views.xml) | Sedang | Membuka lagi penilaian yang sudah selesai supaya bisa diubah. | Klik “Tandai Selesai” lagi. | tooltip |
| [Jadwalkan · `hr.appraisal.campaign` `action_schedule`](../../addons/clickerp_appraisals/wizard/wizard_views.xml) | Sedang | Membuat penilaian draf untuk karyawan yang masuk kampanye ini. | Yang sudah punya penilaian serupa tidak digandakan. Hapus penilaian draf yang tidak diperlukan. | tooltip |
| [Jadwalkan & Kabari · `hr.appraisal.campaign` `action_schedule_notify`](../../addons/clickerp_appraisals/wizard/wizard_views.xml) | Sedang | Membuat penilaian untuk karyawan terpilih, langsung memulainya, dan mengabari mereka. | Karyawan dan penilainya mendapat pesan; penilai mendapat tugas. Klik “Reset” pada penilaiannya. Pesan yang sudah terkirim tidak bisa ditarik. | tooltip |
| [Tandai sebagai Selesai · `hr.appraisal.goal` `action_mark_done`](../../addons/clickerp_appraisals/views/goal_views.xml) | Sedang | Menandai sasaran ini tercapai 100%; bila punya sub-sasaran, semuanya ikut. | Ubah kemajuannya di sasaran. | tooltip |
| [Simpan sebagai Templat · `hr.appraisal.goal` `action_save_as_template`](../../addons/clickerp_appraisals/views/goal_views.xml) | Sedang | Menyalin sasaran ini tanpa nama karyawan ke pustaka templat. | Hapus templatnya dari pustaka. | tooltip |
| [Tambahkan Sasaran ke Karyawan · `hr.appraisal.goal.assign` `action_assign`](../../addons/clickerp_appraisals/views/goal_views.xml) | Sedang | Membuat sasaran dari templat untuk setiap karyawan yang dipilih. | Hapus sasaran yang tidak diperlukan. | tooltip |
| [Simpan · `hr.appraisal.settings` `action_save`](../../addons/clickerp_appraisals/views/config_views.xml) | Sedang | Menyimpan pengaturan penilaian untuk perusahaan. | Ubah lagi pengaturannya. | tooltip |
| [Rekomendasikan Sasaran · `hr.appraisal.skill` `action_recommend_goal`](../../addons/clickerp_appraisals/views/appraisal_views.xml) | Sedang | Membuat sasaran untuk meningkatkan keahlian ini, dengan tenggat tiga bulan. | Hapus sasarannya dari daftar sasaran. | tooltip |

### clickerp_approvals

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [`account.batch.payment` `action_request_approval`](../../addons/clickerp_approvals/action_info.py) | Sedang | Mengajukan dokumen ini ke penyetuju sebelum bisa dilanjutkan. | Lampiran dokumennya ikut disalin ke permintaan. Permintaan lama yang masih menunggu digantikan yang baru. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [`clickerp.approval.adjust` `action_adjust_accept`](../../addons/clickerp_approvals/action_info.py) | Sedang | Menerima perubahan dari penyetuju, sehingga pengajuan ini disetujui. | Yang berlaku adalah isi yang disetujui, bukan yang semula Anda minta. Sesudah diterima, pengajuannya disetujui dan tidak bisa ditolak lagi dari sini. Ajukan yang baru bila perlu. | tooltip |
| [Delegasikan · `clickerp.approval.delegate` `action_delegate`](../../addons/clickerp_approvals/views/request_views.xml) | Sedang | Menyerahkan giliran menyetujui Anda kepada orang lain. | Penggantinya menerima tugas meninjau, dan tugas Anda dihapus. Delegasi beserta alasannya dicatat di riwayat. Hanya penggantinya yang bisa menyerahkannya kembali, lewat “Delegasikan”. | tooltip |
| [Batalkan · `clickerp.approval.delegation` `action_cancel`](../../addons/clickerp_approvals/views/delegation_views.xml) | Sedang | Menghentikan penggantian ini. | Permintaan yang masih menunggu kembali ke orang yang digantikan. Tidak bisa diaktifkan lagi. Buat penggantian baru. | dialog konfirmasi: “Ya, Hentikan Penggantian” |
| [`clickerp.approval.mixin` `action_request_approval`](../../addons/clickerp_approvals/action_info.py) | Sedang | Mengajukan dokumen ini ke penyetuju sebelum bisa dilanjutkan. | Lampiran dokumennya ikut disalin ke permintaan. Permintaan lama yang masih menunggu digantikan yang baru. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [Tolak · `clickerp.approval.refuse` `action_refuse`](../../addons/clickerp_approvals/views/request_views.xml) | Sedang | Menolak permintaan dengan alasan yang dipilih atau ditulis. | Permintaannya berstatus Ditolak dan pemohon diberi tahu alasannya. “Tarik Keputusan” membuka lagi permintaan biasa; sebagian jenis penolakan harus diajukan ulang. | tooltip |
| [Terima Perubahan · `clickerp.approval.request` `action_adjust_accept`](../../addons/clickerp_approvals/views/request_views.xml) | Sedang | Menerima perubahan dari penyetuju, sehingga pengajuan ini disetujui. | Yang berlaku adalah isi yang disetujui, bukan yang semula Anda minta. Sesudah diterima, pengajuannya disetujui dan tidak bisa ditolak lagi dari sini. Ajukan yang baru bila perlu. | tooltip |
| [Kirim · `clickerp.approval.request` `action_confirm`](../../addons/clickerp_approvals/views/request_views.xml) | Sedang | Mengirim permintaan ini ke penyetuju untuk diputuskan. | Penyetuju yang mendapat giliran menerima tugas meninjau. Sesudah dikirim, hanya penyetuju yang bisa membetulkan angkanya, dan Anda dikabari. Klik “Batalkan”, lalu “Kembali ke Draft”. | tooltip |
| [Kembali ke Draft · `clickerp.approval.request` `action_draft`](../../addons/clickerp_approvals/views/request_views.xml) | Sedang | Mengembalikan permintaan ke draf supaya bisa diperbaiki. | Keputusan penyetuju sebelumnya dikosongkan. Klik “Kirim” lagi. | tooltip |
| [Tarik Keputusan · `clickerp.approval.request` `action_withdraw`](../../addons/clickerp_approvals/views/request_views.xml) | Sedang | Menarik keputusan Anda, sehingga permintaan ini kembali menunggu Anda. | Anda mendapat tugas meninjau lagi. Klik “Setujui” atau “Tolak” lagi. | tooltip |
| [`clickerp.bad.debt` `action_request_approval`](../../addons/clickerp_approvals/action_info.py) | Sedang | Mengajukan dokumen ini ke penyetuju sebelum bisa dilanjutkan. | Lampiran dokumennya ikut disalin ke permintaan. Permintaan lama yang masih menunggu digantikan yang baru. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [`clickerp.eco` `action_request_approval`](../../addons/clickerp_approvals/action_info.py) | Sedang | Mengajukan dokumen ini ke penyetuju sebelum bisa dilanjutkan. | Lampiran dokumennya ikut disalin ke permintaan. Permintaan lama yang masih menunggu digantikan yang baru. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [`clickerp.sales.report` `action_request_approval`](../../addons/clickerp_approvals/action_info.py) | Sedang | Mengajukan dokumen ini ke penyetuju sebelum bisa dilanjutkan. | Lampiran dokumennya ikut disalin ke permintaan. Permintaan lama yang masih menunggu digantikan yang baru. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [`clickerp.tax.vat.period` `action_request_approval`](../../addons/clickerp_approvals/action_info.py) | Sedang | Mengajukan dokumen ini ke penyetuju sebelum bisa dilanjutkan. | Lampiran dokumennya ikut disalin ke permintaan. Permintaan lama yang masih menunggu digantikan yang baru. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [`hcm.severance` `action_request_approval`](../../addons/clickerp_approvals/action_info.py) | Sedang | Mengajukan dokumen ini ke penyetuju sebelum bisa dilanjutkan. | Lampiran dokumennya ikut disalin ke permintaan. Permintaan lama yang masih menunggu digantikan yang baru. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [`hr.payslip.run` `action_request_approval`](../../addons/clickerp_approvals/action_info.py) | Sedang | Mengajukan dokumen ini ke penyetuju sebelum bisa dilanjutkan. | Lampiran dokumennya ikut disalin ke permintaan. Permintaan lama yang masih menunggu digantikan yang baru. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [`purchase.order` `action_request_approval`](../../addons/clickerp_approvals/action_info.py) | Sedang | Mengajukan dokumen ini ke penyetuju sebelum bisa dilanjutkan. | Lampiran dokumennya ikut disalin ke permintaan. Permintaan lama yang masih menunggu digantikan yang baru. Klik “Batalkan” di halaman permintaannya. | tooltip |

### clickerp_backup

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Cadangkan Sekarang · `clickerp.backup.policy` `action_backup_now`](../../addons/clickerp_backup/views/backup_views.xml) | Rendah | Meminta layanan pencadangan membuat cadangan sekarang; hasilnya muncul di Riwayat. | Tidak mengubah data lain. | tooltip |
| [Uji Pemulihan · `clickerp.backup.policy` `action_test_restore`](../../addons/clickerp_backup/views/backup_views.xml) | Sedang | Menguji apakah cadangan terbaru bisa dipulihkan, di database percobaan. | Data yang dipakai tidak tersentuh; percobaannya dibuang sesudahnya. Server bisa melambat beberapa menit. Tidak ada yang perlu dibatalkan. | dialog konfirmasi: “Ya, Uji Pemulihan” |

### clickerp_cash_forecast

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Buat Sekarang · `clickerp.cash.routine` `action_prepare_now`](../../addons/clickerp_cash_forecast/views/cash_views.xml) | Sedang | Menyiapkan draf tagihan untuk tanggal terdekat, lalu membukanya. | Bila drafnya sudah ada, hanya dibuka. Hapus draf tagihannya bila belum diperlukan. | tooltip |

### clickerp_change_log

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [`clickerp.change.log` `clickerp_change_log.action_change_verify`](../../addons/clickerp_change_log/action_info.py) | Rendah | Memeriksa apakah catatan perubahan masih utuh. | Tidak mengubah data lain. | tooltip |

### clickerp_consignment

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Batalkan · `clickerp.consign.note` `action_cancel`](../../addons/clickerp_consignment/views/point_views.xml) | Sedang | Membatalkan catatan titipan beserta transfer yang belum selesai. | Transfer yang sudah divalidasi tetap berlaku. Tidak bisa dibuka lagi. Buat catatan baru. | dialog konfirmasi: “Ya, Batalkan Catatan” |
| [Siapkan Transfer · `clickerp.consign.note` `action_prepare`](../../addons/clickerp_consignment/views/point_views.xml) | Sedang | Menyiapkan transfer barang titipan untuk dikerjakan Gudang. | Barangnya baru tercatat berpindah setelah Gudang memvalidasi. Klik “Batalkan” selama transfernya belum divalidasi. | tooltip |
| [Batalkan · `clickerp.consign.settlement` `action_cancel`](../../addons/clickerp_consignment/views/vendor_views.xml) | Sedang | Membatalkan penagihan titipan sehingga barangnya bisa ditagihkan lagi. | Tagihan draf atau pesanan pembelian yang belum dikonfirmasi ikut dibatalkan. Klik “Tagihkan yang Laku” lagi. | dialog konfirmasi: “Ya, Batalkan Penagihan” |
| [Tagihkan yang Laku · `clickerp.consign.vendor` `action_settle`](../../addons/clickerp_consignment/views/vendor_views.xml) | Sedang | Menjadikan semua barang titipan yang laku satu dokumen penagihan draf. | Barang yang sama tidak bisa ditagihkan dua kali. Klik “Batalkan” di penagihannya selama dokumennya belum dikonfirmasi. | tooltip |

### clickerp_currency_rate

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Ambil Sekarang · `clickerp.currency.feed` `action_fetch`](../../addons/clickerp_currency_rate/views/feed_views.xml) | Sedang | Mengambil kurs terbaru dari sumbernya dan menyimpannya. | Kurs yang melonjak jauh ditahan untuk diperiksa. Kurs yang keliru bisa diubah di Mata Uang. | tooltip |

### clickerp_customer_calibration

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Tarik Kembali · `clickerp.calibration.result` `action_recall`](../../addons/clickerp_customer_calibration/views/result_views.xml) | Sedang | Menarik hasil yang menunggu diterbitkan supaya bisa diubah lagi. | Klik “Ajukan” lagi setelah selesai. | tooltip |
| [Kembalikan ke Teknisi · `clickerp.calibration.result` `action_reject`](../../addons/clickerp_customer_calibration/views/result_views.xml) | Sedang | Mengembalikan hasil ke teknisi untuk diperbaiki. | Teknisi mengajukannya lagi dengan “Ajukan”. | tooltip |
| [Buat Pengganti · `clickerp.calibration.result` `action_replace`](../../addons/clickerp_customer_calibration/views/result_views.xml) | Sedang | Membuat salinan draf untuk membetulkan hasil yang sudah terbit. | Hasil lama tetap berlaku sampai penggantinya diterbitkan. Bila draf penggantinya sudah ada, draf itu yang dibuka. Draf penggantinya bisa dihapus selama belum diajukan. | tooltip |
| [Ajukan · `clickerp.calibration.result` `action_submit`](../../addons/clickerp_customer_calibration/views/result_views.xml) | Sedang | Mengajukan hasil yang sudah lengkap untuk diperiksa dan diterbitkan. | Isinya terkunci selama menunggu diterbitkan. Klik “Tarik Kembali” selama belum diterbitkan. | tooltip |
| [Buat Penawaran Kalibrasi · `clickerp.customer.unit` `action_quote`](../../addons/clickerp_customer_calibration/views/unit_views.xml) | Sedang | Membuat draf penawaran kalibrasi ulang untuk diperiksa sales. Belum dikirim ke pelanggan. | Dari satu alat, alat lain milik pelanggan itu yang sudah waktunya ikut ditawarkan. Alatnya ditandai sudah ditawarkan, dan tundaan pengingatnya dihapus. Batalkan penawarannya; alatnya kembali bisa ditawarkan. | tooltip |
| [Isi Hasil Kalibrasi · `clickerp.customer.unit` `action_results`](../../addons/clickerp_customer_calibration/views/unit_views.xml) | Sedang | Membuka lembar hasil kalibrasi untuk setiap alat; yang belum ada dibuat sebagai draf. | Saat lembarnya dibuat, baris yang berisi beberapa alat dipecah menjadi satu baris per alat. Lembar yang masih draf bisa dihapus. | tooltip |
| [Simpan · `clickerp.customer.unit.hold` `action_apply`](../../addons/clickerp_customer_calibration/wizard/wizard_views.xml) | Sedang | Menunda atau menghentikan pengingat kalibrasi alat yang dipilih, dengan alasannya. | Bila memilih “Jangan ingatkan lagi”, alatnya diarsipkan. Tundaan bisa diubah tanggalnya. Alat yang diarsipkan bisa dikembalikan lewat menu Aksi. | tooltip |
| [Ambil dari Pengiriman · `clickerp.recal.policy` `action_fetch`](../../addons/clickerp_customer_calibration/views/setting_views.xml) | Rendah | Membaca pengiriman sekarang dan menambahkan alat yang perlu dikalibrasi ulang ke daftar. | Tidak mengubah data lain. | tooltip |
| [Isi Hasil Kalibrasi · `stock.picking` `action_calibration_results`](../../addons/clickerp_customer_calibration/views/link_views.xml) | Sedang | Membuat lembar hasil kalibrasi draf untuk setiap alat di surat jalan ini, lalu membukanya. | Lembar yang sudah ada tidak dibuat dua kali. Lembar yang masih draf bisa dihapus. | tooltip |

### clickerp_customer_protection

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Akhiri · `clickerp.customer.delegate` `action_end`](../../addons/clickerp_customer_protection/views/protection_views.xml) | Sedang | Mengakhiri pendampingan pelanggan mulai hari ini. | Tanggal akhirnya bisa diubah lagi oleh PJ pelanggan atau penyetuju. | tooltip |
| [Ganti PJ · `clickerp.customer.owner.wizard` `action_confirm`](../../addons/clickerp_customer_protection/views/transfer_views.xml) | Sedang | Mengganti PJ pelanggan, atau mengajukannya bila perlu disetujui. | Jendela ini memberi tahu apakah PJ langsung berganti atau menunggu persetujuan. Pengajuan yang menunggu bisa ditarik; PJ yang sudah berganti diubah lewat “Ganti PJ” lagi. | tooltip |
| [Tarik Pengajuan · `clickerp.customer.transfer` `action_cancel_request`](../../addons/clickerp_customer_protection/views/transfer_views.xml) | Sedang | Menarik pengajuan ganti PJ milik Anda. | Ajukan lagi lewat “Ganti PJ”. | tooltip |
| [Tolak · `clickerp.customer.transfer` `action_reject`](../../addons/clickerp_customer_protection/views/transfer_views.xml) | Sedang | Menolak pergantian PJ; PJ pelanggan tidak berubah. | Pemohon diberi tahu beserta alasannya. Pemohon dapat mengajukan lagi. | tooltip |
| [Cabut Tanda Tidak Ingin Dilayani · `res.partner` `action_clear_refused`](../../addons/clickerp_customer_protection/views/partner_views.xml) | Sedang | Mencabut tanda bahwa pelanggan tidak ingin dilayani orang tertentu. | Tidak bisa dipasang lagi dari kontak; tanda baru muncul lewat pengajuan ganti PJ. | tooltip |
| [Pertahankan PJ Ini · `res.partner` `action_keep_owner`](../../addons/clickerp_customer_protection/views/partner_views.xml) | Sedang | Menetapkan PJ sementara menjadi PJ tetap pelanggan. | Ganti lagi lewat “Ganti PJ”. | tooltip |

### clickerp_demo_loan

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Batalkan · `clickerp.demo.loan` `action_cancel`](../../addons/clickerp_demo_loan/views/loan_views.xml) | Sedang | Membatalkan pinjaman yang unitnya belum keluar. | Transfer yang belum selesai ikut dibatalkan. Tidak bisa dibuka lagi. Buat pinjaman baru. | dialog konfirmasi: “Ya, Batalkan Pinjaman” |
| [Siapkan · `clickerp.demo.loan` `action_prepare`](../../addons/clickerp_demo_loan/views/loan_views.xml) | Sedang | Menyiapkan transfer keluar unit demo dan menyisihkan unitnya untuk Gudang. | Unit baru tercatat dipinjam setelah Gudang memvalidasi. Klik “Batalkan” selama transfernya belum divalidasi. | tooltip |
| [Jadi Dibeli · `clickerp.demo.loan` `action_quote`](../../addons/clickerp_demo_loan/views/loan_views.xml) | Sedang | Membuat penawaran untuk unit yang dipinjam karena pelanggan jadi membeli. | Penawaran yang sudah ada hanya dibuka lagi. Batalkan penawarannya bila tidak jadi. | tooltip |
| [Unit Kembali · `clickerp.demo.loan` `action_return`](../../addons/clickerp_demo_loan/views/loan_views.xml) | Sedang | Menyiapkan transfer balik untuk semua unit yang masih di pelanggan. | Gudang yang memeriksa dan memvalidasinya. Gudang bisa membatalkan transfer baliknya sebelum divalidasi. | tooltip |

### clickerp_documents

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Jalankan · `clickerp.documents.action.wizard` `action_run`](../../addons/clickerp_documents/wizard/wizard_views.xml) | Sedang | Menjalankan tindakan yang dipilih pada dokumen terpilih. | Tergantung tindakannya. Periksa dokumennya sesudah dijalankan. | tooltip |
| [Kumpulkan yang Lama · `clickerp.documents.central` `action_collect_existing`](../../addons/clickerp_documents/views/central_views.xml) | Sedang | Menyalin lampiran lama ke folder Dokumen sesuai aturan ini. | Lampiran aslinya tetap di tempatnya. Salinannya bisa dipindahkan ke sampah. | tooltip |
| [Buat Pintasan · `clickerp.documents.document` `action_create_shortcut`](../../addons/clickerp_documents/views/document_views.xml) | Sedang | Membuat pintasan ke dokumen ini di folder yang sama. | Isi dokumennya tidak digandakan. Pindahkan pintasannya ke sampah. | tooltip |
| [Kunci · `clickerp.documents.document` `action_lock`](../../addons/clickerp_documents/views/document_views.xml) | Sedang | Mengunci dokumen supaya hanya Anda atau manajer Dokumen yang bisa mengubahnya. | Klik “Buka Kunci”. | tooltip |
| [Pulihkan · `clickerp.documents.document` `action_restore`](../../addons/clickerp_documents/views/document_views.xml) | Sedang | Mengeluarkan dokumen ini dari sampah. | Klik “Pindah ke Sampah” lagi. | tooltip |
| [Kirim Pengingat · `clickerp.documents.document` `action_send_reminder`](../../addons/clickerp_documents/views/document_views.xml) | Sedang | Mengingatkan orang yang diminta supaya mengunggah berkasnya. | Ia menerima pemberitahuan berisi nama dan pesan permintaannya. Pengingat yang sudah terkirim tidak bisa ditarik. | tooltip |
| [Beri / Hapus Bintang · `clickerp.documents.document` `action_toggle_favorite`](../../addons/clickerp_documents/views/document_views.xml) | Rendah | Memberi atau melepas bintang untuk daftar favorit Anda. | Tidak mengubah data lain. | tooltip |
| [Pindah ke Sampah · `clickerp.documents.document` `action_trash`](../../addons/clickerp_documents/views/document_views.xml) | Sedang | Memindahkan dokumen ini ke sampah. | Sesudah masa simpan sampah habis, isinya dihapus permanen. Klik “Pulihkan” selama belum terhapus permanen. | tooltip |
| [Buka Kunci · `clickerp.documents.document` `action_unlock`](../../addons/clickerp_documents/views/document_views.xml) | Sedang | Membuka kunci supaya dokumen ini bisa diubah orang yang berhak. | Klik “Kunci” lagi. | tooltip |
| [Pulihkan · `clickerp.documents.folder` `action_restore`](../../addons/clickerp_documents/views/folder_views.xml) | Sedang | Mengeluarkan folder ini beserta seluruh isinya dari sampah. | Isi yang sebelumnya dibuang satu per satu ikut dipulihkan. Klik “Pindah ke Sampah” lagi. | tooltip |
| [Beri / Hapus Bintang · `clickerp.documents.folder` `action_toggle_favorite`](../../addons/clickerp_documents/views/folder_views.xml) | Rendah | Memberi atau melepas bintang untuk daftar favorit Anda. | Tidak mengubah data lain. | tooltip |
| [Terapkan · `clickerp.documents.pdf.wizard` `action_apply`](../../addons/clickerp_documents/wizard/wizard_views.xml) | Sedang | Memisah atau menggabung PDF menjadi dokumen baru. | Bila “hapus asli” dicentang, dokumen aslinya pindah ke sampah. Buang hasilnya, lalu pulihkan yang asli dari sampah. | tooltip |
| [Kirim Permintaan · `clickerp.documents.request.wizard` `action_request`](../../addons/clickerp_documents/wizard/wizard_views.xml) | Sedang | Membuat permintaan berkas untuk diunggah orang yang dipilih. | Ia mendapat tugas mengunggah berkasnya. Pindahkan permintaannya ke sampah. | tooltip |
| [Simpan · `clickerp.documents.settings` `action_save`](../../addons/clickerp_documents/views/folder_views.xml) | Sedang | Menyimpan lama dokumen disimpan di sampah. | Sampah yang lebih lama dari batas ini akan dihapus permanen. Ubah lagi angkanya sebelum pembersihan berikutnya. | tooltip |
| [Unggah · `clickerp.documents.upload.wizard` `action_upload`](../../addons/clickerp_documents/views/central_views.xml) | Sedang | Menyimpan berkas yang dipilih sebagai dokumen di folder tujuan. | Pindahkan dokumennya ke sampah. | tooltip |
| [Pulihkan · `clickerp.documents.version` `action_restore`](../../addons/clickerp_documents/views/document_views.xml) | Sedang | Menjadikan versi ini sebagai berkas dokumen saat ini. | Tercatat sebagai versi baru; versi lain tetap tersimpan. Pulihkan versi yang sebelumnya dari daftar versi. | dialog konfirmasi: “Ya, Pulihkan Versi” |

### clickerp_dropship

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Baru Dikirim · `clickerp.dropship.receive` `action_shipped`](../../addons/clickerp_dropship/views/views.xml) | Sedang | Mencatat nomor resi kiriman pemasok yang baru berangkat. | Sales diberi kabar di pesanannya. Simpan lagi dengan nomor resi yang benar. | tooltip |
| [Kirim Langsung · `sale.order` `action_direct_ship`](../../addons/clickerp_dropship/views/views.xml) | Sedang | Menandai barang yang stoknya kurang supaya dikirim pemasok langsung ke pelanggan. | Hapus centang kirim langsung di baris pesanan sebelum pesanan dikonfirmasi. | tooltip |

### clickerp_expense_ai

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Baca Struk · `hr.expense` `action_clickerp_read_receipt`](../../addons/clickerp_expense_ai/views/expense_views.xml) | Sedang | Membaca struk terlampir dan mengisikan hasilnya ke pengeluaran draf. | Beberapa struk sekaligus dibaca di latar belakang. Isiannya bisa Anda ubah selama masih draf. | tooltip |

### clickerp_field_service

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Buat Tugas · `clickerp.fsm.plan.task` `action_create_task`](../../addons/clickerp_field_service/wizard/plan_task_views.xml) | Sedang | Membuat tugas lapangan dari tiket ini dengan teknisi dan jadwalnya. | Teknisi yang dipilih mendapat tugas kunjungan. Lampiran tiket ikut disalin. Tugasnya bisa diubah atau dibatalkan di Layanan Lapangan. | tooltip |
| [Isi dari Templat · `project.task` `action_fill_worksheet`](../../addons/clickerp_field_service/views/task_views.xml) | Sedang | Menyiapkan lembar kerja dari templat proyeknya. | Isiannya bisa diubah selama tugas belum selesai. | tooltip |
| [Mulai Timer · `project.task` `action_fsm_timer_start`](../../addons/clickerp_field_service/views/task_views.xml) | Sedang | Mulai menghitung waktu kerja Anda di tugas ini. | Klik “Hentikan Timer” untuk menyudahinya. | tooltip |
| [Hentikan Timer · `project.task` `action_fsm_timer_stop`](../../addons/clickerp_field_service/views/task_views.xml) | Sedang | Menghentikan timer Anda dan menyimpan waktunya. | Bila proyeknya punya akun biaya, jam kerjanya dicatat sebagai biaya proyek. Klik “Mulai Timer” untuk melanjutkan; waktu yang sudah tersimpan tidak terhapus. | tooltip |
| [Jadwalkan di Planning · `project.task` `action_schedule_planning`](../../addons/clickerp_field_service/views/task_views.xml) | Sedang | Membuat jadwal di Planning untuk setiap pelaksana sesuai jadwal tugas ini. | Pelaksana yang sudah punya jadwal untuk tugas ini tidak dibuatkan lagi. Hapus jadwalnya di Planning bila keliru. | tooltip |

### clickerp_finance_control

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Minta Persetujuan / Minta Pengecualian · `account.move` `action_request_approval`](../../addons/clickerp_finance_control/views/move_views.xml) | Sedang | Mengajukan dokumen ini ke penyetuju; pada tagihan yang ditahan, meminta pengecualian bayar. | Untuk pengecualian, penyetuju melihat alasan ketidakcocokan tagihannya. Klik “Batalkan” di halaman permintaannya. | dialog konfirmasi: “Ya, Ajukan Pengecualian”, bila perlu |
| [`account.payment` `action_request_approval`](../../addons/clickerp_finance_control/action_info.py) | Sedang | Mengirim pembayaran ini ke penyetuju sebelum uangnya boleh keluar. | Pembayaran yang disetujui lewat batch diajukan bersama batch-nya. Batalkan permintaannya lewat “Batalkan” di halaman persetujuan. | tooltip |

### clickerp_hcm

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Catat Kembali · `hcm.asset.handover` `action_return`](../../addons/clickerp_hcm/views/asset_views.xml) | Sedang | Mencatat aset ini sudah dikembalikan, atau hilang bila kondisinya Hilang. | Aset tidak lagi tercatat dipegang karyawan ini. Tidak bisa dibatalkan. Buat serah terima baru bila asetnya masih dipegang. | tooltip |
| [Tolak · `hcm.bank.change` `action_reject`](../../addons/clickerp_hcm/views/bank_change_views.xml) | Sedang | Menolak perubahan rekening ini dengan alasan yang sudah ditulis. | Rekening lama tetap dipakai. Karyawan dan pengaju yang punya akun diberi tahu alasannya. Tidak bisa dibuka lagi. Ajukan perubahan baru. | tooltip |
| [Ajukan · `hcm.bank.change` `action_submit`](../../addons/clickerp_hcm/views/bank_change_views.xml) | Sedang | Mengajukan perubahan rekening gaji ini. | Bila persetujuan orang kedua tidak diwajibkan, rekeningnya langsung berlaku. Bila diwajibkan, penyetuju mendapat tugas memeriksanya. Tidak bisa ditarik. Bila keliru, minta ditolak atau ajukan perubahan baru. | tooltip |
| [Buka Berkas · `hcm.document` `action_open_medical`](../../addons/clickerp_hcm/views/document_views.xml) | Rendah | Mengunduh berkas ini; pembukaan dokumen medis dicatat di riwayat akses. | Tidak mengubah data lain. | tooltip |
| [Perbarui · `hcm.document` `action_renew`](../../addons/clickerp_hcm/views/document_views.xml) | Sedang | Membuat versi baru dokumen ini untuk perpanjangan. | Versi lama tetap tersimpan dengan status Diganti. Tidak ada tombol untuk kembali ke versi lama. Isi versi barunya dengan benar. | tooltip |
| [Batalkan · `hcm.offboarding` `action_cancel`](../../addons/clickerp_hcm/views/offboarding_views.xml) | Sedang | Membatalkan rencana keluar karyawan ini. | Jadwal keluarnya dan batas kembali asetnya dihapus. Pekerjaan yang sudah dialihkan tidak dikembalikan. Hitungan hak akhirnya, bila ada, ikut dibatalkan. Tidak bisa diaktifkan lagi. Buat proses keluar baru. | dialog konfirmasi: “Ya, Batalkan Rencana Keluar” |
| [Pindai Ulang · `hcm.offboarding` `action_scan`](../../addons/clickerp_hcm/views/offboarding_views.xml) | Rendah | Menghitung ulang pekerjaan yang masih atas nama karyawan ini. | Keputusan dan penerima yang sudah dipilih tetap tersimpan. | tooltip |
| [Biarkan · `hcm.offboarding.impact` `action_keep`](../../addons/clickerp_hcm/views/offboarding_views.xml) | Sedang | Menandai pekerjaan di baris ini dibiarkan atas nama karyawan yang keluar. | Tidak ada tombol untuk mengubah keputusan ini. | tooltip |
| [Alihkan · `hcm.offboarding.impact` `action_transfer`](../../addons/clickerp_hcm/views/offboarding_views.xml) | Sedang | Mengalihkan pekerjaan di baris ini kepada penerimanya. | Penerima yang punya akun aktif mendapat tugas berisi ringkasannya. Tidak ada tombol untuk mengembalikannya. Atur lagi di datanya masing-masing. | tooltip |
| [Selesaikan · `hcm.onboarding` `action_finish`](../../addons/clickerp_hcm/views/onboarding_views.xml) | Sedang | Menyelesaikan proses masuk kerja ini setelah semua langkahnya beres. | Bila karyawan tetap dan masa percobaan dipakai, tanggal akhirnya diisi bila masih kosong. Klik “Buka Lagi”. | tooltip |
| [Buka Lagi · `hcm.onboarding` `action_reopen`](../../addons/clickerp_hcm/views/onboarding_views.xml) | Sedang | Membuka lagi proses masuk kerja yang sudah selesai atau dibatalkan. | Klik “Selesaikan” atau “Batalkan”. | tooltip |
| [Tandai Selesai · `hcm.onboarding.line` `action_done`](../../addons/clickerp_hcm/views/onboarding_views.xml) | Sedang | Menandai langkah ini sudah dikerjakan, atas nama Anda. | Klik “Urungkan”. | tooltip |
| [Urungkan · `hcm.onboarding.line` `action_undo`](../../addons/clickerp_hcm/views/onboarding_views.xml) | Sedang | Menghapus tanda selesai atau dilewati pada langkah ini. | Klik “Tandai Selesai” lagi. | tooltip |
| [Simpan · `hcm.pay.setup` `action_save`](../../addons/clickerp_hcm/views/pay_ready_views.xml) | Sedang | Menyimpan data gaji karyawan yang diisi di jendela ini. | Bila rekeningnya diisi, perubahan rekening diajukan. Ubah lagi dari data karyawan. | tooltip |
| [`hr.employee` `action_hcm_onboarding`](../../addons/clickerp_hcm/views/employee_views.xml) | Rendah | Membuka daftar langkah masuk kerja karyawan ini; daftarnya dibuat bila belum ada. | Tidak mengubah data lain. | tooltip |
| [`hr.employee` `action_send_invitation`](../../addons/clickerp_hcm/action_info.py) | Sedang | Membuat akun untuk karyawan ini bila belum ada, lalu mengirim undangan masuk ke emailnya. | Undangannya tidak bisa ditarik. Arsipkan akunnya bila tidak jadi dipakai. | tooltip |

### clickerp_hcm_commission

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Pastikan · `hcm.commission.entry` `action_confirm_cost`](../../addons/clickerp_hcm_commission/views/period_views.xml) | Sedang | Memastikan dasar komisi menurut Keuangan, lalu menghitung ulang komisinya. | Tidak ada tombol untuk membatalkannya. Selisihnya bisa dicatat sebagai penyesuaian. | tooltip |
| [Tidak Berkomisi · `hcm.commission.gap` `action_exempt`](../../addons/clickerp_hcm_commission/views/gap_views.xml) | Sedang | Menandai penjual ini tidak berkomisi, untuk bulan ini dan seterusnya. | Barisnya hilang dari periode yang masih draf. Cabut tandanya di Kebijakan SDM, tab Komisi. | tooltip |
| [Hitung Ulang · `hcm.commission.period` `action_compute`](../../addons/clickerp_hcm_commission/views/period_views.xml) | Sedang | Menghitung ulang komisi periode ini dari data terbaru. | Yang sudah dipastikan Keuangan tidak ditanyakan lagi selama fakturnya sama. Betulkan datanya, lalu hitung ulang lagi. | tooltip |
| [Kirim untuk Diperiksa · `hcm.commission.period` `action_submit`](../../addons/clickerp_hcm_commission/views/period_views.xml) | Sedang | Menghitung ulang komisi bulan ini, lalu mengirimnya untuk diperiksa. | Yang berhak menyetujui mendapat tugas memeriksa. Klik “Tarik untuk Diperbaiki” sebelum dikunci. | tooltip |
| [Tarik untuk Diperbaiki · `hcm.commission.period` `action_withdraw`](../../addons/clickerp_hcm_commission/views/period_views.xml) | Sedang | Menarik periode komisi ke draf supaya bisa diperbaiki. | Klik “Kirim untuk Diperiksa” lagi. | tooltip |

### clickerp_hcm_growth

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Terima Perubahan · `hcm.manpower.request` `action_adjust_accept`](../../addons/clickerp_hcm_growth/views/manpower_views.xml) | Sedang | Menerima perubahan dari penyetuju, sehingga pengajuan ini disetujui. | Yang berlaku adalah isi yang disetujui, bukan yang semula Anda minta. Sesudah diterima, pengajuannya disetujui dan tidak bisa ditolak lagi dari sini. Ajukan yang baru bila perlu. | tooltip |
| [Tolak · `hcm.manpower.request` `action_reject`](../../addons/clickerp_hcm_growth/views/manpower_views.xml) | Sedang | Menolak permintaan ini dengan alasan yang sudah ditulis. | Tidak bisa dibuka lagi. Buat permintaan baru. | tooltip |
| [Ajukan · `hcm.manpower.request` `action_submit`](../../addons/clickerp_hcm_growth/views/manpower_views.xml) | Sedang | Mengajukan permintaan tambahan orang ini. | Yang berhak menyetujui mendapat tugas. Pengaju bisa klik “Tarik Kembali” selama belum diputuskan. | tooltip |
| [Tarik Kembali · `hcm.manpower.request` `action_withdraw`](../../addons/clickerp_hcm_growth/views/manpower_views.xml) | Sedang | Menarik permintaan kembali ke draf. | Klik “Ajukan” lagi. | tooltip |
| [Simpan · `hcm.review.calibrate` `action_apply`](../../addons/clickerp_hcm_growth/views/review_views.xml) | Sedang | Menyimpan nilai yang disesuaikan beserta alasan dan nama Anda. | Sesuaikan lagi selama penilaiannya masih berjalan. | tooltip |
| [Batalkan · `hcm.training` `action_cancel`](../../addons/clickerp_hcm_growth/views/training_views.xml) | Sedang | Membatalkan pelatihan ini. | Klik “Rencanakan” lagi. | tooltip |
| [Selesai · `hcm.training` `action_done`](../../addons/clickerp_hcm_growth/views/training_views.xml) | Sedang | Menyelesaikan pelatihan dan mencatat hasil peserta yang lulus. | Riwayat karyawan yang lulus ditambah pelatihan ini. Bila pelatihan menyebut keahlian dan tingkatnya, keahlian peserta lulus diperbarui. Tidak ada tombol untuk membukanya lagi. | tooltip |
| [Rencanakan · `hcm.training` `action_plan`](../../addons/clickerp_hcm_growth/views/training_views.xml) | Sedang | Menetapkan pelatihan ini sebagai direncanakan. | Klik “Batalkan”. | tooltip |
| [Tandai Sudah Ditinjau · `hcm.workload.signal` `action_done`](../../addons/clickerp_hcm_growth/views/workload_views.xml) | Sedang | Menandai sinyal beban kerja ini sudah ditinjau, atas nama Anda. | Tidak ada tombol untuk mencabut tanda ini. | tooltip |
| [Minta Atasan Meninjau · `hcm.workload.signal` `action_tell_manager`](../../addons/clickerp_hcm_growth/views/workload_views.xml) | Sedang | Meminta atasan karyawan meninjau beban kerjanya. | Atasan mendapat tugas bertenggat tiga hari. Sinyal ini ditandai sudah ditangani. Tidak ada tombol untuk menariknya. | tooltip |
| [Perbarui Angka · `hr.appraisal` `action_hcm_refresh`](../../addons/clickerp_hcm_growth/views/review_views.xml) | Rendah | Membaca ulang angka indikator; nilai yang diisi orang tidak ditimpa. | Tidak mengubah data lain. | tooltip |

### clickerp_hcm_insight

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Lewati · `hcm.brief.item` `action_dismiss`](../../addons/clickerp_hcm_insight/views/brief_views.xml) | Sedang | Melewati hal ini atas nama Anda. | Klik “Saya Kerjakan” bila ternyata perlu dikerjakan. | tooltip |
| [Selesai · `hcm.brief.item` `action_done`](../../addons/clickerp_hcm_insight/views/brief_views.xml) | Sedang | Menandai hal ini selesai atas nama Anda. | Tidak ada tombol untuk mengembalikannya ke daftar yang dikerjakan. | tooltip |
| [Saya Kerjakan · `hcm.brief.item` `action_take`](../../addons/clickerp_hcm_insight/views/brief_views.xml) | Sedang | Mengambil hal ini sebagai pekerjaan Anda. | Klik “Selesai” atau “Lewati” sesudahnya. | tooltip |
| [Buka Survei · `hcm.pulse` `action_open`](../../addons/clickerp_hcm_insight/views/pulse_views.xml) | Sedang | Membuka survei dan menetapkan siapa saja yang diundang mengisi. | Kelompok peserta ditetapkan sekali di awal. Tidak bisa kembali ke draf. Survei yang dibuka hanya bisa ditutup. | tooltip |
| [Draf Ringkasan · `hcm.pulse` `action_summarize_comments`](../../addons/clickerp_hcm_insight/views/pulse_views.xml) | Sedang | Membuat draf ringkasan komentar dengan AI dan menyimpannya di survei. | Ringkasan sebelumnya tertimpa. Ubah teks ringkasannya sendiri. | tooltip |
| [Setujui · `hcm.scenario` `action_approve`](../../addons/clickerp_hcm_insight/views/scenario_views.xml) | Sedang | Menyetujui arah perubahan di simulasi ini. | Data karyawan tidak berubah; pelaksanaannya lewat dokumen masing-masing. Tidak bisa dibatalkan. | tooltip |
| [Siapkan Permintaan · `hcm.scenario` `action_manpower`](../../addons/clickerp_hcm_insight/views/scenario_views.xml) | Sedang | Membuat draf permintaan tambahan orang dari simulasi yang disetujui. | Satu draf per baris tambah orang; diklik lagi tidak menggandakan. Hapus drafnya sebelum diajukan. | tooltip |
| [Tolak · `hcm.scenario` `action_reject`](../../addons/clickerp_hcm_insight/views/scenario_views.xml) | Sedang | Menolak simulasi ini dengan alasan yang sudah ditulis. | Tidak bisa dibuka lagi. Buat salinannya untuk diajukan ulang. | tooltip |
| [Ajukan · `hcm.scenario` `action_submit`](../../addons/clickerp_hcm_insight/views/scenario_views.xml) | Sedang | Mengajukan simulasi ini dan membekukan angkanya untuk diputuskan. | Yang berhak menyetujui mendapat tugas. Tidak bisa ditarik. Buat salinannya bila perlu diubah. | tooltip |

### clickerp_hcm_payroll

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan dan Bayarkan · `hcm.advance.account` `action_apply`](../../addons/clickerp_hcm_payroll/views/advance_views.xml) | Sedang | Menyimpan kas dan akun kasbon untuk seterusnya, lalu membuka pembayarannya. | Bila akunnya dikosongkan, akun Piutang Kasbon Karyawan baru dibuat. Draf pembayaran dibuat. Kas dan akunnya bisa diganti di Kebijakan SDM. | tooltip |
| [Terima Perubahan · `hcm.cash.advance` `action_adjust_accept`](../../addons/clickerp_hcm_payroll/views/advance_views.xml) | Sedang | Menerima perubahan dari penyetuju, sehingga pengajuan ini disetujui. | Yang berlaku adalah isi yang disetujui, bukan yang semula Anda minta. Sesudah diterima, pengajuannya disetujui dan tidak bisa ditolak lagi dari sini. Ajukan yang baru bila perlu. | tooltip |
| [Potong Semua Sisanya · `hcm.cash.advance` `action_deduct_all`](../../addons/clickerp_hcm_payroll/views/advance_views.xml) | Sedang | Memajukan semua cicilan yang belum terpotong supaya ikut slip gaji berikutnya. | Tidak ada tombol untuk membagi ulang cicilannya. | dialog konfirmasi: “Ya, Potong Semua Sisanya” |
| [Bayarkan · `hcm.cash.advance` `action_pay`](../../addons/clickerp_hcm_payroll/views/advance_views.xml) | Sedang | Membuka pembayaran kasbon, atau isian kas dan akunnya bila belum diatur. | Draf pembayaran dibuat bila belum ada. Uang baru tercatat keluar setelah pembayarannya dikonfirmasi. Batalkan draf pembayarannya. | tooltip |
| [Tolak · `hcm.cash.advance` `action_reject`](../../addons/clickerp_hcm_payroll/views/advance_views.xml) | Sedang | Menolak kasbon ini dengan alasan yang sudah ditulis. | Karyawan yang punya akun dikirimi alasannya. Tidak bisa dibuka lagi. Ajukan kasbon baru. | tooltip |
| [Catat Pelunasan · `hcm.cash.advance` `action_settle`](../../addons/clickerp_hcm_payroll/views/advance_views.xml) | Sedang | Menyiapkan draf penerimaan untuk sisa kasbon yang dilunasi di luar gaji. | Sisa kasbon baru berkurang setelah pembayarannya dikonfirmasi. Batalkan draf pembayarannya. | tooltip |
| [Ajukan · `hcm.cash.advance` `action_submit`](../../addons/clickerp_hcm_payroll/views/advance_views.xml) | Sedang | Mengajukan kasbon ini untuk diputuskan. | Yang berhak menyetujui mendapat tugas. Klik “Tarik ke Draf” selama belum diputuskan. | tooltip |
| [Tarik ke Draf · `hcm.cash.advance` `action_withdraw`](../../addons/clickerp_hcm_payroll/views/advance_views.xml) | Sedang | Menarik kasbon yang belum diputuskan kembali ke draf. | Klik “Ajukan” lagi. | tooltip |
| [Sudah Disetor · `hcm.deposit` `action_mark_deposited`](../../addons/clickerp_hcm_payroll/views/deposit_views.xml) | Sedang | Mencatat setoran ini sudah disetor, memakai nomor bukti yang diisi. | Tugas pengingatnya ditutup. Klik “Batalkan Tanda Setor”. | tooltip |
| [Batalkan Tanda Setor · `hcm.deposit` `action_unmark`](../../addons/clickerp_hcm_payroll/views/deposit_views.xml) | Sedang | Mencabut tanda setor manual; setoran dihitung lagi dari pembukuan. | Bila pembayarannya tidak dibukukan, setoran kembali dianggap belum disetor. Klik “Sudah Disetor” lagi. | dialog konfirmasi: “Ya, Batalkan Tanda Setor” |
| [Terima / Terima Penjelasannya · `hcm.payroll.finding` `action_accept`](../../addons/clickerp_hcm_payroll/views/finding_views.xml) | Sedang | Menerima penjelasan atas kejanggalan ini. | Klik “Buka Lagi” selama slipnya belum dikunci. | tooltip |
| [Buka Lagi · `hcm.payroll.finding` `action_reopen`](../../addons/clickerp_hcm_payroll/views/finding_views.xml) | Sedang | Membuka lagi kejanggalan yang penjelasannya sudah diterima. | Klik “Terima” lagi. | tooltip |
| [Terima Perubahan · `hr.expense` `action_adjust_accept`](../../addons/clickerp_hcm_payroll/views/expense_views.xml) | Sedang | Menerima perubahan dari penyetuju, sehingga pengajuan ini disetujui. | Yang berlaku adalah isi yang disetujui, bukan yang semula Anda minta. Sesudah diterima, pengajuannya disetujui dan tidak bisa ditolak lagi dari sini. Ajukan yang baru bila perlu. | tooltip |
| [Cari Kejanggalan · `hr.payslip` `action_find`](../../addons/clickerp_hcm_payroll/views/payslip_views.xml) | Rendah | Memeriksa ulang slip draf dan memperbarui daftar kejanggalannya. | Tidak mengubah data lain. | tooltip |
| [Kirim untuk Diperiksa · `hr.payslip` `action_send_review`](../../addons/clickerp_hcm_payroll/views/payslip_views.xml) | Sedang | Menghitung yang belum dihitung, mencari kejanggalan, lalu mengirim gaji untuk diperiksa. | Bila masih ada yang menghalangi, gajinya tidak dikirim dan daftar masalahnya dibuka. Yang berhak menyetujui mendapat tugas memeriksa. Klik “Tarik untuk Diperbaiki” sebelum dikunci. | tooltip |
| [Tarik untuk Diperbaiki · `hr.payslip` `action_withdraw`](../../addons/clickerp_hcm_payroll/views/payslip_views.xml) | Sedang | Menarik gaji dari pemeriksaan supaya bisa diperbaiki. | Persetujuan yang sudah diberikan dihapus. Klik “Kirim untuk Diperiksa” lagi. | tooltip |
| [Cari Kejanggalan · `hr.payslip.run` `action_find`](../../addons/clickerp_hcm_payroll/views/payslip_run_views.xml) | Rendah | Memeriksa ulang slip draf dan memperbarui daftar kejanggalannya. | Tidak mengubah data lain. | tooltip |
| [Kirim untuk Diperiksa · `hr.payslip.run` `action_send_review`](../../addons/clickerp_hcm_payroll/views/payslip_run_views.xml) | Sedang | Menghitung yang belum dihitung, mencari kejanggalan, lalu mengirim gaji untuk diperiksa. | Bila masih ada yang menghalangi, gajinya tidak dikirim dan daftar masalahnya dibuka. Yang berhak menyetujui mendapat tugas memeriksa. Klik “Tarik untuk Diperbaiki” sebelum dikunci. | tooltip |
| [Tarik untuk Diperbaiki · `hr.payslip.run` `action_withdraw`](../../addons/clickerp_hcm_payroll/views/payslip_run_views.xml) | Sedang | Menarik gaji dari pemeriksaan supaya bisa diperbaiki. | Persetujuan yang sudah diberikan dihapus. Klik “Kirim untuk Diperiksa” lagi. | tooltip |
| [Tandai Sudah Diperiksa · `hr.rule.parameter.value` `action_verify`](../../addons/clickerp_hcm_payroll/views/regulation_views.xml) | Sedang | Menyatakan atas nama Anda bahwa angka ini cocok dengan sumber resminya. | Dicatat di riwayat akses. Tidak ada tombol untuk mencabutnya. Tandanya hilang bila angka atau tanggal berlakunya diubah. | tooltip |

### clickerp_hcm_recruit

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan yang Sudah Dibaca · `hcm.ai.draft` `action_use`](../../addons/clickerp_hcm_recruit/views/draft_views.xml) | Sedang | Menyimpan draf AI yang sudah Anda baca ke data pelamar atau jabatan. | Ringkasan CV ditambahkan ke catatan; uraian jabatan dan pertanyaan mengganti isi lama. Ubah isinya langsung di datanya. Isi lama yang tergantikan tidak disimpan di sini. | tooltip |
| [Kirim Penilaian · `hcm.interview.scorecard` `action_submit`](../../addons/clickerp_hcm_recruit/views/scorecard_views.xml) | Sedang | Mengirim penilaian wawancara Anda. | Tidak ada tombol untuk menariknya. | tooltip |
| [Draf Ringkasan CV · `hr.applicant` `action_hcm_read_cv`](../../addons/clickerp_hcm_recruit/views/applicant_views.xml) | Rendah | Membuat draf ringkasan CV dengan layanan AI; data pribadi dibuang sebelum dikirim. | Draf belum masuk ke lamaran sebelum Anda menyimpannya. | tooltip |
| [Isi Lembar Wawancara · `hr.applicant` `action_hcm_score`](../../addons/clickerp_hcm_recruit/views/applicant_views.xml) | Rendah | Membuka lembar wawancara Anda untuk pelamar ini; dibuat bila belum ada. | Tidak mengubah data lain. | tooltip |
| [Draf Uraian Jabatan · `hr.job` `action_hcm_draft_description`](../../addons/clickerp_hcm_recruit/views/job_views.xml) | Rendah | Membuat draf uraian jabatan dengan layanan AI untuk Anda periksa. | Tidak mengubah data lain. | tooltip |
| [Draf Pertanyaan · `hr.job` `action_hcm_draft_questions`](../../addons/clickerp_hcm_recruit/views/job_views.xml) | Rendah | Membuat draf pertanyaan wawancara dengan layanan AI untuk Anda periksa. | Tidak mengubah data lain. | tooltip |

### clickerp_hcm_severance

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Hitung Hak Akhir / Hak Akhir · `hcm.offboarding` `action_severance`](../../addons/clickerp_hcm_severance/views/severance_views.xml) | Rendah | Membuka hitungan hak akhir karyawan ini; dibuat dan diisi bila belum ada. | Tidak mengubah data lain. | tooltip |
| [Hitung Ulang · `hcm.severance` `action_recompute`](../../addons/clickerp_hcm_severance/views/severance_views.xml) | Sedang | Membaca ulang upah, masa kerja, dan sisa cuti, lalu menghitung lagi. | Isian tangan selain uang pisah, ongkos pulang, dan hak lain kembali ke data. Tidak ada tombol untuk kembali ke isian sebelumnya. | dialog konfirmasi: “Ya, Hitung Ulang Hak Akhir” |
| [Ajukan · `hcm.severance` `action_submit`](../../addons/clickerp_hcm_severance/views/severance_views.xml) | Sedang | Mengajukan hitungan hak akhir ini untuk disetujui. | Hitungannya tidak bisa diubah selama menunggu. Bila disetujui, draf tagihan untuk Keuangan dibuat. Batalkan permintaan persetujuannya selama belum disetujui. | tooltip |

### clickerp_hcm_time

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Terima Perubahan · `hcm.attendance.correction` `action_adjust_accept`](../../addons/clickerp_hcm_time/views/correction_views.xml) | Sedang | Menerima perubahan dari penyetuju, sehingga pengajuan ini disetujui. | Yang berlaku adalah isi yang disetujui, bukan yang semula Anda minta. Sesudah diterima, pengajuannya disetujui dan tidak bisa ditolak lagi dari sini. Ajukan yang baru bila perlu. | tooltip |
| [Setujui / Setujui dengan Perubahan · `hcm.attendance.correction` `action_approve`](../../addons/clickerp_hcm_time/views/correction_views.xml) | Sedang | Menyetujui koreksi dan mengganti absensi hari itu dengan jam yang disetujui. | Catatan absensi hari itu menjadi satu. Slip draf yang terdampak ditandai perlu dihitung ulang. Tidak bisa dibatalkan. Ajukan koreksi baru bila jamnya keliru. | tooltip |
| [Tolak · `hcm.attendance.correction` `action_refuse`](../../addons/clickerp_hcm_time/views/correction_views.xml) | Sedang | Menolak koreksi absen ini dengan alasan yang sudah ditulis. | Absensinya tidak berubah. Pengaju bisa klik “Tarik ke Draf”, lalu mengajukan lagi. | tooltip |
| [Tarik ke Draf · `hcm.attendance.correction` `action_reset`](../../addons/clickerp_hcm_time/views/correction_views.xml) | Sedang | Menarik koreksi kembali ke draf supaya bisa diubah. | Klik “Ajukan” lagi. | tooltip |
| [Ajukan · `hcm.attendance.correction` `action_submit`](../../addons/clickerp_hcm_time/views/correction_views.xml) | Sedang | Mengajukan koreksi absen ini untuk diputuskan. | Penyetujunya mendapat tugas, bila sudah ditentukan. Klik “Tarik ke Draf” selama belum disetujui. | tooltip |
| [Periksa Ulang · `hcm.attendance.import` `action_check`](../../addons/clickerp_hcm_time/views/import_views.xml) | Rendah | Membaca ulang berkas dan memperbarui daftar barisnya tanpa memasukkan apa pun. | Tidak mengubah data lain. | tooltip |
| [Masukkan ke Absensi · `hcm.attendance.import` `action_import`](../../addons/clickerp_hcm_time/views/import_views.xml) | Sedang | Memasukkan baris yang siap dari berkas ini ke Absensi. | Absen masuk yang belum punya jam keluar dilengkapi. Baris yang sudah tercatat atau bermasalah tidak dimasukkan. Tidak ada tombol untuk membatalkan sekaligus. Betulkan lewat koreksi absensi. | tooltip |
| [Biarkan · `hcm.attendance.issue` `action_ignore`](../../addons/clickerp_hcm_time/views/issue_views.xml) | Sedang | Menandai masalah absensi ini dibiarkan. | Klik “Buka Lagi”. | tooltip |
| [Buka Lagi · `hcm.attendance.issue` `action_reopen`](../../addons/clickerp_hcm_time/views/issue_views.xml) | Sedang | Membuka lagi masalah absensi yang sebelumnya dibiarkan. | Klik “Biarkan”. | tooltip |
| [Simpan · `hcm.leave.document` `action_save`](../../addons/clickerp_hcm_time/views/leave_document_views.xml) | Sedang | Menambahkan berkas ini ke pengajuan cuti. | Tidak ada tombol untuk menariknya dari jendela ini. | tooltip |
| [Beri Hak Cuti Tahun Ini · `hcm.policy` `action_give_annual`](../../addons/clickerp_hcm_time/views/policy_views.xml) | Sedang | Memberi hak cuti tahun ini kepada karyawan yang berhak dan belum mendapatnya. | Karyawan tanpa tanggal mulai kontrak dilewati. Yang sudah mendapatnya tidak diberi dua kali. Tidak ada tombol untuk menariknya sekaligus. Hak cuti diatur per karyawan. | tooltip |
| [Terima Perubahan · `hr.leave` `action_adjust_accept`](../../addons/clickerp_hcm_time/views/adjust_views.xml) | Sedang | Menerima perubahan dari penyetuju, sehingga pengajuan ini disetujui. | Yang berlaku adalah isi yang disetujui, bukan yang semula Anda minta. Sesudah diterima, pengajuannya disetujui dan tidak bisa ditolak lagi dari sini. Ajukan yang baru bila perlu. | tooltip |
| [Setujui dengan Perubahan · `hr.leave` `action_approve`](../../addons/clickerp_hcm_time/views/adjust_views.xml) | Sedang | Menyetujui permintaan cuti. | Bila jenis cutinya butuh dua persetujuan, persetujuan pertama belum mengesahkannya. Saat disahkan, waktunya tercatat tidak bekerja. Klik “Tolak” atau “Kembali ke Persetujuan” bila Anda berhak. | tooltip |
| [Berkas Tidak Diperlukan · `hr.leave` `action_hcm_waive_document`](../../addons/clickerp_hcm_time/views/leave_document_views.xml) | Sedang | Menandai cuti ini tidak perlu berkas pendukung. | Tidak ada tombol untuk membatalkan tanda ini. | tooltip |
| [Terima Perubahan · `hr.overtime.request` `action_adjust_accept`](../../addons/clickerp_hcm_time/views/adjust_views.xml) | Sedang | Menerima perubahan dari penyetuju, sehingga pengajuan ini disetujui. | Yang berlaku adalah isi yang disetujui, bukan yang semula Anda minta. Sesudah diterima, pengajuannya disetujui dan tidak bisa ditolak lagi dari sini. Ajukan yang baru bila perlu. | tooltip |
| [Setujui dengan Perubahan / Setujui · `hr.overtime.request` `action_approve`](../../addons/clickerp_hcm_time/views/adjust_views.xml) | Sedang | Menyetujui lembur ini supaya bisa dihitung dalam gaji. | Karyawan yang punya akun diberi tahu. Slip draf yang terdampak ditandai perlu dihitung ulang. Klik “Kembalikan ke Draf” selama lemburnya belum masuk slip gaji. | tooltip |

### clickerp_helpdesk

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Klasifikasi AI · `clickerp.helpdesk.ticket` `action_ai_classify`](../../addons/clickerp_helpdesk/views/ticket_views.xml) | Sedang | Mengisi label, tipe, dan prioritas tiket dari isi tiketnya. | Tipe dan prioritas yang sudah Anda isi tidak ditimpa. Bila AI sudah diatur, isi tiket dikirim ke layanan AI; bila belum, dipakai kata yang tertulis di tiket. Ubah lagi label, tipe, atau prioritasnya di formulir. | tooltip |
| [Draf Balasan AI · `clickerp.helpdesk.ticket` `action_ai_draft_reply`](../../addons/clickerp_helpdesk/views/ticket_views.xml) | Sedang | Meminta AI menulis draf balasan sebagai catatan internal. Belum dikirim ke pelanggan. | Isi tiket dikirim ke layanan AI. Drafnya boleh diabaikan; pelanggan tidak melihatnya. | tooltip |
| [Jadikan Peluang · `clickerp.helpdesk.ticket` `action_convert_to_lead`](../../addons/clickerp_helpdesk/views/ticket_views.xml) | Sedang | Membuat peluang penjualan dari tiket ini, lalu mengarsipkan tiketnya. | Tiketnya bisa dikembalikan lewat menu Aksi (batal arsip); peluangnya tetap ada. | tooltip |
| [Terapkan Preset · `clickerp.helpdesk.ticket` `action_zf_apply_preset`](../../addons/clickerp_helpdesk/views/ticket_views.xml) | Sedang | Mengisi kolom yang masih kosong dari preset yang cocok. | Isian yang sudah Anda tulis tidak diubah. Ubah lagi isiannya. | tooltip |
| [Simpan sebagai Preset · `clickerp.helpdesk.ticket` `action_zf_save_preset`](../../addons/clickerp_helpdesk/views/ticket_views.xml) | Sedang | Menyimpan isian dokumen ini sebagai preset untuk dipakai lagi. | Ubah atau hapus presetnya di daftar Preset Isian. | tooltip |

### clickerp_helpdesk_repair

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Kirim ke Gudang · `clickerp.repair.request` `action_confirm`](../../addons/clickerp_helpdesk_repair/wizard/request_views.xml) | Sedang | Membuat order perbaikan dari tiket ini untuk dikerjakan Gudang. | Lampiran tiketnya ikut disalin. Bila tiketnya sudah punya perbaikan yang masih berjalan, perbaikan itu yang dibuka. Bila aturan garansi meminta keputusan Manajer Layanan, perbaikannya tercatat berbayar sampai diputuskan. Gudang bisa membatalkan order perbaikannya. | tooltip |
| [Simpan Perubahan · `clickerp.repair.warranty` `action_confirm`](../../addons/clickerp_helpdesk_repair/wizard/request_views.xml) | Sedang | Menyimpan keputusan apakah perbaikan ini ditanggung garansi, dengan alasannya. | Harga di penawaran perbaikannya bisa ikut berubah. Alasannya dicatat di riwayat. Ubah lagi lewat “Ubah Garansi Perbaikan” selama perbaikannya belum ditutup. | tooltip |
| [Minta Penawaran · `repair.order` `action_request_quote`](../../addons/clickerp_helpdesk_repair/views/repair_views.xml) | Sedang | Membuat draf penawaran untuk perbaikan ini dan menugaskannya ke Penjualan untuk diberi harga. | Orang Penjualan yang ditunjuk mendapat tugas di penawaran itu. Belum ada yang dikirim ke pelanggan. Penjualan bisa membatalkan penawarannya. | tooltip |

### clickerp_helpdesk_stock

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Pilih · `clickerp.helpdesk.delivered.line` `action_choose`](../../addons/clickerp_helpdesk_stock/wizard/delivered_views.xml) | Sedang | Mengisi tiket dengan barang dan nomor seri dari pengiriman ini. | Pilih lagi baris lain lewat “Pilih dari Pengiriman”. | tooltip |

### clickerp_insights

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Aktifkan · `clickerp.insight.rule` `action_activate`](../../addons/clickerp_insights/views/rule_views.xml) | Sedang | Memberlakukan aturan ini sehingga rekomendasinya mulai dibuat. | Aturan buatan sendiri harus lulus kasus ujinya, dan isinya disimpan sebagai versi. Klik “Jeda”. | tooltip |
| [Buat Contoh Uji · `clickerp.insight.rule` `action_make_tests`](../../addons/clickerp_insights/views/rule_views.xml) | Sedang | Membuat contoh uji yang memenuhi dan yang tidak memenuhi syarat, lalu menjalankannya. | Contoh uji bisa diubah atau dihapus. | tooltip |
| [Jeda · `clickerp.insight.rule` `action_pause`](../../addons/clickerp_insights/views/rule_views.xml) | Sedang | Menjeda aturan ini. | Rekomendasinya yang masih berjalan ditutup. Klik “Aktifkan”. | tooltip |
| [Hentikan · `clickerp.insight.rule` `action_retire`](../../addons/clickerp_insights/views/rule_views.xml) | Sedang | Menghentikan aturan ini dan menutup rekomendasinya. | Riwayatnya tetap ada. Klik “Aktifkan” untuk memberlakukannya lagi. | dialog konfirmasi: “Ya, Hentikan Aturan” |
| [Jalankan Uji · `clickerp.insight.rule` `action_run_tests`](../../addons/clickerp_insights/views/rule_views.xml) | Rendah | Menjalankan semua kasus uji aturan ini. | Tidak mengubah data lain. | tooltip |
| [Pakai Lagi · `clickerp.insight.rule.version` `action_restore`](../../addons/clickerp_insights/views/rule_views.xml) | Sedang | Menyalin isi versi ini ke formulir aturan. | Sasaran penerima dan kasus uji di formulir diganti. Belum berlaku sampai Anda menekan “Aktifkan”. Salin versi lain dengan “Pakai Lagi”. | dialog konfirmasi: “Ya, Salin Versi Ini” |

### clickerp_invoice_ai

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Digitalisasi Dokumen · `account.move` `action_clickerp_digitize`](../../addons/clickerp_invoice_ai/views/digitize_views.xml) | Sedang | Membaca lampiran tagihan dan mengisi bagian tagihan draf yang masih kosong. | Isian yang sudah ada tidak ditimpa. Isiannya bisa Anda ubah selama masih draf. | tooltip |

### clickerp_knowledge

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Arsipkan · `clickerp.knowledge.article` `action_archive_article`](../../addons/clickerp_knowledge/views/article_views.xml) | Sedang | Mengarsipkan artikel ini beserta semua artikel di bawahnya. | Klik “Pulihkan dari Arsip”. | tooltip |
| [Artikel Anak Baru · `clickerp.knowledge.article` `action_new_child`](../../addons/clickerp_knowledge/views/article_views.xml) | Sedang | Membuat artikel kosong di bawah artikel ini. | Pindahkan artikel barunya ke sampah. | tooltip |
| [Pulihkan dari Sampah · `clickerp.knowledge.article` `action_restore`](../../addons/clickerp_knowledge/views/article_views.xml) | Sedang | Mengeluarkan artikel ini beserta artikel di bawahnya dari sampah. | Klik “Pindah ke Sampah” lagi. | tooltip |
| [Simpan Versi · `clickerp.knowledge.article` `action_save_version`](../../addons/clickerp_knowledge/views/article_views.xml) | Rendah | Menyimpan salinan isi artikel saat ini ke riwayat versi. | Tidak mengubah data lain. | tooltip |
| [Favorit · `clickerp.knowledge.article` `action_toggle_favorite`](../../addons/clickerp_knowledge/views/article_views.xml) | Rendah | Menambah atau melepas artikel ini dari favorit Anda. | Tidak mengubah data lain. | tooltip |
| [Pulihkan dari Arsip · `clickerp.knowledge.article` `action_unarchive_article`](../../addons/clickerp_knowledge/views/article_views.xml) | Sedang | Mengeluarkan artikel ini beserta artikel di bawahnya dari arsip. | Klik “Arsipkan” lagi. | tooltip |
| [Pulihkan · `clickerp.knowledge.version` `action_restore`](../../addons/clickerp_knowledge/views/article_views.xml) | Sedang | Mengembalikan isi artikel ke versi ini. | Isi yang sekarang disimpan dulu sebagai versi. Pulihkan versi yang baru disimpan itu. | dialog konfirmasi: “Ya, Pulihkan Versi” |

### clickerp_l10n_id_tax

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Sudah Diganti / Sudah Dibatalkan · `account.move` `action_fp_done`](../../addons/clickerp_l10n_id_tax/views/fp_change_views.xml) | Sedang | Mencatat bahwa Faktur Pajaknya sudah diurus di Coretax dan melepas nomor lamanya. | Tidak ada tombol pembatalnya; nomor lamanya tetap tercatat di riwayat. | tooltip |
| [Instansi Pemerintah (02) / BUMN atau Pemungut Lain (03) · `account.move` `action_set_collector_code`](../../addons/clickerp_l10n_id_tax/views/inherit_views.xml) | Sedang | Mengganti kode transaksi Faktur Pajak menjadi kode pemungut PPN. | Kode yang sama diingat di pelanggannya, bila Anda berhak mengubah kontak. Ubah lagi Kode Transaksinya selama Faktur Pajaknya belum dibuat. | tooltip |
| [Isi Akun PPN dari Pajak l10n_id · `clickerp.tax.config` `action_autofill_ppn`](../../addons/clickerp_l10n_id_tax/views/tax_views.xml) | Sedang | Mengisi akun PPN yang masih kosong dari pengaturan pajak PPN. | Ubah akunnya langsung di halaman ini. | tooltip |
| [Isi Nomor yang Dicentang · `clickerp.tax.number.import` `action_apply`](../../addons/clickerp_l10n_id_tax/views/number_import_views.xml) | Sedang | Mengisikan nomor resmi ke dokumen pada baris yang dicentang. | Tanggal faktur pajak yang kosong ikut dilengkapi bila masanya belum ditutup. Klik “Batalkan Impor” selama masanya belum ditutup. | tooltip |
| [Cocokkan Ulang · `clickerp.tax.number.import` `action_reread`](../../addons/clickerp_l10n_id_tax/views/number_import_views.xml) | Rendah | Mencocokkan ulang berkas sesuai pilihan kolom; belum ada nomor yang diisi. | Tidak mengubah data lain. | tooltip |
| [Batalkan Impor · `clickerp.tax.number.import` `action_undo`](../../addons/clickerp_l10n_id_tax/views/number_import_views.xml) | Sedang | Mengosongkan lagi nomor yang diisi impor ini. | Nomor yang sudah diubah orang lain dibiarkan. Unggah berkasnya lagi untuk mengisi ulang. | dialog konfirmasi: “Ya, Kosongkan Nomor” |
| [Cocokkan · `clickerp.tax.number.import.start` `action_read`](../../addons/clickerp_l10n_id_tax/views/number_import_views.xml) | Rendah | Membaca berkas Coretax dan menampilkan hasil pencocokan; belum ada nomor yang diisi. | Tidak mengubah data lain. | tooltip |
| [Hitung Ulang dari Pembukuan · `clickerp.tax.vat.period` `action_compute`](../../addons/clickerp_l10n_id_tax/views/tax_views.xml) | Rendah | Menyusun ulang rekap masa ini dari dokumen yang sudah dibukukan. | Tidak mengubah data lain. | tooltip |
| [Terbitkan · `clickerp.tax.withholding` `action_issue`](../../addons/clickerp_l10n_id_tax/views/tax_views.xml) | Sedang | Memberi nomor pada bukti potong dan menandainya terbit. | Klik “Batalkan” bila keliru. | tooltip |

### clickerp_landed_cost

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Bagi ke Nilai Stok · `account.move` `button_create_landed_costs`](../../addons/clickerp_landed_cost/views/landed_cost_views.xml) | Sedang | Membuat draf biaya impor dari baris biaya di tagihan ini, untuk dibagi ke nilai stok. | Nilai stok baru berubah setelah biaya impornya dibukukan. Barangnya diambil dari penerimaan PO tagihan ini. Klik “Batalkan Draf” di biaya impornya. | tooltip |
| [Isi dari Analisis Biaya · `stock.landed.cost` `action_fill_estimate`](../../addons/clickerp_landed_cost/views/landed_cost_views.xml) | Sedang | Mengisi baris biaya dari Analisis Biaya yang sudah disetujui. | Baris perkiraan harus ditautkan ke tagihan atau jurnalnya sebelum dibukukan. Hapus barisnya selama masih draf. | tooltip |
| [Batalkan Draf · `stock.landed.cost` `button_cancel`](../../addons/clickerp_landed_cost/views/landed_cost_views.xml) | Sedang | Membatalkan biaya yang masih draf. Nilai stok tidak berubah. | Tidak bisa dibuka lagi. Buat biaya impor baru bila masih diperlukan. | tooltip |
| [Biaya Impor · `stock.picking` `action_landed_cost`](../../addons/clickerp_landed_cost/views/picking_views.xml) | Sedang | Membuka biaya impor penerimaan ini; bila belum ada, drafnya dibuat dari perkiraan. | Belum ada nilai stok yang berubah. Draf yang tidak dipakai bisa ditutup lewat “Batalkan Draf”. | tooltip |

### clickerp_login_security

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Ingatkan Dulu · `clickerp.login.policy` `action_preset_remind`](../../addons/clickerp_login_security/views/policy_views.xml) | Sedang | Mengingatkan peran sensitif menyiapkan kode masuk, tanpa menahan siapa pun. | Berlaku untuk peran sensitif seperti Administrator, direktur, keuangan, dan SDM. Layar mereka terkunci setelah tidak dipakai, dan kata sandi baru minimal 10 huruf. Ubah aturannya di layar ini. | dialog konfirmasi: “Ya, Mulai Ingatkan” |

### clickerp_market_project

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Tolak · `clickerp.market.handover` `action_reject`](../../addons/clickerp_market_project/views/handover_views.xml) | Sedang | Menolak pergantian PJ proyek ini. | PJ-nya tetap, dan pengajunya dikabari. Ajukan lagi lewat “Ganti PJ” di proyeknya. | tooltip |
| [Bukan · `clickerp.market.match` `action_other`](../../addons/clickerp_market_project/views/project_views.xml) | Sedang | Menandai dugaan kecocokan ini bukan proyek yang sama. | Tidak bisa dibuka lagi. | tooltip |
| [Mulai Pengembangan · `clickerp.market.project` `action_develop`](../../addons/clickerp_market_project/views/project_views.xml) | Sedang | Memajukan proyek ke tahap Pengembangan. | Tidak ada tombol untuk mundur ke tahap sebelumnya. | tooltip |
| [Mulai Pelaksanaan · `clickerp.market.project` `action_execute`](../../addons/clickerp_market_project/views/project_views.xml) | Sedang | Memajukan proyek ke tahap Pelaksanaan. | Tidak ada tombol untuk mundur ke tahap sebelumnya. | tooltip |
| [Perlu Bukti Tambahan · `clickerp.market.project` `action_need_more`](../../addons/clickerp_market_project/views/project_views.xml) | Sedang | Mengembalikan proyek untuk dilengkapi buktinya. | Pendaftar diberi tahu. Setelah dilengkapi, proyek bisa diajukan lagi. | tooltip |
| [Masuk Pengadaan · `clickerp.market.project` `action_procure`](../../addons/clickerp_market_project/views/project_views.xml) | Sedang | Memajukan proyek ke tahap Pengadaan. | Tidak ada tombol untuk mundur ke tahap sebelumnya. | tooltip |
| [Tolak · `clickerp.market.project` `action_reject`](../../addons/clickerp_market_project/views/project_views.xml) | Sedang | Menolak hasil pemeriksaan proyek. | Pendaftar diberi tahu. Proyek bisa diajukan lagi. | tooltip |
| [Buka Lagi · `clickerp.market.project` `action_reopen`](../../addons/clickerp_market_project/views/project_views.xml) | Sedang | Membuka lagi proyek yang batal atau ditidurkan untuk diperiksa ulang. | Proyek kembali ke tahap Terdaftar dan verifikasinya diulang. Penemunya tidak berubah. Klik “Batalkan” lagi. | tooltip |
| [Ajukan Pemeriksaan · `clickerp.market.project` `action_submit`](../../addons/clickerp_market_project/views/project_views.xml) | Sedang | Mengajukan proyek untuk diperiksa Manajer Penjualan. | Pemeriksa mendapat pengingat. Tidak ada tombol untuk menarik pengajuan; pemeriksa yang memutuskan. | tooltip |
| [Simpan · `clickerp.market.reason` `action_confirm`](../../addons/clickerp_market_project/wizard/wizard_views.xml) | Sedang | Menjalankan pembatalan, peniduran, atau ganti PJ proyek dengan alasan. | Alasannya dicatat di riwayat proyek. Proyek yang batal atau tidur bisa dibuka lewat “Buka Lagi”; PJ diganti lagi lewat “Ganti PJ”. | tooltip |
| [Simpan · `clickerp.market.winner` `action_confirm`](../../addons/clickerp_market_project/wizard/wizard_views.xml) | Sedang | Mencatat pemenang proyek dan memajukannya ke tahap Ada Pemenang. | Tidak ada tombol untuk menghapus tahapnya; catatan pemenang bisa diperbaiki di daftar pihaknya. | tooltip |
| [Jadikan Proyek Proyek Pasar · `crm.lead` `action_make_project`](../../addons/clickerp_market_project/views/link_views.xml) | Sedang | Membuat proyek pasar dari peluang ini dengan isian yang terbawa. | Bila sudah punya proyek, proyeknya hanya dibuka. Proyeknya bisa dibatalkan lewat “Batalkan” di halaman proyek. | tooltip |
| [Termasuk Proyek Itu · `crm.lead` `action_market_link`](../../addons/clickerp_market_project/views/link_views.xml) | Sedang | Menautkan permintaan ini ke proyek pasar yang diduga cocok. | PJ pelanggannya tidak berubah. Ubah atau kosongkan isian “Proyek Pasar”. | tooltip |
| [Bukan · `crm.lead` `action_market_other`](../../addons/clickerp_market_project/views/link_views.xml) | Sedang | Menandai bahwa permintaan ini bukan bagian dari proyek yang diduga. | Tidak bisa dibatalkan; proyek masih bisa dipilih sendiri di isian “Proyek Pasar”. | tooltip |
| [Termasuk Proyek Itu · `pi.inquiry` `action_market_link`](../../addons/clickerp_market_project/views/link_views.xml) | Sedang | Menautkan permintaan ini ke proyek pasar yang diduga cocok. | PJ pelanggannya tidak berubah. Ubah atau kosongkan isian “Proyek Pasar”. | tooltip |
| [Bukan · `pi.inquiry` `action_market_other`](../../addons/clickerp_market_project/views/link_views.xml) | Sedang | Menandai bahwa permintaan ini bukan bagian dari proyek yang diduga. | Tidak bisa dibatalkan; proyek masih bisa dipilih sendiri di isian “Proyek Pasar”. | tooltip |

### clickerp_marketing_automation

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Hentikan · `marketing.campaign` `action_stop`](../../addons/clickerp_marketing_automation/views/campaign_views.xml) | Sedang | Menghentikan kampanye dan membatalkan langkah yang masih terjadwal. | Pesan WhatsApp yang masih antre ikut dibatalkan. “Mulai” menjadwalkan lagi langkahnya, tetapi pesan WhatsApp yang sudah dibatalkan tidak diantrekan ulang. | tooltip |
| [Luncurkan · `marketing.campaign.test.wizard` `action_launch`](../../addons/clickerp_marketing_automation/wizard/wizard_views.xml) | Sedang | Mendaftarkan satu kontak sebagai peserta uji kampanye. | Langkah uji yang dijalankan bisa benar-benar terkirim ke kontak itu. Pakai kontak percobaan; pesan yang terkirim tidak bisa ditarik. | tooltip |

### clickerp_mcp

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Buat Sambungan · `clickerp.mcp.connect.wizard` `action_connect`](../../addons/clickerp_mcp/views/connect_wizard_views.xml) | Sedang | Membuat kunci supaya aplikasi AI bisa membaca data dengan hak akses Anda. | Kuncinya ditampilkan untuk disalin. Anda diberi tahu bahwa ada aplikasi baru tersambung. Klik “Cabut Akses” di Aplikasi Tersambung. | tooltip |
| [Jeda · `clickerp.mcp.connection` `action_pause`](../../addons/clickerp_mcp/views/connection_views.xml) | Sedang | Menghentikan sementara akses aplikasi AI ini. | Klik “Lanjutkan”. | tooltip |
| [Lanjutkan · `clickerp.mcp.connection` `action_resume`](../../addons/clickerp_mcp/views/connection_views.xml) | Sedang | Membuka lagi akses aplikasi AI yang dijeda. | Klik “Jeda”. | tooltip |

### clickerp_money_control

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Milik Pelanggan Ini · `clickerp.fund.answer` `action_known`](../../addons/clickerp_money_control/wizard/fund_wizard_views.xml) | Sedang | Menjawab bahwa uang ini milik pelanggan yang Anda pilih. | Penanggung jawab kasus dikabari. Belum ada yang dibukukan; Keuangan yang memutuskan. Jawabannya tidak bisa diubah sendiri; Keuangan bisa menanyakan lagi. | tooltip |
| [Saya Tidak Mengenalinya · `clickerp.fund.answer` `action_unknown`](../../addons/clickerp_money_control/wizard/fund_wizard_views.xml) | Sedang | Menjawab bahwa Anda tidak mengenali uang ini. | Penanggung jawab kasus dikabari. Jawabannya tidak bisa diubah sendiri; Keuangan bisa menanyakan lagi. | tooltip |
| [Kumpulkan Sekarang · `clickerp.fund.case` `action_collect`](../../addons/clickerp_money_control/views/fund_case_views.xml) | Sedang | Membuka kasus untuk uang masuk yang belum cocok, tanpa menunggu jadwal pagi. | Paling banyak 100 mutasi sekali klik, masing-masing diberi penanggung jawab bawaan dan tenggat. Kasus yang sudah dibuat tidak bisa dihapus; kasusnya selesai setelah uangnya dibukukan. | tooltip |
| [Selidiki / Sengketa Selesai · `clickerp.fund.case` `action_investigate`](../../addons/clickerp_money_control/views/fund_case_views.xml) | Sedang | Menandai kasus sedang diselidiki dan menjadwalkan tugas untuk penanggung jawabnya. | Kasus tanpa penanggung jawab menjadi milik Anda. Pada kasus yang disengketakan, sengketanya dinyatakan selesai. Penanggung jawab dan tenggatnya bisa diubah langsung di kasusnya. | tooltip |
| [Simpan Pengaturan · `clickerp.money.setup` `action_save`](../../addons/clickerp_money_control/views/setup_views.xml) | Sedang | Menyimpan pengaturan uang masuk dan pengembalian untuk perusahaan ini. | Perubahannya tercatat di jejak kejadian. Pilihan portal menentukan apakah pelanggan undangan bisa mengajukan. Ubah nilainya lagi, lalu klik “Simpan Pengaturan”. | tooltip |
| [Simpan · `clickerp.refund.approvers` `action_confirm`](../../addons/clickerp_money_control/wizard/refund_wizard_views.xml) | Sedang | Mengganti daftar penyetuju untuk aturan pengembalian ini. | Buka “Isi Penyetuju” lagi dan ubah daftarnya. | tooltip |
| [Benarkan · `clickerp.refund.contact` `action_confirm`](../../addons/clickerp_money_control/views/refund_views.xml) | Sedang | Membenarkan alamat email baru pelanggan sebagai penerima kode verifikasi. | Kode berikutnya dikirim ke alamat baru. Alamat lama tidak berlaku lagi. Klik “Cabut” bila ternyata keliru. | dialog konfirmasi: “Ya, Benarkan Alamat” |
| [Cabut · `clickerp.refund.contact` `action_revoke`](../../addons/clickerp_money_control/views/refund_views.xml) | Sedang | Mencabut alamat ini supaya tidak bisa menerima kode lagi. | Kode yang masih beredar gugur. Undang lagi lewat “Undang Pelanggan”; alamatnya menunggu dibenarkan rekan lain. | dialog konfirmasi: “Ya, Cabut Alamat” |
| [Terima · `clickerp.refund.evidence` `action_accept`](../../addons/clickerp_money_control/views/refund_views.xml) | Sedang | Menyatakan berkas ini sah; untuk bukti rekening, rekening tujuannya ikut dibenarkan. | Bila semua berkas sudah beres, pengajuan maju ke tahap tinjauan. Penilaiannya tidak bisa diubah; bila keliru, tolak pengajuannya lewat “Tolak”. | tooltip |
| [Buka · `clickerp.refund.evidence` `action_open`](../../addons/clickerp_money_control/views/refund_views.xml) | Rendah | Mengunduh berkas pelanggan; setiap pembukaan dicatat. | Tidak mengubah data lain. | tooltip |
| [Tolak · `clickerp.refund.evidence` `action_refuse`](../../addons/clickerp_money_control/views/refund_views.xml) | Sedang | Menyatakan berkas ini tidak bisa dipakai. | Penilaiannya tidak bisa diubah; minta berkas baru. | tooltip |
| [Hubungkan dan Buka Kasusnya · `clickerp.refund.link` `action_confirm`](../../addons/clickerp_money_control/wizard/refund_wizard_views.xml) | Sedang | Menghubungkan pengajuan dengan uang masuk di mutasi bank. | Bila mutasinya belum punya kasus dana masuk, kasusnya dibuat. Hubungannya tidak bisa dilepas; bila keliru, tolak pengajuannya lewat “Tolak”. | tooltip |
| [Sudah Saya Pastikan · `clickerp.refund.manual` `action_confirm`](../../addons/clickerp_money_control/wizard/refund_wizard_views.xml) | Sedang | Mencatat bahwa Anda sudah memastikan pelanggannya, beserta caranya. | Bila berkasnya sudah lengkap, pengajuan maju ke tahap tinjauan. Catatannya tidak bisa dihapus; bila keliru, tolak pengajuannya lewat “Tolak”. | tooltip |
| [Ajukan · `clickerp.refund.new` `action_confirm`](../../addons/clickerp_money_control/wizard/refund_wizard_views.xml) | Sedang | Membuat dan mengajukan pengembalian atas nama pelanggan yang tidak memakai portal. | Pelanggannya harus dipastikan rekan lain sebelum bisa ditinjau. Klik “Tolak” di pengajuannya. | tooltip |
| [Minta Persetujuan · `clickerp.refund.request` `action_request_approval`](../../addons/clickerp_money_control/views/refund_views.xml) | Sedang | Mengirim pengajuan ke penyetuju dan memesan uangnya supaya tidak terpakai di tempat lain. | Penyetujunya ditentukan oleh Aturan Persetujuan. Klik “Tarik Kembali” selama belum dibayar. | tooltip |
| [Lihat Nomor · `clickerp.refund.request` `action_show_account`](../../addons/clickerp_money_control/views/refund_views.xml) | Rendah | Menampilkan nomor rekening tujuan pelanggan; setiap pembukaan dicatat. | Tidak mengubah data lain. | tooltip |
| [Tarik Kembali · `clickerp.refund.request` `action_withdraw_approval`](../../addons/clickerp_money_control/views/refund_views.xml) | Sedang | Menarik pengajuan kembali ke tahap tinjauan Keuangan. | Persetujuan yang sudah ada gugur dan harus diminta lagi dari awal. Uang yang dipesan dilepas. Klik “Minta Persetujuan” lagi. | dialog konfirmasi: “Ya, Tarik Persetujuan” |
| [Simpan · `clickerp.refund.upload` `action_confirm`](../../addons/clickerp_money_control/wizard/refund_wizard_views.xml) | Sedang | Menyimpan berkas pendukung ke pengajuan ini. | Berkas yang keliru bisa ditandai “Tolak”, lalu unggah yang benar. | tooltip |

### clickerp_mrp_shopfloor

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Salin Langkah · `clickerp.mrp.step.copy` `action_copy`](../../addons/clickerp_mrp_shopfloor/wizard/copy_steps_views.xml) | Sedang | Menyalin langkah yang belum ada dari operasi lain ke operasi ini. | Langkah dengan nama dan jenis yang sama tidak disalin lagi. Hapus langkah salinan yang tidak perlu. | tooltip |

### clickerp_order_confirm

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan / Konfirmasi Pesanan · `clickerp.order.confirm.answer` `action_save`](../../addons/clickerp_order_confirm/wizard/confirm_wizard_views.xml) | Sedang | Menyimpan permintaan revisi pelanggan, atau melewati Konfirmasi Order dengan alasan. | Bila revisi: sales diingatkan. Bila dilewati: pesanannya langsung dikonfirmasi. Revisi: kirim ulang konfirmasinya. Pesanan yang sudah dikonfirmasi dibatalkan lewat “Batal”. | tooltip |
| [Kirim / Tandai Sudah Disampaikan · `clickerp.order.confirm.send` `action_send`](../../addons/clickerp_order_confirm/wizard/confirm_wizard_views.xml) | Sedang | Mengirim Konfirmasi Order ke pelanggan lewat jalur yang dipilih, atau mencatatnya. | Bila WhatsApp masih mode Uji Coba, pesan WhatsApp hanya dicatat dan tidak dikirim. Pesan yang sudah terkirim tidak bisa ditarik; “Kirim Ulang Konfirmasi” mengganti kiriman lama. | tooltip |
| [Minta Penagihan · `sale.order` `action_order_confirm_request`](../../addons/clickerp_order_confirm/views/sale_views.xml) | Sedang | Meminta petugas memeriksa pesanan lalu mengirim Konfirmasi Order ke pelanggan. | Penawaran draf ditandai terkirim sehingga isinya terkunci. Petugas Konfirmasi Order mendapat pengingat. Klik “Buat Revisi” untuk mengubah isinya; permintaan konfirmasinya gugur. | tooltip |

### clickerp_order_supply

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan · `clickerp.packing.build` `action_apply`](../../addons/clickerp_order_supply/views/packing_views.xml) | Sedang | Menyimpan packing list berisi barang dan jumlah yang dikirim pemasok. | Perubahan jumlah dicatat di riwayatnya. Ubah lewat “Ubah Isi” atau batalkan lewat “Batalkan” selama belum diterima. | tooltip |
| [Harga Berubah / Berubah · `clickerp.price.check` `action_changed`](../../addons/clickerp_order_supply/views/price_check_views.xml) | Sedang | Mencatat harga beli baru dari pemasok. | Harga lama tetap tersimpan sebagai riwayat. Harga jualnya menunggu ditetapkan. Ubah barisnya di tab Pembelian produk. | tooltip |
| [Tidak Bisa · `clickerp.price.check` `action_refuse`](../../addons/clickerp_order_supply/views/price_check_views.xml) | Rendah | Mengisi alasan barang ini tidak bisa ditawarkan. | Tidak mengubah data lain. | tooltip |
| [Harga Tetap / Tetap · `clickerp.price.check` `action_same`](../../addons/clickerp_order_supply/views/price_check_views.xml) | Sedang | Menjawab bahwa harganya tetap dan memperpanjang masa berlakunya. | Produknya bisa ditawarkan lagi. Semua yang bertanya dikabari. Ganti tanggal “Harga Berlaku Sampai” di produknya. | tooltip |
| [Menunggu Pemasok · `clickerp.price.check` `action_wait`](../../addons/clickerp_order_supply/views/price_check_views.xml) | Rendah | Mengisi sampai kapan jawaban pemasok ditunggu. | Tidak mengubah data lain. | tooltip |
| [Tarik Pertanyaan · `clickerp.price.check` `action_withdraw`](../../addons/clickerp_order_supply/views/price_check_views.xml) | Sedang | Menarik pertanyaan Anda; pertanyaan orang lain tetap berjalan. | Tanyakan lagi lewat “Cek Harga”. | tooltip |
| [Simpan · `clickerp.price.check.answer` `action_apply`](../../addons/clickerp_order_supply/views/price_check_views.xml) | Sedang | Menyimpan jawabannya dan mengabari semua yang bertanya. | Yang menunggu pemasok bisa dijawab kapan saja. Yang tidak bisa harus ditanyakan ulang. | tooltip |
| [Kaitkan · `clickerp.supply.backfill` `action_apply`](../../addons/clickerp_order_supply/views/settings_views.xml) | Sedang | Mengaitkan PO yang sedang berjalan ke pesanan pelanggan yang dicentang. | Perkiraan siap pesanannya dihitung ulang. Tidak ada tombol untuk melepas kaitan; kaitan lepas bila PO-nya dibatalkan. | tooltip |
| [Buat Permintaan Pembelian / Buat Permintaan · `clickerp.supply.need` `action_create_rfq`](../../addons/clickerp_order_supply/views/need_views.xml) | Sedang | Membuat draf permintaan pembelian per pemasok untuk barang yang kurang. | Barang yang sama digabung dalam satu baris. Barang tanpa pemasok ditanyakan dulu sebelum ada yang dibuat. Klik “Batal” di draf pembeliannya; barangnya kembali ke Kebutuhan Pesanan. | tooltip |
| [Ambil dari Stok · `clickerp.supply.release` `action_take_from_stock`](../../addons/clickerp_order_supply/views/need_views.xml) | Sedang | Memakai stok yang ada sekarang untuk pesanan ini, sehingga tidak perlu menunggu PO. | Kaitan ke PO dilepas; barang dari PO nanti menjadi stok biasa. Reservasinya bisa dilepas dari dokumen pengiriman, tetapi kaitan ke PO tidak dipasang kembali otomatis. | tooltip |
| [Buat Permintaan Pembelian · `clickerp.supply.vendor` `action_apply`](../../addons/clickerp_order_supply/views/need_views.xml) | Sedang | Membuat draf permintaan pembelian ke pemasok yang Anda pilih. | Data produk tidak diubah. Klik “Batal” di draf pembeliannya. | tooltip |
| [Cek Harga · `pi.inquiry` `action_price_check`](../../addons/clickerp_order_supply/views/price_check_views.xml) | Sedang | Menanyakan harga terbaru barang yang harganya lewat masa berlaku ke Pembelian. | Barang yang sudah ditanyakan orang lain digabung, tidak ditanyakan dua kali. Anda dikabari begitu dijawab. Buka Cek Harga, lalu klik “Tarik Pertanyaan”. | tooltip |
| [`product.product` `action_price_check`](../../addons/clickerp_order_supply/action_info.py) | Sedang | Menanyakan harga terbaru barang yang harganya lewat masa berlaku ke Pembelian. | Barang yang sudah ditanyakan orang lain digabung, tidak ditanyakan dua kali. Anda dikabari begitu dijawab. Buka Cek Harga, lalu klik “Tarik Pertanyaan”. | tooltip |
| [Perpanjang · `product.template` `action_extend_price`](../../addons/clickerp_order_supply/views/price_check_views.xml) | Rendah | Membuka pilihan tanggal untuk memperpanjang masa berlaku harganya. | Tidak mengubah data lain. | tooltip |
| [Cek Harga · `product.template` `action_price_check`](../../addons/clickerp_order_supply/views/price_check_views.xml) | Sedang | Menanyakan harga terbaru barang yang harganya lewat masa berlaku ke Pembelian. | Barang yang sudah ditanyakan orang lain digabung, tidak ditanyakan dua kali. Anda dikabari begitu dijawab. Buka Cek Harga, lalu klik “Tarik Pertanyaan”. | tooltip |
| [Cek Harga · `sale.order` `action_price_check`](../../addons/clickerp_order_supply/views/price_check_views.xml) | Sedang | Menanyakan harga terbaru barang yang harganya lewat masa berlaku ke Pembelian. | Barang yang sudah ditanyakan orang lain digabung, tidak ditanyakan dua kali. Anda dikabari begitu dijawab. Buka Cek Harga, lalu klik “Tarik Pertanyaan”. | tooltip |
| [Batalkan · `stock.picking.batch` `action_packing_cancel`](../../addons/clickerp_order_supply/views/packing_views.xml) | Sedang | Membatalkan packing list; barangnya kembali menunggu di PO masing-masing. | Jadwalnya kembali mengikuti PO. Tidak bisa dibuka lagi. Buat packing list baru dengan “Buat Packing List”. | dialog konfirmasi: “Ya, Batalkan Packing List” |

### clickerp_ownership

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan Koreksi · `clickerp.ownership.correction` `action_confirm`](../../addons/clickerp_ownership/views/ownership_views.xml) | Sedang | Mengganti pencatat pertama atau sumber lead yang salah, disertai alasan. | Nilai lama, nilai baru, dan alasannya dicatat di riwayat. Lakukan koreksi lagi dengan nilai yang benar. | tooltip |

### clickerp_partner_dedupe

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Bukan Duplikat / Tandai Bukan Duplikat · `partner.duplicate.candidate` `action_mark_not_duplicate`](../../addons/clickerp_partner_dedupe/views/candidate_views.xml) | Sedang | Menandai kedua kontak ini memang berbeda. | Klik “Buka kembali”. | tooltip |
| [Buka kembali · `partner.duplicate.candidate` `action_reopen`](../../addons/clickerp_partner_dedupe/views/candidate_views.xml) | Sedang | Mengembalikan pasangan ini ke daftar tinjauan. | Tandai lagi setelah ditinjau. | tooltip |
| [Pindai Sekarang · `partner.duplicate.candidate` `action_scan_now`](../../addons/clickerp_partner_dedupe/views/candidate_views.xml) | Rendah | Mencari kontak yang diduga ganda sekarang. | Tidak mengubah data lain. | tooltip |

### clickerp_payment_batch

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Buat Ulang File Ekspor · `account.batch.payment` `action_generate_file`](../../addons/clickerp_payment_batch/views/batch_views.xml) | Sedang | Membuat ulang berkas bank untuk batch pembayaran keluar ini. | Pembuatannya dicatat di riwayat batch. Berkasnya tidak dikirim ke bank oleh aplikasi. Bila isinya berubah, klik “Kembali ke Draf” supaya berkas lamanya dibuang. | tooltip |
| [Kembali ke Draf · `account.batch.payment` `action_reset_draft`](../../addons/clickerp_payment_batch/views/batch_views.xml) | Sedang | Mengembalikan batch ke draf supaya isinya bisa diperbaiki; berkas banknya dibuang. | Batch keluar menanyakan alasannya dulu dan hanya bisa oleh Administrator Akuntansi. Klik “Validasi” lagi. | tooltip |

### clickerp_payment_stage

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Buat Faktur Tahap · `sale.order` `action_bill_stage`](../../addons/clickerp_payment_stage/views/stage_views.xml) | Sedang | Membuat faktur draf untuk tahap pembayaran yang siap ditagih. | Tahap terakhir bisa menjadi faktur penuh yang memotong uang muka. Selama masih draf, fakturnya bisa dihapus atau dibatalkan. | tooltip |

### clickerp_payroll

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Hitung · `hr.payslip` `action_compute_sheet`](../../addons/clickerp_payroll/views/payslip_views.xml) | Sedang | Menghitung ulang slip draf dari kontrak, hari kerja, dan penyesuaian terbaru. | Rincian lama diganti. Angka yang Anda ubah sendiri dipertahankan. Betulkan datanya, lalu klik “Hitung” lagi. | tooltip |
| [Tandai Belum Dibayar · `hr.payslip` `action_mark_unpaid`](../../addons/clickerp_payroll/views/payslip_views.xml) | Sedang | Membatalkan tanda sudah dibayar, sehingga slip kembali berstatus Divalidasi. | Slip yang dibayar dalam satu transfer yang sama ikut dibuka. Bonus dan potongan yang terpakai dihitung belum terpakai lagi. Klik “Bayar” lagi. | tooltip |
| [Setel ke Draf · `hr.payslip` `action_payslip_draft`](../../addons/clickerp_payroll/views/payslip_views.xml) | Sedang | Mengembalikan slip ke draf supaya bisa dihitung atau diubah lagi. | Draf jurnal gajinya dihapus atau dibatalkan. Klik “Validasi” lagi. | tooltip |
| [Biarkan · `hr.payslip.correction.wizard` `action_keep`](../../addons/clickerp_payroll/wizard/payslip_wizard_views.xml) | Sedang | Membiarkan slip apa adanya dan mencatat alasannya di riwayat slip. | Tanda perlu dikoreksi pada slip hilang. Tidak ada tombol untuk memunculkan tanda itu lagi. | tooltip |
| [Setel ke Draf · `hr.payslip.run` `action_draft`](../../addons/clickerp_payroll/views/payslip_run_views.xml) | Sedang | Mengembalikan slip yang sudah divalidasi di pay run ini ke draf. | Draf jurnal gajinya dihapus atau dibatalkan. Validasi lagi pay run-nya. | tooltip |
| [Tambah Karyawan · `hr.payslip.run` `action_generate_slips`](../../addons/clickerp_payroll/views/payslip_run_views.xml) | Sedang | Membuat dan menghitung slip untuk karyawan yang berhak tetapi belum ada di pay run ini. | Slip yang masih draf bisa dihapus dari daftar slip. | tooltip |
| [Tandai Belum Dibayar · `hr.payslip.run` `action_mark_unpaid`](../../addons/clickerp_payroll/views/payslip_run_views.xml) | Sedang | Membatalkan tanda sudah dibayar pada slip di pay run ini. | Bonus dan potongan yang terpakai dihitung belum terpakai lagi. Klik “Bayar” lagi. | tooltip |
| [Hitung Ulang Slip · `hr.payslip.run` `action_recompute`](../../addons/clickerp_payroll/views/payslip_run_views.xml) | Sedang | Menghitung ulang semua slip draf di pay run ini dari data terbaru. | Rincian lama diganti. Angka yang Anda ubah sendiri dipertahankan. Betulkan datanya, lalu klik “Hitung Ulang Slip” lagi. | tooltip |
| [Lanjutkan · `hr.payslip.run.wizard` `action_create`](../../addons/clickerp_payroll/wizard/payslip_wizard_views.xml) | Sedang | Membuat pay run untuk periode ini beserta slip gaji karyawan yang berhak. | Selama slipnya masih draf, pay run dan slipnya bisa dihapus. | tooltip |
| [Selesai · `hr.salary.attachment` `action_done`](../../addons/clickerp_payroll/views/attachment_views.xml) | Sedang | Menghentikan penyesuaian ini supaya tidak lagi ikut ke slip gaji berikutnya. | Klik “Berjalan”. | tooltip |
| [Berjalan · `hr.salary.attachment` `action_running`](../../addons/clickerp_payroll/views/attachment_views.xml) | Sedang | Menjalankan lagi penyesuaian ini supaya ikut ke slip gaji berikutnya. | Klik “Selesai”. | tooltip |
| [Buat · `hr.salary.attachment.wizard` `action_create`](../../addons/clickerp_payroll/views/attachment_views.xml) | Sedang | Membuat penyesuaian gaji yang sama untuk setiap karyawan yang dipilih. | Klik “Selesai” pada penyesuaiannya sebelum ikut slip gaji. | tooltip |

### clickerp_payroll_id

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Hitung Ulang · `hr.payroll.tax.recap` `action_compute`](../../addons/clickerp_payroll_id/views/tax_recap_views.xml) | Rendah | Menyusun ulang rekap dari slip gaji tahun itu yang sudah divalidasi atau dibayar. | Tanda “Disetahunkan” yang sudah Anda centang dipertahankan. | tooltip |

### clickerp_payroll_policy

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Dipotong · `hr.attendance.exception` `action_deduct`](../../addons/clickerp_payroll_policy/views/attendance_exception_views.xml) | Sedang | Memutuskan kejadian ini dipotong dari gaji. | Slip draf yang memuat hari itu langsung dihitung ulang. Pilih keputusan lain. | tooltip |
| [Dinas Luar · `hr.attendance.exception` `action_duty`](../../addons/clickerp_payroll_policy/views/attendance_exception_views.xml) | Sedang | Mencatat ketidakhadiran ini sebagai dinas luar. | Slip draf yang memuat hari itu langsung dihitung ulang. Pilih keputusan lain. | tooltip |
| [Tidak Dipotong · `hr.attendance.exception` `action_excuse`](../../addons/clickerp_payroll_policy/views/attendance_exception_views.xml) | Sedang | Memutuskan kejadian ini tidak dipotong dari gaji. | Slip draf yang memuat hari itu langsung dihitung ulang. Pilih keputusan lain. | tooltip |
| [Lupa Absen · `hr.attendance.exception` `action_forgot`](../../addons/clickerp_payroll_policy/views/attendance_exception_views.xml) | Sedang | Mencatat ketidakhadiran ini sebagai lupa absen. | Slip draf yang memuat hari itu langsung dihitung ulang. Pilih keputusan lain. | tooltip |
| [Tolak · `hr.overtime.request` `action_refuse`](../../addons/clickerp_payroll_policy/views/overtime_views.xml) | Sedang | Menolak lembur ini sehingga tidak dibayar. | Karyawan yang punya akun diberi tahu. Atasan atau petugas penggajian bisa klik “Kembalikan ke Draf”. | tooltip |
| [Kembalikan ke Draf · `hr.overtime.request` `action_reset`](../../addons/clickerp_payroll_policy/views/overtime_views.xml) | Sedang | Mengembalikan lembur ke draf supaya bisa diubah atau diputuskan ulang. | Keputusan sebelumnya dihapus. Slip draf yang terdampak ditandai perlu dihitung ulang. Klik “Ajukan” lagi. | tooltip |
| [Ajukan · `hr.overtime.request` `action_submit`](../../addons/clickerp_payroll_policy/views/overtime_views.xml) | Sedang | Mengajukan lembur ini untuk diputuskan. | Bila penyetujunya sudah terisi, ia mendapat tugas untuk memutuskannya. Klik “Kembalikan ke Draf” selama belum diputuskan. | tooltip |
| [Ubah Mulai Bulan Depan · `hr.payroll.policy` `action_new_version`](../../addons/clickerp_payroll_policy/views/policy_views.xml) | Sedang | Membuat salinan kebijakan yang belum berlaku, dengan tanggal mulai bulan depan. | Salinannya baru dipakai sesudah Anda klik “Berlakukan”. Hapus salinannya selama belum diberlakukan. | tooltip |
| [Buat THR · `hr.thr.wizard` `action_create`](../../addons/clickerp_payroll_policy/wizard/thr_wizard_views.xml) | Sedang | Membuat penyesuaian gaji berisi THR untuk karyawan yang dicentang. | THR ikut ke slip gaji sesuai tanggal mulainya. Klik “Selesai” pada penyesuaiannya sebelum ikut slip gaji. | tooltip |

### clickerp_performance

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Selesai · `clickerp.coaching.note` `action_done`](../../addons/clickerp_performance/views/review_views.xml) | Sedang | Menandai catatan coaching ini selesai. | Klik “Buka Lagi”. | tooltip |
| [Buka Lagi · `clickerp.coaching.note` `action_reopen`](../../addons/clickerp_performance/views/review_views.xml) | Sedang | Membuka lagi catatan coaching ini. | Klik “Selesai”. | tooltip |
| [Hitung Ulang · `clickerp.kpi.period` `action_recompute`](../../addons/clickerp_performance/views/kpi_views.xml) | Rendah | Menghitung ulang hasil periode yang belum terkunci. | Tidak mengubah data lain. | tooltip |
| [Buat Versi Baru · `clickerp.kpi.profile` `action_new_version`](../../addons/clickerp_performance/views/kpi_views.xml) | Sedang | Membuka draf versi profil; dibuat dari versi berlaku bila belum ada. | Hapus drafnya bila tidak jadi. | tooltip |
| [Kembalikan ke Draf · `clickerp.kpi.profile.version` `action_back_to_draft`](../../addons/clickerp_performance/views/kpi_views.xml) | Sedang | Mengembalikan versi yang diajukan ke draf. | Klik “Ajukan” lagi. | tooltip |
| [Ajukan · `clickerp.kpi.profile.version` `action_submit`](../../addons/clickerp_performance/views/kpi_views.xml) | Sedang | Mengajukan versi profil ini untuk disetujui. | Klik “Kembalikan ke Draf” selama belum disetujui. | tooltip |
| [Tolak · `clickerp.kpi.target` `action_reject`](../../addons/clickerp_performance/views/kpi_views.xml) | Sedang | Menolak usulan target ini. | Tidak bisa dibuka lagi. Usulkan target baru. | tooltip |
| [Selaraskan Sekarang · `clickerp.omni.sync` `action_sync`](../../addons/clickerp_performance/views/kpi_views.xml) | Rendah | Menarik angka terbaru dari sumber metrik sekarang juga. | Tidak mengubah data lain. | tooltip |
| [Buat Versi Baru · `clickerp.sla.policy` `action_new_version`](../../addons/clickerp_performance/views/policy_views.xml) | Sedang | Membuka draf versi kebijakan; dibuat dari versi berlaku bila belum ada. | Hapus drafnya bila tidak jadi. | tooltip |
| [Tolak · `clickerp.work.adjustment` `action_reject`](../../addons/clickerp_performance/views/sla_views.xml) | Sedang | Menolak pengajuan koreksi ini. | Keputusannya tidak dapat dibatalkan. | tooltip |
| [Terapkan · `clickerp.work.reassign` `action_apply`](../../addons/clickerp_performance/views/sla_views.xml) | Sedang | Mengalihkan, mendelegasikan, atau menambah pendamping sesuai cara yang dipilih. | Alasannya dicatat di riwayat pekerjaan. Alihkan lagi bila orangnya keliru. | tooltip |
| [Ambil Hasil Terbaru · `hr.appraisal` `action_attach_kpi`](../../addons/clickerp_performance/views/review_views.xml) | Sedang | Mengaitkan hasil kinerja terbaru karyawan ke penilaian ini. | Hasil yang sudah terkunci didahulukan. Pilih hasil lain di penilaiannya. | tooltip |

### clickerp_petty_cash

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Hitung Ulang · `clickerp.petty.count` `action_recount`](../../addons/clickerp_petty_cash/views/petty_views.xml) | Sedang | Membatalkan hitungan yang menunggu supaya laci bisa dihitung lagi. | Selisihnya tidak dibukukan. Tidak bisa dipakai lagi; hitung laci dari awal. | tooltip |

### clickerp_pi_capability

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Dikonfirmasi Pabrikan · `pi.product.capability` `action_confirm_manufacturer`](../../addons/clickerp_pi_capability/views/capability_views.xml) | Sedang | Menandai data terverifikasi ini sudah dikonfirmasi pabrikannya. | Klik “Batalkan Verifikasi”, lalu verifikasi ulang. | tooltip |
| [Batalkan Verifikasi · `pi.product.capability` `action_reset_draft`](../../addons/clickerp_pi_capability/views/capability_views.xml) | Sedang | Mencabut verifikasi sehingga data ini kembali menjadi draf. | Verifikasi ulang datanya. | tooltip |
| [Verifikasi · `pi.product.capability` `action_verify`](../../addons/clickerp_pi_capability/views/capability_views.xml) | Sedang | Menyatakan data kemampuan ini sudah diperiksa dan benar, atas nama Anda. | Data yang Anda isi sendiri meminta alasan dulu, dan hanya boleh oleh peran tertentu. Mengubah nilainya nanti membatalkan verifikasi. Klik “Batalkan Verifikasi”. | tooltip |
| [`product.product` `action_pi_prepare_capabilities`](../../addons/clickerp_pi_capability/action_info.py) | Sedang | Menambah baris kosong parameter kemampuan sesuai kategori produk, tinggal diisi angkanya. | Parameter yang sudah ada tidak diubah. Baris yang tidak diperlukan dapat dihapus. | tooltip |
| [Siapkan Kemampuan · `product.template` `action_pi_prepare_capabilities`](../../addons/clickerp_pi_capability/views/product_views.xml) | Sedang | Menambah baris kosong parameter kemampuan sesuai kategori produk, tinggal diisi angkanya. | Parameter yang sudah ada tidak diubah. Baris yang tidak diperlukan dapat dihapus. | tooltip |

### clickerp_pi_content

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Arsipkan · `pi.content` `action_archive_content`](../../addons/clickerp_pi_content/views/content_views.xml) | Sedang | Mengarsipkan konten yang tidak sedang tayang. | Jadwal terbit yang belum tayang dihapus. Klik “Pulihkan”. Jadwal yang dihapus perlu dibuat lagi. | dialog konfirmasi: “Ya, Arsipkan Konten” |
| [Buat Versi Baru · `pi.content` `action_new_version`](../../addons/clickerp_pi_content/views/content_views.xml) | Sedang | Membuat versi baru yang disalin dari versi yang disetujui, lalu kembali ke penulisan. | Halaman yang sudah tayang tidak berubah sampai versi baru diterbitkan. Versi baru yang belum pernah diajukan dapat dihapus. | dialog konfirmasi: “Ya, Buat Versi Baru” |
| [Rencanakan · `pi.content` `action_plan`](../../addons/clickerp_pi_content/views/content_views.xml) | Sedang | Memindahkan ide ini menjadi konten yang direncanakan terbit. | Tidak ada tombol untuk kembali menjadi ide; tanggal rencananya tetap dapat diubah. | tooltip |
| [Pulihkan · `pi.content` `action_restore`](../../addons/clickerp_pi_content/views/content_views.xml) | Sedang | Mengeluarkan konten dari arsip ke status sesuai versi dan publikasinya. | Arsipkan lagi. | tooltip |
| [Jadwalkan · `pi.content` `action_schedule`](../../addons/clickerp_pi_content/views/content_views.xml) | Sedang | Membuat jadwal terbit versi yang disetujui untuk tiap website tujuan. | Halaman di website belum berubah sampai Anda menempel isinya sendiri. Jadwal yang belum pernah tayang dapat dihapus di Publikasi. | tooltip |
| [Mulai Menulis · `pi.content` `action_start`](../../addons/clickerp_pi_content/views/content_views.xml) | Sedang | Memulai penulisan konten ini. | Bila belum ada versi, versi pertama dibuat berisi kerangka dari data produk. Bila belum ada pemiliknya dan Anda tim Konten & Web, Anda yang dicatat. Tidak ada tombol untuk kembali ke tahap sebelumnya. | tooltip |
| [Ajukan · `pi.content` `action_submit`](../../addons/clickerp_pi_content/views/content_views.xml) | Sedang | Mengirim versi ini ke Manajer Konten untuk ditinjau. | Selama ditinjau isinya terkunci. Selama belum diputuskan, batalkan permintaannya di Persetujuan; versinya kembali menjadi draf. | dialog konfirmasi: “Ya, Ajukan Konten” |
| [Buat Konten · `pi.content.idea.wizard` `action_create`](../../addons/clickerp_pi_content/wizard/wizard_views.xml) | Sedang | Membuat konten dari ide yang Anda centang. | Selama masih ide atau rencana, konten dapat dihapus. | tooltip |
| [Simpan yang Dicentang · `pi.content.url.wizard` `action_apply`](../../addons/clickerp_pi_content/wizard/wizard_views.xml) | Sedang | Menyimpan alamat halaman produk dari baris yang dicentang. | Alamat yang sudah tercatat tidak ditimpa. Ubah atau hapus alamatnya di daftar halaman produk. | tooltip |
| [Ajukan · `pi.content.version` `action_submit`](../../addons/clickerp_pi_content/views/content_views.xml) | Sedang | Mengirim versi ini ke Manajer Konten untuk ditinjau. | Selama ditinjau isinya terkunci. Selama belum diputuskan, batalkan permintaannya di Persetujuan; versinya kembali menjadi draf. | dialog konfirmasi: “Ya, Ajukan Konten” |
| [Sudah Ditarik · `pi.publication` `action_confirm_unpublished`](../../addons/clickerp_pi_content/views/publication_views.xml) | Sedang | Mencatat bahwa halaman sudah dihapus atau disembunyikan dari website. | Tidak bisa dibatalkan. Untuk menayangkan lagi, jadwalkan ulang dari kontennya. | dialog konfirmasi: “Ya, Catat Sudah Ditarik” |
| [Catat Terbit · `pi.publication` `action_publish`](../../addons/clickerp_pi_content/views/publication_views.xml) | Sedang | Mencatat bahwa halaman ini sudah tayang di website. | Tombol ini tidak menayangkan apa pun; pastikan halamannya sudah dipasang. Publikasi versi lama di website yang sama dicatat sudah ditarik. Ditolak bila sumber isinya berubah sejak disetujui. Bila halamannya perlu diturunkan, klik “Minta Ditarik”. | tooltip |
| [Terbitkan Versi Terbaru · `pi.publication` `action_publish_latest`](../../addons/clickerp_pi_content/views/publication_views.xml) | Sedang | Menyiapkan jadwal terbit versi terbaru yang disetujui untuk alamat yang sama. | Halaman yang tayang tidak berubah sampai versi barunya dicatat terbit. Jadwal yang belum pernah tayang dapat dihapus. | tooltip |
| [Minta Ditarik · `pi.publication` `action_request_unpublish`](../../addons/clickerp_pi_content/views/publication_views.xml) | Sedang | Mencatat bahwa halaman ini harus diturunkan dari website. | Tugas untuk penanggung jawab website dibuat bila templat tugasnya aktif. Halamannya belum turun sendiri. Tidak ada tombol untuk membatalkan permintaan ini. | dialog konfirmasi: “Ya, Minta Ditarik” |
| [Tetap Catat Terbit · `pi.publication.confirm` `action_confirm`](../../addons/clickerp_pi_content/wizard/wizard_views.xml) | Sedang | Mencatat halaman sebagai terbit walau pemeriksaannya memberi peringatan. | Peringatannya dicatat di riwayat publikasi. Bila halamannya perlu diturunkan, klik “Minta Ditarik”. | tooltip |
| [Ganti Alamat · `pi.url.change.wizard` `action_apply`](../../addons/clickerp_pi_content/wizard/wizard_views.xml) | Sedang | Mengganti alamat halaman dengan yang baru. | Alamat lama dari halaman yang sudah tayang disimpan di riwayat. Klik “Ganti Alamat” lagi. | tooltip |

### clickerp_pi_core

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Coba Lagi · `clickerp.domain.event` `action_retry`](../../addons/clickerp_pi_core/views/config_views.xml) | Rendah | Menjalankan ulang proses lanjutan yang gagal; yang sudah berhasil tidak diulang. | Tidak mengubah data lain. | tooltip |
| [Buat Revisi · `pi.offer.version` `action_new_revision`](../../addons/clickerp_pi_core/views/offer_views.xml) | Sedang | Membuat salinan draf versi ini untuk diubah, atau membuka draf yang sudah ada. | Versi yang berlaku sekarang tidak berubah. Draf yang belum pernah diajukan dapat dihapus. | tooltip |
| [Minta Revalidasi · `pi.offer.version` `action_request_revalidation`](../../addons/clickerp_pi_core/views/offer_views.xml) | Sedang | Membuat tugas untuk memeriksa ulang data versi penawaran ini. | Tugas masuk proyek Revalidasi Komersial; bila sudah ada yang terbuka, tidak dibuat lagi. Batalkan tugasnya di proyek Revalidasi Komersial. | tooltip |
| [Ajukan Persetujuan · `pi.offer.version` `action_submit`](../../addons/clickerp_pi_core/views/offer_views.xml) | Sedang | Mengajukan harga versi ini untuk disetujui Penyetuju Harga selain Anda. | Status menjadi “Ditinjau” dan permintaan persetujuan dibuat. Selama belum diputuskan, klik “Buka Persetujuan” lalu “Batalkan”; versinya kembali menjadi draf. | tooltip |
| [Simpan · `pi.validity.renew` `action_renew`](../../addons/clickerp_pi_core/views/validity_views.xml) | Sedang | Menyimpan masa berlaku baru mulai sekarang sampai tanggal yang Anda pilih. | Catatan lama ditandai sudah diperbarui. Bila tanggalnya keliru, buka catatan baru lalu klik “Perbarui” lagi. | tooltip |
| [`product.product` `action_pi_activate`](../../addons/clickerp_pi_core/action_info.py) | Sedang | Mengaktifkan produk yang sudah disetujui atau dihentikan. | Status menjadi “Aktif”; produk dapat dijual dan dibeli. Klik “Hentikan Produk”. | tooltip |
| [`product.product` `action_pi_check_eligibility`](../../addons/clickerp_pi_core/action_info.py) | Rendah | Memeriksa ulang apakah produk layak ditawarkan dan menampilkan alasannya. | Tidak mengubah data lain. | tooltip |
| [`product.product` `action_pi_request_revalidation`](../../addons/clickerp_pi_core/action_info.py) | Sedang | Membuat tugas untuk memeriksa ulang data komersial produk ini. | Tugas masuk proyek Revalidasi Komersial; bila sudah ada yang terbuka, tidak dibuat lagi. Batalkan tugasnya di proyek Revalidasi Komersial. | tooltip |
| [`product.product` `action_pi_request_verification`](../../addons/clickerp_pi_core/action_info.py) | Sedang | Membuka permintaan verifikasi teknis; bila belum ada yang menunggu, dibuat yang baru. | Keputusannya diambil Verifikator Teknis; status produk tidak berubah. Permintaan yang belum diputuskan dapat dihapus oleh Admin Produk. | tooltip |
| [`product.product` `action_pi_submit_review`](../../addons/clickerp_pi_core/action_info.py) | Sedang | Mengajukan produk kandidat untuk ditinjau sebelum boleh dijual atau dibeli. | Status produk menjadi “Ditinjau”. Tidak ada tombol untuk mengembalikannya ke kandidat. Admin Produk dapat mengeklik “Arsipkan Siklus”. | tooltip |
| [Aktifkan Produk · `product.template` `action_pi_activate`](../../addons/clickerp_pi_core/views/product_views.xml) | Sedang | Mengaktifkan produk yang sudah disetujui atau dihentikan. | Status menjadi “Aktif”; produk dapat dijual dan dibeli. Klik “Hentikan Produk”. | tooltip |
| [Periksa Kelayakan · `product.template` `action_pi_check_eligibility`](../../addons/clickerp_pi_core/views/product_views.xml) | Rendah | Memeriksa ulang apakah produk layak ditawarkan dan menampilkan alasannya. | Tidak mengubah data lain. | tooltip |
| [Minta Revalidasi · `product.template` `action_pi_request_revalidation`](../../addons/clickerp_pi_core/views/product_views.xml) | Sedang | Membuat tugas untuk memeriksa ulang data komersial produk ini. | Tugas masuk proyek Revalidasi Komersial; bila sudah ada yang terbuka, tidak dibuat lagi. Batalkan tugasnya di proyek Revalidasi Komersial. | tooltip |
| [Verifikasi Teknis · `product.template` `action_pi_request_verification`](../../addons/clickerp_pi_core/views/product_views.xml) | Sedang | Membuka permintaan verifikasi teknis; bila belum ada yang menunggu, dibuat yang baru. | Keputusannya diambil Verifikator Teknis; status produk tidak berubah. Permintaan yang belum diputuskan dapat dihapus oleh Admin Produk. | tooltip |
| [Ajukan Tinjauan · `product.template` `action_pi_submit_review`](../../addons/clickerp_pi_core/views/product_views.xml) | Sedang | Mengajukan produk kandidat untuk ditinjau sebelum boleh dijual atau dibeli. | Status produk menjadi “Ditinjau”. Tidak ada tombol untuk mengembalikannya ke kandidat. Admin Produk dapat mengeklik “Arsipkan Siklus”. | tooltip |

### clickerp_pi_creative

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Sematkan Versi Aktif · `clickerp.documents.document` `action_pi_embed_active_versions`](../../addons/clickerp_pi_creative/views/asset_views.xml) | Sedang | Menautkan harga yang sedang berlaku dari produk pada aset ini. | Aset dianggap memuat harga; bila harganya diganti atau ditarik, asetnya dipensiunkan. Kosongkan versi penawaran pada aset selama belum ditinjau. | tooltip |
| [Jadikan Foto Utama · `clickerp.documents.document` `action_pi_make_main_photo`](../../addons/clickerp_pi_creative/views/asset_views.xml) | Sedang | Memakai foto ini sebagai foto utama produk yang ditampilkannya. | Foto utama yang sudah ada, termasuk yang dipasang langsung, diganti. Pilih foto lain, atau pasang kembali foto lama di halaman produknya. | dialog konfirmasi: “Ya, Ganti Foto Utama” |
| [Buka Kembali sebagai Draf · `clickerp.documents.document` `action_pi_reopen`](../../addons/clickerp_pi_creative/views/asset_views.xml) | Sedang | Membuka aset yang dipensiunkan sebagai draf untuk diperbarui. | Persetujuan lamanya dihapus; aset harus disetujui ulang. Klik “Pensiunkan” lagi. | tooltip |
| [Pensiunkan · `clickerp.documents.document` `action_pi_retire`](../../addons/clickerp_pi_creative/views/asset_views.xml) | Sedang | Menyatakan aset ini tidak boleh dipakai lagi. | Tugas tindak lanjut dibuat bila templat tugasnya aktif. Klik “Buka Kembali sebagai Draf”, lalu ajukan persetujuan lagi. | dialog konfirmasi: “Ya, Pensiunkan Aset” |
| [Tandai Sudah Diperiksa · `clickerp.documents.document` `action_pi_spec_reviewed`](../../addons/clickerp_pi_creative/views/asset_views.xml) | Sedang | Menyatakan isi aset sudah dicocokkan dengan spesifikasi terbaru produk. | Tidak ada tombol untuk mengembalikan tanda perlu diperiksa. | dialog konfirmasi: “Ya, Sudah Saya Periksa” |
| [Ajukan Persetujuan · `clickerp.documents.document` `action_pi_submit_asset`](../../addons/clickerp_pi_creative/views/asset_views.xml) | Sedang | Mengirim aset ke Manajer Kreatif untuk disetujui. | Selama ditinjau, berkas, tautan, produk, dan versi penawarannya terkunci. Selama belum diputuskan, batalkan permintaan persetujuannya di Persetujuan. | dialog konfirmasi: “Ya, Ajukan Aset” |
| [Selesai · `pi.asset.comment` `action_resolve`](../../addons/clickerp_pi_creative/views/asset_views.xml) | Sedang | Menandai komentar ini sudah ditangani. | Tidak ada tombol untuk membukanya lagi. | tooltip |
| [Tambah Komentar · `pi.asset.review` `action_add_comment`](../../addons/clickerp_pi_creative/views/asset_views.xml) | Sedang | Menyimpan komentar pada versi aset yang dipilih. | Komentar yang sudah ditangani dapat ditandai “Selesai”. | tooltip |
| [Susun · `pi.catalog` `action_compile`](../../addons/clickerp_pi_creative/views/catalog_views.xml) | Sedang | Menyusun isi katalog dari produk yang dipilih setelah diperiksa kelayakannya. | Produk yang diblokir atau belum siap dikecualikan. Susunan sebelumnya diganti. Bila katalog memuat harga, versi penawaran aktif disematkan. Ubah pilihan produk lalu klik “Susun” lagi. | dialog konfirmasi: “Ya, Susun Katalog” |
| [Buat PDF sebagai Aset · `pi.catalog` `action_pdf_to_asset`](../../addons/clickerp_pi_creative/views/catalog_views.xml) | Sedang | Membuat PDF dari katalog dan menyimpannya sebagai aset draf. | Mengulang menambah versi berkas pada aset yang sama. Aset drafnya dapat dihapus bila tidak dipakai. | dialog konfirmasi: “Ya, Buat PDF Aset” |
| [Buka Kembali sebagai Draf · `pi.catalog` `action_reopen`](../../addons/clickerp_pi_creative/views/catalog_views.xml) | Sedang | Membuka katalog yang dipensiunkan sebagai draf. | Belum bisa dipensiunkan lagi sebelum disusun. | tooltip |
| [Minta Tanda Tangan · `pi.catalog` `action_request_signature`](../../addons/clickerp_pi_creative/views/integration_views.xml) | Sedang | Menyiapkan permintaan tanda tangan untuk dokumen ini; belum ada yang dikirim. | Untuk berkas PDF di Dokumen, templat tanda tangan baru dibuat. Tutup jendelanya; templat yang sudah dibuat tetap tersimpan. | tooltip |
| [Pensiunkan · `pi.catalog` `action_retire`](../../addons/clickerp_pi_creative/views/catalog_views.xml) | Sedang | Menyatakan katalog ini tidak boleh dipakai lagi. | Klik “Buka Kembali sebagai Draf”, lalu susun dan rilis ulang. | dialog konfirmasi: “Ya, Pensiunkan Katalog” |
| [Terapkan yang Dipilih · `pi.creative.ai.wizard` `action_apply`](../../addons/clickerp_pi_creative/views/integration_views.xml) | Sedang | Menyalin saran AI yang Anda pilih ke brief. | Isi kolom yang dipilih diganti dan dicatat berasal dari AI. Ubah isinya selama brief masih draf. | tooltip |
| [Isi dari Produk · `pi.creative.brief` `action_derive_from_products`](../../addons/clickerp_pi_creative/views/brief_views.xml) | Sedang | Mengisi kolom brief yang masih kosong dari data produk. | Ubah isinya selama brief masih draf. | tooltip |
| [Brief Siap · `pi.creative.brief` `action_mark_ready`](../../addons/clickerp_pi_creative/views/brief_views.xml) | Sedang | Menandai brief siap dikerjakan dan menguncinya. | Brief siap yang lama digantikan. Perubahan berikutnya dibuat sebagai revisi brief. Tidak bisa dibuka lagi. Buat revisi lewat “Buka Brief” di permintaannya. | dialog konfirmasi: “Ya, Tandai Brief Siap” |
| [Buat Revisi Brief · `pi.creative.brief` `action_new_revision`](../../addons/clickerp_pi_creative/views/brief_views.xml) | Sedang | Membuat revisi draf dari brief ini, atau membuka draf yang sudah ada. | Brief yang sekarang tetap berlaku sampai revisinya ditandai siap. Selama revisinya belum ditandai siap, brief lama tidak berubah. | tooltip |
| [Batalkan · `pi.creative.claim` `action_unverify`](../../addons/clickerp_pi_creative/views/brief_views.xml) | Sedang | Mencabut tanda terverifikasi pada klaim ini. | Klik “Verifikasi” lagi. | tooltip |
| [Verifikasi · `pi.creative.claim` `action_verify`](../../addons/clickerp_pi_creative/views/brief_views.xml) | Sedang | Menyatakan klaim ini sudah terbukti benar, atas nama Anda. | Klik “Batalkan” pada klaimnya. | tooltip |
| [Buat Permintaan · `pi.creative.paste.wizard` `action_create`](../../addons/clickerp_pi_creative/wizard/wizard_views.xml) | Sedang | Membuat permintaan kreatif dan brief dari teks yang dibaca. | Permintaannya dapat ditutup dengan “Batalkan”. | tooltip |
| [Izinkan Putaran Tambahan · `pi.creative.request` `action_allow_more_revisions`](../../addons/clickerp_pi_creative/views/request_views.xml) | Sedang | Mengizinkan putaran revisi tambahan untuk permintaan ini. | Hitungan putaran dimulai dari nol dan hasilnya dapat dikirim ke review lagi. Tidak bisa dibatalkan. | dialog konfirmasi: “Ya, Izinkan Revisi Tambahan” |
| [Batalkan · `pi.creative.request` `action_cancel`](../../addons/clickerp_pi_creative/views/request_views.xml) | Sedang | Membatalkan permintaan kreatif ini; riwayatnya tetap tersimpan. | Persetujuan yang masih menunggu ikut dibatalkan. Klik “Buka Kembali”. | dialog konfirmasi: “Ya, Batalkan Permintaan” |
| [Duplikat & Ubah · `pi.creative.request` `action_duplicate`](../../addons/clickerp_pi_creative/views/request_views.xml) | Sedang | Membuat permintaan baru dengan isi brief yang sama. | Status, aset hasil, dan persetujuan tidak ikut disalin. Klik “Batalkan” pada salinannya. | tooltip |
| [Buka Brief · `pi.creative.request` `action_new_brief`](../../addons/clickerp_pi_creative/views/request_views.xml) | Sedang | Membuka brief draf, atau membuat revisi baru dari brief terakhir. | Brief yang lama tetap berlaku sampai revisinya ditandai siap. Selama revisinya belum ditandai siap, brief lama tidak berubah. | tooltip |
| [Buka Kembali · `pi.creative.request` `action_reopen`](../../addons/clickerp_pi_creative/views/request_views.xml) | Sedang | Membuka kembali permintaan yang dibatalkan. | Klik “Batalkan” lagi. | tooltip |
| [Mulai Produksi · `pi.creative.request` `action_start`](../../addons/clickerp_pi_creative/views/request_views.xml) | Sedang | Memulai produksi materi ini. | Bila belum ada pelaksananya, Anda yang dicatat. Untuk materi berharga, versi penawaran aktif disematkan pada permintaan. Klik “Batalkan” selama hasilnya belum diserahkan. | dialog konfirmasi: “Ya, Mulai Produksi” |
| [Kirim ke Review · `pi.creative.request` `action_submit_review`](../../addons/clickerp_pi_creative/views/request_views.xml) | Sedang | Mengirim hasil ke Manajer Kreatif untuk diputuskan. | Aset berstatus Draf atau Ditolak ikut dikirim dan terkunci selama ditinjau. Selama belum diputuskan, batalkan permintaan persetujuannya di Persetujuan. | dialog konfirmasi: “Ya, Kirim ke Review” |
| [`product.product` `action_pi_quick_brochure`](../../addons/clickerp_pi_creative/action_info.py) | Sedang | Menyusun brosur produk ini sebagai PDF dan menyimpannya sebagai aset draf. | Klik lagi hanya memperbarui brosur draf buatan tombol ini; berkas lain tidak disentuh. Aset drafnya dapat dihapus bila tidak dipakai. | tooltip |
| [Buat Brosur · `product.template` `action_pi_quick_brochure`](../../addons/clickerp_pi_creative/views/product_views.xml) | Sedang | Menyusun brosur produk ini sebagai PDF dan menyimpannya sebagai aset draf. | Klik lagi hanya memperbarui brosur draf buatan tombol ini; berkas lain tidak disentuh. Aset drafnya dapat dihapus bila tidak dipakai. | tooltip |

### clickerp_pi_creative_inquiry

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Permintaan Kreatif · `pi.inquiry` `action_new_creative_request`](../../addons/clickerp_pi_creative_inquiry/views/inquiry_views.xml) | Sedang | Membuat permintaan kreatif baru dari inquiry ini. | Produk, pelanggan, kebutuhan, tenggat, dan lampiran dibawa ke brief. Permintaannya dapat ditutup dengan “Batalkan”. | dialog konfirmasi: “Ya, Buat Permintaan Kreatif” |

### clickerp_pi_dossier

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan Masa Berlaku · `pi.document.validity.wizard` `action_apply`](../../addons/clickerp_pi_dossier/wizard/wizard_views.xml) | Sedang | Menyimpan masa berlaku dokumen produk ini. | Masa berlaku sebelumnya, bila ada, ditandai sudah diperbarui. Kelayakan produk dihitung ulang. Simpan lagi dengan tanggal yang benar. | tooltip |
| [Batalkan Verifikasi · `pi.product.spec` `action_unverify`](../../addons/clickerp_pi_dossier/views/spec_views.xml) | Sedang | Mencabut tanda terverifikasi pada spesifikasi ini. | Klik “Verifikasi” lagi. | tooltip |
| [Verifikasi · `pi.product.spec` `action_verify`](../../addons/clickerp_pi_dossier/views/spec_views.xml) | Sedang | Menyatakan nilai spesifikasi ini sesuai datasheet atau hasil uji, atas nama Anda. | Mengubah nilainya nanti membatalkan verifikasi. Klik “Batalkan Verifikasi”. | dialog konfirmasi: “Ya, Verifikasi Spesifikasi” |
| [Sudah Diperiksa / Tandai Sudah Diperiksa · `pi.spec.impact` `action_done`](../../addons/clickerp_pi_dossier/views/impact_views.xml) | Sedang | Menandai dampak perubahan spesifikasi ini sudah Anda periksa. | Bila tidak ada dampak lain yang terbuka, tanda perlu diperiksa pada aset atau katalog ikut hilang. Tidak ada tombol untuk membukanya lagi. | tooltip |
| [`product.product` `action_pi_prepare_core_specs`](../../addons/clickerp_pi_dossier/action_info.py) | Sedang | Menyiapkan baris kosong untuk spesifikasi inti kategori produk ini yang belum ada. | Baris yang tidak diperlukan dapat dihapus. | tooltip |
| [Siapkan Spesifikasi Inti · `product.template` `action_pi_prepare_core_specs`](../../addons/clickerp_pi_dossier/views/product_views.xml) | Sedang | Menyiapkan baris kosong untuk spesifikasi inti kategori produk ini yang belum ada. | Baris yang tidak diperlukan dapat dihapus. | tooltip |

### clickerp_pi_inquiry

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Isi Peluang · `crm.forecast.suggest` `action_apply`](../../addons/clickerp_pi_inquiry/wizard/forecast_suggest_views.xml) | Sedang | Mengisi nilai dan tanggal peluang dari penawaran yang ditampilkan. | Peluang yang baru saja diubah orang lain dilewati. Ubah lagi di peluangnya; nilai lama terlihat di riwayatnya. | tooltip |
| [Cocokkan Produk · `pi.inquiry` `action_analyze`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Rendah | Mencari produk yang cocok untuk semua kebutuhan yang belum masuk penawaran. | Tidak mengubah data lain. | tooltip |
| [Batalkan · `pi.inquiry` `action_cancel`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Sedang | Membatalkan inquiry ini. | Klik “Buka Kembali”. | dialog konfirmasi: “Ya, Batalkan Inquiry” |
| [Penawaran Cepat · `pi.inquiry` `action_quick_quote`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Sedang | Membuat penawaran draf dari kebutuhan yang produknya layak ditawarkan. | Penawarannya belum dikirim ke pelanggan. Penawaran drafnya dapat dibatalkan di dokumennya. | tooltip |
| [Buka Kembali · `pi.inquiry` `action_reopen`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Sedang | Membuka kembali inquiry yang dibatalkan atau gagal. | Alasan gagal dikosongkan dan dicatat di riwayat. Klik “Batalkan” atau tutup lagi. | tooltip |
| [Bagikan Hasil · `pi.inquiry` `action_share_result`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Sedang | Mengirim ringkasan hasil inquiry kepada pemohon internalnya. | Ringkasannya juga tercatat di riwayat inquiry. Pesan yang sudah terkirim tidak bisa ditarik. | tooltip |
| [Terapkan Preset · `pi.inquiry` `action_zf_apply_preset`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Sedang | Mengisi kolom yang masih kosong dari preset yang cocok. | Isian yang sudah Anda tulis tidak diubah. Ubah lagi isiannya. | tooltip |
| [Simpan sebagai Preset · `pi.inquiry` `action_zf_save_preset`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Sedang | Menyimpan isian dokumen ini sebagai preset untuk dipakai lagi. | Ubah atau hapus presetnya di daftar Preset Isian. | tooltip |
| [Usulan AI · `pi.inquiry.line` `action_ai_suggest`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Rendah | Meminta AI mengusulkan produk untuk kebutuhan ini; Anda tetap yang memilih. | Tidak mengubah data lain. | tooltip |
| [Cocokkan Produk · `pi.inquiry.line` `action_match`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Rendah | Mencari ulang produk yang cocok untuk kebutuhan ini. | Tidak mengubah data lain. | tooltip |
| [Perbarui Status · `pi.inquiry.line` `action_refresh`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Rendah | Menilai ulang status baris ini dari data produk sekarang. | Tidak mengubah data lain. | tooltip |
| [Minta Discovery · `pi.inquiry.line` `action_request_discovery`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Sedang | Meminta Purchasing mencarikan produk untuk kebutuhan ini. | Tugas pencarian dibuat; bila masih ada yang terbuka, tidak dibuat lagi. Tim Purchasing dapat menutup pencariannya dengan “Batalkan”. | tooltip |
| [Minta Revalidasi · `pi.inquiry.line` `action_request_revalidation`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Sedang | Membuat tugas untuk memeriksa ulang data komersial produk baris ini. | Bila sudah ada tugas yang terbuka, tidak dibuat lagi. Batalkan tugasnya di proyek Revalidasi Komersial. | tooltip |
| [Pilih · `pi.inquiry.match` `action_choose`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Sedang | Memakai produk ini untuk baris kebutuhan. | Klik “Pilih” pada produk lain. | tooltip |
| [Tolak · `pi.inquiry.match` `action_reject`](../../addons/clickerp_pi_inquiry/views/inquiry_views.xml) | Sedang | Menolak produk ini sebagai kecocokan, dengan alasan yang Anda tulis. | Bila produk ini sedang dipakai di baris, pilihannya dikosongkan. Klik “Pilih” untuk memakainya lagi. | tooltip |
| [Buat Penawaran · `pi.quick.quote` `action_create`](../../addons/clickerp_pi_inquiry/wizard/quick_quote_views.xml) | Sedang | Membuat penawaran draf dari produk di daftar ini. | Penawarannya belum dikirim ke pelanggan. Penawaran drafnya dapat dibatalkan di dokumennya. | tooltip |

### clickerp_pi_measure

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Setujui / Aktifkan Lagi · `pi.brand` `action_approve`](../../addons/clickerp_pi_measure/views/brand_views.xml) | Sedang | Menjadikan merek ini aktif, baik usulan baru maupun yang pernah dihentikan. | Klik “Tidak Diproduksi Lagi”. | tooltip |
| [Tidak Diproduksi Lagi · `pi.brand` `action_discontinue`](../../addons/clickerp_pi_measure/views/brand_views.xml) | Sedang | Menandai merek ini tidak diproduksi lagi. | Klik “Aktifkan Lagi”. | tooltip |
| [Tolak · `pi.brand` `action_reject`](../../addons/clickerp_pi_measure/views/brand_views.xml) | Sedang | Menolak usulan merek dan mengarsipkannya. | Ditolak bila merek ini masih dipakai produk. Tidak ada tombol untuk mengaktifkannya lagi. | tooltip |
| [Buat Kategori · `pi.category.proposal` `action_approve`](../../addons/clickerp_pi_measure/views/category_views.xml) | Sedang | Membuat kategori baru dari usulan ini. | Kategorinya langsung bisa dipakai semua orang. Usulan tidak bisa dibuka lagi; kategorinya dibetulkan di daftar kategori. | dialog konfirmasi: “Ya, Buat Kategori” |
| [Gabungkan · `pi.category.proposal` `action_merge`](../../addons/clickerp_pi_measure/views/category_views.xml) | Sedang | Memakai kategori yang sudah ada untuk usulan ini. | Nama usulan ditambahkan sebagai sinonim kategori itu. Tidak ada tombol untuk membuka usulan lagi. | tooltip |
| [Tolak · `pi.category.proposal` `action_reject`](../../addons/clickerp_pi_measure/views/category_views.xml) | Sedang | Menolak usulan kategori ini. | Tidak ada tombol untuk membuka usulan lagi. | tooltip |
| [Impor · `pi.measurement.lookup.import` `action_import`](../../addons/clickerp_pi_measure/wizard/wizard_views.xml) | Sedang | Mengimpor tabel konversi dari berkas. | Bila “Ganti Tabel Lama” dicentang, tabel lama yang isinya berbeda dinonaktifkan. Impor lagi berkas yang benar dengan “Ganti Tabel Lama”. | tooltip |
| [Verifikasi · `pi.self.verify.wizard` `action_confirm`](../../addons/clickerp_pi_measure/wizard/wizard_views.xml) | Sedang | Memverifikasi data yang Anda isi sendiri dengan alasan yang dicatat. | Data ditandai diverifikasi oleh pengisinya sendiri. Klik “Batalkan Verifikasi” pada datanya. | tooltip |

### clickerp_pi_pricing

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Hitung Ulang Harga · `pi.inquiry` `action_pricing_recalculate`](../../addons/clickerp_pi_pricing/views/inquiry_views.xml) | Rendah | Menghitung ulang harga semua baris inquiry dari aturan dan data sekarang. | Tidak mengubah data lain. | tooltip |
| [Tolak · `pi.price.override` `action_reject`](../../addons/clickerp_pi_pricing/views/override_views.xml) | Sedang | Menolak harga khusus yang diajukan. | Pemohon diberi tahu beserta alasan Anda. Keputusannya tetap; pemohon dapat mengajukan ulang. | tooltip |

### clickerp_pi_sourcing

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Salin Komponen Terakhir · `pi.cost.analysis` `action_copy_last_components`](../../addons/clickerp_pi_sourcing/views/cost_views.xml) | Sedang | Menyalin komponen biaya dari analisis terakhir ke analisis yang masih kosong ini. | Analisis dari pemasok yang sama didahulukan. Hapus atau ubah baris komponennya selama masih draf. | tooltip |
| [Buat Analisis Baru · `pi.cost.analysis` `action_new_analysis`](../../addons/clickerp_pi_sourcing/views/cost_views.xml) | Sedang | Membuat salinan draf dari analisis yang terkunci, atau membuka draf yang sudah ada. | Analisis yang lama tidak berubah. Selama masih draf, salinannya dapat dihapus. | tooltip |
| [Ajukan ke Finance · `pi.cost.analysis` `action_submit`](../../addons/clickerp_pi_sourcing/views/cost_views.xml) | Sedang | Mengajukan analisis biaya ini untuk disetujui Finance. | Permintaan persetujuan dibuat untuk penyetujunya. Selama belum diputuskan, klik “Buka Persetujuan” lalu “Batalkan”. | tooltip |
| [Buat Versi Draf · `pi.cost.to.version` `action_create`](../../addons/clickerp_pi_sourcing/wizard/wizard_views.xml) | Sedang | Membuat versi penawaran draf dari analisis biaya yang disetujui. | Masa berlaku dari kutipan dan analisisnya ikut dibuat. Harga belum berlaku sampai diajukan dan disetujui. Draf yang belum pernah diajukan dapat dihapus. | tooltip |
| [Minta Verifikasi Teknis · `pi.discovery.option` `action_request_technical`](../../addons/clickerp_pi_sourcing/views/discovery_views.xml) | Sedang | Meminta verifikasi teknis untuk kandidat ini. | Bila sudah ada yang menunggu, tidak dibuat lagi. Permintaan yang belum diputuskan dapat dihapus oleh Admin Produk. | tooltip |
| [Pilih · `pi.discovery.option` `action_select`](../../addons/clickerp_pi_sourcing/views/discovery_views.xml) | Sedang | Menandai kandidat ini sebagai yang terpilih. | Kandidat terpilih sebelumnya kembali menjadi dipertimbangkan. Klik “Pilih” pada kandidat lain. | tooltip |
| [Kandidat Ditemukan · `pi.discovery.request` `action_candidates_found`](../../addons/clickerp_pi_sourcing/views/discovery_views.xml) | Sedang | Menandai kandidat produk sudah ditemukan. | Tidak bisa kembali ke tahap pencarian; kandidat tetap dapat ditambah. | tooltip |
| [Mulai Cari · `pi.discovery.request` `action_start_search`](../../addons/clickerp_pi_sourcing/views/discovery_views.xml) | Sedang | Menandai pencarian produk ini sedang dikerjakan. | Bila belum ada penanggung jawab, Anda yang dicatat. Tidak bisa kembali ke Baru. Pencarian dapat ditutup dengan “Batalkan”. | tooltip |
| [Mulai Verifikasi Teknis · `pi.discovery.request` `action_start_verification`](../../addons/clickerp_pi_sourcing/views/discovery_views.xml) | Sedang | Meminta verifikasi teknis untuk semua kandidat yang belum ditolak. | Kandidat yang sudah punya verifikasi menunggu tidak dibuatkan lagi. Tidak bisa kembali ke tahap sebelumnya. Pencarian dapat ditutup dengan “Batalkan”. | tooltip |
| [Ekstrak Baris · `pi.quotation.extract` `action_extract`](../../addons/clickerp_pi_sourcing/wizard/wizard_views.xml) | Sedang | Meminta AI menyusun baris harga draf dari teks yang ditempel. | Baris yang sudah ada tidak digandakan. Ubah atau hapus barisnya selama kutipan belum diverifikasi. | tooltip |
| [Simpan · `pi.sourcing.settings` `action_save`](../../addons/clickerp_pi_sourcing/views/settings_views.xml) | Sedang | Menyimpan pengaturan sourcing untuk seluruh pengguna. | Ubah nilainya lalu simpan lagi. | tooltip |
| [Kirim · `pi.supplier.exception.request` `action_send`](../../addons/clickerp_pi_sourcing/views/supplier_order_views.xml) | Sedang | Meminta izin memesan ke pemasok yang belum memenuhi syarat. | Bila Anda sendiri berhak memutuskan, izinnya langsung disetujui; selain itu menunggu persetujuan. Permintaan yang masih menunggu dapat dibatalkan dari persetujuannya. | tooltip |
| [Mulai Tinjauan · `pi.supplier.profile` `action_start_review`](../../addons/clickerp_pi_sourcing/views/supplier_views.xml) | Sedang | Memulai tinjauan pemasok dan menyiapkan daftar periksa verifikasinya. | Status menjadi “Ditinjau”. Tidak ada tombol untuk kembali ke status sebelumnya. | tooltip |
| [Ajukan Persetujuan · `pi.supplier.profile` `action_submit_approval`](../../addons/clickerp_pi_sourcing/views/supplier_views.xml) | Sedang | Mengajukan pemasok yang lulus verifikasi untuk disetujui. | Permintaan persetujuan dibuat untuk penyetujunya. Selama belum diputuskan, klik “Buka Persetujuan” lalu “Batalkan”. | tooltip |
| [Buat Permintaan Pembelian / Buka Permintaan Pembelian · `pi.supplier.quotation` `action_create_purchase_order`](../../addons/clickerp_pi_sourcing/views/quotation_views.xml) | Sedang | Membuat permintaan pembelian dari kutipan ini, atau membuka yang belum dikonfirmasi. | Permintaan yang belum dikonfirmasi dapat dibatalkan di dokumennya. | tooltip |
| [Duplikat & Ubah · `pi.supplier.quotation` `action_duplicate_modify`](../../addons/clickerp_pi_sourcing/views/quotation_views.xml) | Sedang | Membuat kutipan baru dari pemasok yang sama dengan baris dan syarat tersalin. | Masa berlakunya digeser mulai hari ini. Kutipan lama tidak berubah. Selama belum diverifikasi, kutipan barunya dapat dihapus. | tooltip |
| [Buat Revisi · `pi.supplier.quotation` `action_revise`](../../addons/clickerp_pi_sourcing/views/quotation_views.xml) | Sedang | Membuat revisi kutipan ini, atau membuka revisi yang sudah ada. | Kutipan lama baru digantikan setelah revisinya diverifikasi. Selama belum diverifikasi, kutipan barunya dapat dihapus. | tooltip |
| [Verifikasi · `pi.supplier.quotation` `action_verify`](../../addons/clickerp_pi_sourcing/views/quotation_views.xml) | Sedang | Menyatakan harga kutipan ini sudah dicek dan boleh dipakai sebagai harga beli. | Harga beli produk diperbarui dari kutipan ini. Bila ini revisi, kutipan lamanya digantikan. Klik “Tarik” setelah mengisi alasan penarikan. | tooltip |
| [Terapkan Preset · `pi.supplier.quotation` `action_zf_apply_preset`](../../addons/clickerp_pi_sourcing/views/quotation_views.xml) | Sedang | Mengisi kolom yang masih kosong dari preset yang cocok. | Isian yang sudah Anda tulis tidak diubah. Ubah lagi isiannya. | tooltip |
| [Simpan sebagai Preset · `pi.supplier.quotation` `action_zf_save_preset`](../../addons/clickerp_pi_sourcing/views/quotation_views.xml) | Sedang | Menyimpan isian dokumen ini sebagai preset untuk dipakai lagi. | Ubah atau hapus presetnya di daftar Preset Isian. | tooltip |
| [Analisis Biaya · `pi.supplier.quotation.line` `action_create_analysis`](../../addons/clickerp_pi_sourcing/views/quotation_views.xml) | Sedang | Membuat analisis biaya draf dari baris ini, atau membuka yang sudah ada. | Lampiran kutipannya ikut disalin. Selama masih draf, analisisnya dapat dihapus. | tooltip |
| [Tangguhkan · `pi.supplier.suspend` `action_suspend`](../../addons/clickerp_pi_sourcing/views/supplier_order_views.xml) | Sedang | Menangguhkan pemasok ini dengan alasan yang Anda tulis. | Statusnya menjadi “Ditangguhkan” dan alasannya dicatat. Klik “Mulai Tinjauan” di profilnya, lalu verifikasi dan ajukan persetujuan lagi. | tooltip |
| [`product.product` `action_pi_request_commercial_evaluation`](../../addons/clickerp_pi_sourcing/action_info.py) | Sedang | Membuka evaluasi komersial yang menunggu; bila belum ada, dibuat yang baru. | Bila hasilnya gagal, produk tidak dapat disetujui. Evaluasi yang belum diputuskan dapat dihapus oleh Admin Produk. | tooltip |
| [Evaluasi Komersial · `product.template` `action_pi_request_commercial_evaluation`](../../addons/clickerp_pi_sourcing/views/verification_views.xml) | Sedang | Membuka evaluasi komersial yang menunggu; bila belum ada, dibuat yang baru. | Bila hasilnya gagal, produk tidak dapat disetujui. Evaluasi yang belum diputuskan dapat dihapus oleh Admin Produk. | tooltip |
| [Harga Tetap · `sale.order` `action_pi_keep_price`](../../addons/clickerp_pi_sourcing/views/quote_cost_views.xml) | Sedang | Memutuskan harga penawaran tetap walau modalnya naik. | Peringatan modal naik dihilangkan dan keputusannya dicatat di riwayat penawaran. Peringatannya tidak bisa dipanggil lagi; harga baris tetap dapat diubah di penawaran. | tooltip |

### clickerp_planning

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Terbitkan Saja · `clickerp.planning.send.wizard` `action_publish`](../../addons/clickerp_planning/wizard/wizard_views.xml) | Sedang | Menerbitkan shift pada rentang tanggal ini tanpa mengirim email. | Bila dipilih, shift yang bentrok dengan cuti menjadi shift terbuka. Klik “Jadikan Draf” pada shiftnya. | tooltip |
| [Simpan · `clickerp.planning.settings` `action_save`](../../addons/clickerp_planning/views/config_views.xml) | Sedang | Menyimpan aturan pelepasan shift untuk semua karyawan. | Ubah lagi pengaturannya. | tooltip |
| [Minta Tukar · `clickerp.planning.slot` `action_ask_switch`](../../addons/clickerp_planning/views/planning_views.xml) | Sedang | Menawarkan shift Anda untuk diambil rekan yang perannya sama. | Shift tetap milik Anda sampai ada yang mengambilnya. Klik “Batalkan Permintaan Tukar” selama belum diambil. | tooltip |
| [Rencana Otomatis · `clickerp.planning.slot` `action_auto_plan`](../../addons/clickerp_planning/views/planning_views.xml) | Sedang | Mengisi shift terbuka dengan karyawan yang perannya cocok dan sedang bebas. | Yang jam kerjanya paling sedikit pada minggu itu didahulukan. Ubah orangnya pada shift yang tidak cocok. | tooltip |
| [Batalkan Permintaan Tukar · `clickerp.planning.slot` `action_cancel_switch`](../../addons/clickerp_planning/views/planning_views.xml) | Sedang | Membatalkan permintaan tukar shift Anda. | Klik “Minta Tukar” lagi. | tooltip |
| [Terbitkan · `clickerp.planning.slot` `action_publish`](../../addons/clickerp_planning/views/planning_views.xml) | Sedang | Menerbitkan shift supaya terlihat oleh karyawan; tombol ini tidak mengirim email. | Klik “Jadikan Draf”. | tooltip |
| [Saya Ambil · `clickerp.planning.slot` `action_take_open`](../../addons/clickerp_planning/views/planning_views.xml) | Sedang | Mengambil shift terbuka ini menjadi shift Anda. | Bila pelepasan shift diaktifkan dan belum lewat batasnya, klik “Saya Tidak Bisa Hadir”. | tooltip |
| [Saya Ambil (Tukar) · `clickerp.planning.slot` `action_take_switch`](../../addons/clickerp_planning/views/planning_views.xml) | Sedang | Mengambil alih shift rekan yang minta ditukar. | Shift ini menjadi milik Anda. Tidak ada tombol untuk mengembalikannya. Minta tukar lagi atau hubungi pengatur jadwal. | tooltip |
| [Saya Tidak Bisa Hadir · `clickerp.planning.slot` `action_unassign`](../../addons/clickerp_planning/views/planning_views.xml) | Sedang | Melepas shift Anda sehingga menjadi shift terbuka. | Selama masih terbuka, ambil lagi dengan “Saya Ambil”. | tooltip |
| [Jadikan Draf · `clickerp.planning.slot` `action_unpublish`](../../addons/clickerp_planning/views/planning_views.xml) | Sedang | Mengembalikan shift ke draf. | Klik “Terbitkan” lagi. | tooltip |
| [Terapkan Preset · `clickerp.planning.slot` `action_zf_apply_preset`](../../addons/clickerp_planning/views/planning_views.xml) | Sedang | Mengisi kolom yang masih kosong dari preset yang cocok. | Isian yang sudah Anda tulis tidak diubah. Ubah lagi isiannya. | tooltip |
| [Simpan sebagai Preset · `clickerp.planning.slot` `action_zf_save_preset`](../../addons/clickerp_planning/views/planning_views.xml) | Sedang | Menyimpan isian dokumen ini sebagai preset untuk dipakai lagi. | Ubah atau hapus presetnya di daftar Preset Isian. | tooltip |

### clickerp_plm

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Periksa Lagi · `clickerp.eco` `action_check_impact`](../../addons/clickerp_plm/views/plm_views.xml) | Rendah | Memperbarui daftar order dan pembelian yang terdampak perubahan ini. | Tidak mengubah data lain. | tooltip |
| [Bandingkan Perubahan · `clickerp.eco` `action_compute_changes`](../../addons/clickerp_plm/views/plm_views.xml) | Rendah | Membandingkan revisi dengan resep lama dan memperbarui daftar perubahan serta order terdampak. | Tidak mengubah data lain. | tooltip |
| [Sisanya: Lanjut Resep Lama · `clickerp.eco` `action_impact_keep`](../../addons/clickerp_plm/views/impact_views.xml) | Sedang | Menandai semua order yang belum diputuskan tetap memakai resep lama. | Keputusan tiap baris masih bisa diubah sebelum diterapkan. | tooltip |
| [Sisanya: Perbarui · `clickerp.eco` `action_impact_update`](../../addons/clickerp_plm/views/impact_views.xml) | Sedang | Menandai semua order yang belum diputuskan untuk diperbarui saat perubahan diterapkan. | Keputusan tiap baris masih bisa diubah sebelum diterapkan. | tooltip |
| [Buat / Buka Revisi BoM · `clickerp.eco` `action_new_revision`](../../addons/clickerp_plm/views/plm_views.xml) | Sedang | Membuat salinan resep untuk diubah, atau membuka yang sudah dibuat. | Resep lama tetap berlaku sampai perubahannya diterapkan. “Batalkan” menghapus revisi yang belum dipakai. | tooltip |
| [Tahap Berikutnya · `clickerp.eco` `action_next_stage`](../../addons/clickerp_plm/views/plm_views.xml) | Sedang | Memajukan ECO ke tahap berikutnya. | Bila tahap itu perlu persetujuan, penyetujunya mendapat tugas. Tidak ada tombol mundur satu tahap; hanya bisa “Batalkan” lalu “Kembalikan ke Draf”. | tooltip |
| [Kembalikan ke Draf · `clickerp.eco` `action_reset`](../../addons/clickerp_plm/views/plm_views.xml) | Sedang | Membuka lagi ECO yang batal, mulai dari tahap pertama. | Persetujuan lama dihapus. Klik “Batalkan” lagi. | tooltip |
| [Setujui · `clickerp.eco.approval` `action_approve`](../../addons/clickerp_plm/views/plm_views.xml) | Sedang | Menyetujui perubahan teknik ini atas nama Anda. | Keputusan dan waktunya dicatat di riwayat. Bila penerapannya terjadwal dan semua syarat terpenuhi, resepnya diganti saat tanggalnya tiba. Klik “Tolak” selama perubahannya belum diterapkan. | tooltip |
| [Tolak · `clickerp.eco.approval` `action_reject`](../../addons/clickerp_plm/views/plm_views.xml) | Sedang | Menolak perubahan teknik ini atas nama Anda. | Klik “Setujui” bila kemudian disetujui. | tooltip |
| [Ajukan ECO · `mrp.bom` `action_new_eco`](../../addons/clickerp_plm/views/plm_views.xml) | Sedang | Membuat usulan perubahan teknik (ECO) baru untuk resep ini. | Klik “Batalkan” di ECO-nya. | tooltip |

### clickerp_po_match

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Terima Perbedaan · `clickerp.po.match` `action_accept`](../../addons/clickerp_po_match/views/po_match_views.xml) | Sedang | Menyimpan PO sebagai diterima walau berbeda dari penawaran, dengan alasan. | Nomor PO dan daftar perbedaannya dicatat di pesanan. Hasil yang disimpan tidak bisa diubah. Mulai lagi lewat “Cocokkan PO” di penawaran. | tooltip |
| [Simpan, PO Sesuai · `clickerp.po.match` `action_match`](../../addons/clickerp_po_match/views/po_match_views.xml) | Sedang | Menyimpan hasil bahwa PO pelanggan sesuai dengan penawaran. | Nomor PO dicatat di pesanan. Hasil yang disimpan tidak bisa diubah. Mulai lagi lewat “Cocokkan PO” di penawaran. | tooltip |
| [Baca PO / Baca Ulang · `clickerp.po.match` `action_read`](../../addons/clickerp_po_match/views/po_match_views.xml) | Sedang | Membaca berkas atau tempelan PO dan memasangkan barisnya dengan penawaran. | Baris PO yang sudah ada diganti dengan hasil bacaan. Perbaiki barisnya di tabel, atau baca ulang. | tooltip |
| [Revisi, Isi Sendiri · `clickerp.po.match` `action_revise`](../../addons/clickerp_po_match/views/po_match_views.xml) | Sedang | Menyimpan perbedaan PO lalu membuka penawaran sebagai revisi untuk Anda isi sendiri. | Klik “Batalkan Revisi” di penawaran selama isinya belum diubah. | tooltip |
| [Revisi, Isi dari PO · `clickerp.po.match` `action_revise_fill`](../../addons/clickerp_po_match/views/po_match_views.xml) | Sedang | Membuka revisi penawaran dan mengisi jumlah serta harga mengikuti PO. | Yang tidak jelas dibiarkan dan disebutkan supaya Anda periksa. Ubah lagi barisnya di draf revisi, atau kembalikan angkanya lalu klik “Batalkan Revisi”. | tooltip |
| [Ketik Sendiri · `clickerp.po.match` `action_type`](../../addons/clickerp_po_match/views/po_match_views.xml) | Sedang | Menyiapkan daftar barang dari penawaran supaya jumlah dan harga PO diketik sendiri. | Barisnya bisa diubah di tabel. | tooltip |

### clickerp_product_dedupe

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Bukan Duplikat · `product.category.duplicate.pair` `action_not_duplicate`](../../addons/clickerp_product_dedupe/views/pair_views.xml) | Sedang | Menandai pasangan ini memang dua data berbeda. | Pasangannya tidak muncul lagi di antrean tinjauan. Klik “Tinjau Lagi”. | tooltip |
| [Tinjau Lagi · `product.category.duplicate.pair` `action_reopen`](../../addons/clickerp_product_dedupe/views/pair_views.xml) | Sedang | Mengembalikan pasangan ini ke antrean tinjauan. | Klik “Bukan Duplikat” lagi. | tooltip |
| [Pindai Sekarang · `product.category.duplicate.pair` `action_scan_now`](../../addons/clickerp_product_dedupe/views/pair_views.xml) | Rendah | Memeriksa ulang data untuk mencari pasangan yang diduga ganda; tidak menggabungkan apa pun. | Tidak mengubah data lain. | tooltip |
| [Bukan Duplikat · `product.duplicate.pair` `action_not_duplicate`](../../addons/clickerp_product_dedupe/views/pair_views.xml) | Sedang | Menandai pasangan ini memang dua data berbeda. | Pasangannya tidak muncul lagi di antrean tinjauan. Klik “Tinjau Lagi”. | tooltip |
| [Tinjau Lagi · `product.duplicate.pair` `action_reopen`](../../addons/clickerp_product_dedupe/views/pair_views.xml) | Sedang | Mengembalikan pasangan ini ke antrean tinjauan. | Klik “Bukan Duplikat” lagi. | tooltip |
| [Pindai Sekarang · `product.duplicate.pair` `action_scan_now`](../../addons/clickerp_product_dedupe/views/pair_views.xml) | Rendah | Memeriksa ulang data untuk mencari pasangan yang diduga ganda; tidak menggabungkan apa pun. | Tidak mengubah data lain. | tooltip |

### clickerp_project

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Buat Proyek · `clickerp.install.project` `action_create`](../../addons/clickerp_project/views/install_views.xml) | Sedang | Membuat proyek instalasi pesanan ini dari templat yang dipilih. | Proyek yang terlanjur dibuat bisa diarsipkan di aplikasi Proyek. | tooltip |
| [Buat Tugas · `clickerp.task.create` `action_create`](../../addons/clickerp_project/views/task_create_views.xml) | Sedang | Membuat tugas yang tertaut ke dokumen ini. | Tugasnya bisa dibatalkan dari daftar tugas. | tooltip |
| [Buat & Buka · `clickerp.task.create` `action_create_open`](../../addons/clickerp_project/views/task_create_views.xml) | Sedang | Membuat tugas yang tertaut ke dokumen ini, lalu membukanya. | Tugasnya bisa dibatalkan. | tooltip |
| [Buat Proyek Instalasi · `sale.order` `action_create_install_project`](../../addons/clickerp_project/views/install_views.xml) | Sedang | Membuat proyek instalasi dari templat untuk pesanan ini, atau membuka yang sudah ada. | Bila ada beberapa templat, Anda memilih dulu. Proyek yang terlanjur dibuat bisa diarsipkan di aplikasi Proyek. | tooltip |

### clickerp_publish

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Minta Admin Produk / Minta Purchasing Mengisi · `clickerp.product.readiness` `action_ask`](../../addons/clickerp_publish/views/readiness_views.xml) | Sedang | Meminta orang yang berwenang melengkapi syarat ini lewat tugas di produknya. | Tenggatnya tiga hari. Permintaan yang sama ke orang yang sama tidak dibuat dua kali. Tugasnya dapat dibatalkan di catatan produk. | tooltip |
| [Hitung Ulang · `clickerp.product.readiness` `action_recompute`](../../addons/clickerp_publish/views/readiness_views.xml) | Rendah | Menghitung ulang kesiapan produk ini untuk website dari datanya sekarang. | Tidak mengubah data lain. | tooltip |
| [Tetapkan · `clickerp.publish.plan` `action_apply`](../../addons/clickerp_publish/wizard/wizard_views.xml) | Sedang | Menetapkan rencana tampil produk yang dipilih di website yang dipilih. | Rencana yang sudah ada diperbarui; yang belum ada dibuat. Alamat halaman dan publikasinya tidak diubah. Tetapkan lagi dengan pilihan yang benar. | tooltip |
| [Isi Foto Utama · `clickerp.publish.policy` `action_fill_photos`](../../addons/clickerp_publish/views/policy_views.xml) | Sedang | Mengisi foto utama produk yang belum berfoto dengan foto yang sudah disetujui. | Foto yang sudah dipasang tidak diubah. Bila masih ada sisa, klik sekali lagi. Ganti atau hapus foto di halaman produknya satu per satu. | dialog konfirmasi: “Ya, Isi Foto Produk” |
| [Kirim · `clickerp.service.request` `action_send`](../../addons/clickerp_publish/wizard/wizard_views.xml) | Sedang | Mengirim permintaan layanan ini ke tim pelaksana. | Ditolak bila layanan yang sama masih berjalan. Selama belum dikerjakan, pemohon dapat menariknya dengan “Tarik Permintaan”. | tooltip |
| [Tetap Kirim · `clickerp.service.request` `action_send_anyway`](../../addons/clickerp_publish/wizard/wizard_views.xml) | Sedang | Mengirim permintaan baru walau yang serupa masih berjalan. | Selama belum dikerjakan, pemohon dapat menariknya dengan “Tarik Permintaan”. | tooltip |
| [Tarik Permintaan · `pi.creative.request` `action_withdraw`](../../addons/clickerp_publish/views/request_views.xml) | Sedang | Menarik permintaan Anda sendiri yang belum dikerjakan; permintaannya dibatalkan. | Riwayatnya tetap tersimpan. Tim pelaksana dapat membukanya lagi dengan “Buka Kembali”. | dialog konfirmasi: “Ya, Tarik Permintaan” |

### clickerp_purchase_match

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Potong · `account.move.line` `action_vendor_dp_deduct`](../../addons/clickerp_purchase_match/views/account_move_views.xml) | Sedang | Menambahkan baris potongan uang muka ke tagihan draf ini. | Hapus baris potongannya selama tagihan masih draf. | tooltip |

### clickerp_quality

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Gagal · `clickerp.quality.check` `do_fail`](../../addons/clickerp_quality/views/quality_views.xml) | Sedang | Menandai pemeriksaan ini gagal dan membuat peringatan mutu bila belum ada. | Bila pemeriksaannya wajib, barangnya ditahan agar tidak masuk stok atau terkirim sebelum diputuskan. Klik “Periksa Ulang” untuk menilai ulang; peringatan mutunya tetap ada. | tooltip |
| [Lulus / Konfirmasi Hasil Ukur · `clickerp.quality.check` `do_pass`](../../addons/clickerp_quality/views/quality_views.xml) | Sedang | Menandai pemeriksaan ini lulus, dengan waktu dan nama pemeriksanya. | Klik “Periksa Ulang” untuk menilai ulang. | tooltip |
| [Periksa Ulang · `clickerp.quality.check` `do_reset`](../../addons/clickerp_quality/views/quality_views.xml) | Sedang | Mengosongkan hasil pemeriksaan supaya bisa dinilai ulang. | Bila barang gagalnya belum divalidasi, keputusan karantina atau pelepasannya ikut dibatalkan. Klik “Lulus” atau “Gagal” lagi. | tooltip |
| [Tandai Lulus · `clickerp.quality.pass.wizard` `action_confirm`](../../addons/clickerp_quality/views/unit_views.xml) | Sedang | Menandai lulus semua pemeriksaan yang sudah memenuhi syarat di daftar ini. | Klik “Periksa Ulang” pada pemeriksaan yang keliru. | tooltip |
| [Terapkan Preset · `clickerp.quality.point` `action_zf_apply_preset`](../../addons/clickerp_quality/views/quality_views.xml) | Sedang | Mengisi kolom yang masih kosong dari preset yang cocok. | Isian yang sudah Anda tulis tidak diubah. Ubah lagi isiannya. | tooltip |
| [Simpan sebagai Preset · `clickerp.quality.point` `action_zf_save_preset`](../../addons/clickerp_quality/views/quality_views.xml) | Sedang | Menyimpan isian dokumen ini sebagai preset untuk dipakai lagi. | Ubah atau hapus presetnya di daftar Preset Isian. | tooltip |

### clickerp_quotation

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Tarik Pengajuan · `clickerp.quotation.discount` `action_cancel_request`](../../addons/clickerp_quotation/views/discount_views.xml) | Sedang | Menarik pengajuan diskon yang masih menunggu keputusan. | Ajukan lagi lewat “Ajukan Diskon” di penawaran. | tooltip |
| [Tolak · `clickerp.quotation.discount` `action_reject`](../../addons/clickerp_quotation/views/discount_views.xml) | Sedang | Menolak diskon yang diajukan; harga penawaran tidak berubah. | Pemohon diberi tahu beserta alasannya. Sales dapat mengajukan diskon baru. | tooltip |
| [Ajukan / Ajukan Saja · `clickerp.quotation.discount.wizard` `action_submit`](../../addons/clickerp_quotation/views/discount_views.xml) | Sedang | Mengajukan harga baru; yang masih di atas batas langsung dipakai tanpa persetujuan. | Harga di bawah batas belum berubah sampai penyetuju memutuskan. Pengajuan yang masih menunggu bisa ditarik dengan “Tarik Pengajuan”. Harga yang sudah dipakai diubah di penawaran. | tooltip |
| [Ajukan & Setujui · `clickerp.quotation.discount.wizard` `action_submit_approve`](../../addons/clickerp_quotation/views/discount_views.xml) | Sedang | Mengajukan diskon sekaligus menyetujuinya sendiri. | Riwayatnya ditandai disetujui sendiri. Penawaran yang sudah terkirim kembali ke draf sebagai revisi baru. Persetujuan tidak bisa ditarik. Bila keliru, ubah lagi harganya di penawaran atau pesanan. | tooltip |
| [Batalkan Revisi · `sale.order` `action_quote_cancel_revision`](../../addons/clickerp_quotation/views/sale_views.xml) | Sedang | Membatalkan revisi yang belum mengubah isi, sehingga versi terkirim berlaku lagi. | Penawarannya kembali berstatus terkirim. Klik “Buat Revisi” lagi. | tooltip |
| [Buat Revisi · `sale.order` `action_quote_revise`](../../addons/clickerp_quotation/views/sale_views.xml) | Sedang | Membuka lagi penawaran terkirim sebagai draf dengan nomor revisi berikutnya. | Pelanggan tidak bisa menyetujui versi lama sampai revisinya dikirim. Klik “Batalkan Revisi” selama isinya belum diubah. | tooltip |
| [Pakai Harga Disetujui · `sale.order` `action_use_approved_price`](../../addons/clickerp_quotation/views/sale_views.xml) | Sedang | Memakai harga yang sudah disetujui dan menyesuaikan jumlah barang dengan syaratnya. | Penawaran yang sudah terkirim kembali ke draf sebagai revisi baru. Pesanan yang sudah dikonfirmasi langsung memakai harga itu. Harga dan jumlah bisa diubah lagi di baris pesanan; harga di bawah batas perlu diajukan ulang. | tooltip |

### clickerp_rental

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Tagihkan Hari Tambahan · `clickerp.rental` `action_bill_late`](../../addons/clickerp_rental/views/rental_views.xml) | Sedang | Menambahkan baris biaya hari tambahan ke pesanan pelanggan. | Keputusan ini tidak bisa dibuka lagi; jumlah barisnya bisa diubah di pesanan selama belum difakturkan. | tooltip |
| [Kembalikan Deposit · `clickerp.rental` `action_return_deposit`](../../addons/clickerp_rental/views/rental_views.xml) | Sedang | Menyiapkan pengembalian deposit: pembayaran draf untuk kas, pengajuan untuk bank. | Selama belum diposting atau disetujui, pengembaliannya bisa dibatalkan. | tooltip |
| [Perpanjang · `clickerp.rental.extend` `action_confirm`](../../addons/clickerp_rental/wizard/wizard_views.xml) | Sedang | Memperpanjang tanggal kembali sewa. | Bila ada biaya, ditambahkan sebagai baris di pesanan. Tidak ada tombol untuk memendekkan lagi. | tooltip |
| [Masukkan ke Penawaran · `clickerp.rental.plan` `action_confirm`](../../addons/clickerp_rental/wizard/wizard_views.xml) | Sedang | Memasukkan sewa alat dan tanggalnya ke penawaran. | Ubah atau hapus baris sewanya selama penawaran masih bisa diubah. | tooltip |
| [Serahkan / Terima Kembali · `clickerp.rental.step` `action_confirm`](../../addons/clickerp_rental/wizard/wizard_views.xml) | Sedang | Mencatat penyerahan, penerimaan kembali, atau keputusan tidak menagih hari tambahan. | Penerimaan kembali yang terlambat mengusulkan biaya tambahan. Catatan yang sudah disimpan tidak bisa ditarik. | tooltip |

### clickerp_return_claim

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Buka Kasus Retur · `clickerp.helpdesk.ticket` `action_return_case`](../../addons/clickerp_return_claim/views/ticket_views.xml) | Sedang | Membuka kasus retur untuk tiket ini; dibuat satu kali bila belum ada. | Kasusnya diisi dari barang, pengiriman, dan uraian tiket. Kasusnya tidak bisa dibuang dari tiket ini; isinya masih bisa diubah. | tooltip |
| [Disetujui Pemasok · `clickerp.quality.alert` `action_claim_accepted`](../../addons/clickerp_return_claim/views/alert_views.xml) | Sedang | Mencatat bahwa pemasok menyetujui klaim ini. | Tidak ada tombol untuk mengubahnya kembali. | tooltip |
| [Ditolak Pemasok · `clickerp.quality.alert` `action_claim_rejected`](../../addons/clickerp_return_claim/views/alert_views.xml) | Sedang | Mencatat bahwa pemasok menolak klaim ini. | Klik “Sudah Diajukan” bila klaimnya diajukan lagi. | tooltip |
| [Sudah Diajukan · `clickerp.quality.alert` `action_claim_sent`](../../addons/clickerp_return_claim/views/alert_views.xml) | Sedang | Mencatat bahwa klaim sudah diajukan ke pemasok hari ini. Tidak mengirim email. | Lanjutkan dengan “Disetujui Pemasok” atau “Ditolak Pemasok”; tidak ada tombol untuk kembali ke belum diajukan. | tooltip |
| [Tidak Diklaim · `clickerp.quality.alert` `action_claim_skip`](../../addons/clickerp_return_claim/views/alert_views.xml) | Sedang | Mencatat bahwa barang ini tidak diklaim ke pemasok. | Klik “Sudah Diajukan” bila kemudian diklaim. | tooltip |
| [Nota Kredit Pelanggan · `clickerp.quality.alert` `action_customer_refund`](../../addons/clickerp_return_claim/views/alert_views.xml) | Sedang | Membuat draf nota kredit pelanggan untuk barang bermasalah. Belum diposting. | Harga, diskon, dan pajaknya mengikuti faktur asal. Bila dokumennya sudah ada, dokumen itu yang dibuka. Drafnya bisa dibatalkan atau dihapus sebelum diposting. | tooltip |
| [Retur dari Pelanggan · `clickerp.quality.alert` `action_customer_return`](../../addons/clickerp_return_claim/views/alert_views.xml) | Sedang | Menyiapkan transfer retur dari pelanggan sebanyak jumlah bermasalah. | Transfernya langsung dikonfirmasi; stok baru bergeser setelah divalidasi Gudang. Bila dokumennya sudah ada, dokumen itu yang dibuka. Batalkan transfernya selama belum divalidasi. | tooltip |
| [Nota Kredit Pemasok · `clickerp.quality.alert` `action_vendor_refund`](../../addons/clickerp_return_claim/views/alert_views.xml) | Sedang | Membuat draf nota kredit pemasok untuk barang bermasalah. Belum diposting. | Harga, diskon, dan pajaknya mengikuti tagihan asal. Bila dokumennya sudah ada, dokumen itu yang dibuka. Drafnya bisa dibatalkan atau dihapus sebelum diposting. | tooltip |
| [Retur ke Pemasok · `clickerp.quality.alert` `action_vendor_return`](../../addons/clickerp_return_claim/views/alert_views.xml) | Sedang | Menyiapkan transfer retur ke pemasok sebanyak jumlah bermasalah. | Transfernya dikonfirmasi dan stoknya dipesankan, termasuk yang di karantina. Stok baru berkurang setelah divalidasi Gudang. Bila dokumennya sudah ada, dokumen itu yang dibuka. Batalkan transfernya selama belum divalidasi. | tooltip |

### clickerp_roles

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [`account.autopost.bills.wizard` `action_ask_later`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Tetap memeriksa tagihan pemasok ini sendiri, dan ditanya lagi lain kali. | Ubah pilihan rekam otomatisnya di kontak pemasok, bagian pembukuan. | tooltip |
| [`account.autopost.bills.wizard` `action_automate_partner`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Mulai sekarang tagihan pemasok ini yang diisi dari berkas langsung direkam tanpa diperiksa. | Ubah pilihan rekam otomatisnya di kontak pemasok, bagian pembukuan. | tooltip |
| [`account.autopost.bills.wizard` `action_never_automate_partner`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Selalu memeriksa tagihan pemasok ini sendiri, dan tidak ditanya lagi. | Ubah pilihan rekam otomatisnya di kontak pemasok, bagian pembukuan. | tooltip |
| [`account.batch.payment` `clickerp_roles.action_server_request_approval_batch`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengajukan dokumen terpilih ke penyetuju. | Yang tidak perlu disetujui dilewati. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [`account.financial.year.op` `action_save_onboarding_fiscal_year`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Menyimpan awal pembukuan dan akhir tahun buku perusahaan. | Ubah lagi di pengaturan pembukuan. | tooltip |
| [`account.move` `account.action_move_block_payment`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menahan pembayaran faktur ini, atau melepas tahanannya. | Jalankan tindakan yang sama sekali lagi. | tooltip |
| [`account.move` `account.action_move_switch_move_type`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengubah dokumen draf dari faktur menjadi nota kredit, atau sebaliknya. | Nomor drafnya dikosongkan. Jalankan tindakan yang sama sekali lagi. | tooltip |
| [`account.move` `account_edi_ubl_cii.action_group_ungroup_lines_by_tax`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menggabungkan baris tagihan impor per pajak, atau mengurainya lagi. | Jalankan tindakan yang sama sekali lagi. | tooltip |
| [`account.move` `action_activate_currency`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Mengaktifkan mata uang dokumen ini supaya bisa dipakai. | Nonaktifkan lagi di pengaturan Mata Uang. | tooltip |
| [`account.move` `action_update_fpos_values`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Menghitung ulang pajak dan akun tiap baris menurut posisi fiskal yang dipilih. | Pajak dan akun yang diubah sendiri di baris ikut tertimpa. Pilih posisi fiskal semula, lalu klik lagi, atau ubah barisnya. | tooltip |
| [`account.move` `button_draft`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Mengeluarkan dokumen dari pembukuan sementara supaya bisa diperbaiki. | Selama draf, dokumen ini tidak dihitung di laporan keuangan. Bukti potong dan jadwal penangguhan yang masih draf untuk dokumen ini ikut dibatalkan atau dihapus. Klik “Rekam” atau “Konfirmasi” lagi setelah diperbaiki. | tooltip |
| [`account.move` `l10n_id.action_fetch_qris_status`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memeriksa apakah faktur sudah dibayar lewat QRIS. | Yang sudah dibayar langsung dicatat pembayarannya. Pembayaran yang tercatat bisa dikembalikan ke draf. | tooltip |
| [`account.move` `l10n_id_efaktur_coretax.dowload_efaktur_action`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengunduh berkas e-Faktur untuk faktur terpilih. | Bila belum ada, dokumen e-Faktur dibuat lebih dulu. Dokumennya bisa dibuat ulang setelah datanya diperbaiki. | tooltip |
| [`account.move` `refresh_invoice_currency_rate`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Mengganti kurs dokumen dengan kurs yang berlaku pada tanggalnya. | Ketik lagi kurs yang diinginkan. | tooltip |
| [`account.move.line` `clickerp_account_asset.action_clickerp_create_asset_from_lines`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat aset dari item jurnal debit terpilih. | Batalkan asetnya. | tooltip |
| [`account.payment` `action_draft`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Mengembalikan pembayaran ke draf supaya bisa diperbaiki. Jurnalnya ikut menjadi draf. | Selama draf, uangnya tidak dihitung di saldo jurnal. Klik “Konfirmasi” lagi. | tooltip |
| [`account.payment` `action_reject`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Menandai pembayaran yang sudah dikirim ternyata ditolak bank. | Jurnalnya belum berubah. Klik “Reset ke Draft”. | tooltip |
| [`account.payment` `action_validate`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Menandai pembayaran sudah cocok dengan rekening bank. | Klik “Reset ke Draft” selama tanggalnya belum dikunci. | tooltip |
| [`account.payment` `clickerp_payment_batch.action_clickerp_create_batch_server`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengumpulkan pembayaran terpilih menjadi satu batch. | Keluarkan pembayarannya dari batch. | tooltip |
| [`account.payment` `mark_as_sent`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Menandai pembayaran sudah dikirim ke bank atau diserahkan. Hanya tanda, jurnalnya tetap. | Klik tombol pembatal tandanya di tempat yang sama. | tooltip |
| [`account.payment` `unmark_as_sent`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Menghapus tanda terkirim di pembayaran ini. Jurnalnya tetap. | Klik “Tandai sebagai Terkirim”. | tooltip |
| [`account.reconcile.model` `action_set_auto_reconcile`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Menjalankan aturan ini otomatis pada mutasi bank yang cocok, tanpa menunggu Anda. | Klik “Tetapkan Manual”. | tooltip |
| [`account.reconcile.model` `action_set_manual`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Menjadikan aturan ini hanya saran. Mutasi bank tidak lagi dicocokkan otomatis olehnya. | Klik “Otomatiskan”. | tooltip |
| [`base.document.layout` `action_configure_later`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Melanjutkan mencetak dengan tampilan bawaan. Susunan yang pernah dipilih dilepas. | Pilih lagi susunannya di pengaturan tata letak dokumen. | tooltip |
| [`base.document.layout` `document_layout_save`](../../addons/clickerp_roles/action_info/pembukuan.py) | Sedang | Menyimpan tampilan dokumen: logo, warna, dan susunannya, untuk semua cetakan perusahaan. | Buka lagi tata letak dokumen dan ubah. | tooltip |
| [`base.enable.profiling.wizard` `submit`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengizinkan perekaman kinerja sampai waktu yang dipilih. | Ubah lagi batas waktunya. | tooltip |
| [`base.language.import` `import_lang`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengimpor terjemahan dari berkas dan menyalakan bahasanya. | Bila “timpa” dicentang, terjemahan yang ada diganti. Impor lagi berkas yang benar. | tooltip |
| [`base.module.update` `update_module`](../../addons/clickerp_roles/action_info/inti_lain.py) | Rendah | Membaca ulang daftar modul yang tersedia di server. | Tidak mengubah data lain. | tooltip |
| [`base.module.upgrade` `upgrade_module_cancel`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membatalkan jadwal pasang, perbarui, dan copot modul yang menunggu. | Jadwalkan lagi dari daftar aplikasi. | tooltip |
| [`base.partner.merge.automatic.wizard` `action_skip`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Melewati kelompok ini tanpa menggabungkannya. | Cari lagi kontak kembar. | tooltip |
| [`base.partner.merge.automatic.wizard` `action_start_manual_process`](../../addons/clickerp_roles/action_info/inti_lain.py) | Rendah | Mencari kelompok kontak kembar untuk diperiksa satu per satu. | Tidak mengubah data lain. | tooltip |
| [`bill.to.po.wizard` `action_add_downpayment`](../../addons/clickerp_roles/action_info/pembelian.py) | Sedang | Mencatat baris tagihan yang dipilih sebagai uang muka di PO, atau di PO baru bila belum dipilih. | Hapus baris uang mukanya dari PO. | tooltip |
| [`bill.to.po.wizard` `action_add_to_po`](../../addons/clickerp_roles/action_info/pembelian.py) | Sedang | Menambahkan baris tagihan yang dipilih ke PO, atau ke PO baru bila belum dipilih. | PO itu langsung dikonfirmasi. Baris tagihannya ditautkan ke baris PO tersebut. Batalkan PO-nya, atau hapus barisnya dan tautannya. | tooltip |
| [`calendar.attendee` `do_accept`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menandai undangan ini diterima dan mencatatnya di acara. | Pilih “Tolak” atau “Tidak pasti”. | tooltip |
| [`calendar.attendee` `do_decline`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menandai undangan ini ditolak dan mencatatnya di acara. | Pilih “Terima”. | tooltip |
| [`calendar.attendee` `do_tentative`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menandai kehadiran di acara ini masih belum pasti. | Pilih “Terima” atau “Tolak”. | tooltip |
| [`calendar.event` `action_sendmail`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengirim email undangan ke peserta acara ini. | Tidak ada yang terkirim bila akun Anda belum punya alamat email. Tidak bisa ditarik setelah terkirim. | tooltip |
| [`calendar.event.archive.or.unlink.wizard` `action_archive`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengarsipkan acara sesuai pilihan pengulangannya, tanpa mengirim pemberitahuan. | Acaranya bisa dikembalikan dari daftar yang diarsipkan. | tooltip |
| [`calendar.event.multi.archive.or.unlink.wizard` `action_archive`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengarsipkan semua acara terpilih, tanpa mengirim pemberitahuan. | Acaranya bisa dikembalikan dari daftar yang diarsipkan. | tooltip |
| [`change.password.own` `change_password`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengganti kata sandi Anda. | Perangkat lain harus masuk lagi. Ganti lagi kata sandinya. | tooltip |
| [`change.password.wizard` `change_password_button`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengganti kata sandi pengguna yang diisi. | Pengguna itu harus masuk lagi di perangkat lain. Ganti lagi kata sandinya. | tooltip |
| [`change.production.qty` `change_prod_qty`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengubah jumlah yang akan dibuat. Kebutuhan komponennya ikut disesuaikan. | Jadwal operasinya dihitung ulang bila sudah direncanakan. Ubah lagi jumlahnya lewat jendela yang sama. | tooltip |
| [`clickerp.anomaly` `clickerp_ai_native.action_anomaly_scan`](../../addons/clickerp_roles/action_info/inti_lain.py) | Rendah | Memeriksa data sekarang untuk mencari kejanggalan baru. | Tidak mengubah data lain. | tooltip |
| [`clickerp.change.log` `clickerp_change_log.action_change_restart`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memulai salinan Log Perubahan yang baru dari isi basis data saat ini. | Salinan lama tetap disimpan dan kejadiannya dicatat. Tidak ada tombol pembatal; salinan lamanya masih ada di server. | tooltip |
| [`clickerp.eco` `clickerp_roles.action_server_request_approval_eco`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengajukan dokumen terpilih ke penyetuju. | Yang tidak perlu disetujui dilewati. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [Artikel Bantu · `clickerp.helpdesk.ticket` `action_suggest_articles`](../../addons/clickerp_roles/views/adoption_views.xml) | Rendah | Mencari artikel pengetahuan yang cocok dan menuliskannya sebagai catatan di tiket. | Tidak mengubah data lain. | tooltip |
| [Ajukan · `clickerp.purchase.raise` `action_send`](../../addons/clickerp_roles/views/purchase_raise_views.xml) | Sedang | Meminta persetujuan untuk menaikkan nilai order yang sudah dikonfirmasi. | Ordernya belum berubah; penyetuju menilai nilai baru dan alasannya. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [Minta Tanda Tangan · `clickerp.sales.report` `action_request_signature`](../../addons/clickerp_roles/views/sales_report_views.xml) | Sedang | Menyiapkan PDF laporan untuk ditandatangani Manajer Penjualan lalu Direktur. | Templat tanda tangan dibuat dan dicatat di log laporan. Belum ada yang dikirim sebelum Anda mengirimnya dari jendela berikutnya. Tutup jendelanya; templat yang sudah dibuat tetap tersimpan. | tooltip |
| [Buat Revisi · `clickerp.sales.report` `action_revise`](../../addons/clickerp_roles/views/sales_report_views.xml) | Sedang | Menyiapkan revisi laporan periode yang sudah dikunci. | Angka yang sudah dikunci tetap tersimpan. Revisi yang belum dikunci belum mengubah laporan lama. | tooltip |
| [`crm.lead` `action_convert_to_opportunity`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menjadikan lead ini peluang dan menghubungkannya dengan kontak. | Bila belum ada kontak yang cocok, kontaknya dibuat. Tidak ada tombol untuk mengembalikannya menjadi lead. | tooltip |
| [`crm.lead` `action_restore`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuka lagi lead yang gagal dan menghitung ulang peluangnya. | Klik “Gagal” lagi. | tooltip |
| [`crm.lead` `action_set_automated_probability`](../../addons/clickerp_roles/action_info/inti_lain.py) | Rendah | Memakai lagi peluang keberhasilan yang dihitung otomatis. | Tidak mengubah data lain. | tooltip |
| [`crm.lead` `action_set_won_rainbowman`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menandai peluang ini berhasil dan memindahkannya ke tahap menang. | Peluang keberhasilannya menjadi 100%. Pindahkan lagi ke tahap sebelumnya di bilah tahap. | tooltip |
| [`crm.lead` `crm_iap_enrich.action_enrich_mail`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Melengkapi data lead dari domain emailnya lewat layanan luar. | Layanan ini memakai kredit berbayar. Betulkan datanya di lead. | tooltip |
| [`crm.lead.pls.update` `action_update_crm_lead_probabilities`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menyimpan dasar perhitungan peluang dan menghitung ulang semua lead. | Ubah lagi dasar perhitungannya, lalu perbarui ulang. | tooltip |
| [`crm.quotation.partner` `action_apply`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memasangkan pelanggan ke peluang ini, lalu membuka penawaran baru. | Bila memilih membuat baru, pelanggannya ditambahkan ke daftar kontak. Ganti pelanggannya di peluang. | tooltip |
| [`discuss.channel` `action_unfollow`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Keluar dari percakapan ini, atau menyembunyikannya bila tidak bisa ditinggalkan. | Gabung atau buka lagi percakapannya; percakapan tertutup perlu diundang ulang. | tooltip |
| [`discuss.channel` `channel_join`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Bergabung ke percakapan ini. | Klik “Keluar”. | tooltip |
| [`discuss.channel.rtc.session` `action_disconnect`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memutus peserta ini dari panggilan. | Ia bisa bergabung lagi. | tooltip |
| [`expense.attachment.selection.wizard` `action_import_attachments`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menyalin struk yang dipilih dari pengeluaran ke catatan pesanan ini. | Hapus lampirannya dari pesanan. Struk aslinya tetap ada di pengeluaran. | tooltip |
| [`fetchmail.server` `button_confirm_login`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menguji sambungan lalu mengaktifkan pengambilan email dari server ini. | Klik “Reset Confirmation”. | tooltip |
| [`fetchmail.server` `fetch_mail`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengambil email masuk sekarang dan mengolahnya. | Tidak bisa dibatalkan. | tooltip |
| [`fetchmail.server` `set_draft`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menghentikan pemakaian server email masuk ini sampai dikonfirmasi lagi. | Klik “Test & Konfirmasi”. | tooltip |
| [`homework.location.wizard` `delete_employee_location`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menghapus lokasi kerja yang diatur untuk hari itu. | Atur lagi lokasinya. | dialog konfirmasi: “Ya, Hapus Lokasi” |
| [`homework.location.wizard` `set_employee_location`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menyimpan lokasi kerja karyawan untuk tanggal itu atau tiap minggunya. | Atur ulang lokasinya. | tooltip |
| [`hr.applicant` `action_create_meeting`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuka kalender untuk menjadwalkan wawancara. | Bila pelamarnya belum punya kontak, kontaknya dibuat. Tutup kalendernya; kontak yang sudah dibuat tetap ada. | tooltip |
| [`hr.applicant` `action_unarchive`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuka lagi lamaran yang ditolak atau diarsipkan. | Lamarannya kembali ke tahap pertama dan alasan penolakannya dikosongkan. Klik “Tolak” lagi. | tooltip |
| [`hr.appraisal` `clickerp_appraisals.server_action_confirm`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memulai penilaian yang masih draf dan menugaskan penilainya. | Karyawan dan penilai mendapat pesan di aplikasi atau email. Penilai yang punya akun mendapat tugas mengisi umpan balik. Klik “Reset” selama penilaiannya belum selesai. | tooltip |
| [`hr.appraisal` `clickerp_appraisals.server_action_done`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menandai penilaian selesai dan menerapkan hasil keahlian ke data karyawan. | Tugas penilaian yang masih terbuka ditutup. Klik “Buka Kembali”. Keahlian yang sudah diterapkan tetap di data karyawan. | tooltip |
| [`hr.attendance` `action_mark_reviewed`](../../addons/clickerp_roles/action_info/inti_lain.py) | Rendah | Menandai peringatan perubahan data pada absensi ini sudah ditinjau. | Tidak mengubah data lain. | tooltip |
| [`hr.attendance` `action_refuse`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menolak absensi terpilih beserta catatan lembur yang dibuat darinya. | Klik “Reset to Draft”, lalu “Validate”. | tooltip |
| [`hr.attendance` `action_reset_to_draft`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengembalikan absensi terpilih ke draf supaya bisa diperiksa lagi. | Klik “Validate” atau “Tolak”. | tooltip |
| [`hr.attendance` `action_validate`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengesahkan absensi terpilih dan menjalankan aturan waktunya. | Klik “Tolak”, lalu “Reset to Draft”. | tooltip |
| [`hr.attendance` `hr_attendance.action_attendance_refuse`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menolak absensi terpilih beserta catatan lembur yang dibuat darinya. | Klik “Reset to Draft”, lalu “Validate”. | tooltip |
| [`hr.attendance` `hr_attendance.action_attendance_reset_to_draft`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengembalikan absensi terpilih ke draf supaya bisa diperiksa lagi. | Klik “Validate” atau “Tolak”. | tooltip |
| [`hr.attendance` `hr_attendance.action_attendance_validate`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengesahkan absensi terpilih dan menjalankan aturan waktunya. | Klik “Tolak”, lalu “Reset to Draft”. | tooltip |
| [`hr.bank.account.allocation.wizard` `action_save`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menyimpan pembagian gaji ke rekening karyawan beserta status tepercayanya. | Buka “Alokasi Gaji” lagi dan ubah pembagiannya. | tooltip |
| [`hr.employee` `clickerp_hcm.action_onboarding_create`](../../addons/clickerp_roles/action_info/inti_lain.py) | Rendah | Membuka daftar langkah masuk kerja karyawan ini; daftarnya dibuat bila belum ada. | Tidak mengubah data lain. | tooltip |
| [`hr.employee` `generate_random_barcode`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengisi nomor badge karyawan dengan angka acak baru. | Badge lama tidak dikenali lagi. Ketik lagi nomor lamanya. | tooltip |
| [`hr.employee.create.version.wizard` `action_create_versions`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat versi data baru bertanggal itu untuk karyawan terpilih. | Hapus versinya di halaman tiap karyawan. | tooltip |
| [`hr.expense` `action_approve`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menyetujui pengeluaran dan membuat draf dokumen pembukuannya. | Bila ada pengeluaran yang tampak ganda, Anda ditanya dulu. Klik “Reset” selama dokumen pembukuannya masih draf. | tooltip |
| [`hr.expense` `action_cap_reimbursement_to_policy`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menyetujui sebatas jatah jabatan dan menolak kelebihannya. | Pengeluarannya dipecah dua. Draf dokumen pembukuan dibuat untuk bagian yang disetujui. “Reset” mengembalikan ke draf, tetapi pecahannya tidak digabung lagi. | tooltip |
| [`hr.expense` `action_reset`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengembalikan pengeluaran ke draf. | Draf dokumen pembukuannya dihapus atau dibalik. Ajukan dan setujui lagi. | tooltip |
| [`hr.expense` `action_submit`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengajukan pengeluaran ini ke penyetujunya. | Bila belum ada penyetuju, penyetuju bawaannya diisikan. Pengeluaran yang tidak memerlukan penyetuju langsung disetujui. Klik “Reset ke Draft” selama belum disetujui. | tooltip |
| [`hr.expense.split.wizard` `action_split_expense`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memecah pengeluaran menjadi beberapa baris sesuai isian. | Lampirannya disalin ke tiap pecahan. Tidak ada tombol gabung. Betulkan atau hapus pecahan yang masih draf. | tooltip |
| [`hr.leave` `action_back_to_approval`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengembalikan cuti ke antrean persetujuan. | Acara kalender dan jadwal tidak bekerjanya dicabut. Setujui atau tolak lagi. | tooltip |
| [`hr.leave` `action_refuse`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menolak permintaan cuti, termasuk yang sudah disetujui. | Karyawan yang punya akun dikabari. Acara cutinya di kalender diarsipkan. Petugas Cuti bisa klik “Kembali ke Persetujuan”. | tooltip |
| [`hr.leave.allocation` `action_approve`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menyetujui jatah cuti untuk karyawan. | Bila butuh dua persetujuan, persetujuan pertama belum menambah jatah. Klik “Tolak” bila Anda berhak. | tooltip |
| [`hr.leave.allocation` `action_refuse`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menolak jatah cuti, termasuk yang sudah disetujui. | Bila tombol persetujuannya tidak muncul lagi, ajukan jatah baru. | tooltip |
| [`hr.payslip` `clickerp_payroll.server_action_payslip_compute`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menghitung ulang slip draf dari kontrak, hari kerja, dan penyesuaian terbaru. | Rincian lama diganti. Angka yang Anda ubah sendiri dipertahankan. Betulkan datanya, lalu klik “Hitung” lagi. | tooltip |
| [`hr.payslip` `clickerp_payroll.server_action_payslip_offcycle`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengeluarkan slip draf terpilih dari periode gajinya. | Masukkan lagi slipnya ke periode gaji. | tooltip |
| [`hr.payslip.run` `clickerp_roles.action_server_request_approval_run`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengajukan dokumen terpilih ke penyetuju. | Yang tidak perlu disetujui dilewati. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [`ir.access` `customize`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menyiapkan salinan aturan akses bawaan untuk diubah. | Aturan bawaannya dinonaktifkan. Aktifkan lagi aturan bawaannya dan hapus salinannya. | tooltip |
| [`ir.actions.report` `create_action`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menambahkan laporan ini ke menu Cetak. | Klik “Hapus dari menu 'Cetak'”. | tooltip |
| [`ir.actions.report` `unlink_action`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mencabut laporan ini dari menu Cetak. | Klik “Tambahkan ke menu 'Cetak'”. | tooltip |
| [`ir.actions.server` `create_action`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menambahkan tindakan ini ke menu Tindakan modelnya. | Klik “Hapus Action Kontekstual”. | tooltip |
| [`ir.actions.server` `unlink_action`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mencabut tindakan ini dari menu Tindakan. | Klik “Buat Tindakan Kontekstual”. | tooltip |
| [`ir.actions.todo` `action_launch`](../../addons/clickerp_roles/action_info/inti_lain.py) | Rendah | Menandai langkah ini selesai lalu membuka layarnya. | Tidak mengubah data lain. | tooltip |
| [`ir.actions.todo` `action_open`](../../addons/clickerp_roles/action_info/inti_lain.py) | Rendah | Menandai langkah ini perlu dikerjakan lagi. | Tidak mengubah data lain. | tooltip |
| [`ir.profile.query` `base.ir_profile_query_action_explain`](../../addons/clickerp_roles/action_info/inti_lain.py) | Rendah | Menganalisis lamanya kueri yang dipilih. | Tidak mengubah data lain. | tooltip |
| [`job.add.applicants` `action_add_applicants_to_job`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat lamaran baru bagi pelamar terpilih di lowongan yang dipilih. | Arsipkan lamaran barunya. | tooltip |
| [`load.public.holiday.wizard` `action_add_public_holidays`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menambahkan hari libur nasional tahun itu ke kalender kerja. | Tidak ada yang ditambahkan selama masih ada libur tanpa jenis. Hapus hari liburnya di daftar hari libur. | tooltip |
| [`loyalty.card.update.balance` `action_update_card_point`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengubah saldo kartu menjadi saldo baru. Selisihnya dicatat di riwayat kartu. | Buka jendela ini lagi, lalu isi saldo yang benar. | tooltip |
| [`loyalty.generate.wizard` `generate_coupons`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Membuat kupon atau kartu sebanyak yang ditulis. | Bila programnya punya email saat kupon dibuat, email itu dikirim ke setiap pelanggan yang dipilih. Arsipkan kupon yang belum dipakai. Email yang sudah terkirim tidak bisa ditarik. | tooltip |
| [`mail.activity` `action_done`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menandai aktivitas selesai dan mencatatnya di riwayat dokumennya. | Tidak bisa dibatalkan. Buat aktivitas baru bila masih perlu. | tooltip |
| [`mail.activity` `action_done_redirect_to_other`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menandai aktivitas selesai dan mencatatnya di riwayat dokumennya. | Tidak bisa dibatalkan. Buat aktivitas baru bila masih perlu. | tooltip |
| [`mail.activity` `action_reschedule_nextweek`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memindahkan tenggat aktivitas ke Senin minggu depan. | Ubah lagi tenggatnya. | tooltip |
| [`mail.activity` `action_reschedule_today`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memindahkan tenggat aktivitas ke hari ini. | Ubah lagi tenggatnya. | tooltip |
| [`mail.activity` `action_reschedule_tomorrow`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memindahkan tenggat aktivitas ke besok. | Ubah lagi tenggatnya. | tooltip |
| [`mail.activity` `unlink`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menghapus aktivitas ini tanpa menandainya selesai. | Jadwalkan aktivitas baru bila masih diperlukan. | tooltip |
| [`mail.activity.schedule` `action_create_calendar_event`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat aktivitasnya, lalu membuka kalender untuk memilih waktunya. | Batalkan aktivitasnya di riwayat dokumennya. | tooltip |
| [`mail.activity.schedule` `action_schedule_activities_done`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mencatat aktivitas ini sebagai sudah dikerjakan. | Tidak bisa dibatalkan. | tooltip |
| [`mail.activity.schedule` `action_schedule_plan`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menjadwalkan semua aktivitas dalam rencana ini. | Tiap dokumen mendapat catatan bahwa rencananya dimulai. Batalkan aktivitasnya satu per satu. | tooltip |
| [`mail.activity.todo.create` `create_todo_activity`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat to-do beserta aktivitas pengingatnya. | Arsipkan to-donya. | tooltip |
| [`mail.blacklist` `action_add`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memasukkan alamat ini ke daftar hitam surel massal. | Keluarkan lagi dari daftar hitam. | tooltip |
| [`mail.blacklist.remove` `action_unblacklist_apply`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengeluarkan alamat ini dari daftar hitam, sehingga bisa dikirimi lagi. | Masukkan lagi ke daftar hitam. | tooltip |
| [`mail.compose.message` `action_schedule_message`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menjadwalkan pesan ini supaya terkirim sendiri pada waktu yang dipilih. | Batalkan pesan terjadwalnya di riwayat dokumen sebelum waktunya. | tooltip |
| [`mail.compose.message` `action_update_message`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menyimpan perubahan pada pesan yang sudah ada di riwayat. | Email yang sudah terkirim tidak berubah. Sunting lagi pesannya. | tooltip |
| [`mail.followers.edit` `edit_followers`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menambah atau melepas pengikut pada dokumen terpilih. | Bila pemberitahuan dicentang, pengikut baru dikabari. Jalankan lagi dengan pilihan kebalikannya. | tooltip |
| [`mail.mail` `action_retry`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memasukkan email ke antrean supaya dikirim ulang otomatis. | Klik “Batalkan Email” selama belum terkirim. | tooltip |
| [`mail.mail` `action_send_and_close`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengirim email yang dipilih sekarang juga. | Tidak bisa ditarik setelah terkirim. | tooltip |
| [`mail.mail` `cancel`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membatalkan email yang belum terkirim. | Klik “Ulangi” untuk memasukkannya lagi ke antrean. | tooltip |
| [`mail.mail` `mark_outgoing`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memasukkan email ke antrean supaya dikirim ulang otomatis. | Klik “Batalkan Email” selama belum terkirim. | tooltip |
| [`mail.mail` `send`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengirim email yang dipilih sekarang juga. | Tidak bisa ditarik setelah terkirim. | tooltip |
| [`mail.message.schedule` `force_send`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengirim pemberitahuan terjadwal ini sekarang juga. | Tidak bisa ditarik setelah terkirim. | tooltip |
| [`mail.scheduled.message` `post_message`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengirim pesan terjadwal ini sekarang, tanpa menunggu jadwalnya. | Tidak bisa ditarik setelah terkirim. | tooltip |
| [`mail.template` `create_action`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menambahkan templat ini ke menu Tindakan dokumennya. | Klik “Hapus Konteks Action”. | tooltip |
| [`mail.template` `unlink_action`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mencabut templat ini dari menu Tindakan. | Klik “Tambahkan Konteks Action”. | tooltip |
| [`mailing.contact.import` `action_import`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menambahkan alamat email yang ditempel sebagai kontak di daftar yang dipilih. | Arsipkan atau keluarkan kontaknya dari daftar. | tooltip |
| [`mailing.filter` `copy`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat salinan saringan penerima ini. | Hapus salinannya. | tooltip |
| [`mailing.mailing` `action_cancel`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menarik kiriman dari antrean dan mengembalikannya ke draf. | Email yang sudah terkirim tetap sampai. Klik “Kirim” atau “Jadwal” lagi. | tooltip |
| [`mailing.mailing` `action_schedule`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menjadwalkan pengiriman, atau membuka isian jadwal bila waktunya belum diisi. | Klik “Batal” selama belum terkirim. | tooltip |
| [`mailing.mailing` `copy`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat salinan kiriman ini sebagai draf. | Hapus salinannya. | tooltip |
| [`mailing.mailing.schedule.date` `action_schedule_date`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menjadwalkan kiriman ini pada waktu yang dipilih. | Klik “Batal” selama belum terkirim. | tooltip |
| [`maintenance.request` `cancel_equipment_request`](../../addons/clickerp_roles/action_info/perbaikan.py) | Sedang | Membatalkan permintaan perawatan ini. | Bila berulang, jadwal berikutnya tidak dibuat lagi. Klik “Membuka Kembali Permintaan”. Pengulangannya perlu dinyalakan lagi. | tooltip |
| [`maintenance.request` `reset_equipment_request`](../../addons/clickerp_roles/action_info/perbaikan.py) | Sedang | Membuka lagi permintaan perawatan dan mengembalikannya ke tahap pertama. | Klik “Batal”, atau geser ke tahap semula. | tooltip |
| [`mrp.bom` `action_set_bom_on_orderpoint`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memakai resep ini untuk mengisi ulang stok barang tersebut lewat produksi. | Jumlah pesannya dinaikkan bila di bawah jumlah sekali buat. Pilih resep atau rute lain di aturan isi ulangnya. | tooltip |
| [`mrp.production` `action_assign`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menahan stok komponen yang tersedia untuk produksi ini. | Komponennya belum berkurang dari stok. Batalkan reservasinya di menu Tindakan produksi ini. | tooltip |
| [`mrp.production` `action_clear_lot_producing_ids`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengosongkan nomor lot atau seri, dan jumlah yang dibuat kembali nol. | Buat atau isi lagi nomornya. | tooltip |
| [`mrp.production` `action_confirm`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menyatakan produksi ini jadi dikerjakan, dan meminta komponennya disiapkan. | Komponen yang diatur dibuat atau dibeli sesuai pesanan ikut diminta. Stok belum berubah sampai produksinya diselesaikan. Klik “Batal”, lalu “Reset ke Draft” (Manajer Manufaktur). | tooltip |
| [`mrp.production` `action_generate_serial`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Membuat nomor lot atau seri untuk barang jadinya. | Bila nomor serinya lebih dari satu, jendela isiannya dibuka dulu. Klik “Bersihkan”. | tooltip |
| [`mrp.production` `action_reset_to_draft`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengembalikan produksi yang batal menjadi draf supaya bisa dikerjakan lagi. | Catatan waktu kerja di operasinya dihapus. Klik “Konfirmasi” atau “Batal”. | tooltip |
| [`mrp.production` `action_start`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menandai produksi mulai dikerjakan. Stok belum berubah. | Klik “Batal”, lalu “Reset ke Draft” (Manajer Manufaktur). | tooltip |
| [`mrp.production` `action_update_bom`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menyesuaikan komponen dan operasi produksi ini dengan resep yang terbaru. | Komponen yang diubah sendiri di produksi ini bisa tertimpa. Ubah lagi komponennya di produksi ini. | tooltip |
| [`mrp.production` `button_plan`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menjadwalkan operasi kerjanya ke pusat kerja, mulai dari sekarang. | Produksi tanpa operasi kerja dilewati. Klik “Batalkan rencana”. | tooltip |
| [`mrp.production` `button_unplan`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menghapus jadwal operasi kerja produksi ini. | Klik “Rencana”. | tooltip |
| [`mrp.production` `mrp.action_production_order_lock_unlock`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengunci produksi, atau membuka kuncinya supaya bisa diubah. | Jalankan tindakan yang sama sekali lagi. | tooltip |
| [`mrp.production` `mrp.action_production_order_split`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memecah perintah produksi menjadi beberapa bagian. | Bila produksinya sedang berjalan, sisanya langsung menjadi perintah susulan. Gabungkan lagi lewat “Gabung” bila masih bisa. | tooltip |
| [`mrp.production` `mrp.mrp_production_action_unreserve_tree`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Melepas stok komponen yang ditahan untuk produksi ini. | Pilih “Reservasi” di menu Tindakan selama stoknya masih ada. | tooltip |
| [`mrp.production.serials` `action_apply`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memakai nomor seri di daftar ini untuk produksinya. | Jumlah yang dibuat mengikuti banyaknya nomor. Klik “Bersihkan” di produksinya. | tooltip |
| [`mrp.production.serials` `action_generate_serial_numbers`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengisi daftar nomor seri berurutan dari nomor awalnya. Belum disimpan ke produksi. | Ubah nomor awalnya lalu klik lagi. | tooltip |
| [`mrp.production.serials` `action_split_and_assign_serials`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memecah produksi ini menjadi satu produksi per nomor seri. | Batalkan produksi yang tidak perlu, atau pilih semuanya lalu gabungkan lagi di menu Tindakan. | tooltip |
| [`mrp.production.split` `action_return_to_list`](../../addons/clickerp_roles/action_info/manufaktur.py) | Rendah | Mengosongkan pembagian ini dan kembali ke daftar. Produksinya tidak dipecah. | Tidak mengubah data lain. | tooltip |
| [`mrp.production.split` `action_split`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memecah produksi ini menjadi beberapa, sesuai jumlah, petugas, dan tanggal di daftar. | Pilih semuanya di daftar produksi, lalu gabungkan lagi di menu Tindakan. | tooltip |
| [`mrp.routing.workcenter` `copy_to_bom`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menyalin operasi yang dipilih ke resep yang sedang dibuka. | Hapus operasi hasil salinannya dari resep. | tooltip |
| [`mrp.unbuild` `action_clear_lots`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengosongkan nomor lot atau seri yang akan dibongkar. | Pilih lagi nomornya. | tooltip |
| [`mrp.workcenter` `unblock`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Membuka lagi pusat kerja yang diblokir supaya bisa dipakai. | Blokir lagi dari pusat kerjanya. | tooltip |
| [`mrp.workcenter.productivity` `button_block`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memblokir pusat kerja ini dengan alasan yang dipilih. | Hitungan waktu semua operasi yang berjalan di sana dihentikan. Klik tanda blokir di pusat kerjanya untuk membukanya. | tooltip |
| [`mrp.workorder` `button_finish`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menyelesaikan operasi ini dan menghentikan hitungan waktunya. | Komponen untuk operasi ini ditandai terpakai, tetapi stoknya baru berkurang saat produksi selesai. Tidak ada tombol pembatal. Koreksi jumlahnya di produksinya sebelum diselesaikan. | tooltip |
| [`mrp.workorder` `button_pending`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menghentikan sementara hitungan waktu kerja Anda di operasi ini. | Klik “Mulai”. | tooltip |
| [`mrp.workorder` `button_start`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memulai operasi ini dan menghitung waktu kerjanya. | Produksinya ikut ditandai sedang berlangsung. Klik “Jeda” untuk menghentikan waktunya. | tooltip |
| [`mrp.workorder` `mrp.action_plan_workorders`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menjadwalkan operasi ini di pusat kerjanya. | Pilih “Batalkan rencana”. | tooltip |
| [`mrp.workorder` `mrp.action_unplan_workorders`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menghapus jadwal operasi ini dari pusat kerja. | Pilih “Rencana” lagi. | tooltip |
| [`privacy.lookup.wizard.line` `privacy_lookup.ir_actions_server_archive_all`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengarsipkan data terpilih yang ditemukan. | Aktifkan lagi datanya. | tooltip |
| [`product.product` `button_bom_cost`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengganti biaya barang dengan hasil hitungan dari resepnya. | Nilai stok yang ada ikut menyesuaikan, kecuali barang yang dinilai menurut urutan masuknya. Ketik lagi biaya yang lama. | tooltip |
| [`product.replenish` `launch_replenishment`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Meminta barang ini ditambah sejumlah yang diisi, sesuai rute yang dipilih. | Menurut rutenya, hasilnya permintaan pembelian, perintah produksi, atau transfer antargudang. Batalkan dokumen yang dibuatnya, misalnya permintaan harga yang masih draf. | tooltip |
| [`product.supplierinfo` `action_set_supplier`](../../addons/clickerp_roles/action_info/pembelian.py) | Sedang | Memakai pemasok ini untuk pengisian ulang stok barang tersebut. | Jumlah pesannya dinaikkan bila di bawah pesanan minimum pemasok. Pilih pemasok lain dengan tombol yang sama. | tooltip |
| [`product.template` `button_bom_cost`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengganti biaya barang dengan hasil hitungan dari resepnya. | Nilai stok yang ada ikut menyesuaikan, kecuali barang yang dinilai menurut urutan masuknya. Ketik lagi biaya yang lama. | tooltip |
| [`project.project` `project.action_server_convert_project_to_template`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menjadikan proyek ini templat, atau proyek biasa lagi. | Jalankan tindakan yang sama sekali lagi. | tooltip |
| [`project.task` `action_convert_to_task`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menjadikan to-do ini tugas proyek. | Lepaskan proyeknya dari tugas itu. | tooltip |
| [`project.task` `action_project_sharing_toggle_assign`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menugaskan tugas ini kepada Anda, atau melepaskannya. | Klik tombol yang sama sekali lagi. | tooltip |
| [`project.task` `copy`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat salinan tugas ini. | Arsipkan atau hapus salinannya. | tooltip |
| [`project.task` `project.action_server_convert_to_template`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menjadikan tugas ini templat. | Peran pada tugasnya dikosongkan. Jalankan tindakan yang sama lalu konfirmasikan. | tooltip |
| [`project.template.create.wizard` `create_project_from_template`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat proyek baru dari templat ini. | Arsipkan proyeknya. | tooltip |
| [`purchase.bill.line.match` `purchase.action_unmatch_lines`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Melepas kaitan baris tagihan dari baris PO. | Cocokkan lagi barisnya. | tooltip |
| [`purchase.order` `action_acknowledge`](../../addons/clickerp_roles/action_info/pembelian.py) | Sedang | Menandai bahwa pemasok sudah menerima dan menyanggupi PO ini. | Tidak bisa dibatalkan, tetapi tanda ini hanya keterangan dan tidak mengubah pesanannya. | tooltip |
| [`purchase.order` `action_create_invoice`](../../addons/clickerp_roles/action_info/pembelian.py) | Sedang | Membuat tagihan pemasok berstatus draf dari PO ini. Belum masuk pembukuan. | Beberapa PO dari pemasok dan mata uang yang sama digabung menjadi satu tagihan. Hapus tagihannya selama masih draf. | tooltip |
| [`purchase.order` `action_receive`](../../addons/clickerp_roles/action_info/pembelian.py) | Sedang | Mencatat semua baris PO sudah diterima penuh, sesuai jumlah yang dipesan. | Hanya untuk PO yang jumlah terimanya dicatat dengan tangan, misalnya layanan. Stok tidak berubah. Ubah angka diterimanya di baris PO. | tooltip |
| [`purchase.order` `button_draft`](../../addons/clickerp_roles/action_info/pembelian.py) | Sedang | Mengembalikan PO yang batal menjadi draf supaya bisa diubah dan dipesan lagi. | Klik “Konfirmasi Order” atau “Batal”. | tooltip |
| [`purchase.order` `button_lock`](../../addons/clickerp_roles/action_info/pembelian.py) | Sedang | Mengunci PO supaya isinya tidak berubah dan tidak bisa dibatalkan. | Klik “Buka” (Manajer Pembelian). | tooltip |
| [`purchase.order` `button_reset_date_order`](../../addons/clickerp_roles/action_info/pembelian.py) | Sedang | Mengganti tanggal pesan menjadi hari ini, lalu menghitung ulang perkiraan tiba tiap baris. | Isi lagi tanggal yang benar di PO. | tooltip |
| [`purchase.order` `button_unlock`](../../addons/clickerp_roles/action_info/pembelian.py) | Sedang | Membuka kunci PO supaya bisa diubah atau dibatalkan lagi. | Klik “Kunci” bila tombolnya tersedia. | tooltip |
| [`purchase.order` `clickerp_roles.action_server_request_approval_po`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengajukan dokumen terpilih ke penyetuju. | Yang tidak perlu disetujui dilewati. Klik “Batalkan” di halaman permintaannya. | tooltip |
| [`repair.order` `action_assign`](../../addons/clickerp_roles/action_info/perbaikan.py) | Sedang | Menahan stok suku cadang yang tersedia untuk perbaikan ini. | Suku cadangnya belum berkurang dari stok. Batalkan perbaikannya, atau ubah jumlah suku cadangnya. | tooltip |
| [`repair.order` `action_create_invoice`](../../addons/clickerp_roles/action_info/perbaikan.py) | Sedang | Membuat faktur draf berisi jasa dan suku cadang perbaikan ini. Belum masuk pembukuan. | Hapus fakturnya selama masih draf. | tooltip |
| [`repair.order` `action_create_sale_order`](../../addons/clickerp_roles/action_info/perbaikan.py) | Sedang | Membuat penawaran draf untuk pelanggan, berisi jasa dan suku cadang perbaikan ini. | Batalkan penawarannya. | tooltip |
| [`repair.order` `action_generate_serial`](../../addons/clickerp_roles/action_info/perbaikan.py) | Sedang | Membuat nomor seri baru dan memakainya untuk barang yang diperbaiki. | Pilih nomor lain di perbaikannya. | tooltip |
| [`repair.order` `action_repair_cancel_draft`](../../addons/clickerp_roles/action_info/perbaikan.py) | Sedang | Mengembalikan perbaikan yang batal menjadi draf supaya bisa dikerjakan lagi. | Klik “Batal”. | tooltip |
| [`repair.order` `action_validate`](../../addons/clickerp_roles/action_info/perbaikan.py) | Sedang | Menyatakan perbaikan ini jadi dikerjakan, dan meminta suku cadangnya disiapkan. | Stok belum berubah sampai perbaikannya diselesaikan. Klik “Batal”, lalu “Set ke Rancangan”. | tooltip |
| [`repair.order` `repair.action_unreserve`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Melepas stok komponen yang ditahan untuk perbaikan ini. | Reservasi lagi selama stoknya masih ada. | tooltip |
| [`res.config` `action_next`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menerapkan isian ini lalu lanjut ke langkah berikutnya. | Ubah lagi pengaturannya. | tooltip |
| [`res.partner` `clickerp_customer_protection.action_keep_owner_many`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menetapkan PJ sementara menjadi PJ tetap pelanggan. | Ganti lagi lewat “Ganti PJ”. | tooltip |
| [`res.partner` `clickerp_partner_dedupe.action_server_dedupe_backfill`](../../addons/clickerp_roles/action_info/inti_lain.py) | Rendah | Menghitung ulang data pencari kontak kembar untuk semua kontak. | Tidak mengubah data lain. | tooltip |
| [`res.partner` `partner_autocomplete.model_res_partner_enrich`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Melengkapi data perusahaan dari layanan luar. | Layanan ini memakai kredit berbayar. Betulkan datanya di kontak. | tooltip |
| [`res.session` `revoke`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengeluarkan perangkat ini dari akun. | Masuk lagi di perangkat itu. | tooltip |
| [`res.users` `action_create_employee`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat data karyawan dari pengguna ini. | Arsipkan karyawannya. | tooltip |
| [`res.users` `action_totp_invite`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengirim email ajakan menyalakan autentikasi dua faktor. | Yang sudah menyalakannya tidak dikirimi. Tidak bisa ditarik setelah terkirim. | tooltip |
| [`res.users` `auth_totp_mail.action_invite_totp`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengirim email ajakan menyalakan autentikasi dua faktor. | Yang sudah menyalakannya tidak dikirimi. Tidak bisa ditarik setelah terkirim. | tooltip |
| [`res.users.apikeys.description` `make_key`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat kunci API dan menampilkannya satu kali. | Salin sekarang; kuncinya tidak bisa dilihat lagi. Klik “Hapus API key.” di profil Anda. | tooltip |
| [`resource.calendar` `action_duplicate_and_apply_to_employee`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menyalin jadwal kerja ini dan memasangnya pada karyawan yang tadi dibuka. | Jadwal aslinya tidak berubah. Pilih lagi jadwal lama di data karyawannya. | dialog konfirmasi: “Ya, Salin Jadwal Kerja” |
| [`sale.advance.payment.inv` `create_invoices`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Membuat faktur draf untuk pesanan ini. Belum masuk pembukuan. | Untuk uang muka, baris uang mukanya juga ditambahkan ke pesanan. Hapus fakturnya selama masih draf. | tooltip |
| [`sale.loyalty.coupon.wizard` `action_apply`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memasang kode kupon ke pesanan, lalu menampilkan hadiah yang bisa dipilih. | Hapus baris hadiahnya dari pesanan. | tooltip |
| [`sale.loyalty.reward.wizard` `action_apply`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menambahkan hadiah yang dipilih sebagai baris di pesanan. | Hapus baris hadiahnya dari pesanan. | tooltip |
| [`sale.loyalty.reward.wizard` `action_cancel`](../../addons/clickerp_roles/action_info/manufaktur.py) | Rendah | Menutup jendela tanpa memakai hadiah. Kupon untuk pesanan ini yang tidak terpakai dihapus. | Tidak mengubah data lain. | tooltip |
| [`sale.order` `action_draft`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengembalikan pesanan yang batal menjadi penawaran supaya bisa diubah. | Tanda tangan pelanggan di penawaran ini dihapus. Bila pernah dikirim ke pelanggan, ia menjadi revisi baru. Klik “Konfirmasi” untuk menjadikannya pesanan lagi, atau “Batal”. | dialog konfirmasi: “Ya, Jadikan Penawaran”, bila perlu |
| [`sale.order` `action_lock`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengunci pesanan supaya isinya tidak berubah. Mengirim dan menagih tetap bisa. | Pesanan yang terkunci juga tidak bisa dibatalkan. Klik “Buka” (Manajer Penjualan). | tooltip |
| [`sale.order` `action_open_reward_wizard`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menghitung ulang promo pesanan. Bila hadiahnya hanya satu, langsung dipasang; bila lebih, Anda memilihnya. | Hapus baris hadiahnya dari pesanan. | tooltip |
| [`sale.order` `action_reopen_order`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Membuka lagi penagihan pesanan yang tadinya ditutup, sehingga sisanya bisa difakturkan. | Pembukaan ini dicatat di riwayat pesanan. Tutup lagi penagihannya dari pesanan yang sama. | tooltip |
| [`sale.order` `action_unlock`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Membuka kunci pesanan supaya bisa diubah atau dibatalkan lagi. | Klik “Kunci” bila tombolnya tersedia. | tooltip |
| [`sale.order` `sale.model_sale_order_action_close_invoicing`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menutup penagihan pesanan ini walau belum seluruhnya difakturkan. | Klik “Buka Ulang Faktur”. | tooltip |
| [`sale.order` `sale.model_sale_order_action_quotation_sent`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menandai penawaran draf sudah terkirim, tanpa mengirim apa pun. | Klik “Batal”, lalu “Tetapkan jadi Penawaran”. | tooltip |
| [`sale.order` `sale_management.model_sale_order_action_create_quotation_template`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat templat penawaran dari isi pesanan ini. | Arsipkan templatnya. | tooltip |
| [`sale.order.discount` `action_apply_discount`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memasang diskon yang dipilih ke pesanan ini. | Diskon per baris menimpa persen diskon yang sudah ada di tiap baris. Jenis diskon lainnya menambah baris potongan sendiri. Ubah persen diskon di barisnya, atau hapus baris potongannya. | tooltip |
| [`server.action.history.wizard` `restore_revision`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengganti kode tindakan ini dengan versi lama yang dipilih. | Pulihkan versi yang lebih baru dari riwayat yang sama. | tooltip |
| [`stock.add.to.wave` `attach_pickings`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memasukkan yang dipilih ke batch, baru atau yang sudah ada. | Hapus transfernya dari batch. | tooltip |
| [`stock.inventory.warning` `action_reset`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menghapus semua hitungan yang belum diterapkan di daftar ini. Stoknya tidak berubah. | Hitung dan isi lagi satu per satu. | tooltip |
| [`stock.move.line` `action_open_add_to_wave`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memasukkan operasi yang dipilih ke batch. | Transfer yang hanya diambil sebagian dipecah menjadi dua. Keluarkan transfernya dari batch. | tooltip |
| [`stock.move.line` `action_put_in_pack`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memasukkan barang di daftar ini ke dalam satu kemasan. | Kosongkan kemasan tujuannya di rincian barang selama transfernya belum divalidasi. | tooltip |
| [`stock.orderpoint.snooze` `action_snooze`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menyembunyikan barang ini dari daftar isi ulang sampai tanggal yang dipilih. | Kosongkan atau ubah tanggal tundanya. | tooltip |
| [`stock.orderpoint.suggest` `action_apply`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menghitung ulang batas minimum dan maksimum dari pemakaian harian yang dipilih. | Angka minimum dan maksimum yang lama ditimpa. Isi lagi angka minimum dan maksimumnya. | tooltip |
| [`stock.package` `unpack`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengeluarkan isi kemasan. Barangnya tetap di lokasi yang sama. | Masukkan lagi ke kemasan lewat “Relokasi” di daftar stok. | tooltip |
| [`stock.package.destination` `action_done`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memakai satu lokasi tujuan untuk semua barangnya, lalu memasukkannya ke kemasan. | Ubah lokasi tujuannya di rincian barang. | tooltip |
| [`stock.picking` `action_assign`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menahan stok yang tersedia untuk transfer ini, supaya tidak dipakai transfer lain. | Barangnya belum berpindah. Pilih “Batalkan Reservasi” di menu Tindakan daftar transfer. | tooltip |
| [`stock.picking` `action_clear_return`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengosongkan semua jumlah retur supaya diisi sendiri. | Klik “Kembalikan Semua”. | tooltip |
| [`stock.picking` `action_confirm`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menandai transfer siap dikerjakan, dan memesankan barangnya dari stok bila tersedia. | Stok belum berkurang atau bertambah sebelum “Validasi”. Klik “Batal” selama transfernya belum divalidasi. | tooltip |
| [`stock.picking` `action_put_in_pack`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memasukkan barang di daftar ini ke dalam satu kemasan. | Kosongkan kemasan tujuannya di rincian barang selama transfernya belum divalidasi. | tooltip |
| [`stock.picking` `action_return`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Membuat transfer balik untuk mengembalikan barang dari transfer ini. | Transfer baliknya masih draf. Stok baru berubah setelah divalidasi. Klik “Batal” di transfer baliknya selama belum divalidasi. | tooltip |
| [`stock.picking` `action_return_all`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengisi jumlah retur dengan semua barang yang belum dikembalikan. | Klik “Bersihkan”, atau ubah jumlahnya. | tooltip |
| [`stock.picking` `action_toggle_is_locked`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Mengunci atau membuka kunci transfer. Selama terbuka, jumlah yang sudah selesai bisa dikoreksi. | Klik tombol yang sama sekali lagi. | tooltip |
| [`stock.picking` `do_unreserve`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Melepas stok yang ditahan untuk transfer ini, sehingga bisa dipakai transfer lain. | Klik “Reservasi” selama stoknya masih ada. | tooltip |
| [`stock.picking` `stock.stock_split_picking`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memisahkan sisa yang belum diproses ke transfer susulan. | Batalkan transfer susulannya, lalu betulkan transfer ini. | tooltip |
| [`stock.picking.batch` `action_assign`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menahan stok yang tersedia untuk semua transfer di batch ini. | Batalkan reservasinya di masing-masing transfer. | tooltip |
| [`stock.picking.batch` `action_cancel`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Membubarkan batch. Transfer di dalamnya tidak dibatalkan, hanya dilepas. | Untuk packing list, barangnya kembali menunggu di PO masing-masing. Buat batch baru, lalu masukkan lagi transfernya. | tooltip |
| [`stock.picking.batch` `action_confirm`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menyiapkan batch untuk dikerjakan. Semua transfer di dalamnya ikut disiapkan. | Klik “Batal” untuk melepas transfernya dari batch. | tooltip |
| [`stock.picking.batch` `action_put_in_pack`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memasukkan barang di daftar ini ke dalam satu kemasan. | Kosongkan kemasan tujuannya di rincian barang selama transfernya belum divalidasi. | tooltip |
| [`stock.picking.batch` `stock.action_unreserve_batch_picking`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Melepas stok yang ditahan untuk semua transfer di batch ini. | Reservasi lagi transfernya selama stoknya masih ada. | tooltip |
| [`stock.picking.to.batch` `attach_pickings`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memasukkan yang dipilih ke batch, baru atau yang sudah ada. | Hapus transfernya dari batch. | tooltip |
| [`stock.put.in.pack` `action_put_in_pack`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memasukkan barang di daftar ini ke dalam satu kemasan. | Kosongkan kemasan tujuannya di rincian barang selama transfernya belum divalidasi. | tooltip |
| [`stock.quant` `action_clear_inventory_quantity`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menghapus hitungan yang belum diterapkan. Stoknya tidak berubah. | Isi lagi hitungannya. | tooltip |
| [`stock.quant` `stock.action_view_set_quants_tree`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Mengisi hitungan dengan jumlah yang tercatat; stok belum berubah. | Kosongkan atau ubah hitungannya sebelum diterapkan. | tooltip |
| [`stock.replenishment.option` `order_all`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memakai rute ini dengan jumlah pesan semula, walau stok di sana kurang. | Belum ada yang dipesan sampai Anda klik “Order” di daftarnya. Pilih rute lain atau ubah jumlahnya. | tooltip |
| [`stock.replenishment.option` `order_avbl`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memakai rute ini, dengan jumlah pesan sebanyak stok yang tersedia di sana. | Belum ada yang dipesan sampai Anda klik “Order” di daftarnya. Pilih rute lain atau ubah jumlahnya. | tooltip |
| [`stock.replenishment.option` `select_route`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memakai rute ini untuk mengisi ulang barangnya. | Bila stok di gudang asal kurang, Anda ditanya dulu. Belum ada yang dipesan. Pilih rute lain. | tooltip |
| [`stock.request.count` `action_request_count`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menjadwalkan hitung stok untuk barang yang dipilih, dan menugaskan orangnya bila diisi. | Ubah tanggal atau petugasnya di daftar hitung stok. | tooltip |
| [Buat Permintaan Pembelian / Buat Permintaan · `stock.warehouse.orderpoint` `action_buyer_reorder`](../../addons/clickerp_roles/views/buyer_reorder_views.xml) | Sedang | Membuat draf permintaan pembelian sejumlah saran pesan. | Belum ada yang dikirim ke pemasok. Klik “Batal” di draf pembeliannya. | tooltip |
| [`stock.warehouse.orderpoint` `action_remove_manual_qty_to_order`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menghapus jumlah pesan yang diketik sendiri, lalu memakai hasil hitungan sistem. | Ketik lagi jumlahnya. | tooltip |
| [`stock.warehouse.orderpoint` `action_replenish`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Membuat permintaan sejumlah “Untuk Dipesan”, sesuai rute barangnya. | Menurut rutenya, hasilnya permintaan pembelian, perintah produksi, atau transfer antargudang. Batalkan dokumen yang dibuatnya, misalnya permintaan harga yang masih draf. | tooltip |
| [`stock.warehouse.orderpoint` `action_replenish_auto`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Memesan sekarang, dan seterusnya otomatis setiap stoknya di bawah batas. | Batalkan dokumen yang dibuatnya, misalnya permintaan harga yang masih draf. Ubah pemicunya kembali ke manual di aturan ini. | tooltip |
| [`stock.warn.insufficient.qty.scrap` `action_cancel`](../../addons/clickerp_roles/action_info/manufaktur.py) | Rendah | Tidak jadi membuang barang. Stoknya tidak berubah. | Tidak mengubah data lain. | tooltip |
| [`stock.zero.demand.confirmation` `process`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Melanjutkan dengan membiarkan baris yang jumlahnya nol. | Batalkan transfernya selama belum divalidasi. | tooltip |
| [`stock.zero.demand.confirmation` `process_without_zero_moves`](../../addons/clickerp_roles/action_info/manufaktur.py) | Sedang | Menghapus baris yang jumlahnya nol, lalu melanjutkan. | Tambahkan lagi barisnya selama transfer belum divalidasi. | tooltip |
| [`survey.question` `copy`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat salinan pertanyaan beserta syarat tampilnya. | Hapus salinannya. | tooltip |
| [`survey.survey` `action_archive`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menutup survei dan mengarsipkan lencana sertifikasinya. | Klik “Buka kembali”. | tooltip |
| [`survey.survey` `action_end_session`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menutup sesi langsung dan menandai semua jawaban selesai. | Bila jawabannya diatur membuat lead, lead dibuat. Tidak bisa dibatalkan. Mulai sesi baru bila perlu. | tooltip |
| [`survey.survey` `action_start_session`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Menyiapkan sesi langsung: satu pertanyaan per halaman, lalu membuka layar pengelolanya. | Klik “Tutup Sesi Live”. | tooltip |
| [`survey.survey` `action_unarchive`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuka lagi survei beserta lencana sertifikasinya. | Klik “Tutup”. | tooltip |
| [`talent.pool.add.applicants` `action_add_applicants_to_pool`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Memasukkan pelamar terpilih ke kelompok talenta. | Keluarkan dari kelompoknya di data talenta. | tooltip |
| [`wizard.ir.model.menu.create` `menu_create`](../../addons/clickerp_roles/action_info/inti_lain.py) | Sedang | Membuat menu baru yang membuka data ini. | Hapus menunya di pengaturan menu. | tooltip |

### clickerp_sale_control

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Tolak Diskon / Tolak Syarat Khusus · `clickerp.approval.request` `action_pair_reject`](../../addons/clickerp_sale_control/views/joint_request_views.xml) | Sedang | Menolak pengajuan yang diajukan bersama ini, yaitu diskon atau syarat khususnya. | Sales dapat mengajukannya lagi. | tooltip |
| [Boleh Dikirim · `clickerp.delivery.without.dp` `action_confirm`](../../addons/clickerp_sale_control/views/down_payment_views.xml) | Sedang | Melepas penahan pengiriman walau pembayaran pelanggan belum diterima. | Alasannya dicatat di pengiriman dan pesanan. Barang belum keluar; pengirimannya tetap divalidasi sendiri. Penahannya tidak bisa dipasang lagi dari sini. | tooltip |
| [Perpanjang · `clickerp.price.extend` `action_apply`](../../addons/clickerp_sale_control/views/product_views.xml) | Sedang | Memperpanjang masa berlaku harga semua produk yang dipilih. | Produknya bisa ditawarkan lagi sampai tanggal itu. Harga jualnya tidak berubah. Ganti tanggalnya, atau matikan “Penjualan” di produknya. | dialog konfirmasi: “Ya, Perpanjang” |
| [Pesan Sekarang · `clickerp.purchase.without.dp` `action_confirm`](../../addons/clickerp_sale_control/views/down_payment_views.xml) | Sedang | Mengonfirmasi pesanan pembelian tanpa menunggu uang muka pelanggan. | Alasan dan nama Anda dicatat di pesanan. Klik “Batal” di pesanan pembelian selama syarat pembatalannya masih terpenuhi. | tooltip |
| [Tolak Syarat Khusus / Tolak Diskon · `clickerp.quotation.discount` `action_pair_reject`](../../addons/clickerp_sale_control/views/joint_request_views.xml) | Sedang | Menolak pengajuan yang diajukan bersama ini, yaitu diskon atau syarat khususnya. | Sales dapat mengajukannya lagi. | tooltip |
| [Batalkan Pesanan · `clickerp.sale.cancel.dp` `action_confirm`](../../addons/clickerp_sale_control/views/down_payment_views.xml) | Sedang | Membatalkan pesanan yang sudah ditagih dan mencatat nasib uang mukanya. | Di pesanan batal, klik “Tetapkan jadi Penawaran” untuk memulai lagi. | tooltip |
| [Tarik Pengajuan · `clickerp.sale.exception` `action_cancel_request`](../../addons/clickerp_sale_control/views/exception_views.xml) | Sedang | Menarik pengajuan syarat khusus yang masih menunggu keputusan. | Ajukan lagi dari penawarannya. | tooltip |
| [`clickerp.sale.exception` `action_pair_reject`](../../addons/clickerp_sale_control/action_info.py) | Sedang | Menolak pengajuan yang diajukan bersama ini, yaitu diskon atau syarat khususnya. | Sales dapat mengajukannya lagi. | tooltip |
| [Tolak · `clickerp.sale.exception` `action_reject`](../../addons/clickerp_sale_control/views/exception_views.xml) | Sedang | Menolak syarat khusus yang diajukan. | Pemohon diberi tahu beserta alasannya. Sales dapat mengajukan persetujuan baru. | tooltip |
| [Ajukan / Ajukan Saja · `clickerp.sale.exception.wizard` `action_submit`](../../addons/clickerp_sale_control/views/exception_views.xml) | Sedang | Mengirim permintaan persetujuan syarat khusus ke penyetuju. | Selama menunggu, buka pengajuannya lalu klik “Tarik Pengajuan”. | tooltip |
| [Ajukan & Setujui · `clickerp.sale.exception.wizard` `action_submit_approve`](../../addons/clickerp_sale_control/views/exception_views.xml) | Sedang | Mengajukan syarat khusus sekaligus menyetujuinya sendiri. | Penawaran atau pesanannya langsung memakai syarat ini. Riwayatnya ditandai disetujui sendiri. Persetujuan tidak bisa ditarik. Bila keliru, ubah lagi terminnya di penawaran atau pesanan. | tooltip |
| [`product.product` `action_extend_price`](../../addons/clickerp_sale_control/action_info.py) | Rendah | Membuka pilihan tanggal untuk memperpanjang masa berlaku harganya. | Tidak mengubah data lain. | tooltip |
| [Buat Nota Kredit · `sale.order` `action_dp_credit_note`](../../addons/clickerp_sale_control/views/down_payment_views.xml) | Sedang | Membuat nota kredit draf untuk faktur terbit dari pesanan yang batal, lalu membukanya. | Nota kredit yang sudah ada hanya dibuka lagi. Selama masih draf, nota kreditnya bisa dibatalkan di halaman nota. | tooltip |

### clickerp_sales_allocation

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Serahkan · `clickerp.allocation.candidate` `action_choose`](../../addons/clickerp_sales_allocation/views/allocation_views.xml) | Sedang | Menyerahkan prospek ke calon ini, bukan sekadar melihatnya. | Inquiry beserta peluangnya berpindah, dan penerima baru diberi tugas. PJ kontak pelanggannya tidak berubah. Tidak bisa diputuskan ulang dari usulan ini; ganti pemiliknya langsung di Inquiry. | tooltip |
| [Serahkan ke Usulannya · `clickerp.allocation.decision` `action_accept`](../../addons/clickerp_sales_allocation/views/allocation_views.xml) | Sedang | Menyerahkan prospek ke sales yang diusulkan. | Inquiry beserta peluangnya berpindah, dan penerima baru diberi tugas. PJ kontak pelanggannya tidak berubah. Tidak bisa diputuskan ulang dari usulan ini; ganti pemiliknya langsung di Inquiry. | tooltip |
| [Biarkan · `clickerp.allocation.decision` `action_keep`](../../addons/clickerp_sales_allocation/views/allocation_views.xml) | Sedang | Membiarkan prospek tetap pada sales yang menanganinya sekarang. | Tidak bisa diputuskan ulang dari usulan ini; ganti pemiliknya langsung di Inquiry. | tooltip |
| [Hitung Ulang Sekarang · `clickerp.allocation.policy` `action_recompute`](../../addons/clickerp_sales_allocation/views/policy_views.xml) | Rendah | Menghitung ulang indeks sales untuk pembagian prospek. | Tidak mengubah data lain. | tooltip |
| [Jadikan Aturan yang Berlaku · `clickerp.allocation.simulation` `action_apply`](../../addons/clickerp_sales_allocation/views/allocation_views.xml) | Sedang | Mengganti Aturan Pembagian Prospek dengan pengaturan simulasi ini. | Aturannya bisa diubah lagi di layar Aturan Pembagian Prospek. | dialog konfirmasi: “Ya, Terapkan Aturan Ini” |
| [Serahkan ke Usulannya · `pi.inquiry` `action_allocation_accept`](../../addons/clickerp_sales_allocation/views/allocation_views.xml) | Sedang | Menyerahkan prospek ke sales yang diusulkan. | Inquiry beserta peluangnya berpindah, dan penerima baru diberi tugas. PJ kontak pelanggannya tidak berubah. Tidak bisa diputuskan ulang dari usulan ini; ganti pemiliknya langsung di Inquiry. | tooltip |
| [Biarkan · `pi.inquiry` `action_allocation_keep`](../../addons/clickerp_sales_allocation/views/allocation_views.xml) | Sedang | Membiarkan prospek tetap pada sales yang menanganinya sekarang. | Tidak bisa diputuskan ulang dari usulan ini; ganti pemiliknya langsung di Inquiry. | tooltip |

### clickerp_sales_attribution

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Ajukan Pembagian · `clickerp.attribution` `action_propose`](../../addons/clickerp_sales_attribution/views/attribution_views.xml) | Sedang | Mengajukan pembagian komisi ke penyetuju. | Selama menunggu, penyetuju dapat menolaknya. | tooltip |
| [Baca Ulang Dokumennya · `clickerp.attribution` `action_refresh`](../../addons/clickerp_sales_attribution/views/attribution_views.xml) | Sedang | Membaca ulang dokumen pesanan untuk menyusun lagi usulan pembagian. | Ubah hasilnya lewat pencatatan kontribusi. | tooltip |
| [Tolak · `clickerp.attribution` `action_reject`](../../addons/clickerp_sales_attribution/views/attribution_views.xml) | Sedang | Menolak usulan pembagian; yang pernah disetujui tetap berlaku. | Manajer bisa mengajukan lagi lewat “Ajukan Pembagian”. | tooltip |
| [Tinjau Ulang · `clickerp.attribution` `action_review_again`](../../addons/clickerp_sales_attribution/views/attribution_views.xml) | Sedang | Membuka lagi pembagian yang sudah disetujui untuk ditinjau ulang. | Pembagian lama tetap berlaku sampai ada keputusan baru. Ajukan lagi lewat “Ajukan Pembagian”. | dialog konfirmasi: “Ya, Tinjau Ulang” |
| [Akui · `clickerp.contribution` `action_accept`](../../addons/clickerp_sales_attribution/views/attribution_views.xml) | Sedang | Mengakui kontribusi ini sehingga ikut diperhitungkan dalam pembagian. | Tidak ada tombol untuk menariknya. | tooltip |
| [Tidak · `clickerp.contribution` `action_refuse`](../../addons/clickerp_sales_attribution/views/attribution_views.xml) | Sedang | Menolak klaim kontribusi ini. | Kontribusinya bisa dicatat lagi. | tooltip |

### clickerp_sales_marketing_report

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Isi dari Hasil Periode Lalu · `clickerp.sales.target` `action_fill_from_actual`](../../addons/clickerp_sales_marketing_report/views/target_views.xml) | Sedang | Mengisi target yang masih kosong dengan hasil periode sebelumnya. | Target yang sudah terisi tidak diubah. Angkanya bisa diubah langsung di tabel. | tooltip |
| [Salin · `clickerp.sales.target.copy` `action_copy`](../../addons/clickerp_sales_marketing_report/views/target_views.xml) | Sedang | Menyalin target periode asal ke periode tujuan. | Target tujuan yang sudah ada tidak ditimpa. Target hasil salinan bisa diubah atau dihapus. | tooltip |

### clickerp_serial

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan / Simpan Dulu · `clickerp.serial.entry` `action_save`](../../addons/clickerp_serial/views/entry_views.xml) | Sedang | Menyimpan nomor seri yang sudah diisi tanpa memvalidasi dokumennya. | Buka “Isi Nomor Seri” lagi untuk mengubahnya. | tooltip |
| [Sejak Diterima · `clickerp.serial.policy` `action_preset_receiving`](../../addons/clickerp_serial/views/policy_views.xml) | Sedang | Mengatur nomor seri diminta sejak barang diterima sampai dikirim. | Bila sudah dimulai, aturannya langsung berlaku. Ubah lagi pilihan di daftarnya. | tooltip |
| [Saat Dikirim Saja · `clickerp.serial.policy` `action_preset_shipping`](../../addons/clickerp_serial/views/policy_views.xml) | Sedang | Mengatur nomor seri hanya diminta saat barang dikirim. | Bila sudah dimulai, aturannya langsung berlaku. Ubah lagi pilihan di daftarnya. | tooltip |
| [Hentikan · `clickerp.serial.policy` `action_stop`](../../addons/clickerp_serial/views/policy_views.xml) | Sedang | Berhenti meminta nomor seri. Nomor yang sudah tercatat tetap tersimpan. | Barangnya tetap ditandai dilacak. Klik “Mulai” untuk meminta nomor lagi. | dialog konfirmasi: “Ya, Hentikan Nomor Seri” |

### clickerp_sign

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Minta Tanda Tangan · `clickerp.documents.document` `action_request_signature`](../../addons/clickerp_sign/views/document_views.xml) | Sedang | Menyiapkan permintaan tanda tangan untuk dokumen ini; belum ada yang dikirim. | Untuk berkas PDF di Dokumen, templat tanda tangan baru dibuat. Tutup jendelanya; templat yang sudah dibuat tetap tersimpan. | tooltip |
| [Kirim Ulang / Ingatkan · `clickerp.sign.request` `action_resend`](../../addons/clickerp_sign/views/request_views.xml) | Sedang | Mengirim email pengingat ke penandatangan yang belum menandatangani. | Email yang sudah terkirim tidak bisa ditarik. | tooltip |
| [Kirim · `clickerp.sign.request` `action_send`](../../addons/clickerp_sign/views/request_views.xml) | Sedang | Mengirim dokumen ini ke penandatangan lewat email. | Tiap penerima mendapat tautan tanda tangan pribadi. Bila berurutan, yang dikirimi hanya giliran pertama. “Batalkan” mematikan tautannya, tetapi email yang sudah terkirim tidak bisa ditarik. | tooltip |
| [Simpan Draf · `clickerp.sign.send.wizard` `action_save_draft`](../../addons/clickerp_sign/wizard/wizard_views.xml) | Sedang | Menyimpan permintaan tanda tangan sebagai draf tanpa mengirimnya. | Klik “Batalkan” di permintaannya. | tooltip |

### clickerp_smartfill

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [`clickerp.smartfill.mixin` `action_zf_apply_preset`](../../addons/clickerp_smartfill/action_info.py) | Sedang | Mengisi kolom yang masih kosong dari preset yang cocok. | Isian yang sudah Anda tulis tidak diubah. Ubah lagi isiannya. | tooltip |
| [`clickerp.smartfill.mixin` `action_zf_save_preset`](../../addons/clickerp_smartfill/action_info.py) | Sedang | Menyimpan isian dokumen ini sebagai preset untuk dipakai lagi. | Ubah atau hapus presetnya di daftar Preset Isian. | tooltip |

### clickerp_spreadsheet

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Simpan Versi · `clickerp.documents.document` `sheet_save_version`](../../addons/clickerp_spreadsheet/views/document_views.xml) | Rendah | Menyimpan salinan isi spreadsheet saat ini ke riwayat versi. | Tidak mengubah data lain. | tooltip |
| [Jalankan · `clickerp.spreadsheet.ai.wizard` `action_run`](../../addons/clickerp_spreadsheet/wizard/wizard_views.xml) | Sedang | Meminta AI membuat lembar, menyusun rumus, atau menjelaskan isi spreadsheet. | Permintaan Anda dikirim ke penyedia AI yang diatur. Hanya pilihan membuat lembar yang mengubah spreadsheet. Hapus lembar yang dibuat bila tidak dipakai. | tooltip |
| [Sisipkan · `clickerp.spreadsheet.insert.wizard` `action_insert`](../../addons/clickerp_spreadsheet/wizard/wizard_views.xml) | Sedang | Menyisipkan daftar atau tabel rekap data ke spreadsheet ini. | Ditambahkan sebagai lembar di spreadsheet. Hapus lembar barunya. | tooltip |
| [Buat dan Buka · `clickerp.spreadsheet.new.wizard` `action_create`](../../addons/clickerp_spreadsheet/wizard/wizard_views.xml) | Sedang | Membuat spreadsheet baru dari templat yang dipilih lalu membukanya. | Pindahkan ke sampah di Dokumen. | tooltip |

### clickerp_studio

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Jeda · `clickerp.studio.automation` `action_pause`](../../addons/clickerp_studio/views/studio_views.xml) | Sedang | Menghentikan sementara otomasi ini. | Klik “Aktifkan lagi”. | tooltip |
| [Aktifkan lagi · `clickerp.studio.automation` `action_resume`](../../addons/clickerp_studio/views/studio_views.xml) | Sedang | Mengaktifkan lagi otomasi ini sesuai jadwalnya. | Klik “Jeda”. | tooltip |
| [Aktifkan Otomasi · `clickerp.studio.automation.wizard` `action_create`](../../addons/clickerp_studio/wizard/wizard_views.xml) | Sedang | Mengaktifkan otomasi ini sehingga berjalan sendiri sesuai jadwal. | Berjalan dengan hak akses Anda. Klik “Jeda” di halaman otomasinya. | tooltip |
| [Tambah Kolom · `clickerp.studio.field.wizard` `action_create`](../../addons/clickerp_studio/views/field_views.xml) | Sedang | Menambah kolom baru pada jenis data ini untuk semua pengguna. | Tidak ada tombol untuk menghapusnya dari layar ini. | tooltip |
| [Buat dan Buka · `clickerp.studio.report.wizard` `action_create`](../../addons/clickerp_studio/wizard/wizard_views.xml) | Sedang | Menyimpan laporan buatan Anda lalu membukanya. | Hapus laporannya bila tidak dipakai. | tooltip |

### clickerp_subscriptions

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Tutup Langganan · `clickerp.subscription.close.wizard` `action_close`](../../addons/clickerp_subscriptions/views/order_views.xml) | Sedang | Menutup langganan sekarang atau di akhir periode, dengan alasannya. | Langganan yang sudah tertutup bisa dibuka lewat “Buka Kembali”. | tooltip |
| [Lanjutkan · `clickerp.subscription.resume.wizard` `action_resume`](../../addons/clickerp_subscriptions/views/billing_wizard_views.xml) | Sedang | Melanjutkan langganan sesuai pilihan penagihan masa jeda. | Masa jeda yang dipilih untuk ditagih akan ikut tertagih. Klik “Jeda” lagi selama belum ditagih. | tooltip |
| [Keluarkan dari Pengecualian · `sale.order` `action_clear_exception`](../../addons/clickerp_subscriptions/views/order_views.xml) | Sedang | Mengeluarkan langganan dari pengecualian sehingga penagihan otomatis jalan lagi. | Klik “Tandai Pembayaran Gagal” lagi. | tooltip |
| [Tandai Pembayaran Gagal · `sale.order` `action_mark_payment_failed`](../../addons/clickerp_subscriptions/views/order_views.xml) | Sedang | Menandai pembayaran gagal dan menghentikan penagihan otomatis. | Penjual dan petugas langganan diberi tugas. Klik “Keluarkan dari Pengecualian”. | tooltip |
| [Jeda · `sale.order` `action_sub_pause`](../../addons/clickerp_subscriptions/views/order_views.xml) | Sedang | Menjeda langganan sehingga tidak ditagih. | Klik “Lanjutkan”. | tooltip |
| [Perpanjang · `sale.order` `action_sub_renew`](../../addons/clickerp_subscriptions/views/order_views.xml) | Sedang | Membuat penawaran perpanjangan dari langganan ini. | Biaya sekali bayar tidak ikut disalin. Batalkan penawarannya bila tidak jadi. | tooltip |
| [Buka Kembali · `sale.order` `action_sub_reopen`](../../addons/clickerp_subscriptions/views/order_views.xml) | Sedang | Membuka kembali langganan yang berhenti atau ditutup. | Tagihan berikutnya diatur ke hari ini. Klik “Jeda” atau “Tutup Langganan”. | tooltip |
| [Lanjutkan · `sale.order` `action_sub_resume`](../../addons/clickerp_subscriptions/views/order_views.xml) | Sedang | Melanjutkan penagihan langganan yang dijeda. | Bila ada periode terlewat, Anda diminta memilih cara menagihnya. Klik “Jeda” lagi. | tooltip |
| [Upsell · `sale.order` `action_sub_upsell`](../../addons/clickerp_subscriptions/views/order_views.xml) | Sedang | Membuat penawaran tambahan (upsell) untuk langganan yang sedang berjalan. | Batalkan penawarannya bila tidak jadi. | tooltip |

### clickerp_tender_bond

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Nyatakan Berlaku · `clickerp.tender.bond` `action_activate`](../../addons/clickerp_tender_bond/views/bond_views.xml) | Sedang | Menyatakan jaminan berlaku dan mulai mengingatkan masa berlakunya. | Tidak ada tombol untuk kembali ke draf. | tooltip |
| [Siapkan Jurnal Uang Kembali · `clickerp.tender.bond` `action_book_back`](../../addons/clickerp_tender_bond/views/bond_views.xml) | Sedang | Menyiapkan draf jurnal uang jaminan yang kembali. | Draf yang sudah ada hanya dibuka lagi. Selama draf, jurnalnya bisa dibatalkan atau dihapus. | tooltip |
| [Siapkan Jurnal Kerugian · `clickerp.tender.bond` `action_book_claim`](../../addons/clickerp_tender_bond/views/bond_views.xml) | Sedang | Menyiapkan draf jurnal kerugian atas jaminan yang dicairkan. | Draf yang sudah ada hanya dibuka lagi. Selama draf, jurnalnya bisa dibatalkan atau dihapus. | tooltip |
| [Siapkan Jurnal Setoran · `clickerp.tender.bond` `action_book_out`](../../addons/clickerp_tender_bond/views/bond_views.xml) | Sedang | Menyiapkan draf jurnal biaya dan setoran jaminan untuk diperiksa Keuangan. | Draf yang sudah ada hanya dibuka lagi. Selama draf, jurnalnya bisa dibatalkan atau dihapus. | tooltip |
| [Dicairkan · `clickerp.tender.bond` `action_claimed`](../../addons/clickerp_tender_bond/views/bond_views.xml) | Sedang | Mencatat bahwa pemilik pekerjaan mencairkan jaminan ini. | Orang yang menangani dan Keuangan diberi tahu. Manajer Penjualan atau Keuangan bisa mengklik “Kembalikan Status”. | dialog konfirmasi: “Ya, Jaminan Dicairkan” |
| [Uang Sudah Kembali · `clickerp.tender.bond` `action_money_back`](../../addons/clickerp_tender_bond/views/bond_views.xml) | Sedang | Menandai uang jaminan sudah kembali tanpa membuat jurnal. | Draf jurnal setoran yang belum diposting dibatalkan. Penandaan hanya terhapus bila status “Sudah Dikembalikan” dibatalkan lewat “Kembalikan Status”. | dialog konfirmasi: “Ya, Uang Sudah Kembali” |
| [Boleh Ditarik · `clickerp.tender.bond` `action_release`](../../addons/clickerp_tender_bond/views/bond_views.xml) | Sedang | Menandai jaminan boleh ditarik dan mengingatkan untuk memintanya kembali. | Manajer Penjualan atau Keuangan bisa mengklik “Kembalikan Status”. | tooltip |
| [Sudah Dikembalikan · `clickerp.tender.bond` `action_returned`](../../addons/clickerp_tender_bond/views/bond_views.xml) | Sedang | Mencatat jaminan asli sudah diterima kembali. | Pengingatnya dihentikan. Manajer Penjualan atau Keuangan bisa mengklik “Kembalikan Status”. | dialog konfirmasi: “Ya, Jaminan Sudah Kembali” |
| [Kembalikan Status · `clickerp.tender.bond` `action_undo`](../../addons/clickerp_tender_bond/views/bond_views.xml) | Sedang | Mengembalikan status jaminan ke sebelumnya bila salah klik. | Tandai lagi dengan tombol yang sesuai. | tooltip |
| [Perpanjang · `clickerp.tender.bond.extend` `action_confirm`](../../addons/clickerp_tender_bond/wizard/extend_views.xml) | Sedang | Memperpanjang masa berlaku jaminan sampai tanggal baru. | Tanggal lama tetap tersimpan di riwayat. Tidak bisa dibatalkan; lewat “Perpanjang” tanggalnya hanya bisa dimajukan lagi. | tooltip |

### clickerp_wa_hub

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Batalkan · `clickerp.wa.dispatch.log` `action_cancel`](../../addons/clickerp_wa_hub/views/admin_views.xml) | Sedang | Membatalkan pesan yang belum terkirim. | Tidak bisa dilanjutkan. Buat kiriman baru bila masih diperlukan. | dialog konfirmasi: “Ya, Batalkan Pesan” |
| [Hapus dari Riwayat · `clickerp.wa.forget.log` `action_confirm`](../../addons/clickerp_wa_hub/views/composer_views.xml) | Sedang | Menyembunyikan pesan ini dari riwayat dengan alasan yang ditulis. | Nama Anda, waktu, dan alasannya disimpan. Tidak ada tombol untuk memunculkannya lagi. | tooltip |
| [Pilih · `clickerp.wa.history.candidate` `action_choose`](../../addons/clickerp_wa_hub/views/composer_views.xml) | Sedang | Memilih kontak yang benar supaya pesan yang tertahan bisa dikirim. | Pilihan ini diingat untuk nomor tersebut, dan pesannya masuk antrean kirim. Selama masih antre, pesannya bisa dibatalkan. | tooltip |
| [`clickerp.wa.history.line` `action_cancel`](../../addons/clickerp_wa_hub/action_info.py) | Sedang | Membatalkan pesan yang belum terkirim. | Tidak bisa dilanjutkan. Buat kiriman baru bila masih diperlukan. | dialog konfirmasi: “Ya, Batalkan Pesan” |
| [Kembalikan Cakupan Bawaan · `clickerp.wa.inbox` `action_default_scope`](../../addons/clickerp_wa_hub/views/admin_views.xml) | Sedang | Mengganti cakupan nomor ini dengan bawaan untuk jenisnya. | Atur lagi cakupannya secara manual. | dialog konfirmasi: “Ya, Kembalikan Cakupan” |
| [`clickerp.wa.inbox` `clickerp_wa_hub.action_wa_sync`](../../addons/clickerp_wa_hub/action_info.py) | Rendah | Mengambil daftar pengguna dan nomor terbaru dari OmniCRM. | Tidak mengubah data lain. | tooltip |
| [Akhiri Sekarang · `clickerp.wa.inbox.permission` `action_revoke`](../../addons/clickerp_wa_hub/views/admin_views.xml) | Sedang | Mengakhiri izin ini sekarang juga. | Buat izin baru bila masih diperlukan. | dialog konfirmasi: “Ya, Akhiri Izin” |
| [Periksa Modul Terpasang · `clickerp.wa.model.binding` `action_scan_modules`](../../addons/clickerp_wa_hub/views/admin_views.xml) | Rendah | Mendaftarkan jenis dokumen dari aplikasi terpasang ke menu Kirim WhatsApp. | Tidak mengubah data lain. | tooltip |
| [Coba Lagi · `clickerp.wa.outbox.event` `action_retry`](../../addons/clickerp_wa_hub/views/admin_views.xml) | Sedang | Memasukkan lagi kiriman yang gagal ke antrean WhatsApp. | Pesannya dicoba kirim lagi dengan penanda yang sama, supaya tidak terkirim dua kali. Tidak bisa ditarik setelah terkirim. | tooltip |
| [Verifikasi & Aktifkan · `clickerp.wa.user.mapping` `action_verify`](../../addons/clickerp_wa_hub/views/admin_views.xml) | Sedang | Menyatakan pasangan pengguna ini benar dan mengaktifkannya. | Matikan pilihan aktif pada pasangannya. | tooltip |
| [`clickerp.wa.user.mapping` `clickerp_wa_hub.action_wa_sync`](../../addons/clickerp_wa_hub/action_info.py) | Rendah | Mengambil daftar pengguna dan nomor terbaru dari OmniCRM. | Tidak mengubah data lain. | tooltip |
| [Proses Ulang · `clickerp.wa.webhook.event` `action_retry`](../../addons/clickerp_wa_hub/views/admin_views.xml) | Rendah | Memproses ulang kabar masuk yang gagal diolah. | Tidak mengubah data lain. | tooltip |

### clickerp_wa_marketing

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Hentikan Semua · `clickerp.wa.auto.control` `action_pause`](../../addons/clickerp_wa_marketing/wizard/control_views.xml) | Sedang | Menghentikan semua kiriman WhatsApp otomatis di perusahaan. | Klik “Lanjutkan”. | tooltip |

### clickerp_warranty

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Tawarkan Perpanjangan · `clickerp.customer.unit` `action_offer_extension`](../../addons/clickerp_warranty/views/unit_views.xml) | Sedang | Membuat draf penawaran perpanjangan garansi untuk diperiksa sales. Belum dikirim ke pelanggan. | Dari satu alat, alat lain milik pelanggan itu yang garansinya segera habis ikut ditawarkan. Tanda “Tidak Diperpanjang” pada alatnya dihapus. Batalkan penawarannya bila tidak jadi. | tooltip |
| [Tidak Diperpanjang · `clickerp.customer.unit` `action_skip_extension`](../../addons/clickerp_warranty/views/unit_views.xml) | Sedang | Menandai pelanggan tidak berminat, sehingga perpanjangan alat ini tidak diingatkan lagi. | Klik “Tawarkan Perpanjangan” bila kemudian berminat; tandanya dihapus. | tooltip |
| [Isi dari Pengiriman Sekarang · `clickerp.warranty.policy` `action_fetch`](../../addons/clickerp_warranty/views/policy_views.xml) | Rendah | Membaca pengiriman sekarang dan menambahkan barang bergaransi yang belum ada di daftar. | Tidak mengubah data lain. | tooltip |

### clickerp_website_crm

| Tindakan | Risiko | Tujuan | Akibat dan cara mengoreksi | Cara dijelaskan |
|---|---|---|---|---|
| [Impor · `clickerp.web.search.import` `action_import`](../../addons/clickerp_website_crm/views/search_console_views.xml) | Sedang | Menyimpan data pencarian dari berkas dan membuat laporan halamannya. | Data dengan rentang tanggal yang sama untuk situs itu diganti. Impor lagi berkas yang benar. | tooltip |
