# 08. Kontak, Kepemilikan, dan Riwayat Hubungan

Kembali ke [ringkasan](README.md). Keputusan yang berlaku: [K1–K15](README.md#keputusan-pemilik-k1k15). Bagian 6 (H1) sudah dibangun; bagian 3–5 dan 8 rancangan H2. Bukti kode ada di [audit OmniCRM](01-AUDIT-OMNICRM.md) dan [audit ClickERP](02-AUDIT-CLICKERP-DAN-ODOO.md).

## 1. Prinsip

1. **Menautkan tidak sama dengan menggabungkan.** Mengenali bahwa sebuah nomor milik Budi boleh otomatis. Menyatukan dua catatan kontak selalu keputusan manusia.
2. **Setiap jenis data punya satu pemilik.** Aplikasi lain menampilkan atau mengusulkan perubahan.
3. **Tidak yakin berarti bertanya.** Beberapa kandidat ditampilkan, bukan dipilihkan.
4. **Pencatat pertama, sumber lead, dan PJ sekarang adalah tiga fakta berbeda.** Masing-masing disimpan terpisah.

## 2. Siapa memiliki data apa

| Data | Pemilik | Aplikasi lain |
|---|---|---|
| Nama resmi, perusahaan, jabatan, NPWP, alamat | ClickERP | OmniCRM menampilkan; perubahan di sana menjadi usulan |
| Nama profil WhatsApp | OmniCRM | Tidak pernah menimpa nama resmi |
| Nomor dan email utama | ClickERP, setelah kontak tertaut | Nomor baru dari chat menjadi usulan nomor tambahan |
| Identitas kanal (ID WhatsApp, akun media sosial) | OmniCRM | ClickERP menyimpan tautannya |
| Persetujuan dan STOP | OmniCRM | ClickERP menyimpan salinan; dua tingkat (K5) |
| Status lead, prospek, pelanggan, pemasok | ClickERP, dihitung dari transaksi | OmniCRM menampilkan |
| Pencatat pertama, sumber, PJ | ClickERP | OmniCRM menampilkan |
| Petugas percakapan | OmniCRM | ClickERP dapat mengusulkan |
| Transaksi | ClickERP | OmniCRM menampilkan data langsung |
| Isi percakapan | OmniCRM | ClickERP menyimpan referensi |
| Tag | Masing-masing | Hanya tag berawalan `ERP:` yang ditulis ClickERP |

Kontak yang hanya ada di OmniCRM tetap dimiliki OmniCRM sampai seseorang menautkannya atau membuatnya di ClickERP. Tidak semua orang yang mengirim chat perlu menjadi kontak ERP.

**Deal dan pesanan OmniCRM** tidak disinkronkan dengan peluang dan pesanan ClickERP. Untuk kontak yang tertaut, ClickERP menjadi satu-satunya sumber transaksi (keputusan K11).

## 3. Tautan identitas

Satu orang bisa punya beberapa nomor, dan satu nomor bisa dipakai beberapa orang. Karena itu tautan disimpan sebagai catatan tersendiri, bukan sebagai kolom di kontak.

| Bidang `clickerp.wa.identity` | Keterangan |
|---|---|
| Sambungan dan ID kontak OmniCRM | Unik bersama |
| Nomor atau pengenal kanal | Dinormalkan E.164 |
| Kontak **atau** lead | Lead tanpa kontak tetap bisa dikenali; tautan pindah saat lead menjadi kontak |
| Tingkat keyakinan | Lihat bagian 4 |
| Dipakai bersama | Nomor kantor, keluarga, atau resepsionis |
| Dikonfirmasi oleh, kapan, dengan cara apa | Jejak keputusan |

Di OmniCRM, ID tautan ditulis ke `external_id` dengan bentuk `clickerp:<kode basis data>:<uuid>`. Bidang itu sudah ada dan unik per workspace. Kode basis data mencegah salinan uji tertukar dengan produksi.

Nomor dan email tambahan memakai `partner.alias`, yang sudah mendukung jenis telepon dan email serta sudah diperiksa saat mencari duplikat. Tidak perlu tabel baru.

## 4. Pengenalan saat chat masuk

```mermaid
flowchart TD
  A[Chat masuk] --> B{external_id sudah tertaut?}
  B -->|Ya| P[Tampilkan profil]
  B -->|Belum| C[Normalkan nomor dan email]
  C --> D{Cocok di ClickERP?}
  D -->|Tepat satu, nomor tidak dipakai bersama| E[Tautkan sebagai Dikenali]
  D -->|Lebih dari satu| F[Tampilkan kandidat]
  D -->|Hanya nama atau perusahaan mirip| F
  D -->|Tidak ada| G[Tawarkan Buat kontak atau Buat lead]
  F -->|CS memilih| H[Dikonfirmasi]
  E -->|CS atau pelanggan memastikan| H
  E --> P
  H --> P
```

| Tingkat | Arti | Yang boleh ditampilkan ke CS |
|---|---|---|
| Tidak dikenal | Tidak ada kecocokan | Tombol buat kontak atau lead |
| Kandidat | Belum pasti | Nama, perusahaan, alasan kecocokan. Tanpa transaksi |
| Dikenali | Nomor cocok dengan tepat satu kontak | Profil, PJ, dan daftar transaksi sesuai hak CS |
| Dikonfirmasi | Dipastikan CS atau pelanggan | Ditambah pengiriman dokumen dan tindakan |

"Dikenali" sengaja tidak cukup untuk mengirim dokumen ke nomor yang belum tercatat di kontak itu. Nomor bisa berpindah pemilik. Kontak yang diam lebih dari 12 bulan turun kembali menjadi *Dikenali*.

Pencocokan memakai `evaluate_incoming_partner()` yang sudah ada. Fungsi itu mengembalikan kandidat dan alasannya, termasuk kecocokan alias. Pada Tahap 1, `contacts/lookup` OmniCRM melaporkan bila satu nomor cocok dengan beberapa kontak, dan ClickERP menahan pesan sampai pengguna memilih. **Endpoint upsert tidak dipakai**, karena mengambil kontak tertua.

## 5. Sinkronisasi dua arah

| Kejadian | Yang dilakukan |
|---|---|
| Kontak dibuat di ClickERP | Tidak langsung dikirim. Dibuat di OmniCRM saat pertama kali dihubungi, atau saat dipilih |
| Kontak tertaut berubah di ClickERP | Bidang milik ClickERP dikirim ke OmniCRM |
| Kontak baru muncul dari chat | Dicocokkan seperti bagian 4 |
| Nama, nomor, atau email diubah di OmniCRM | Menjadi usulan di antrean tinjau ClickERP |
| Bidang kosong di ClickERP, terisi di OmniCRM | Diusulkan dengan satu klik terima |
| Kontak digabung di OmniCRM | Tautan pindah ke kontak yang tersisa. Bila keduanya tertaut ke orang berbeda, masuk antrean tinjau |
| Kontak digabung di ClickERP | Tautan dan `external_id` diperbarui mengikuti `merged_into_id` |
| Kontak dihapus atau dianonimkan | Tautan diputus; tidak menghapus di aplikasi lain secara otomatis |

Seluruh buku alamat sengaja tidak disalin. Itu menggandakan data pribadi tanpa kegunaan dan menambah pekerjaan rekonsiliasi.

**Mencegah putaran.** Setiap tautan menyimpan sidik isi terakhir yang dikirim. Peristiwa `contact.updated` dengan sidik yang sama diabaikan.

**Konflik.** Nilai dibandingkan dengan salinan terakhir yang sama di kedua sisi. Bila hanya satu sisi berubah, perubahan itu diikuti sesuai pemiliknya. Bila keduanya berubah, manusia memilih.

**Bila webhook terlewat.** Webhook yang gagal bisa dikirim ulang dari OmniCRM. Selain itu ClickERP memeriksa kontak tertaut secara bertahap setiap malam.

## 6. Kepemilikan dan atribusi

| Fakta | Disimpan | Bisa berubah? |
|---|---|---|
| **Pencatat pertama** | `first_touch_user_id` | Terkunci. Koreksi hanya Manajer Penjualan dengan alasan; nilai lama tetap terlihat (K12) |
| **Sumber lead asli** | `source_id` pada prospek, `lead_source_id` pada kontak | Terkunci setelah terisi. Koreksi sama seperti di atas (K12) |
| **Pemprospek pertama** (belum dibangun) | Orang yang pertama melakukan tindak lanjut nyata: aktivitas selesai, penawaran, atau pesan terkirim | Tidak |
| **PJ akun sekarang** | `res.partner.user_id` milik Odoo | Ya, setiap perubahan tercatat |
| **Sales dan marketing yang ditugaskan** | Per peran | Ya, tercatat |
| **Riwayat pergantian** | `clickerp.ownership.history`: PJ lama dan baru, pengubah, alasan, waktu | Hanya bertambah; administrator pun tidak bisa mengubah |
| **Status hubungan** (belum dibangun) | Dihitung: lead, prospek, pelanggan, pelanggan lama, pemasok | Otomatis |

Atribusi melekat pada **perusahaan** bila kontak berada di bawah perusahaan, dan pada orangnya bila berdiri sendiri. Kontak orang bisa punya PJ berbeda dari perusahaannya.

**Mengapa perlu tabel sendiri.** Di Odoo 20, riwayat perubahan bernilai terstruktur ada di modul `mail_tracking`, yang belum terpasang. Tanpa modul itu, pergantian PJ hanya tertulis sebagai kalimat di chatter dan tidak bisa dihitung. Memasangnya pun tidak cukup: model itu hanya terbuka bagi administrator sistem dan ikut terhapus bersama pesannya.

**Mengapa sekarang waktu yang tepat.** Database berisi 22 kontak dan belum ada lead. Pencatatan yang dimulai sekarang akan lengkap; yang dimulai nanti harus menebak. Data lama diisi dari pembuat catatan dan diberi tanda *Perkiraan*.

### Contoh

1. 3 Maret: Marketing A mencatat PT Maju Jaya di pameran. Pencatat pertama: A. Sumber: Pameran.
2. 10 Maret: A menelepon dan aktivitasnya selesai. Pemprospek pertama: A.
3. 1 Juni: akun dipindahkan ke Sales B karena pembagian wilayah. PJ sekarang: B. Riwayat A tertutup dengan alasannya.
4. 23 Desember: Budi dari PT Maju Jaya mengirim WhatsApp. CS melihat: *Pelanggan · PJ: B · Pertama dicatat dan diprospek oleh A (pameran, Maret)*.

CS tahu harus menghubungi B, dan jasa A tetap tercatat.

## 7. Penugasan dan eskalasi

Urutan saran petugas saat pelanggan yang dikenal menghubungi:

1. Petugas yang sedang menangani percakapan.
2. Sales pada penawaran atau pesanan yang sedang berjalan.
3. Petugas tiket, bila ada tiket terbuka.
4. PJ akun.
5. Cadangan PJ, bila PJ cuti (`hr_holidays`) atau nonaktif.
6. Pimpinan tim, lalu aturan pembagian OmniCRM.

ClickERP **mengusulkan**. Percakapan yang sudah ditangani seseorang tidak pernah direbut. Penugasan otomatis bisa diaktifkan per nomor setelah pemetaan pengguna selesai (dokumen [10](10-INTEGRASI-LINTAS-SISTEM.md)).

OmniCRM sudah punya pembagiannya sendiri: petugas terakhir, keahlian, lalu bergilir. PJ akun belum menjadi pertimbangan di sana. Hanya satu aplikasi yang boleh memutuskan untuk satu nomor, supaya tidak saling menimpa.

**Eskalasi.** Bila PJ tidak merespons dalam batas waktu, CS melihat nama cadangan dan pimpinan tim. Batas waktu mengikuti SLA OmniCRM yang sudah ada.

## 8. Riwayat hubungan terpadu

Satu garis waktu per kontak dan perusahaan, dapat disaring menurut jenis dan orang.

| Kejadian | Diambil dari |
|---|---|
| Kontak dibuat, pertama diprospek, PJ berganti | Atribusi |
| Aktivitas dan rapat | Aktivitas, kalender |
| Penawaran dibuat, disetujui; pesanan | `sale.order` |
| Invoice terbit, dibayar | `account.move` |
| Pengiriman, retur | `stock.picking` |
| Inquiry dan minat produk | `pi.inquiry` |
| Komplain | `clickerp.helpdesk.ticket` |
| WhatsApp terkirim dan statusnya | `clickerp.wa.dispatch.log` |
| Pelanggan membalas | Waktu dan tautan saja, tanpa isi |

Setiap baris memuat waktu, sumber, pelaku, dan tautan ke dokumennya. Baris **dihitung saat dibuka**, tidak disalin ke tabel riwayat, sehingga selalu sama dengan dokumen asli dan mengikuti hak baca pengguna.

Modul baru mendaftarkan penyedia kejadiannya sendiri dengan pola registri yang sama seperti konteks pesan:

```python
@timeline_provider('sale.order', label='Penjualan')
def sale_events(env, partners, since, limit): ...
```

## 9. Privasi

- CS yang tidak berhak atas suatu modul tidak melihat kejadiannya, bukan melihatnya dengan angka disembunyikan.
- Catatan penting yang tampil di OmniCRM adalah bidang khusus. Catatan internal lama tidak dibuka otomatis.
- Permintaan penghapusan data dijalankan di kedua aplikasi dari satu daftar periksa.
- Atribusi dipakai untuk koordinasi. Bila akan dipakai menghitung komisi, aturannya ditetapkan lebih dulu oleh pemilik.
