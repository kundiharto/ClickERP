# Audit Integrasi Lintas Modul ClickERP

Tanggal: 2026-12-20 · Cakupan: seluruh 34 modul di `addons/` (dari `clickerp_brand` sampai `clickerp_field_service`) · **Tidak ada kode yang diubah** oleh audit ini.

## 0. Status perbaikan

**Gelombang 1 selesai (2026-12-20)** — 477 tes seluruh modul lulus (sebelumnya 461):
- **C-02**: 16 model kini punya aturan perusahaan global; tes struktural (setiap model ClickERP ber-`company_id` wajib punya aturan) dan tes perilaku isolasi.
- **I-03**: modul `clickerp_roles` — 10 paket peran + matriks izin yang diuji (lihat `docs/IZIN_DAN_PERAN.md`).
- **I-02**: layanan `clickerp.ai.service` (log audit di transaksi terpisah agar tidak hilang saat galat, batas pemakaian per jam, penyamaran email/telepon/NPWP/nomor panjang, opsi dimatikan); 4 pemanggil (Dokumen, Spreadsheet, Pemasaran, Invoice AI) dialihkan; pagar tes melarang pemanggilan `_get_provider` langsung di modul lain. 9 baris log uji yang sempat tersimpan di database dev dibersihkan.
- **C-04**: 6 templat `mail.template` (Sign ×3, Helpdesk, Appointment, Planning) dengan layout bermerek lewat pembantu `mail.template.clickerp_send`; pagar tes melarang `mail.mail.create` tertulis di modul (kecuali isi kupon Pemasaran yang memang buatan pengguna). **Cacat merek yang ditemukan saat verifikasi dan diperbaiki:** footer "Powered by" di email dan portal tampil kosong (penggantian teks tanpa elemen); kini menampilkan "ClickERP".

**Gelombang 2–6 selesai (2026-12-20)** — 520 tes seluruh modul lulus (dari 461 pada awal audit), termasuk 3 alur end-to-end dan uji kompilasi seluruh view.

| Temuan | Hasil |
|---|---|
| I-01 / I-04 persetujuan | `clickerp.approval.mixin` + gerbang per transaksi (opt-in) diadopsi pada **Pembelian (konfirmasi), Batch Pembayaran (validasi/file bank), Pay Run (validasi), ECO (terapkan)**; permintaan tertaut ke rekaman, hook hasil, tombol "Buka Rekaman". E2E menemukan dan memperbaiki cacat: nominal batch keluar bertanda negatif sehingga gerbang tidak aktif (kini nilai mutlak). |
| I-06 sentralisasi | 11 model (tambahan: prospek, tugas, tiket, slip gaji, appraisal, ECO, peringatan mutu) |
| I-07 tanda tangan | `clickerp.sign.mixin` + tindakan "Minta Tanda Tangan" di Penjualan, Karyawan, Kontak, Tugas; callback (opsional konfirmasi pesanan otomatis); lampiran hasil di chatter |
| I-08 Planning ↔ SDM | peran Planning tampil di form karyawan; cuti disetujui membuka shift bertabrakan (atau hanya mencatat, bisa diatur). **Belum:** shift → entri kerja/lembur Payroll |
| I-09 Janji Temu ↔ Planning | opsi per jenis: abaikan / hanya saat shift / hanya di luar shift |
| I-10 kontak | `res.partner._clickerp_find_or_create` dipakai Helpdesk dan Janji Temu |
| I-11 Field Service | jam kerja → baris analitik proyek; material → pengiriman stok (opsi); pesanan dikonfirmasi otomatis (opsi). **Belum:** timesheet resmi (`hr_timesheet` tak terpasang), realisasi Anggaran |
| I-12 Helpdesk | Klasifikasi AI (label/tipe/prioritas, hanya nilai yang ada), Draf Balasan AI (catatan internal, bukan pesan ke pelanggan), Artikel Bantu dari Knowledge. **Belum:** rating inti, tautan Mutu |
| I-13 Pemasaran | 3 peristiwa baru: tiket ditutup, janji temu dikonfirmasi, dokumen ditandatangani |
| I-14 Payroll | "Buat Batch Pembayaran Gaji" dari Pay Run (hanya Administrator Payroll) |
| I-05 / I-16 Insight & AI | 9 aturan Insight baru (total 20); daftar putih aksi AI diperluas selektif (menyetujui permintaan tidak diizinkan) |
| C-05 UX | 37 ikon unik, urutan menu aplikasi unik, kartu portal "Tiket Dukungan" & "Dokumen Dibagikan" di beranda portal |
| C-03 pengaturan | menu terpadu Pengaturan ▸ ClickERP (pola penyimpanan tetap campuran) |
| C-06 peringatan | peringatan ORM (compute FSM, label ganda) dan `HTTPException returned` dihapus |
| C-08 konvensi | `docs/KONVENSI_INTEGRASI.md` |
| C-09 pengujian | E2E: Procure-to-Pay (persetujuan → PO → tagihan → bayar → batch → file bank), Support-to-Cash (tiket → tugas → Planning → stok/analitik → SO → faktur → bayar → survei), Hire-to-Pay (payroll → persetujuan → batch gaji); uji kompilasi >150 view; uji aksi klien & bundel JS. **Tidak mungkin di lingkungan ini:** uji browser/tour (container tanpa browser) |

