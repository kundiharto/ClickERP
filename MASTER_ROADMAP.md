# MASTER_ROADMAP — ClickERP

Arah pengembangan lintas modul. Catatan baru ditambahkan di bawah, dan yang lama tidak diubah. Rincian tugas ada di [DAFTAR_TUGAS](docs/DAFTAR_TUGAS.md), fitur yang belum ada di [KESENJANGAN](docs/KESENJANGAN.md), dan riwayat pengerjaan di [PROGRESS_LOG](PROGRESS_LOG.md).

## 2026-12-24 — Proyek & Tugas

Pembeda utamanya: orang cukup mengerjakan dokumennya, dan daftar kerjanya mengikuti. Alasan tiap keputusan ada di [catatan keputusan](docs/kelola-kerja/KEPUTUSAN.md).

| Tahap | Isi | Keadaan |
|---|---|---|
| 0 | Audit kode dan perbandingan 49 kemampuan | Selesai |
| 1 (P0) | Tugas dari 13 jenis dokumen, hak pelaksana, Pekerjaan Saya | Selesai |
| 2 (P0–P1) | Tugas di Kinerja Kerja dan Insights | Selesai |
| 3 (P1) | Batas per tahap, linimasa, status persetujuan di dokumen, saringan pribadi, kabar penanggung jawab baru | Selesai |
| 3a (P0) | Pekerjaan Saya terisi dari dokumen, tugas selesai bersama dokumennya; linimasa, batas tahap, hitungan kinerja, dan pengingat tugas dimatikan sejak awal | Selesai |
| 4 (P2) | Usulan langkah oleh AI, edit massal, kalender dokumen bertenggat | Belum |
| 5 (P3) | Rencana lintas proyek, siklus kerja tetap, lajur papan | Ditunda sampai ada tim yang membutuhkannya |

### Langkah berikutnya

1. Setelah dua minggu dipakai, tanyakan baris mana di Pekerjaan Saya yang tidak berguna, lalu sesuaikan daftar dokumennya.
2. Setelah 30 hari, lihat jenis dokumen mana yang benar-benar dibuatkan tugas, lalu tentukan isi tahap 4 dari sana.

## 2026-12-24 — ClickERP Insights

| Tahap | Isi | Keadaan |
|---|---|---|
| 0 | Audit arsitektur | Selesai |
| 1 | Konteks bisnis lintas modul | Selesai |
| 2 | Registri 15 proses di 11 bidang prioritas | Selesai |
| 3 | Mesin aturan dan Rule Studio | Selesai |
| 4 | Peringatan, risiko, peluang, kejanggalan, langkah berikutnya | Selesai; prediksi hanya muncul bila contohnya cukup |
| 5 | Rekomendasi dan registri tindakan | Selesai |
| 6 | Saran menurut peran dan struktur organisasi | Selesai |
| 7 | Integrasi modul | Sebagian: WhatsApp, email, dan OmniCRM belum dicoba dengan layanan nyata |
| 8 | Layar | Selesai |
| 9 | Pengujian | Selesai pada data fiktif dan salinan data harian |
| 10 | Dokumentasi | Selesai |

### Langkah berikutnya

1. Tinjau hasil 22 aturan bawaan bersama pemilik prosesnya, dan ganti penanggung jawab dokumen yang masih dipegang akun nonaktif.
2. Setelah 30 hari berjalan, buka Analitik dan jeda atau ubah aturan yang sering diabaikan.
3. Coba draf WhatsApp dan status balasan dengan nomor OmniCRM yang nyata.
4. Bila contohnya sudah cukup, bandingkan prediksi terlambat dengan kenyataannya sebelum dijadikan dasar keputusan.
5. Daftarkan dokumen Helpdesk, Layanan Lapangan, Manufaktur, dan Mutu. Saat ini bidang itu masih memakai ringkasan `@rule`.

### Sengaja tidak dibangun

- **Graph database.** Relasi yang ada cukup untuk penelusuran dua tingkat.
- **Skor keyakinan.** Yang ditampilkan adalah dasar jawabannya: fakta, dugaan, atau prediksi beserta jumlah contohnya.
- **Pengiriman pesan otomatis.** Pesan ke luar selalu dikirim oleh orang.

