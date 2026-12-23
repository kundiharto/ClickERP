#!/bin/sh
# Pasang wkhtmltopdf 0.12.6.1 (Qt yang ditambal, agar kepala dan kaki halaman tampil) dari rilis resmi proyeknya.
set -eu
VERSI=0.12.6.1-3
ARCH=$(dpkg --print-architecture)
case "$ARCH" in
  amd64) SHA=98ba0d157b50d36f23bd0dedf4c0aa28c7b0c50fcdcdc54aa5b6bbba81a3941d ;;
  arm64) SHA=b6606157b27c13e044d0abbe670301f88de4e1782afca4f9c06a5817f3e03a9c ;;
  *) echo "Arsitektur $ARCH belum didukung" >&2; exit 1 ;;
esac
BERKAS=/tmp/wkhtmltox.deb
curl -fsSL -o "$BERKAS" "https://github.com/wkhtmltopdf/packaging/releases/download/$VERSI/wkhtmltox_$VERSI.bookworm_$ARCH.deb"
echo "$SHA  $BERKAS" | sha256sum -c -
apt-get update
apt-get install -y --no-install-recommends "$BERKAS"
rm -rf "$BERKAS" /var/lib/apt/lists/*
wkhtmltopdf --version | grep -q "with patched qt"