### Masih terbuka (jujur)
Shift → entri kerja/lembur Payroll · operator Shop Floor ↔ shift · Field Service → timesheet resmi & Anggaran · rating Helpdesk vs `rating` inti · Mutu ↔ Helpdesk/Field Service · lampiran langkah Shop Floor → Dokumen · tanda tangan canvas FSM tetap terpisah dari Sign · tiga dasbor terpisah · kode sampah/versi/favorit di Dokumen & Knowledge masih ditulis dua kali · pengelompokan menu aplikasi · pengaturan belum seluruhnya `res.config.settings` · **seluruh antarmuka JavaScript belum dijalankan di browser**.

## 1. Ringkasan eksekutif

**Kesimpulan: ClickERP saat ini adalah kumpulan modul yang masing-masing sehat, dengan beberapa rantai integrasi yang benar-benar terhubung, tetapi belum menjadi satu ekosistem utuh.**

| Aspek | Kondisi |
|---|---|
| Kesehatan per modul | **Baik.** 461 tes lintas seluruh modul dijalankan bersamaan pada satu database: 0 gagal, 0 galat. |
| Rantai integrasi yang berjalan | Akuntansi (laporan → bank → rekonsiliasi → batch pembayaran; aset/ditangguhkan/pinjaman/anggaran/penutupan), Manufaktur (shop floor → mutu → jadwal → panel → insight), Dokumen → Sign / Spreadsheet, Field Service → Planning / Helpdesk / Penjualan / Project, Persetujuan → RFQ, Sentralisasi lampiran faktur/karyawan/penjualan/pembelian → Dokumen. |
| Integrasi yang parsial | Insights & AI proaktif (hanya mencakup 11 aturan: 6 inti + 5 manufaktur), Sentralisasi Dokumen (4 model dari puluhan), Sign (hanya dari Dokumen), Planning ↔ SDM/cuti/Janji Temu, Payroll ↔ pembayaran. |
| Integrasi yang belum ada | Persetujuan tidak dipakai modul lain (4 mekanisme persetujuan terpisah), AI di 4 modul tanpa log audit, paket peran/izin terpadu, aturan multi-perusahaan di 16 model, email/portal/ikon/pengaturan yang seragam, uji alur end-to-end. |

Keberhasilan tes **tidak** membuktikan keterpaduan: hampir semua tes menguji satu modul. Uji lintas modul hanya ada pada Field Service (Planning + Helpdesk), Sign/Spreadsheet (Dokumen).

**Temuan: 28 entri** (Tinggi 6 · Sedang 18 · Rendah 4); dua di antaranya turunan (I-04 dari I-01, I-16 dari I-05). Urutan perbaikan ada di bagian 7.

## 2. Metode dan tingkat bukti

Setiap temuan diberi penanda bukti:

- **[K]** terbaca dari kode (manifest, `_inherit`, relasi, pencarian teks).
- **[E]** dieksekusi pada database `clickerp` (transaksi di-rollback; tidak ada data tersisa).
- **[DB]** dibaca dari database (modul terpasang, grup, menu, aturan akses).
- **[T]** terbukti/terbantahkan oleh tes otomatis.

