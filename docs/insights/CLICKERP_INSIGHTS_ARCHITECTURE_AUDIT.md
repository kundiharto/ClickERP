# Audit Arsitektur ClickERP Insights

[← Semua dokumen](../README.md)

Diperiksa 24 Desember 2026 pada `master` 1c795e4, sebelum satu baris kode pun diubah. Dokumen ini mencatat keadaan awal dan rancangan yang dipilih. Hasil akhirnya ada di [ClickERP Insights](README.md).

## 1. Arsitektur yang sudah ada

`clickerp_insights` (20.0.0.1.0) bergantung pada `web` dan `clickerp_ai`, dan **dipakai oleh** 12 modul lain yang mendaftarkan aturan.

| Bagian | Isi |
|---|---|
| Model | `clickerp.insight`: satu baris per aturan per pengguna (judul, isi, tingkat, model, domain, jumlah, nilai, prompt AI, status terbuka atau ditunda) |
| Aturan | Fungsi Python berdekorator `@rule(kode, [model])`; berjalan dengan hak pengguna tanpa `sudo` |
| Layanan | `_refresh_for(user)`, `get_feed(force)`, `dismiss()` |
| Penjadwal | `ir_cron_insights_refresh` tiap jam, paling banyak 300 pengguna; disegarkan juga saat dibuka bila lebih dari 10 menit |
| Layar | Ikon lampu di bilah atas: Tinjau, Tanya AI, Tunda, Segarkan |
| Izin | Pengguna membaca miliknya sendiri; tidak ada hak tulis |
| Pemakai `get_feed` | Dashboard Utama (widget perhatian) dan Sambungan Aplikasi AI (`tool_today`, dengan daftar izin sendiri) |

## 2. Kemampuan yang sudah ada

56 aturan di 13 modul:

| Modul | Jumlah | Contoh |
|---|---:|---|
| `clickerp_insights` | 6 | persetujuan pembelian, faktur lewat tempo, tagihan, stok lambat, penawaran dan peluang diam |
| `clickerp_roles` | 12 | SLA helpdesk, persetujuan menunggu saya, tanda tangan, PPN, mutasi bank |
| `clickerp_ai_native` | 9 | anomali, risiko arus kas, risiko habis stok, kebiasaan bayar |
| `clickerp_pi_content` | 5 | konten usang, tautan rusak |
| `clickerp_pi_sourcing`, `clickerp_pi_creative` | 4, 4 | penawaran pemasok hampir habis, permintaan kreatif terhambat |
| `clickerp_pi_core` | 3 | masa berlaku hampir habis, peristiwa gagal permanen |
| `clickerp_pi_inquiry`, `clickerp_pi_dossier`, `clickerp_performance` | 2, 2, 2 | inquiry belum diproses, spesifikasi, SLA terlewati |
| `clickerp_mrp_panel` | 5 | produksi terlambat, bahan kurang |
| `clickerp_pi_analytics`, `clickerp_currency_rate` | 1, 1 | permintaan berulang, kurs bermasalah |

### Fondasi lain yang wajib dipakai ulang

| Yang disebut di spesifikasi | Yang nyata di repo |
|---|---|
| `auto_events` | **Tidak ada.** Padanannya `clickerp.domain.event`: outbox transaksional dengan kunci idempotensi, percobaan ulang, dan status gagal permanen, ditambah `@on_event` |
| `notification_events` | **Tidak ada.** Padanannya `mail.activity`, pengingat SLA, `marketing.campaign._trigger_event`, dan otomasi Studio |
| Activities | `mail.activity` |
| Workflow | Status tiap dokumen, `clickerp.work.source.mixin` (perubahan status 14 jenis pekerjaan), dan `METHOD_WHITELIST` |
| Approval | `clickerp.approval.request` (berurutan, delegasi), `clickerp.approval.gate`, `clickerp.approval.mixin` |
| AI router dan structured output | `clickerp.ai.service` (`ask_text`, `ask_json`, kuota, log, penyamaran) |
| Action registry | **Sebagian.** `METHOD_WHITELIST` dan `execute_step` khusus usulan AI; belum ada registri tindakan untuk rekomendasi |
| Integration gateway | `clickerp.wa.*` untuk OmniCRM dan WhatsApp; `clickerp_mcp` untuk aplikasi AI luar |
| `MASTER_ROADMAP.md` | **Tidak ada.** Padanannya `docs/DAFTAR_TUGAS.md` dan `docs/KESENJANGAN.md`. Berkasnya dibuat pada pekerjaan ini karena diminta |

