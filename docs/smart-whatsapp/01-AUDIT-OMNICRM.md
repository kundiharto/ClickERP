# 01. Audit OmniCRM

> Catatan sejarah dari sebelum pembangunan. Keadaan sekarang ada di [kontrak](11-KONTRAK-OMNICRM.md) dan [roadmap](07-ROADMAP.md).

Kembali ke [ringkasan](README.md).

Diperiksa pada 23 Desember 2026 di commit `a94ddfa`, hanya dengan membaca kode. Tidak ada layanan yang dijalankan ulang dan tidak ada pesan yang dikirim. Semua jalur di dokumen ini relatif terhadap repo OmniCRM.

> **Audit ini sudah direvisi.** Versi pertama memeriksa `f236f37`. Pada hari yang sama OmniCRM menambah API v1, webhook baru, dan serah terima ke manusia. Beberapa celah yang dulu dilaporkan sudah tertutup.

Tanda yang dipakai:

- **[Terbukti]**: terbaca langsung di kode.
- **[Disimpulkan]**: akibat logis dari kode, belum dicoba.
- **[Belum pasti]**: perlu diuji sebelum dijadikan pegangan.

## 1. Arsitektur

| Bagian | Isi |
|---|---|
| `apps/api` | Fastify, API internal untuk web, API publik `/api/v1`, dan API lama `/public/v1` |
| `apps/wa-gateway` | Sesi Baileys 7.2.4, satu antrean keluar per nomor |
| `apps/worker` | Pekerjaan latar |
| `apps/web` | Inbox dan pengaturan |
| Penyimpanan | PostgreSQL 16, Redis, BullMQ |

Alur kirim: API menyimpan pesan, memasukkannya ke antrean `wa-out-<channelId>`, gateway mengirim lewat Baileys, status kembali ke API, lalu API memancarkan webhook.

OmniCRM sudah punya adaptor Meta Cloud API (`packages/channels/src/adapters/wa-cloud.ts`) di samping Baileys. Keduanya memakai endpoint kirim yang sama, tetapi kemampuannya berbeda (`packages/shared/src/index.ts:191-201`):

| Kemampuan | Baileys | Cloud API |
|---|---|---|
| Teks bebas kapan saja | Ya | Hanya dalam jendela 24 jam |
| Templat disetujui Meta | Tidak ada | Wajib di luar jendela 24 jam |
| Grup dan ubah pesan | Ya | Tidak |
| Status resmi | Tidak resmi, berisiko diblokir | Resmi |

## 2. API publik v1

[Terbukti] Setiap endpoint dideklarasikan satu kali di `apps/api/src/api-v1/`, lengkap dengan skema, cakupan izin, dan dokumentasi. ADR-0049 mencatatnya sudah diuji di pengembangan, tetapi **belum dengan sistem luar nyata**. API lama `/public/v1` tetap berjalan; integrasi baru sebaiknya memakai v1.

| Kelompok | Kegunaan untuk ClickERP | Bukti |
|---|---|---|
| Channel | Daftar nomor, status sambungan, kemampuan | `api-v1/messaging.ts:56` |
| Pesan | Teks, media lewat URL sampai 25 MB, templat, balasan | `api-v1/messaging.ts:222` |
| Percakapan | Cari, tugaskan, beri catatan internal, serah terima, selesaikan | `api-v1/messaging.ts:145`, `:174` |
| Kontak | Cari, buat, upsert, riwayat, relasi, bidang kustom | `api-v1/crm.ts:83`, `:99` |
| Deal, tiket, pesanan | Tersedia; tidak dipakai untuk transaksi ERP ([alasannya](09-OPERASI-BISNIS-DARI-OMNICRM.md)) | `api-v1/crm.ts` |
| Broadcast | Kiriman massal dan hasil per penerima | `api-v1/crm.ts:240`, `:247` |
| Webhook | Daftar, uji, riwayat kiriman, kirim ulang | `api-v1/platform.ts` |

**Izin** adalah irisan cakupan kunci dan peran pembuat kunci (`api-v1/core.ts:123`). Akses channel ikut diperiksa (`api-v1/messaging.ts:26`), jadi kunci **bisa dibatasi ke nomor tertentu** lewat peran akun integrasi. Kunci mati bila pembuatnya dinonaktifkan.

**Galat** punya kode tetap, `request_id`, dan `Retry-After`.

### Yang masih kurang

