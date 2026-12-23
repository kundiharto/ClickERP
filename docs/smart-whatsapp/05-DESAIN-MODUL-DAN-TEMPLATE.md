# 05. Desain Modul, Smart Template, dan Jejak Audit

Kembali ke [ringkasan](README.md). Keputusan yang berlaku: [K1–K15](README.md#keputusan-pemilik-k1k15).

## 1. Susunan modul

| Modul | Isi | Status |
|---|---|---|
| `clickerp_wa_hub` | Izin, templat, jendela kirim, antrean, webhook, log, ringkasan CS. Adaptor Penawaran dan Faktur sudah di dalamnya | Tahap 1 |
| `clickerp_ownership` | Riwayat PJ, pencatat pertama, sumber lead. Tidak memerlukan WhatsApp | H1 |
| `clickerp_roles` | Menghubungkan peran ClickERP dengan kedua modul | Diperluas |
| `clickerp_connect` | API panel ERP di OmniCRM | Tahap 2 / H3 |

Rancangan awal memecah mesin menjadi beberapa modul jembatan. Untuk Tahap 1 cukup satu modul, karena Penjualan dan Akuntansi selalu terpasang di ClickERP.

## 2. Pemetaan nama tabel ke model

Nama tabel pada tugas mengikuti gaya SQL. Di Odoo, nama itu menjadi model berikut.

| Nama pada tugas | Model ClickERP | Penyesuaian |
|---|---|---|
| `wa_user_mappings` | `clickerp.wa.user.mapping` | `omnicrm_user_id` → `omni_user_id` |
| `wa_inboxes` | `clickerp.wa.inbox` | `allowed_res_models_json` → relasi `binding_ids`; `allowed_message_types_json` → tiga saklar `allow_*`; `business_hours_json` → jam buka, jam tutup, Sabtu, Minggu |
| `wa_inbox_permissions` | `clickerp.wa.inbox.permission` | `allowed_doc_types_json` → `allowed_binding_ids`; `granted_by` → `granted_by_id` |
| `wa_model_bindings` | `clickerp.wa.model.binding` | Bawaan `dry_run` |
| `wa_templates` | `clickerp.wa.template` | Varian nada: `body`, `body_formal`, `body_brief` |
| `wa_dispatch_logs` | `clickerp.wa.dispatch.log` | Lihat di bawah |
| `wa_outbox_events` | `clickerp.wa.outbox.event` | |
| `wa_webhook_events` | `clickerp.wa.webhook.event` | |
| `wa_contact_preferences` | `clickerp.wa.contact.preference` | |
| `wa_trackable_links`, `wa_link_events` | `clickerp.wa.trackable.link`, `clickerp.wa.link.event` | Hanya hash token yang disimpan |
| `ownership_history` | `clickerp.ownership.history` | |
| `wa.delete_dispatch_log` | Grup *WhatsApp: Hapus Log Pesan* | |

Bidang JSON diganti relasi supaya admin mengisinya dengan memilih, bukan mengetik JSON, dan supaya nilainya divalidasi.

**Arti "immutable dengan soft-delete".** Isi, penerima, pengirim, pihak yang diwakili, nomor, dan lampiran pada log tidak bisa diubah siapa pun. Yang boleh berubah hanya status pengiriman dari sistem. Menghapus berarti menyembunyikan baris beserta nama penghapus dan alasannya; barisnya tetap ada di database.

Permintaan penghapusan data pribadi memakai tindakan terpisah yang mengganti isi dengan penanda dan mencatat pelakunya.

## 3. Mendaftarkan modul

**Tanpa kode.** Model yang punya kontak atau nomor memakai adaptor umum dan templat *Umum*. Admin membuka **WhatsApp ▸ Konfigurasi ▸ Mode Kirim per Dokumen ▸ Baru**, memilih dokumennya dari daftar, dan memilih nomor yang boleh mengirim. Menu *Kirim WhatsApp* langsung muncul di tombol Tindakan dokumen itu.

- Dokumen baru selalu mulai dari `dry_run`. Mode lain dipilih setelah disimpan.
- Data SDM, data sistem, biaya, margin, dan persetujuan tidak muncul di daftar dan ditolak di server, termasuk lewat *Dokumen Lain*.
- Tanpa nomor pengirim, layar kirim menjelaskan bahwa belum ada nomor yang boleh dipakai untuk dokumen itu.

**Sourcing.** Penawaran Pemasok (`pi.supplier.quotation`) terdaftar sendiri bila modulnya terpasang, dengan pemasok sebagai penerima. Variabelnya hanya nama, nomor penawaran pemasok, barang, dan masa berlaku. Harga, biaya mendarat, margin, dan pemasok lain tidak tersedia sebagai variabel.

**Dengan kode.** Modul mewarisi `clickerp.wa.mixin` untuk tombol dan lencana, lalu menambah fakta dan variabelnya di `clickerp.wa.adapter`.

`auto_enabled` (**Manual + Otomatis**) mengizinkan kampanye mengirim sungguhan. Pada mode lain, langkah kampanye hanya mencatat uji coba. Lihat bagian 5.

## 4. Smart Template

### Variabel

Bentuknya `{{nomor}}`. Hanya variabel dari adaptor yang dikenal. Tidak ada ekspresi, pemanggilan fungsi, atau akses bidang bebas, sehingga pembuat templat tidak bisa mengambil data di luar daftar.

| Aturan | Penjelasan |
|---|---|
| Hak baca | Nilai diambil sebagai pengirim. Bila tidak berhak, pengiriman ditolak dengan nama variabelnya |
| Bidang terlarang | Gaji, biaya, margin, NIK, NPWP, rekening, dan token ditolak saat pendaftaran |
| Nilai kosong | Pengiriman ditahan, kecuali ada nilai cadangan: bidang *Nilai cadangan* pada templat |
| Format | Rupiah, tanggal, dan jam mengikuti bahasa serta zona waktu perusahaan |
| Sapaan | `{{nama}}` memakai nama kontak; bila kosong dipakai nilai cadangan, bawaannya "Bapak/Ibu". `{{sapaan}}` dengan gelar dari kontak: **tahap lanjut** |
| Isi dari pelanggan | Dimasukkan sebagai teks; tanda `{{` di dalamnya tidak diproses |
| Panjang | Maksimal 4.096 karakter setelah dirender |

`mail.render.mixin` tidak dipakai karena dirancang untuk HTML dan ekspresi yang jauh lebih luas.

### Pustaka

- Dikelompokkan menurut **modul**, lalu **fungsi**: Penawaran, Konfirmasi, Pengingat, Tagihan, Pembayaran, Undangan, Status, Permintaan dokumen, Ucapan.
- Tindakan yang ada: buat, ubah, gandakan, arsipkan. Perubahan isi tercatat di riwayat templat, dan isi yang sudah terkirim tersimpan di log pesan.
- Pembaruan modul tidak menghapus perubahan pengguna.
- **Tahap lanjut, belum ada:** versi templat, favorit, pengelompokan menurut fungsi, dan saringan bahasa.

### Rekomendasi sadar konteks

Aturan yang bisa dijelaskan, bukan AI. **Yang sudah ada:** status dokumen, stok, jatuh tempo, peran penerima, jalur nomor, dan STOP. Baris lain di kedua tabel berikut adalah rancangan **tahap lanjut**.

| Yang dilihat | Pengaruhnya |
|---|---|
| Modul dan status dokumen | Menentukan templat yang layak |
| Langkah berikut di alur kerja | Menaikkan pesan yang mendorong langkah itu |
| Riwayat kirim | Menyembunyikan yang baru dikirim, menawarkan lanjutan |
| Percakapan terakhir | Bila pelanggan baru membalas, sarankan buka percakapan dulu |
| Status hubungan | Pelanggan baru mendapat pengantar; pelanggan lama langsung ke isi |
| Keluhan terbuka | Pengingat bayar dan promosi diturunkan dengan peringatan |
| Penerima dan persetujuannya | Menghapus templat promosi bila belum setuju |
| Hak pengguna | Templat dengan data yang tidak boleh dibaca tidak ditawarkan |

Sarannya bisa berupa **tidak mengirim**, misalnya "Pelanggan ini punya komplain terbuka. Hubungi Rina dulu.".

| Konteks | Saran pertama | Alasan yang tampil |
|---|---|---|
| Penawaran belum dikirim | Penawaran harga | "Belum pernah dikirim" |
| Terkirim, berakhir ≤3 hari | Pengingat masa berlaku | "Berlaku 2 hari lagi" |
| Pesanan dikonfirmasi | Konfirmasi pesanan | "Baru dikonfirmasi" |
| Faktur belum jatuh tempo | Kirim invoice | "Belum pernah dikirim" |
| Faktur terlambat | Pengingat pembayaran | "Terlambat 5 hari" |
| Faktur lunas | Pembayaran diterima | "Lunas hari ini" |
| Lamaran dengan rapat mendatang | Undangan wawancara | "Wawancara besok 10.00" |

Urutan yang dirancang untuk tahap lanjut: cocok dengan status dokumen, belum dikirim dalam 7 hari, lalu paling sering dipakai pengguna. Templat yang baru saja dikirim diturunkan dan diberi peringatan "Sudah dikirim kemarin".

AI dapat membantu **merapikan nada atau memendekkan** teks lewat `clickerp.ai.service`, pada tahap lanjut. AI tidak pernah mengirim sendiri, dan nilai variabel diganti penanda sebelum dikirim ke penyedia AI.

### Templat bawaan Tahap 1

| Dokumen | Templat | Tampil saat |
|---|---|---|
| Penawaran | Barang Siap | Semua barang tersedia |
| Penawaran | Barang Indent | Ada barang yang harus dipesan dulu |
| Faktur | Menjelang Jatuh Tempo (H-3) | Belum lunas, mendekati jatuh tempo |
| Faktur | Jatuh Tempo Hari Ini (H+0) | Jatuh tempo hari ini |
| Faktur | Lewat Jatuh Tempo (H+7) | Terlambat |
| Faktur | Lunas | Sudah dibayar |
| Semua | Umum | Tidak ada yang lebih cocok |

Setiap templat punya tiga nada: Ramah, Resmi, Singkat. Urutannya dihitung dari fakta dokumen, tanpa AI. Bila faktanya kurang, layar menampilkan **Perlu dicek**.

## 5. Kirim otomatis lewat kampanye (`clickerp_wa_marketing`)

Otomasi memakai alur di **Otomasi Pemasaran**, bukan mesin baru. Modul jembatan ini terpasang sendiri bila WhatsApp dan Otomasi Pemasaran sama-sama ada. Keduanya tetap berjalan tanpa jembatan.

Langkah **Kirim WhatsApp** memakai penentu izin, templat, antrean, dan log yang sama dengan kirim manual.

| Mode kampanye | Yang terjadi |
|---|---|
| **Uji Coba** (bawaan) | Pesan dicatat, tidak dikirim |
| **Menunggu Persetujuan** | Hanya promosi. Pesan ditahan sampai Pengelola WhatsApp menyetujui |
| **Kirim Sungguhan** | Terkirim atas nama penanggung jawab kampanye |

Pesan baru terkirim bila kampanye **Kirim Sungguhan** dan jenis dokumennya bermode **Manual + Otomatis**.

**Siapa yang berhak**

- Hanya penanggung jawab kampanye yang bisa mengaktifkan. Ia perlu `can_send_bulk` pada nomornya (K7). Bila penanggung jawab diganti, mode kembali ke Uji Coba.
- Promosi disetujui Pengelola WhatsApp lain. Menyetujui sendiri hanya bisa bila ia satu-satunya pengelola. Mengubah isi, penerima, atau nomor berarti meminta persetujuan lagi.

**Diperiksa saat langkah berjalan, lalu sekali lagi tepat sebelum pesan keluar**

- Izin pengirim, STOP, dan status kampanye.
- Filter kampanye dan keadaan dokumen. Faktur yang sudah lunas membatalkan pengingatnya.
- Faktur lewat jatuh tempo tidak ditagih dari sini bila **Tindak Lanjut Piutang** otomatis aktif untuk pelanggan itu.

**Batas per nomor** (WhatsApp ▸ Konfigurasi ▸ Nomor WhatsApp)

| Pengaturan | Bawaan | Batas WhatsApp Biasa |
|---|---|---|
| Pesan otomatis per hari | 50 | paling banyak 200 |
| Promosi per hari | 20 | bagian dari jatah harian |
| Jeda antarpesan | 60 detik | paling sedikit 20 detik |

Pesan otomatis selalu mengikuti jam kerja nomor, dan satu penerima mendapat paling banyak satu per hari. Kelebihannya dilanjutkan hari kerja berikutnya, atau dibatalkan setelah **Batal Setelah (hari)**.

**Pengaman lain**

- Satu peserta dan satu langkah menghasilkan satu pesan, walau pekerjaan terjadwal berjalan dua kali.
- **Kendali Kirim Otomatis** menghentikan semua kampanye sekaligus. Pesan yang antre ditahan, tidak hilang.
- Lima kegagalan berturut-turut menghentikan kampanye dan memberi tahu penanggung jawabnya.

**Kejadian sebagai syarat.** Terkirim, Dibuka (dibaca), Diklik (tautan dibuka orang), Dibalas, dan Bounce (gagal) bisa dipakai di Pemisahan If/Else dan Jeda Kondisi, dan tampil di statistik kampanye.

**Belum ada:** persetujuan per pesan, saran di dokumen, dan pemicu dari Workflow Studio.

## 6. Penerima dan STOP (K5)

1. Nomor diambil dari kontak dokumen dan dinormalkan ke E.164. Nomor yang tidak sah menahan pengiriman.
2. Beberapa kontak dengan nomor sama selalu ditanyakan kepada pengguna.

| Keadaan penerima | Promosi | Negosiasi | Transaksional |
|---|---|---|---|
| Tidak ada STOP | Boleh | Boleh | Boleh |
| `marketing_opt_out` | **Ditahan** | Boleh | Boleh |
| `transactional_opt_out` (`hard_dnc`) | **Ditahan** | **Ditahan** | **Ditahan** |

OmniCRM memeriksa hal yang sama sekali lagi, termasuk persetujuan promosi.

## 7. Jejak audit (K15)

| Yang dicatat | Bidang log |
|---|---|
| Siapa yang menekan Kirim | `sent_by_user_id` |
| PJ yang diwakili, bila berbeda | `on_behalf_of_user_id` |
| Nomor yang dipakai | `sent_via_inbox_id` |
| Isi yang benar-benar dikirim | `rendered_body_snapshot`, ditambah tanda bila diubah manual |
| Lampiran | `attachments_snapshot_json` dengan SHA-256 |
| Waktu setiap status | `sent_at`, `delivered_at`, `read_at`, `replied_at`, `failed_at` |
| Balasan | Penanda, satu kalimat ringkas, tautan percakapan (K6) |

Chatter mendapat satu baris ringkas per kejadian penting.

## 8. Hak akses

| Grup | Boleh | Diberikan lewat |
|---|---|---|
| Pengguna internal | Mengirim bila lolos 3 sumbu; melihat riwayat dokumen yang bisa dibacanya | Izin nomor |
| **CS Ringkasan Terbatas** (K13) | Melihat nomor, total, sisa, jatuh tempo, status. Tidak membuka dokumennya | Peran Agen Layanan Pelanggan |
| Manajer Penjualan | Memberi delegasi nomor timnya | Grup Penjualan |
| **Pengelola WhatsApp** | Nomor, pemetaan, izin, templat, log | Peran Administrator ClickERP |
| **Hapus Log Pesan** | Menyembunyikan log dengan alasan | Peran Administrator ClickERP |

Hak Odoo bersifat gabungan: pengguna CS + Sales memegang hak Sales penuh ditambah ringkasan CS. Tidak ada peran yang mengurangi hak peran lain.

## 9. Pengaturan

Aplikasi **WhatsApp**: Log Pesan, Ringkasan Dokumen, Delegasi, Permintaan STOP, dan Konfigurasi (nomor, pemetaan pengguna, izin nomor, mode per dokumen, templat). Alamat dan rahasia diatur lewat [environment](11-KONTRAK-OMNICRM.md#1-environment-server).

## 10. Standar proyek

- **Zero-Friction**: jendela kirim punya empat isian (penerima, akun, templat, pesan), semuanya sudah terisi. Kiriman biasa selesai dalam dua klik.
- **Panduan pengguna**: panduan per status, layar kosong yang menjelaskan langkah pertama, `help=` pada bidang penting, dan galat yang menyebut cara memperbaiki.
- **Desain**: hanya token `--ck-*`, terang dan gelap.
- **Tes**: tes penghubung di `clickerp_roles/tests`, termasuk satu tes ujung ke ujung.
