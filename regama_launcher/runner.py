"""Wine / Proton / umu-run detection, GE-Proton downloader, and Regama.exe runner."""

from __future__ import annotations

import os
import platform
import shlex
import shutil
import signal
import subprocess
import tarfile
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional

import requests

from .config import (
    LauncherConfig,
    ensure_directories,
    get_data_dir,
    get_game_dir,
    get_game_exe_path,
    get_logs_dir,
    get_prefix_dir,
    get_runners_dir,
)

GE_PROTON_LATEST_API = "https://api.github.com/repos/GloriousEggroll/proton-ge-custom/releases/latest"

ProgressCallback = Callable[[float, str], None]
LogCallback = Callable[[str], None]


@dataclass
class RunnerOption:
    id: str
    label: str
    kind: str  # "umu", "proton", "wine"
    binary: str
    proton_path: Optional[str] = None


@dataclass
class ProtonRelease:
    tag: str
    asset_name: str
    download_url: str
    size_bytes: int


@dataclass
class ProtonInstallResult:
    path: Path
    tag: str
    already_installed: bool


def _find_proton_dirs() -> List[Path]:
    candidates: List[Path] = []
    home = Path.home()
    search_roots = [
        get_runners_dir(),
        home / ".local" / "share" / "Steam" / "compatibilitytools.d",
        home / ".steam" / "root" / "compatibilitytools.d",
        home / ".steam" / "steam" / "compatibilitytools.d",
        home / ".local" / "share" / "Steam" / "steamapps" / "common",
        home / ".steam" / "root" / "steamapps" / "common",
        Path("/usr/share/steam/compatibilitytools.d"),
    ]
    seen_real: set[str] = set()
    for root in search_roots:
        if not root.is_dir():
            continue
        for entry in sorted(root.iterdir(), reverse=True):
            if not entry.is_dir():
                continue
            proton_script = entry / "proton"
            if not proton_script.is_file():
                continue
            real = str(entry.resolve())
            if real in seen_real:
                continue
            seen_real.add(real)
            candidates.append(entry)
    return candidates


def detect_runners() -> List[RunnerOption]:
    """Discover available Linux Windows-compatibility runners, ordered best-first."""
    options: List[RunnerOption] = []
    umu_bin = shutil.which("umu-run")
    proton_dirs = _find_proton_dirs()

    if umu_bin and proton_dirs:
        for pdir in proton_dirs:
            options.append(
                RunnerOption(
                    id=f"umu:{pdir}",
                    label=f"umu-run + {pdir.name} (Önerilen)",
                    kind="umu",
                    binary=umu_bin,
                    proton_path=str(pdir),
                )
            )
    elif proton_dirs:
        for pdir in proton_dirs:
            options.append(
                RunnerOption(
                    id=f"proton:{pdir}",
                    label=f"{pdir.name} (Proton)",
                    kind="proton",
                    binary=str(pdir / "proton"),
                    proton_path=str(pdir),
                )
            )
    elif umu_bin:
        options.append(
            RunnerOption(
                id="umu:default",
                label="umu-run (Varsayılan Proton)",
                kind="umu",
                binary=umu_bin,
                proton_path=None,
            )
        )

    # Also expose direct system Wine installation as fallback
    for wine_name in ("wine", "wine64"):
        wbin = shutil.which(wine_name)
        if wbin:
            ver = ""
            try:
                out = subprocess.check_output(
                    [wbin, "--version"],
                    text=True,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                ).strip()
                ver = f" ({out})" if out else ""
            except Exception:
                pass
            options.append(
                RunnerOption(
                    id=f"wine:{wbin}",
                    label=f"Wine{ver}",
                    kind="wine",
                    binary=wbin,
                )
            )
            break

    return options


