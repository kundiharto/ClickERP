# Manufaktur dan Mutu

Merencanakan, mengerjakan, dan mengawasi produksi. Untuk pemindaian stok, lihat [Barcode](../barcode.md).

[← Kembali ke README](../../README.md) · [Semua dokumen](../README.md) · [Tutorial langkah demi langkah](../../tutorial/README.md)

| Modul | Kegunaan |
|---|---|
| [Shop Floor](#shop-floor) | Layar kerja untuk operator produksi. |
| [Jadwal produksi](#jadwal-produksi) | Jadwal work order per work center dalam tampilan Gantt. |
| [Jadwal induk produksi](#jadwal-induk-produksi) | Merencanakan pasokan per periode dari ramalan dan kebutuhan nyata. |
| [Panel kontrol manufaktur](#panel-kontrol-manufaktur) | Keadaan produksi dalam satu layar. |
| [Perubahan teknik (PLM)](#perubahan-teknik-plm) | Mengubah BoM lewat perubahan teknik (ECO) yang disetujui. |
| [Mutu](#mutu) | Pemeriksaan mutu saat penerimaan dan produksi. |

## Shop Floor

`clickerp_mrp_shopfloor` — Layar kerja untuk operator produksi.

**Letak:** Manufaktur ▸ Operasi ▸ Shop Floor

**Cara memakai**

1. Operator masuk dengan PIN dan memilih work center.
2. Buka work order, ikuti langkahnya, dan jalankan timer.
3. Catat hasil atau hambatan, lalu selesaikan.

**Kemampuan**

- Instruksi kerja bertahap
- Timer dan pencatatan hasil
- Langkah dapat disalin dari operasi lain

**Batasan saat ini**

- Pemindaian memakai alat pemindai, belum kamera ponsel.

## Jadwal produksi

`clickerp_mrp_planning` — Jadwal work order per work center dalam tampilan Gantt.

**Letak:** Manufaktur ▸ Perencanaan ▸ Jadwal Produksi (Gantt)

**Cara memakai**

1. Pilih rentang hari, minggu, atau bulan.
2. Seret work order ke waktu atau work center lain.
3. Pakai penjadwalan otomatis atau **Selesaikan Bentrok**.

**Kemampuan**

- Deteksi bentrok dan keterlambatan
- Penjadwalan maju dan mundur dari tenggat
- Beban work center

**Batasan saat ini**

- Garis ketergantungan antarpekerjaan belum ditampilkan.

## Jadwal induk produksi

`clickerp_mrp_mps` — Merencanakan pasokan per periode dari ramalan dan kebutuhan nyata.

**Letak:** Manufaktur ▸ Perencanaan ▸ Jadwal Induk Produksi (MPS) · Manufaktur ▸ Konfigurasi ▸ Produk Jadwal Induk

**Cara memakai**

1. Daftarkan produk dan stok pengamannya.
2. Isi ramalan per periode.
3. Tinjau usulan, lalu buat produksi atau pembeliannya.

**Kemampuan**

- Kebutuhan tidak langsung dari BoM bertingkat
- Usulan dengan batas minimum dan maksimum

**Batasan saat ini**

- Ramalan diisi manual, belum dihitung dari penjualan lampau.

## Panel kontrol manufaktur

`clickerp_mrp_panel` — Keadaan produksi dalam satu layar.

**Letak:** Manufaktur ▸ Laporan ▸ Panel Kontrol

**Cara memakai**

1. Periksa pesanan terlambat dan bahan yang kurang.
2. Telusuri work center dengan OEE rendah atau waktu henti tinggi.

**Kemampuan**

- OEE, throughput, dan waktu henti per alasan
- Rekomendasi proaktif khusus manufaktur
- Analisis dengan bantuan AI

## Perubahan teknik (PLM)

`clickerp_plm` — Mengubah BoM lewat perubahan teknik (ECO) yang disetujui.

**Letak:** Manufaktur ▸ Produk ▸ Perubahan Teknik (ECO) · Manufaktur ▸ Konfigurasi ▸ PLM

**Cara memakai**

1. Klik **Ajukan ECO** dari BoM.
2. Buat revisi BoM dan bandingkan perubahannya.
3. Pindahkan ke tahap berikutnya dengan **Tahap Berikutnya** atau geser kartunya. Penyetujunya mendapat aktivitas.
4. Setelah disetujui, terapkan sekarang atau sesuai jadwal.

Tahap yang punya persetujuan wajib tidak bisa dilewati. ECO yang dimundurkan, atau dibatalkan lalu dikembalikan ke draf, harus disetujui ulang. Bila penyetujunya tidak ditentukan di **Konfigurasi ▸ PLM**, semua Manajer Manufaktur dikabari dan satu keputusan sudah cukup.

**Kemampuan**

- Revisi BoM berversi
- Tahap dan persetujuan
- Perbandingan komponen dan operasi

**Batasan saat ini**

- Belum mengelola gambar teknik/CAD.

## Mutu

`clickerp_quality` — Pemeriksaan mutu saat penerimaan dan produksi.

**Letak:** Mutu ▸ Kontrol · Mutu ▸ Konfigurasi ▸ Titik Kontrol

**Cara memakai**

1. Buat titik kontrol untuk produk atau operasi tertentu.
2. Pemeriksaan muncul otomatis; isi hasil ukur atau klik **Lulus** / **Gagal**.
3. Tindak lanjuti yang gagal lewat Peringatan Mutu.

**Kemampuan**

- Ukur dengan toleransi, foto, atau lulus/gagal
- Transfer ditahan sampai pemeriksaan wajib selesai
- Tampil sebagai langkah di Shop Floor

**Batasan saat ini**

- Sampling statistik dan SPC belum tersedia.
