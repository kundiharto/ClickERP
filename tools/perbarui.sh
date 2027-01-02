#!/bin/sh
# Memperbarui ClickERP yang sudah terpasang, tanpa memasang ulang (docs/INSTALASI.md#memperbarui).
#   periksa [DATABASE]   sebutkan modul yang versinya tertinggal, tanpa mengubah apa pun
#   jalankan [DATABASE]  cadangkan, perbarui modul yang tertinggal, lalu nyalakan lagi
# Ambil kode terbarunya dulu: git pull
set -eu
cd "$(dirname "$0")/.."

CARA=${1:-jalankan}
DB=${2:-clickerp}
if docker compose version >/dev/null 2>&1; then K="docker compose"; else K="docker-compose"; fi

versi_kode() { sed -n "s/^[[:space:]]*['\"]version['\"][[:space:]]*:[[:space:]]*['\"]\([0-9.]*\)['\"].*/\1/p" "addons/$1/__manifest__.py" 2>/dev/null | head -1; }

tertinggal() {
    $K exec -T db psql -X -U odoo -d "$DB" -At -F ' ' -c "select name, latest_version from ir_module_module where state = 'installed' and name like 'clickerp\_%' order by name" </dev/null |
    while read -r modul terpasang; do
        kode=$(versi_kode "$modul")
        if [ -n "$kode" ] && [ "$kode" != "$terpasang" ]; then echo "$modul $terpasang $kode"; fi
    done
}

DAFTAR=$(tertinggal)
if [ -z "$DAFTAR" ]; then
    echo "Semua modul sudah versi terbaru."
    exit 0
fi
echo "Yang diperbarui:"
echo "$DAFTAR" | sed 's/^\([^ ]*\) \([^ ]*\) \(.*\)$/  \1: \2 menjadi \3/'
[ "$CARA" = jalankan ] || exit 0

SANDI=$(sed -n 's/^POSTGRES_PASSWORD=//p' .env | tail -1 | tr -d "\"'")
[ -n "$SANDI" ] || { echo "POSTGRES_PASSWORD belum ada di .env" >&2; exit 1; }
echo "Menyiapkan program..."
git submodule update --init --depth 1
$K build -q web
echo "Mencadangkan dulu..."
$K run --rm -T -e BACKUP_DB="$DB" cadangan sekali </dev/null || { echo "Cadangan gagal, jadi pembaruan dibatalkan. Tidak ada yang berubah." >&2; exit 1; }

$K stop web
MODUL=$(echo "$DAFTAR" | cut -d' ' -f1 | paste -sd, -)
echo "Memperbarui..."
HASIL=0
$K run --rm -T --no-deps web -d "$DB" --db_host=db --db_user=odoo --db_password="$SANDI" --max-cron-threads=0 -u "$MODUL" --stop-after-init </dev/null || HASIL=$?
$K up -d web
if [ "$HASIL" != 0 ] || [ -n "$(tertinggal)" ]; then
    echo "Pembaruannya belum selesai. Simpan tulisan di atas, lalu ulangi: ./tools/perbarui.sh" >&2
    exit 1
fi
echo "Selesai. Muat ulang halaman ClickERP di peramban."
