#!/bin/sh
# Setelah kode ClickERP berubah: bangun berkas gaya sekali, lalu simpan ke titiknya. Tanpa ini setiap "pulihkan" membangunnya ulang.
# Pakai: ./hangat.sh [titik]
set -eu
cd "$(dirname "$0")"
../server_uji.sh pulihkan "${1:-awal}"
node hangat.mjs
../server_uji.sh simpan "${1:-awal}"