Yang dijalankan: pemindaian AST seluruh `models/` untuk relasi dan `_inherit` lintas modul; kueri grup/menu/aturan akses di database; skrip eksekusi alur (lampiran → Dokumen, Appointment vs shift Planning, dll.); satu putaran tes seluruh modul (`-u` semua modul ClickERP, `--test-tags` semua): **461 tes, 0 gagal**.

Batas audit: **tampilan/JavaScript tidak diuji di browser** (sesi ini tidak punya akses login). Temuan tentang UI bersumber dari kode.

## 3. Peta modul

### 3.1 Lapisan dan ketergantungan (manifest)

```
Fondasi        clickerp_brand ─► clickerp_theme
               clickerp_ai (app) ─► [brand]
               clickerp_insights ─► [ai]            clickerp_studio ─► [ai]

Keuangan       clickerp_account_reports ─► [ai]
                 ├─ _extra, _budget, _deferred, _followup   (semua ─► reports)
               clickerp_account_asset / _loan / _closing    (─► account)
               clickerp_bank_import ─► bank_reconcile ─► payment_batch
               clickerp_invoice_ai ─► [ai]

SDM            clickerp_payroll ─► clickerp_payroll_id      (hr, hr_work_entry, hr_holidays, account)
               clickerp_appraisals (hr_skills, survey, calendar)
               clickerp_planning (hr, resource)

Manufaktur     clickerp_mrp_shopfloor ─► clickerp_quality
               clickerp_mrp_planning, clickerp_mrp_mps, clickerp_plm (─► mrp)
               clickerp_mrp_panel ─► [insights, ai, shopfloor, mrp_planning]

Produktivitas  clickerp_documents ─► [ai] ─► clickerp_sign, clickerp_spreadsheet ─► [ai]
               clickerp_approvals (hr, product, purchase)
               clickerp_knowledge (mail, portal)             ← berdiri sendiri

Layanan        clickerp_helpdesk (mail, portal, resource)    ← berdiri sendiri
               clickerp_appointment (calendar, hr, resource) ← berdiri sendiri
               clickerp_field_service ─► [planning, helpdesk] + project, sale

Pemasaran      clickerp_marketing_automation ─► [ai] + mass_mailing(+sms), sale, loyalty
```

Modul berstatus "berdiri sendiri" (tidak bergantung ke modul ClickERP lain, dan tak ada yang bergantung padanya, selain yang tertulis): **Knowledge**, **Appointment**, **Approvals**, **Appraisals**, **Payroll**, **PLM**, **Account Asset/Loan/Closing**.

### 3.2 Ekstensi model lintas modul (`_inherit` pada model milik modul ClickERP lain) [K]

Hanya 7 pasangan: `field_service → helpdesk.ticket`, `field_service → planning.slot`, `quality → mrp.step.result`, `spreadsheet → documents.document`, `sign → documents.document`, `studio → ai.action/conversation/log`. Artinya hampir seluruh keterhubungan lewat model inti Odoo, bukan antar-modul ClickERP.

### 3.3 Hubungan data lintas modul ClickERP (relasi) [K]

Hanya: Field Service → Planning (slot) & Helpdesk (tiket); Sign → Dokumen (folder); Spreadsheet → Dokumen. Tidak ada relasi lain antar-modul ClickERP.

## 4. Matriks integrasi per proses bisnis

Legenda: ✅ berjalan (terverifikasi) · ◐ parsial · ✗ belum ada.

