# Katalog Instrumen: Kemampuan Produk & Satuan Teknis

[← Semua dokumen](README.md)

Modul: `clickerp_pi_measure` (master dan mesin satuan) dan `clickerp_pi_capability` (kemampuan per produk dan pencariannya). Dokumen ini mencatat yang **sudah dibangun** pada Fase P0. Contoh di sini fiktif.

## Untuk pengguna

| Yang ingin dilakukan | Caranya |
|---|---|
| Mencari alat menurut rentang | *Produk Intelijen ▸ Produk ▸ Cari Alat Menurut Kemampuan*. Satuannya boleh berbeda dari datasheet: mencari 0–100 psi juga menemukan alat 0–10 bar |
| Mengisi kemampuan produk | Buka produk ▸ tab **Kemampuan**. Tempel tabel dari datasheet, atau klik **Siapkan Kemampuan** lalu isi angkanya |
| Memverifikasi | Cocokkan dengan datasheet, isi **Rujukan Dokumen Sumber**, klik **Verifikasi** |
| Menghitung satuan | *Produk ▸ Konversi Satuan*. Bila tidak bisa dikonversi, alasannya ditampilkan |
| Merek belum terdaftar | Ketik saja di kolom **Merek** pada produk. Merek itu langsung terpakai sebagai usulan, lalu Admin Produk memutuskan |
| Merapikan merek yang ganda | *Produk ▸ Merek*, centang mereknya, klik **Gabungkan Merek** (Admin Produk) |
| Kategori tidak ditemukan | *Produk ▸ Usulkan Kategori*. Kategori yang mirip ditampilkan, lalu Admin Produk memutuskan |

Bentuk baris yang dikenali saat menempel:

```text
Suhu: -20 s/d 60 °C; akurasi ±0,5 °C; resolusi 0,1
Kelembapan udara: 0–100 %RH
Tekanan: 0-10 bar, akurasi ±1,6% FS
Berat: maks 220 g
```

Baris yang parameternya atau satuannya tidak dikenal dilewati beserta alasannya. Angka seperti `1.500`, yang bisa berarti seribu lima ratus atau satu koma lima, dibaca sebagai ribuan dan ditandai **perlu dicek**.

### Varian

Baris tanpa varian berlaku untuk seluruh seri. Untuk varian yang berbeda, buka **Rincian** baris baru, pilih varian, lalu isi **Mengganti Baris Seri**. Centang **Varian Tidak Punya Ini** bila kemampuan itu tidak ada pada varian tersebut. Pencarian menjawab per varian.

### Siapa yang boleh memverifikasi

| Asal data | Pemeriksa |
|---|---|
| Dibaca aturan dari teks tempelan | Satu orang: Verifikator Teknis, Admin Produk, atau Direktur/Pemilik |
| Diketik atau diubah manusia | Orang lain, bukan pengisinya |
| Diketik sendiri oleh Admin Produk atau Direktur/Pemilik | Boleh, dengan alasan: *Sesuai datasheet resmi*, *Tim tunggal*, atau *Urgent Inquiry* |

Semua verifikasi wajib punya rujukan dokumen dan tercatat di **Jejak Keputusan**. Verifikasi sendiri ditandai `self_verified_override`. Mengubah angka mengembalikan status ke **Draft — Cek Datasheet**.

## Untuk pengelola

### Mengisi master

Master terisi sendiri saat `clickerp_pi_capability` dipasang. Untuk melengkapinya lagi, misalnya setelah pembaruan:

```bash
docker-compose run --rm --entrypoint python web /opt/odoo/odoo-bin --addons-path=/opt/odoo/addons,/mnt/clickerp-addons seed_catalog_master -c /etc/odoo/odoo.conf -d clickerp --db_password="$POSTGRES_PASSWORD"
```

