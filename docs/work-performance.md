# Kinerja Kerja (Work Performance Intelligence)

Modul `clickerp_performance` mengukur SLA, kinerja, beban kerja, persetujuan, dan hambatan proses dari dokumen yang memang sudah dikerjakan di ClickERP. Tidak ada timesheet dan tidak ada isian baru di form operasional. Semua angka dihitung tanpa AI.

## 1. Peta fondasi

| Kebutuhan | Keadaan di repo | Keputusan |
|---|---|---|
| Kalender, shift, libur | `resource.calendar`, `resource.calendar.attendance`, `resource.calendar.leaves` | **Dipakai ulang**, ditambah versi yang tidak berubah dan zona waktu |
| Cuti dan sakit | `hr.leave` → `resource.calendar.leaves` | **Dipakai ulang** |
| Karyawan, atasan, departemen, jabatan | `hr` | **Dipakai ulang** |
| Antrean peristiwa | `clickerp.domain.event` (`clickerp_pi_core`) | **Dipakai ulang**, pencarian penangan diberi cache |
| Persetujuan | `clickerp_approvals` | **Diperluas**: mode berurutan (opsional) dan delegasi |
| Penilaian, sasaran | `clickerp_appraisals` | **Diperluas**: tautan ke hasil kinerja, rencana perbaikan, tanggapan karyawan |
| SLA tiket Helpdesk | `clickerp.helpdesk.sla` | Tetap berjalan sendiri. Tiket ikut diukur di sini; aturan Helpdesk tidak diubah |
| Penghubung OmniCRM | `clickerp.wa.client`, `lib/guard.py`, `clickerp.wa.user.mapping` | **Dipakai ulang** untuk membaca metrik agen |
| Saran di Ringkasan | `clickerp_insights` | **Dipakai ulang** (`@rule`) |
| Kebijakan SLA, buku catatan, KPI, periode, kapasitas | Tidak ada | **Baru** |
| Metrik agen OmniCRM | Endpoint `GET /api/v1/metrics/agent-performance` **belum ada** di OmniCRM | **Tertunda**: penghubung siap, statusnya tampil "belum tersedia" |

Penghubung ke modul lain tinggal di `clickerp_roles/models/work_hooks.py`, mengikuti `KONVENSI_INTEGRASI.md`.

## 2. Arsitektur

```
Dokumen (inquiry, penawaran, pembelian, …)
   │ create/write → keadaan kerja berubah (clickerp.work.source.mixin)
   ▼
clickerp.domain.event  kode work.source.changed, kunci unik, transaksi yang sama
   ▼
clickerp.sla.instance  siklus hidup + clickerp.sla.interval + clickerp.sla.event (hanya bertambah)
   ▼
clickerp.work.hours (jam kerja)   clickerp.work.capacity.service (kapasitas)
   ▼
clickerp.work.scorecard → clickerp.kpi.snapshot → layar, API, penilaian
```

Aritmetika murni ada di `lib/` (tanpa ORM) supaya mudah diuji: `intervals.py`, `calendar_spec.py`, `stats.py`, `scoring.py`.

## 3. ERD ringkas

```
work.process 1─n sla.policy 1─n sla.policy.version 1─n sla.instance 1─n sla.interval
                                                          │          1─n sla.event
work.process 1─n work.complexity ────────────────────────┘
sla.instance n─1 sla.instance (induk persetujuan)
resource.calendar 1─n work.calendar.version    work.calendar.assignment n─1 resource.calendar
kpi.profile 1─n kpi.profile.version 1─n kpi.quality.line
kpi.profile 1─n kpi.assignment (karyawan | jabatan | departemen)
kpi.period 1─n kpi.snapshot (karyawan | departemen | perusahaan; revisi)
work.adjustment n─1 sla.instance | kpi.snapshot
hr.appraisal n─1 kpi.snapshot   hr.appraisal 1─n performance.acknowledgement
hr.employee 1─n coaching.note, work.capacity, workload.snapshot, omni.agent.metric
```

Pemetaan nama tabel dari spesifikasi: `work_calendars` = `resource_calendar` + `clickerp_work_calendar_version`; `work_calendar_holidays` dan `work_user_absences` = `resource_calendar_leaves` (tanpa/dengan karyawan) dan `hr_leave`; `work_capacity_profiles` dan `work_team_capacity` = `clickerp_work_capacity` (karyawan atau departemen); `work_sla_adjustments` dan `employee_kpi_adjustments` = `clickerp_work_adjustment`; `kpi_policy_versions` = `clickerp_kpi_profile_version`; `performance_reviews` = `hr_appraisal`; `performance_improvement_plans` = `hr_appraisal_goal` bertanda rencana perbaikan.

## 4. Siklus SLA

```
         start             tunggu (luar│persetujuan│serah terima│sistem)
  ─────────────▶ berjalan ◀──────────────────────────────▶ menunggu
                   │  ▲                                        │
          complete │  │ reopen (≤ jendela: siklus yang sama)   │ cancel
                   ▼  │                                        ▼
                 selesai ── reopen di luar jendela ─▶ siklus baru / ditolak     batal
```

