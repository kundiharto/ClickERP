# Rujukan Teknis ClickERP Insights

[← ClickERP Insights](README.md) · [Audit arsitektur](CLICKERP_INSIGHTS_ARCHITECTURE_AUDIT.md)

1. [Arsitektur](#1-arsitektur) · 2. [Konteks bisnis](#2-konteks-bisnis) · 3. [Registri proses](#3-registri-proses) · 4. [Mesin aturan](#4-mesin-aturan) · 5. [Siklus hidup](#5-siklus-hidup-rekomendasi) · 6. [Registri tindakan](#6-registri-tindakan) · 7. [Hak akses](#7-hak-akses) · 8. [API](#8-api) · 9. [Integrasi](#9-integrasi) · 10. [Pengujian](#10-pengujian)

## 1. Arsitektur

`clickerp_insights` adalah mesin umum yang tidak mengenal modul bisnis. Semua dokumen, fakta, proses, dan penghubung didaftarkan di `clickerp_roles`.

```mermaid
flowchart LR
  DOC[Dokumen berubah] --> OUT[(clickerp.domain.event)]
  OUT -->|transaksi yang sama| Q[Antrean insight.evaluate]
  Q --> ENG[Mesin evaluasi]
  CRON[Penjadwal 15 menit] --> ENG
  REG[Registri dokumen, fakta, proses] --> ENG
  RUL[Versi aturan aktif] --> ENG
  ENG --> REC[Rekomendasi dan riwayat bukti]
  REC --> UI[Lampu, layar Insights, Dashboard]
  UI --> ACT[Mesin tindakan]
  ACT -->|sensitif| APR[Persetujuan]
  APR --> ACT
  ACT --> DOC
```

| Berkas | Isi |
|---|---|
| `clickerp_insights/lib/registry.py` | Kamus dokumen, fakta, proses, hubungan, peristiwa, tindakan |
| `clickerp_insights/lib/conditions.py` | Pemeriksa dan penilai syarat bertipe |
| `clickerp_insights/models/engine.py` | Evaluasi, penerima, prioritas, penjadwal, hak melihat |
| `clickerp_insights/models/rule.py` | Aturan, penerima, kasus uji, versi, bidang |
| `clickerp_insights/models/insight.py` | Rekomendasi, siklus hidup, ringkasan `@rule` lama |
| `clickerp_insights/models/action.py` | Registri tindakan dan penangannya |
| `clickerp_insights/models/run.py` | Gerbang eksekusi, status, dan riwayat tindakan |
| `clickerp_insights/models/{context,process,workspace}.py` | Penjawab konteks, pembaca proses, API layar |
| `clickerp_roles/models/insight_catalog.py` | 21 jenis dokumen, lingkup, fakta, dan tombol yang diizinkan |
| `clickerp_roles/models/insight_processes.py` | 15 proses, hubungan antardokumen, 20 peristiwa |
| `clickerp_roles/models/insight_tasks.py` | Tugas proyek: subjek, fakta, dan proses |
| `clickerp_roles/models/insight_bridge.py` | Peristiwa, struktur organisasi, SLA, WhatsApp, persetujuan |
| `clickerp_roles/models/insight_message.py` | Jalur WhatsApp dan email, serta hasil kirimnya |
| `clickerp_roles/models/insight_setup.py` | 37 aturan bawaan beserta kasus ujinya, dan pembaruan aturan lama (`REVISED`) |

**Dua jenis rekomendasi berdampingan.** Ringkasan `@rule` (satu baris per aturan per orang, dihitung dengan hak pengguna) tetap seperti semula. Rekomendasi per dokumen dihitung sekali oleh sistem, lalu disaring menurut hak tiap penerima.

## 2. Konteks bisnis

`clickerp.insight.context.resolve(model, id)` membaca relasi yang sudah ada dengan hak pengguna yang bertanya. Tidak ada salinan data dan tidak ada graph database.

| Pertanyaan | Kunci | Sumber |
|---|---|---|
| Apa yang terjadi | `what` | Tahap dan lamanya |
| Mengapa, apa penyebabnya | `why`, `cause` | Rantai dokumen yang ditunggu, prasyarat yang kurang, urutan tidak lazim |
| Proses terdampak | `affected` | Dokumen terkait yang masih berjalan |
| Siapa yang bertanggung jawab | `who` | Pemegang dokumen dan pemegang dokumen yang ditunggu |
| Bila dibiarkan | `consequence` | Peluang terlambat dari SLA, atau batas wajar tahap |
| Langkah berikutnya | `next` | Definisi proses |

Penelusuran paling jauh 2 tingkat dan 30 dokumen. Dokumen yang tidak boleh dibaca hanya dihitung, tanpa nama atau jenis. Rantai penyebab berhenti di dokumen pertama yang tidak boleh dibaca.

**Dasar jawaban** selalu disertakan: `fact`, `inference`, atau `prediction`. Tidak ada skor keyakinan karangan. "Lebih lama dari biasanya" dan prediksi terlambat baru muncul bila ada minimal 20 contoh; kebiasaan bayar minimal 5 faktur.

Menambah bagian konteks:

```python
@context_provider('communication')
def my_rows(env, record):      # env milik pengguna
    return [{'text': '…', 'who': '…', 'at': '2026-12-24 01:00:00', 'kind': 'fact'}]
```

## 3. Registri proses

Status tetap milik dokumennya. Registri hanya mendefinisikan arti setiap status: transisi yang sah, batas hari wajar, langkah berikutnya, bagian yang bertanggung jawab, prasyarat, serta akhir yang berhasil atau gagal.

| Prioritas | Proses |
|---|---|
| 1 Inquiry sampai penawaran | Inquiry sampai Penawaran |
| 2 Pencocokan dan sourcing | Pencarian dan Sourcing Produk |
| 3 Verifikasi pemasok | Verifikasi Pemasok |
| 4 Validasi produk | Validasi Produk |
| 5 Validitas komersial | Harga dan Masa Berlaku |
| 6 Harga dan persetujuan | Persetujuan, Pengecualian Harga |
| 7 Pesanan pembelian | Pembelian |
| 8 Penjualan dan tindak lanjut | Penawaran dan Tindak Lanjut |
| 9 Markom dan penerbitan | Permintaan Materi, Konten dan Penerbitan, Publikasi di Website |
| 10 Faktur dan penagihan | Faktur dan Penagihan |
| 11 SDM | Pengajuan Cuti, Pengeluaran Karyawan |

Perpindahan tahap dicatat di `clickerp.insight.transition` (hanya bertambah). `exact` menandai yang tercatat saat terjadi; yang baru diketahui saat pemeriksaan berkala tidak dinilai sah atau tidaknya.

Setiap proses otomatis punya fakta `stage`, `stage_days`, `stalled`, `missing`, `irregular`, dan `unusual`.

```python
registry.add_process('kode', name='Nama', model='x.model', domain='sales', stage='state', stages={
    'draft': Stage('Draf', ('done', 'cancel'), 3, 'Lengkapi datanya', 'Sales', (lambda r: False if r.partner_id else 'pelanggan',)),
    'done': Stage('Selesai', end=True), 'cancel': Stage('Batal', end=True, fail=True)})
```

## 4. Mesin aturan

Syarat disimpan sebagai data, bukan ekspresi:

```json
{"match": "all", "groups": [{"match": "any", "negate": false, "items": [{"fact": "stage_days", "op": ">=", "value": 3}]}]}
```

- Hanya fakta terdaftar dan operator yang cocok dengan tipenya yang diterima. Tidak ada SQL, `eval`, atau nama field bebas. Teks berisi kode tetap diperlakukan sebagai teks.
- Nilai bisa dibandingkan dengan fakta lain yang tipenya sama (`other`).
- Data yang tidak diketahui **tidak pernah** memenuhi syarat, termasuk di dalam kelompok "Kebalikannya".
- Uang disamakan ke mata uang perusahaan sebelum dibandingkan.

**Lingkup.** Satu jenis dokumen bisa punya keadaan lain yang juga dinilai, misalnya pesanan yang siap ditagih di samping penawaran. `add_scope` mendaftarkannya, dan `add_fact(…, scope='…')` mengikat fakta kepadanya. Aturan dinilai pada lingkup itu hanya bila memakai faktanya; aturan lain pada dokumen yang sama tidak melebar. Mencampur dua lingkup ditolak saat diaktifkan.

**Pengaktifan** menolak aturan tanpa kasus uji yang memenuhi dan yang tidak memenuhi, atau yang ujinya gagal. Hasilnya menjadi versi baru yang tidak bisa diubah, lengkap dengan checksum dan kasus ujinya. Mesin hanya membaca versi aktif, bukan formulir yang sedang diedit.

**Pemicu:** peristiwa, terjadwal, atau keduanya. Penjadwal memeriksa tiap 15 menit aturan mana yang jatuh giliran. Aturan yang gagal tidak menghentikan yang lain dan dicoba lagi pada giliran berikutnya.

**Prioritas** adalah tabel tetap, bukan skor tersembunyi. Poinnya: kritis 2, perlu perhatian 1, info 0; ditambah 2 bila tenggatnya hari ini atau lewat, dan 1 bila dalam 3 hari.

| Poin | Prioritas |
|---|---|
| 4 | Mendesak |
| 3, atau tingkatnya kritis | Tinggi |
| 2, atau tingkatnya perlu perhatian | Sedang |
| Lainnya | Rendah |

## 5. Siklus hidup rekomendasi

```mermaid
stateDiagram-v2
  [*] --> new
  new --> seen: dibuka
  seen --> actioned: tindakan berhasil
  seen --> snoozed: ditunda
  snoozed --> new: masa tunda habis atau memburuk
  actioned --> new: kondisinya belum berubah setelah jeda
  new --> resolved: kondisinya hilang
  seen --> resolved
  actioned --> resolved
  seen --> dismissed: diabaikan
  new --> expired: melewati masa berlaku
```

| Mekanisme | Cara kerjanya |
|---|---|
| Deduplikasi | Indeks unik `(user_id, dedup_key) WHERE active` di database |
| Jeda | Yang sudah selesai tidak muncul lagi selama `cooldown_hours` |
| Redam | Yang diabaikan tidak muncul selama `dismiss_days`, kecuali prioritasnya naik |
| Antaraturan | `suppress_ids`: tidak dikirim bila orang itu sudah menerima aturan lain untuk dokumen yang sama |
| Batas | `max_per_user` per aturan; yang paling berat didahulukan |
| Riwayat | `clickerp.insight.log` hanya bertambah: bukti, status, tindakan. Rekomendasi ditutup, tidak dihapus |

**Ringkasan ganda.** `add_cover('ringkasan', 'aturan', …)` menyembunyikan ringkasan `@rule` dari lampu dan daftar bila setiap dokumennya punya rekomendasi aktif dari salah satu aturan itu untuk pengguna yang sama. Barisnya tidak dihapus.

Tiap baris menyimpan aturan, versi, bukti beserta rekaman sumbernya, dan ID korelasi pekerjaan.

## 6. Registri tindakan

| Kode | Tingkat | Isian | Perlu persetujuan |
|---|---|---|---|
| `open` | 1 Buka | – | Tidak |
| `message` | 2 Siapkan | jalur | Dikirim pengguna di layar kirimnya |
| `activity` | 3 Jalankan | teks, tenggat, untuk siapa | Tidak |
| `assign` | 3 Jalankan | penanggung jawab baru | Tidak |
| `escalate` | 3 Jalankan | alasan | Tidak |
| `request_approval` | 3 Jalankan | – | Memulai gerbang yang sudah ada |
| `workflow` | 3 Jalankan, atau 2 bila tombolnya hanya menyiapkan draf | tombol terdaftar | Bila tombolnya ditandai sensitif |

Setiap tindakan juga mencatat modul pemilik, versi, cara konfirmasi, aturan mengulang, dan kelas otomasinya. **Kelas otomasi baru keterangan:** tingkat 4 selalu ditolak gerbang ini, dan belum ada tindakan yang berjalan sendiri.

Administrator bisa mematikan tindakan, membatasinya untuk satu kelompok, atau mewajibkan persetujuan.

### Gerbang eksekusi

Urutan `execute()`:

1. Rekomendasi harus milik pengguna itu, dan tindakannya terdaftar pada rekomendasi tersebut.
2. Isian dibersihkan menurut skemanya; kunci yang tidak dikenal ditolak.
3. Permintaan yang sama tidak dijalankan dua kali (`idempotency_key`, dijaga indeks unik).
4. Kondisi dinilai ulang, lalu izin dan prasyaratnya diperiksa. Yang tidak terpenuhi dicatat sebagai `blocked` beserta alasannya.
5. Bila sensitif, dibuat permintaan persetujuan. Pemohon tidak bisa menyetujui sendiri.
6. Bila tombolnya punya pertanyaan, dikembalikan `ask`; tidak ada yang berjalan sebelum dipanggil lagi dengan `confirmed`.
7. Berjalan dengan hak pengguna di dalam savepoint. Bila gagal, perubahannya batal tetapi kegagalannya tetap tercatat.

Setelah disetujui, tindakan berjalan dengan hak **pemohon**, dan langkah 4 diulang. Tanpa gerbang persetujuan, tindakan sensitif ditolak.

### Status tindakan

Terpisah dari status rekomendasi. Menekan tombol tidak pernah dihitung berhasil.

```mermaid
stateDiagram-v2
  [*] --> confirm: draf dibuka
  [*] --> waiting: perlu persetujuan
  [*] --> blocked: kondisi atau izin tidak terpenuhi
  confirm --> prepared: dicatat sebagai uji coba
  confirm --> queued: pengguna mengirim
  confirm --> expired: kondisinya sudah berubah
  queued --> running: diterima OmniCRM
  running --> done: dipastikan terkirim
  queued --> failed
  running --> failed
  done --> failed: belakangan dilaporkan gagal
  failed --> queued: dicoba lagi oleh antreannya
  waiting --> done: disetujui dan berjalan
  waiting --> refused
```

- `done` memicu pemeriksaan ulang kondisi rekomendasinya. `failed` tidak menutup apa pun.
- Bila yang sudah `done` ternyata gagal, rekomendasinya dibuka lagi selama masalahnya masih ada.
- Statusnya hanya bisa ditulis sistem. Riwayat tidak bisa dihapus.

### Jalur pesan

`_message_channels(record)` mengembalikan daftar `Channel`. Jalur hanya **membuka** layar kirim milik modulnya; ClickERP tidak membuat jalur kirim atau riwayat percakapan kedua.

| Jalur | Layar | Sumber hasil |
|---|---|---|
| WhatsApp | `clickerp.wa.composer` | `clickerp.wa.dispatch.log`: diterima bukan terkirim; `sent`, `delivered`, dan `read` baru dihitung berhasil |
| Email dokumen | `mail.compose.message` | `mail.notification`, dibaca setelah pengirimannya selesai |
| Pengingat faktur | `clickerp.followup.send` | Sama dengan email |

Layar kirim membawa nomor catatan tindakannya. Nomor itu dicocokkan lagi dengan pemilik dan dokumennya, lalu kondisinya diperiksa sekali lagi saat **Kirim** ditekan.

**Hasil email tidak pernah ditulis dari dalam transaksi pengirimannya.** Galat atau bentrok kunci di sana membuat email yang sudah keluar dikirim ulang. Pengirimannya hanya memanggil penjadwal `ir_cron_insight_results`, lalu `_cron_pull` membaca hasilnya. Panel juga membacanya sendiri saat dibuka. Penjadwal itu berjalan tiap jam sebagai jaring pengaman.

Gangguan di Insights tidak menghentikan antrean WhatsApp maupun email: tiap catatan dibaca dalam savepoint sendiri, dan yang terlewat dibaca lagi berikutnya.

### Menambah tindakan

```python
@action('kode', inputs=[{'name': 'note', 'type': 'char', 'label': 'Catatan', 'required': True}], automation='manual')
class MyAction(Handler):
    @staticmethod
    def check(env, record, values): return False          # atau alasan tidak bisa
    @staticmethod
    def run(env, record, values): return {'text': 'Selesai'}
```

Tombol dokumen didaftarkan dengan `add_workflow(model, method, label, ready=…, ask=…, opens=…, sensitive=…)`. Dua pilihan lain menjaga supaya hasilnya jujur:

| Pilihan | Untuk | Akibatnya |
|---|---|---|
| `makes` | Tombol yang hanya membuka layar, misalnya Catat Pembayaran | Statusnya `confirm`, dan baru `done` setelah ada rekaman yang belum ada saat layarnya dibuka |
| `short` | Tombol yang bisa berjalan tanpa mencapai tujuannya, misalnya Cek Ketersediaan | Statusnya `failed` beserta alasannya; perubahannya tetap tersimpan |

## 7. Hak akses

| Grup | Hak |
|---|---|
| Semua pengguna internal | Membaca rekomendasi, riwayat, dan tindakan miliknya |
| `group_insight_org` | Meminta cakupan organisasi |
| `group_insight_rule` | Membaca aturan; mengubah hanya di bidang yang dipegangnya |
| `group_insight_admin` | Semua aturan, bidang, dan tindakan |

Peran **Manajer SDM** menjadi Pengelola Aturan bidang SDM. **Direktur atau Pemilik** dan **Administrator ClickERP** menjadi Administrator Insights.

- Penerima harus boleh membaca dokumennya, perusahaannya, dan **setiap** fakta yang dipakai aturan. Fakta bermodal memakai `can_see_cost`.
- Layar tim, departemen, dan organisasi memeriksa ulang setiap baris dengan hak penontonnya.
- Rekomendasi yang tidak ada dan yang tidak boleh dilihat menghasilkan pesan galat yang sama.
- Jenis cuti tidak pernah ditampilkan.
- Asisten AI tidak bisa menulis ke satu pun model Insights.

## 8. API

Dipanggil lewat ORM dengan hak pengguna sendiri.

| Metode | Hasil |
|---|---|
| `clickerp.insight.get_feed(force, wait)` | Daftar lampu; bentuk lamanya dipertahankan. Hasil yang lebih tua dari 10 menit tetap dikirim dengan `stale`, dan layar memanggil lagi dengan `wait` di belakang |
| `clickerp.insight.dismiss()` · `snooze(days)` · `ignore(reason)` · `reopen()` · `mark_seen()` | Keputusan penerima |
| `clickerp.insight.workspace.get_page(page, params)` | `inbox`, `priority`, `history`, atau `analytics` |
| `clickerp.insight.workspace.get_detail(id)` | Isi panel satu rekomendasi |
| `clickerp.insight.action.run.execute(id, code, values, key, confirmed)` | Menjalankan tindakan. Hasil: `{ok, state, message, open, run}` |
| `clickerp.insight.context.resolve(model, id)` · `explain(id, use_ai)` | Konteks dan penjelasan |
| `clickerp.insight.rule.get_catalog(subject)` | Fakta dan operator untuk penyusun syarat |

`params`: `scope`, `priority`, `domain`, `state`, `search`, `offset`, `days`. Cakupan yang tidak diizinkan ditolak.

## 9. Integrasi

| Sistem | Hubungannya |
|---|---|
| `clickerp.domain.event` | Sumber peristiwa. `work.*` menitipkan satu antrean di transaksi dokumennya, sehingga pengguna tidak menunggu penilaian. Percobaan ulang dan status gagal permanen memakai mekanisme outbox |
| Kinerja Kerja | Jam SLA, target, peluang terlambat, dan struktur tim |
| Persetujuan | Kategori **Tindakan Insights** untuk tindakan sensitif |
| WhatsApp dan OmniCRM | Status terkirim atau dibalas dari `clickerp.wa.*`. Isi percakapan tidak disalin |
| Aktivitas | Dibuat hanya bila pengguna menekannya |
| Dashboard dan aplikasi AI luar | Tetap lewat `get_feed`; kode baru tidak keluar ke aplikasi luar sebelum dimasukkan ke daftar izinnya |

Peristiwa dibagi tiga: **teknis** (halaman rusak, bukti WhatsApp), **data bisnis** (kebutuhan mendapat produk, masa berlaku habis), dan **proses** (berpindah tahap atau tangan).

**Menghubungkan dokumen baru**, semuanya di `clickerp_roles`: `add_subject`, `add_fact`, `add_process`, `add_relations`, lalu `add_event` bila punya peristiwa sendiri. Setelah itu dokumennya langsung bisa dipilih di Rule Studio. Tes `test_registry_matches_the_models` memastikan setiap field dan tombol yang didaftarkan memang ada.

Ringkasan sederhana tetap boleh memakai `@rule`.

## 10. Pengujian

```bash
--test-tags /clickerp_insights,insight_adapter
```

`clickerp_insights/tests/test_engine.py` menguji mesin tanpa modul bisnis, dengan kontak sebagai dokumen pinjaman. `clickerp_roles/tests/test_insights_adapter.py` menguji alur nyata.

| Yang dijaga | Tes |
|---|---|
| Penilaian aturan dan penolakan kode | `TestConditions`, `TestRules` |
| Konteks lintas modul dan ketergantungan proses | `TestContext`, `TestCatalog` |
| Peristiwa ganda, antrean, rollback | `TestBridge` |
| Deduplikasi, jeda, redam, kedaluwarsa, selesai | `TestLifecycle` |
| Rekomendasi per peran, hak akses, dan ID milik orang lain | `TestAudience`, `TestRoles` |
| Otorisasi tindakan dan gerbang persetujuan | `TestActions`, `TestGateway` |
| Status tindakan, klik ganda, kegagalan, dan pembukaan ulang | `TestExecution` |
| Hasil kirim WhatsApp dan email, tanpa layanan nyata | `test_insights_message.py` |
| Penjadwal mencoba lagi | `test_scheduler_isolates_failure_and_retries`, `test_queue_retries_and_gives_up` |
| Tanpa AI, atau jawaban AI keliru | `test_ai_is_optional_and_checked` |
| Aturan operasional, lingkup, tombol pembuka layar, dan ringkasan ganda | `test_insights_operation.py` |
| Ringkasan lama tetap jalan | `test_insights.py` |