## 2026-12-24 — Katalog Instrumen (Product Intelligence)

| Fase | Isi | Keadaan |
|---|---|---|
| P0 | Master, mesin satuan, kemampuan per varian, verifikasi, Usulkan Kategori, dan pencarian rentang | Selesai |
| P1 | Master Merek, formulir produk bertab, pemindahan atribut angka lama, dan syarat angka terverifikasi | Disetujui, belum dimulai |
| P2 | Pencarian bahasa sehari-hari dan log pencarian kosong 12 bulan | Disetujui, belum dimulai |
| P3 | Pencocokan industri di Inquiry, API baca-saja untuk OmniCRM, dan umpan katalog situs | Disetujui, belum dimulai |

Keputusannya: DK-24 sampai DK-33 di [Master Blueprint](docs/product-intelligence/PRODUCT_INTELLIGENCE_MASTER_BLUEPRINT.md). Panduannya: [Katalog instrumen](docs/product-intelligence-capability.md).

## 2026-12-24 — Insights menjadi pusat tindakan

Rancangan yang disetujui: [Cetak biru](docs/insights/CETAK_BIRU_ACTION_CENTER.md). Setiap rilis disetujui terpisah.

| Rilis | Isi | Keadaan |
|---|---|---|
| 1 | Penjualan dan piutang: registri, gerbang, status tindakan, WhatsApp, email, pengingat faktur, Buat Revisi, dan 4 aturan baru | Selesai dan dipasang 24 Desember 2026; belum diuji dengan layanan WhatsApp dan email nyata |
| 2 | Operasional: prospek, permintaan harga, penagihan, pengiriman, stok, tagihan pemasok, dan layanan. [Rancangan](docs/insights/CETAK_BIRU_RILIS_2.md) | Selesai dan dipasang 24 Desember 2026; pengiriman email dan WhatsApp nyata belum diuji. Produksi tidak termasuk |
| 3 | Otomasi terkendali lewat mesin otomasi yang sudah ada | Belum disetujui; tetap mati |

## 2026-12-25 — Laporan Penjualan & Pemasaran

Laporan membaca dokumen yang sudah ada dan tidak pernah meminta datanya diketik ulang. Alasan tiap keputusan ada di [audit arsitektur](SALES_MARKETING_REPORT_ARCHITECTURE_AUDIT.md), rumusnya di [laporan-penjualan](docs/laporan-penjualan.md).

| Tahap | Isi | Keadaan |
|---|---|---|
| 0 | Audit sumber data dan pencocokan dengan modul yang ada | Selesai |
| 1 | Mesin hitung, target, dan skor | Selesai |
| 2 | Penguncian periode, nomor, dan revisi | Selesai |
| 3 | Empat layar, PDF, XLSX, dan CSV | Selesai |
| 4 | Tanda tangan dan gerbang persetujuan | Selesai; gerbangnya mati sejak awal |
| 5 | Saran di Insights saat target tertinggal, isian pesaing pada penawaran yang kalah | Belum |

### Langkah berikutnya

1. Isi target bulan berjalan, lalu bandingkan hasilnya dengan laporan yang dipakai sekarang untuk satu bulan yang sudah berakhir.
2. Putuskan apakah Direktur atau Pemilik perlu melihat laba kotor.

## 2026-12-26 — Pusat Panduan & Friction-to-Feature

Panduan ditulis sekali di [docs/tutorials](docs/tutorials/README.md), dibaca di aplikasi lewat **?** atau Pusat Panduan. Setiap kasus yang ditulis juga mencatat bagian yang ribet, sehingga penulisan panduan menghasilkan daftar perbaikan.

