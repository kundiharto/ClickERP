#!/bin/sh
# Server uji untuk Tutorial ClickERP: database, berkas, dan port terpisah dari server utama.
# Pakai: ./server_uji.sh pasang | jalan | henti | shell <berkas.py> | shell-semua <daftar> | perbarui <modul> | simpan | pulihkan | hapus
set -eu
DB=${DB:-clickerp_tutorial}
PORT=${PORT:-8075}
NAMA=${NAMA:-clickerp-tutorial}
IMAGE=${IMAGE:-clickerp-odoo-web:latest}
JARINGAN=${JARINGAN:-clickerp-odoo_default}
DBHOST=${DBHOST:-clickerp-tutorial-db}
AKAR=$(cd "$(dirname "$0")/../.." && pwd)
# Di worktree, .env hanya ada di folder repo utama.
ENVFILE=${ENVFILE:-$(cd "$AKAR" && cd "$(git rev-parse --git-common-dir)/.." && pwd)/.env}
[ "$DB" = clickerp ] && { echo "Menolak memakai database utama"; exit 1; }
PGPASS=$(sed -n 's/^POSTGRES_PASSWORD=//p' "$ENVFILE" | tr -d "\"'")

# Kata sandi latihan dibuat acak di tiap komputer dan tidak masuk git.
SANDI="$AKAR/tutorial/.sandi-latihan"
[ -s "$SANDI" ] || LC_ALL=C tr -dc 'a-z0-9' < /dev/urandom | head -c 16 > "$SANDI"

# Server database sendiri, tanpa jaminan tahan mati listrik: menyalin titik simpan jadi hitungan detik. Hanya untuk data latihan.
if [ "$DBHOST" = clickerp-tutorial-db ] && [ "$(docker inspect -f '{{.State.Running}}' "$DBHOST" 2>/dev/null)" != true ]; then
  docker start "$DBHOST" >/dev/null 2>&1 || docker run -d --name "$DBHOST" --network "$JARINGAN" --memory 900m \
    -e POSTGRES_USER=odoo -e POSTGRES_DB=postgres -e POSTGRES_PASSWORD="$PGPASS" -v clickerp-tutorial-pg:/var/lib/postgresql/data \
    postgres:16-alpine -c fsync=off -c synchronous_commit=off -c full_page_writes=off -c shared_buffers=192MB -c max_wal_size=2GB >/dev/null
  until docker exec "$DBHOST" pg_isready -qU odoo -h 127.0.0.1; do sleep 1; done
fi

PERINTAH=server
# Tanpa kunci AI, tanpa OmniCRM, dan SMTP ke port mati: tidak ada pesan nyata yang bisa keluar.
odoo() {
  opsi=$1; shift
  # shellcheck disable=SC2086
  docker run $opsi --entrypoint python --network "$JARINGAN" --memory 1200m --oom-score-adj 900 \
    -v "$AKAR/addons:/mnt/clickerp-addons:ro" -v "$AKAR/tutorial:/tutorial:ro" -v clickerp-tutorial-data:/var/lib/odoo \
    "$IMAGE" /opt/odoo/odoo-bin $PERINTAH -c /etc/odoo/odoo.conf "$@" -d "$DB" --db_host="$DBHOST" --db_user=odoo --db_password="$PGPASS" \
    --smtp=127.0.0.1 --smtp-port=9
}
shell() { PERINTAH=shell odoo "--rm -i" --no-http --log-level=warn < "$1"; }
salin() {
  docker exec "$DBHOST" dropdb -U odoo --force --if-exists "$2"
  docker exec "$DBHOST" psql -qU odoo -d postgres -c "select pg_terminate_backend(pid) from pg_stat_activity where datname='$1'" >/dev/null
  docker exec "$DBHOST" createdb -U odoo --strategy=file_copy -T "$1" "$2"
}

case ${1:-} in
  pasang)
    MODS=$(ls "$AKAR/addons" | grep '^clickerp_' | paste -sd, -)
    odoo --rm -i base,web --load-language=id_ID --without-demo=all --stop-after-init --log-level=warn
    shell "$AKAR/tutorial/alat/data/00_dasar.py"
    odoo --rm -i "$MODS,$(paste -sd, - < "$AKAR/tutorial/alat/aplikasi.txt")" --without-demo=all --stop-after-init --log-level=warn
    ;;
  perbarui) # Setelah kode modul berubah: ./server_uji.sh perbarui modul_a,modul_b [modul_baru]
          docker rm -f $NAMA >/dev/null 2>&1 || true
          odoo --rm -u "$2" ${3:+-i "$3"} --stop-after-init --log-level=warn ;;
  jalan)  docker rm -f $NAMA >/dev/null 2>&1 || true
          odoo "-d --name $NAMA -p 127.0.0.1:$PORT:8069" --max-cron-threads=0 --limit-time-real=600 >/dev/null
          echo "http://localhost:$PORT" ;;
  henti)  docker rm -f $NAMA ;;
  shell)  shell "$2" ;;
  shell-semua) grep '\.py$' "$2" | while read -r f; do echo "$f"; shell "$AKAR/tutorial/$f"; done ;;
  # Titik simpan bernama (bawaan: awal), misalnya "simpan pesanan": agar tangkapan layar selalu dimulai dari keadaan dan nomor dokumen yang sama.
  simpan)   salin "$DB" "${DB}_${2:-awal}" ;;
  pulihkan) salin "${DB}_${2:-awal}" "$DB" ;;
  hapus)  docker rm -f $NAMA >/dev/null 2>&1 || true
          for d in $(docker exec "$DBHOST" psql -U odoo -d postgres -Atc "select datname from pg_database where datname='$DB' or starts_with(datname, '${DB}_')"); do
            docker exec "$DBHOST" dropdb -U odoo --if-exists "$d"
          done
          [ "$DBHOST" = clickerp-tutorial-db ] && docker rm -f "$DBHOST" >/dev/null && docker volume rm clickerp-tutorial-pg
          docker volume rm clickerp-tutorial-data ;;
  *) sed -n 2,3p "$0" ;;
esac
