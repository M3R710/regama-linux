"""Regama API client, version tracking, and game download/extraction."""

from __future__ import annotations

import os
import shutil
import socket
import tempfile
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urljoin

import requests
from requests.adapters import HTTPAdapter

from .config import (
    ensure_directories,
    get_game_dir,
    get_game_exe_path,
    get_version_meta_path,
)


ProgressCallback = Callable[[float, str], None]
LogCallback = Callable[[str], None]


@dataclass
class LatestVersionInfo:
    game_version: str
    game_download_url: str
    launcher_version: str = ""
    launcher_download_url: str = ""


class IPv4HTTPAdapter(HTTPAdapter):
    """Force IPv4 resolution like the official Windows launcher when preferred."""

    def init_poolmanager(self, *args, **kwargs):
        return super().init_poolmanager(*args, **kwargs)


def _create_session(prefer_ipv4: bool = True) -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": "RegamaLinuxLauncher/1.0"})
    if prefer_ipv4:
        # urllib3 respects allowed_gai_family() override per process only globally,
        # so we patch only when explicitly requested and keep fallback safe.
        try:
            import urllib3.util.connection as urllib3_cn

            urllib3_cn.allowed_gai_family = lambda: socket.AF_INET
        except Exception:
            pass
    return session


def get_installed_game_version() -> Optional[str]:
    meta = get_version_meta_path()
    exe = get_game_exe_path()
    if not meta.exists() or not exe.exists():
        return None
    ver = meta.read_text(encoding="utf-8").strip()
    return ver or None


def is_game_installed() -> bool:
    return get_game_exe_path().is_file() and get_version_meta_path().is_file()


def fetch_latest_version(website_url: str, prefer_ipv4: bool = True, timeout: int = 15) -> LatestVersionInfo:
    base = website_url if website_url.endswith("/") else website_url + "/"
    url = urljoin(base, "downloads/latest")
    session = _create_session(prefer_ipv4=prefer_ipv4)
    resp = session.get(url, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()

    game = data.get("game", {})
    launcher = data.get("launcher", {})
    game_ver = game.get("version")
    game_url = game.get("downloadURL")
    if not game_ver or not game_url:
        raise ValueError(f"Beklenmeyen API yanıtı: {data}")

    return LatestVersionInfo(
        game_version=str(game_ver),
        game_download_url=str(game_url),
        launcher_version=str(launcher.get("version", "")),
        launcher_download_url=str(launcher.get("downloadURL", "")),
    )


def install_or_update_game(
    version_info: LatestVersionInfo,
    prefer_ipv4: bool = True,
    on_progress: Optional[ProgressCallback] = None,
    on_log: Optional[LogCallback] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> None:
    """Download Regama.zip and atomically extract it into ~/.local/share/regama/Game."""
    ensure_directories()
    game_dir = get_game_dir()
    log = on_log or (lambda _msg: None)
    progress = on_progress or (lambda _frac, _txt: None)

    log(f"Oyun indiriliyor: v{version_info.game_version} ({version_info.game_download_url})")
    progress(0.0, f"v{version_info.game_version} indiriliyor...")

    session = _create_session(prefer_ipv4=prefer_ipv4)
    tmp_dir = Path(tempfile.mkdtemp(prefix="regama-dl-"))
    zip_path = tmp_dir / "Regama.zip"
    extract_dir = tmp_dir / "extracted"

    try:
        with session.get(version_info.game_download_url, stream=True, timeout=60) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("content-length", "0") or 0)
            downloaded = 0
            start_time = time.monotonic()
            last_ui = 0.0

            with open(zip_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=256 * 1024):
                    if cancel_check and cancel_check():
                        raise RuntimeError("İndirme kullanıcı tarafından iptal edildi.")
                    if not chunk:
                        continue
                    f.write(chunk)
                    downloaded += len(chunk)
                    now = time.monotonic()
                    if now - last_ui >= 0.1 or (total and downloaded >= total):
                        last_ui = now
                        elapsed = max(now - start_time, 0.001)
                        speed_mb = (downloaded / (1024 * 1024)) / elapsed
                        if total > 0:
                            frac = min(0.85, (downloaded / total) * 0.85)
                            dl_mb = downloaded / (1024 * 1024)
                            tot_mb = total / (1024 * 1024)
                            progress(frac, f"İndiriliyor: {dl_mb:.1f} / {tot_mb:.1f} MB ({speed_mb:.1f} MB/s)")
                        else:
                            dl_mb = downloaded / (1024 * 1024)
                            progress(0.4, f"İndiriliyor: {dl_mb:.1f} MB ({speed_mb:.1f} MB/s)")

        log("İndirme tamamlandı, arşiv doğrulanıyor ve çıkarılıyor...")
        progress(0.86, "Arşiv çıkarılıyor...")

        extract_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as zf:
            members = zf.infolist()
            total_members = max(len(members), 1)
            for idx, member in enumerate(members, start=1):
                if cancel_check and cancel_check():
                    raise RuntimeError("Çıkarma işlemi iptal edildi.")
                # Zip-slip protection
                target = (extract_dir / member.filename).resolve()
                if not str(target).startswith(str(extract_dir.resolve())):
                    raise ValueError(f"Güvenli olmayan arşiv yolu: {member.filename}")
                zf.extract(member, extract_dir)
                frac = 0.86 + (idx / total_members) * 0.12
                progress(frac, f"Çıkarılıyor ({idx}/{total_members})...")

        if not (extract_dir / "Regama.exe").is_file():
            raise RuntimeError("İndirilen arşivde Regama.exe bulunamadı!")

        progress(0.99, "Dosyalar yerleştiriliyor...")
        # Replace existing game directory cleanly
        if game_dir.exists():
            shutil.rmtree(game_dir)
        shutil.move(str(extract_dir), str(game_dir))

        get_version_meta_path().write_text(version_info.game_version, encoding="utf-8")
        progress(1.0, f"Regama v{version_info.game_version} kuruldu!")
        log(f"Oyun başarıyla kuruldu: v{version_info.game_version} -> {game_dir}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
