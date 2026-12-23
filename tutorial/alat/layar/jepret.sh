#!/bin/sh
# Ambil ulang tangkapan layar satu alur dari titik simpannya, terang dan gelap sekaligus.
# Pakai: ./jepret.sh <alur> [titik simpan awal] [simpan hasilnya sebagai]
#   ./jepret.sh penjualan
#   ./jepret.sh pembelian pesanan diterima
#   TEMA=gelap ./jepret.sh mulai tim   (satu tema saja, untuk layar berisi grafik kanvas)
set -eu
cd "$(dirname "$0")"
../server_uji.sh pulihkan "${2:-awal}" >/dev/null 2>&1
echo "== $1 (${TEMA:-dua tema})"
node "$1.mjs"
[ -z "${3:-}" ] || ../server_uji.sh simpan "$3"
