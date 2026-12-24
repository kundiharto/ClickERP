# Cetak biru: Insights menjadi pusat tindakan

[← Insights](README.md) · [Rujukan teknis](TEKNIS.md)

**Status:** disetujui 24 Desember 2026, termasuk ketiga usulan di bagian 8. Rilis 1 sudah dipasang, dan rancangan Rilis 2 ada di [halaman terpisah](CETAK_BIRU_RILIS_2.md); keadaannya ada di [Rujukan teknis](TEKNIS.md#6-registri-tindakan). Diaudit pada `268f432`, 24 Desember 2026.

## 1. Tujuan

Setiap rekomendasi bisa diselesaikan dari tempatnya muncul, dan statusnya selalu jujur: "berhasil" hanya bila sistem pemilik datanya mengonfirmasi.

**Bukan tujuan:** membangun ulang Insights, membuat mesin otomasi, persetujuan, atau riwayat percakapan kedua, dan menjalankan apa pun tanpa manusia.

**Dianggap gagal bila:** pengguna harus mengeklik lebih banyak dari sekarang, ada tombol yang tidak bekerja, atau layar menyebut pesan terkirim padahal belum.

## 2. Hasil audit

### Sudah berfungsi dan dipertahankan

| Bagian | Yang ada |
|---|---|
| Deteksi | 56 aturan ringkasan, 22 aturan per dokumen berversi, pemicu peristiwa dan jadwal |
| Penjelasan | Dampak, penyebab (fakta, dugaan, prediksi), bukti, prioritas, urgensi, penanggung jawab |
| Tindakan | 7 penangan: buka, aktivitas, alihkan, eskalasi, pesan, minta persetujuan, tombol dokumen |
| Gerbang eksekusi | Hanya penerima, isian bertipe, kondisi dan izin diperiksa ulang, savepoint, kunci anti-ganda, tindakan sensitif lewat Persetujuan, catatan yang tidak bisa diubah |
| Status rekomendasi | Ketujuh status yang dibutuhkan: baru, dilihat, ditindaklanjuti, diabaikan, selesai, ditunda, kedaluwarsa |
| AI | Hanya menjelaskan. Jawaban yang memuat angka di luar bukti ditolak, dan semua model Insights tertutup bagi penulisan AI |

### Tersedia tetapi belum dimanfaatkan

- Penawaran: **Buat Revisi**, pengajuan diskon, dan pengajuan syarat khusus.
- Piutang: layar kirim pengingat dan templat WhatsApp menurut hari jatuh tempo.
- WhatsApp: layar kirim sudah mendukung prospek, kontak, dan inquiry, tetapi Insights hanya mengenal penawaran dan faktur.
- Fakta yang dihitung tetapi tidak dipakai aturan mana pun, antara lain masa berlaku penawaran (`expires`).
- Tindakan "minta persetujuan" terdaftar, tetapi tidak dipakai aturan bawaan mana pun.

### Yang bermasalah atau kurang

| No | Temuan | Bukti |
|---|---|---|
| 1 | Membuka draf WhatsApp langsung menandai rekomendasi **ditindaklanjuti** dan tindakannya **berhasil**, walau tidak ada pesan terkirim | Dijalankan di salinan database |
| 2 | "Pelanggan waktunya memesan lagi" menyarankan kirim pesan, tetapi kontak tidak punya saluran di Insights, sehingga tombol utamanya selalu tertahan | Dijalankan di salinan database |
| 3 | Hasil kirim (diterima, terkirim, gagal, dibalas) tidak kembali ke rekomendasi asalnya | `action.py`, `dispatch_log.py` |
| 4 | Hanya saluran pertama yang bisa dipakai; email tidak terjangkau bila WhatsApp tersedia | `Message.run` |
| 5 | Upaya yang tertahan karena kondisi atau izin berubah tidak tercatat | `_guard` |
| 6 | Belum ada rekomendasi per dokumen untuk penawaran terkirim tanpa jawaban, penawaran hampir kedaluwarsa, dan faktur lewat tempo | `insight_setup.py` |
| 7 | Ringkasan hanya bisa ditinjau atau ditunda | `workspace.py` |
| 8 | Layar belum menampilkan kesegaran data, hasil yang diharapkan, dan hasil eksekusi | `_item`, `get_detail` |
| 9 | Registri belum memuat modul pemilik, versi, tingkat, syarat konfirmasi, dan kelas otomasi | `clickerp.insight.action` |
| 10 | Prospek, pesanan berjalan, pengiriman, stok, pembayaran, dan layanan belum terdaftar | `insight_catalog.py` |

### Risiko duplikasi yang dihindari

| Kebutuhan | Pemilik tunggal |
|---|---|
| Isi percakapan | OmniCRM. ClickERP hanya menyimpan ID, status, dan tautan |
| Status kirim | `clickerp.wa.dispatch.log`. Riwayat tindakan menunjuk ke sana |
| Persetujuan | `clickerp_approvals` |
| Otomasi | `clickerp.agent.policy`, yang sudah punya batas nominal, batas harian, dan saklar global |
| Pengingat piutang otomatis | `clickerp_account_followup`. Insights diam bila pengingat baru saja terkirim |
| Tugas dan pengelolaan kerja | Pekerjaan terpisah. Insights hanya membuat aktivitas biasa |

## 3. Pendekatan

| Pilihan | Untung | Rugi |
|---|---|---|
| **A. Perluas registri dan gerbang di `clickerp_insights`, jembatan bisnis tetap di `clickerp_roles`** (disarankan) | Gerbang dan tesnya sudah teruji, tanpa ketergantungan melingkar, tidak ada tempat kedua untuk mencari riwayat | Berkas `action.py` perlu dipecah agar tetap terbaca |
| B. Modul baru "Action Center" | Batasnya terlihat jelas | Registri, riwayat, dan gerbang menjadi dua |
| C. Pindah ke mesin paket tindakan agen AI | Pembatalan dan batas harian sudah ada | Tindakan biasa jadi bergantung pada modul AI dan tidak jalan tanpanya |

## 4. Rancangan

### 4.1 Registri

`clickerp.insight.action` ditambah: modul pemilik, versi, tingkat, cara konfirmasi, kelas otomasi, dan aturan coba ulang. Penangan mendeklarasikannya di kode; administrator hanya bisa mempersempit (mematikan, membatasi kelompok, mewajibkan persetujuan), tidak bisa melonggarkan.

| Tingkat | Arti | Tindakan |
|---|---|---|
| 1 Navigasi | Tidak mengubah apa pun | Buka dokumen, lihat daftar |
| 2 Siapkan | Menghasilkan draf | Pesan, revisi penawaran, pengajuan syarat khusus |
| 3 Eksekusi | Mengubah data lewat metode resmi | Aktivitas, alihkan, eskalasi, tombol dokumen |
| 4 Otomatis | Tanpa manusia | Tidak ada. Gerbang menolaknya |

### 4.2 Status eksekusi

| Status | Kapan |
|---|---|
| Diusulkan | Belum ada catatan; dihitung, tidak disimpan |
| Disiapkan | Draf sudah ada, belum dikonfirmasi. Kiriman mode Uji Coba berhenti di sini |
| Menunggu Konfirmasi | Layar kirim dibuka, belum ditekan |
| Menunggu Persetujuan | Ada permintaan di Persetujuan |
| Antre | Sudah ditekan dan menunggu dikirim, termasuk "Perlu Pilih Kontak" |
| Berjalan | Diterima OmniCRM, belum dipastikan terkirim |
| Berhasil | Dikonfirmasi pemilik datanya: aktivitas tersimpan, penawaran dibuat, atau pesan berstatus terkirim |
| Gagal, Ditolak, Dibatalkan | Beserta alasannya |
| Kedaluwarsa | Draf tidak dikonfirmasi sampai rekomendasinya ditutup |
| Diblokir | Izin, kondisi, atau prasyarat berubah; alasannya dicatat |

Aturannya:

1. Rekomendasi menjadi **ditindaklanjuti** hanya setelah sebuah tindakan **berhasil**.
2. Tindakan yang gagal, diblokir, atau dibatalkan tidak menutup rekomendasi.
3. Menekan ulang tindakan yang masih disiapkan membuka draf yang sama, bukan membuat yang kedua.
4. Pesan yang sempat "terkirim" lalu dilaporkan gagal menurunkan status menjadi gagal dan membuka lagi rekomendasinya. Ini satu-satunya perubahan yang diizinkan atas catatan final.
5. Setelah berhasil, kondisinya diperiksa ulang. Bila sudah hilang, rekomendasi selesai. Bila muncul lagi, riwayat tindakan sebelumnya ikut tampil.

### 4.3 Gerbang

Urutan pemeriksaan yang ada dipertahankan. Tambahannya:

- Versi tindakan dan waktu data terakhir diperiksa disimpan di setiap catatan.
- Penolakan karena kondisi, izin, atau prasyarat dicatat **Diblokir** dan dikembalikan ke layar. Percobaan oleh bukan penerima tetap dilempar sebagai galat akses, dengan pesan yang sama untuk rekomendasi yang tidak ada.
- Hanya penerima yang bisa mengeksekusi. Pengganti cuti sudah menerima rekomendasinya sendiri; atasan bisa mengalihkan.

### 4.4 Pesan

```mermaid
flowchart LR
  A[Rekomendasi] --> B[Pilih WhatsApp atau email]
  B --> C[Layar kirim yang sudah ada<br/>draf dari templat, bisa disunting]
  C -->|pengguna menekan Kirim| D[Riwayat kirim dan antrean]
  D --> E[OmniCRM]
  E -->|status| D
  D --> A
```

- Layar kirim, izin nomor, pemilihan kontak, dan larangan kirim tetap milik `clickerp_wa_hub`. Insights hanya menitipkan nomor catatan tindakannya.
- Kontak, prospek, dan inquiry ikut mendapat saluran WhatsApp.
- Bila OmniCRM belum siap, layar menyebut alasannya dan menawarkan email atau aktivitas telepon.
- Templat baru: tindak lanjut penawaran dan penawaran hampir kedaluwarsa.
- Email memakai layar kirim penawaran dan layar pengingat piutang yang sudah ada. Statusnya diambil dari antrean email; "terkirim" berarti diserahkan ke server email.

### 4.5 Rekomendasi baru untuk rilis 1

| Rekomendasi | Kondisi bawaan | Tindakan utama | Pendukung |
|---|---|---|---|
| Penawaran belum dijawab | Terkirim, 5 hari tanpa kontak | Siapkan pesan | Aktivitas, buka, eskalasi |
| Penawaran hampir kedaluwarsa | Terkirim, berlaku ≤ 3 hari lagi | Siapkan pesan | Buat Revisi, aktivitas |
| Penawaran sudah kedaluwarsa | Terkirim, lewat masa berlaku | Buat Revisi | Pesan, buka |
| Faktur lewat jatuh tempo | Masih ada sisa, tidak ada pengingat dalam 7 hari | Siapkan pengingat | Aktivitas, eskalasi |
| Pelanggan waktunya memesan lagi | Aturan yang ada | Siapkan pesan (diperbaiki) | Aktivitas |

Ambang 5 hari mengikuti batas wajar proses penjualan yang sudah tercatat. Semua angka bisa diubah di layar Aturan. "Tanpa kontak" dihitung dari versi penawaran terakhir dan riwayat kirim WhatsApp, sehingga rekomendasi tidak muncul lagi tepat setelah pesan terkirim.

Ringkasan tetap ada sebagai angka. Panelnya menampilkan paling banyak 10 dokumen di dalamnya; yang punya rekomendasi sendiri bisa langsung ditindak.

### 4.6 Urutan tindakan

Tanpa AI dan bisa dijelaskan: urutan dari aturan, lalu tindakan yang tertahan turun ke bawah beserta alasannya, tindakan yang baru saja berhasil disembunyikan, dan "buat aktivitas" turun bila sudah ada aktivitas terbuka di dokumen itu.

### 4.7 Layar

```text
┌ Penawaran S00042 belum dijawab ─────────────── Tinggi · 5 hari ┐
│ PT Contoh belum membalas sejak 19 Des. Berlaku sampai 27 Des.  │
│ Bila dibiarkan: penawaran kedaluwarsa tanpa keputusan.         │
│ Yang diharapkan: pelanggan memberi jawaban atau jadwal.        │
│                                                                │
│ [ Siapkan WhatsApp ]   Email   Aktivitas   Buat Revisi   ···   │
│                                                                │
│ Riwayat tindakan                                               │
│  ● WhatsApp    Antre, menunggu OmniCRM            2 menit lalu │
│  ● Aktivitas   Berhasil                           kemarin      │
│                                                                │
│ Data diperiksa 3 menit lalu                                    │
└────────────────────────────────────────────────────────────────┘
```

Panel samping dan formulir isian yang ada dipakai terus. Lampu di bilah atas mendapat satu tombol tindakan utama, sehingga klik berkurang, tidak bertambah. Panduan di layar diperbarui bersamaan.

### 4.8 Otomasi

Setiap tindakan diberi kelas: manual saja, dikonfirmasi, bersyarat, atau otomatis dalam kebijakan. Di rilis 1 kelas ini hanya keterangan. Tingkat 4 kelak berjalan lewat `clickerp.agent.policy`, bukan mesin baru, dan tetap mati sampai diputuskan tersendiri.

## 5. Urutan rilis

| Rilis | Isi | Fase |
|---|---|---|
| **1. Penjualan dan piutang** | Status jujur, registri, gerbang, layar, sambungan WhatsApp dan email, rekomendasi pada 4.5 | 1–7 dan 10 untuk lingkup ini |
| 2. Operasional | Pembelian, stok, pengiriman, pembayaran, master produk, prospek, persetujuan | 9 |
| 3. Otomasi terkendali | Kelas otomasi disambungkan ke kebijakan agen, tetap mati secara bawaan | 8 |

Setiap rilis disetujui terpisah.

## 6. Migrasi

Hanya menambah kolom dan status. Kode status lama (`waiting`, `done`, `failed`, `refused`, `cancelled`) tidak berubah, catatan lama tidak ditulis ulang, dan bentuk `get_feed` yang dipakai dasbor serta MCP dipertahankan. Aturan bawaan yang sudah disunting pengguna tidak ditimpa.

## 7. Pengujian

| Kelompok | Yang dibuktikan |
|---|---|
| Status | Membuka draf tidak menindaklanjuti; uji coba, gagal, dan batal tidak menutup rekomendasi; status webhook sampai ke rekomendasi asalnya |
| Keamanan | Bukan penerima, perusahaan lain, dan ID tebakan ditolak; izin yang dicabut di tengah jalan memblokir; persetujuan tidak bisa dilewati |
| Keandalan | Klik ganda dan kabar webhook berulang menghasilkan satu catatan; OmniCRM mati tidak pernah tampil sebagai berhasil |
| Integrasi | Tidak ada isi percakapan tersimpan; satu pengiriman, satu riwayat |
| Tanpa AI | Semua rekomendasi dan tindakan tetap jalan |

Pengiriman diuji dengan penghubung tiruan di dalam tes. Uji ujung ke ujung hanya lewat kanal **Simulator** OmniCRM, setelah webhook dan pasangan pengguna diatur.

## 8. Keputusan pengguna

| No | Pertanyaan | Usulan |
|---|---|---|
| 1 | Lingkup rilis 1 | Penjualan dan piutang dulu |
| 2 | Cara memperpanjang penawaran terkirim | **Buat Revisi**: harga diperiksa lagi dan pelanggan memegang versi baru, tetapi versi lama tidak bisa disetujui sampai revisinya dikirim. Pilihan lain: ubah tanggalnya langsung, lebih cepat, tanpa pemeriksaan harga |
| 3 | Ambang bawaan | 5 hari tanpa jawaban, 3 hari sebelum kedaluwarsa, 7 hari antar pengingat faktur |