| Kekurangan | Akibat |
|---|---|
| Tidak ada referensi pengirim pada pesan | Pesan tidak bisa dicari dengan ID ClickERP |
| Pesan API tercatat dari "sistem" | Agen tidak melihat dokumen atau nama pengirim ERP |
| Status banyak pesan sekaligus tidak ada | Penyelarasan per pesan atau per percakapan |
| Tidak ada daftar pengguna | Penugasan butuh ID petugas yang harus dipetakan manual |
| Tidak ada saringan kontak "berubah sejak" | Pemeriksaan malam membaca seluruh daftar bertahap |
| `owner_id` kontak hanya bisa dibaca (`api-v1/crm.ts:40`) | PJ akun tidak bisa disalin ke bidang pemilik OmniCRM |
| Perusahaan hanya berupa teks | Tabel perusahaan ada di database, belum ada endpoint |

## 3. Idempotensi

[Terbukti, `api-v1/core.ts:150-175`] Header `Idempotency-Key` 8–128 karakter, disimpan 24 jam. Header ini **opsional**, jadi ClickERP wajib selalu mengirimnya.

| Situasi | Perilaku OmniCRM | Yang dilakukan ClickERP |
|---|---|---|
| Koneksi putus, permintaan berhasil | Kunci sama mengembalikan hasil asli | Ulangi dengan **kunci yang sama** |
| Masih diproses | 409 dan `Retry-After` | Tunggu, ulangi |
| Isi berbeda dengan kunci sama | 409 | Tidak boleh terjadi; catat sebagai galat |
| Kesalahan 4xx | Kunci dilepas | Perbaiki, lalu kirim lagi |
| **Kesalahan 5xx** | Galat disimpan 24 jam, disengaja agar tidak dobel | Tandai *Belum pasti*, cari di percakapan |
| Proses mati di tengah | 409 sampai 24 jam | Tandai *Belum pasti* |

## 4. Status dan webhook

**Urutan status** (`services/ingest.ts:381`): pending dan failed bernilai 0, sent 1, delivered 2, read 3. Status tidak turun, tetapi `failed` bisa menimpa status apa pun dan `sent` bisa datang setelah `failed`. `read` bergantung pada setelan penerima. OmniCRM hanya menyimpan status terakhir, jadi **riwayatnya harus disimpan ClickERP**.

**Webhook v1** (`services/webhooks-v1.ts`, `services/webhooks.ts:23-25`):

| Hal | Perilaku |
|---|---|
| Isi | ID peristiwa unik, nama, waktu, workspace, data |
| Tanda tangan | HMAC-SHA256 atas `<waktu>.<isi mentah>` di `X-OmniCRM-Signature` |
| Percobaan | 5 kali, sekitar 2,5 menit; bisa diatur sampai 10 |
| Setelah gagal | Tersimpan dan **bisa dikirim ulang** dengan ID yang sama |
| 20 kegagalan beruntun | Webhook dinonaktifkan |
| Urutan | Tidak dijamin |
| Tujuan | Bawaan hanya alamat publik HTTPS |

Peristiwa perubahan data ditulis oleh pemicu database, sehingga tidak hilang ketika API mati. Pemicu itu hanya bekerja bila sudah ada pelanggan webhook.

**STOP kini terlihat.** Perubahan persetujuan memancarkan `contact.updated` dengan bidang `consent`.

| Celah yang tersisa | Akibat |
|---|---|
| Webhook tidak bisa disaring per nomor | `message.received` memuat isi semua chat di workspace |
| Tidak ada peristiwa status nomor | ClickERP harus menanyakan status nomor secara berkala |
| Perubahan pemilik kontak dan status verifikasi tidak memancarkan peristiwa | Tidak boleh diandalkan |

## 5. Persetujuan penerima

[Terbukti, `api-v1/messaging.ts:232`, `:240`] Pesan `marketing` ditolak bila penerima belum setuju. Pesan `transactional` **tetap terkirim walau penerima sudah membalas STOP**.

Balasan otomatis atas STOP berbunyi "berhenti menerima pesan **promosi**" (`services/automation.ts:138-147`). Bila perusahaan memilih STOP berlaku untuk semua pesan ERP (K5), pagarnya ada di ClickERP dan teks itu perlu disesuaikan.

Jam tenang, batas harian, dan batas frekuensi hanya berlaku pada broadcast. Karena itu kiriman massal tidak boleh memakai perulangan `POST /messages`.

## 6. Antrean dan batas nomor Baileys

[Terbukti, `apps/wa-gateway/src/session.ts:777-885`]

- Satu pesan pada satu waktu per nomor, bawaan 20 pesan per menit, dengan simulasi mengetik 0,8–6,7 detik.
- 5 percobaan. Bila nomor terputus lebih dari sekitar 4–5 menit, pesan menjadi `failed`.
- ID pesan WhatsApp tetap sama untuk percobaan dalam satu pekerjaan. Kirim ulang dari ERP membuat ID baru, sehingga **bisa terkirim ganda** bila kegagalan pertama hanya kehabisan waktu.

