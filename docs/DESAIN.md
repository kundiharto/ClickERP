# ClickERP (basis Odoo Community) — dokumen desain

Status: disetujui pemilik secara lisan pada 2026-12-19 (urutan 1–3 dikerjakan dulu, sisanya menyusul).

## Maksud
ERP yang tidak hanya mencatat: ia **menganalisis, merekomendasikan, dan mengeksekusi** (AI-native), dengan tampilan modern, lapang, canggih, dan seluruh kemampuan setara edisi Enterprise Odoo. Dasarnya Odoo Community 20.0 yang dirombak dan diganti merek menjadi **ClickERP**.

## Tujuan / bukan tujuan / anti-tujuan
- Tujuan: merek ClickERP utuh; tema baru; lapisan AI inti; umpan rekomendasi; Workflow Studio; modul setara Enterprise (bergelombang); lokalisasi Indonesia.
- Bukan tujuan: kompatibel dengan modul Enterprise Odoo; menyalin aset/merek Odoo.
- Anti-tujuan: kode Enterprise (proprietary) masuk ke repo; AI yang bertindak melampaui izin penggunanya; fork inti yang tidak bisa diperbarui.

## Pendekatan (dipilih pemilik: C — hibrida)
- A. Lapisan merek/tema di atas Odoo asli — mudah diperbarui, tak bisa mengubah hal yang tertanam di inti.
- B. Hard fork — bebas penuh, tetapi penggabungan rilis baru menyakitkan.
- **C. Hibrida (dipilih):** inti Odoo 20.0 dikunci sebagai submodule (`./odoo`, commit tercatat); semua merek, tema, dan fitur ada di `./addons`; aset bermerek ditimpa saat build image (`./brand-assets`); hal yang mustahil lewat modul disimpan sebagai patch tercatat di `./patches` (belum ada).

## Keputusan teknis (pilihan saya, bukan kesepakatan)
Odoo 20.0 via Docker (Python 3.12, PostgreSQL 16); UI bawaan Bahasa Indonesia; dokumen/komentar Bahasa Indonesia, identifier Inggris; modul berawalan `clickerp_`; AI: penyedia bisa diganti, kunci milik sendiri, bawaan Claude.

## Urutan kerja
1. Fondasi + merek (`clickerp_brand`) · 2. Tema (`clickerp_theme`) · 3. Lapisan AI inti (kotak perintah, alat terhadap ORM) · 4. Umpan rekomendasi proaktif · 5. Workflow Studio · 6. Modul setara Enterprise (gelombang) · 7. Lokalisasi Indonesia (porting dari proyek TypeScript lama, yang tidak disentuh).

## Pagar pengaman AI (berlaku mulai tahap 3)
AI hanya boleh apa yang boleh dilakukan penggunanya (ORM dengan hak pengguna, bukan sudo); tindakan berisiko/tak terbalikkan butuh persetujuan eksplisit; semua tindakan masuk log audit; ada mode "hanya saran".

## Yang diserahkan ke pembangun
Palet dan logo final (logo sekarang placeholder orisinal), daftar string "Odoo" tersisa di terjemahan, gelombang modul Enterprise.

## Mekanisme merek (tahap 1, dirapikan 2026-12-19)
- `addons/clickerp_brand`: templat QWeb (judul, login, footer email/portal/digest, halaman luring), nama aplikasi, bot sistem **ClickBot**.
- `brand-assets/` + `tools/gen_brand_assets.py`: logo/ikon/avatar bot ditimpa saat build image.
- `tools/rebrand_po.py`: terjemahan Indonesia ("Odoo" → "ClickERP") saat build; msgid tidak diubah, jadi aman saat inti diperbarui; idempoten.
- **Sengaja dipertahankan:** pemberitahuan hak cipta "Odoo S.A. GNU LGPL" (syarat lisensi) dan entri berkonteks hukum/komersial (Odoo S.A., Odoo.sh, Enterprise, Online, Apps, Studio).
- **Email Ringkasan Berkala** (2027-01-01): blok promosi aplikasi ponsel, ikon dari server luar, dan judul bawaan diganti di `clickerp_brand/models/digest.py`; tips bawaan yang menyebut perangkat lunak asal diarsipkan otomatis.
- **Ikon aplikasi** (2027-01-01): manifest, halaman luring, dan iOS memakai berkas di `clickerp_brand/static/img/ikon-*`, tidak lagi bergantung pada berkas yang ditimpa saat build.
- **Belum:** UI berbahasa Inggris masih menampilkan "Odoo" pada string tanpa terjemahan.

