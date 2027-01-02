# Panduan Instalasi

[← Kembali ke README](../README.md) · [Semua dokumen](README.md)

Panduan ini untuk lingkungan **pengembangan**. Konfigurasi bawaannya memuat ulang tampilan otomatis dan hanya mendengarkan di `127.0.0.1`.

## 1. Siapkan kode

```bash
git clone https://github.com/kundiharto/ClickERP.git && cd ClickERP
git submodule update --init --depth 1
cp .env.example .env            # isi POSTGRES_PASSWORD
docker-compose build
docker-compose up -d db
```

## 2. Buat database

Sekali saja. Perintah ini memasang seluruh modul ClickERP:

```bash
set -a && . ./.env && set +a
MODS=$(ls addons | grep '^clickerp_' | paste -sd, -)
docker-compose run --rm web -d clickerp --db_host=db --db_user=odoo \
  --db_password="$POSTGRES_PASSWORD" -i "$MODS" \
  --load-language=id_ID --without-demo=all --stop-after-init
```

Perusahaan pertamanya langsung memakai negara Indonesia, rupiah, bagan akun dan pajak Indonesia, serta persediaan perpetual dengan harga pokok rata-rata. Semuanya masih bisa diganti sebelum transaksi pertama.

## 3. Jalankan dan masuk

```bash
docker-compose up -d web
```

Buka <http://127.0.0.1:8069>. Akun awalnya `admin` dengan kata sandi `admin`; **segera ganti kata sandinya**. Selama belum diganti, halaman [Keamanan Masuk](modul/fondasi.md#keamanan-masuk) memperingatkannya. Setelah itu, beri peran kepada pengguna lain lewat [Izin dan Peran](IZIN_DAN_PERAN.md).

### Daftar wilayah

Daftar kota, kecamatan, kelurahan, dan kode pos diunduh terpisah, cukup sekali. Selama belum ada, kota di kontak harus diketik sendiri.

```bash
./tools/wilayah.sh
```

Perlu internet dan sekitar dua menit. ClickERP tetap bisa dipakai, dan kontak yang sudah ada tidak diubah. Sesudahnya, muat ulang halaman di peramban. Rincian datanya ada di [Mesin Alamat](address-engine.md).

