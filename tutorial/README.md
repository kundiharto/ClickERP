# Sumber Tutorial ClickERP

Situs statis berisi tutorial untuk pengguna. Dokumen teknis ada di [`docs/`](../docs/README.md).

## Membangun

Perlu Node 22.23 atau lebih baru.

```bash
npm ci && npm run periksa
```

`periksa` memastikan semua modul terpetakan, tiap gambar punya versi terang dan gelap, dan tidak ada tautan rusak. `npm run dev` membuka situs di komputer sendiri.

## Menulis bab

1. Tulis halaman di `src/content/docs/`, lalu tandai `siap: true` di `src/data/bab.mjs`.
2. Jalankan langkahnya di server uji. Nama menu dan tombol harus sama dengan layar.
3. Modul baru didaftarkan di `src/data/cakupan.mjs`.

## Panduan kerja sehari-hari

Halaman `/panduan/` dibuat dari [`docs/tutorials`](../docs/tutorials/README.md) setiap kali situs dibangun, jadi isinya tidak ditulis dua kali dan tidak ikut di git (`src/content/docs/panduan/`). Kasus `admin_only` dan `management_only` tidak ikut terbit. Situs terbit ulang sendiri bila `docs/tutorials` berubah di `master`.

Gambarnya dipasang lewat [`docs/tutorials/gambar.json`](../docs/tutorials/gambar.json), memakai nama berkas di `src/assets/layar/`. Pilih hanya gambar yang layarnya sama dengan langkah di kasusnya.

## Server uji dan gambar

Server uji memakai server database sendiri dan port 8075, tanpa kunci AI, tanpa WhatsApp, dan tanpa server email.

```bash
alat/server_uji.sh pasang
alat/server_uji.sh shell alat/data/10_perusahaan.py
alat/server_uji.sh shell alat/data/20_penjualan.py
alat/server_uji.sh shell alat/data/30_produksi.py
alat/server_uji.sh shell alat/data/50_tim_layanan.py
alat/server_uji.sh jalan
alat/server_uji.sh simpan
alat/layar/hangat.sh
alat/layar/jepret.sh prospek awal prospek
alat/layar/jepret.sh harga prospek harga
alat/layar/jepret.sh penjualan awal pesanan
alat/layar/jepret.sh pembelian pesanan diterima
alat/layar/jepret.sh produksi diterima dirakit
alat/layar/jepret.sh pengiriman dirakit terkirim
alat/layar/jepret.sh pemasangan terkirim
alat/layar/jepret.sh faktur terkirim difakturkan
alat/layar/jepret.sh pajak difakturkan dipajaki
alat/layar/jepret.sh laporan dipajaki
alat/layar/jepret.sh purnajual dipajaki purnajual
alat/layar/jepret.sh tim purnajual tim
alat/layar/jepret.sh mulai tim
```

Bab per aplikasi dimulai dari keadaan setelah pajak selesai, ditambah datanya sendiri:

```bash
alat/server_uji.sh pulihkan dipajaki
alat/server_uji.sh shell-semua alat/data/aplikasi.txt
alat/server_uji.sh simpan aplikasi
alat/layar/jepret.sh bank aplikasi          # atau nama skrip lain di alat/layar, misalnya ajukan-diskon
alat/server_uji.sh pulihkan aplikasi
alat/server_uji.sh shell alat/data/61_analitik.py
alat/server_uji.sh simpan analitik
alat/layar/jepret.sh anggaran-dan-pinjaman analitik
alat/server_uji.sh pulihkan aplikasi
alat/server_uji.sh shell alat/data/75_kinerja.py
alat/server_uji.sh simpan kinerja
alat/layar/jepret.sh kinerja-kerja kinerja
```

`jepret.sh` menjalankan alurnya di peramban, mencocokkan angkanya, lalu mengambil gambar terang dan gelap sekaligus. Bila muncul baris `PERIKSA`, layarnya memuat grafik: ulangi dengan `TEMA=gelap`.

Setelah kode ClickERP berubah, jalankan `alat/server_uji.sh perbarui <modul>` lalu `alat/layar/hangat.sh <titik>`. Tanpa itu, server membangun ulang berkas gayanya setiap kali data dipulihkan dan pemotretan menjadi sangat lambat.

Beberapa server bisa jalan bersamaan dengan `NAMA`, `PORT`, dan `DB` yang berbeda, misalnya `NAMA=uji-b PORT=8077 DB=clickerp_tutorial_b`. Isi juga `ALAMAT=http://localhost:8077` untuk pemotretan.

Akun latihannya ada di `alat/data/10_perusahaan.py`. Kata sandinya dibuat acak di `.sandi-latihan`, yang tidak masuk git.