| Gelombang | Isi | Keadaan |
|---|---|---|
| 0 | Peta 745 menu, 114 kasus, alat pemeriksa, halaman Pusat Panduan, tombol **?**, dan 3 kasus contoh | Selesai, dipasang 26 Desember 2026 |
| 1 | Kasus harian (L1) untuk Penjualan, Admin Sales & CS, Finance, dan Gudang | Selesai ditulis 26 Desember 2026; menunggu dibaca orang dari tiap bagian |
| 2 | Satu kasus harian untuk tujuh peran sisanya, serta diskon di bawah batas dan barang datang sebagian | Selesai ditulis 26 Desember 2026; menunggu dibaca orang dari tiap bagian |
| 3 | Kesembilan rantai lintas peran | Selesai ditulis 26 Desember 2026; menunggu dibaca orang dari tiap bagian |
| 4 | Kasus khusus (L3) per peran | 22 dari 27 selesai ditulis 26 Desember 2026, dan menunggu dibaca orang dari tiap bagian; lima sisanya menunggu fitur |
| 5 | Variasi (L2), kendali (L4), dan kasus harian sisanya | Belum |
| Menunggu fitur | 11 kasus | Ditulis setelah fiturnya ada |

### Peluang penyederhanaan

Lima yang terpenting sudah diperbaiki dan dipasang. Sisanya belum dikerjakan dan tidak memerlukan AI. Daftarnya disimpan di luar repo; [cara memakainya](docs/tutorials/README.md#daftar-peluang-disimpan-terpisah).

## 2026-12-26 — SDM Terpadu

Karyawan, departemen, jabatan, absensi, cuti, dan slip tetap memakai data yang sudah ada; tidak ada daftar karyawan kedua. Peta pakai ulangnya ada di [HCM_REUSE_VS_GAP_MAP](docs/hcm/HCM_REUSE_VS_GAP_MAP.md) dan rancangannya di [docs/hcm](docs/hcm/ARCHITECTURE.md).

| Gelombang | Isi | Keadaan |
|---|---|---|
| 0 | Audit kode dan peta pakai ulang | Selesai |
| 1 | Data pribadi tersamar, dokumen, aset, absensi, koreksi, hak cuti, pengganti penyetuju, masuk dan keluar kerja, Kepegawaian Saya, dan dasbor SDM | Selesai ditulis dan diuji dengan data contoh; belum dipasang |
| 2 | Kendali dan pemeriksaan penggajian, komisi, reimbursement, dan kasbon | Selesai ditulis dan diuji dengan data contoh; belum dipasang |
| 3 | Penilaian berbobot, beban kerja, keahlian, pelatihan, perekrutan, survei tanpa nama, simulasi tim, dan dasbor Pimpinan SDM | Selesai ditulis dan diuji dengan data contoh; belum dipasang |

### Langkah berikutnya

1. Tinjau **Kebijakan SDM** tiap perusahaan sebelum dipakai karyawan.
2. Coba impor dengan berkas dari mesin absen yang sebenarnya.
3. Pasang kunci sandi data pribadi, simpan salinannya di tempat terpisah, lalu klik **Aktifkan Sandi**.
4. Cocokkan tarif pajak dan BPJS dengan peraturan resminya di **Pemeriksaan Tarif**, lalu nyalakan pemeriksaan gaji.
5. Bandingkan satu bulan gaji dan komisi dengan hitungan yang dipakai sekarang sebelum dijadikan dasar pembayaran.
6. Isi bobot penilaian tiap templat dan tandai keahlian yang penting bagi usaha.
7. Coba bantuan AI perekrutan dengan penyedia yang sebenarnya sebelum dinyalakan untuk tim.

## 2026-12-30 — Petunjuk yang bisa diklik

Setiap petunjuk yang menyuruh ke layar lain membawa pembacanya ke sana, sesuai haknya. Hasil pemeriksaannya ada di [docs/ux](docs/ux/ACTIONABLE_GUIDANCE_AUDIT.md) dan cara memakainya di [standar panduan](docs/STANDAR_PANDUAN_PENGGUNA.md#5-petunjuk-yang-bisa-diklik).

| Gelombang | Isi | Keadaan |
|---|---|---|
| 0 | Audit 120 modul, pembantu galat, dan pengenal jalur menu | Selesai |
| 1 | Pesan galat dan validasi | Selesai |
| 2 | Banner, penjelasan di formulir, dan layar kosong | Selesai |
| 3 | Panduan, bantuan isian, pesan, aktivitas, dan pemberitahuan | Selesai |
| Penjaga | `scripts/check_actionable_guidance.py` dan ujinya | Selesai |

### Langkah berikutnya

1. Beri layar sendiri untuk alasan hambatan produksi, lalu sambungkan galatnya.
2. Jalankan skrip penjaga di CI bila alur pemeriksaan kode selain situs tutorial sudah ada.

## 2026-12-31 — Penjelasan tindakan

Orang tahu akibat sebuah tombol sebelum menekannya. Hasil pemeriksaannya ada di [docs/ux](docs/ux/CONTEXTUAL_ACTION_INTELLIGENCE_AUDIT.md) dan cara menulisnya di [standar panduan](docs/STANDAR_PANDUAN_PENGGUNA.md#8-penjelasan-tindakan).

| Gelombang | Isi | Keadaan |
|---|---|---|
| 0 | Audit 2.350 tombol dan 239 tindakan menu di database berisi semua modul | Selesai |
| 1 | Katalog, tooltip, dialog konfirmasi, dan pilihan "jangan tanya lagi" | Selesai |
| 2 | Penjelasan tombol ClickERP dan tombol bawaan yang dipakai | Selesai |
| 3 | Komponen layar: Barcode, Shop Floor, rekonsiliasi, kampanye, dan jadwal kerja | Selesai |
| Penjaga | `scripts/check_action_explanations.py`, ujinya, dan uji yang membandingkan isi dialog dengan hasilnya | Selesai |

### Langkah berikutnya

1. Jelaskan 85 tombol modul bawaan yang jarang dipakai (gamifikasi, SMS massal, passkey, dan sejenisnya) bila modulnya mulai dipakai.
2. Beri jalan mundur untuk tindakan yang belum punya, mulai dari yang paling sering keliru.

## 2026-12-31 — Pemandu Persiapan

Perusahaan baru tahu apa yang masih kurang sebelum mulai memakai ClickERP, tanpa membaca dokumen panjang.

| Tahap | Isi | Keadaan |
|---|---|---|
| 1 | Halaman pemandu dan pemeriksanya (`clickerp_setup`) | Selesai |
| 2 | Profil perusahaan: satu berkas yang dibandingkan dulu, lalu diterapkan per bagian, dan bisa dikembalikan | Selesai |
| 3 | Isi profil untuk perusahaan pertama, disimpan di luar repositori | Berikutnya |
| 4 | Sambungan ke pemindahan data lama, dan gladi dengan data sungguhan | Menunggu cara pemindahannya dipilih |
| 5 | Pindah ke server sungguhan | Menunggu tahap 4 |

## 2027-01-01 — Setujui dengan Perubahan

Penyetuju membetulkan angkanya lalu menyetujui, tanpa menolak dan menunggu diajukan ulang.

| Tahap | Isi | Keadaan |
|---|---|---|
| 1 | Mesin bersama, permintaan umum, order pembelian, dan kenaikannya | Selesai |
| 2 | Kasbon, koreksi absen, tambahan orang; catatan untuk cuti, lembur, dan pengeluaran | Selesai |
| 3 | Pengembalian dana, pembayaran dan batch, harga khusus Inquiry, koreksi kinerja, PJ proyek pasar | Selesai |

### Langkah berikutnya

1. Batas wewenang per nominal untuk tiap penyetuju, sehingga kenaikan nilai bisa naik ke penyetuju berikutnya.
2. Syarat jumlah minimum pada harga khusus Inquiry, seperti di pengajuan diskon.

## 2027-01-02 — Migrasi Pintar

Pindah dari sistem lama tanpa kehilangan riwayat, dan tanpa menebak hal yang meragukan. Ini mengisi tahap 4 Pemandu Persiapan.

| Tahap | Isi | Keadaan |
|---|---|---|
| 0 | Uji teknis dengan data tiruan | Selesai |
| 1 | Pemandu, pengguna, pelanggan, vendor, Meja Konfirmasi | Selesai |
| 2 | Produk, harga pemasok, nomor seri, Lembar Hitung Stok, masa berlaku harga | Selesai |
| 3 | Pembelian, penjualan, kiriman, faktur, peluang, garansi, perbaikan, brosur, dan lampiran | Selesai |
| 4 | Gladi penuh bersama orangnya, lalu hari pindah | Berikutnya |
| Nanti | Saldo awal, piutang, dan utang | Dirancang terpisah |
