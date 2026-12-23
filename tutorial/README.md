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

## Server uji dan gambar

Server uji memakai database sendiri di port 8075, tanpa kunci AI, tanpa WhatsApp, dan tanpa server email.

```bash
alat/server_uji.sh pasang
alat/server_uji.sh shell alat/data/10_perusahaan.py
alat/server_uji.sh shell alat/data/20_penjualan.py
alat/server_uji.sh shell alat/data/30_produksi.py
alat/server_uji.sh shell alat/data/50_tim_layanan.py
alat/server_uji.sh simpan
alat/server_uji.sh jalan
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

`jepret.sh` menjalankan alurnya di peramban, mencocokkan angkanya, lalu mengambil gambar terang dan gelap. Akun latihannya ada di `alat/data/10_perusahaan.py`. Kata sandinya dibuat acak di `.sandi-latihan`, yang tidak masuk git.