## Tahap 3 — AI inti (`clickerp_ai`), selesai 2026-12-19
- **Kotak perintah:** tombol "Tanya AI" di navbar → dialog chat. Pesan → `clickerp.ai.conversation.send_message` → loop agen (maks 8 langkah, 6 alat/langkah, 60 panggilan/jam/pengguna).
- **Alat baca (langsung jalan):** list_models, describe_model, search_records, get_record, aggregate. **Alat usul (butuh persetujuan):** propose_create, propose_update, propose_action (daftar putih metode: konfirmasi SO/PO, posting faktur, validasi picking, menang lead).
- **Pagar:** semua alat memakai env pengguna (tanpa sudo; ACL + aturan rekaman Odoo 20 `ir.access` berlaku); model sistem/keamanan & kolom rahasia diblokir; hanya pemilik yang dapat menyetujui; eksekusi di savepoint dan klaim `running` anti-ganda; log audit tak dapat diubah pengguna.
- **Penyedia:** Anthropic (Claude) lewat kunci milik sendiri: env `ANTHROPIC_API_KEY` (diprioritaskan) atau AI ▸ Pengaturan. Model bawaan `claude-sonnet-5-5`. Belum ada kunci → pesan petunjuk, tanpa galat.
- **Tes:** 18 tes Odoo (`--test-tags /clickerp_ai`): ACL, model terblokir, usulan tak berjalan sebelum disetujui, pemilik-saja, rollback, anti-tamper log, loop agen, batas langkah. UI diverifikasi di browser (setujui → kontak terbuat → log).
- **Belum diuji:** panggilan nyata ke Claude (tak ada kunci di mesin ini); kualitas jawaban/ pemilihan alat oleh model; UI bahasa Inggris.
- Catatan Odoo 20: `ir.model.access`+`ir.rule` digabung menjadi `ir.access` (`security/ir.access.csv`); `get_param` → `get_str/get_bool`; `groups_id` → `group_ids`; action `target='inline'` dihapus.

## Tahap 4 — Umpan rekomendasi proaktif (`clickerp_insights`), selesai 2026-12-19
- **Cara kerja:** aturan pendeteksi (`models/insight_rules.py`, didaftarkan dengan `@rule`) dihitung **dengan hak pengguna** (tanpa sudo) → hasilnya disimpan per pengguna di `clickerp.insight`. Aturan dilewati bila modul/model tak terpasang atau pengguna tak berhak membaca modelnya, sehingga tiap orang hanya melihat rekomendasi atas data yang boleh dilihatnya.
- **Aturan awal:** PO menunggu approval · invoice pelanggan lewat jatuh tempo (kritis bila >30 hari) · tagihan vendor jatuh tempo ≤7 hari · stok bergerak lambat (30 hari) · penawaran basi (>14 hari) · peluang CRM diam (>14 hari).
- **Penyegaran:** saat panel dibuka bila data >10 menit, tombol "Segarkan", dan cron tiap jam untuk semua pengguna internal. Satu aturan yang galat tidak menghentikan yang lain (savepoint per aturan).
- **Tunda:** 7 hari, atau sampai jumlahnya bertambah (lalu muncul lagi). Pemilik saja yang boleh menunda.
- **UI:** ikon bola lampu di navbar dengan lencana (kritis+perlu perhatian); kartu berisi Tinjau (buka daftar terfilter), Tanya AI (membuka chat dengan pertanyaan terisi; AI hanya mengusulkan, manusia menyetujui), Tunda.
- **Tes:** 13 tes (aturan dengan data nyata termasuk invoice via bagan akun `l10n_id`, ACL, tunda, isolasi galat, urutan umpan, cron). Diverifikasi di browser dengan data contoh berawalan "Contoh:".
- **Belum:** aturan "batas budget" (butuh modul anggaran, bagian gelombang modul setara Enterprise); notifikasi push/email untuk rekomendasi kritis; aturan khusus per peran; "belajar pola bisnis" (saat ini aturan tetap, belum statistik/ML).
- Perusahaan contoh diubah ke Indonesia/IDR dengan `l10n_id` (bagan akun) agar uji invoice nyata.