Kategori, parameter, satuan teknis, dan industri untuk katalog instrumen terisi sendiri saat pemasangan. Cara melengkapinya lagi ada di [Katalog Instrumen](product-intelligence-capability.md#mengisi-master).

## 4. Siapkan perusahaan

Masuk sebagai administrator. Di database baru, yang terbuka lebih dulu adalah **Mulai memakai ClickERP**: pilih [pindah dari sistem lama](modul/fondasi.md#pindah-dari-sistem-lama) atau mulai dari kosong.

Bila mulai dari kosong, buka **Pemandu Persiapan** di menu kiri. Halaman itu memeriksa sendiri apa yang belum siap. Punya [profil perusahaan](modul/fondasi.md#profil-perusahaan)? Muat di sana, dan sebagian besar langkah di bawah terisi sekaligus. Urutan yang disarankan, sebelum transaksi pertama:

| Langkah | Dikerjakan oleh | Yang terjadi bila dilewati |
|---|---|---|
| 1. Nama, alamat, NPWP, dan **logo** perusahaan | Administrator | Surat ke pelanggan memakai logo ClickERP dan alamat kosong |
| 2. Server email keluar | Administrator | Penawaran, undangan, dan pengingat tidak terkirim |
| 3. Pengguna beserta perannya, sedikitnya dua administrator | Administrator | Satu orang lupa sandi, semuanya terkunci |
| 4. **Nilai Persediaan** di **Pengaturan ▸ Inventaris** | Administrator | Bila diganti ke Periodik, harga pokok baru benar setelah **penutupan persediaan** dijalankan |
| 5. Jurnal bank beserta **nomor rekeningnya** | Manajer Keuangan | Faktur tidak menyebut ke mana pelanggan membayar |
| 6. Pelanggan, pemasok, dan produk | Penjualan, Pembelian, Administrator | |
| 7. Stok awal: Gudang mengisi hitungannya, Manajer Gudang menerapkannya | Gudang | |
| 8. Jurnal saldo awal | Manajer Keuangan | |

- **Saldo Persediaan di jurnal saldo awal harus sama dengan nilai stok awal.** Stok awal tidak membuat jurnal sendiri. Bila berbeda, nilai stok di neraca tidak akan cocok.
- **Piutang dan utang lama lebih baik dimasukkan sebagai faktur dan tagihan per dokumen.** Bila hanya satu baris jurnal, jatuh tempo dan pengingatnya tidak berjalan.
- Isi `HCM_ENCRYPTION_KEY` dan `MONEY_ENCRYPTION_KEY` di `.env` sebelum data karyawan dan rekening dimasukkan.

## Menjalankan tes

Regresi penuh memasang semua modul ke database kosong, lalu menjalankan tesnya:

```bash
set -a && . ./.env && set +a
MODS=$(ls addons | grep '^clickerp_' | paste -sd, -)
TAGS=$(ls addons | grep '^clickerp_' | sed 's#^#/#' | paste -sd, -)
docker-compose run --rm web -d clickerp_test --db_host=db --db_user=odoo \
  --db_password="$POSTGRES_PASSWORD" -i "$MODS" --load-language=id_ID \
  --test-enable --test-tags "$TAGS" --stop-after-init
```

Selain fungsi, ada tes yang menegakkan panduan pengguna, isian cepat, ikon modul, dan hak akses lintas modul (`addons/clickerp_roles/tests/`).

## Struktur repositori

| Folder | Isi |
|---|---|
| `addons/` | Modul ClickERP |
| `odoo/` | Inti ERP, submodule yang dikunci pada satu commit |
| `docs/` | Panduan, rancangan, dan standar |
| `brand-assets/` | Logo dan ikon yang diterapkan saat build |
| `config/`, `tools/` | Konfigurasi server dan skrip bantu |

## Mencadangkan dan memulihkan

Database dan lampirannya dicadangkan tiap malam oleh layanan `cadangan`. Nyalakan sekali, dan ia menyala lagi sendiri setelah Docker dijalankan ulang:

```bash
docker-compose up -d cadangan
```

Hasilnya ada di folder `ClickERP-Cadangan` di folder pengguna yang menjalankannya. Jadwal, berapa lama disimpan, riwayat, dan tombol **Cadangkan Sekarang** ada di **Pengaturan ▸ Pencadangan**.

Setiap cadangan dibaca ulang dari awal sampai akhir sebelum dicatat berhasil. Sebulan sekali, cadangan terbaru dipulihkan ke database percobaan, isinya dicocokkan, lalu percobaannya dibuang.

### Tempat kedua

Cadangan di komputer yang sama hilang bersama komputernya. Tambahkan dua baris ini ke `.env`, dengan alamat folder Anda sendiri:

```
BACKUP_DIR=/alamat/folder/cadangan
BACKUP_COPY_DIR=/alamat/disk/kedua
```

Beri tanda di folder kedua, lalu jalankan ulang layanannya. Tanpa tanda itu foldernya tidak ditulisi, supaya disk luar yang tercabut ketahuan:

```bash
touch /alamat/disk/kedua/.clickerp-cadangan
docker-compose up -d cadangan
```

Folder itu harus bisa dibaca Docker. Di Mac dengan Colima, bawaannya hanya folder pengguna; disk luar perlu ditambahkan di pengaturan Colima.

Yang lama di tempat kedua ikut dirapikan menurut aturan yang sama. Lampirannya tidak dihapus di sana.

**Isi cadangannya memuat gaji dan data pelanggan.** Di komputer server isinya tidak bersandi, jadi pakai disk yang bersandi dan jangan folder yang dibagikan. Untuk tempat kedua, ikuti langkah berikut.

### Menyandikan tempat kedua

Server hanya diberi kunci untuk mengunci. Kunci pembukanya Anda yang simpan, jadi disk yang hilang tidak bisa dibaca, bahkan dengan bantuan servernya.

1. Di komputer Anda sendiri, bukan di server, pasang [age](https://github.com/FiloSottile/age), lalu buat kuncinya:

   ```bash
   age-keygen -o kunci-cadangan.txt
   ```

2. Simpan `kunci-cadangan.txt` di dua tempat yang aman, misalnya pengelola kata sandi dan brankas. **Bila berkas ini hilang, salinan di tempat kedua tidak bisa dibuka oleh siapa pun.**
3. Salin tulisan berawalan `age1` yang muncul di layar ke `.env` server. Bila ada dua pemegang kunci, tulis keduanya dipisah spasi, di dalam tanda kutip:

   ```
   BACKUP_SEAL_KEY=age1...
   ```

4. Jalankan ulang layanannya:

   ```bash
   docker-compose up -d --build cadangan
   ```

5. Klik **Cadangkan Sekarang**, dan pastikan Tempat Kedua bertuliskan **Tersimpan dan bersandi**.
6. **Buktikan kuncinya bisa membuka.** Lakukan di komputer yang bukan server, dengan disk keduanya terpasang:

   ```bash
   docker build -t clickerp-cadangan -f tools/cadangan.Dockerfile tools
   ```

   ```bash
   docker run --rm -i --network none -v /alamat/disk/kedua:/kedua:ro -v "$HOME/hasil-buka:/buka" -v "$PWD/tools/cadangkan.sh:/c.sh:ro" --entrypoint sh clickerp-cadangan /c.sh buka /kedua /buka < kunci-cadangan.txt
   ```

   Setiap berkas dicocokkan dengan sidiknya. Hasilnya folder cadangan biasa tanpa sandi, siap untuk langkah Memulihkan. Hapus setelah selesai.

- Salinan lama yang belum bersandi tidak dihapus sendiri. Layarnya mengingatkan sampai Anda menghapusnya.
- Kunci yang salah tulis atau hilang menghentikan penyalinan ke tempat kedua, dan administrator diperingatkan. Datanya tidak pernah disalin tanpa sandi sebagai gantinya.
- Uji pemulihan bulanan memakai cadangan di server. Untuk tempat kedua, ulangi langkah 6 sedikitnya setahun sekali.

**Berkas `.env` tidak ikut dicadangkan.** Kunci `HCM_ENCRYPTION_KEY` dan `MONEY_ENCRYPTION_KEY` di dalamnya diperlukan untuk membaca data pribadi dan rekening yang bersandi. Simpan salinannya di tempat lain.

### Memulihkan

Lihat cadangan yang ada, lalu pakai namanya di perintah berikutnya:

```bash
docker-compose exec cadangan sh /cadangkan.sh daftar
```

Pulihkan ke database percobaan dulu, **jangan ke database yang dipakai**. Baris terakhir mematikan email dan tugas terjadwal, supaya salinannya tidak mengirim apa pun:

```bash
N=clickerp-20261228-0100
docker-compose exec db createdb -U odoo clickerp_coba
docker-compose exec cadangan pg_restore --no-owner -d clickerp_coba /cadangan/harian/$N.dump
docker-compose exec db psql -U odoo -d clickerp_coba -c "update ir_cron set active=false" -c "update ir_mail_server set active=false"
```

Lampirannya ada di folder `berkas` di tempat cadangan. Salin isinya ke folder `filestore/clickerp_coba` di volume `clickerp-data`:

```bash
docker-compose run --rm --no-deps -T -v "$HOME/ClickERP-Cadangan/berkas:/berkas:ro" --user root --entrypoint sh web \
  -c 'mkdir -p /var/lib/odoo/filestore/clickerp_coba && cp -r /berkas/. /var/lib/odoo/filestore/clickerp_coba/ && chown -R odoo /var/lib/odoo/filestore/clickerp_coba'
```

### Tanpa aplikasi

Bila aplikasinya tidak bisa dibuka, cadangan tetap bisa dibuat dan diuji dari komputer server:

```bash
docker-compose exec cadangan sh /cadangkan.sh sekali
docker-compose exec cadangan sh /cadangkan.sh uji
```

## Menyala sendiri

Database, aplikasi, dan pencadangan mulai ulang sendiri setelah servernya mati, dan aplikasinya menunggu sampai databasenya siap. Yang Anda hentikan sendiri dengan `docker stop` tetap berhenti.

Di server Linux, pasang sekali:

```bash
sudo tools/mulai_sendiri.sh pasang
```

Lihat keadaannya kapan saja, tanpa mengubah apa pun:

```bash
tools/mulai_sendiri.sh periksa
```

- Tanpa `sudo`, perintah yang membutuhkan hak administrator hanya ditulis di layar.
- **Komputernya sendiri juga harus menyala saat listrik kembali.** Atur di BIOS atau UEFI, biasanya bernama Restore on AC Power Loss.
- **Bila diskanya disandikan,** seseorang harus memasukkan sandinya saat menyala, atau pakai TPM. Jangan mematikan penyandiannya demi ini.
- Pakai UPS, supaya databasenya sempat ditutup dengan benar.
- Di Mac atau Windows untuk pengembangan, jalankan Dockernya sendiri; layanannya menyusul.

## Memperbarui

ClickERP yang sudah terpasang tidak perlu dipasang ulang. Dari folder ClickERP di server:

```bash
git pull
```

```bash
./tools/perbarui.sh
```

Alat itu mencadangkan dulu, memperbarui hanya modul yang versinya tertinggal, lalu menyalakan servernya lagi. Data dan pengaturannya tetap. Selama beberapa menit ClickERP tidak bisa dibuka, jadi kabari yang lain dulu. Sesudahnya, muat ulang halaman di peramban.

- **Hanya ingin melihat** apa yang tertinggal: `./tools/perbarui.sh periksa`.
- **Nama databasenya bukan `clickerp`?** Tuliskan: `./tools/perbarui.sh jalankan nama_database`.
- **Cadangannya gagal?** Pembaruannya dibatalkan dan tidak ada yang berubah.
- **Migrasi data sedang berjalan?** Tetap aman. Yang sudah diambil, jawaban di Meja Konfirmasi, dan stok yang sudah dihitung tidak hilang, lalu pengambilannya berlanjut sendiri.

## Memperbarui inti

Inti ERP adalah Odoo 20.0 Community dan tidak disunting langsung; semua perubahan ClickERP ada di `addons/` dan `brand-assets/`. Commit-nya dikunci agar hasil pemasangan selalu sama. **Jangan jalankan `git submodule update --remote`.** Naikkan versinya dengan sengaja, lalu jalankan regresi penuh sebelum menggabungkannya.

## Memakai alamat web sendiri

Arahkan semua jalur ke ClickERP yang sama, termasuk `/websocket` untuk pemberitahuan langsung. Contoh untuk nginx:

```nginx
location / {
    proxy_pass http://127.0.0.1:8069;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_read_timeout 720s;
    client_max_body_size 64m;
}
location /websocket {
    proxy_pass http://127.0.0.1:8069;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
}
```

**Selalu muncul “Sesi Kadaluwarsa” sesaat setelah masuk?** Biasanya `/websocket` diarahkan ke aplikasi lain di server yang sama, misalnya lewat port 8072. Aplikasi itu menimpa sesi ClickERP. Samakan tujuannya dengan `location /`.

## Menuju produksi

Siapkan konfigurasi tersendiri: proxy HTTPS, tempat kedua untuk cadangan, dan server tanpa mode `--dev`.
