# 10. Integrasi dan Keamanan Lintas Sistem

Kembali ke [ringkasan](README.md). Melengkapi [arsitektur pesan](04-RANCANGAN-ARSITEKTUR.md) dengan arah sebaliknya: OmniCRM memanggil ClickERP. Keputusan yang berlaku: [K1–K15](README.md#keputusan-pemilik-k1k15).

> `clickerp_wa_hub` dan `clickerp_ownership` sudah dibangun. `clickerp_connect` dan bagian 3 adalah rancangan Tahap 2 / H3 (K10).

## 1. Gambaran

```mermaid
flowchart LR
  subgraph ERP[ClickERP]
    M[Modul bisnis] --> R[Registri: konteks, tindakan, riwayat]
    R --> WA[clickerp_wa_hub]
    R --> CN[clickerp_connect]
    REL[clickerp_ownership] --> R
  end
  subgraph OMNI[OmniCRM]
    API[API v1]
    WH[Webhook v1]
    PNL[Panel aplikasi terhubung]
  end
  WA -->|kirim, kontak, catatan| API
  WH -->|status, kontak, percakapan| WA
  PNL -->|baca data, jalankan tindakan| CN
```

| Modul baru | Tanggung jawab | Bergantung pada OmniCRM? |
|---|---|---|
| `clickerp_ownership` | Atribusi, riwayat PJ, riwayat hubungan | Tidak. Berguna sendiri |
| `clickerp_wa_hub` | Kirim, templat, status, tautan identitas | Lewat adaptor |
| `clickerp_connect` | API untuk aplikasi luar, tautan pengguna, daftar tindakan, audit | Tidak mengenal OmniCRM secara khusus |

Pemisahan ini membuat aplikasi luar lain bisa memakai `clickerp_connect`, dan atribusi bisa dibangun tanpa menunggu WhatsApp.

## 2. Data induk dan pemetaan ID

| Entitas | Induk | Cara dipetakan |
|---|---|---|
| Kontak, lead | ClickERP bila tertaut | `external_id` OmniCRM ↔ `clickerp.wa.identity` |
| Perusahaan pelanggan | ClickERP | Hanya nama yang dikirim; API OmniCRM belum punya endpoint perusahaan |
| Pengguna | Masing-masing | `clickerp.wa.user.mapping`, satu lawan satu (K14) |
| Nomor WhatsApp | OmniCRM | ID channel ↔ `clickerp.wa.inbox` |
| Pesan | OmniCRM untuk isi, ClickERP untuk bukti kirim | ID pesan ↔ `clickerp.wa.dispatch.log` |
| Percakapan | OmniCRM | ID percakapan disimpan ClickERP |
| Transaksi, tiket ERP | ClickERP | OmniCRM menyimpan jenis, nomor, dan tautan |
| Persetujuan penerima | OmniCRM | Disalin lewat `contact.opt_out_changed`, dua tingkat (K5) |

Satu workspace OmniCRM dipasangkan dengan satu basis data ClickERP. Bila ada beberapa perusahaan, setiap nomor dipetakan ke satu perusahaan, dan hak perusahaan diperiksa di ClickERP.

## 3. API ClickERP

| Endpoint | Kegunaan |
|---|---|
| `GET /clickerp/connect/v1/me` | Uji sambungan, versi, kemampuan |
| `POST …/contacts/resolve` | Kenali nomor; hasilnya profil atau kandidat |
| `POST …/contacts/link` | Konfirmasi atau putuskan tautan |
| `GET …/contacts/<ref>/panel` | Kartu sesuai hak pengguna |
| `GET …/contacts/<ref>/timeline` | Riwayat hubungan |
| `GET …/records/<jenis>/<ref>` | Rincian satu dokumen |
| `GET …/actions?context=…` | Tindakan yang boleh dijalankan pengguna |
| `POST …/actions/<kunci>/preview` | Periksa tanpa menyimpan |
| `POST …/actions/<kunci>/execute` | Jalankan; `Idempotency-Key` wajib |

Nomor telepon dikirim di isi permintaan, bukan di alamat URL, supaya tidak tertulis di log.

**Mengapa tidak memakai JSON-2 bawaan Odoo?** JSON-2 (`/json/2/<model>/<metode>`) bisa memanggil semua metode publik yang diizinkan hak pengguna. Bila kuncinya bocor, seluruh hak pengguna itu ikut terbuka, dan perubahan nama bidang Odoo langsung merusak OmniCRM. Lapisan khusus hanya membuka daftar yang terdaftar dan menjaga kontrak tetap stabil.

Format galat, `request_id`, batas laju, dan penomoran versi mengikuti gaya API v1 OmniCRM, sehingga kedua sisi terasa sama.

## 4. Autentikasi antarsistem

**Dua hal diperiksa pada setiap permintaan: aplikasinya, dan orangnya.**

1. **Aplikasi.** Kunci layanan khusus dengan cakupan, daftar IP, dan masa berlaku. Permintaan ditandatangani HMAC dengan waktu dan nonce, sehingga tidak bisa diputar ulang.
2. **Orang.** Permintaan memuat ID pengguna OmniCRM. ClickERP mencari tautannya ke `res.users` lalu menjalankan dengan hak pengguna itu.

**Menautkan pengguna** dilakukan sekali: pengguna memilih *Hubungkan ClickERP* di OmniCRM, masuk ke ClickERP, dan menyetujui. Email yang sama hanya dipakai sebagai saran. Mencocokkan email secara otomatis akan memberi hak ERP kepada siapa pun yang bisa membuat akun OmniCRM dengan email tersebut.

| Keadaan | Hasil |
|---|---|
| Pengguna belum tertaut | Nama, status, dan PJ saja, bila administrator mengizinkan |
| Pengguna ERP dinonaktifkan | Akses berhenti seketika |
| Pengguna OmniCRM dinonaktifkan | OmniCRM berhenti memanggil; tautan dicabut |
| Kunci layanan bocor | Cabut satu kunci; semua akses berhenti |

**Risiko yang tersisa.** Server OmniCRM yang diretas bisa bertindak atas nama pengguna yang tertaut. Dampaknya dibatasi oleh daftar tindakan, batas laju, tindakan bernilai besar yang tetap perlu persetujuan di ClickERP, dan saklar penghenti.

**Ke OmniCRM (sudah dibangun, K14).** Setiap kiriman membawa bukti bertanda tangan atas nama pengguna yang menekan Kirim, sehingga hak orang itu di OmniCRM yang berlaku. Admin memetakan pengguna setelah sinkron; kesamaan email hanya menjadi saran. Tidak ada akun admin bersama.

## 5. Keandalan

| Hal | Dari ClickERP ke OmniCRM | Dari OmniCRM ke ClickERP |
|---|---|---|
| Antrean | Antrean keluar dalam transaksi | Langsung, karena pengguna menunggu |
| Kunci idempotensi | Satu per pesan; kunci pengganti hanya setelah galat 500 | Disimpan ClickERP 30 hari bersama hasilnya |
| Percobaan ulang | Terjadwal, kunci sama | Oleh pengguna, kunci sama |
| Pemberitahuan | Webhook v1 dengan ID peristiwa unik | Hasil ada di balasan |
| Bila terlewat | Kirim ulang webhook dan penyelarasan berkala | Tidak ada salinan yang bisa tertinggal |

Peristiwa bisa datang tidak berurutan. ClickERP memakai isi terbaru sebagai petunjuk, lalu membaca ulang kontaknya sebelum mengubah data penting.

## 6. Jejak audit lintas sistem

Setiap tindakan punya satu **ID korelasi** yang dicatat di kedua sisi.

| ClickERP mencatat | OmniCRM mencatat |
|---|---|
| Aplikasi, pengguna OmniCRM, pengguna ERP | Pengguna dan percakapan |
| Tindakan, isian, hasil, dokumen | Tindakan dan nomor hasil |
| Ditolak atau berhasil, dengan alasan | Ditolak atau berhasil |
| Pembacaan data sensitif, misalnya tagihan | – |

Dokumen yang dibuat memuat asalnya: "Dibuat Rina dari percakapan WhatsApp", dengan tautan.

## 7. Matriks hak

| Peran | Kenali kontak | Lihat transaksi | Buat draf | Kirim dokumen | Atur integrasi |
|---|---|---|---|---|---|
| CS | Ya | Penjualan dan pengiriman; tagihan ringkas | Penawaran, tiket, retur | Ya, kontak dikonfirmasi | – |
| Sales | Ya | Sesuai hak penjualan | Penawaran, inquiry | Ya | – |
| Penagihan | Ya | Tagihan penuh | Tindak lanjut | Ya | – |
| Manajer | Ya | Sesuai hak | Ditambah koreksi atribusi | Ya | – |
| Administrator | Ya | Tidak otomatis | – | – | Ya |

Hak akhir adalah **irisan** hak dokumen, izin nomor, dan cakupan nomor (K14). Baris CS berlaku untuk CS murni; CS yang merangkap Sales memakai gabungan kedua baris (K13). Menyembunyikan tombol di OmniCRM hanya kenyamanan; ClickERP selalu memeriksa ulang.

## 8. Menghentikan

- Per tindakan, per nomor, per aplikasi, atau semuanya, dari satu halaman di ClickERP.
- Rahasia bisa diganti tanpa henti layanan: dua rahasia berlaku selama masa peralihan.
- Memutus integrasi tidak menghapus riwayat di kedua sisi.
- Salinan database untuk uji otomatis kehilangan semua kunci.

## 9. Modul lama dan mendatang

| Modul ingin | Yang dilakukan |
|---|---|
| Mengirim WhatsApp | Tidak perlu apa-apa, atau daftarkan konteks |
| Tampil di riwayat hubungan | Daftarkan penyedia kejadian |
| Tampil di panel OmniCRM | Daftarkan kartu |
| Bisa dijalankan dari OmniCRM | Daftarkan tindakan |

OmniCRM tidak berubah saat modul ERP bertambah. Satu tes umum memeriksa semua pendaftaran: label lengkap, hak akses disebut, tidak ada bidang terlarang, maksimal lima isian wajib, dan bisa dijalankan dengan data contoh.

Kontrak hanya ditambah, tidak diubah. Perubahan yang merusak memakai versi baru, dan versi lama tetap berjalan minimal 6 bulan.
