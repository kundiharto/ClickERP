# Proyek & Tugas

Cukup kerjakan dokumennya. Daftar kerja terisi sendiri, dan barisnya hilang sendiri begitu dokumennya diproses.

[← Kembali ke README](../../README.md) · [Semua dokumen](../README.md) · [Mengapa dibuat begini](KEPUTUSAN.md)

`clickerp_project` memperluas aplikasi Proyek yang sudah ada. Tidak ada tabel tugas kedua, dan tidak ada isian yang disalin dari dokumen.

## Memakainya sehari-hari

**Memulai hari.** Buka **Pekerjaan Saya** di sidebar. Dokumen, persetujuan, aktivitas, dan tugas yang menunggu Anda tampil di satu daftar, dari yang terlambat sampai yang tanpa tenggat. Persetujuan masuk ke **Hari ini**, lalu **Terlambat** setelah lewat satu hari kerja sejak giliran Anda.

**Dokumen: tidak ada yang perlu diisi atau ditandai.** Setiap baris menyebut langkah berikutnya, misalnya “Periksa, lalu kirim ke pelanggan”. Klik **Kerjakan**, proses dokumennya, dan barisnya hilang.

| Dokumen | Tampil selama | Untuk |
|---|---|---|
| Inquiry | Belum ditawarkan dan tidak sedang menunggu sourcing | Penanggung jawab |
| Pencarian produk | Belum selesai | Penanggung jawab |
| Penawaran pemasok | Belum diterima atau ditolak | Penanggung jawab |
| Penawaran | Belum dikirim ke pelanggan | Sales |
| Pembelian | Belum dikirim ke pemasok atau dikonfirmasi | Staf pembelian |
| Faktur dan tagihan | Masih draf | Pembuatnya |
| Tiket | Belum ditutup | Petugas |
| Materi, konten, publikasi | Sedang dikerjakan atau dijadwalkan | Pelaksana |

Dokumen yang sedang menunggu pelanggan, pemasok, atau penyetuju tidak tampil, karena bukan giliran Anda. Satu dokumen hanya punya satu baris: bila Anda sudah punya tugas atau aktivitas di dokumen itu, baris itulah yang tampil.

**Tugas hanya untuk pengecualian:** menitip pekerjaan ke rekan, atau pekerjaan yang tidak punya dokumen. Tugas bisa ditandai selesai atau ditunda dengan satu klik.

**Menitip pekerjaan dari dokumen.** Buka dokumennya, lalu klik **Buat tugas** di bilah atas. Di ponsel, tombolnya ada di balik ikon kotak-kotak. Isian wajibnya hanya nama tugas.

- Dokumennya tertaut sendiri, dan pelaksananya bisa kembali ke sana lewat **Buka dokumen**.
- Tulis langkah kerja satu per baris; tiap baris menjadi subtugas.
- Bila pelaksana tidak berhak membuka dokumennya, Anda diberi tahu sebelum menyimpan.
- Tugas **selesai sendiri saat dokumennya tuntas**, dan batal bila dokumennya batal. Pesanan penjualan dianggap tuntas setelah terkirim dan tertagih, bukan sekadar dikonfirmasi. Hilangkan centangnya bila pekerjaannya tetap berjalan sesudah itu.
- Saat tugas selesai, dokumennya ikut mencatat.

Berlaku di 13 jenis dokumen: pesanan penjualan, pesanan pembelian, faktur dan tagihan, lead, pengiriman dan penerimaan barang, order produksi, pelamar, peringatan mutu, perubahan produk (ECO), tiket, inquiry, permintaan kreatif, dan konten.

## Proyek instalasi dari pesanan

Di pesanan yang sudah dikonfirmasi, klik **Buat Proyek Instalasi**. Yang tidak bisa membuka pesanan memakai **Proyek ▸ Dari Templat ▸ Instalasi Alat**, lalu mengetik **Nomor Pesanan**.

