#!/bin/sh
# Supaya ClickERP hidup lagi sendiri setelah server Linux-nya mati (docs/INSTALASI.md#menyala-sendiri).
#   periksa   tampilkan keadaannya, tanpa mengubah apa pun
#   pasang    layanan ClickERP mulai ulang sendiri, dan Docker ikut menyala bersama komputernya
# Tanpa hak administrator, perintah yang membutuhkannya hanya ditulis di layar.
set -eu

layanan() { docker ps -a --format '{{.Names}}' | grep -E '^clickerp.*[-_](db|web|cadangan)[-_][0-9]+$' || true; }
linux() { [ "$(uname)" = Linux ]; }
menyala() { [ "$(systemctl is-enabled docker 2>/dev/null || true)" = enabled ]; }

periksa() {
    echo "Layanan (mulai ulang, kesehatan):"
    for w in $(layanan); do
        echo "  $w: $(docker inspect -f '{{.HostConfig.RestartPolicy.Name}} {{if .State.Health}}{{.State.Health.Status}}{{else}}-{{end}}' "$w")"
    done
    if ! linux; then
        echo "Pemeriksaan selebihnya hanya untuk server Linux."
        return
    fi
    if menyala; then
        echo "Docker menyala bersama komputernya: ya"
    else
        echo "Docker belum menyala bersama komputernya. Jalankan:"
        echo "  sudo systemctl enable --now docker"
    fi
    if [ "$(systemctl is-enabled sleep.target 2>/dev/null || true)" != masked ]; then
        echo "Komputer ini bisa tidur, dan ClickERP ikut berhenti. Untuk mencegahnya, jalankan:"
        echo "  sudo systemctl mask sleep.target suspend.target hibernate.target"
    fi
    echo "Periksa juga BIOS atau UEFI: atur supaya komputernya menyala sendiri saat listrik kembali (biasanya bernama Restore on AC Power Loss)."
}

pasang() {
    daftar=$(layanan | tr '\n' ' ' | sed 's/ $//')
    if [ -n "$daftar" ]; then
        # shellcheck disable=SC2086
        docker update --restart unless-stopped $daftar >/dev/null
    else
        echo "Belum ada layanan ClickERP. Jalankan dulu: docker-compose up -d"
    fi
    if linux && ! menyala && [ "$(id -u)" = 0 ]; then
        systemctl enable --now docker
    fi
    periksa
}

case "${1:-}" in
    periksa|pasang) "$1" ;;
    *) echo "Pakai: tools/mulai_sendiri.sh periksa | pasang" >&2; exit 2 ;;
esac
