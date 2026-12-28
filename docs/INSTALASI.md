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

## 3. Jalankan dan masuk

```bash
docker-compose up -d web
```

Buka <http://127.0.0.1:8069>. Akun awalnya `admin` dengan kata sandi `admin`; **segera ganti kata sandinya**. Setelah itu, beri peran kepada pengguna lain lewat [Izin dan Peran](IZIN_DAN_PERAN.md).

Data wilayah untuk mesin alamat diunduh terpisah; caranya ada di [Mesin Alamat](address-engine.md).

Kategori, parameter, satuan teknis, dan industri untuk katalog instrumen terisi sendiri saat pemasangan. Cara melengkapinya lagi ada di [Katalog Instrumen](product-intelligence-capability.md#mengisi-master).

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

Yang dicadangkan ada dua: database dan berkas lampiran. Jalankan keduanya berurutan, sebaiknya saat tidak ada yang bekerja. Simpan hasilnya juga di luar komputer server.

```bash
T=$(date +%Y%m%d-%H%M)
docker-compose exec -T db pg_dump -U odoo -Fc clickerp > clickerp-$T-db.dump
docker-compose run --rm --no-deps -T --entrypoint tar web -C /var/lib/odoo -czf - . > clickerp-$T-berkas.tar.gz
```

Periksa bahwa cadangannya terbaca. Angkanya harus lebih dari nol:

```bash
docker-compose exec -T db pg_restore -l < clickerp-$T-db.dump | grep -c "TABLE DATA"
tar -tzf clickerp-$T-berkas.tar.gz | wc -l
```

Uji pemulihannya ke database percobaan, **jangan ke database yang dipakai**. Baris terakhir mematikan email dan tugas terjadwal, supaya salinannya tidak mengirim apa pun:

```bash
docker-compose exec -T db createdb -U odoo clickerp_coba
docker-compose exec -T db pg_restore -U odoo --no-owner -d clickerp_coba < clickerp-$T-db.dump
docker-compose exec -T db psql -U odoo -d clickerp_coba -c "update ir_cron set active=false" -c "update ir_mail_server set active=false"
```

Berkas lampirannya ada di folder `filestore/clickerp` di dalam arsipnya. Untuk membuka database percobaan lengkap dengan lampirannya, salin folder itu menjadi `filestore/clickerp_coba`.

Aplikasi tidak mencadangkan dirinya sendiri. Jadwalkan perintah pertama di komputer servernya.

## Memperbarui inti

Inti ERP adalah Odoo 20.0 Community dan tidak disunting langsung; semua perubahan ClickERP ada di `addons/` dan `brand-assets/`. Commit-nya dikunci agar hasil pemasangan selalu sama. **Jangan jalankan `git submodule update --remote`.** Naikkan versinya dengan sengaja, lalu jalankan regresi penuh sebelum menggabungkannya.

## Menuju produksi

Siapkan konfigurasi tersendiri: proxy HTTPS, pencadangan terjadwal beserta uji pemulihannya, dan server tanpa mode `--dev`.
