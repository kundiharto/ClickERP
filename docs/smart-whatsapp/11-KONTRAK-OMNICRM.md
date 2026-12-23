# 11. Kontrak dengan OmniCRM

Kembali ke [ringkasan](README.md). Sisi ClickERP ditulis terhadap `docs/clickerp_integration_contract.md` di repo OmniCRM (cabang `feat/clickerp-wa-acl-sync`, 23 Desember 2026, **belum digabung**). Bila kontrak itu berubah, sesuaikan `models/client.py` dan `models/webhook.py` di `clickerp_wa_hub`.

## 1. Environment server

Rahasia hanya dibaca dari environment, tidak disimpan di database dan tidak tampil di layar. Isi di `.env`, lalu buat ulang kontainer.

| Nama | Isi | Wajib |
|---|---|---|
| `OMNICRM_BASE_URL` | Alamat server OmniCRM, HTTPS | Ya |
| `OMNICRM_API_KEY` | Kunci `omni_live_…` | Ya |
| `OMNICRM_CLIENT_ID` | Client ID (UUID) | Ya |
| `OMNICRM_ASSERTION_SECRET` | Rahasia tanda tangan `omni_sign_…` | Ya |
| `OMNICRM_WEBHOOK_SECRET` | Rahasia webhook `whsec_…` | Untuk menerima status |
| `PUBLIC_BASE_URL` atau `CLICKERP_PUBLIC_URL` | Alamat publik HTTPS ClickERP | Untuk tautan aman dan PDF |
| `OMNICRM_APP_URL` | Alamat aplikasi OmniCRM bila berbeda dari server | Tidak |
| `OMNICRM_ALLOW_PRIVATE_HOSTS` | Nama host internal yang diizinkan, dipisah koma | Hanya jaringan internal |
| `OMNICRM_PATH_*` | Mengganti alamat endpoint | Tidak |

**Pembuat PDF.** Image memuat `wkhtmltopdf` 0.12.6.1 (Qt ditambal), dipasang oleh `tools/pasang_wkhtmltopdf.sh` dengan versi dan checksum terkunci untuk `amd64` dan `arm64`. Pembuat PDF membuka gambar dan gaya lewat `web.base.url`. Bila alamat itu diganti menjadi alamat publik yang tidak terjangkau dari dalam kontainer, isi parameter sistem `report.url` dengan `http://127.0.0.1:8069`.

## 2. Yang dipanggil

| Endpoint | Kapan | Bukti pengguna |
|---|---|---|
| `GET /api/v1/users`, `GET /api/v1/inboxes` | Sinkron admin | Tidak |
| `POST /api/v1/contacts/lookup` | Sebelum kirim, bila kontak belum dipilih | Ya |
| `POST /api/v1/messages` | Kirim | Ya |
| `POST /api/v1/messages/status` | Pencocokan berkala dan sebelum mengulang | Tidak |

Bukti pengguna adalah JWT HS256 di `X-Omni-User-Assertion`, berlaku 60 detik, dibuat untuk pengguna yang menekan Kirim. Tidak ada identitas admin bersama: bila pengguna belum dipetakan, pengiriman ditolak.

## 3. Jawaban yang ditangani

| Jawaban | Tindakan |
|---|---|
| Beberapa kontak (`ambiguous` atau `409 contact_ambiguous`) | Status **Pilih Kontak**. Pengguna memilih; sistem tidak menebak |
| `409 send_blocked` | Pesan gagal dengan alasannya. STOP dan serah terima disimpan, sehingga layar berikutnya sudah tahu |
| `403 acting_user_inactive` | Pemetaan pengguna itu dimatikan |
| `403` lain, `4xx` | Gagal, tidak diulang dan tidak dicoba dengan pengguna lain |
| Waktu habis, `429`, `503` | Diulang dengan jeda makin panjang, paling banyak 6 kali, lalu `dead_letter` |
| `500` | Status diperiksa dulu. Bila pesan belum tersimpan, dikirim dengan kunci baru (`….r1`) |
| `awaiting_approval` | Riwayat menampilkan "Menunggu persetujuan supervisor di OmniCRM" |

Setiap percobaan kedua dan seterusnya memeriksa status lebih dulu, sehingga jawaban yang hilang tidak menghasilkan pesan ganda.

## 4. Webhook

Daftarkan `https://<alamat ClickERP>/clickerp_wa/webhook` untuk tujuh peristiwa: `message_status.sent`, `.delivered`, `.read`, `.failed`, `.replied`, `contact.opt_out_changed`, `conversation.handover_changed`. **Jangan** pakai `*` atau `message.*`, karena keduanya membawa isi chat.

Tanda tangan HMAC-SHA256 diperiksa atas isi mentah. Kiriman lebih tua dari 5 menit ditolak, dan `event_id` yang sama hanya diproses sekali. Yang disimpan hanya bidang dalam daftar izin; teks chat dan nama dibuang sebelum masuk database. Status tidak pernah turun walau peristiwa datang terbalik.

## 5. Asumsi dan batas

- Kontrak belum diuji dengan server OmniCRM nyata. Uji pertama memakai channel **Simulator**.
- OmniCRM perlu migrasi `0051` dan `0052` sebelum versi barunya dipasang.
- `department_tag` selalu kosong, jadi jenis nomor ditetapkan di ClickERP.
- Untuk nomor Cloud API, jendela 24 jam di ClickERP hanya diketahui dari balasan atas pesan ERP. Bila tidak diketahui, templat resmi yang ditawarkan. OmniCRM tetap memeriksa saat mengirim.

## 6. Kontrak Tahap 2 / H3 (belum diaktifkan)

Panel ERP di OmniCRM akan memakai hak pengguna yang sedang membuka percakapan, bukan akun bersama.

| Hal | Kontrak |
|---|---|
| Identitas | JWT berumur pendek yang ditandatangani OmniCRM; `sub` = ID pengguna OmniCRM, dicari di `clickerp.wa.user.mapping` yang aktif |
| Data | `clickerp.document.summary.summary_for(partner_id, name, limit)`, dijalankan sebagai pengguna ClickERP itu |
| Isi | Nomor, jenis, total, sisa, mata uang, jatuh tempo, status. Tanpa biaya, margin, atau baris barang |
| Penyimpanan | OmniCRM tidak menyimpan salinan |

Metodenya sudah ada dan diuji, tetapi **belum ada endpoint HTTP** yang membukanya.

**Pembukaan ulang keputusan 16 Desember 2026.** OmniCRM pernah menghapus integrasi Odoo dan pusat persetujuan (ADR-0045). K10 menyetujui arah panel secara prinsip, tetapi menundanya. Sebelum H3 dimulai, OmniCRM perlu ADR baru yang menyatakan: panel bersifat umum, tidak menyalin data, dan persetujuan tetap di ClickERP.

## Tersedia di OmniCRM, belum dipakai ClickERP

`POST /messages/otp` (ditambahkan 23 Desember 2026, setelah modul ini dicocokkan) mengirim kode verifikasi yang diminta pelanggan sendiri. Ini satu-satunya pesan yang tetap terkirim setelah STOP total. Syaratnya: channel Cloud API, templat AUTHENTICATION yang sudah disetujui, dan scope `otp:send`. Tahap 1 tidak mengirim OTP, jadi scope itu tidak perlu diberikan. Endpoint yang dipakai modul ini tidak berubah.
