# Peta HCM: yang dipakai, dikembangkan, dan dibuat baru

Hasil audit sebelum Smart HCM dibangun, pada kode di commit `60ac678`. Dari 54 kebutuhan, 16 dipakai apa adanya, 29 dikembangkan dari yang sudah ada, dan 9 benar-benar baru.

[← Kembali ke dokumen](../README.md) · [Versi JSON](hcm_reuse_vs_gap.json) · [Modul SDM](../modul/sdm.md)

- **REUSE:** sudah memenuhi kebutuhan dan dipakai langsung.
- **EXTEND:** ditambah pada model yang sudah ada.
- **NEW:** belum ada, dan alasannya diuraikan di [bagian model baru](#model-baru-dan-alasannya).

Tidak ada master karyawan, departemen, jabatan, absensi, cuti, atau aset yang dibuat ulang.

## Berubah saat dibangun

Peta di bawah adalah keadaan saat audit. Yang berubah: berkas dokumen karyawan disimpan di `hcm.document`, bukan di aplikasi Dokumen, supaya hak dokumen medis dan identitas tidak mengikuti hak folder.

Tiga hal lain di Gelombang 3: permintaan tenaga kerja memakai `hcm.manpower.request` dengan penyetuju dari Kebijakan SDM, bukan kategori Persetujuan; tingkat beban disimpan di `hcm.workload.signal` supaya potret Kinerja Kerja tetap utuh; dan modulnya menjadi tiga, bukan satu `clickerp_hcm_talent`.

## Yang ditemukan

- **Data karyawan sudah bertanggal.** Departemen, jabatan, jadwal, kontrak, dan upah tersimpan per versi. Atasan belum.
- **Penggajian sudah berjalan** beserta lembur, keterlambatan, PPh 21, BPJS, dan slip bersandi. HCM hanya menambah pemeriksaan dan persetujuan di sekelilingnya.
- **Mesin persetujuan, panduan, dan Insights sudah kuat.** HCM mendaftar ke sana dan tidak membuat mesin kedua.
- **Layanan mandiri karyawan masih tersebar.** Cuti, absensi, lembur, dan slip ada di aplikasi berbeda, dan hak cuti serta absen sendiri datang dari grup bawaan pengguna baru, bukan dari paket peran.
- **Belum ada:** penyimpanan bersandi, jejak siapa melihat data pribadi, impor mesin absensi, riwayat serah terima aset, pengganti persetujuan saat cuti, dan komisi.

## Gelombang 1: data inti dan operasional SDM

| Kebutuhan | Yang sudah ada | Keputusan | Yang dikerjakan | Risiko |
|---|---|---|---|---|
| Master karyawan | hr: hr_employee, hr_employee_public | **REUSE** | `hr.employee`. Dipakai langsung. Tetap satu-satunya master orang. Tidak ada tabel karyawan baru. | rendah |
| Master departemen, jabatan, lokasi kerja | hr: hr_department, hr_job, hr_work_location | **REUSE** | `hr.department, hr.job, hr.work.location`. Dipakai langsung. Tidak ada master kembar. | rendah |
| Kontrak dan organisasi bertanggal | hr: hr_version (date_version, contract_date_start/end, trial_date_end, department_id, job_id, wage) | **REUSE** | `hr.version, hr.employee._get_version()`. Dipakai langsung. Departemen, jabatan, jadwal, dan upah sudah bertanggal berlaku. Kontrak tumpang tindih sudah dicegah. | rendah |
| Riwayat atasan bertanggal | hr: hr_employee.parent_id (hanya nilai terkini, perubahan di chatter) | **EXTEND** | `hr.version.reporting_manager_id, disamakan dengan hr.employee.parent_id`. Kolom tambahan di versi yang sudah ada; penulisan parent_id tetap jalan seperti biasa. Atasan ikut versi, sehingga "siapa atasannya pada tanggal X" bisa dijawab. Pengecekan lingkaran atasan memakai validasi inti. | sedang |
| Status siklus hidup karyawan | hr: active, hr_employee_departure, hr_version.trial_date_end | **EXTEND** | `hr.employee.lifecycle_state`. Field di hr.employee, diturunkan dari kontrak, masa percobaan, dan catatan keluar; perpindahan divalidasi. Status candidate tetap milik hr.applicant sampai direkrut. | sedang |
| Jenis hubungan kerja (PKWT, PKWTT, magang, lepas) | hr: hr_employee_type, hr_version.fixed_term | **EXTEND** | `hr.employee.type.contract_kind`. Penanda di master tipe yang sudah ada. Nama tipe tetap bebas; penandanya dipakai aturan pengingat. | rendah |
| Karyawan 360° | hr: formulir karyawan; appraisals, payroll, hr_maintenance, hr_skills menambah tombol dan tab | **EXTEND** | `view hr.view_employee_form`. Tab tambahan di formulir yang ada; tiap tab membaca model pemiliknya. Tab sensitif hanya dirender untuk grup yang berhak. | sedang |
| Penyimpanan data pribadi terenkripsi | hr: hr_version.identification_id, passport_id, private_*; hr_employee.emergency_*; clickerp_payroll_id: hr_version.l10n_id_npwp | **EXTEND** | `jenis field terenkripsi pada kolom yang sama; kunci HCM_ENCRYPTION_KEY`. Kolom tetap, isinya menjadi sandi berversi. Kode lama membaca lewat field yang sama. Butuh kunci di .env dan cadangan database sebelum dipasang. Tidak ada tabel identitas kedua. | tinggi |
| Rekening gaji | base: res_partner_bank; hr: hr_employee.bank_account_ids, salary_distribution | **REUSE** | `res.partner.bank`. Dipakai langsung. Nomor rekening tetap di master bank karena dipakai file transfer dan jurnal. Aksesnya sudah dibatasi untuk SDM; tampilannya disamarkan. | sedang |
| Perubahan rekening dengan dua orang | Belum ada | **NEW** | `hcm.bank.change`. Pengajuan yang bila disetujui menulis res.partner.bank. pending_verification → approved | rejected. Pengaju dan pemilik rekening tidak bisa menyetujui. | tinggi |
| Jejak akses data pribadi | clickerp_payroll: jejak audit gaji lewat chatter; clickerp_ownership: riwayat hanya-tambah untuk penjualan | **NEW** | `hcm.audit.log`. Dicatat layanan data pribadi; tidak bisa diubah atau dihapus. Mencatat siapa, kapan, data apa, dan alasannya; nilainya tidak pernah dicatat. | sedang |
| Dokumen karyawan | clickerp_documents: folder berizin, versi, sentralisasi lampiran; clickerp_sign | **REUSE** | `clickerp.documents.document, clickerp.documents.version`. Berkas tetap di Dokumen; HCM menyimpan tautan dan masa berlakunya. Tidak ada penyimpanan berkas kedua. | sedang |
| Masa berlaku dokumen dan radar kedaluwarsa | hr: pengingat kontrak satu ambang; hr_skills: sertifikasi valid_to | **NEW** | `hcm.document, hcm.document.type`. Baris masa berlaku yang menunjuk berkas dan karyawan; kontrak dan sertifikasi dibaca dari master masing-masing. Ambang H-60/30/7 dan masa percobaan 30/60/90 hari menjadi pengaturan per jenis dokumen. | sedang |
| Aset kerja karyawan | maintenance + hr_maintenance: maintenance_equipment (serial_no, employee_id, assign_date) | **REUSE** | `maintenance.equipment`. Dipakai langsung. Tetap master aset kerja. Aset akuntansi tetap di clickerp_account_asset. | rendah |
| Serah terima dan clearance aset | hr_maintenance: hanya pemegang terakhir | **NEW** | `hcm.asset.handover`. Mencatat serah terima lalu memperbarui maintenance.equipment.employee_id. Kondisi awal dan akhir, tanggal kembali, bukti, petugas, status. | sedang |
| Absensi | hr_attendance: hr_attendance (GPS/IP, foto opsional, auto check-out); clickerp_payroll_policy: hr_attendance_exception | **REUSE** | `hr.attendance, hr.attendance.exception`. Dipakai langsung. Terlambat dan tidak hadir tetap dihitung Kebijakan Penggajian; tidak dibuat ulang. | sedang |
| Impor absensi mesin sidik jari | Belum ada | **NEW** | `hcm.attendance.import`. CSV diperiksa per baris lalu membuat hr.attendance. Batas ukuran, dedup, idempoten, zona WIB, penangkal rumus di laporan galat. | tinggi |
| Koreksi absensi dengan persetujuan | hr_attendance: ubah langsung oleh petugas | **NEW** | `hcm.attendance.correction`. Pengajuan yang bila disetujui menulis hr.attendance. Pola yang sama dengan Pengajuan Lembur: diajukan karyawan, diputuskan atasan. | sedang |
| Absen lapangan dengan area dan persetujuan privasi | hr_attendance: koordinat masuk/keluar | **EXTEND** | `hr.work.location (koordinat, radius), hr.attendance (hasil area), hr.employee (persetujuan)`. Kolom tambahan di model yang ada; mati sampai dinyalakan. Tanpa persetujuan karyawan, lokasinya tidak dinilai. | tinggi |
| Shift | clickerp_planning: clickerp_planning_slot, template, role | **REUSE** | `clickerp.planning.slot`. Dibaca untuk memeriksa bentrok | rendah |
| Lembur | clickerp_payroll_policy: hr_overtime_request | **REUSE** | `hr.overtime.request`. Dipakai langsung. Sudah disetujui atasan dan tidak bisa menyetujui milik sendiri. | rendah |
| Cuti, kuota, prorata, dan carry-over | hr_holidays: hr_leave, hr_leave_allocation, hr_leave_accrual_plan/level | **REUSE** | `hr.leave, hr.leave.allocation, hr.leave.accrual.plan`. Dipakai langsung. Kuota, prorata masa kerja, sisa yang dibawa, dan masa berlakunya sudah bisa diatur di Rencana Akrual. | sedang |
| Pemisahan pengaju dan pemutus cuti; batas cuti tim | hr_holidays: persetujuan atasan atau SDM | **EXTEND** | `hook hr.leave._check_approval_update()`. Pengaturan perusahaan. Aturannya disamakan dengan Persetujuan dan Lembur. Persentase tim yang cuti bersamaan menjadi peringatan, bukan larangan. | sedang |
| Libur nasional dan cuti bersama | resource: resource_calendar_leaves | **EXTEND** | `resource.calendar.leaves (jenis, sumber), pengisi daftar per tahun`. Daftar tanggal ditempel atau diunggah; sumber keputusannya dicatat. Data libur bawaan tidak memuat Indonesia. Tanggal tidak ditanam di kode karena ditetapkan pemerintah tiap tahun. | sedang |
| Penemuan masalah absensi | clickerp_payroll_policy: hr_attendance_exception (terlambat, tidak hadir) | **EXTEND** | `hcm.attendance.issue (lupa keluar, ganda, bentrok jadwal, telat berulang)`. Membaca absensi dan pengecualian yang ada. Terlambat dan tidak hadir tidak dihitung dua kali. | sedang |
| Delegasi persetujuan terjadwal | clickerp_approvals: delegasi manual per permintaan (delegated_by_id) | **EXTEND** | `clickerp.approval.delegation; hook clickerp.approval.request._ask_next()`. Penyetuju pengganti dipilih saat permintaan diteruskan; penyetuju asli tetap tercatat. Berlaku untuk Persetujuan umum, gerbang transaksi, dan Pengajuan Syarat Khusus karena semuanya memakai mesin yang sama. | tinggi |
| Onboarding | hr: mail_activity_plan Onboarding | **EXTEND** | `hcm.checklist (jenis onboarding) di atas mail.activity.plan`. Tahap dan statusnya disimpan; tugas orang tetap aktivitas biasa. Sepuluh tahap, bisa diulang tanpa membuat data ganda. Peran diberikan lewat kartu peran yang ada. | sedang |
| Offboarding dan pemindai dampak | hr: hr_employee_departure; hr_holidays, hr_maintenance membersihkan cuti dan peralatan | **EXTEND** | `hr.employee.departure; hcm.checklist (jenis offboarding); penyedia dampak di clickerp_roles`. Tiap modul mendaftarkan apa yang masih dipegang orang itu. Peralatan tidak lagi lepas diam-diam sebelum serah terimanya selesai. Riwayat lama tidak diubah. | tinggi |
| Layanan mandiri karyawan | hr_holidays, hr_attendance, clickerp_payroll (slip sendiri), clickerp_payroll_policy (lembur) | **EXTEND** | `layar Kepegawaian Saya`. Satu layar yang membuka data milik sendiri dari modul pemiliknya. Haknya datang dari grup bawaan pengguna baru, bukan dari paket peran, dan tersebar di beberapa aplikasi. | sedang |
| Dashboard SDM | clickerp_dashboard: pandangan SDM | **EXTEND** | `@widget baru di pandangan hr`. Kartu tambahan pada pandangan yang ada | rendah |
| Playbook SDM | clickerp_insights + clickerp_roles: bidang people, aturan leave_undecided | **EXTEND** | `add_subject/add_fact, RULES di clickerp_roles`. Aturan bawaan tambahan; tingkat 4 tetap ditolak gerbang layar. Jam tenang, tombol henti, batas per orang, dan anti-ganda sudah ada di mesinnya. | sedang |
| Peran dan izin | clickerp_roles: role_hr, role_hr_manager | **EXTEND** | `grup baru di clickerp_hcm, dibagikan lewat peran yang ada`. Peran lama ditambah; tidak ada peran kembar. Pembagian hak melihat data pribadi menunggu keputusan perusahaan. | tinggi |

## Gelombang 2: penggajian dan komisi

| Kebutuhan | Yang sudah ada | Keputusan | Yang dikerjakan | Risiko |
|---|---|---|---|---|
| Struktur gaji, slip, pay run, jurnal | clickerp_payroll: hr_payslip, hr_payslip_run, hr_payroll_structure, hr_salary_rule | **REUSE** | `hr.payslip, hr.payslip.run`. Dipakai langsung. Jurnal seimbang, sekali per slip, sudah ada. | sedang |
| PPh 21 TER, BPJS, dan parameter bertanggal | clickerp_payroll_id, clickerp_payroll: hr_rule_parameter(_value) | **REUSE** | `hr.rule.parameter.value`. Dipakai langsung. Rumus karyawan yang masuk tengah tahun menunggu konsultan pajak dan tidak diubah. | tinggi |
| Verifikasi aturan pemerintah | clickerp_payroll: hr_rule_parameter_value (tanpa status verifikasi) | **EXTEND** | `hr.rule.parameter.value (source_reference, verified_by, verified_at, version, status)`. Kolom tambahan; simulasi boleh, finalisasi ditahan selama belum diverifikasi | tinggi |
| Kebijakan lembur, terlambat, tidak hadir, uang harian, slip bersandi | clickerp_payroll_policy: hr_payroll_policy | **REUSE** | `hr.payroll.policy`. Dipakai langsung. Keputusan perusahaan tidak dibuka lagi. | rendah |
| Metode pajak gross, nett, gross-up | clickerp_payroll_id: gross | **EXTEND** | `hr.version.l10n_id_tax_method`. Aturan gaji tambahan | tinggi |
| Tahap periksa, setujui, dan kunci pay run | clickerp_payroll: draft → validated → paid | **EXTEND** | `hr.payslip.run.review_state, potret hasil`. Status tambahan di pay run yang sama; penyiap tidak menyetujui. Koreksi setelah dikunci lewat slip koreksi yang sudah ada. | tinggi |
| Penjelasan angka gaji | clickerp_payroll: basis_note; clickerp_payroll_policy: hr_payslip_policy_day | **EXTEND** | `hr.payslip._explain()`. Disusun dari baris slip, tanpa AI | rendah |
| Pemeriksa kejanggalan sebelum gajian | clickerp_payroll: hr_payroll_warning | **EXTEND** | `hr.payroll.warning.check_key`. Pemeriksaan tambahan. Ambang THP dan umur perubahan rekening menjadi pengaturan. | sedang |
| Komisi penjualan | clickerp_sales_marketing_report: target dan laporan, tanpa komisi; clickerp_ownership: pencatat pertama | **NEW** | `hcm.commission.plan, hcm.commission.entry`. Membaca pembayaran faktur; hasilnya menjadi hr.salary.attachment. Skema dan tarif menunggu keputusan perusahaan. Margin tanpa HPP ditandai estimated dan tidak difinalkan. | tinggi |
| Reimbursement | hr_expense, clickerp_expense_ai: hr_expense | **REUSE** | `hr.expense`. Dipakai langsung | rendah |
| Kasbon | clickerp_payroll: hr_salary_attachment (potongan) | **EXTEND** | `hcm.cash.advance → hr.salary.attachment`. Pengajuan yang bila dicairkan membuat potongan berulang | sedang |

## Gelombang 3: kinerja, keterampilan, dan perekrutan

| Kebutuhan | Yang sudah ada | Keputusan | Yang dikerjakan | Risiko |
|---|---|---|---|---|
| Penilaian, sasaran, umpan balik 360° | clickerp_appraisals: hr_appraisal, hr_appraisal_goal | **REUSE** | `hr.appraisal`. Dipakai langsung | rendah |
| Penilaian hybrid berbobot dan kalibrasi | clickerp_appraisals; clickerp_performance: clickerp_kpi_snapshot, clickerp_kpi_profile | **EXTEND** | `hr.appraisal (komponen berbobot)`. Mengambil nilai KPI yang sudah dikunci. Bobot berjumlah 100%. Data kurang ditandai incomplete, tidak dijadikan nol. | sedang |
| Radar beban kerja | clickerp_performance: clickerp_workload_snapshot, clickerp_work_capacity | **EXTEND** | `hcm.workload.signal`. Tingkat dihitung dari potret yang ada. Indikator operasional, bukan penilaian kesehatan. | sedang |
| Keterampilan dan sertifikasi | hr_skills: hr_employee_skill, hr_skill_level, hr_job_skill | **EXTEND** | `hr.skill (minimal orang)`. Peringatan bila keterampilan kritis hanya dikuasai satu orang. Tingkatnya memakai master yang ada. | rendah |
| Pelatihan | hr_skills: hr_resume_line; hr_skills_survey | **EXTEND** | `hr.resume.line`. Dipakai langsung ditambah pengajuan | rendah |
| Perekrutan | hr_recruitment: hr_applicant, hr_recruitment_stage | **REUSE** | `hr.applicant`. Tahap dipetakan ke tahap yang ada | rendah |
| Rekrut menjadi karyawan | hr_recruitment: create_employee_from_applicant() | **EXTEND** | `hr.applicant.create_employee_from_applicant()`. Membuka karyawan yang sudah dibuat, lalu memulai onboarding | sedang |
| Permintaan tenaga kerja | hr: hr_job.no_of_recruitment; clickerp_approvals | **NEW** | `hcm.manpower.request → hr.job`. Permintaan dengan potret keadaan tim, yang bila disetujui menambah target lowongan | rendah |
| Pulse anonim | survey: jawaban terhubung ke kontak | **NEW** | `hcm.pulse.answer`. Jawaban disimpan tanpa penunjuk orang; tanda sudah mengisi terpisah. Hasil tampil bila sedikitnya lima jawaban. | tinggi |
| Dasbor eksekutif SDM dan simulasi tenaga kerja | clickerp_dashboard | **EXTEND** | `@widget; hcm.scenario; hcm.brief.item`. Kartu dan simulasi yang tidak menulis data | sedang |
| Bantuan AI opsional | clickerp_ai: clickerp.ai.service | **EXTEND** | `clickerp.ai.service.ask_text()`. ENABLE_AI_HCM_ASSIST, mati sejak awal. Semua inti berjalan tanpa AI. Data pribadi tidak dikirim. | tinggi |

## Model baru dan alasannya

### Perubahan rekening dengan dua orang

- **Bukti belum ada:** Tidak ada model pengajuan rekening di hr, clickerp_payroll, atau clickerp_approvals.
- **Mengapa tidak memakai yang ada:** clickerp.approval.request menyimpan isi sebagai teks terbuka dan dibaca semua penyetuju kategori; nomor rekening perlu sandi dan jejak lihat.
- **Hubungan ke master:** employee_id → hr.employee; hasilnya ditulis ke res.partner.bank.
- **Risiko duplikasi:** Rendah: hanya menyimpan usulan, bukan rekening aktif.
- **Migrasi:** Tabel baru dan kosong; rekening lama tidak berubah.

### Jejak akses data pribadi

- **Bukti belum ada:** Tidak ada catatan "siapa melihat" di modul mana pun.
- **Mengapa tidak memakai yang ada:** Chatter hanya mencatat perubahan dan bisa memuat nilai lamanya; riwayat clickerp_ownership khusus penanggung jawab penjualan.
- **Hubungan ke master:** employee_id → hr.employee, user_id → res.users.
- **Risiko duplikasi:** Rendah: tidak mengulang isi data.
- **Migrasi:** Tabel baru dan kosong.

### Masa berlaku dokumen dan radar kedaluwarsa

- **Bukti belum ada:** clickerp.documents.document tidak punya tanggal berlaku atau jenis dokumen SDM.
- **Mengapa tidak memakai yang ada:** Menambah masa berlaku ke semua dokumen perusahaan mengubah aplikasi yang dipakai semua bagian.
- **Hubungan ke master:** employee_id → hr.employee, document_id → clickerp.documents.document.
- **Risiko duplikasi:** Rendah: kontrak dan sertifikasi tidak disalin.
- **Migrasi:** Tabel baru; jenis bawaan bisa diubah.

### Serah terima dan clearance aset

- **Bukti belum ada:** maintenance.equipment hanya menyimpan pemegang dan tanggal terakhir.
- **Mengapa tidak memakai yang ada:** Satu kolom pemegang tidak bisa memuat riwayat, kondisi, dan bukti.
- **Hubungan ke master:** equipment_id → maintenance.equipment, employee_id → hr.employee.
- **Risiko duplikasi:** Rendah: pemegang aktif tetap di equipment.
- **Migrasi:** Pemegang saat ini dibuatkan satu baris awal.

### Impor absensi mesin sidik jari

- **Bukti belum ada:** hr_attendance hanya menerima kios, tombol, dan input manual.
- **Mengapa tidak memakai yang ada:** Impor umum tidak memasangkan ketukan masuk/keluar, tidak idempoten, dan tidak mengenal nomor mesin.
- **Hubungan ke master:** hasilnya hr.attendance; nomor mesin di hr.employee.
- **Risiko duplikasi:** Rendah: tidak ada tabel absensi kedua.
- **Migrasi:** Tabel riwayat impor baru.

### Koreksi absensi dengan persetujuan

- **Bukti belum ada:** Tidak ada pengajuan koreksi di hr_attendance maupun clickerp_payroll_policy.
- **Mengapa tidak memakai yang ada:** Karyawan tidak boleh mengubah absensinya langsung, dan Persetujuan umum tidak bisa menulis hasilnya ke absensi.
- **Hubungan ke master:** employee_id → hr.employee, attendance_id → hr.attendance.
- **Risiko duplikasi:** Rendah.
- **Migrasi:** Tabel baru.

### Komisi penjualan

- **Bukti belum ada:** Peta menu dan kode tidak memuat perhitungan komisi.
- **Mengapa tidak memakai yang ada:** Laporan Penjualan hanya membaca, dan target tidak menyimpan hak per faktur.
- **Hubungan ke master:** source_invoice_id → account.move, employee_id → hr.employee.
- **Risiko duplikasi:** Rendah: unik per (faktur, karyawan, jenis).
- **Migrasi:** Tabel baru; mulai dari tanggal berlaku skema.

### Pulse anonim

- **Bukti belum ada:** survey_user_input menyimpan partner_id dan email.
- **Mengapa tidak memakai yang ada:** Anonimitas tidak bisa dijamin bila jawabannya punya penunjuk orang.
- **Hubungan ke master:** Hanya department_id; sengaja tanpa employee_id dan user_id.
- **Risiko duplikasi:** Rendah.
- **Migrasi:** Tabel baru.

## Susunan modul

| Modul | Isi | Gelombang |
|---|---|---|
| `clickerp_hcm` | Siklus hidup, data pribadi bersandi, dokumen, serah terima aset, onboarding, offboarding, Kepegawaian Saya | 1 |
| `clickerp_hcm_time` | Impor dan koreksi absensi, area absen, libur nasional, pemisahan pengaju cuti, pengganti saat cuti | 1 |
| `clickerp_hcm_payroll` | Verifikasi aturan, tahap pay run, kejanggalan, kasbon | 2 |
| `clickerp_hcm_commission` | Komisi penjualan | 2 |
| `clickerp_hcm_growth` | Penilaian hybrid, beban kerja, keahlian, pelatihan, tambahan orang | 3 |
| `clickerp_hcm_recruit` | Lembar wawancara, penawaran, penerimaan, bantuan AI | 3 |
| `clickerp_hcm_insight` | Survei tanpa nama, simulasi, lima hal mingguan | 3 |

Penghubung ke penjualan, WhatsApp, proyek, dan Insights tetap di `clickerp_roles`, sesuai [konvensi integrasi](../KONVENSI_INTEGRASI.md).

## Diagram

### Susunan HCM saat ini

```mermaid
flowchart LR
    E[hr.employee] --> V[hr.version<br/>kontrak dan organisasi]
    E --> A[hr.attendance]
    E --> L[hr.leave]
    E --> Q[maintenance.equipment]
    E --> S[hr.employee.skill]
    P[hr.applicant] --> E
    A --> K[hr.payroll.policy]
    L --> K
    O[hr.overtime.request] --> K
    V --> G[hr.payslip]
    K --> G
    G --> J[account.move]
    E --> N[hr.appraisal]
    E --> W[clickerp_performance]
```

### Pemilik data karyawan

```mermaid
flowchart TB
    SDM((SDM)) --> E[Karyawan, kontrak, organisasi]
    SDM --> D[Data pribadi bersandi]
    SDM --> C[Dokumen dan masa berlaku]
    K((Karyawan)) --> U[Pengajuan: cuti, lembur, koreksi absen, rekening]
    U --> AT((Atasan)) --> AB[Absensi dan cuti]
    U --> SDM
    KEU((Keuangan)) --> J[Jurnal dan pembayaran gaji]
    UM((Umum)) --> AS[Perlengkapan kerja]
```

### Ketergantungan integrasi

```mermaid
flowchart LR
    HCM[clickerp_hcm] --> HR[hr, hr_skills, hr_maintenance]
    HCM --> DOC[clickerp_documents]
    HCM --> GD[clickerp_guide]
    TIME[clickerp_hcm_time] --> HCM
    TIME --> ATT[hr_attendance, hr_holidays]
    TIME --> APR[clickerp_approvals]
    TIME --> PLN[clickerp_planning]
    ROLES[clickerp_roles] --> HCM
    ROLES --> TIME
    ROLES --> INS[clickerp_insights]
    ROLES --> SAL[Penjualan, WhatsApp, proyek]
```

### Siklus hidup karyawan

```mermaid
stateDiagram-v2
    [*] --> candidate
    candidate --> onboarding: direkrut
    onboarding --> probation: mulai bekerja
    onboarding --> active: tanpa masa percobaan
    probation --> active: lulus
    probation --> terminated: tidak lulus
    active --> notice: mengajukan keluar
    notice --> active: dibatalkan
    notice --> resigned: hari terakhir
    active --> terminated: diberhentikan
    resigned --> archived
    terminated --> archived
```

### Alur data gaji

```mermaid
flowchart LR
    AT[Absensi] --> R[Pembaca absensi]
    CT[Cuti dan libur] --> R
    LB[Lembur disetujui] --> R
    KP[Kebijakan Penggajian] --> R
    R --> SL[Slip gaji]
    PM[Parameter pemerintah] --> SL
    KM[Komisi dan kasbon] --> AD[Penyesuaian slip] --> SL
    SL --> CK[Pemeriksaan kejanggalan] --> PR[Pay run disetujui] --> JR[Jurnal] --> TF[File transfer]
```

### Persetujuan dan pengganti

```mermaid
sequenceDiagram
    participant P as Pengaju
    participant M as Mesin Persetujuan
    participant A as Penyetuju
    participant G as Pengganti
    A->>M: Cuti disetujui, pengganti berlaku pada tanggal cuti
    P->>M: Kirim permintaan
    M->>M: Penyetuju sedang cuti? Pengganti bukan pengaju?
    M->>G: Tugas meninjau, "mewakili A"
    G->>M: Setujui atau tolak
    M-->>P: Hasil
    Note over M: Nama A dan G sama-sama tercatat.<br/>Keputusan lama tidak berubah.
```

## Rencana migrasi

1. **Cadangkan database dulu.** Enkripsi mengubah isi kolom identitas; tanpa kuncinya data itu tidak bisa dibaca lagi.
2. **Pasang kunci** `HCM_ENCRYPTION_KEY` di `.env`, dan simpan salinannya di luar server.
3. **Pasang modul.** Kolom baru kosong atau diturunkan dari data yang ada. Kontrak, absensi, cuti, dan slip gaji tidak berubah.
4. **Enkripsi dijalankan sebagai langkah terpisah,** bisa diulang, dan melaporkan jumlah baris yang berhasil. Tanpa kunci, langkah ini ditolak.
5. **Pemegang peralatan saat ini** dibuatkan satu catatan serah terima awal.
6. **Status siklus hidup** diturunkan dari kontrak dan catatan keluar. Karyawan yang datanya tidak cukup masuk daftar periksa, bukan ditebak.
7. **Peran lama tetap berlaku.** Hak baru hanya ditambahkan, dan hak melihat data pribadi diberikan sesuai keputusan perusahaan.

Membatalkan pemasangan: kembalikan cadangan. Mencopot modul tanpa mendekripsi dulu akan menyisakan kolom bersandi, jadi pencopotan ditolak selama masih ada data bersandi.

## Asumsi yang dipakai

- Nomor rekening tetap terbaca di master bank karena file transfer dan jurnal memerlukannya; yang bersandi adalah usulan perubahannya.
- Tanggal libur nasional diisi dari keputusan pemerintah tiap tahun, tidak ditanam di kode.
- Fitur lokasi mati sampai perusahaan menyalakannya dan karyawan menyetujuinya.
- Angka ambang (H-60/30/7, 30/60/90 hari, persentase tim cuti) adalah nilai awal dan bisa diubah di pengaturan.
