# 04. Rancangan Arsitektur dan Kontrak Integrasi

Kembali ke [ringkasan](README.md). Isinya jalur pesan dari ClickERP ke OmniCRM, dan sudah dibangun di `clickerp_wa_hub` untuk Tahap 1. Keputusan yang berlaku: [K1–K15](README.md#keputusan-pemilik-k1k15). Arah sebaliknya ada di [integrasi lintas sistem](10-INTEGRASI-LINTAS-SISTEM.md).

## 1. Konsep

> ClickERP tahu **mengapa, kepada siapa, dan tentang dokumen apa** sebuah pesan dikirim. OmniCRM tahu **bagaimana** mengirimnya dan menyimpan **percakapannya**.

| Tanggung jawab | ClickERP | OmniCRM |
|---|---|---|
| Dokumen, templat, variabel, aturan otomatis | Pemilik | – |
| Bukti pesan yang dikirim dari dokumen | Pemilik | Salinan percakapan |
| Nomor, sesi, antrean, jeda | – | Pemilik |
| Isi percakapan dan balasan | Tautan dan penanda | Pemilik |
| Persetujuan penerima | Salinan | Pemilik; aturan paling ketat berlaku |

## 2. Pendekatan yang dipertimbangkan

| Pendekatan | Kelebihan | Kekurangan |
|---|---|---|
| **A. API v1 apa adanya** | Bisa mulai tanpa mengubah OmniCRM | Kasus *Belum pasti* kadang harus diperiksa manusia; asal pesan tidak terlihat agen |
| **B. API v1 ditambah beberapa kemampuan** | Menutup celah A; tetap umum | Ada pekerjaan di OmniCRM |
| **C. Baca-tulis langsung ke database atau antrean OmniCRM** | Cepat dibuat | Rusak saat OmniCRM berubah, melewati aturan keamanan, bertentangan dengan ADR-0045 |

**Yang dipakai: B** (K2). OmniCRM ditambah ACL nomor per pengguna, bukti pengguna, rekonsiliasi, STOP dua tingkat, dan peringatan kontak ganda. C ditolak.

## 3. Arsitektur

```mermaid
flowchart LR
  subgraph ERP[ClickERP]
    D[Dokumen: penawaran, invoice, dll.] --> C[Konteks terdaftar]
    C --> K[Jendela kirim dan aturan otomatis]
    T[Smart Template] --> K
    K --> O[(Antrean keluar)]
    O --> A[Adaptor penyedia]
    W[Penerima webhook] --> M[(Pesan dan riwayat status)]
    R[Penyelarasan berkala] --> M
    M --> D
  end
  subgraph OMNI[OmniCRM]
    API[API publik v1] --> Q[Antrean per nomor]
    Q --> G[Baileys atau Cloud API]
    H[Webhook v1]
    I[Inbox]
  end
  A -->|HTTPS dan kunci API| API
  H -->|HMAC| W
  R -->|cek status| API
  D -.->|buka percakapan| I
  G --> WA((WhatsApp))
```

**Adaptor penyedia** adalah satu-satunya bagian yang mengenal OmniCRM. Antarmukanya: daftar nomor, kirim, cek status, cek persetujuan, kirim massal, verifikasi webhook, dan kemampuan nomor. Penyedia lain cukup menulis adaptor baru.

## 4. Alur kirim

```mermaid
sequenceDiagram
  actor U as Pengguna
  participant E as ClickERP
  participant Q as Antrean keluar
  participant O as OmniCRM
  U->>E: Pilih templat, periksa pratinjau, Kirim
  E->>E: Cek 3 sumbu, STOP, tautan, variabel
  E->>Q: Simpan pesan (isi dibekukan) dalam transaksi yang sama
  E-->>U: "Masuk antrean"
  Q->>Q: Tandai Mengirim, commit
  Q->>O: Cari kontak (bukti pengguna)
  Q->>O: POST /messages + bukti pengguna + Idempotency-Key
  O-->>Q: ID pesan, ID percakapan
  Q->>E: Status Diterima OmniCRM
  O-->>E: Webhook terkirim, sampai, dibaca
  E->>O: Penyelarasan bila webhook terlambat
```

Aturan yang tidak boleh dilanggar:

1. **Tidak ada panggilan jaringan di dalam transaksi dokumen.** Konfirmasi pesanan tidak boleh gagal karena WhatsApp gagal.
2. Pesan disimpan dalam transaksi yang sama dengan pemicunya. Bila transaksi batal, pesannya ikut hilang.
3. Cron dipercepat dengan `_trigger()`, lalu memproses baris dengan penguncian `SKIP LOCKED`, agar dua proses tidak mengambil pesan yang sama.
4. Status *Mengirim* di-commit **sebelum** memanggil OmniCRM, sehingga proses yang mati meninggalkan jejak.

## 5. Status pesan

| Status | Arti |
|---|---|
| `dry_run` | Uji coba: dicatat, tidak dikirim |
| `queued` | Menunggu pekerja latar, termasuk yang menunggu jam kerja |
| `needs_contact` | Nomor dipakai beberapa kontak; pengguna harus memilih |
| `accepted` | Diterima OmniCRM, atau menunggu persetujuan supervisor di sana |
| `sent`, `delivered`, `read` | Kabar dari WhatsApp |
| `failed`, `cancelled` | Berhenti, dengan alasan |

Status hanya bergerak maju. `failed` setelah pesan sampai diabaikan, dan `sent` yang datang setelah `failed` diterima karena pesan ternyata terkirim. *Dibaca* hanya tampil bila ada; layar tidak pernah menyatakan "belum dibaca".

## 6. Idempotensi dan percobaan ulang

- Satu kunci unik per pesan, dibuat bersama catatan log. Klik ganda tidak membuat pesan kedua.
- Percobaan ulang memakai kunci yang sama dan **memeriksa status lebih dulu**.
- Kunci baru hanya dipakai setelah galat `500` **dan** OmniCRM memastikan pesan lama belum tersimpan.
- Jeda makin panjang, paling banyak 6 percobaan, lalu `dead_letter` dan alasannya tampil di dokumen.

Tabel jawaban lengkap ada di [kontrak](11-KONTRAK-OMNICRM.md#3-jawaban-yang-ditangani).

## 7. Hak akses 3 sumbu (K14)

Satu evaluator, `clickerp.wa.access`, dipakai jendela kirim dan diperiksa ulang di server saat Kirim ditekan.

| Sumbu | Pertanyaan |
|---|---|
| 1. Dokumen | Apakah pengguna boleh membaca **dan** mengubah dokumen ini, dan menjadi PJ-nya atau pengganti PJ-nya? |
| 2. Nomor | Apakah ia dipetakan ke pengguna OmniCRM dan punya izin nomor yang sedang berlaku? |
| 3. Cakupan | Apakah nomor itu mengizinkan jenis dokumen dan jenis pesan ini? |

Bila salah satu gagal, tombol Kirim terkunci dan sebabnya disebut.

**Urutan memilih nomor:** nomor bawaan pengguna, lalu nomor PJ dokumen bila ada delegasi aktif, lalu nomor departemen. Dua pilihan terakhir selalu menampilkan peringatan kuning.

**Pemeriksaan PJ ditambahkan karena** peran Staf Penjualan membuka semua dokumen penjualan. Tanpa itu, Sales A bisa mengirim penawaran milik Sales B.

Kontrak HTTP dan webhook: [dokumen 11](11-KONTRAK-OMNICRM.md).

## 8. Usulan tambahan di OmniCRM

Sudah dikerjakan di cabang `feat/clickerp-wa-acl-sync` OmniCRM: O2 (STOP dua tingkat), O4 (status banyak pesan), O13 (daftar pengguna), O15 (peringatan kontak ganda), dan ACL nomor per pengguna. O1 digantikan pencarian status dengan kunci idempotensi. Sisanya untuk tahap berikutnya.

| No | Perubahan | Alasan | Diperlukan untuk |
|---|---|---|---|
| O7 | Asal pesan tampil di inbox: aplikasi, dokumen, tautan, nama pengirim | Agen memahami konteks | Otomasi |
| O10 | Peristiwa status nomor | ERP berhenti mengirim saat nomor bermasalah | Otomasi |
| O14 | `external_id` ikut pindah saat kontak digabung | Pemetaan tidak hilang | H2 |
| O16 | Saringan kontak "berubah sejak", dan perubahan pemilik ikut dipancarkan | Penyelarasan hemat | H2 |
| O17 | **Panel aplikasi terhubung** di percakapan | Data dan tindakan ERP | H3 |
| O18 | Identitas pengguna bertanda tangan pada panggilan panel | Hak per orang | H3 |

**Versi**: penambahan tetap di `v1`. Perubahan yang merusak memakai `v2`. ClickERP membaca `/api/v1/openapi.json` saat uji sambungan untuk mengetahui fitur yang tersedia.

## 9. Pengiriman massal (Tahap 5)

> **Yang sudah ada** adalah kampanye bervolume kecil lewat antrean biasa (`/messages`), dengan batas, jeda, dan jam kerja dijaga ClickERP ([dokumen 05, bagian 5](05-DESAIN-MODUL-DAN-TEMPLATE.md)). Rancangan `/broadcasts` berikut untuk volume besar dan **belum dibangun**.

Massal **tidak** dikirim lewat perulangan `/messages`, melainkan `/broadcasts`, supaya jeda acak, jam tenang, batas harian, dan penghentian otomatis berlaku.

1. Pengguna dengan `can_send_bulk` memilih rekaman, lalu templat. Promosi menunggu persetujuan (K7).
2. ClickERP merender teks untuk setiap penerima dengan hak pengguna itu.
3. Baris bermasalah dipisahkan: tanpa nomor, nomor kembar, sudah berhenti, variabel kosong, belum setuju untuk promosi.
4. Setiap penerima mendapat catatan pesan sendiri di dokumennya.
5. Baris dikirim ke OmniCRM dengan teks jadi sebagai variabel. Ukuran dibagi agar tidak melewati 2 MiB per permintaan.
6. Hasil per penerima diambil dari `GET /broadcasts/{id}/recipients`, yang memuat nomor, ID pesan, status, dan alasan dilewati.

Pemetaan ke pesan ERP memakai nomor, lalu ID pesan untuk status berikutnya. Karena itu nomor kembar dalam satu kiriman harus digabung lebih dulu. Broadcast dari API selalu dibuat sebagai draf dan dijadwalkan terpisah, sehingga persetujuan bisa ditempatkan di antaranya.

## 10. Kesiapan untuk Meta Cloud API

**Ya, kontrak ini bisa menampungnya.** OmniCRM sudah punya adaptornya, dan endpoint kirim sudah menerima `template`. Yang disiapkan sejak awal:

| Kebutuhan Cloud API | Disiapkan sebagai |
|---|---|
| Templat disetujui Meta | Pemetaan opsional: nama, bahasa, status persetujuan |
| Parameter berurutan | Urutan variabel disimpan pada versi templat |
| Jendela 24 jam | Kemampuan nomor; di luar jendela hanya templat yang dipetakan bisa dipilih |
| Kategori | `transactional` dan `marketing` |
| Biaya per pesan | Bidang opsional pada catatan pesan |

Kehilangan utama saat pindah: teks bebas tidak selalu bisa dikirim. Karena itu templat bawaan ditulis dengan bentuk yang bisa diajukan ke Meta: variabel tidak di awal atau akhir pesan, dan tidak dua variabel berdampingan.

## 11. Keamanan

| Hal | Rancangan |
|---|---|
| Kunci API dan rahasia | Hanya di environment server; tidak di database, cadangan, peramban, atau log |
| Salinan database untuk uji | Salinan database tidak membawa rahasia, jadi tidak bisa mengirim selama environment-nya kosong |
| Mode uji coba (`dry_run`) | Bawaan saat dipasang; pesan dicatat, tidak ada panggilan ke OmniCRM |
| Alamat OmniCRM | HTTPS wajib; alamat internal ditolak kecuali didaftarkan; pengalihan tidak diikuti |
| Isi pesan | Teks biasa; dirender sekali, tidak dievaluasi ulang |
| Balasan sebagai data | Isi balasan tidak pernah dijalankan sebagai perintah, termasuk oleh AI |

## 12. Risiko

| Risiko | Tingkat | Penanganan |
|---|---|---|
| **Baileys tidak resmi, nomor bisa diblokir permanen** | Tinggi | Volume kecil per nomor (K4); otomasi dan massal hanya lewat `system_erp`; Cloud API sebelum promosi rutin |
| Nomor pribadi sales dibawa pergi saat keluar | Sedang | Prioritas nomor inventaris; `personal_temp` wajib punya rencana migrasi (K3) |
| Satu akun bersama membuat semua orang setara admin | Tinggi | Bukti pengguna bertanda tangan per kiriman (K14) |
| Protokol WhatsApp berubah dan Baileys berhenti bekerja | Tinggi | Email tetap berjalan; pesan penting tidak hanya bergantung pada WA |
| Penerima tidak pernah menyetujui | Tinggi | Promosi wajib setuju dengan bukti; transaksional hanya terkait transaksi mereka; STOP dua tingkat (K5) |
| Pesan ganda | Sedang | Kunci idempotensi, status diperiksa sebelum mengulang |
| Salah penerima | Sedang | Nama dan nomor tampil besar sebelum kirim |
| Tautan diteruskan ke orang lain | Sedang | Tampilkan peringatan; tautan khusus yang bisa dicabut pada tahap lanjut |
| AI OmniCRM menjawab tanpa tahu isi dokumen | Sedang | Mode AI nomor ERP dimatikan atau hanya memberi saran |
| Status hilang | Sedang | Penyelarasan berkala |
| Nomor terputus saat jam kerja | Sedang | Tanda pada jendela kirim dan pemberitahuan administrator |

Pelindungan data pribadi (UU 27/2022) perlu ditinjau penasihat hukum untuk pemberitahuan kepada pelanggan, masa simpan, dan dasar pemrosesan. Dokumen ini bukan nasihat hukum.