| Proses | Mata rantai | Status | Bukti |
|---|---|---|---|
| **Order-to-Cash** | Prospek → penawaran → pesanan → faktur → bayar | ✅ inti Odoo | – |
| | Faktur → Dokumen (arsip otomatis per jurnal) | ✅ | [E] |
| | Faktur → Tindak lanjut piutang (A6) | ✅ | [T] |
| | Pembayaran → rekonsiliasi bank | ✅ | [T] |
| | Penjualan → tanda tangan (Sign) | ✗ | [E] tidak ada tombol di `sale.order` |
| | Prospek/lead → Dokumen | ✗ | [E] |
| **Procure-to-Pay** | PO → anggaran (komitmen) | ✅ | [K] |
| | Permintaan Persetujuan (Pengadaan/Buat RFQ) → RFQ | ✅ | [T] |
| | PO → Persetujuan ClickERP sebelum konfirmasi | ✗ | [K] PO tetap memakai persetujuan inti |
| | Tagihan vendor → digitalisasi AI → batch pembayaran | ◐ | batch tanpa persetujuan [K] |
| **Record-to-Report** | Laporan keuangan, aset, ditangguhkan, pinjaman, anggaran, penutupan | ✅ | [T] |
| | Payroll → jurnal akuntansi | ✅ | [K] |
| | Payroll → batch pembayaran (transfer gaji) | ✗ | [K] |
| | Biaya lapangan (jam/material FSM) → analitik/anggaran | ✗ | [K] |
| **Hire-to-Retire** | Karyawan → Payroll, Appraisal, Planning, Dokumen | ◐ | peran Planning tidak tampil di form karyawan [K]; lampiran karyawan → Dokumen ✅ [E] |
| | Shift Planning → jam kerja Payroll | ✗ | [K] |
| | Cuti → konflik shift | ◐ | hanya penanda [K] |
| **Plan-to-Produce** | Pesanan produksi → shop floor → mutu → jadwal → panel → insight | ✅ | [T] |
| | PLM → persetujuan | ◐ | mekanisme sendiri [K] |
| | Operator MRP ↔ shift karyawan | ✗ | [K] |
| **Layanan/Dukungan** | Tiket → peluang CRM | ✅ | [T] |
| | Tiket → tugas lapangan → pesanan penjualan | ✅ | [T] |
| | Tugas lapangan → jadwal Planning | ✅ | [T] |
| | Tiket ↔ Knowledge (artikel bantu), Dokumen, Pemasaran | ✗ | [K][E] |
| | Tiket: klasifikasi/draf jawaban AI (catatan awal B5) | ✗ | [K] |
| **Janji temu** | Pemesanan → event kalender → peluang CRM | ✅ | [T] |
| | Ketersediaan mempertimbangkan shift Planning | ✗ | [E] |
| **Dokumen & Tanda Tangan** | Dokumen → Sign → hasil kembali ke Dokumen | ✅ | [T] |
| | Dokumen → Spreadsheet | ✅ | [T] |
| | Lampiran modul baru (lead, tugas, tiket, payslip, ECO) → Dokumen | ✗ | [E] |
| **AI & Insight** | AI baca data semua model yang diizinkan | ✅ | [K] |
| | AI usul aksi pada modul baru | ✗ | [K] daftar putih metode tak memuat modul baru |
| | Insight proaktif untuk modul baru | ✗ | [E] 11 aturan |

## 5. Temuan

Setiap temuan: **modul terdampak → masalah → dampak bisnis → solusi.**

### Tinggi

**I-01 · Persetujuan terpecah menjadi 4 mekanisme.** [K]
- Modul: `approvals`, `plm`, `payment_batch`, `payroll`, `ai` (aksi AI), `purchase` (inti).
- Masalah: `clickerp_approvals` hanya dipakai sebagai tujuan (RFQ). Tidak ada model lain yang memiliki relasi ke `clickerp.approval.request` [E]. PLM punya `clickerp.eco.approval`; aksi AI punya persetujuan sendiri; batch pembayaran dan payroll tanpa langkah persetujuan; PO memakai persetujuan inti.
- Dampak: tidak ada satu kotak masuk "perlu saya setujui"; pengeluaran uang (batch bayar, gaji) dapat berjalan tanpa persetujuan berjenjang.
- Solusi: `approval.mixin` (kategori otomatis + penguncian aksi sampai disetujui), lalu adopsi berurutan: batch pembayaran → payroll (pay run) → PO → ECO. Aksi AI tetap terpisah tetapi tampil di kotak masuk yang sama.

**I-02 · Pemanggilan AI di 4 modul tanpa log audit dan kontrol.** [K] ✅ **Selesai (gelombang 1, 2026-12-20)**
- Modul: `documents` (urut AI), `spreadsheet` (Tanya AI), `marketing_automation` (Tanya AI), `invoice_ai`, terhadap `clickerp_ai` (punya `clickerp.ai.log` dengan jenis `llm_call`/`llm_error`).
- Masalah: keempatnya memanggil `_get_provider().complete()` langsung; tidak mencatat log, tidak ada batas pemakaian, tidak ada penyaringan data sensitif sebelum dikirim ke penyedia AI.
- Dampak: audit AI tidak lengkap; biaya dan kebocoran data tidak terpantau; kebijakan privasi tidak dapat ditegakkan terpusat.
- Solusi: satu layanan `clickerp.ai.service` (`complete`, `ask_json`) yang mencatat log, menerapkan kuota/penyamaran, lalu ganti keempat pemanggil.

