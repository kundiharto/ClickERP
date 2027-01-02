#!/bin/sh
# Mengisi daftar kota, kecamatan, kelurahan, dan kode pos Indonesia (docs/INSTALASI.md#daftar-wilayah).
#   ./tools/wilayah.sh [DATABASE]
# Datanya diunduh dari internet. Boleh diulang; yang sudah ada tidak digandakan, dan kontak tidak diubah.
set -eu
cd "$(dirname "$0")/.."

DB=${1:-clickerp}
if docker compose version >/dev/null 2>&1; then K="docker compose"; else K="docker-compose"; fi
SANDI=$(sed -n 's/^POSTGRES_PASSWORD=//p' .env | tail -1 | tr -d "\"'")
[ -n "$SANDI" ] || { echo "POSTGRES_PASSWORD belum ada di .env" >&2; exit 1; }

echo "Mengunduh dan mengisi daftar wilayah, sekitar dua menit..."
HASIL=0
$K run --rm -T --no-deps --entrypoint python web /opt/odoo/odoo-bin --addons-path=/opt/odoo/addons,/mnt/clickerp-addons seed_addresses \
    -c /etc/odoo/odoo.conf --db_host=db --db_user=odoo --db_password="$SANDI" -d "$DB" \
    --source-dir /tmp/wilayah --countries ID --only kemendagri --download </dev/null || HASIL=$?

JUMLAH=$($K exec -T db psql -X -U odoo -d "$DB" -At -F ' ' -c "select (select count(*) from res_city c join res_country n on n.id = c.country_id where n.code = 'ID'), (select count(*) from clickerp_address_district), (select count(*) from clickerp_address_subdistrict)" </dev/null)
set -- $JUMLAH
if [ "$HASIL" != 0 ] || [ "${1:-0}" -lt 400 ] || [ "${2:-0}" -lt 1 ] || [ "${3:-0}" -lt 1 ]; then
    echo "Daftar wilayahnya belum lengkap. Periksa sambungan internet server, lalu ulangi: ./tools/wilayah.sh" >&2
    exit 1
fi
echo "Selesai: $1 kota dan kabupaten, $2 kecamatan, $3 kelurahan dan desa. Muat ulang halaman ClickERP di peramban."