- **Pemegang** dicatat sebagai interval `hold` per orang. **Waktu tunggu** dicatat terpisah menurut jenisnya dan boleh tumpang tindih.
- `pemilik` (penanggung jawab), `pelaksana yang dikreditkan`, `penyetuju`, kontributor, dan pembantu disimpan terpisah.
- Selesai hanya dari peristiwa dokumen. Aktivitas yang ditutup menyelesaikan pekerjaan hanya untuk proses `activity`.

## 5. Peristiwa

Setiap perubahan keadaan kerja menghasilkan satu `clickerp.domain.event` dalam transaksi dokumennya. Kuncinya unik, jadi kiriman ulang tidak menggandakan apa pun. Penanganannya langsung berjalan di dalam savepoint: kegagalan penghitungan tidak menggagalkan dokumen, dan dicoba lagi oleh penjadwal secara berurutan per dokumen. Transaksi yang dibatalkan ikut membatalkan peristiwanya. ID korelasi menghubungkan rantai dokumen, misalnya penawaran ke inquiry asalnya.

Buku `clickerp.sla.event` ditolak perubahan dan penghapusannya oleh pemicu PostgreSQL, bukan hanya oleh aplikasi.

## 6. Rumus

Semua durasi berupa detik jam kerja.

| Angka | Rumus |
|---|---|
| Jam kerja B | Irisan jadwal kalender dengan rentang waktu pemegang, dikurangi libur |
| Menunggu W | Gabungan semua waktu tunggu di dalam B (tumpang tindih dihitung sekali) |
| Waktu aktif | B − W − koreksi resmi |
| Rasio menunggu | W ÷ B; luar dan persetujuan juga dipisah |
| Kecepatan | Σ porsi pekerjaan yang waktu aktifnya ≤ target ÷ Σ porsi pekerjaan yang dinilai × 100. Pekerjaan terbuka yang sudah melewati target ikut dinilai |
| Porsi | Waktu aktif orang itu ÷ waktu aktif seluruh pemegang |
| Produktivitas | Σ (usaha standar × kerumitan × porsi) ÷ (kapasitas × target pemakaian) × 100, dibatasi 100. Angka mentahnya tetap disimpan |
| Kualitas | Rata-rata berbobot indikator: dibuka lagi, dikerjakan ulang, ditolak (makin kecil makin baik), penyelesaian tervalidasi (makin besar makin baik). Indikator yang tidak punya data dilewati dan dicatat |
| Nilai gabungan | Kecepatan × Wₛ + Produktivitas × Wₜ + Kualitas × W_q, bobot total 100 |
| Median dan P90 | R-7, sama dengan `PERCENTILE_CONT` |
| Indeks beban (WPI) | Beban aktif berbobot ÷ kapasitas tersedia pada cakrawala (bawaan 7 hari) |

Aturan data kosong: komponen tanpa data berstatus **tidak tersedia**, bukan nol. Nilai gabungan ikut ditahan, kecuali profil secara eksplisit memilih "bagi ulang bobot", dan pilihan itu tercatat di hasilnya. Kapasitas nol memberi status `no_capacity`.

**Klasifikasi** memakai urutan dan ambang dari versi profil. Bawaan: sampel kurang → beban berlebih (WPI > 1,25) → proses menunggu (rasio > 50%) → perlu pendampingan (kecepatan di bawah target) → sehat. Tanda lain yang juga terpenuhi disimpan sebagai sinyal sekunder.

## 7. Atribusi yang adil

- Menunggu pelanggan, pemasok, atau persetujuan tidak dihitung sebagai waktu aktif siapa pun.
- Setiap penyetuju punya jam sendiri. Dokumen induk menunggu gabungan waktunya.
- Pengalihan tugas membagi kredit menurut waktu aktif masing-masing. Delegasi memindahkan kredit, bukan kepemilikan.
- Terlambatnya proses (B > target) dibedakan dari terlambatnya orang (aktif > target).
- Target dan kebijakan berlaku dari tanggal mulainya. Versi yang aktif tidak bisa diubah.
- Skor bukan satu-satunya dasar sanksi, pemotongan gaji, atau pemutusan kerja. Tidak ada peringkat antar-orang.

## 8. Kalender yang dipakai

Jam SLA, dari yang paling khusus: kalender pada kebijakan → penetapan untuk karyawan → departemen (naik ke induknya) → perusahaan → jadwal kerja perusahaan. Kalender ditetapkan saat pekerjaan dimulai. Mengubah jadwal atau libur membuat versi baru yang berlaku mulai saat itu, sehingga hasil lama tidak berubah.

Jam kapasitas terpisah: jadwal karyawan sendiri dikurangi cuti, sakit, dan tugas luar. Ketidakhadiran mengurangi kapasitas, tetapi tidak menghentikan SLA.

## 9. Izin

