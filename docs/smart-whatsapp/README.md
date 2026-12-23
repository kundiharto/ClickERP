# Smart WhatsApp Integration

Penghubung ClickERP dengan OmniCRM. Status: **Tahap 1, H1, dan kirim lewat kampanye sudah dibangun dan dipasang**, diuji dengan OmniCRM tiruan. Sambungan ke OmniCRM **belum** diisi di server harian, jadi belum ada pesan nyata yang terkirim.

## Intinya

- **Dari ClickERP**, pengguna mengirim penawaran dan faktur lewat WhatsApp dengan **Kirim WA**. Nomor, templat, dan isi pesannya sudah terisi, dan statusnya kembali ke dokumen.
- Nomor pengirim mengikuti tugasnya: nomor sales, CS, keuangan, HR, atau sistem. Hak kirim diperiksa dari tiga sisi sekaligus.
- Percakapan tetap di OmniCRM. Transaksi tetap di ClickERP. Keduanya saling menunjuk, tidak saling menyalin.
- **Kampanye** di Otomasi Pemasaran bisa mengirim WhatsApp, dengan Uji Coba sebagai bawaan, persetujuan promosi, dan batas harian.
- **Panel ERP di OmniCRM** ditunda ke Tahap 2 / H3 (K10).

Panduan pemakaian: [WhatsApp](../modul/penjualan-layanan.md#whatsapp) dan [Riwayat PJ](../modul/penjualan-layanan.md#riwayat-pj).

## Dokumen

| Berkas | Isi |
|---|---|
| [01. Audit OmniCRM](01-AUDIT-OMNICRM.md) | Keadaan sebelum pembangunan (catatan sejarah) |
| [02. Audit ClickERP dan Odoo](02-AUDIT-CLICKERP-DAN-ODOO.md) | Keadaan sebelum pembangunan (catatan sejarah) |
| [03. Matriks komunikasi](03-MATRIKS-KOMUNIKASI.md) | Pesan per modul, nomor pengirim, izin |
| [04. Arsitektur pesan](04-RANCANGAN-ARSITEKTUR.md) | Hak akses 3 sumbu, alur kirim, status, risiko |
| [05. Modul dan templat](05-DESAIN-MODUL-DAN-TEMPLATE.md) | Pemetaan tabel ke model, templat, audit, otomasi |
| [06. Antarmuka](06-UI-UX.md) | Layar Tahap 1 dan sketsa tahap berikutnya |
| [07. Roadmap](07-ROADMAP.md) | Tahap, status, kriteria selesai |
| [08. Kontak dan kepemilikan](08-KONTAK-DAN-KEPEMILIKAN.md) | Pengenalan kontak, atribusi, riwayat PJ |
| [09. Operasi dari OmniCRM](09-OPERASI-BISNIS-DARI-OMNICRM.md) | Tahap 2 / H3: data dan tindakan ERP untuk CS |
| [10. Integrasi lintas sistem](10-INTEGRASI-LINTAS-SISTEM.md) | Pemetaan pengguna, autentikasi, audit |
| [11. Kontrak OmniCRM](11-KONTRAK-OMNICRM.md) | Environment, endpoint, webhook, asumsi |

## Keputusan pemilik (K1–K15)

Tabel ini sumber kebenaran untuk semua dokumen di folder ini.

| No | Keputusan |
|---|---|
| **K1** | Tahap 1: kirim manual Penawaran dan Faktur, ditambah riwayat PJ (H1). Modul lain memakai registri yang sama |
| **K2** | OmniCRM boleh ditambah kemampuan, tanpa merusak yang ada |
| **K3** | Beberapa nomor bertipe: `sales_user`, `cs_shared`, `finance`, `hr`, `system_erp`. Setiap nomor punya jenis dokumen dan jenis pesan yang diizinkan. Nomor pribadi sales ditandai `personal_temp` dan wajib punya rencana migrasi |
| **K4** | Baileys untuk volume kecil. Cloud API wajib sebelum promosi massal rutin |
| **K5** | STOP dua tingkat: `marketing_opt_out` menahan promosi, `transactional_opt_out` (`hard_dnc`) menahan semua pesan ERP. Negosiasi aktif tidak tertahan hanya oleh STOP promosi |
| **K6** | Isi chat tidak masuk ClickERP. Cukup penanda dibalas, ringkasan maksimal satu kalimat, dan tautan percakapan |
| **K7** | Kirim massal hanya untuk pemegang izin `can_send_bulk`; promosi perlu persetujuan |
| **K8** | AI OmniCRM tidak membalas otomatis di nomor ERP dan sales; cukup menyarankan draf |
| **K9** | Alamat publik ClickERP dibaca dari `PUBLIC_BASE_URL` atau `CLICKERP_PUBLIC_URL` |
| **K10** | Panel ERP di OmniCRM ditunda ke Tahap 2 / H3; kontraknya disiapkan |
| **K11** | ClickERP menjadi sumber resmi deal dan pesanan pelanggan yang tertaut |
| **K12** | Koreksi pencatat pertama dan sumber lead hanya oleh Manajer Penjualan, dengan alasan; nilai lama tetap terlihat |
| **K13** | Peran **CS Ringkasan Terbatas** untuk CS murni. CS yang merangkap Sales tetap memegang hak Sales penuh |
| **K14** | Pengguna ClickERP dipetakan ke pengguna OmniCRM. Hak kirim = dokumen ∩ nomor ∩ cakupan nomor |
| **K15** | Delegasi cuti berbatas waktu. Log mencatat pengirim, pihak yang diwakili, dan nomor secara terpisah |

## Belum terbukti

- Pengiriman, status, dan STOP lewat WhatsApp nyata.
- Sambungan ke OmniCRM yang sebenarnya. Kontraknya sudah dicocokkan dengan dokumen di repo OmniCRM, tetapi perubahan di sana belum digabung.
- Lampiran PDF sampai di WhatsApp. Pembuat PDF sudah ada dan hasilnya sudah dilihat (Penawaran dan Faktur), tetapi pengirimannya baru diuji dengan OmniCRM tiruan.
