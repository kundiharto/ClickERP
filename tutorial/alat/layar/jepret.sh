#!/bin/sh
# Ambil ulang tangkapan layar satu alur, terang lalu gelap, dari titik simpan yang sama.
# Pakai: ./jepret.sh penjualan
set -eu
cd "$(dirname "$0")"
for TEMA in terang gelap; do
  ../server_uji.sh pulihkan >/dev/null
  echo "== $1 ($TEMA)"
  TEMA=$TEMA node "$1.mjs"
done
