# 09. Operasi Bisnis dari OmniCRM

Kembali ke [ringkasan](README.md). Data dan tindakan ERP untuk CS tanpa meninggalkan percakapan. Keputusan yang berlaku: [K1–K15](README.md#keputusan-pemilik-k1k15).

> **Ditunda ke Tahap 2 / H3 (K10).** Yang sudah ada hanya peran CS Ringkasan Terbatas di ClickERP dan [kontrak datanya](11-KONTRAK-OMNICRM.md#6-kontrak-tahap-2--h3-belum-diaktifkan).

## 1. Keputusan yang perlu disadari

OmniCRM pernah punya integrasi Odoo, ringkasan bisnis, dan pusat persetujuan. Ketiganya **dihapus atas keputusan pemilik pada 16 Desember 2026** (ADR-0045). Permintaan ini membawa kembali sebagian fungsinya.

Rancangan ini tidak menghidupkan kode lama. Perbedaannya:

| Dulu | Sekarang |
|---|---|
| OmniCRM mengenal Odoo dan menyalin datanya | OmniCRM hanya mengenal "aplikasi terhubung" yang umum |
| Data ERP disimpan di OmniCRM | Data diambil langsung saat dibutuhkan |
| Persetujuan ERP diputuskan di OmniCRM | Persetujuan tetap di ClickERP |

Arah ini perlu dicatat sebagai keputusan baru di OmniCRM (K10).

## 2. Pendekatan tampilan

| Pilihan | Kelebihan | Kekurangan |
|---|---|---|
| **A. Panel aplikasi terhubung yang umum.** ClickERP mengirim susunan kartu dan tindakan; OmniCRM menggambarnya | Menyatu dengan inbox; modul ERP baru tidak mengubah OmniCRM | Perlu satu fitur baru di OmniCRM |
| B. Halaman ClickERP di dalam bingkai | Cepat | Perlu masuk dua kali, cookie pihak ketiga sering diblokir, tampilan asing di ponsel |
| C. Layar khusus invoice, pesanan, dan lainnya di OmniCRM | Paling leluasa | Terpaku pada modul tertentu; setiap modul baru butuh perubahan dua aplikasi |

**Rekomendasi: A.** Pilihan C bertentangan dengan permintaan agar tidak terpaku pada beberapa modul.

### Yang bisa berjalan tanpa mengubah OmniCRM

API OmniCRM sekarang sudah cukup untuk manfaat awal:

- Saat percakapan baru dibuat, ClickERP menulis **catatan internal**: siapa pelanggan ini, statusnya, PJ-nya, dan tautan ke ClickERP. Pelanggan tidak melihatnya.
- Bidang kustom *Status ERP*, *PJ*, dan *Tautan ERP* diisi, sehingga tetap terlihat di profil kontak.

Catatan itu tidak memuat nilai transaksi, karena semua orang yang bisa membuka percakapan akan melihatnya.

## 3. Data yang bisa dilihat

| Kartu | Isi | Hak ClickERP yang diperiksa |
|---|---|---|
| Profil | Nama, perusahaan, status, PJ, atribusi, catatan penting | Kontak |
| Penawaran dan pesanan | Nomor, tanggal, total, status, masa berlaku | Penjualan |
| Tagihan | Nomor, total, sisa, jatuh tempo, status bayar | Akuntansi |
| Produksi | Status perintah produksi untuk pesanan pelanggan itu | Manufaktur |
| Pengiriman | Status, jadwal, sebagian atau lengkap | Inventori |
| Persediaan | Tersedia, terbatas, habis. Jumlah persis hanya bagi yang berhak | Inventori |
| Pembelian | Hanya bila kontak adalah pemasok | Pembelian |
| Tiket | Nomor, tahap, petugas | Helpdesk |
| Dokumen | Berkas yang ditandai boleh dibagikan | Sesuai dokumen |

Harga beli, margin, biaya, gaji, dan NIK tidak pernah keluar lewat jalur ini, apa pun hak penggunanya.

**Peran CS.** Peran *Agen Layanan Pelanggan* sebelumnya hanya mencakup Helpdesk, proyek, jadwal, dan kontak. Ia tidak bisa membaca faktur (dan itu diuji), dan tidak punya hak Penjualan. Celah itu ditutup grup **CS Ringkasan Terbatas**: nomor, total, sisa, jatuh tempo, dan status saja. CS yang merangkap Sales tetap memegang hak Sales penuh (K13).

## 4. Tindakan

| Tindakan | Yang terjadi di ClickERP | Batas |
|---|---|---|
| Buat draf penawaran | `sale.order` berstatus draf, sumber "WhatsApp" | Harga dan diskon mengikuti aturan yang ada |
| Minta pesanan | Penawaran yang disetujui diajukan ke sales untuk dikonfirmasi | CS tidak mengonfirmasi, kecuali berhak |
| Minta invoice | Aktivitas untuk bagian keuangan pada pesanan itu | CS tidak menerbitkan |
| Buat tiket komplain | `clickerp.helpdesk.ticket` dengan tautan percakapan | – |
| Ajukan retur | Tiket berjenis Retur dengan pesanan dan barangnya | Gudang yang membuat retur stok |
| Catat inquiry | `pi.inquiry` dengan kanal WhatsApp | – |
| Tindak lanjut | Aktivitas dengan tenggat dan petugas | – |
| Kirim dokumen | Pesan melalui mesin templat yang sama | Kontak *Dikonfirmasi* |
| Minta persetujuan | `clickerp.approval.request` | Keputusan diambil di ClickERP |
| Buat kontak atau lead | Lewat pemeriksaan duplikat | Kandidat ditampilkan dulu |

Setiap tindakan **membuat atau mengubah data di ClickERP**. OmniCRM hanya menyimpan referensi hasilnya. Karena itu resep `POST /orders` di dokumentasi OmniCRM, yang menyalin pesanan ERP ke tabel pesanan OmniCRM, tidak dipakai.

Tindakan yang tidak disediakan: mengonfirmasi pembayaran, menerbitkan atau membatalkan faktur, mengubah harga di luar aturan, menyetujui permintaan, dan menghapus.

### Alur satu tindakan

```mermaid
sequenceDiagram
  actor C as CS di OmniCRM
  participant O as Server OmniCRM
  participant E as ClickERP
  C->>O: Buat draf penawaran
  O->>E: Pratinjau + identitas CS
  E->>E: Cek tautan pengguna, hak, tingkat kontak
  E-->>O: Isian, nilai, peringatan
  O-->>C: Tampilkan untuk diperiksa
  C->>O: Setuju
  O->>E: Jalankan + kunci idempotensi
  E->>E: Validasi, simpan, catat audit
  E-->>O: S00042, status Draf, tautan
  O-->>C: Kartu hasil di percakapan
```

### Mendaftarkan tindakan

```python
@connect_action('sale.quote.draft', label='Buat draf penawaran', context='contact')
class DraftQuote(ConnectAction):
    group = 'clickerp_connect.group_draft_quote'
    min_identity = 'recognized'
    fields = [...]              # maksimal 5 wajib
    def preview(self, ctx, values): ...
    def execute(self, ctx, values): ...
```

Kode berjalan sebagai pengguna ClickERP yang tertaut, bukan superuser. Aturan perusahaan, validasi, dan gerbang persetujuan yang sudah ada tetap berlaku. Pola ini sejalan dengan daftar metode yang diizinkan pada asisten AI ClickERP, tetapi daftarnya terpisah.

## 5. WhatsApp yang mengenal transaksi

Dari kartu invoice di percakapan, CS bisa:

1. Melihat rincian dan sisa tagihan saat itu juga.
2. Mengirim invoice, tautan, atau pengingat dengan templat yang disarankan.
3. Melihat status bayar dan riwayat pengingat sebelumnya.

Sebelum mengirim, sistem memeriksa:

| Pemeriksaan | Bila gagal |
|---|---|
| Dokumen milik kontak atau perusahaannya | Ditolak |
| Penerima *Dikonfirmasi*, dan nomornya tercatat di kontak | Minta konfirmasi dulu |
| Status terbaru masih sesuai pesan, misalnya belum lunas | Sarankan templat lain |
| STOP dua tingkat mengizinkan jenis pesannya (K5) | Ditolak |
| Pengingat yang sama belum dikirim hari itu | Peringatan |

Pesan yang dikirim dari OmniCRM melalui jalur ini tetap tercatat di dokumen ClickERP, sama seperti yang dikirim dari ClickERP. Bila CS mengetik sendiri di kotak chat, ClickERP tidak mengetahuinya.

Tautan memakai token dokumen yang sudah ada. Siapa pun yang memegangnya bisa membuka dokumen, jadi tautan yang bisa dicabut dan kedaluwarsa disiapkan pada Tahap 6.

## 6. Bila ClickERP tidak tersedia

Percakapan tetap berjalan. Panel menampilkan "Data ERP belum bisa dimuat" dan waktu percobaan terakhir, tanpa menampilkan data lama seolah-olah terbaru. Batas tunggu 5 detik. Tindakan yang hasilnya tidak pasti diperiksa dengan kunci yang sama, tidak dijalankan ulang begitu saja.
