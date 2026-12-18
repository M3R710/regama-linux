"""regama:// protocol token parser/encoder and Linux XDG desktop/MIME registration."""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from . import APP_NAME, WEBSITE_URL
from .config import get_assets_dir, get_project_root

DESKTOP_FILENAME = "regama-launcher.desktop"
MIME_SCHEME = "x-scheme-handler/regama"
PROTOCOL_PREFIX = "regama://launch/"


def is_regama_launch_uri(arg: str) -> bool:
    return bool(arg) and arg.strip().lower().startswith(PROTOCOL_PREFIX)


def build_game_launch_arg(uri: str, website_url: str = WEBSITE_URL) -> str:
    """
    Mirrors the exact official Windows RegamaLauncher.exe protocol logic:
      1. Strip 'regama://launch/' prefix (and any trailing '/' browsers may add)
      2. Base64-decode to UTF-8 token
      3. Concatenate WEBSITE_URL + 'session/start?token=' + decoded_token
      4. Base64-encode UTF-8 bytes -> pass as argv[1] to Regama.exe
    """
    cleaned = uri.strip()
    if not cleaned.lower().startswith(PROTOCOL_PREFIX):
        raise ValueError(f"Geçersiz regama:// URI: {uri}")

    raw_b64 = cleaned[len(PROTOCOL_PREFIX):].strip().rstrip("/")
    # Restore missing base64 padding if a browser trimmed '='
    pad = (-len(raw_b64)) % 4
    if pad:
        raw_b64 += "=" * pad

    decoded_token = base64.b64decode(raw_b64).decode("utf-8")
    base = website_url if website_url.endswith("/") else website_url + "/"
    session_url = f"{base}session/start?token={decoded_token}"
    encoded_arg = base64.b64encode(session_url.encode("utf-8")).decode("ascii")
    return encoded_arg


def get_desktop_file_path() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "applications" / DESKTOP_FILENAME


def get_installed_icon_path() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "icons" / "hicolor" / "48x48" / "apps" / "regama-launcher.png"


def get_launcher_executable_path() -> Path:
    return get_project_root() / "regama-launcher"


def install_desktop_integration() -> tuple[Path, str]:
    """Install .desktop file, icon, and register x-scheme-handler/regama."""
    desktop_path = get_desktop_file_path()
    desktop_path.parent.mkdir(parents=True, exist_ok=True)

    launcher_bin = get_launcher_executable_path()
    icon_src = get_assets_dir() / "icon.png"
    icon_dest = get_installed_icon_path()
    icon_value = str(icon_src)
    if icon_src.is_file():
        icon_dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(icon_src, icon_dest)
        icon_value = str(icon_dest)

    desktop_content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        "Comment=Regama (KoGaMa Revive) Linux Launcher\n"
        f"Exec=\"{launcher_bin}\" %u\n"
        f"Icon={icon_value}\n"
        "Terminal=false\n"
        "Categories=Game;\n"
        f"MimeType={MIME_SCHEME};\n"
        "StartupWMClass=regama-launcher\n"
    )
    desktop_path.write_text(desktop_content, encoding="utf-8")
    desktop_path.chmod(0o755)

    notes = []
    if shutil.which("xdg-mime"):
        res = subprocess.run(
            ["xdg-mime", "default", DESKTOP_FILENAME, MIME_SCHEME],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0:
            notes.append("xdg-mime kaydı tamamlandı")
        else:
            notes.append(f"xdg-mime uyarısı: {res.stderr.strip()}")

    if shutil.which("update-desktop-database"):
        subprocess.run(
            ["update-desktop-database", str(desktop_path.parent)],
            capture_output=True,
            text=True,
        )
        notes.append("desktop veritabanı güncellendi")

    return desktop_path, ", ".join(notes) if notes else "kısayol oluşturuldu"


def uninstall_desktop_integration() -> None:
    desktop_path = get_desktop_file_path()
    if desktop_path.exists():
        desktop_path.unlink()
    icon_dest = get_installed_icon_path()
    if icon_dest.exists():
        icon_dest.unlink()
    if shutil.which("update-desktop-database"):
        subprocess.run(
            ["update-desktop-database", str(desktop_path.parent)],
            capture_output=True,
            text=True,
        )


def check_protocol_registration() -> tuple[bool, str]:
    """Return (is_registered, details)."""
    desktop_path = get_desktop_file_path()
    if not desktop_path.is_file():
        return False, "Desktop dosyası kurulu değil"

    if shutil.which("xdg-mime"):
        res = subprocess.run(
            ["xdg-mime", "query", "default", MIME_SCHEME],
            capture_output=True,
            text=True,
        )
        handler = res.stdout.strip()
        if handler == DESKTOP_FILENAME:
            # Also check Exec points to our existing launcher
            text = desktop_path.read_text(encoding="utf-8", errors="ignore")
            if str(get_launcher_executable_path()) in text:
                return True, f"Kayıtlı ({DESKTOP_FILENAME})"
            return False, "Desktop dosyası farklı bir konumu gösteriyor (Onarılabilir)"
        return False, f"Farklı/boş handler: '{handler or 'yok'}'"

    return True, "Desktop dosyası mevcut (xdg-mime bulunamadı)"