- Proyeknya berisi lima tugas dari templat **Instalasi Alat**, lengkap dengan pelanggan dan tenggat dari janji kirimnya. Templatnya bisa diubah, atau diganti di **Pengaturan ▸ Proyek**.
- Satu pesanan hanya punya satu proyek. Keduanya saling menautkan.
- Saat berkas pertama diunggah di tugas berita acara, Keuangan mendapat satu tugas menagih pelunasan. Isi berkasnya tidak diperiksa.
- Pesanan yang dibatalkan tidak membatalkan proyeknya.

## Untuk proyek besar saja

Linimasa, tanggal mulai, dan batas tugas per tahap **mati sejak awal**. Nyalakan **Perencanaan Proyek** di Pengaturan ▸ Proyek hanya bila ada proyek sungguhan, misalnya pameran atau instalasi besar.

**Merencanakan proyek.** Buka **Linimasa** dari menu kartu proyek atau formulir proyeknya.

- Geser batang untuk memindah jadwal, atau tarik ujungnya untuk mengubah lamanya. Dengan keyboard: panah kiri dan kanan, tambah Shift untuk mengubah tanggal selesai.
- Tugas yang mulai sebelum tugas pendahulunya selesai ditandai merah. Tugas lain tidak digeser diam-diam.

**Membatasi pekerjaan berjalan.** Isi **Batas Tugas** di pengaturan tahap. Kepala kolom papan menampilkan jumlahnya dan memberi peringatan bila lewat. Pemindahan kartu tidak diblokir.

## Hak akses

| Siapa | Yang boleh |
|---|---|
| Pelaksana tanpa hak aplikasi Proyek | Membuka tugasnya sendiri dan mengubah status, tahap, nama, catatan, prioritas, jadwal, pelaksana, dan label. Tidak bisa memindah proyek atau mengganti dokumen terkait |
| Pembuat tugas | Harus boleh membaca dokumennya. Menaruh tugas di proyek selain Tindak Lanjut perlu hak aplikasi Proyek |
| Administrator Proyek | Mengelola semua proyek terbuka, dan proyek tertutup yang ia ikuti sebagai anggota tim |
| Administrator ClickERP | Mengelola semua proyek, termasuk yang tertutup |
| Pengelola proyek tanpa hak Penjualan | Memilih baris pesanan untuk proyeknya. Order penjualannya tidak ikut diubah, dan pesanan yang ditagih ulang tidak ditampilkan |
| Pemegang **PI — Boleh Melihat Harga Beli & Margin** | Melihat perkiraan biaya proyek |
| Rekan lain | Tidak melihat tugas di proyek Tindak Lanjut yang bukan urusannya. Nama dokumen hanya tampil bagi yang berhak membacanya |

### Proyek tertutup

Proyek baru terbuka untuk semua karyawan. Untuk menutupnya, buka proyek ▸ **Pengaturan**, pilih **Hanya anggota tim** di bagian Visibilitas, lalu isi **Anggota Tim**.

- Yang bukan anggota tidak melihat proyek, tugas, tonggak, kabar, dan laporannya, termasuk Administrator Proyek.
- **Pengikut bukan anggota.** Orang yang hanya mengikuti proyek tetap tidak bisa membukanya.
- Pembuat proyek, manajer proyeknya, dan Administrator Proyek yang menutupnya otomatis menjadi anggota.
- Anda tidak bisa mengeluarkan diri sendiri. Administrator Proyek lain yang menjadi anggota, atau Administrator ClickERP, yang melakukannya.
- Orang yang ditugasi tetap melihat tugasnya sendiri walau bukan anggota.

## Sambungannya dengan modul lain

