#!/usr/bin/env bash
set -euo pipefail

BIN_DIR="${XDG_BIN_HOME:-${HOME}/.local/bin}"
APP_DIR="${XDG_DATA_HOME:-${HOME}/.local/share}/applications"
CONFIG_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/regama-linux"
STATE_DIR="${XDG_STATE_HOME:-${HOME}/.local/state}/regama-linux"
MIMEAPPS="${XDG_CONFIG_HOME:-${HOME}/.config}/mimeapps.list"

PURGE=0
if [ "${1:-}" = "--purge" ]; then
    PURGE=1
elif [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
    echo "Usage: ./uninstall.sh [--purge]"
    echo "  --purge  Also remove config (${CONFIG_DIR}) and logs (${STATE_DIR})"
    exit 0
fi

rm -f "${BIN_DIR}/regama-protocol-handler"
rm -f "${APP_DIR}/regama-launcher.desktop"

if [ -f "${MIMEAPPS}" ]; then
    sed -i '/^x-scheme-handler\/regama=regama-launcher\.desktop$/d' "${MIMEAPPS}"
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APP_DIR}" || true
fi

if [ "${PURGE}" -eq 1 ]; then
    rm -rf "${CONFIG_DIR}" "${STATE_DIR}"
fi

echo "Uninstalled ReGaMa Linux protocol handler."
