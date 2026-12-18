#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
LAUNCHER_BIN="${SCRIPT_DIR}/regama-launcher"

echo "Masaüstü kısayolu ve regama:// protokol kaydı kaldırılıyor..."
/usr/bin/python3 "${LAUNCHER_BIN}" --uninstall-desktop || true
rm -f "${HOME}/.local/bin/regama-launcher"

if [[ "${1:-}" == "--purge" ]]; then
    echo "Oyun dosyaları, prefix ve ayarlar siliniyor..."
    rm -rf "${XDG_DATA_HOME:-${HOME}/.local/share}/regama"
    rm -rf "${XDG_CONFIG_HOME:-${HOME}/.config}/regama"
    echo "Tüm veriler temizlendi."
else
    echo "Kısayol ve protokol kaldırıldı."
    echo "(Oyun dosyalarını ve Wine/Proton prefix'ini de silmek için: ./uninstall.sh --purge)"
fi
