#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
LAUNCHER_BIN="${SCRIPT_DIR}/regama-launcher"

chmod +x "${LAUNCHER_BIN}" "${SCRIPT_DIR}/install.sh" "${SCRIPT_DIR}/uninstall.sh"

mkdir -p "${HOME}/.local/bin"
ln -sf "${LAUNCHER_BIN}" "${HOME}/.local/bin/regama-launcher"

echo "[1/2] ~/.local/bin/regama-launcher bağlantısı oluşturuldu."
echo "[2/2] Masaüstü kısayolu ve regama:// protokolü kaydediliyor..."
/usr/bin/python3 "${LAUNCHER_BIN}" --install-desktop

echo ""
echo "Kurulum tamamlandı!"
echo "  - Uygulama menüsünden 'Regama Launcher' uygulamasını açabilir"
echo "  - veya terminalden 'regama-launcher' yazarak başlatabilirsiniz."
echo "  - Tarayıcıda https://regama.xyz/ üzerinden 'Play' dediğinizde regama:// otomatik olarak bu launcher'ı açacaktır."