## 3. Kesenjangan

1. Satu baris mewakili satu **ringkasan** ("5 faktur terlambat"), bukan satu masalah pada satu dokumen. Akar penyebab, penanggung jawab, dan langkah berikutnya tidak bisa dijelaskan.
2. Rekomendasi **dihapus** begitu kondisinya hilang. Tidak ada riwayat, bukti, atau ukuran apakah sarannya berguna.
3. Aturan hanya bisa diubah programmer. Tidak ada versi, kasus uji, masa berlaku, atau jeda.
4. Semua penerima mendapat kalimat yang sama; tidak ada perbedaan tindakan untuk sales, pembelian, dan atasan.
5. Hanya bisa membuka daftar. Tidak ada tindakan yang diperiksa izinnya, disetujui, dan dicatat.
6. Tidak bereaksi pada peristiwa; paling cepat saat pengguna membukanya.
7. Hubungan lintas modul hanya ada di kepala penulis aturan.
8. Tidak ada definisi proses, sehingga langkah terlewat dan transisi tidak sah tidak terdeteksi.

## 4. Alur data

```mermaid
flowchart LR
  D[Dokumen bisnis] -->|hak pengguna| R["@rule (56 aturan)"]
  R --> I[clickerp.insight]
  I --> F[get_feed]
  F --> L[Lampu di bilah atas]
  F --> W[Dashboard Utama]
  F --> M[Aplikasi AI lewat MCP]
```

## 5. Alur peristiwa

```mermaid
flowchart LR
  S[Status dokumen berubah] -->|transaksi yang sama| O[(clickerp.domain.event)]
  P[Product Intelligence] --> O
  O -->|langsung| K[Kinerja Kerja: jam SLA]
  O -->|cron 5 menit| H[Penangan @on_event]
  O -. belum tersambung .-> X[Insights]
```

Peristiwa `work.*` diproses **di dalam transaksi dokumennya**. Penangan yang berat akan memperlambat pengguna, jadi Insights hanya boleh menitipkan pekerjaan di antrean, bukan menghitung di tempat.

## 6. Peta ketergantungan modul

```mermaid
flowchart TD
  AI[clickerp_ai] --> INS[clickerp_insights]
  INS --> PIC[clickerp_pi_core]
  INS --> NAT[clickerp_ai_native]
  INS --> DSH[clickerp_dashboard]
  INS --> MCP[clickerp_mcp]
  PIC --> PIX["clickerp_pi_*"]
  PIC --> PERF[clickerp_performance]
  APR[clickerp_approvals] --> PERF
  PIX --> ROL[clickerp_roles]
  PERF --> ROL
  NAT --> ROL
  WA[clickerp_wa_hub] --> ROL
```

**Akibatnya:** outbox berada di `clickerp_pi_core`, yang bergantung pada Insights. Insights tidak bisa mengimpor outbox, persetujuan, SLA, atau WhatsApp tanpa lingkaran. Sesuai [Konvensi Integrasi](../KONVENSI_INTEGRASI.md), semua penghubungnya ditempatkan di `clickerp_roles`.

## 7. Pemetaan izin

| Hal | Sekarang | Yang dipilih |
|---|---|---|
| Melihat rekomendasi | Milik sendiri | Milik sendiri; tim, departemen, dan organisasi lewat layanan yang memeriksa ulang setiap dokumen |
| Struktur tim | `res.users.work_team_user_ids` (atasan dan kepala departemen) | Dipakai apa adanya |
| Cakupan organisasi | `clickerp_performance.group_kpi_org` untuk kinerja | Grup Insights sendiri; atasan tidak otomatis melihat seluruh perusahaan |
| Modal dan margin | `can_see_cost` | Fakta bermodal hanya untuk pemegang hak biaya |
| Mengelola aturan | Tidak ada | Administrator Insights, atau pemilik proses pada bidangnya saja |
| Menjalankan tindakan | Tidak ada | Hak pengguna sendiri, diperiksa ulang tepat sebelum dijalankan |

## 8. Kemungkinan duplikasi