**I-03 · Paket peran dan izin tidak terpadu.** [DB] ✅ **Selesai (gelombang 1, 2026-12-20)**
- Modul: seluruh aplikasi.
- Masalah: 19 grup di 10 modul; modul dan pola berbeda: Sign/Helpdesk/Planning/Appointment/Approvals memakai grup sendiri; Documents/Knowledge memakai `base.group_user`. Tidak ada hierarki antar-modul, tidak ada paket peran ("Akuntan", "Staf SDM", "Agen CS", "Supervisor Produksi"). Admin menerima grup lewat daftar `user_ids` yang ditulis di tiap modul.
- Dampak: menambah pengguna butuh puluhan klik lintas grup; mudah terlewat (aplikasi tidak muncul) atau berlebih; tidak ada pengujian matriks hak.
- Solusi: modul `clickerp_roles` berisi paket peran (grup implied) + konvensi penamaan grup; tes matriks "peran × aplikasi × aksi".

**C-02 · 16 model berkolom `company_id` tanpa aturan perusahaan.** [DB] ✅ **Selesai (gelombang 1, 2026-12-20)**
- Model: `appointment.booking/type`, `approval.approver/category`, `budget`, `budget.line`, `closing`, `documents.folder`, `followup.line`, `helpdesk.sla/team`, `planning.template`, `quality.alert/point/team`, `sign.template`.
- Dampak: pada instalasi multi-perusahaan, pengguna perusahaan A dapat membaca/menulis data perusahaan B (anggaran, penutupan buku, tim helpdesk, folder dokumen).
- Solusi: aturan global `company_id in company_ids` per model + tes isolasi perusahaan.

**I-04 · Aksi persetujuan keuangan tanpa kontrol (turunan I-01).** [K]
- `payment_batch` memiliki status `draft/sent/reconciled` saja; `payroll` menutup slip tanpa persetujuan.
- Solusi: ikuti I-01.

**I-05 · Insight/AI proaktif tidak mengikuti pertumbuhan modul.** [E][K]
- Modul: `insights`, `ai` vs semua modul baru.
- Masalah: hanya 11 aturan (6 inti: persetujuan PO, faktur lewat tempo, tagihan jatuh tempo, stok lambat, penawaran basi, lead basi; 5 manufaktur). Tidak ada untuk: SLA gagal, persetujuan tertunda, shift terbuka, pemesanan menunggu, tanda tangan kedaluwarsa, aset/pinjaman/anggaran melewati batas, mutasi bank belum cocok, appraisal terlambat, slip belum dibayar. `METHOD_WHITELIST` AI hanya memuat 5 model inti: AI tidak dapat mengusulkan aksi pada modul baru [E].
- Dampak: nilai jual "ERP AI-native" hanya terasa pada modul awal.
- Solusi: tiap modul mendaftarkan aturan insight sendiri (pola `mrp_panel`); perluas daftar putih secara selektif (setujui permintaan, tutup tiket, terbitkan jadwal) dengan persetujuan wajib.

### Sedang

**I-06 · Sentralisasi Dokumen hanya 4 model.** [E]
- Terverifikasi: lampiran pada `account.move`, `hr.employee`, `sale.order` menjadi dokumen; `crm.lead`, `project.task` (foto/laporan FSM), tiket Helpdesk **tidak** [E]. Slip gaji, appraisal, ECO, peringatan mutu juga tidak. Tombol "Tambah ke Dokumen" di chatter belum ada.
- Solusi: tiap modul menyumbang aturan sentralisasi lewat data; opsi per aplikasi di Pengaturan.

**I-07 · Sign hanya dapat dimulai dari Dokumen.** [E]
- `sale.order`, `hr.employee`, `res.partner`, tugas FSM tidak memiliki tombol Minta Tanda Tangan (wizard mendukung `default_res_model` hanya untuk `res.partner`, tanpa tombol). Hasil tanda tangan tidak memicu status di record asal (mis. konfirmasi pesanan).
- Duplikasi: tiga mekanisme tanda tangan (Sign, tanda tangan canvas FSM, tanda tangan online Penjualan inti).
- Solusi: `sign.mixin` (tombol + tombol pintar + callback "sudah ditandatangani"); ganti tanda tangan FSM dengan Sign atau pakai bersama.

