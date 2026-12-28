# ClickERP Barcode (`clickerp_barcode`)

Antarmuka pemindaian operasi stok. Setara fungsi aplikasi Barcode Odoo 20 Enterprise, **dibangun dari nol** di atas Inventori & Manufaktur Community (LGPL-3). Tidak memakai kode Enterprise.

## 1. Riset (ringkasan, bukan kutipan)
Dibaca dari dokumentasi Odoo 20 (bagian Barcode): pengaturan perangkat lunak, penerimaan/pengiriman, proses transfer, transfer dari nol, lot & serial, tipe operasi, penyesuaian inventaris, nomenklatur barcode, GS1. Ringkasan dibuat model pembaca halaman, jadi nama tombol/angka tepatnya perlu dicek ulang bila ingin identik.
**Tidak dibuka:** troubleshooting perangkat, perangkat keras, barcode lookup, RFID, hitung siklus (cycle count), scrap, batch picking, cluster picking.

Perilaku yang ditiru: layar utama berisi kartu per tipe operasi + hitung inventaris; tiap pindaian produk menambah 1 unit; pindai lokasi sumber dahulu pada pengiriman; produk berserial meminta nomor serial setelah produk; GS1 mengurai produk+lot+jumlah dari satu kode; perintah barcode (validasi, batal, menu); hitung stok dimulai dengan pindai lokasi lalu produk; jumlah sistem disembunyikan secara bawaan.

Dari core Community (tidak diduplikasi): `product.product.barcode`, `product.uom` (barcode kemasan; di Odoo 20 inilah model kemasan), `stock.location.barcode`, `stock.package` (nama = barcode), `stock.package.type.barcode`, `stock.picking.type.barcode`, `stock.lot`, `stock.quant` mode inventaris, `button_validate` + wizard backorder, `action_put_in_pack`. Modul `barcodes` core (aturan nomenklatur) **tidak dipakai** untuk penguraian; GS1 diurai oleh `models/gs1.py` agar tidak bergantung pada `barcodes_gs1_nomenclature`.

## 2. Arsitektur
```
Peramban (Owl 3)  --JSON-RPC-->  /clickerp_barcode/rpc/<metode>  (controllers/main.py, daftar putih)
                                      |
                                      v
                         clickerp.barcode.service  (models/service.py)  <- seluruh logika & tes
                                      |
                   stock.picking / stock.picking.batch / mrp.production / stock.quant
```
- **Server-otoritatif:** setiap pindaian = satu panggilan `scan(model, res_id, barcode, ctx)` yang mengubah dokumen (di dalam savepoint) dan mengembalikan `{status, message, sound, ctx, data}`. Status: `ok`, `warning`, `need_lot`, `unknown`, `error`, `backorder`, `redirect`. Konteks (`ctx`) menyimpan lokasi sumber/tujuan terpilih, produk yang menunggu lot, dan tipe paket.
- Tanpa `sudo` pada dokumen stok: hak & aturan perusahaan Inventori berlaku. `clickerp.barcode.scan.log` ditulis dengan sudo (hanya log).
- UI: satu client action `clickerp_barcode.main` (`static/src/js/barcode_app.js`, `xml/barcode_app.xml`, `scss/barcode.scss`).

### Urutan resolusi kode (`resolve`)
perintah `O-CMD.*` → GS1 (bila opsi aktif & lolos uji bentuk) → barcode produk → barcode kemasan (`product.uom`, jumlah = faktor satuan) → lokasi → paket (`stock.package.name`) → tipe paket → lot/serial (`stock.lot.name`) → barcode tipe operasi → nomor operasi/batch/MO → tidak dikenal. Pencarian memakai hak pengguna (perusahaan lain tak terlihat).

