# Laporan Penjualan & Pemasaran

Modul `clickerp_sales_marketing_report` menghitung kinerja penjualan dari dokumen yang sudah ada: penawaran, pesanan, pengiriman, faktur, pembayaran, peluang, dan tiket. Tidak ada impor, tidak ada isian ulang transaksi, dan tidak ada daftar sales atau pelanggan sendiri. Yang dikelola di sini hanya target, pengaturan, dan laporan terkunci.

[← Semua dokumen](README.md) · [Ringkasan untuk pengguna](modul/penjualan-layanan.md#laporan-penjualan) · [Audit arsitektur](../SALES_MARKETING_REPORT_ARCHITECTURE_AUDIT.md)

## 1. Layar

| Layar | Isi | Yang bisa membuka |
|---|---|---|
| **Dasbor Eksekutif** | Angka utama, hal yang perlu keputusan, tren 12 bulan, antrean, funnel, kinerja sales, konsentrasi, risiko pelanggan | Pemegang hak seluruh perusahaan |
| **Laporan Tim** | Ringkasan, target, funnel, konversi, menang dan kalah, piutang, retensi, semua metrik, kunci periode | Seluruh perusahaan, dan ketua tim untuk timnya |
| **Scorecard Sales** | Target, skor, dan semua metrik satu orang, dengan jumlah data di balik tiap angka | Pemiliknya, ketua timnya, atasannya |
| **Target** | Target dan bobot per perusahaan, tim, atau orang | Pengelola target; sales melihat miliknya |

Klik angka di **Semua Metrik** untuk melihat dokumen pembentuknya. Dokumennya hanya bisa dibuka oleh yang memang berhak atas dokumen itu.

## 2. Aturan yang berlaku untuk semua angka

- Hari dan bulan mengikuti `Asia/Jakarta`.
- Rupiah dan rasio dihitung dengan `Decimal`. Rasio disimpan 6 desimal, dibulatkan setengah ke atas; layar menampilkan satu desimal. Rupiah tidak dibulatkan sebelum ditampilkan.
- Rasio total = jumlah pembilang ÷ jumlah penyebut, bukan rata-rata persentase.
- Nilai penjualan sebelum pajak. Kas dan piutang termasuk pajak, karena itulah yang diterima dan ditagih.
- Periode berjalan dibandingkan dengan bagian yang sama panjangnya pada periode lalu dan tahun lalu. Tanpa riwayat, pembandingnya ditulis tidak tersedia.
- Penawaran, pesanan, dan faktur dihitung menurut himpunan dokumennya masing-masing, jadi pengiriman atau pembayaran sebagian tidak menggandakan nilai.
- Hasil dihitung untuk sales yang memegang pesanan **pada tanggal transaksinya** menurut Riwayat PJ. Faktur tidak punya riwayat, jadi memakai sales yang tertulis di faktur.
- Tidak ada AI dalam perhitungan.
- Layar menampilkan rekapan yang sudah siap beserta jamnya. Bila ada dokumen, target, atau pengaturan yang berubah sejak itu, atau harinya sudah berganti, hitungan baru berjalan di belakang dan angkanya berganti sendiri. Rekapan yang belum berumur 5 menit tidak dihitung ulang karena dokumen. **Perbarui** menghitung saat itu juga.
- Rekapan disiapkan sistem setiap 2 jam: bulan ini, bulan lalu, kuartal ini, dan tahun ini bila ada yang berubah, lalu periode lama yang belum ada, paling jauh 3 tahun ke belakang. Yang belum sempat disiapkan dihitung saat pertama kali dibuka.
- Satu rekapan dipakai semua yang berhak membukanya. Hak lihat dan hak biaya diperiksa setiap kali dibuka, jadi perubahan hak dan penguncian periode langsung berlaku.
- Ekspor dan **Kunci Periode** selalu menghitung langsung, tidak memakai hasil tersimpan.

Keadaan angka: **Data tidak tersedia** (belum ada datanya), **Belum didukung** (sumbernya belum ada atau belum diatur), **Estimasi**, dan **Perlu hak lihat biaya**. Keempatnya tidak pernah diganti dengan nol.

## 3. Rumus

Nama, rumus, dan sumber setiap metrik ada di satu tempat, `lib/metrics.py`, dan tampil di layar lewat tanda tanya di kartunya. Yang sering ditanyakan:

| Metrik | Aturan |
|---|---|
| SQ | Dihitung sekali pada kiriman pertama, berapa pun revisinya. Draf tidak dihitung |
| SO terhadap SQ | SO periode ini ÷ SQ periode ini. SO bisa berasal dari SQ bulan lalu |
| Konversi 30/60/90 Hari | SQ yang sama diikuti sampai menjadi SO. SQ yang belum cukup umur tidak dihitung, dan jumlahnya disebut |
| Kas Diterima | Hanya bagian pembayaran yang masuk akun kas atau bank. Pajak yang dipotong pelanggan bukan kas |
| Faktur Lunas | Lunas karena pembayaran. Faktur yang ditutup nota kredit tidak ikut |
| Pelanggan Baru | Belum punya faktur lunas sebelum SO pertamanya pada periode ini. Kontak satu perusahaan dan kontak yang sudah digabung dihitung satu pelanggan |
| Laba Kotor | HPP diambil dari sumber paling nyata: jurnal HPP, lalu nilai stok terkirim, lalu pembelian yang tertaut, lalu modal di pesanan, lalu modal produk. Dua yang terakhir ditandai **Estimasi**. Baris tanpa HPP dikeluarkan dan disebutkan |
| Win Rate | Satu peluang dihitung sekali. Penawaran yang masih terbuka tidak dihitung kalah. SO yang batal setelah konfirmasi dicatat sebagai SO Batal, bukan kalah |
| Umur Piutang | Saldo per jatuh tempo pada akhir periode, setelah pembayaran sebagian |
| Risiko Berhenti | Jeda sejak pembelian terakhir lebih dari 1,5 kali siklus pelanggan itu sendiri. Perlu 3 tanggal beli |
| Cross-sell | Perlu kategori aksesori atau jasa kalibrasi dipilih di **Pengaturan Laporan** |
| Kepuasan Pelanggan | Dari penilaian tiket Helpdesk, hanya untuk seluruh perusahaan |

## 4. Target dan skor

Satu target berlaku untuk satu orang, tim, atau perusahaan pada satu bulan atau satu tahun. Jumlah bobotnya harus 100%.

1. Target yang dipakai: target bulanan, lalu target tahunan (penjumlahan dibagi 12, persentase tetap), lalu jumlah target tingkat di bawahnya **tanpa skor**.
2. Capaian = hasil ÷ target, antara 0% dan 120%. Untuk metrik yang makin kecil makin baik: target ÷ hasil.
3. Skor = jumlah (capaian × bobot) ÷ jumlah bobot yang bisa dinilai.

| Keadaan | Perlakuan |
|---|---|
| Targetnya nol | Tidak dinilai |
| Tidak ada transaksi | Nilai jumlah tetap 0. Rasio tanpa penyebut tidak dinilai |
| Jumlah data di bawah batas minimum | Tidak dinilai, dan alasannya tampil |
| Metrik yang tidak relevan | Tidak dimasukkan ke target |
| Masuk di tengah periode | Faktor prorata mengecilkan target yang berupa jumlah, bukan persentase |
| Bobot yang bisa dinilai kurang dari 60% | Skor ditahan |

Batas 120% dan 60% bisa diubah di **Pengaturan Laporan**. Setiap perubahan menaikkan versi pengaturan dan tercatat.

## 5. Mengunci periode

Periode bisa dikunci mulai hari pertama sesudah berakhir. Laporan perusahaan, setiap tim, dan setiap sales disimpan sekaligus; bila satu gagal, tidak ada yang tersimpan. Yang disimpan: angka, dokumen pembentuk, target, bobot, pengaturan, dan versi perhitungan. PostgreSQL menolak perubahan dan penghapusannya.

Koreksi dibuat lewat **Buat Revisi** dengan alasan. Nomornya sama dengan akhiran `-R1`, dan versi lama tetap bisa dibuka.

Format nomor bawaan `SM.{seq:03d}/A1/{company_code}/{roman_month}/{year}`. Nomor urut berjalan per perusahaan per tahun. Kode perusahaan diisi saat penguncian pertama.

**Tanda tangan dan persetujuan** memakai modul yang ada, dipasang di `clickerp_roles`. **Minta Tanda Tangan** menyiapkan PDF untuk Manajer Penjualan lalu Direktur. PDF ini tidak memuat laba kotor, karena dibaca lebih banyak orang. Gerbang persetujuan sebelum mengunci tersedia dan mati sejak awal (Persetujuan ▸ Konfigurasi ▸ Gerbang Persetujuan).

## 6. Ekspor

PDF, XLSX, dan CSV memakai hasil yang sama dengan layar. Periode terkunci memakai angka yang tersimpan; periode berjalan ditandai **SEMENTARA**. CSV memakai titik koma dan koma desimal. Teks yang diawali `=`, `+`, `-`, atau `@` diberi tanda petik supaya tidak dijalankan sebagai rumus.

## 7. Izin

Semua izin diperiksa di server, termasuk saat ekspor dan telusur dokumen.

| Grup | Hak | Paket peran |
|---|---|---|
| Data Sendiri | Scorecard sendiri. Ketua tim dan atasan otomatis melihat bawahannya | Otomatis bagi semua pengguna Penjualan |
| Seluruh Perusahaan | Semua tim dan sales, Dasbor Eksekutif | Manajer Penjualan, Direktur atau Pemilik |
| Kelola Target | Target tim yang dipimpin; semua target bila punya hak Seluruh Perusahaan | Manajer Penjualan, Direktur atau Pemilik |
| Ekspor | PDF, XLSX, CSV untuk data yang boleh dilihat | Manajer Penjualan, Direktur atau Pemilik |
| Kunci Periode | Mengunci, merevisi, pengaturan, catatan tindakan | Direktur atau Pemilik |
| Administrator | Semuanya | Administrator ClickERP |

Laba kotor hanya untuk pemegang hak lihat biaya. Manajer Penjualan dan Direktur atau Pemilik memilikinya secara bawaan.

## 8. Untuk pengembang

| Berkas | Isi |
|---|---|
| `models/facts.py` | Membaca dokumen menjadi fakta, satu kali per perusahaan |
| `models/engine.py`, `lib/analytics.py` | Semua rumus |
| `models/target.py`, `lib/scoring.py` | Target dan skor |
| `models/report.py` | Menyusun hasil satu cakupan, menutup angka biaya |
| `models/snapshot.py` | Penguncian, nomor, revisi |
| `models/page.py`, `static/src/report` | Layar. Peramban tidak menghitung apa pun |
| `models/ready.py`, `data/cron.xml` | Rekapan siap pakai: menyimpan, mengenali perubahan, dan menyiapkannya di belakang layar |
| `models/export.py`, `report/report.xml` | Berkas |
| `models/access.py` | Pemeriksaan hak |

Menambah metrik: daftarkan di `lib/metrics.py`, hitung di `models/engine.py`, tambah tes, lalu naikkan `ENGINE_VERSION`. Tabel sumber baru didaftarkan juga di `SOURCES` (`models/ready.py`), supaya perubahannya memicu hitungan ulang; ada tes yang menjaganya.

Modul ini menambah dua kolom pada pesanan, `first_confirmed_at` dan `cancelled_at`, yang diisi sistem.

## 9. Batasan saat ini

- Pesaing diketahui dari jendela **Tutup Peluang**, lalu dari pengajuan harga. Kekalahan yang ditutup sebelum 28 Desember 2026 tidak punya isian itu.
- Waktu pembatalan pesanan baru tercatat sejak modul dipasang. Pembatalan lama memakai perkiraan dan ditandai.
- Kepuasan pelanggan tidak bisa dihubungkan ke sales.
- Nomor karyawan memakai nomor badge karena belum ada isian khusus. Hanya pemiliknya dan petugas SDM yang melihatnya.
- Hasil penjualan belum menjadi saran di Insights.
- Pembayaran tanpa jurnal tidak dihitung sebagai kas, dan jumlahnya disebutkan.