- **Kinerja Kerja** tidak menghitung tugas, karena dokumennya sudah dihitung. Bila tim memang banyak bekerja lewat tugas, nyalakan **Tugas Proyek** di Kinerja Kerja ▸ Konfigurasi ▸ Proses yang Diukur. Yang tetap dilewati: tugas pribadi, tugas induk yang dipecah, dan tugas otomatis dari dokumen yang sudah diukur, supaya satu pekerjaan tidak dihitung dua kali.
- **Insights** tetap memakai **Buat aktivitas** untuk pengingat; aktivitasnya langsung tampil di Pekerjaan Saya. Tiga pengingat tugas (terlambat, tanpa pelaksana, dan lama tertahan) tersedia tetapi dijeda; nyalakan di Insights ▸ Aturan.
- **Persetujuan** kini tampil di formulir dokumennya: tombol **Minta Persetujuan** bila gerbangnya aktif, dan statusnya setelah diajukan.

## Arsitektur

```mermaid
flowchart LR
  DOK[Dokumen bisnis] -- clickerp.task.mixin --> SRV[clickerp.task.service]
  SRV --> T[(project.task<br>pi_origin_model, pi_origin_id)]
  DOK -- _work_state --> MW
  DOK -- _task_end --> T
  T --> MW[Pekerjaan Saya]
  AKT[(Aktivitas)] --> MW
  PRS[(Persetujuan)] --> MW
  T -. mati bawaan .-> KK[Kinerja Kerja]
  T -. dijeda .-> RE[Mesin aturan Insights]
```

| Bagian | Letak |
|---|---|
| Mixin dokumen, layanan pembuat tugas, Pekerjaan Saya, linimasa, batas tahap | `clickerp_project/models` |
| Dokumen yang tampil sendiri di Pekerjaan Saya | `clickerp_roles/models/my_work_documents.py` |
| Dokumen yang bisa dibuatkan tugas, dan kapan dokumen itu tuntas | `clickerp_roles/models/task_links.py` |
| Pengukuran kinerja | `clickerp_roles/models/task_work.py` |
| Subjek, fakta, dan tindakan Insights | `clickerp_roles/models/insight_tasks.py` |
| Status dan tombol persetujuan | `clickerp_approvals/models/gate.py` |
| Kabar ke penanggung jawab baru | `clickerp_pi_core/models/owner.py` |

**Menambah jenis dokumen:** warisi `clickerp.task.mixin` di `task_links.py`. Tombolnya muncul sendiri, tanpa XML. Isi `_task_end()` supaya tugasnya selesai bersama dokumennya. Isi `_task_defaults()` bila tugasnya punya nama bawaan, dan `_task_origins()` bila tugas dokumen lain ikut ditampilkan.

**Menambah dokumen ke Pekerjaan Saya:** dokumennya harus punya `_work_state()` di `work_hooks.py`, lalu tambahkan satu baris di `DOCUMENTS`.

**Membuat tugas dari kode:** selalu lewat `env['clickerp.task.service'].create_task(record, nama, ...)`, karena hak aksesnya diperiksa di sana.

## Batasan saat ini

- Dokumen yang tidak disentuh lebih dari 90 hari tidak tampil di Pekerjaan Saya, supaya draf yang ditinggalkan tidak memenuhi daftar.
- Pengiriman barang, produksi, pelamar, dan pengajuan cuti belum tampil sendiri di Pekerjaan Saya. Peluang hanya tampil bila lewat Perkiraan Penutupan.
- Tugas ditutup saat Pekerjaan Saya atau daftar tugas dokumennya dibuka, atau paling lama 30 menit setelah dokumennya tuntas.
- Bila pengukurannya dinyalakan, tugas dengan beberapa pelaksana dihitung ke satu orang.
- Batas per tahap menghitung tugas yang tampil di papan, jadi angkanya mengikuti saringan.
- Linimasa menampilkan paling banyak 500 tugas dan satu proyek. Belum ada tampilan lintas proyek.
- Tugas di jadwal Layanan Lapangan memakai aturan terlambatnya sendiri.
- Usulan langkah oleh AI, edit massal, dan kalender untuk dokumen lain belum dikerjakan. [Alasannya](KEPUTUSAN.md)