| Izin | Grup | Isi |
|---|---|---|
| `kpi.view_self` | semua pengguna internal | Data sendiri |
| `kpi.view_team` | `group_kpi_team` (otomatis untuk atasan) | Bawahan langsung dan tidak langsung, serta departemen yang dipimpin |
| `kpi.view_org` | `group_kpi_org` | Seluruh perusahaan yang boleh dibuka |
| `kpi.manage_policies` | `group_kpi_policies` | Kebijakan SLA, profil KPI, tutup periode |
| `kpi.manage_targets` | `group_kpi_targets` | Menyusun profil KPI dan menyetujui target. Profilnya baru berlaku setelah disetujui pemegang `manage_policies` |
| `kpi.manage_capacity` | `group_kpi_capacity` | Kapasitas dan bobot kerumitan |
| `kpi.manage_adjustments` | `group_kpi_adjustments` | Memutuskan koreksi (bukan koreksi sendiri) |
| `kpi.manage_reviews` | `group_kpi_reviews` | Penilaian dan catatan pendampingan |
| `kpi.manage_calendars` | `group_kpi_calendars` | Kalender kerja, libur, ketidakhadiran |

| Peran | Izin |
|---|---|
| Direktur atau Pemilik (baru) | org, policies (termasuk target), adjustments |
| Staf SDM | capacity, calendars |
| Manajer SDM | org, targets, capacity, adjustments, reviews, calendars |
| Atasan (otomatis) | team; mengatur kapasitas timnya, mengusulkan target dan koreksi timnya |
| Administrator ClickERP | semuanya |

## 10. API

Semua alamat memerlukan kunci API pengguna di header `Authorization: Bearer …`; sesi peramban ditolak. Permintaan berjalan dengan hak pengguna, dan dibatasi 120 permintaan per menit per pengguna (`clickerp_kpi_api_usage`). Isi dan jawaban JSON.

| Metode dan alamat | Guna |
|---|---|
| `GET /api/kpi/self` | Skor sendiri. Parameter pengguna lain diabaikan |
| `GET /api/kpi/team` | Skor tim |
| `GET /api/kpi/org/radar` | Peta hambatan perusahaan |
| `GET /api/kpi/sla/<id>` | Bukti satu pekerjaan |
| `POST /api/kpi/recompute` | Hitung ulang periode terbuka |
| `POST /api/kpi/periods/<id>/lock` | Kunci periode; wajib `confirm: true` |
| `POST /api/kpi/adjustments` | Ajukan koreksi |
| `POST /api/kpi/adjustments/<id>/approve` atau `/reject` | Putuskan koreksi |
| `GET/POST /api/kpi/<sumber>`, `GET/PATCH/DELETE /api/kpi/<sumber>/<id>` | `calendars`, `holidays`, `absences`, `policies`, `policy-versions`, `profiles`, `profile-versions`, `targets`, `capacity`, `complexity`, `reviews`, `coaching-notes` |
| `GET /api/kpi/analytics/<halaman>` | Isi layar yang sama dengan yang dilihat pengguna |

## 11. Navigasi

Kinerja Saya · Tim (anggota, peta hambatan, beban kerja) · Organisasi (ringkasan, departemen, analisis proses, tren) · Pekerjaan (penjelajah SLA, persetujuan, klarifikasi, riwayat) · Penilaian (penilaian, pendampingan, rencana perbaikan, tanggapan) · Konfigurasi.

## 12. Yang diukur

| Proses | Mulai | Menunggu | Selesai |
|---|---|---|---|
| Inquiry | Dibuat | Sourcing atau pelanggan | Menang, kalah, atau batal |
| Penawaran | Dibuat (keranjang situs web tidak dihitung) | Persetujuan diskon | Terkirim |
| Pencarian sumber, penawaran pemasok | Dibuat | – | Terjawab atau diputuskan |
| Pembelian | Dibuat | Pemasok (setelah dikirim) atau persetujuan | Dikonfirmasi |
| Tagihan | Dibuat; pemiliknya pembuat dokumen, yang terjadwal otomatis tidak dihitung | Persetujuan | Terposting |
| Tiket | Dibuat | Tahap yang dikecualikan dari SLA Helpdesk | Ditutup |
| Permintaan kreatif, konten, publikasi | Dibuat | Review atau persetujuan | Disetujui atau terbit |
| Cuti | Diajukan. Jenis cutinya tidak dicatat | – | Diputuskan |
| Persetujuan | Saat giliran tiap penyetuju tiba | – | Diputuskan atau didelegasikan |
| Tugas proyek (mati sejak awal; nyalakan di Proses yang Diukur) | Dibuat dengan pelaksana. Tugas pribadi, tugas induk yang dipecah, dan tugas otomatis dari dokumen terukur dilewati | Tugas pendahulu | Ditandai selesai |
| Aktivitas | Dijadwalkan. Dilewati bila dokumennya sudah diukur | – | Ditandai selesai |
| Balasan WhatsApp | Pesan keluar | Pelanggan | Dibalas |

Dokumen yang tidak bergerak sejak sebelum modul dipasang tidak diukur, supaya tidak ada skor dari tebakan.

## 13. Penyimpanan data

Buku catatan SLA dan hasil terkunci disimpan permanen. Peristiwa `work.*` yang sudah selesai dibersihkan setelah 90 hari, rekaman beban harian setelah 400 hari. Isi percakapan pelanggan tidak pernah disimpan.