**I-08 · Planning ↔ SDM terputus.** [K]
- Field `planning_role_ids` pada `hr.employee` **tidak ada di formulir karyawan** [K]; hanya bisa diatur dari formulir Peran.
- Cuti yang disetujui hanya memberi penanda `leave_conflict`; tidak memunculkan shift terbuka atau peringatan saat cuti disetujui.
- Shift tidak menghasilkan entri kerja/lembur untuk Payroll (Payroll memakai kalender kerja resource).
- Solusi: tampilkan peran di form karyawan; hook cuti → tandai/buka shift; jembatan shift → `hr.work.entry`.

**I-09 · Appointment tidak mempertimbangkan Planning.** [E]
- Terverifikasi: host yang punya shift Planning diterbitkan pada jam tersebut tetap ditawari 3 slot (`_busy_user` hanya memeriksa pemesanan dan event kalender).
- Solusi: opsi per jenis janji temu "hanya di luar shift tertentu / hanya saat shift peran X".

**I-10 · Pembuatan kontak (partner) diulang di 3 tempat.** [K]
- Helpdesk (form web), Appointment (`_after_create`), `invoice_ai` (pencocokan NPWP), Sign (memerlukan partner). Aturan pencocokan berbeda (email vs NPWP; sensitivitas huruf).
- Dampak: kontak ganda, riwayat pelanggan terpecah.
- Solusi: layanan tunggal `res.partner._clickerp_find_or_create(...)`.

**I-11 · Field Service tidak tersambung ke biaya/stok/akuntansi.** [K]
- Timer sendiri (`clickerp.fsm.time`) bukan timesheet/analitik (`project_account` terpasang); material tidak mengurangi stok (tanpa pengiriman); SO dibuat manual tanpa konfirmasi/faktur otomatis; biaya tidak masuk Anggaran atau Payroll.
- Solusi: tulis ke `account.analytic.line`; picking material; opsi konfirmasi + faktur otomatis; sumber realisasi anggaran.

**I-12 · Helpdesk terisolasi dari Knowledge, AI, Pemasaran.** [K]
- Tidak ada artikel bantu (Knowledge), tidak ada klasifikasi/draf jawaban AI (catatan awal B5 menyebutnya), rating dibuat sendiri padahal modul `rating` inti ada, tidak ada peristiwa untuk Pemasaran (mis. tiket ditutup → survei/kampanye), tidak ada kaitan ke Mutu (peringatan mutu ↔ tiket).
- Solusi: Help Center dari Knowledge; AI draf; peristiwa ke Marketing; selaraskan rating.

**I-13 · Pemasaran tidak menjangkau modul baru.** [K]
- Pemicu "peristiwa" hanya langganan/keranjang/pembelian; target dapat model apa pun lewat domain, tetapi tidak ada peristiwa dari Helpdesk, Appointment, Sign, Appraisal; aktivitas WhatsApp ditunda (sesuai keputusan pemilik).
- Solusi: mekanisme peristiwa generik (`_trigger_event` dari mixin) + pemicu bawaan modul baru.

**I-14 · Payroll → pembayaran dan Payroll → Planning.** [K]
- Gaji dijurnal tetapi tidak membentuk batch pembayaran bank; shift tidak masuk perhitungan (lihat I-08).
- Solusi: tombol "Buat Batch Pembayaran Gaji" (setelah persetujuan I-01).

**I-15 · Manufaktur terpisah dari modul layanan.** [K]
- "Planning" ada dua (karyawan `clickerp_planning` dan work order `clickerp_mrp_planning`) tanpa tautan; operator shop floor tidak tahu shift; instruksi/foto langkah tidak tersimpan di Dokumen; Mutu tidak terhubung ke Helpdesk/Field Service; PLM tidak memakai Persetujuan.
- Solusi: tautkan operator ↔ shift (satu arah, opsional), simpan lampiran langkah ke Dokumen, ECO memakai mixin persetujuan.

**C-01 · Dependensi opsional tersembunyi.** [K]
- Banyak integrasi memakai `if 'model' in self.env` (Planning ↔ `hr.leave`, Appointment/Helpdesk ↔ `crm.lead`, Anggaran ↔ `purchase`, Dokumen ↔ model sentral) tanpa dideklarasikan; perilaku berubah menurut paket yang terpasang dan tidak terdokumentasi.
- Solusi: modul jembatan `auto_install` (mis. `clickerp_helpdesk_crm`) atau daftar dependensi opsional di dokumen.