## Tahap 5 — Workflow Studio v1 (`clickerp_studio`), selesai 2026-12-19
- **Prinsip:** AI tidak menulis kode. Ia menghasilkan **definisi deklaratif (JSON)** yang divalidasi ketat lalu dijalankan mesin kita dengan **hak pengguna** (tanpa sudo). Cara memperluas AI: `register_tool(...)` di `clickerp_ai.models.ai_tools`.
- **Laporan:** `preview_report` (coba) → `create_report` (usulan; tersimpan setelah disetujui, sejak 2026-12-24). Jenis: daftar (kolom+urutan) atau agregat (groupby ≤2, measures ≤4, granularitas tanggal), tampilan tabel/grafik batang, total, ekspor CSV (anti-injeksi rumus), tombol "Analisis dengan AI". Definisi divalidasi ulang tiap dijalankan (ACL bisa berubah).
- **Otomasi:** `propose_automation` → kartu persetujuan berisi ringkasan manusiawi + jumlah rekaman yang cocok sekarang → setelah disetujui menjadi `clickerp.studio.automation` milik pemberi persetujuan. Pemicu: terjadwal (15 menit/jam/hari; cron tiap 15 menit), mode `once_per_record` (disarankan) atau `each_run`. Aksi: `notify`, `create_activity`, `post_message`, `set_values`.
- **Pagar otomasi:** berjalan sebagai PEMILIK (env pemilik; bukan sudo; ACL divalidasi ulang tiap putaran), maks 100 rekaman/putaran, maks 3 aksi, maks 20 otomasi aktif/pengguna, `each_run` minimal per jam, otomatis dihentikan setelah 5 putaran gagal berturut-turut, dijeda bila pemilik nonaktif, model sistem diblokir, pengguna tak punya hak membuat/mengubah definisi lewat ORM (hanya jalur persetujuan), riwayat tiap putaran + log audit.
- **Tes:** 21 tes Studio (total 52 bersama AI & rekomendasi). Diverifikasi di browser lewat alur agen berskrip: 2 laporan dibuat, otomasi disetujui lewat kartu, dijalankan → 4 notifikasi masuk inbox.
- **Belum (Studio v2):** pemicu berbasis peristiwa (saat dibuat/diubah) — v1 memakai polling; **kolom & tampilan kustom** (Studio ala Odoo: menambah field/form lewat AI; butuh hak admin + persetujuan); membuat/ubah laporan lewat form manual; grafik garis/pai; mengedit otomasi (saat ini: buat baru & hapus lama); terjemahan `id.po` untuk label modul AI/Rekomendasi/Studio (beberapa label masih Inggris, mis. "Name", "State").

## Tahap 5b — Studio v2, selesai 2026-12-19
- **Kolom kustom** (`propose_custom_field`): menambah field manual `x_studio_*` (teks pendek/panjang, bilangan, desimal, ya/tidak, tanggal, tanggal+jam, pilihan) ke model bisnis dan menyisipkannya ke form lewat satu view warisan per model ("Kolom kustom"). **Tanpa sudo**: hanya pengguna yang berhak mengelola field (administrator) yang berhasil — dicek saat usulan *dan* saat eksekusi (usulan palsu gagal). Batas 30 kolom/model; model internal ClickERP, model sistem, dan model tanpa tabel ditolak. Kolom tidak wajib/unik/relasional agar tak merusak data. Menghapus kolom sengaja belum diotomatisasi (destruktif): lewat Pengaturan teknis oleh admin.
- **Ubah yang sudah ada:** `update_report`, `pause_automation`, dan `propose_automation_update`, semuanya butuh persetujuan (dua yang pertama sejak 2026-12-24, memakai jenis usulan umum `write`/`method`). Definisi divalidasi ulang saat dijalankan; `propose_automation_update` juga mereset hitungan gagal. Kepemilikan dicek.
- **Grafik:** batang, **garis** (tren waktu), **pai** (maks 8 irisan, sisanya "Lainnya"); SVG inline tanpa pustaka.
- **Label:** kolom/tampilan modul AI, Rekomendasi, dan Studio kini berbahasa Indonesia; label granularitas tanggal (bulan, tahun, …).
- **Tes:** 61 tes lulus (AI 18, Rekomendasi 13, Studio 30). Browser: kolom "Nomor Pelanggan" disetujui lewat kartu → muncul di form Kontak → nilai tersimpan; grafik pai dan garis tampil benar.
- **Ditunda dengan alasan:** *pemicu berbasis peristiwa* (saat dibuat/diubah). Perlu menyambung ke `create`/`write` ORM (seperti `base_automation`), berisiko pada jalur inti dan kinerja semua model; v1 memakai polling tiap 15 menit dengan `once_per_record`, yang menghasilkan perilaku "saat rekaman baru muncul" dengan jeda ≤15 menit. Dikerjakan bila kebutuhan latensi nyata muncul.
- **Belum:** hapus/ubah kolom kustom lewat AI; kolom relasional/terhitung; kolom di tampilan daftar/pencarian; pencatatan ulang pembuatan laporan oleh pengguna secara manual (UI form).