def has_ge_proton(runners: Optional[List[RunnerOption]] = None) -> bool:
    """Return True if at least one GE-Proton installation is present."""
    items = runners if runners is not None else detect_runners()
    for r in items:
        if r.proton_path and "ge-proton" in Path(r.proton_path).name.lower():
            return True
    return False


def fetch_latest_ge_proton(timeout: int = 20) -> ProtonRelease:
    """Query GitHub for the latest GE-Proton release matching this CPU architecture."""
    arch = platform.machine().lower()
    if arch in ("amd64", "x86_64"):
        want_arch = "x86_64"
    elif arch in ("arm64", "aarch64"):
        want_arch = "aarch64"
    else:
        want_arch = arch

    resp = requests.get(
        GE_PROTON_LATEST_API,
        headers={
            "User-Agent": "RegamaLinuxLauncher/1.0",
            "Accept": "application/vnd.github+json",
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()
    tag = str(data.get("tag_name") or "").strip()
    assets = data.get("assets") or []

    # First prefer exact architecture match (e.g., GE-Proton11-19-x86_64.tar.gz)
    chosen = None
    for a in assets:
        name = str(a.get("name", ""))
        if name.endswith(f"-{want_arch}.tar.gz"):
            chosen = a
            break

    # Fallback for older releases without arch suffix (avoid picking wrong arch)
    if chosen is None:
        other_arch = "aarch64" if want_arch == "x86_64" else "x86_64"
        for a in assets:
            name = str(a.get("name", ""))
            if name.endswith(".tar.gz") and other_arch not in name:
                chosen = a
                break

    if chosen is None:
        raise RuntimeError(f"GitHub sürümünde {want_arch} için GE-Proton .tar.gz paketi bulunamadı.")

    return ProtonRelease(
        tag=tag or Path(chosen["name"]).name.replace(".tar.gz", ""),
        asset_name=str(chosen["name"]),
        download_url=str(chosen["browser_download_url"]),
        size_bytes=int(chosen.get("size", 0) or 0),
    )


def find_installed_ge_proton_matching(release: ProtonRelease) -> Optional[Path]:
    """Check ALL detected Proton directories (Steam + launcher) for this GE-Proton version."""
    expected_dir_name = release.asset_name[:-7] if release.asset_name.endswith(".tar.gz") else release.tag
    tag_low = release.tag.lower()
    exp_low = expected_dir_name.lower()

    for pdir in _find_proton_dirs():
        name_low = pdir.name.lower()
        if name_low == exp_low or name_low == tag_low or name_low.startswith(tag_low + "-"):
            return pdir
        version_file = pdir / "version"
        if version_file.is_file():
            try:
                ver_txt = version_file.read_text(encoding="utf-8", errors="ignore").lower()
                if tag_low in ver_txt:
                    return pdir
            except OSError:
                pass
    return None


def download_and_install_ge_proton(
    on_progress: Optional[ProgressCallback] = None,
    on_log: Optional[LogCallback] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> ProtonInstallResult:
    """Download and extract the latest GE-Proton into ~/.local/share/regama/runners/ if not already on system."""
    ensure_directories()
    log = on_log or (lambda _m: None)
    progress = on_progress or (lambda _f, _t: None)

    progress(0.02, "En son GE-Proton sürümü kontrol ediliyor...")
    log("GitHub üzerinden en son GE-Proton sürümü sorgulanıyor...")
    release = fetch_latest_ge_proton()

    existing = find_installed_ge_proton_matching(release)
    if existing is not None:
        log(f"Güncel {release.tag} sistemde zaten kurulu: {existing}")
        progress(1.0, f"{release.tag} zaten kurulu.")
        return ProtonInstallResult(path=existing, tag=release.tag, already_installed=True)

    runners_dir = get_runners_dir()

    size_mb = release.size_bytes / (1024 * 1024) if release.size_bytes else 0
    log(f"İndiriliyor: {release.asset_name} ({size_mb:.1f} MB)")
    progress(0.05, f"{release.tag} indiriliyor...")

    tmp_dir = Path(tempfile.mkdtemp(prefix="regama-proton-"))
    archive_path = tmp_dir / release.asset_name
    extract_dir = tmp_dir / "extracted"

    try:
        with requests.get(
            release.download_url,
            headers={"User-Agent": "RegamaLinuxLauncher/1.0"},
            stream=True,
            timeout=60,
        ) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("content-length", "0") or release.size_bytes or 0)
            downloaded = 0
            start_time = time.monotonic()
            last_ui = 0.0

            with open(archive_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=512 * 1024):
                    if cancel_check and cancel_check():
                        raise RuntimeError("GE-Proton indirmesi iptal edildi.")
                    if not chunk:
                        continue
                    f.write(chunk)
                    downloaded += len(chunk)
                    now = time.monotonic()
                    if now - last_ui >= 0.15 or (total and downloaded >= total):
                        last_ui = now
                        elapsed = max(now - start_time, 0.001)
                        speed_mb = (downloaded / (1024 * 1024)) / elapsed
                        dl_mb = downloaded / (1024 * 1024)
                        if total > 0:
                            tot_mb = total / (1024 * 1024)
                            frac = 0.05 + min(0.75, (downloaded / total) * 0.75)
                            progress(frac, f"GE-Proton indiriliyor: {dl_mb:.1f} / {tot_mb:.1f} MB ({speed_mb:.1f} MB/s)")
                        else:
                            progress(0.4, f"GE-Proton indiriliyor: {dl_mb:.1f} MB ({speed_mb:.1f} MB/s)")

        log("GE-Proton arşivi çıkarılıyor (bu işlem birkaç saniye sürebilir)...")
        progress(0.82, "GE-Proton çıkarılıyor...")
        extract_dir.mkdir(parents=True, exist_ok=True)

        with tarfile.open(archive_path, "r:gz") as tf:
            members = tf.getmembers()
            total_m = max(len(members), 1)
            base_resolved = extract_dir.resolve()
            for idx, member in enumerate(members, start=1):
                if cancel_check and cancel_check():
                    raise RuntimeError("GE-Proton çıkarma işlemi iptal edildi.")
                dest = (extract_dir / member.name).resolve()
                if not str(dest).startswith(str(base_resolved)):
                    raise ValueError(f"Güvenli olmayan arşiv yolu: {member.name}")
                tf.extract(member, extract_dir)
                if idx % 200 == 0 or idx == total_m:
                    frac = 0.82 + (idx / total_m) * 0.15
                    progress(frac, f"GE-Proton çıkarılıyor ({int(idx * 100 / total_m)}%)...")

        # Locate extracted root directory containing 'proton' script
        extracted_proton_dir = None
        for entry in extract_dir.iterdir():
            if entry.is_dir() and (entry / "proton").is_file():
                extracted_proton_dir = entry
                break

        if extracted_proton_dir is None:
            raise RuntimeError("Çıkarılan GE-Proton arşivinde 'proton' dosyası bulunamadı.")

        target_dir = runners_dir / extracted_proton_dir.name
        if target_dir.exists():
            shutil.rmtree(target_dir)
        shutil.move(str(extracted_proton_dir), str(target_dir))

        log(f"GE-Proton başarıyla kuruldu: {target_dir}")
        progress(1.0, f"{target_dir.name} kuruldu!")
        return ProtonInstallResult(path=target_dir, tag=release.tag, already_installed=False)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def resolve_runner(config: LauncherConfig, available: Optional[List[RunnerOption]] = None) -> RunnerOption:
    runners = available if available is not None else detect_runners()
    if config.runner_id != "auto":
        for r in runners:
            if r.id == config.runner_id:
                return r

    if runners:
        return runners[0]

    raise RuntimeError(
        "Wine veya GE-Proton bulunamadı! Lütfen 'GE-Proton İndir' butonuna tıklayın."
    )


def kill_running_regama_sessions(on_log: Optional[Callable[[str], None]] = None) -> int:
    """Close any running Regama.exe processes (mirrors official RunningSessions)."""
    log = on_log or (lambda _m: None)
    killed = 0
    try:
        out = subprocess.check_output(["pgrep", "-f", "Regama.exe"], text=True, stderr=subprocess.DEVNULL)
        pids = [int(x) for x in out.split() if x.strip().isdigit()]
    except (subprocess.CalledProcessError, FileNotFoundError):
        pids = []

    my_pid = os.getpid()
    for pid in pids:
        if pid == my_pid:
            continue
        try:
            os.kill(pid, signal.SIGTERM)
            killed += 1
        except (ProcessLookupError, PermissionError):
            pass
    if killed:
        log(f"{killed} adet çalışan Regama oturumu kapatıldı.")
    return killed


def launch_game(
    config: LauncherConfig,
    launch_arg: Optional[str] = None,
    on_log: Optional[Callable[[str], None]] = None,
    on_exit: Optional[Callable[[int], None]] = None,
) -> subprocess.Popen:
    """Launch Game/Regama.exe using the configured Wine/Proton runner."""
    ensure_directories()
    log = on_log or (lambda _m: None)
    exe = get_game_exe_path()
    if not exe.is_file():
        raise FileNotFoundError(f"Regama.exe bulunamadı: {exe}")

    if config.close_existing_sessions:
        kill_running_regama_sessions(on_log=log)

    runner = resolve_runner(config)
    prefix = get_prefix_dir()
    prefix.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["WINEPREFIX"] = str(prefix)
    env["WINEARCH"] = "win64"

    cmd: List[str] = []
    if runner.kind == "umu":
        env["GAMEID"] = "0"
        if runner.proton_path:
            env["PROTONPATH"] = runner.proton_path
        cmd.extend([runner.binary, str(exe)])
    elif runner.kind == "proton":
        env["STEAM_COMPAT_DATA_PATH"] = str(prefix)
        env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = str(get_data_dir())
        cmd.extend([runner.binary, "run", str(exe)])
    else:
        cmd.extend([runner.binary, str(exe)])

    # Regama.exe reads the base64 launch URL from its command line arguments.
    if launch_arg:
        cmd.append(launch_arg)

    log(f"Runner: {runner.label}")
    log(f"Prefix: {prefix}")
    safe_cmd_display = " ".join(
        shlex.quote("<session-token>" if (launch_arg and part == launch_arg) else part)
        for part in cmd
    )
    log(f"Komut: {safe_cmd_display}")

    game_log_path = get_logs_dir() / "game.log"
    log_file = open(game_log_path, "w", encoding="utf-8", errors="replace")

    proc = subprocess.Popen(
        cmd,
        cwd=str(get_game_dir()),
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    log_file.close()

    def _tail_and_wait() -> None:
        pos = 0
        while True:
            try:
                with open(game_log_path, "r", encoding="utf-8", errors="replace") as rf:
                    rf.seek(pos)
                    chunk = rf.read()
                    pos = rf.tell()
                if chunk:
                    for line in chunk.splitlines():
                        clean = line.rstrip("\r\n")
                        if clean:
                            log(f"[Game] {clean}")
            except OSError:
                pass
            code = proc.poll()
            if code is not None:
                try:
                    with open(game_log_path, "r", encoding="utf-8", errors="replace") as rf:
                        rf.seek(pos)
                        for line in rf.read().splitlines():
                            clean = line.rstrip("\r\n")
                            if clean:
                                log(f"[Game] {clean}")
                except OSError:
                    pass
                log(f"Regama.exe sonlandı (çıkış kodu: {code}).")
                if on_exit:
                    on_exit(code)
                break
            time.sleep(0.3)

    t = threading.Thread(target=_tail_and_wait, daemon=True)
    t.start()
    return proc
