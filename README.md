<div align="center">

<img src="docs/assets/hero.svg" alt="ClickERP: ERP yang menunjukkan langkah berikutnya" width="100%">

<img alt="Status: pengembangan aktif" src="https://img.shields.io/badge/Status-pengembangan%20aktif-6552c8?style=flat-square">
<img alt="Modul: 122" src="https://img.shields.io/badge/Modul-122-6552c8?style=flat-square">
<img alt="Tes otomatis: 1.800+" src="https://img.shields.io/badge/Tes%20otomatis-1.800%2B-1d7a5c?style=flat-square">
<img alt="Bahasa: Indonesia" src="https://img.shields.io/badge/Bahasa-Indonesia-3a62c8?style=flat-square">
<img alt="Lisensi: LGPL-3" src="https://img.shields.io/badge/Lisensi-LGPL--3-5f6377?style=flat-square">

**[Pembaruan Terbaru](#pembaruan-terbaru)** · **[Lihat layarnya](#lihat-layarnya)** · **[Aplikasi](#aplikasi)** · **[Product Intelligence](#product-intelligence)** · **[Memulai](#memulai)** · **[Tutorial](https://kundiharto.github.io/ClickERP/)** · **[Dokumentasi](docs/README.md)** · **[Status](#status-dan-batasan)**

</div>

---

ERP pada umumnya berhenti di pencatatan. **ClickERP membantu mengambil langkah berikutnya:** menemukan hal yang janggal, menyarankan tindakan, lalu menjalankannya setelah Anda setujui. Semuanya berbahasa Indonesia, dengan pajak, penggajian, dan alamat Indonesia di dalamnya.

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/layar/ringkasan.gelap.webp"><img src="docs/assets/layar/ringkasan.webp" alt="Ringkasan ClickERP: pendapatan, perkiraan enam bulan, target, perjalanan Inquiry sampai lunas, dan peta pengiriman per provinsi" width="100%"></picture>

## Pembaruan Terbaru

| Waktu | Yang baru |
|:---|:---|
| 1 Januari 2027, 10.47 WIB | **Setujui dengan Perubahan.** Penyetuju membetulkan jumlah atau nominalnya lalu langsung menyetujui, tanpa menolak dan menunggu diajukan ulang. Yang diminta tetap tercatat. [Panduan](docs/modul/produktivitas.md#setujui-dengan-perubahan) |
| 1 Januari 2027, 10.37 WIB | **Surat penawaran mengikuti bahasa pelanggan.** Indonesia, atau Inggris untuk pelanggan asing, tanpa langkah tambahan bagi sales. [Panduan](docs/modul/penjualan-layanan.md#penawaran) |
| 1 Januari 2027, 00.36 WIB | **Isi pengaturan sekaligus dari satu berkas profil.** Perubahannya dilihat dulu, diterapkan per bagian, dan bisa dikembalikan. Kata sandi ditolak dari berkasnya. [Panduan](docs/modul/fondasi.md#profil-perusahaan) |
| 31 Desember 2026, 20.13 WIB | **Pemandu Persiapan menunjukkan apa yang belum siap.** ClickERP memeriksa datanya sendiri, menyebut siapa yang mengerjakannya, dan membuka halamannya. [Panduan](docs/modul/fondasi.md#pemandu-persiapan) |
| 31 Desember 2026, 15.45 WIB | **Database baru langsung siap untuk perusahaan Indonesia.** Rupiah, bagan akun, pajak, dan cara menilai persediaannya terisi sejak pemasangan. Urutan persiapannya sudah dicoba dari kosong sampai uang masuk. [Panduan](docs/INSTALASI.md#4-siapkan-perusahaan) |
| 31 Desember 2026, 14.39 WIB | **Akibat sebuah tombol terbaca sebelum ditekan.** Tindakan yang menyentuh stok, uang, atau pesan keluar bertanya dulu, dengan angka dokumennya. Yang mudah dikoreksi tetap langsung berjalan. [Panduan](docs/modul/fondasi.md#penjelasan-sebelum-menekan-tombol) |
| 30 Desember 2026, 08.15 WIB | **Petunjuk kini bisa diklik.** Pesan yang menyuruh ke layar lain membawa Anda langsung ke sana, sesuai hak akses. Yang tidak berhak bisa meminta bantuan rekan yang berwenang dengan satu klik. [Panduan](docs/modul/fondasi.md#petunjuk-yang-bisa-diklik) |
| 30 Desember 2026, 03.19 WIB | **Foto yang disetujui langsung menjadi foto produk, dan brosurnya jadi dalam satu klik.** Brosur dan katalog kini berfoto dan memakai logo perusahaan. Tenggat materi dan rencana terbit terlihat di satu kalender. [Panduan](docs/modul/clickpublish.md#foto-produk) |
| 29 Desember 2026, 22.45 WIB | **Minta foto, brosur, atau halaman website dari dokumen mana pun.** Data produknya ikut terkirim, dan pemohon dikabari saat selesai. Kesiapan produk dan keadaannya di tiap website terlihat di ClickPublish. [Panduan](docs/modul/clickpublish.md) |
| 29 Desember 2026, 22.45 WIB | **Yang disetujui tetap yang tayang.** Website, kata kunci, dan versi aset ikut disetujui. Produk yang dilarang tampil benar-benar tertahan, dan alamat lama tersimpan. [Panduan](docs/product-intelligence-content.md) |

**[Lihat semua pembaruan →](CHANGELOG.md)**

## Mengapa ClickERP

<table>
<tr>
<td width="50%" valign="top"><b>🧭 Selalu ada petunjuk</b><br><br>Formulir menunjukkan keadaannya, langkah berikutnya, dan tombol yang perlu ditekan.<br><br><a href="docs/STANDAR_PANDUAN_PENGGUNA.md">Standar panduan</a></td>
<td width="50%" valign="top"><b>⚡ Sedikit mengetik</b><br><br>Paling banyak lima isian wajib saat membuat draf. Sisanya ditempel, diseret, atau terisi dari data yang ada.<br><br><a href="docs/STANDAR_ZERO_FRICTION.md">Standar Zero-Friction</a></td>
</tr>
<tr>
<td width="50%" valign="top"><b>🤖 AI yang meminta izin</b><br><br>AI memakai hak akses pengguna dan mengusulkan perubahan. Manusia yang memutuskan.<br><br><a href="docs/ai-native.md">Cara kerja AI</a></td>
<td width="50%" valign="top"><b>🇮🇩 Dibuat untuk Indonesia</b><br><br>PPN, PPh, BPJS, THR, dan wilayah sampai kelurahan.<br><br><a href="docs/pajak-indonesia.md">Pajak Indonesia</a></td>
</tr>
<tr>
<td width="50%" valign="top"><b>🔗 Satu sistem</b><br><br>Penawaran, stok, faktur, tiket, dan dokumen saling terhubung tanpa entri ulang.<br><br><a href="docs/KONVENSI_INTEGRASI.md">Integrasi antarmodul</a></td>
<td width="50%" valign="top"><b>🔒 Aman sejak awal</b><br><br>Hak akses per peran, data terpisah per perusahaan, dan persetujuan untuk tindakan berisiko.<br><br><a href="docs/IZIN_DAN_PERAN.md">Izin dan peran</a></td>
</tr>
</table>

## Lihat layarnya

Semua gambar diambil dari ClickERP yang berjalan. Nama dan angkanya data contoh.

### Insights: yang perlu ditangani lebih dulu

Masalah dan peluang ditemukan dari dokumen yang ada, lalu dokumennya bisa langsung dibuka dari sana. [Baca panduannya](docs/insights/README.md)

<img src="docs/assets/layar/insights.webp" alt="Insights: daftar rekomendasi menurut prioritas, dengan faktur yang melewati jatuh tempo terbuka di sampingnya" width="100%">

### Laporan Penjualan: angka beserta langkah berikutnya

Target, laba, piutang, dan risiko pelanggan dihitung sendiri dari dokumen, disertai hal yang perlu diputuskan. [Baca panduannya](docs/modul/penjualan-layanan.md#laporan-penjualan)

<img src="docs/assets/layar/laporan-penjualan.webp" alt="Laporan Penjualan: penjualan bersih, kas diterima, margin, win rate, dan daftar yang perlu keputusan" width="100%">

### Pekerjaan sehari-hari

Diambil dari [Tutorial ClickERP](https://kundiharto.github.io/ClickERP/); angka oranye menandai bagian yang dijelaskan di sana.

<table>
<tr>
<td width="50%" valign="top"><picture><source media="(prefers-color-scheme: dark)" srcset="tutorial/src/assets/layar/penjualan/04-siap-kirim.gelap.webp"><img src="tutorial/src/assets/layar/penjualan/04-siap-kirim.webp" alt="Formulir penawaran dengan kotak Langkah Anda di atasnya" width="100%"></picture><br><b>Penawaran</b><br>“Langkah Anda” menyebut apa yang dilakukan berikutnya.</td>
<td width="50%" valign="top"><picture><source media="(prefers-color-scheme: dark)" srcset="tutorial/src/assets/layar/bank/03-pratinjau.gelap.webp"><img src="tutorial/src/assets/layar/bank/03-pratinjau.webp" alt="Pratinjau rekonsiliasi bank otomatis" width="100%"></picture><br><b>Rekonsiliasi bank</b><br>Pasangan yang cocok sudah tercentang; Anda tinggal memeriksa.</td>
</tr>
<tr>
<td width="50%" valign="top"><picture><source media="(prefers-color-scheme: dark)" srcset="tutorial/src/assets/layar/inquiry/02-kelayakan.gelap.webp"><img src="tutorial/src/assets/layar/inquiry/02-kelayakan.webp" alt="Jendela kebutuhan Inquiry dengan rekomendasi harga dan kelayakan produk" width="100%"></picture><br><b>Harga di Inquiry</b><br>Harga lantai, rekomendasi, dan daftar berdampingan.</td>
<td width="50%" valign="top"><picture><source media="(prefers-color-scheme: dark)" srcset="tutorial/src/assets/layar/shop-floor/03-berjalan.gelap.webp"><img src="tutorial/src/assets/layar/shop-floor/03-berjalan.webp" alt="Layar Shop Floor dengan komponen, jumlah, dan tombol Tandai Selesai" width="100%"></picture><br><b>Shop Floor</b><br>Satu kartu untuk satu pekerjaan operator produksi.</td>
</tr>
<tr>
<td width="50%" valign="top"><picture><source media="(prefers-color-scheme: dark)" srcset="tutorial/src/assets/layar/kinerja-kerja/10-ringkasan.gelap.webp"><img src="tutorial/src/assets/layar/kinerja-kerja/10-ringkasan.webp" alt="Ringkasan Kinerja: SLA, kecepatan, kualitas, dan hambatan" width="100%"></picture><br><b>Kinerja Kerja</b><br>Ketepatan waktu dan hambatan dari pekerjaan yang tercatat.</td>
<td width="50%" valign="top"><picture><source media="(prefers-color-scheme: dark)" srcset="tutorial/src/assets/layar/payroll/04-slip.gelap.webp"><img src="tutorial/src/assets/layar/payroll/04-slip.webp" alt="Slip gaji dengan rincian BPJS, PPh 21, dan gaji bersih" width="100%"></picture><br><b>Payroll</b><br>BPJS dan PPh 21 terurai baris demi baris.</td>
</tr>
</table>

## Aplikasi

122 modul dalam tujuh kelompok ditambah Product Intelligence. Klik nama kelompok untuk membukanya; setiap modul punya tautan ke dokumennya.

<details open>
<summary><b>💰&nbsp; Keuangan dan akuntansi</b> · 21 modul</summary>
<br>

| Modul | Fungsi | Dokumen |
|:---|:---|:---:|
| **Laporan Keuangan**<br><sub><code>clickerp_account_reports</code></sub> | Neraca, Laba Rugi, Buku Besar, Umur Piutang/Hutang, Ringkasan Eksekutif | [Baca](docs/modul/keuangan.md#laporan-keuangan) |
| **Arus Kas & Laporan Pajak**<br><sub><code>clickerp_account_reports_extra</code></sub> | Arus kas metode langsung dan rekap pajak per kode | [Baca](docs/modul/keuangan.md#arus-kas-dan-laporan-pajak) |
| **Prakiraan Arus Kas**<br><sub><code>clickerp_cash_forecast</code></sub> | Saldo 13 minggu ke depan dari piutang, utang, gaji, pajak, dan angsuran, dengan batas aman. Beserta jadwal pembayaran dan tagihan rutin | [Baca](docs/modul/keuangan.md#prakiraan-arus-kas) |
| **Aset Tetap**<br><sub><code>clickerp_account_asset</code></sub> | Pencatatan aset, penyusutan, dan pelepasan | [Baca](docs/modul/keuangan.md#aset-tetap-dan-penyusutan) |
| **Anggaran**<br><sub><code>clickerp_account_budget</code></sub> | Dianggarkan, tercapai, teoritis, dan revisi | [Baca](docs/modul/keuangan.md#anggaran-analitik) |
| **Penutupan Buku**<br><sub><code>clickerp_account_closing</code></sub> | Daftar periksa, entri penutup, penguncian per bulan atau tahun | [Baca](docs/modul/keuangan.md#penutupan-tahun-buku) |
| **Penangguhan**<br><sub><code>clickerp_account_deferred</code></sub> | Pendapatan diterima di muka dan beban dibayar di muka | [Baca](docs/modul/keuangan.md#pendapatan-dan-beban-ditangguhkan) |
| **Tindak Lanjut Piutang**<br><sub><code>clickerp_account_followup</code></sub> | Pengingat bertingkat untuk faktur jatuh tempo | [Baca](docs/modul/keuangan.md#tindak-lanjut-piutang) |
| **Pinjaman**<br><sub><code>clickerp_account_loan</code></sub> | Jadwal angsuran dan jurnal otomatis | [Baca](docs/modul/keuangan.md#pinjaman) |
| **Impor Mutasi Bank**<br><sub><code>clickerp_bank_import</code></sub> | CAMT.053, CSV, XLSX, OFX, dan QIF | [Baca](docs/modul/keuangan.md#impor-mutasi-bank) |
| **Kas Kecil**<br><sub><code>clickerp_petty_cash</code></sub> | Pengeluaran tunai beserta bonnya, isi ulang, dan hitung laci dengan selisih yang diputuskan orang lain | [Baca](docs/modul/keuangan.md#kas-kecil) |
| **Rekonsiliasi Bank**<br><sub><code>clickerp_bank_reconcile</code></sub> | Pencocokan bank dengan faktur, termasuk mata uang asing dan transfer gabungan | [Baca](docs/modul/keuangan.md#rekonsiliasi-bank) |
| **Uang Masuk & Pengembalian**<br><sub><code>clickerp_money_control</code></sub> | Pemilik uang masuk yang belum dikenal, bayar ganda, serta pengembalian dana dari pengajuan sampai cocok dengan mutasi bank | [Baca](docs/modul/keuangan.md#uang-masuk-dan-pengembalian) |
| **Biaya Impor ke Nilai Stok**<br><sub><code>clickerp_landed_cost</code></sub> | Ongkos kirim dan bea masuk dibagi ke nilai barang yang diterima | [Baca](docs/modul/keuangan.md#biaya-impor-ke-nilai-stok) |
| **Pembayaran Batch**<br><sub><code>clickerp_payment_batch</code></sub> | Pembayaran berkelompok dan berkas untuk bank | [Baca](docs/modul/keuangan.md#pembayaran-batch) |
| **Kendali Keuangan**<br><sub><code>clickerp_finance_control</code></sub> | Persetujuan pembayaran keluar, jurnal manual, dan nota kredit, serta jejak audit, dalam satu halaman | [Baca](docs/modul/keuangan.md#kendali-keuangan) |
| **Format Order Pembelian**<br><sub><code>clickerp_purchase_print</code></sub> | Surat order pembelian berformat perusahaan, dengan syarat dan kolom tanda tangan | [Baca](docs/modul/keuangan.md#format-order-pembelian) |
| **Pencocokan Tagihan Vendor**<br><sub><code>clickerp_purchase_match</code></sub> | Tagihan dibandingkan dengan order dan barang diterima | [Baca](docs/modul/keuangan.md#pencocokan-tagihan-vendor) |
| **Kurs Otomatis**<br><sub><code>clickerp_currency_rate</code></sub> | Kurs harian Bank Indonesia masuk sendiri ke tabel kurs | [Baca](docs/modul/keuangan.md#kurs-otomatis) |
| **Digitalisasi Faktur**<br><sub><code>clickerp_invoice_ai</code></sub> | Tagihan vendor dari PDF atau gambar menjadi draf | [Baca](docs/modul/keuangan.md#digitalisasi-faktur) |
| **Baca Struk Pengeluaran**<br><sub><code>clickerp_expense_ai</code></sub> | Foto struk menjadi draf pengeluaran karyawan | [Baca](docs/modul/keuangan.md#baca-struk-pengeluaran) |

[Panduan lengkap Keuangan dan akuntansi →](docs/modul/keuangan.md)

</details>

<details>
<summary><b>🇮🇩&nbsp; Lokalisasi Indonesia</b> · 4 modul</summary>
<br>

| Modul | Fungsi | Dokumen |
|:---|:---|:---:|
| **Pajak Indonesia**<br><sub><code>clickerp_l10n_id_tax</code></sub> | PPN masa, PPh 21/22/23/4(2), bukti potong, dan impor nomor dari Coretax | [Baca](docs/pajak-indonesia.md) |
| **PPh yang Dipotong Pelanggan**<br><sub><code>clickerp_bank_tax</code></sub> | Potongan PPh dikenali saat transfer dicocokkan, dan bukti potongnya ditagih | [Baca](docs/pajak-indonesia.md#pph-yang-dipotong-pelanggan) |
| **Payroll Indonesia**<br><sub><code>clickerp_payroll_id</code></sub> | BPJS, PPh 21 (TER), THR, dan rekap pajak tahunan | [Baca](docs/modul/sdm.md#payroll-indonesia) |
| **Mesin Alamat**<br><sub><code>clickerp_address</code></sub> | Wilayah sampai kelurahan dan kode pos, tempel alamat | [Baca](docs/address-engine.md) |

[Panduan lengkap Lokalisasi Indonesia →](docs/pajak-indonesia.md)

</details>

<details>
<summary><b>🤝&nbsp; Penjualan, pemasaran, dan layanan</b> · 33 modul</summary>
<br>

| Modul | Fungsi | Dokumen |
|:---|:---|:---:|
| **Penawaran**<br><sub><code>clickerp_quotation</code></sub> | Surat penawaran bermerek perusahaan dalam bahasa pelanggannya, dengan identitas dan templat pesan salesperson, dikirim beserta brosur produk, status stok yang mengikuti stok sebenarnya, pengajuan diskon, dan riwayat revisi | [Baca](docs/modul/penjualan-layanan.md#penawaran) |
| **Permintaan dari Situs**<br><sub><code>clickerp_website_crm</code></sub> | Formulir kontak di situs langsung menjadi peluang di CRM dengan penanggung jawabnya | [Baca](docs/modul/penjualan-layanan.md#permintaan-dari-situs) |
| **Kendali Penjualan**<br><sub><code>clickerp_sale_control</code></sub> | Termin, uang muka, minimum pesanan, tunggakan, dan batas kredit di luar standar menunggu persetujuan | [Baca](docs/modul/penjualan-layanan.md#kendali-penjualan) |
| **Termin Bertahap**<br><sub><code>clickerp_payment_stage</code></sub> | Pembayaran menurut kejadian, misalnya lunas saat barang siap, beserta penahan kirim dan pengingat untuk Keuangan, Pembelian, dan pelanggan | [Baca](docs/modul/penjualan-layanan.md#termin-bertahap) |
| **Konfirmasi Order**<br><sub><code>clickerp_order_confirm</code></sub> | Data pesanan dicocokkan dan disetujui pelanggan sebelum pesanan dikonfirmasi, lewat WhatsApp, email, atau portal | [Baca](docs/modul/penjualan-layanan.md#konfirmasi-order) |
| **Pasokan Pesanan**<br><sub><code>clickerp_order_supply</code></sub> | Status tiap barang di pesanan, PO dari kebutuhan pesanan, dan packing list yang memuat beberapa PO | [Baca](docs/modul/penjualan-layanan.md#pasokan-pesanan) |
| **Kirim Langsung**<br><sub><code>clickerp_dropship</code></sub> | Pemasok mengirim langsung ke pelanggan, lengkap dengan resi, bukti terima, dan nomor serinya | [Baca](docs/modul/penjualan-layanan.md#kirim-langsung) |
| **Sewa Alat**<br><sub><code>clickerp_rental</code></sub> | Jadwal sewa per unit alat, serah terima dengan foto, pengingat kembali, dan deposit sebagai titipan | [Baca](docs/modul/penjualan-layanan.md#sewa-alat) |
| **Pinjaman Demo**<br><sub><code>clickerp_demo_loan</code></sub> | Unit contoh yang dipinjam pelanggan tetap tercatat, diingatkan kembalinya, dan bisa langsung dijual | [Baca](docs/modul/penjualan-layanan.md#pinjaman-demo) |
| **Titip Jual**<br><sub><code>clickerp_consignment</code></sub> | Barang titipan pemasok dibayar setelah laku, dan barang di toko tercatat sampai terjual | [Baca](docs/modul/penjualan-layanan.md#titip-jual) |
| **Cocokkan PO**<br><sub><code>clickerp_po_match</code></sub> | PO pelanggan dibandingkan dengan penawaran per baris, dan selisihnya diputuskan sebelum pesanan dikonfirmasi | [Baca](docs/modul/penjualan-layanan.md#cocokkan-po-pelanggan) |
| **Laporan Penjualan**<br><sub><code>clickerp_sales_marketing_report</code></sub> | Target, scorecard, funnel, laba, piutang, dan risiko pelanggan dari dokumen yang ada, dengan laporan bulanan yang bisa dikunci | [Baca](docs/modul/penjualan-layanan.md#laporan-penjualan) |
| **Performa dan Beban Sales**<br><sub><code>clickerp_sales_allocation</code></sub> | Indeks performa dan beban tiap sales, serta usulan pembagian prospek baru beserta sebabnya, dalam mode bayangan | [Baca](docs/modul/penjualan-layanan.md#performa-dan-beban-sales) |
| **Kontribusi Penjualan**<br><sub><code>clickerp_sales_attribution</code></sub> | Siapa menemukan, menggarap, dan menutup tiap pesanan, beserta pembagian komisi yang disetujui | [Baca](docs/modul/penjualan-layanan.md#kontribusi-penjualan) |
| **Langganan**<br><sub><code>clickerp_subscriptions</code></sub> | Penagihan berulang, perpanjangan, MRR dan churn | [Baca](docs/modul/penjualan-layanan.md#langganan) |
| **Otomasi Pemasaran**<br><sub><code>clickerp_marketing_automation</code></sub> | Kampanye bercabang lewat email, SMS, dan WhatsApp | [Baca](docs/modul/penjualan-layanan.md#otomasi-pemasaran) |
| **Profil Kontak**<br><sub><code>clickerp_contact_profile</code></sub> | Hubungan antarperusahaan, beberapa industri, peran orang di perusahaan pelanggan, dan tautan media sosial | [Baca](docs/modul/penjualan-layanan.md#profil-kontak) |
| **Anti-Duplikat Kontak**<br><sub><code>clickerp_partner_dedupe</code></sub> | Pencegahan empat lapis dan penggabungan aman, serta beberapa nomor dan email untuk satu kontak | [Baca](docs/partner-dedupe-and-places.md) |
| **Anti-Duplikat Produk**<br><sub><code>clickerp_product_dedupe</code></sub> | Menemukan produk dan kategori yang ganda, lalu menggabungkannya tanpa mengubah pembukuan dan nilai stok | [Baca](docs/duplikat-produk.md) |
| **WhatsApp**<br><sub><code>clickerp_wa_hub</code></sub> | Kirim penawaran dan faktur dari dokumennya lewat OmniCRM, dengan izin per nomor | [Baca](docs/modul/penjualan-layanan.md#whatsapp) |
| **Inquiry dari WhatsApp**<br><sub><code>clickerp_inquiry_chat</code></sub> | Pesan pelanggan yang dipilih langsung menjadi Inquiry, tanpa disalin | [Baca](docs/modul/penjualan-layanan.md#mengambil-inquiry-dari-whatsapp) |
| **Kampanye WhatsApp**<br><sub><code>clickerp_wa_marketing</code></sub> | Langkah WhatsApp di kampanye, dengan persetujuan promosi dan batas harian | [Baca](docs/modul/penjualan-layanan.md#otomasi-pemasaran) |
| **Perlindungan Pelanggan**<br><sub><code>clickerp_customer_protection</code></sub> | Pelanggan tetap dipegang PJ-nya setelah ditawari atau membeli, dan pergantian PJ perlu persetujuan | [Baca](docs/modul/penjualan-layanan.md#perlindungan-pelanggan) |
| **Proyek Pasar**<br><sub><code>clickerp_market_project</code></sub> | Tender dan proyek dicatat sebelum pembelinya diketahui, lalu permintaan yang masuk dicocokkan dengannya | [Baca](docs/modul/penjualan-layanan.md#proyek-pasar) |
| **Jaminan Tender**<br><sub><code>clickerp_tender_bond</code></sub> | Jaminan penawaran sampai pemeliharaan diingatkan sebelum habis, dan uangnya terlihat sampai kembali | [Baca](docs/modul/penjualan-layanan.md#jaminan-tender) |
| **Riwayat Penanggung Jawab**<br><sub><code>clickerp_ownership</code></sub> | Siapa yang memegang pelanggan, sejak kapan, dan mengapa berganti | [Baca](docs/modul/penjualan-layanan.md#riwayat-pj) |
| **Helpdesk**<br><sub><code>clickerp_helpdesk</code></sub> | Tiket, SLA, penugasan otomatis, dan portal | [Baca](docs/modul/penjualan-layanan.md#helpdesk) |
| **Barang dan Garansi di Tiket**<br><sub><code>clickerp_helpdesk_stock</code></sub> | Barang, nomor seri, pesanan asal, dan sisa garansi terlihat di tiket | [Baca](docs/modul/penjualan-layanan.md#barang-dan-garansi) |
| **Perbaikan dari Tiket**<br><sub><code>clickerp_helpdesk_repair</code></sub> | Order perbaikan dibuat dari tiket, garansinya terisi sendiri | [Baca](docs/modul/penjualan-layanan.md#perbaikan-dari-tiket) |
| **Kartu Garansi**<br><sub><code>clickerp_warranty</code></sub> | Garansi tiap barang terdaftar sendiri, ditawarkan perpanjangannya, dan diteruskan ke unit penggantinya | [Baca](docs/modul/penjualan-layanan.md#kartu-garansi) |
| **Kalibrasi Alat Pelanggan**<br><sub><code>clickerp_customer_calibration</code></sub> | Pengingat jatuh tempo, penawaran sekali klik, dan hasil kalibrasi per nomor seri | [Baca](docs/modul/penjualan-layanan.md#kalibrasi-alat-pelanggan) |
| **Layanan Lapangan**<br><sub><code>clickerp_field_service</code></sub> | Jadwal, material, lembar kerja, tanda tangan pelanggan | [Baca](docs/modul/penjualan-layanan.md#layanan-lapangan) |
| **Janji Temu**<br><sub><code>clickerp_appointment</code></sub> | Halaman pemesanan dan pengingat | [Baca](docs/modul/penjualan-layanan.md#janji-temu) |

[Panduan lengkap Penjualan, pemasaran, dan layanan →](docs/modul/penjualan-layanan.md)

</details>

<details>
<summary><b>🗂️&nbsp; Produktivitas dan kolaborasi</b> · 7 modul</summary>
<br>

| Modul | Fungsi | Dokumen |
|:---|:---|:---:|
| **Proyek & Tugas**<br><sub><code>clickerp_project</code></sub> | Pekerjaan Saya yang terisi sendiri dari dokumen, dan tugas titipan yang selesai bersama dokumennya | [Baca](docs/kelola-kerja/README.md) |
| **Dokumen**<br><sub><code>clickerp_documents</code></sub> | Gudang dokumen, versi, hak akses, gabung/pisah PDF | [Baca](docs/modul/produktivitas.md#dokumen) |
| **Spreadsheet**<br><sub><code>clickerp_spreadsheet</code></sub> | Lembar kerja yang terhubung ke data ClickERP | [Baca](docs/modul/produktivitas.md#spreadsheet) |
| **Tanda Tangan Elektronik**<br><sub><code>clickerp_sign</code></sub> | Penandatangan berurutan, OTP, dan jejak audit | [Baca](docs/modul/produktivitas.md#tanda-tangan-elektronik) |
| **Persetujuan**<br><sub><code>clickerp_approvals</code></sub> | Permintaan dan gerbang persetujuan transaksi, dan angka yang bisa dibetulkan penyetujunya | [Baca](docs/modul/produktivitas.md#persetujuan) |
| **Knowledge**<br><sub><code>clickerp_knowledge</code></sub> | Basis pengetahuan dengan artikel bersarang | [Baca](docs/modul/produktivitas.md#knowledge) |
| **Planning**<br><sub><code>clickerp_planning</code></sub> | Jadwal shift karyawan dan material | [Baca](docs/modul/produktivitas.md#planning) |

[Panduan lengkap Produktivitas dan kolaborasi →](docs/modul/produktivitas.md)

</details>

<details>
<summary><b>👥&nbsp; Sumber daya manusia</b> · 12 modul</summary>
<br>

| Modul | Fungsi | Dokumen |
|:---|:---|:---:|
| **SDM Terpadu**<br><sub><code>clickerp_hcm</code></sub> | Data pribadi bersandi, dokumen, barang kantor, masuk dan keluar kerja, serta layar Kepegawaian Saya | [Baca](docs/modul/sdm.md#sdm-terpadu) |
| **Waktu Kerja**<br><sub><code>clickerp_hcm_time</code></sub> | Impor mesin absen, koreksi absen, libur, hak cuti, dan pengganti selama cuti | [Baca](docs/modul/sdm.md#waktu-kerja) |
| **Payroll**<br><sub><code>clickerp_payroll</code></sub> | Struktur gaji, slip gaji, pay run, dan jurnal | [Baca](docs/modul/sdm.md#payroll) |
| **Kebijakan Penggajian**<br><sub><code>clickerp_payroll_policy</code></sub> | Lembur, terlambat, tidak hadir, uang harian, THR, dan slip lewat email menurut aturan Anda | [Baca](docs/modul/sdm.md#kebijakan-penggajian) |
| **Kendali Penggajian**<br><sub><code>clickerp_hcm_payroll</code></sub> | Pemeriksaan dua orang, kejanggalan, penjelasan angka slip, kasbon, dan batas pengeluaran | [Baca](docs/modul/sdm.md#kendali-penggajian) |
| **Hak Akhir**<br><sub><code>clickerp_hcm_severance</code></sub> | Pesangon, penghargaan masa kerja, dan kompensasi kontrak dari Keluar Kerja, disetujui lalu menjadi tagihan | [Baca](docs/modul/sdm.md#hak-akhir) |
| **Komisi Penjualan**<br><sub><code>clickerp_hcm_commission</code></sub> | Komisi dari faktur yang sudah lunas, bertingkat, bisa dibagi, dan ditarik kembali saat retur | [Baca](docs/modul/sdm.md#komisi-penjualan) |
| **Penilaian Kinerja**<br><sub><code>clickerp_appraisals</code></sub> | Siklus penilaian, sasaran, umpan balik 360° | [Baca](docs/modul/sdm.md#penilaian-kinerja) |
| **Kinerja Kerja**<br><sub><code>clickerp_performance</code></sub> | SLA, nilai kinerja, beban kerja, dan peta hambatan dari dokumen yang sudah ada | [Baca](docs/modul/sdm.md#kinerja-kerja) |
| **Pengembangan Karyawan**<br><sub><code>clickerp_hcm_growth</code></sub> | Penilaian berbobot dengan bukti, radar beban, peta keahlian, pelatihan, dan permintaan tambahan orang | [Baca](docs/modul/sdm.md#pengembangan-karyawan) |
| **Perekrutan Terarah**<br><sub><code>clickerp_hcm_recruit</code></sub> | Lembar wawancara yang sama untuk semua pelamar, penawaran, dan pelamar yang langsung menjadi karyawan | [Baca](docs/modul/sdm.md#perekrutan-terarah) |
| **Wawasan SDM**<br><sub><code>clickerp_hcm_insight</code></sub> | Survei tanpa nama, simulasi perubahan tim, dan lima hal terpenting tiap minggu | [Baca](docs/modul/sdm.md#wawasan-sdm) |

[Panduan lengkap Sumber daya manusia →](docs/modul/sdm.md)

</details>

<details>
<summary><b>🏭&nbsp; Manufaktur, gudang, dan mutu</b> · 11 modul</summary>
<br>

| Modul | Fungsi | Dokumen |
|:---|:---|:---:|
| **Shop Floor**<br><sub><code>clickerp_mrp_shopfloor</code></sub> | Layar kerja operator produksi | [Baca](docs/modul/manufaktur-mutu.md#shop-floor) |
| **Jadwal Produksi**<br><sub><code>clickerp_mrp_planning</code></sub> | Gantt, deteksi bentrok, penjadwalan otomatis | [Baca](docs/modul/manufaktur-mutu.md#jadwal-produksi) |
| **Jadwal Induk Produksi**<br><sub><code>clickerp_mrp_mps</code></sub> | Rencana pasokan dari ramalan dan kebutuhan | [Baca](docs/modul/manufaktur-mutu.md#jadwal-induk-produksi) |
| **Panel Kontrol**<br><sub><code>clickerp_mrp_panel</code></sub> | OEE, keterlambatan, dan waktu henti | [Baca](docs/modul/manufaktur-mutu.md#panel-kontrol-manufaktur) |
| **Perubahan Teknik**<br><sub><code>clickerp_plm</code></sub> | ECO dan revisi BoM berversi | [Baca](docs/modul/manufaktur-mutu.md#perubahan-teknik-plm) |
| **Mutu**<br><sub><code>clickerp_quality</code></sub> | Titik kontrol, pemeriksaan, peringatan mutu | [Baca](docs/modul/manufaktur-mutu.md#mutu) |
| **Retur dan Klaim**<br><sub><code>clickerp_return_claim</code></sub> | Retur pelanggan, nota kredit, dan klaim pemasok dalam satu kasus | [Baca](docs/modul/manufaktur-mutu.md#retur-dan-klaim-pemasok) |
| **Kalibrasi Alat Standar**<br><sub><code>clickerp_calibration</code></sub> | Jadwal dan pengingat kalibrasi alat acuan milik sendiri | [Baca](docs/modul/manufaktur-mutu.md#kalibrasi-alat-standar) |
| **Barcode**<br><sub><code>clickerp_barcode</code></sub> | Pemindaian operasi stok dan hitung stok | [Baca](docs/barcode.md) |
| **Pemeriksaan Mutu di Barcode**<br><sub><code>clickerp_barcode_quality</code></sub> | Pemeriksaan mutu diisi di layar pindai | [Baca](docs/barcode.md#pemeriksaan-mutu) |
| **Nomor Seri**<br><sub><code>clickerp_serial</code></sub> | Memilih kapan nomor seri diminta, dan untuk barang apa | [Baca](docs/modul/manufaktur-mutu.md#nomor-seri) |

[Panduan lengkap Manufaktur, gudang, dan mutu →](docs/modul/manufaktur-mutu.md)

</details>

<details>
<summary><b>✨&nbsp; AI, analitik, dan fondasi</b> · 22 modul</summary>
<br>

| Modul | Fungsi | Dokumen |
|:---|:---|:---:|
| **Dashboard Utama**<br><sub><code>clickerp_dashboard</code></sub> | Ringkasan per peran dengan grafik, peta pengiriman, dan perkiraan pendapatan, yang kartunya bisa disusun sendiri | [Baca](docs/dashboard.md) |
| **Asisten AI**<br><sub><code>clickerp_ai</code></sub> | Tanya data dan usulkan tindakan, multi-penyedia | [Baca](docs/penyedia-ai.md) |
| **AI-Native**<br><sub><code>clickerp_ai_native</code></sub> | Anomali, prakiraan, dan agen berbatas risiko | [Baca](docs/ai-native.md) |
| **Sambungan Aplikasi AI**<br><sub><code>clickerp_mcp</code></sub> | Pakai aplikasi AI Anda dengan data ClickERP, aman dan bisa dicabut | [Baca](docs/mcp.md) |
| **Insights**<br><sub><code>clickerp_insights</code></sub> | Masalah dan peluang, sebabnya, dan tindakannya sampai terlihat hasilnya | [Baca](docs/insights/README.md) |
| **Studio**<br><sub><code>clickerp_studio</code></sub> | Laporan dan otomasi tanpa menulis kode | [Baca](docs/modul/fondasi.md#studio) |
| **Panduan Pengguna**<br><sub><code>clickerp_guide</code></sub> | “Langkah Anda” di setiap formulir | [Baca](docs/modul/fondasi.md#panduan-pengguna) |
| **Tautan Dokumen**<br><sub><code>clickerp_doc_links</code></sub> | Nomor dokumen di layar langsung membuka dokumennya | [Baca](docs/modul/fondasi.md#tautan-dokumen) |
| **Pusat Panduan**<br><sub><code>clickerp_help</code></sub> | Studi kasus per peran, tombol **?** di setiap layar, dan daftar bagian yang masih ribet | [Baca](docs/modul/fondasi.md#pusat-panduan) |
| **Pemandu Persiapan**<br><sub><code>clickerp_setup</code></sub> | Memeriksa sendiri apa yang belum siap sebelum ClickERP dipakai, dan mengisi pengaturannya dari satu berkas profil | [Baca](docs/modul/fondasi.md#pemandu-persiapan) |
| **Migrasi Pintar**<br><sub><code>clickerp_migration</code></sub> | Pindah dari sistem lama: pengguna, pelanggan, vendor, produk, stok, dan riwayat transaksinya. Yang meragukan ditanyakan ke orangnya | [Baca](docs/modul/fondasi.md#pindah-dari-sistem-lama) |
| **Isian Cepat**<br><sub><code>clickerp_smartfill</code></sub> | Tempel, seret, dan preset | [Baca](docs/modul/fondasi.md#isian-cepat) |
| **Cegah Data Ganda**<br><sub><code>clickerp_duplicate_guard</code></sub> | Peringatan dan tautan ke data yang sudah ada saat mengetik, di tagihan, penawaran, lead, Inquiry, karyawan, rekening, dan aset | [Baca](docs/pencegahan-data-ganda.md) |
| **Peran & Integrasi**<br><sub><code>clickerp_roles</code></sub> | Enam belas templat peran dengan batas boleh dan tidak | [Baca](docs/modul/fondasi.md#peran-dan-integrasi) |
| **Pustaka Sandi**<br><sub><code>clickerp_vault</code></sub> | Sandi data pribadi yang dipakai bersama modul lain | [Baca](docs/modul/fondasi.md#pustaka-sandi) |
| **Keamanan Masuk**<br><sub><code>clickerp_login_security</code></sub> | Aturan kata sandi, kode masuk per peran, dan kunci layar dalam satu halaman | [Baca](docs/modul/fondasi.md#keamanan-masuk) |
| **Log Perubahan**<br><sub><code>clickerp_change_log</code></sub> | Siapa mengubah atau menghapus harga, rekening, hak akses, dan dokumen, dalam log yang tidak bisa diubah | [Baca](docs/modul/fondasi.md#log-perubahan) |
| **Privasi Kontak**<br><sub><code>clickerp_partner_privacy</code></sub> | Rekening dan NPWP mitra tersamar bagi yang tidak memerlukannya, dan pembacanya bisa diatur | [Baca](docs/modul/fondasi.md#privasi-kontak) |
| **Pencadangan**<br><sub><code>clickerp_backup</code></sub> | Data dicadangkan tiap malam, diuji pemulihannya, dan diingatkan bila terlewat | [Baca](docs/modul/fondasi.md#pencadangan) |
| **Merek**<br><sub><code>clickerp_brand</code></sub> | Identitas ClickERP di seluruh layar | [Baca](docs/modul/fondasi.md#merek-dan-tema) |
| **Tema**<br><sub><code>clickerp_theme</code></sub> | Design system, tema terang dan gelap | [Baca](docs/dashboard.md) |
| **Situs Web**<br><sub><code>clickerp_website</code></sub> | Tampilan ClickERP di halaman masuk saat situs web aktif | [Baca](docs/modul/fondasi.md#merek-dan-tema) |

[Panduan lengkap AI, analitik, dan fondasi →](docs/modul/fondasi.md)

</details>

> [!IMPORTANT]
> Tarif pajak dan penggajian adalah data awal hasil riset. Verifikasi terhadap peraturan yang berlaku sebelum dipakai untuk pelaporan atau penggajian.

## Product Intelligence

Memastikan sebuah produk **layak ditawarkan** sebelum sampai ke pelanggan: sumbernya jelas, biayanya diketahui, harganya disetujui, dan penawarannya masih berlaku.

```mermaid
flowchart LR
    I([Inquiry]) --> S[Sourcing dan<br/>verifikasi]
    S --> C[Analisis<br/>biaya]
    C --> P[Versi penawaran<br/>disetujui]
    P --> Q([Penawaran ke<br/>pelanggan])
    P --> D[Dossier dan<br/>Product 360°]
    D --> K[Konten dan<br/>katalog]
    K --> A[Analitik]
```

| Modul | Fungsi | Dokumen |
|:---|:---|:---:|
| **Inti**<br><sub><code>clickerp_pi_core</code></sub> | Siklus hidup produk, versi penawaran, masa berlaku, kelayakan | [Baca](docs/product-intelligence-inti-inquiry.md) |
| **Inquiry**<br><sub><code>clickerp_pi_inquiry</code></sub> | Permintaan produk dan pencocokan beralasan | [Baca](docs/product-intelligence-inti-inquiry.md) |
| **Sourcing & Biaya**<br><sub><code>clickerp_pi_sourcing</code></sub> | Profil pemasok, kutipan bermasa berlaku, biaya mendarat | [Baca](docs/product-intelligence-sourcing.md) |
| **Mesin Harga**<br><sub><code>clickerp_pi_pricing</code></sub> | Harga lantai, rekomendasi, dan daftar otomatis di Inquiry | [Baca](docs/product-intelligence-pricing.md) |
| **Dossier & Product 360°**<br><sub><code>clickerp_pi_dossier</code></sub> | Spesifikasi terstruktur dan skor kelengkapan | [Baca](docs/product-intelligence-dossier.md) |
| **Kemampuan Produk**<br><sub><code>clickerp_pi_capability</code></sub> | Rentang, akurasi, dan resolusi per varian, dengan pencarian lintas satuan | [Baca](docs/product-intelligence-capability.md) |
| **Master Pengukuran**<br><sub><code>clickerp_pi_measure</code></sub> | Merek, satuan teknis, parameter, kategori, industri, dan standar siap pakai | [Baca](docs/product-intelligence-capability.md) |
| **Studio Komunikasi Pemasaran**<br><sub><code>clickerp_pi_creative</code></sub> | Brief kreatif, aset berversi, katalog PDF | [Baca](docs/product-intelligence-creative.md) |
| **Jembatan Inquiry–Studio**<br><sub><code>clickerp_pi_creative_inquiry</code></sub> | Permintaan kreatif langsung dari Inquiry | [Baca](docs/product-intelligence-creative.md) |
| **ClickPublish**<br><sub><code>clickerp_publish</code></sub> | Minta foto, brosur, artikel, atau halaman website dari dokumen mana pun, beserta foto dan galeri produk, brosur berfoto, kesiapan produk, dan satu kalender | [Baca](docs/modul/clickpublish.md) |
| **Konten & Kehadiran Digital**<br><sub><code>clickerp_pi_content</code></sub> | Kalender konten, publikasi, pemeriksa tautan | [Baca](docs/product-intelligence-content.md) |
| **Analitik**<br><sub><code>clickerp_pi_analytics</code></sub> | Metrik berdefinisi, prakiraan permintaan, anomali harga | [Baca](docs/product-intelligence-analytics.md) |

Pemeriksaan kelayakan diterapkan bertahap: **amati → peringatkan → tegakkan**. Bawaannya *amati*, jadi pekerjaan yang berjalan tidak terganggu. Rancangan lengkapnya ada di [Master Blueprint](docs/product-intelligence/PRODUCT_INTELLIGENCE_MASTER_BLUEPRINT.md).

## AI dengan pagar pengaman

| | |
|:---|:---|
| **Kunci milik sendiri** | Anthropic, OpenAI, Gemini, DeepSeek, Ollama lokal, dan lainnya ([daftar penyedia](docs/penyedia-ai.md)) |
| **Hak pengguna berlaku** | AI hanya melihat dan mengusulkan yang boleh dilakukan pengguna tersebut |
| **Manusia memutuskan** | Perubahan data menunggu persetujuan dan dicatat |
| **Data pribadi dijaga** | Disamarkan sebelum dikirim, dengan batas pemakaian |
| **Tidak wajib** | Fungsi inti berjalan tanpa AI; beberapa fitur, seperti membaca tagihan berupa gambar, membutuhkannya |

## Arsitektur

```mermaid
flowchart TB
    U([Pengguna]) --> UI[Antarmuka ClickERP<br/>dashboard, panduan, isian cepat]
    UI --> M[Aplikasi bisnis<br/>keuangan, penjualan, produksi, SDM, layanan]
    UI --> PI[Product Intelligence]
    M --> F[Fondasi bersama<br/>peran, persetujuan, dokumen, AI]
    PI --> F
    F --> K[Inti ERP sumber terbuka]
    K --> DB[(PostgreSQL)]
```

Dibangun dengan Python, PostgreSQL, dan Docker. Keputusan teknisnya dicatat di [dokumen desain](docs/DESAIN.md).

## Memulai

Anda membutuhkan Git, Docker, dan Docker Compose.

```bash
git clone https://github.com/kundiharto/ClickERP.git && cd ClickERP
git submodule update --init --depth 1
cp .env.example .env     # isi POSTGRES_PASSWORD
docker-compose build
```

Lanjutkan ke **[Panduan Instalasi](docs/INSTALASI.md)** untuk membuat database, menjalankan server, dan masuk pertama kali.

## Dokumentasi

| Untuk | Mulai dari |
|:---|:---|
| **Belajar dari awal** | [Tutorial ClickERP](https://kundiharto.github.io/ClickERP/): satu pesanan dari permintaan pertama sampai laporan, lengkap dengan gambar |
| **Pengguna** | [Keuangan](docs/modul/keuangan.md) · [Penjualan & Layanan](docs/modul/penjualan-layanan.md) · [Produktivitas](docs/modul/produktivitas.md) · [SDM](docs/modul/sdm.md) · [Manufaktur & Mutu](docs/modul/manufaktur-mutu.md) |
| **Administrator** | [Instalasi](docs/INSTALASI.md) · [Izin dan Peran](docs/IZIN_DAN_PERAN.md) · [Penyedia AI](docs/penyedia-ai.md) · [Analitik & Fondasi](docs/modul/fondasi.md) |
| **Pengembang** | [Desain](docs/DESAIN.md) · [Konvensi Integrasi](docs/KONVENSI_INTEGRASI.md) · [Standar Panduan](docs/STANDAR_PANDUAN_PENGGUNA.md) · [Standar Zero-Friction](docs/STANDAR_ZERO_FRICTION.md) |

Daftar lengkapnya ada di **[Pusat Dokumentasi](docs/README.md)**.

## Status dan batasan

> [!WARNING]
> ClickERP masih dikembangkan dan **belum siap dipakai untuk produksi**.

- Tes otomatis terutama menguji sisi server; sebagian layar belum diuji di peramban atau ponsel.
- Kualitas jawaban tiap penyedia AI dan kinerja pada data besar belum diukur.
- WhatsApp membutuhkan OmniCRM dan baru diuji dengan server tiruan, belum dengan nomor nyata.
- Sambungan ke aplikasi AI berbasis web belum dicoba lewat alamat publik.
- Pekerjaan yang masih terbuka dicatat di [Daftar Tugas](docs/DAFTAR_TUGAS.md).

## Lisensi

Modul ClickERP berlisensi **LGPL-3**. Komponen sumber terbuka yang dipakai beserta hak ciptanya tercantum di [NOTICE](NOTICE.md), dan sumber data pihak ketiga di [ATTRIBUTIONS](ATTRIBUTIONS.md).
