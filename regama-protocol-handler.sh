#!/usr/bin/env bash
set -euo pipefail

CONFIG_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/regama-linux"
CONFIG_FILE="${CONFIG_DIR}/config.env"
STATE_DIR="${XDG_STATE_HOME:-${HOME}/.local/state}/regama-linux"
LOG_FILE="${STATE_DIR}/launcher.log"

mkdir -p "${STATE_DIR}"

if [ -f "${CONFIG_FILE}" ]; then
    # shellcheck disable=SC1090
    source "${CONFIG_FILE}"
fi

notify_error() {
    local msg="$1"
    echo "ERROR: ${msg}" >> "${LOG_FILE}"
    if command -v notify-send >/dev/null 2>&1; then
        notify-send -u critical "ReGaMa Launcher" "${msg}" || true
    fi
}

find_launcher_in_prefix() {
    local prefix="$1"
    local candidate
    for candidate in \
        "${prefix}/drive_c/users/${USER}/AppData/Local/Regama/Launcher/RegamaLauncher.exe" \
        "${prefix}/drive_c/users/steamuser/AppData/Local/Regama/Launcher/RegamaLauncher.exe" \
        "${prefix}"/drive_c/users/*/AppData/Local/Regama/Launcher/RegamaLauncher.exe
    do
        if [ -f "${candidate}" ]; then
            printf '%s\n' "${candidate}"
            return 0
        fi
    done
    return 1
}

detect_prefix() {
    if [ -n "${REGAMA_PREFIX:-}" ] && [ -d "${REGAMA_PREFIX}" ]; then
        printf '%s\n' "${REGAMA_PREFIX}"
        return 0
    fi

    # Check Lutris game YAML files for an entry referencing RegamaLauncher.exe
    local yml dir
    for dir in "${HOME}/.local/share/lutris/games" "${HOME}/.config/lutris/games"; do
        [ -d "${dir}" ] || continue
        for yml in "${dir}"/*.yml "${dir}"/*.yaml; do
            [ -f "${yml}" ] || continue
            if grep -qi "RegamaLauncher\.exe" "${yml}" 2>/dev/null; then
                local parsed_prefix
                parsed_prefix="$(awk '/^[[:space:]]*prefix:[[:space:]]*/ { sub(/^[[:space:]]*prefix:[[:space:]]*/, ""); gsub(/^["'\'']|["'\'']$/, ""); print; exit }' "${yml}")"
                if [ -n "${parsed_prefix}" ] && [ -d "${parsed_prefix}" ] && find_launcher_in_prefix "${parsed_prefix}" >/dev/null 2>&1; then
                    printf '%s\n' "${parsed_prefix}"
                    return 0
                fi
            fi
        done
    done

    # Check common Wine/Lutris prefix locations
    local candidate
    for candidate in \
        "${HOME}/Games/regama" \
        "${HOME}/Games/kogama" \
        "${HOME}/.wine" \
        "${HOME}"/Games/*
    do
        [ -d "${candidate}" ] || continue
        if find_launcher_in_prefix "${candidate}" >/dev/null 2>&1; then
            printf '%s\n' "${candidate}"
            return 0
        fi
    done

    return 1
}

detect_umu() {
    if [ -n "${REGAMA_UMU_RUN:-}" ] && [ -x "${REGAMA_UMU_RUN}" ]; then
        printf '%s\n' "${REGAMA_UMU_RUN}"
        return 0
    fi
    if [ -x "${HOME}/.local/share/lutris/runtime/umu/umu-run" ]; then
        printf '%s\n' "${HOME}/.local/share/lutris/runtime/umu/umu-run"
        return 0
    fi
    if command -v umu-run >/dev/null 2>&1; then
        command -v umu-run
        return 0
    fi
    return 1
}

detect_proton() {
    if [ -n "${REGAMA_PROTONPATH:-}" ]; then
        printf '%s\n' "${REGAMA_PROTONPATH}"
        return 0
    fi

    local compat_dir found=""
    for compat_dir in \
        "${HOME}/.local/share/Steam/compatibilitytools.d" \
        "${HOME}/.steam/root/compatibilitytools.d" \
        "${HOME}/.steam/steam/compatibilitytools.d"
    do
        [ -d "${compat_dir}" ] || continue
        found="$(find "${compat_dir}" -maxdepth 1 -mindepth 1 -type d -name 'GE-Proton*' | sort -V | tail -n 1 || true)"
        if [ -n "${found}" ]; then
            printf '%s\n' "${found}"
            return 0
        fi
    done

    printf '%s\n' "GE-Proton"
}

detect_wine() {
    if [ -n "${REGAMA_WINE:-}" ] && [ -x "${REGAMA_WINE}" ]; then
        printf '%s\n' "${REGAMA_WINE}"
        return 0
    fi
    if command -v wine >/dev/null 2>&1; then
        command -v wine
        return 0
    fi
    return 1
}

{
    echo "=== [$(date '+%Y-%m-%d %H:%M:%S')] ReGaMa launch requested ==="
    if [ "$#" -gt 0 ]; then
        URI="$1"
        SCHEME_PREFIX="${URI%%://*}://"
        echo "URI scheme: ${SCHEME_PREFIX} (length ${#URI})"
    else
        echo "No URI argument provided"
    fi
} > "${LOG_FILE}"

PREFIX="$(detect_prefix || true)"
if [ -z "${PREFIX}" ]; then
    notify_error "Could not find ReGaMa Wine prefix. Set REGAMA_PREFIX in ${CONFIG_FILE}."
    exit 1
fi

LAUNCHER_EXE="$(find_launcher_in_prefix "${PREFIX}" || true)"
if [ -z "${LAUNCHER_EXE}" ]; then
    notify_error "Could not find RegamaLauncher.exe inside ${PREFIX}."
    exit 1
fi
LAUNCHER_DIR="$(dirname "${LAUNCHER_EXE}")"

export WINEPREFIX="${PREFIX}"
export WINEARCH="${REGAMA_WINEARCH:-win64}"
export DXVK_LOG_LEVEL="error"
export WINEESYNC="1"
export WINEFSYNC="1"
export WINE_LARGE_ADDRESS_AWARE="1"
export WINEDEBUG="${REGAMA_WINEDEBUG:--all}"
export WINEDLLOVERRIDES="winemenubuilder="
export __GL_SHADER_DISK_CACHE="1"
export __GL_SHADER_DISK_CACHE_PATH="${PREFIX}"
unset LC_ALL

cd "${LAUNCHER_DIR}"

if [ -z "${REGAMA_WINE:-}" ] && UMU_RUN="$(detect_umu)"; then
    PROTON_DIR="$(detect_proton)"
    export GAMEID="${REGAMA_GAMEID:-umu-default}"
    export PROTONPATH="${PROTON_DIR}"
    export PROTON_DXVK_D3D8="1"
    export UMU_LOG="1"

    {
        echo "Runner: umu-run (${UMU_RUN})"
        echo "WINEPREFIX=${WINEPREFIX}"
        echo "PROTONPATH=${PROTONPATH}"
        echo "LAUNCHER_EXE=${LAUNCHER_EXE}"
    } >> "${LOG_FILE}"

    if [ "$#" -gt 0 ]; then
        exec "${UMU_RUN}" "${LAUNCHER_EXE}" "$1" >> "${LOG_FILE}" 2>&1
    else
        exec "${UMU_RUN}" "${LAUNCHER_EXE}" >> "${LOG_FILE}" 2>&1
    fi
elif WINE_BIN="$(detect_wine)"; then
    {
        echo "Runner: wine (${WINE_BIN})"
        echo "WINEPREFIX=${WINEPREFIX}"
        echo "LAUNCHER_EXE=${LAUNCHER_EXE}"
    } >> "${LOG_FILE}"

    if [ "$#" -gt 0 ]; then
        exec "${WINE_BIN}" "${LAUNCHER_EXE}" "$1" >> "${LOG_FILE}" 2>&1
    else
        exec "${WINE_BIN}" "${LAUNCHER_EXE}" >> "${LOG_FILE}" 2>&1
    fi
else
    notify_error "Neither umu-run nor wine was found. Configure REGAMA_UMU_RUN or REGAMA_WINE in ${CONFIG_FILE}."
    exit 1
fi