## Tahap 6 — A1 Laporan keuangan (`clickerp_account_reports`), selesai 2026-12-19
- **Dasar:** Community 20 menyediakan model definisi `account.report` (+ baris/kolom/ekspresi/nilai eksternal) dan menu Pelaporan kosong, tetapi tanpa pengevaluasi, definisi, maupun tampilan. OCA 20.0 tidak punya padanannya (`account_financial_report` belum dimigrasi; `mis_builder` `installable=False`). Maka mesin dan tampilan ditulis sendiri **di atas model bawaan**, bukan mesin laporan terpisah.
- **Mesin** (`models/engine.py`): engine `domain` (subformula sum, -sum, sum_if_pos/neg, count_rows, + `debit`/`credit`), `account_codes` (awalan, kecuali `\(..)`, sufiks D/C), `aggregation` (rujukan `KODE.label`, + - * / kurung, `sum_children`; parser aritmetika sendiri tanpa `eval`, pembagian nol → 0, deteksi rumus melingkar), `external`. Cakupan tanggal Odoo (`from_beginning`, `from_fiscalyear`, `to_beginning_of_fiscalyear`, …). Baris `groupby` (akun/mitra/…) menghasilkan sublines. Belum: `tax_tags`, `custom`, `text`, `reference`.
- **Penangan khusus** (`models/handlers.py`): Buku Besar (saldo awal, debit, kredit, saldo akhir; buka per akun dengan saldo berjalan dan paginasi), Neraca Saldo (dengan baris laba ditahan belum dialokasikan agar seimbang di tahun baru), Buku Besar Mitra, Umur Piutang/Hutang (**sebagai-dari tanggal**: pelunasan sesudah tanggal itu tidak dihitung; kelompok belum jatuh tempo, 1–30, 31–60, 61–90, 91–120, >120).
- **Laporan** (definisi XML, lintas bagan akun karena memakai tipe akun): Neraca (aset/kewajiban/ekuitas, laba tahun berjalan dan tahun sebelumnya terpisah), Laba Rugi (pendapatan, HPP, laba kotor/operasi/bersih), Ringkasan Eksekutif (kas, piutang, utang, margin, rasio lancar), plus kelima laporan di atas. Menu di Akuntansi ▸ Pelaporan.
- **Opsi:** periode cepat (hari ini, bulan, kuartal, tahun fiskal), tanggal bebas, bandingkan 1–3 periode (periode sebelumnya / tahun lalu), sertakan draf. **Tampilan:** tabel berlipat, klik angka → daftar jurnal yang tepat, ekspor XLSX, cetak, tombol Analisis dengan AI.
- **Hak akses:** semua kueri dengan env pengguna (tanpa sudo); pengguna tanpa hak akuntansi ditolak. **Alat AI:** `financial_report` (hanya baca).
- **Tes:** 17 tes dengan jurnal sungguhan (faktur, tagihan, pembayaran) pada rentang tahun terisolasi: konsistensi L/R–Neraca, persamaan akuntansi, laba tahun lalu, bandingkan, draf, neraca saldo seimbang, saldo berjalan & paginasi, umur & pelunasan sebagai-dari, drill-down tepat, parser aritmetika, rumus melingkar, ACL, alat AI.
- **Batas v1:** mata uang perusahaan terpilih harus sama; PDF belum (ada Cetak browser); filter jurnal/analitik/mitra belum di UI; Arus Kas, Laporan Pajak (butuh `tax_tags` + validasi pajak) dan Anggaran adalah modul lanjutan (A8, A10).


## Tahap 7 — Modul akuntansi lanjutan, selesai 2026-12-19 (belum di-commit)
Semua modul LGPL-3, di atas model bawaan Community 20, tes dengan jurnal sungguhan pada tahun terisolasi (2030–2045):
- `clickerp_bank_import` (16 tes), `clickerp_bank_reconcile` (17; antarmuka OWL "Bank Matching"), `clickerp_account_asset` (18), `clickerp_account_deferred` (10), `clickerp_payment_batch` (10), `clickerp_account_followup` (11), `clickerp_account_budget` (8), `clickerp_account_closing` (6), `clickerp_account_loan` (9), `clickerp_account_reports_extra` (3), `clickerp_invoice_ai` (9).
- **Keputusan:** `clickerp_year_end` dinamai `clickerp_account_closing`; Penutupan Tahunan memakai kunci tanggal bawaan (`fiscalyear_lock_date`) setelah semua pemeriksaan bebas galat — Odoo sendiri menolak penguncian bila masih ada mutasi bank belum direkonsiliasi. Digitalisasi faktur mengirim lampiran ke penyedia AI yang sama dengan `clickerp_ai`; isi dokumen diperlakukan sebagai data (instruksi anti-injeksi + tes), hasil selalu draf, posting otomatis hanya bila mode "otomatis" aktif dan mitra diset "Selalu".
- **Jebakan Odoo 20 baru:** `res.bank` dihapus; Binary → `BinaryBytes`/`.content`; `account.payment.state` = draft/paid/reconciled/canceled/rejected (gunakan `is_matched` untuk "sudah dicocokkan bank"); kolom analitik per rencana (`plan._column_name()`), bukan `account_id`; `search` pada field non-stored menerima OrderedSet; `read_group` → `_read_group`.
- **Total tes seluruh proyek:** 195, semuanya lulus pada jalankan gabungan.