**Kampanye** (`services/campaigns.ts`, `routes/campaigns.ts:21-53`): sampai 20.000 baris dengan variabel per penerima, jeda acak 8–25 detik, batas 200 per hari, jam tenang 21.00–08.00, maksimal 3 pesan promosi per minggu, dan jeda otomatis bila gagal ≥50% dari 20 pesan terakhir. Contoh: 500 penerima memerlukan minimal 3 hari.

## 7. Kontak dan identitas

| Hal | Keadaan | Bukti |
|---|---|---|
| Satu kontak, banyak identitas kanal | Ada | `packages/db/src/schema.ts:387` |
| `external_id` untuk ID aplikasi luar | Ada, unik per workspace | `packages/db/src/schema.ts:376` |
| Nomor dan email utama | Satu masing-masing | ADR-0040 |
| Kontak baru dari chat | Bawaan: menunggu keputusan staf | ADR-0040 |
| Gabung otomatis | Hanya bila nomor sama persis | ADR-0006 |
| Gabung manual | Ada, bisa dibatalkan | `routes/contacts.ts:86` |
| Perusahaan dan relasi antarkontak | Ada | `packages/db/src/schema.ts:2032` |
| Pemilik kontak | Ada satu bidang, tanpa riwayat | `packages/db/src/schema.ts:336` |
| Sumber pertama | Ada: iklan, tautan, atau organik | `packages/db/src/schema.ts:330` |

Tiga perilaku yang memengaruhi rancangan:

1. **Upsert memilih diam-diam.** Pencocokan berurutan `external_id`, nomor, lalu email, mengambil kontak **tertua** (`api-v1/crm.ts:73-81`). Bila satu nomor dipakai beberapa orang, tidak ada pemberitahuan, dan `external_id` serta nama bisa tertimpa.
2. **Penggabungan bisa kehilangan pemetaan.** Penggabungan tidak memindahkan `external_id` dari kontak yang dilebur (`routes/contacts.ts:131-165`). Peristiwa `contact.merged` tetap menyebut kedua ID, sehingga ClickERP bisa memperbaikinya.
3. **Kontak dari API langsung dianggap terverifikasi** (`api-v1/crm.ts:56`), melewati kartu keputusan staf.

## 8. Penugasan dan panel

- Pembagian percakapan: petugas terakhir, keahlian, lalu bergilir (`services/orchestration.ts:97-147`). **Pemilik kontak tidak dipertimbangkan.**
- Riwayat penugasan tersimpan per percakapan (`packages/db/src/schema.ts:528`), bukan per kontak.
- Panel kontak punya tab Ringkasan, Profil, Transaksi, dan Aktivitas (`apps/web/src/components/ContactPanel.tsx:24`). Isinya tetap; **belum ada tempat untuk aplikasi luar**.
- Alat HTTP yang didaftarkan admin sudah ada untuk AI (`services/ai-tools.ts:90`). Alat itu berjalan tanpa identitas pengguna, jadi tidak cocok untuk tindakan ERP.
- Percakapan bisa dibuka lewat `/inbox/:conversationId?m=<messageId>`. Tidak ada masuk tunggal.
- Percakapan baru memakai mode AI bawaan nomor. Balasan atas pesan ERP bisa **dijawab AI yang tidak tahu isi dokumennya**.

## 9. Keamanan

| Temuan | Risiko | Penanganan |
|---|---|---|
| `trustProxy: true` (`apps/api/src/main.ts:108`) | Daftar IP bisa dikelabui bila API terbuka tanpa proxy tepercaya | Pasang di belakang proxy yang menimpa `X-Forwarded-For` |
| Kunci mengikuti peran pembuatnya | Kunci buatan administrator bisa mengakses semua nomor | Akun integrasi dengan peran khusus |
| `messages:read` membuka isi semua percakapan pada nomor yang diizinkan | Data chat bisa terbaca lewat ERP | Kunci terpisah; ClickERP membuang isinya |

## 10. Keputusan OmniCRM yang mengikat

- **ADR-0045**: integrasi Odoo, ringkasan bisnis, dan pusat persetujuan dihapus atas keputusan pemilik pada 16 Desember 2026. Menampilkan data ERP di OmniCRM memerlukan keputusan baru (K10).
- **ADR-0046 dan ADR-0048**: Baileys 7.2.4 dan fitur akun Business tercatat belum diuji dengan koneksi nyata.
- **ADR-0041**: fitur baru wajib terdaftar lengkap dengan izin, menu, dan tabelnya.

## 11. Belum pasti

1. Apakah kontainer ClickERP bisa menjangkau OmniCRM di mesin yang sama, dan sebaliknya.
2. Perilaku status Baileys pada nomor nyata, terutama `delivered` dan `read`.
3. Apakah pratinjau tautan muncul. `link-preview-js` tidak terlihat di `node_modules` tingkat atas.
4. Alamat produksi kedua aplikasi.