| Risiko | Pencegahan |
|---|---|
| Pengingat SLA sudah membuat aktivitas | Insights tidak pernah membuat aktivitas sendiri; hanya bila pengguna menekannya |
| Persetujuan sudah membuat aktivitas untuk penyetuju, dan ada aturan "menunggu saya" | Aturan baru hanya untuk pemohon dan atasannya |
| Ringkasan lama dan rekomendasi per dokumen membahas hal sama | Aturan bawaan baru hanya mencakup kondisi yang belum ada |
| Status proses kedua | Registri proses membaca status asli dokumen; tidak menyimpan status sendiri |
| Otomasi Studio | Tetap untuk tindakan terjadwal milik pengguna; tidak dipakai sebagai mesin aturan |
| Perhitungan anomali | Memakai hasil `clickerp.anomaly` |

## 9. Arsitektur yang dianjurkan

```mermaid
flowchart TD
  subgraph roles[clickerp_roles: penghubung]
    SUB[Dokumen dan fakta]
    PRO[Definisi 11 proses]
    REL[Peta hubungan dokumen]
    BRG[Jembatan peristiwa]
    GTW[Gerbang persetujuan]
  end
  subgraph ins[clickerp_insights: mesin umum]
    REG[Registri fakta, proses, tindakan]
    RUL[Aturan berversi dan kasus uji]
    ENG[Mesin evaluasi]
    CTX[Penjawab konteks]
    REC[Rekomendasi, bukti, riwayat]
    ACT[Mesin tindakan dan audit]
  end
  SUB --> REG
  PRO --> REG
  REL --> CTX
  BRG --> ENG
  REG --> ENG
  RUL --> ENG --> REC --> ACT --> GTW
  CTX --> REC
  REC --> UI[Lampu, Kotak Masuk, Rule Studio]
```

Keputusan penting:

- **Dikembangkan di tempat.** Model `clickerp.insight`, `@rule`, `get_feed`, dan `dismiss` tetap ada dengan bentuk yang sama.
- **Tanpa graph database.** Relasi dokumen sudah tersimpan sebagai kunci asing; peta hubungan deklaratif sedalam dua tingkat sudah cukup.
- **Kondisi aturan berupa data**, bukan ekspresi. Hanya fakta dan operator terdaftar yang diterima; tidak ada SQL, kode, atau `eval`.
- **Dihitung sekali, dikirim per orang.** Mesin menilai dokumen sebagai sistem, lalu hanya mengirim kepada orang yang boleh membaca dokumen **dan** semua fakta yang dipakai.
- **AI hanya menjelaskan.** Keputusan, prioritas, dan tindakan bersifat deterministik.

## 10. Strategi migrasi

1. Kolom baru ditambahkan; tidak ada kolom lama yang dibuang.
2. Status lama dipetakan: `open` menjadi `new`, `dismissed` menjadi `snoozed` (tombolnya memang berarti "tunda").
3. Kunci unik `(user_id, code)` diganti indeks unik yang hanya berlaku bagi baris aktif, supaya riwayat bisa disimpan.
4. 56 aturan lama didaftarkan sebagai aturan "bawaan kode": bisa dijeda dari layar, tidak bisa diubah logikanya.
5. Aturan bawaan baru dibuat sekali; perubahan pengguna tidak ditimpa saat pembaruan.

## 11. Risiko dan kompatibilitas mundur

| Risiko | Penanganan |
|---|---|
| `_refresh_for` dipakai serentak oleh lampu dan dashboard | Mekanisme ulang yang ada dipertahankan dan tetap diuji |
| Ringkasan lama bercampur di cakupan tim | Tidak ditampilkan di luar pemiliknya, karena dihitung dengan hak pemiliknya |
| Kode rekomendasi baru bocor ke aplikasi AI luar | `tool_today` memakai daftar izin; kode baru tertutup secara bawaan |
| Evaluasi berat di transaksi pengguna | Hanya menitipkan peristiwa; perhitungan di penjadwal |
| Aturan salah membanjiri pengguna | Wajib lulus kasus uji, batas per pengguna, jeda, dan tombol jeda aturan |
| Tindakan sensitif berjalan tanpa izin | Tanpa gerbang persetujuan, tindakannya ditolak |
| Riwayat tahap sebelum pemasangan tidak ada | Lama tahap diberi tanda perkiraan |