**C-03 · Pengaturan tidak seragam.** [K]
- `res.config.settings` (AI, Deferred, Follow-up, Invoice AI) vs model transien sendiri (Dokumen, Planning) vs parameter sistem langsung; tidak ada satu tempat "Pengaturan ClickERP".
- Solusi: konvensi + halaman pengaturan terpadu.

**C-04 · Email ditulis dalam kode.** [K] ✅ **Selesai (gelombang 1, 2026-12-20)**
- Sign, Helpdesk, Appointment, Planning, Pemasaran membuat `mail.mail` dengan HTML tertulis; hanya Follow-up memakai `mail.template`. Tidak dapat disunting, tidak diterjemahkan, tidak memakai layout merek.
- Solusi: templat email sebagai data + layout `clickerp_brand`.

**C-05 · Branding dan penemuan fitur.** [K][DB]
- Seluruh 34 modul memakai ikon yang sama (checksum identik) → ikon aplikasi tidak dapat dibedakan. 14 aplikasi ClickERP di menu utama dengan urutan bertabrakan (62: Dokumen & Pemasaran; 70: Field Service & Project) dan tanpa pengelompokan. Rute portal `/my/tickets`, `/my/documents`, `/my/knowledge` tidak muncul di beranda portal (tak ada pewarisan `portal_my_home`) → pelanggan tidak menemukannya.
- Solusi: ikon per modul; pengelompokan menu/urutan baku; entri beranda portal.

**C-07 · Fitur duplikat.** [K]
- (a) 4 mekanisme persetujuan; (b) 3 mekanisme e-sign; (c) rating Helpdesk vs `rating` inti; (d) timer FSM vs timesheet; (e) sampah/versi/favorit/token berbagi ditulis dua kali (Dokumen, Knowledge); (f) tiga dasbor (Insights, Panel MRP, Spreadsheet Dashboards); (g) dua "Planning"; (h) alias email di Dokumen & Helpdesk; (i) pembuatan kontak ×3.
- Solusi: konsolidasi bertahap (mixin bersama untuk versi/sampah/favorit/token), prioritas (a)(b)(d).

**C-08 · Tidak ada kontrak event/API antarmodul.** [K]
- Integrasi memakai override langsung; tidak ada bus/hook terdokumentasi (selain pemicu Pemasaran). Setiap integrasi baru menyentuh banyak modul.
- Solusi: konvensi hook (`_clickerp_on_<peristiwa>`) + dokumentasi; mixin bersama (persetujuan, tanda tangan, sentralisasi, peristiwa).

**C-09 · Pengujian lintas modul dan browser belum ada.** [T]
- 461 tes lulus tetapi bersifat per modul; tidak ada uji alur end-to-end (mis. prospek → pesanan → tugas lapangan → faktur → pembayaran → rekonsiliasi; karyawan baru → payroll → batch bayar), uji matriks izin, atau uji browser. `clickerp_brand` dan `clickerp_theme` tanpa tes. Modul yang paling sedikit tesnya: Laporan Tambahan (3), Panel MRP (4), Penutupan (6), MPS (6).
- Solusi: suite uji E2E per proses; uji izin per peran; uji UI (tour) untuk aplikasi Owl.

**I-16 · Aksi AI pada modul baru ditolak oleh daftar putih.** [E]
- Bagian dari I-05; ditulis terpisah agar masuk pelacakan: usulan seperti "setujui permintaan", "tutup tiket", "terbitkan jadwal" tidak tersedia.

### Rendah

**C-06 · Peringatan ORM.** [T]
- `project.task`: `fsm_hours` dan `fsm_timer_running` memakai satu metode hitung dengan `store`/`compute_sudo` berbeda; label ganda pada `approval.request` (Tanggal/Kontak/Lokasi/Referensi/Nominal/Dokumen) dan `helpdesk.team` (Kebijakan SLA); satu peringatan aksesibilitas pada tampilan; 11 peringatan "returns an HTTPException instead of raising it" (rute yang `return request.not_found()`).
- Solusi: pisahkan metode hitung; beri label unik; ganti dengan `raise NotFound`.