Tambahkan `--dry-run` untuk melihat hitungannya tanpa menyimpan. Perintah ini aman diulang: yang belum ada dibuat, kolom kosong dilengkapi, dan yang sudah diisi orang tidak pernah ditimpa. Kategori yang sudah ada tidak dipindahkan. Kategori yang sudah digabung diwakili penggantinya. Baris siap isi hanya dibuat untuk kategori yang belum punya sama sekali.

| Master | Jumlah |
|---|---|
| Kategori, 3 tingkat, bersinonim Indonesia–Inggris | 218 |
| Parameter ukur | 96, dalam 14 kelompok |
| Satuan teknis, dalam 78 skala | 268 |
| Industri (21 bawaan kontak dan 21 baru) | 42 |
| Metode · material · aplikasi · standar | 47 · 38 · 33 · 54 |

Standar hanya memuat kode dan nama singkat. Isinya berhak cipta dan tidak disimpan.

Satu istilah hanya menunjuk satu kategori katalog, jadi "Manometer" tidak bisa dibuat lagi di samping Pressure Gauge. Kategori buatan sendiri tetap boleh bernama sama di bawah induk yang berbeda.

### Konversi satuan

Satuan teknis **terpisah** dari satuan stok, pembelian, dan penjualan. Tidak ada satu pun UoM transaksi yang dibaca untuk berhitung atau diubah.

| Cara | Contoh |
|---|---|
| Dikali faktor | bar ↔ psi, inci ↔ mm |
| Dikali faktor lalu digeser | °C ↔ °F, bar gauge ↔ bar absolut |
| Rumus bernama | dBm ↔ W, pH ↔ konsentrasi H⁺, aw ↔ %ERH, °API ↔ SG |
| Tabel acuan | HRC ↔ HV, selalu berlabel perkiraan |
| Dikunci dengan alasan | %WB ↔ %DB, TDS ↔ konduktivitas, cP ↔ cSt, debit volume ↔ massa, dB(A) ↔ dB(C) ↔ dB(Z) |

Rumusnya ditulis di kode dan dipilih dari daftar tetap; tidak ada `eval()`. Gauge ke absolut memakai atmosfer standar 101,325 kPa, dan ppm ke mg/L menganggap larutan encer dalam air. Keduanya ditandai perkiraan. `bar` tanpa keterangan gauge atau absolut tidak disamakan dengan salah satunya.

Mencari kadar air tanpa basis menampilkan %MC, %WB, dan %DB sekaligus dengan lencana basis. Angkanya tidak disamakan.

### Tabel konversi kekerasan

Tabel ASTM E140 dan ISO 18265 berhak cipta, jadi dikirim **kosong**. Tanpa tabel, pencatatan dan pencarian per skala tetap berjalan; yang ditolak hanya konversi antar-skala, dengan penjelasan.

Untuk mengisinya: *Konfigurasi ▸ Master Pengukuran ▸ Tabel Konversi Kekerasan ▸ Impor Tabel*, lalu unduh templat kosong dan isi dari salinan berlisensi milik perusahaan. Hanya Admin Produk yang bisa mengimpor. Satu kesalahan membatalkan seluruh berkas.

| Kolom | Isi |
|---|---|
| `standard_code`, `edition_year`, `material_group` | Standar, tahun edisi, dan kelompok materialnya |
| `source_scale`, `target_scale` | HRA, HRB, HRC, HV, HBW, HK, HLD, Shore A, Shore D |
| `license_ref` | Bukti lisensi, wajib |
| `is_approximate` | Selalu `true` |
| `source_value`, `target_value` | Satu titik tabel per baris |

Di antara dua titik dihitung lurus. Di luar tabel selalu ditolak.

## Merek

Satu merek punya satu nama. Ejaan, singkatan, dan nama lamanya dicatat di **Nama Lain**, dan semuanya dikenali saat mencari produk, mengimpor, mencocokkan Inquiry, serta menerapkan aturan harga.