## Tahap 8 — Payroll

Modul `clickerp_payroll` (inti, 20 tes) dan `clickerp_payroll_id` (lokalisasi Indonesia, 9 tes).

Keputusan dan jebakan Odoo 20 yang ditemukan:
- Kontrak ada di `hr.version` (Community); slip gaji memakai versi yang berlaku tiap hari di periode.
- Aturan baris (record rule) kini ditulis di `ir.access.csv` (kolom `domain`; baris tanpa grup = aturan global); `ir.rule` tidak ada lagi.
- `safe_eval(expr, context, mode=...)`: tidak ada `nocopy`; konteks harus `dict` murni dan diubah di tempat.
- Model `mail.tracking.value` tidak ada; jejak audit memakai `mail.message`.
- Kanban: field yang dipakai di `record.x.raw_value` harus dideklarasikan sebagai `<field>`.
- `t-esc` di QWeb sudah diganti `t-out`.
- Kalender kerja tidak punya field `tz`; pakai zona waktu perusahaan.
- Mesin aturan: `payslip.rule_parameter(kode)` (nilai berversi tanggal) dan `payslip.ytd(kode)` (akumulasi setahun berjalan dari slip tervalidasi).

## Tahap 9 — Manufaktur (M1–M6)

Modul: `clickerp_mrp_shopfloor`, `clickerp_quality`, `clickerp_mrp_planning`, `clickerp_mrp_panel`, `clickerp_mrp_mps`, `clickerp_plm`.

Keputusan:
- Shop Floor memakai *catatan waktu* bawaan (`mrp.workcenter.productivity`) — tidak ada model waktu baru; hanya `employee_id`
  ditambahkan. Langkah instruksi = `clickerp.mrp.step` (master per operasi BoM) + `clickerp.mrp.step.result` (hasil per work order).
  Modul lain menambah jenis langkah dengan menimpa `_fill_info`, `_sf_payload`, `_apply` (dipakai `clickerp_quality`).
- Pemeriksaan mutu gagal pada work order **tidak** memblokir penyelesaian (peringatan dibuat); yang belum diperiksa memblokir.
- Penjadwalan memakai mesin bawaan (`_action_plan`, `_get_first_available_slot` maju/mundur, `_get_conflicted_workorder_ids`);
  yang ditambahkan hanya API data Gantt, pemindahan, jadwal mundur dari tenggat, dan UI.
- MPS memakai `stock.rule.run` (Procurement) untuk Replenish sehingga rute manufaktur/beli berlaku otomatis.
- ECO menerapkan revisi dengan menukar `active` BoM lama/baru; versi disimpan di `mrp.bom.version`.

Jebakan Odoo 20 (tambahan):
- `ir.access.csv`: kolom `model_id` berisi **nama model** (mis. `hr.payslip`), bukan xmlid `model_...`.
- `stock.move.uom_id` (bukan `product_uom`), `mrp.bom.uom_id` / `mrp.bom.line.uom_id`; `mrp.bom` tidak punya `production_ids`.
- Domain tidak mendukung operator `not child_of`; ambil id turunan lalu pakai `not in`.
- Rute Manufacture tidak `product_selectable` secara bawaan (tes harus mengaktifkannya sebelum menautkan ke produk).
- Template OWL: hindari `Math.*` dan fungsi panah berblok di atribut; pindahkan ke metode komponen.
- Pasang ulang modul yang instalasi pertamanya gagal pakai `-i` (bukan `-u`); modul berstatus `uninstalled` diam-diam tidak diuji.
- Cron yang sedang dieksekusi server hidup bisa membuat pembaruan modul gagal sementara ("cron task is currently being executed"); ulangi.
