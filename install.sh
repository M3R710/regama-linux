#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${XDG_BIN_HOME:-${HOME}/.local/bin}"
APP_DIR="${XDG_DATA_HOME:-${HOME}/.local/share}/applications"
CONFIG_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/regama-linux"
CONFIG_FILE="${CONFIG_DIR}/config.env"
INSTALLED_BIN="${BIN_DIR}/regama-protocol-handler"
DESKTOP_FILE="${APP_DIR}/regama-launcher.desktop"

OPT_PREFIX=""
OPT_PROTON=""
OPT_UMU=""
OPT_WINE=""

usage() {
    cat <<EOF
Usage: ./install.sh [OPTIONS]

Install the regama:// URL protocol handler for Linux (Lutris / Wine / Proton).

Options:
  --prefix <path>   Path to the Wine/Proton prefix containing ReGaMa
  --proton <path>   Path to a Proton / GE-Proton directory (or "GE-Proton")
  --umu <path>      Path to the umu-run executable
  --wine <path>     Path to a wine executable (uses Wine instead of umu-run)
  -h, --help        Show this help message
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --prefix)
            OPT_PREFIX="${2:?Missing value for --prefix}"
            shift 2
            ;;
        --proton)
            OPT_PROTON="${2:?Missing value for --proton}"
            shift 2
            ;;
        --umu)
            OPT_UMU="${2:?Missing value for --umu}"
            shift 2
            ;;
        --wine)
            OPT_WINE="${2:?Missing value for --wine}"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

mkdir -p "${BIN_DIR}" "${APP_DIR}" "${CONFIG_DIR}"

install -m 755 "${SCRIPT_DIR}/regama-protocol-handler.sh" "${INSTALLED_BIN}"

# Write config only if options were passed or config does not exist yet
if [ -n "${OPT_PREFIX}${OPT_PROTON}${OPT_UMU}${OPT_WINE}" ] || [ ! -f "${CONFIG_FILE}" ]; then
    {
        echo "# ReGaMa Linux protocol handler configuration"
        echo "# Leave values empty to auto-detect at launch time."
        printf 'REGAMA_PREFIX=%q\n' "${OPT_PREFIX}"
        printf 'REGAMA_PROTONPATH=%q\n' "${OPT_PROTON}"
        printf 'REGAMA_UMU_RUN=%q\n' "${OPT_UMU}"
        printf 'REGAMA_WINE=%q\n' "${OPT_WINE}"
    } > "${CONFIG_FILE}"
fi

cat > "${DESKTOP_FILE}" <<EOF
[Desktop Entry]
Type=Application
Name=ReGaMa Launcher
Comment=Launch ReGaMa games via regama:// protocol
Exec=${INSTALLED_BIN} %u
Icon=applications-games
Terminal=false
Categories=Game;
MimeType=x-scheme-handler/regama;
StartupWMClass=regamalauncher.exe
NoDisplay=false
EOF

if command -v xdg-mime >/dev/null 2>&1; then
    xdg-mime default regama-launcher.desktop x-scheme-handler/regama
else
    echo "Warning: xdg-mime not found; please register x-scheme-handler/regama manually." >&2
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APP_DIR}" || true
fi

echo "Installed handler: ${INSTALLED_BIN}"
echo "Installed desktop: ${DESKTOP_FILE}"
echo "Configuration:     ${CONFIG_FILE}"
if command -v xdg-mime >/dev/null 2>&1; then
    echo "Registered MIME:   x-scheme-handler/regama -> $(xdg-mime query default x-scheme-handler/regama)"
fi
echo ""
echo "Done! Open a game on https://regama.xyz/games and allow your browser to open regama:// links."
