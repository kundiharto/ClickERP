#!/bin/sh
# Ambil ulang tangkapan layar satu alur, terang lalu gelap, dari titik simpan yang sama.
# Pakai: ./jepret.sh <alur> [titik simpan awal] [simpan hasilnya sebagai]
#   ./jepret.sh penjualan
#   ./jepret.sh pembelian pesanan diterima
set -eu
cd "$(dirname "$0")"
for TEMA in gelap terang; do
  ../server_uji.sh pulihkan "${2:-awal}" >/dev/null
  echo "== $1 ($TEMA)"
  TEMA=$TEMA node "$1.mjs"
done
[ -z "${3:-}" ] || ../server_uji.sh simpan "$3"