| Status | Artinya |
|---|---|
| Diusulkan | Sudah bisa dipakai, menunggu Admin Produk |
| Aktif | Sudah disahkan |
| Tidak Diproduksi Lagi | Produk lamanya tetap ada, tetapi tidak ditawarkan saat memilih merek |
| Digabung | Produknya sudah pindah ke merek lain |
| Ditolak | Usulan tidak dilanjutkan; alasannya tercatat |

- Beda huruf besar, spasi, tanda baca, atau aksen dianggap merek yang sama: `HI-TEC` dan `Hi Tec`. Ejaan lain, seperti `Zetalab` dan `Zetalab GmbH`, tidak digabung sendiri karena bisa mengubah harga. Sistem menampilkannya di **Merek Mirip**.
- **Gabungkan Merek** memindahkan semua produk, menjadikan nama lama sebagai Nama Lain, lalu mengarsipkan merek lamanya. Revisi spesifikasi produk tidak naik.
- Aturan dan profil harga yang menyebut nama lama berlaku untuk seluruh merek yang dipertahankan. Periksa dulu bila keduanya sengaja dibedakan harganya.
- Merek yang masih dipakai produk tidak bisa ditolak; gabungkan ke merek yang benar.

Saat pemutakhiran, teks merek yang sudah ada dihubungkan ke master dengan ejaan yang paling sering dipakai. Prosesnya aman diulang.

**Merek dan Produsen berbeda.** Merek adalah nama di alat, Produsen adalah perusahaan pembuatnya. "Merek yang Resmi Dilayani" di profil pemasok masih memakai data Produsen.

## Untuk pengembang

- `product.template.pi_brand_id` adalah sumbernya. `pi_brand` (teks) hanya mengikuti; menulis teksnya mencari merek yang cocok atau membuat usulan. Bandingkan merek dengan `product._pi_brand_keys()` dan `brand_key()`, bukan dengan teksnya.

- `pi.product.capability` menyimpan angka seperti tertulis **dan** angka dalam satuan dasar. Pencarian memakai angka dasar lewat indeks `(parameter, skala, batas bawah, batas atas)`.
- `product.product._pi_effective_capabilities()` memberi kemampuan yang berlaku untuk satu varian.
- `pi.capability.service.search_range(parameter_id, low, high, unit_id, match, category_id, verified_only)` mengembalikan `results` per varian dan `notes` untuk pengguna.
- `pi.measurement.unit.convert(value, from_id, to_id)` tidak pernah melempar galat; alasannya ada di `reason`.
- `pi.provenance.mixin` memberi asal data dan verifikasi kepada model lain.
- AI tidak bisa menulis model-model ini. Asal `ai_extracted` dan `file_import` sudah dikenal aturan verifikasi, tetapi belum ada jalur yang menghasilkannya.

### Titik sambung industri di Inquiry (P3)

Industri pelanggan (`res.partner.industry_id`) dan industri produk (`product.template.pi_industry_ids`) memakai tabel yang sama. Rencananya, pencocokan di `clickerp_pi_inquiry` menambah satu alasan bernilai kecil bila industri pelanggan, atau kelompok induknya, ada di produk. Industri yang tidak cocok tidak pernah mengurangi kelayakan dan tidak menyembunyikan produk. Belum dibangun.

## Belum dibangun

- **P1:** pemindahan atribut angka lama (mis. rentang kecepatan udara) ke Kemampuan, spesifikasi bertipe dan formulir produk bertab, serta syarat angka terverifikasi di penawaran serta situs (DK-30). Sampai saat itu, tab Spesifikasi dan Kemampuan berjalan berdampingan.
- **P2:** pencarian bahasa sehari-hari dan log pencarian kosong (DK-31).
- **P3:** pencocokan industri di Inquiry, API untuk OmniCRM (DK-32), dan umpan katalog situs (DK-33).

Keputusannya ada di [Master Blueprint](product-intelligence/PRODUCT_INTELLIGENCE_MASTER_BLUEPRINT.md), DK-24 sampai DK-33.