**I-17 · Model tanpa hak akses.** [DB]
- `clickerp.studio.processed` tanpa baris akses (hanya diakses `sudo`; disengaja?). Dokumentasikan atau tambahkan.

**I-18 · Titik kecil.** [K]
- Sign/Documents/Appointment menampilkan jam dalam UTC di email; Helpdesk tanpa laporan SLA berjalan per jam kerja kustom; Planning tanpa portal "Jadwal Saya". Catat sebagai backlog.

**I-19 · Roadmap belum dikerjakan (bukan cacat).** 
- A10 pajak, A12 konsolidasi, C3 referral, C4 frontdesk, D2 barcode, E1 langganan, E2 sewa, E4 WhatsApp (ditunda pemilik), E5 marketplace.

## 6. Yang sudah berjalan baik (dipertahankan)

- Rantai Akuntansi lengkap dan teruji; Payroll memakai fondasi Odoo 20 (`hr.version`, work entry, cuti) dan menjurnal.
- Manufaktur: Shop Floor → Mutu → Jadwal → Panel → Insight; satu-satunya modul yang mendaftarkan aturan insight.
- Dokumen sebagai fondasi: Sign dan Spreadsheet memperluasnya dengan benar; sentralisasi lampiran faktur/karyawan/penjualan/pembelian terverifikasi.
- Field Service menyatukan Project, Penjualan, Planning, Helpdesk, dan tiket → tugas; hal ini model integrasi yang baik untuk ditiru.
- Disiplin pengujian server: seluruh modul memiliki tes (kecuali brand/theme).

## 7. Urutan perbaikan yang direkomendasikan

Prinsip: perbaiki fondasi lintas-modul dulu (keamanan, audit, mixin bersama), baru adopsi per proses, terakhir UX dan pengujian penuh.

| Gelombang | Isi | Temuan | Alasan urutan |
|---|---|---|---|
| **1 · Keamanan & audit** | Aturan multi-perusahaan; paket peran + tes matriks izin; layanan AI tunggal + log; templat email | C-02, I-03, I-02, C-04 | Risiko terbesar, perubahan terisolasi, tak mengubah alur bisnis |
| **2 · Mixin bersama** | `approval.mixin`, `sign.mixin`, aturan sentralisasi per modul, layanan kontak, konvensi hook/peristiwa | I-01, I-04, I-07, I-06, I-10, C-08 | Menghilangkan duplikasi sebelum menambah integrasi baru |
| **3 · Proses end-to-end** | Adopsi persetujuan (batch bayar, payroll, PO, ECO); Planning↔SDM/cuti/Janji Temu; FSM→timesheet/stok/faktur; Payroll→batch bayar; operator↔shift | I-08, I-09, I-11, I-14, I-15 | Menyambung proses yang kini terputus |
| **4 · Nilai AI & layanan** | Aturan Insight modul baru; daftar putih AI selektif; Helpdesk: Knowledge + AI + peristiwa Pemasaran | I-05, I-16, I-12, I-13 | Memanfaatkan fondasi gelombang 1–2 |
| **5 · UX & kesatuan** | Ikon per modul; pengelompokan menu; beranda portal; pengaturan terpadu; bersihkan peringatan | C-05, C-03, C-06 | Kosmetik setelah struktur stabil |
| **6 · Uji E2E & browser** | Suite alur penuh, uji izin, tour UI untuk Owl (Shop Floor, Gantt, Planning, Spreadsheet, Sign) | C-09 | Penutup; juga mengungkap galat tampilan yang belum pernah dijalankan |

Perkiraan: gelombang 1 kecil–sedang, 2 sedang, 3 besar, 4 sedang, 5 kecil, 6 sedang–besar. Disarankan dikerjakan satu gelombang per putaran dengan commit terpisah.

## 8. Catatan metodologi dan batas

- Audit ini bukan pengujian keamanan penuh; I-03/C-02 menunjuk celah struktural, bukan eksploitasi yang telah dibuktikan.
- Temuan UI (C-05) bersumber dari kode; belum diperiksa di layar.
- Dokumentasi Odoo yang menjadi acuan sebagian besar modul hanya terbaca sebagai ringkasan model; kecocokan label dengan Odoo asli belum diverifikasi (lihat `docs/KESENJANGAN.md`).