### Perilaku pindai pada operasi
- **Produk:** pindai pertama pada baris yang belum dipindai *mengganti* jumlah cadangan dengan 1 dan menandai `picked`; berikutnya +1. Baris dipilih dari move yang permintaannya belum terpenuhi (urut), baru kemudian kelebihan. Kelebihan = `warning` (atau `error` bila opsi "pindai melebihi permintaan" dimatikan). Produk di luar permintaan membuat baris/move baru dengan `warning`.
- **Kode tidak dikenal:** tulisannya tetap tampil sampai pindaian berikutnya. Yang boleh mengubah produk langsung menautkannya; yang lain mengklik **Minta Didaftarkan**. Tugasnya ke pembeli pesanan itu bila ia boleh mengubah produk, lalu ke **Penerima Kode Tak Dikenal** di Pengaturan Barcode, lalu ke pengguna pertama yang boleh. Satu kode satu tugas, dan catatannya menyebut produk di dokumen itu yang belum punya barcode.
- **Lot/serial:** produk berlot meminta nomor (status `need_lot`; konteks menyimpan produk). Nomor yang ada → `lot_id`; nomor baru pada tipe operasi `use_create_lots` → `lot_name` (lot dibuat saat validasi oleh Odoo). Serial ganda pada dokumen yang sama ditolak. Pengiriman dengan lot tak dikenal ditolak.
- **Lokasi:** penerimaan → tujuan; pengiriman → sumber; transfer internal → pindai pertama sumber, kedua tujuan. Lokasi di luar jangkauan operasi ditolak. Chip konteks di UI bisa dihapus.
- **Paket:** paket berisi stok pada pengiriman/internal → seluruh isinya ditambahkan (`package_id` & `result_package_id`); paket kosong/baru → menjadi paket tujuan bagi baris terpindai; barcode tipe paket + tombol/`O-CMD.PACK` → "Masukkan ke paket" (`action_put_in_pack`).
- **Validasi:** `button_validate`; bila Odoo meminta backorder → status `backorder` lalu UI menawarkan *Buat backorder* / *Tanpa backorder* (`validate(..., backorder='create'|'no')`). Jendela pertanyaan lain (mis. jumlah melebihi pesanan) dibuka di atas layar pindai; kalimatnya bisa dititipkan modul pemiliknya lewat `scan_message` di konteks aksinya.
- **Batch/Wave:** batch diperlakukan sebagai kumpulan operasi; pindaian dialokasikan ke move yang belum terpenuhi lintas operasi.
- **MO:** pindai komponen → `quantity` + `picked` pada move bahan baku (bukan komponen MO = ditolak); "Selesaikan MO" memanggil `button_mark_done` (wizard tambahan → alihkan ke form MO).
- **Nama penghitung:** setiap hitungan mencatat petugas dan waktunya, dan namanya terbawa ke riwayat stok setelah diterapkan. **Buang** hanya menghapus hitungan sendiri; manajer bisa menghapus semuanya.
- **Hitung stok:** pindai lokasi, lalu produk (+lot) → `inventory_quantity` (+1 per pindai; mulai dari 0). Mengubah jumlah per baris bebas bagi Pengguna; **menerapkan** menjadi penyesuaian inventaris hanya Administrator Barcode. Di Inventaris Fisik dan laporan stok aturannya sama: staf mengisi hitungan, Administrator Inventaris yang menerapkannya. **Tempel daftar:** satu kode per baris, boleh diikuti jumlah (maks. 1.000 baris); baris yang gagal dilaporkan dan tetap di kotak bersama lokasinya.

### GS1-128 (opsional per perusahaan: Perusahaan ▸ "Urai GS1-128 saat memindai")
AI: 00 SSCC (→ paket), 01/02 GTIN (→ produk atau kemasan; dicocokkan terhadap varian EAN-8/UPC/EAN-13/GTIN-14 dengan nol di depan), 10 lot, 21 serial, 17/15/13/11 tanggal (YYMMDD; DD=00 = akhir bulan), 30/37 jumlah, 310x–315x ukuran (desimal dari digit ke-4). Digit pemeriksa diverifikasi untuk 00/01/02. Bentuk didukung: mentah dengan pemisah FNC1/GS (`\x1d`), awalan simbologi `]C1`/`]d2`/`]Q3`, dan bentuk tampilan `(01)…(10)…`. Kode yang gagal diurai jatuh ke resolusi biasa.

## 3. Izin & peran
- Grup `Pengguna Barcode` (mengimplikasikan `stock.group_stock_user`) dan `Administrator Barcode` (pengaturan, log, **terapkan hitungan**). Semua metode layanan memeriksa grup.
- `ir.access.csv`: log pindaian (pengguna baca; admin baca/hapus) + aturan global perusahaan.
- Peran `clickerp_roles`: *Staf Gudang* dan *Supervisor Produksi* → Pengguna Barcode; *Manajer Produksi* (dan Administrator ClickERP) → Administrator Barcode. Aturan Insight baru `barcode_unknown_scans` (≥5 pindaian tak dikenal/24 jam).
- Pengaturan per perusahaan: GS1, bunyi, masukan manual, pindai melebihi permintaan, penerima kode tak dikenal. Per tipe operasi: "Tampilkan di aplikasi Barcode".

## 4. Label
Laporan QWeb (kertas 62×34 mm per label, Code 128 lewat `/report/barcode`): Produk, Lokasi, Lot/Serial, dan Operasi (nomor operasi sebagai barcode agar bisa dipindai untuk membukanya). Dicetak dari layar "Cetak Label" (pilih jenis, cari, centang, Cetak) atau tombol cetak di layar operasi.

## Pemeriksaan mutu

`clickerp_barcode_quality` — Pemeriksaan mutu diisi di layar pindai, tanpa pindah ke Inventaris. Terpasang sendiri bila Barcode dan Mutu sama-sama ada.

1. Pindai barangnya seperti biasa, lalu klik **Validasi**. Pertanyaan yang muncul, misalnya jumlah melebihi pesanan, dijawab di atas layar pindai.
2. Bila ada pemeriksaan wajib yang belum diisi, daftarnya tampil. Pilih **Lulus** atau **Gagal**, atau ketik hasil ukurnya lalu klik **Simpan**. Hasil di luar batas otomatis gagal.
3. Setelah yang terakhir terisi, validasinya berlanjut sendiri.
4. Ada yang gagal? Isi jumlahnya, lalu klik **Masukkan Karantina**. Sisanya masuk stok.

- Tombol **Isi Pemeriksaan** di atas layar menunjukkan berapa yang belum diisi, dan bisa dibuka sebelum validasi.
- Aturan karantina, pengiriman yang ditahan, dan **Lepas walau gagal** sama dengan di halaman Mutu. Yang terakhir tetap hanya untuk Manajer Mutu, dengan alasan.
- Uji yang meminta foto bisa langsung memotret. Barang yang diuji per nomor seri tampil satu baris per nomor; untuk puluhan unit, tabel **Uji per Unit** di halaman Mutu lebih cepat.
- Salah pilih? Klik **Periksa Ulang** di barisnya selama belum divalidasi.
- Bagian ini sudah dijalankan di peramban ukuran tablet, dengan kode yang diketik. Pemindai sungguhan dan pengambilan foto belum dicoba.

## 5. Tes & status verifikasi
Tag `clickerp_barcode` (lihat `tests/test_barcode.py`): GS1 (parser, digit pemeriksa, tanggal), resolusi semua jenis, penerimaan/pengiriman penuh, backorder & tanpa-backorder, lot/serial, paket, perintah, batch, konsumsi MO, hitung stok + terapkan, izin, isolasi perusahaan, log, laporan, rute JSON-RPC (daftar putih), bundel aset (SCSS terkompilasi, templat XML ada di bundel).

**Sudah dijalankan di Chrome:** layar utama, daftar dan pencarian penerimaan, kode yang diketik, validasi, pemeriksaan mutu, dan karantina.

**Belum diverifikasi:** pemindai sungguhan, kamera, bunyi, dan pemakaian di ponsel sungguhan.

### Checklist uji manual UI (peramban + pemindai/ponsel)
1. Pasang modul; menu **Barcode** muncul untuk pengguna ber-grup; ikon "BC" hijau-tosca.
2. Layar utama: kartu tipe operasi (siap/menunggu) sesuai data; kartu Produksi, Penyesuaian Inventaris, Cetak Label.
3. Klik kartu Penerimaan → daftar → buka operasi. Konsol peramban tanpa error merah.
4. Pemindai keyboard-wedge: pindai barcode produk → jumlah +1, bunyi pendek, bingkai hijau. Pindai kode asing → bingkai merah + banner "tidak dikenal". Ketik manual di kolom bawah + Enter → sama. **Ketik cepat di kolom pencarian tidak boleh dianggap pindaian.**
5. Produk berlot: pindai produk → banner "Pindai nomor lot"; pindai lot → baris berlot. Serial ganda → ditolak.
6. Pengiriman: pindai lokasi (chip "Sumber" muncul, bisa dihapus), pindai produk, Validasi dengan jumlah kurang → dialog backorder → kedua pilihan berfungsi.
7. Transfer internal: pindai lokasi sumber lalu tujuan; validasi; cek stok di Inventori.
8. Ketuk baris → dialog ±1/ketik jumlah/hapus; "+ Produk" mencari & menambah; tombol "Paket" membuat paket; cetak operasi.
9. Kamera: tombol kamera di Chrome Android/desktop (HTTPS atau localhost) → video tampil, memindai barcode; di Firefox/Safari tanpa `BarcodeDetector` muncul pesan "tidak tersedia".
10. Batch & MO: pindai komponen pada MO, "Selesaikan MO".
11. Hitung stok: pindai lokasi, produk berkali-kali → baris bertambah; ubah jumlah; "Tampilkan jumlah sistem"; "Terapkan" hanya bagi Administrator Barcode; cek gerakan stok.
12. Cetak Label: pilih jenis, centang, Cetak → PDF label dengan barcode terbaca pemindai.
13. Tema gelap & layar ponsel (≤ 400 px): tata letak tidak terpotong.
14. Perusahaan berbeda: pengguna perusahaan B tidak melihat operasi perusahaan A.

## 6. Batasan
Lihat bagian "Status pembangunan: Barcode" di `docs/KESENJANGAN.md` (GS1 terbatas, tanpa mode offline, scrap, cluster picking, RFID, tugas hitung per pengguna, "Mandatory Scan" per tipe operasi, lookup database eksternal; konsumsi MO tidak menangani produk jadi berlot).
