"""Zero-dependency Linux Discord Rich Presence (Unix IPC), chat invites (ACTIVITY_JOIN), and live Regama session watcher."""

from __future__ import annotations

import html
import json
import os
import re
import select
import socket
import struct
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import requests

from .config import get_prefix_dir

# Official Regama Discord Application ID & icon extracted from Regama game metadata
REGAMA_DISCORD_CLIENT_ID = "1517879792962244758"
REGAMA_DISCORD_LARGE_IMAGE = (
    "https://cdn.discordapp.com/app-icons/1517879792962244758/0216f0972aed2bfdc691a779a4bf157a.png"
)
REGAMA_PLANET_IMAGE_TMPL = "https://cdn.regama.xyz/generated/planets/images/{planet_id}.jpg"
JOIN_SECRET_PREFIX = "regama:planet:"

OP_HANDSHAKE = 0
OP_FRAME = 1
OP_CLOSE = 2
OP_PING = 3
OP_PONG = 4


@dataclass
class RegamaSessionInfo:
    planet_id: Optional[int] = None
    planet_name: Optional[str] = None
    game_mode: Optional[int] = None  # 0=Build, 1=Play, 2=Avatar, 3=Model
    image_url: Optional[str] = None
    player_count: int = 1


def parse_join_secret_planet_id(secret: str) -> Optional[int]:
    """Parse 'regama:planet:<id>' from Discord ACTIVITY_JOIN secret."""
    if not secret:
        return None
    s = secret.strip()
    if s.startswith(JOIN_SECRET_PREFIX):
        rest = s[len(JOIN_SECRET_PREFIX):].strip()
        if rest.isdigit():
            return int(rest)
    return None


def find_discord_ipc_sockets() -> list[str]:
    """Return candidate Linux Unix domain sockets for native, Flatpak, Snap Discord & Vesktop."""
    candidates: list[str] = []
    runtime_dirs: list[Path] = []

    for env_var in ("XDG_RUNTIME_DIR", "TMPDIR", "TMP", "TEMP"):
        val = os.environ.get(env_var)
        if val:
            runtime_dirs.append(Path(val))
    uid_dir = Path(f"/run/user/{os.getuid()}")
    if uid_dir not in runtime_dirs:
        runtime_dirs.append(uid_dir)
    runtime_dirs.append(Path("/tmp"))

    subpaths = [
        "",
        "app/com.discordapp.Discord",
        "app/com.discordapp.DiscordCanary",
        "app/com.discordapp.DiscordPTB",
        "app/dev.vencord.Vesktop",
        "app/io.github.equicord.equibop",
        "snap.discord",
        "snap.discord-canary",
        "snap.discord-ptb",
    ]

    seen: set[str] = set()

    def _check_dir(folder: Path) -> None:
        if not folder.is_dir():
            return
        for idx in range(10):
            sock_path = str(folder / f"discord-ipc-{idx}")
            if sock_path not in seen and os.path.exists(sock_path):
                seen.add(sock_path)
                candidates.append(sock_path)

    for base in runtime_dirs:
        if not base.is_dir():
            continue
        for sub in subpaths:
            _check_dir(base / sub if sub else base)

        # Also scan Flatpak per-app xdg-run sandboxes (e.g. .flatpak/dev.vencord.Vesktop/xdg-run/)
        flatpak_root = base / ".flatpak"
        if flatpak_root.is_dir():
            try:
                for app_dir in sorted(flatpak_root.iterdir()):
                    _check_dir(app_dir / "xdg-run")
            except OSError:
                pass

    return candidates


def find_regama_player_log() -> Optional[Path]:
    """Find the most recently modified Regama Unity Player.log inside the Wine/Proton prefix."""
    users_dir = get_prefix_dir() / "drive_c" / "users"
    if not users_dir.is_dir():
        return None
    matches: list[Path] = []
    try:
        for user_dir in users_dir.iterdir():
            cand = user_dir / "AppData" / "LocalLow" / "Regama" / "Regama" / "Player.log"
            if cand.is_file():
                matches.append(cand)
    except OSError:
        return None
    if not matches:
        return None
    return max(matches, key=lambda p: p.stat().st_mtime)


def _check_planet_image(planet_id: int) -> Optional[str]:
    url = REGAMA_PLANET_IMAGE_TMPL.format(planet_id=planet_id)
    try:
        r = requests.head(url, timeout=5, headers={"User-Agent": "RegamaLinuxLauncher/1.0"})
        if r.status_code == 200:
            return url
    except Exception:
        pass
    return None


def _fetch_planet_title_fallback(planet_id: int, website_url: str = "https://regama.xyz/") -> Optional[str]:
    base = website_url if website_url.endswith("/") else website_url + "/"
    url = f"{base}games/play/{planet_id}"
    try:
        r = requests.get(url, timeout=6, headers={"User-Agent": "RegamaLinuxLauncher/1.0"})
        if r.status_code != 200:
            return None
        m = re.search(r'<meta\s+property="og:title"\s+content="([^"]+)"', r.text, re.IGNORECASE)
        if not m:
            m = re.search(r"<title>([^<]+)</title>", r.text, re.IGNORECASE)
        if m:
            raw = html.unescape(m.group(1)).strip()
            title = re.split(r"\s+-\s+ReGaMa", raw, maxsplit=1, flags=re.IGNORECASE)[0].strip()
            return title or None
    except Exception:
        pass
    return None


class RegamaSessionWatcher:
    """Watches Regama's Unity Player.log while the game runs to extract live map name, cover art, mode, and players."""

    _RE_WEBPARAMS = re.compile(r"WEBPARAMS:\s*(\{.*\})")
    _RE_PLANET_NAME = re.compile(r"\[DiscordRPC\]\s*planet name\s*=\s*(.+)")
    _RE_ADD_PLAYER = re.compile(r"^Adding player\s+(.+?)\s+(\d+)$")
    _RE_REMOVE_PLAYER = re.compile(r"^(?:Removing player|RemovePlayer)\s+(.+)$")

    def __init__(
        self,
        on_update: Callable[[RegamaSessionInfo], None],
        website_url: str = "https://regama.xyz/",
        on_log: Optional[Callable[[str], None]] = None,
    ) -> None:
        self._on_update = on_update
        self._website_url = website_url
        self._log = on_log or (lambda _m: None)
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._launch_ts = 0.0

    def start(self, launch_ts: Optional[float] = None) -> None:
        self.stop()
        self._launch_ts = launch_ts if launch_ts is not None else time.time()
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="regama-session-watch", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None

    def _run(self) -> None:
        info = RegamaSessionInfo()
        players: set[str] = set()
        pos = 0
        active_log: Optional[Path] = None
        fetched_image_for: Optional[int] = None
        fetched_title_for: Optional[int] = None
        webparams_seen_at: Optional[float] = None

        while not self._stop_event.is_set():
            log_path = find_regama_player_log()
            if log_path is not None:
                try:
                    st = log_path.stat()
                    if st.st_mtime >= self._launch_ts - 2.0:
                        if active_log != log_path or st.st_size < pos:
                            active_log = log_path
                            pos = 0
                            players.clear()
                        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                            f.seek(pos)
                            chunk = f.read()
                            pos = f.tell()
                        if chunk:
                            changed = False
                            for line in chunk.splitlines():
                                line = line.strip()
                                m_wp = self._RE_WEBPARAMS.search(line)
                                if m_wp:
                                    try:
                                        wp = json.loads(m_wp.group(1))
                                        pid = wp.get("planetID")
                                        gmode = wp.get("gameMode")
                                        if isinstance(pid, int) and pid > 0 and pid != info.planet_id:
                                            info.planet_id = pid
                                            info.planet_name = None
                                            info.image_url = None
                                            players.clear()
                                            info.player_count = 1
                                            webparams_seen_at = time.monotonic()
                                            changed = True
                                        if isinstance(gmode, int) and gmode != info.game_mode:
                                            info.game_mode = gmode
                                            changed = True
                                    except Exception:
                                        pass
                                m_pn = self._RE_PLANET_NAME.search(line)
                                if m_pn:
                                    pname = m_pn.group(1).strip()
                                    if pname and pname != info.planet_name:
                                        info.planet_name = pname
                                        changed = True
                                m_add = self._RE_ADD_PLAYER.match(line)
                                if m_add:
                                    players.add(m_add.group(1).strip())
                                    new_cnt = max(1, min(16, len(players)))
                                    if new_cnt != info.player_count:
                                        info.player_count = new_cnt
                                        changed = True
                                m_rem = self._RE_REMOVE_PLAYER.match(line)
                                if m_rem:
                                    rem_name = m_rem.group(1).strip().split()[0]
                                    if rem_name in players:
                                        players.discard(rem_name)
                                        new_cnt = max(1, min(16, len(players)))
                                        if new_cnt != info.player_count:
                                            info.player_count = new_cnt
                                            changed = True

                            if info.planet_id and fetched_image_for != info.planet_id:
                                fetched_image_for = info.planet_id
                                img = _check_planet_image(info.planet_id)
                                if img:
                                    info.image_url = img
                                    changed = True

                            if changed:
                                self._on_update(
                                    RegamaSessionInfo(
                                        planet_id=info.planet_id,
                                        planet_name=info.planet_name,
                                        game_mode=info.game_mode,
                                        image_url=info.image_url,
                                        player_count=info.player_count,
                                    )
                                )
                except OSError:
                    pass

            if (
                info.planet_id
                and not info.planet_name
                and fetched_title_for != info.planet_id
                and webparams_seen_at is not None
                and (time.monotonic() - webparams_seen_at) >= 2.0
            ):
                fetched_title_for = info.planet_id
                title = _fetch_planet_title_fallback(info.planet_id, self._website_url)
                if title:
                    info.planet_name = title
                    self._on_update(
                        RegamaSessionInfo(
                            planet_id=info.planet_id,
                            planet_name=info.planet_name,
                            game_mode=info.game_mode,
                            image_url=info.image_url,
                            player_count=info.player_count,
                        )
                    )

            self._stop_event.wait(0.6)


class DiscordRPC:
    """Thread-safe Discord IPC Rich Presence manager supporting chat invites (party + secrets.join + ACTIVITY_JOIN)."""

    def __init__(
        self,
        client_id: str = REGAMA_DISCORD_CLIENT_ID,
        on_log: Optional[Callable[[str], None]] = None,
        on_join: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.client_id = client_id
        self._log = on_log or (lambda _m: None)
        self._on_join = on_join
        self._sock: Optional[socket.socket] = None
        self._socket_path: Optional[str] = None
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._enabled = False
        self._connected = False
        self._activity: Optional[dict] = None
        self._dirty = False
        self._worker: Optional[threading.Thread] = None

    @property
    def is_connected(self) -> bool:
        return self._connected

    @property
    def socket_path(self) -> Optional[str]:
        return self._socket_path

    def start(self) -> None:
        with self._lock:
            self._enabled = True
            self._stop_event.clear()
            if self._worker is None or not self._worker.is_alive():
                self._worker = threading.Thread(target=self._loop, name="discord-rpc", daemon=True)
                self._worker.start()

    def stop(self) -> None:
        with self._lock:
            self._enabled = False
            self._activity = None
            self._stop_event.set()
            self._clear_and_close_locked()

    def set_activity(
        self,
        details: str,
        state: str,
        start_timestamp: Optional[int] = None,
        large_image: Optional[str] = None,
        large_text: str = "Regama",
        small_image: Optional[str] = None,
        small_text: Optional[str] = None,
        buttons: Optional[list[dict[str, str]]] = None,
        party_id: Optional[str] = None,
        party_size: Optional[tuple[int, int]] = None,
        join_secret: Optional[str] = None,
        website_url: str = "https://regama.xyz/",
    ) -> None:
        assets: dict[str, str] = {
            "large_image": large_image or REGAMA_DISCORD_LARGE_IMAGE,
            "large_text": large_text[:128],
        }
        if small_image:
            assets["small_image"] = small_image
            if small_text:
                assets["small_text"] = small_text[:128]

        activity: dict = {
            "details": details[:128],
            "state": state[:128],
            "assets": assets,
        }
        if start_timestamp is not None:
            activity["timestamps"] = {"start": int(start_timestamp)}

        # Discord RPC does not allow 'buttons' and 'secrets' in the same activity.
        # When join_secret is provided, set party + secrets.join to enable Discord's
        # native "+ Invite to Play" chat invite card & Join button.
        if join_secret:
            p_cur, p_max = party_size if party_size else (1, 16)
            activity["party"] = {
                "id": (party_id or "regama-party")[:128],
                "size": [max(1, int(p_cur)), max(max(1, int(p_cur)), int(p_max))],
            }
            activity["secrets"] = {"join": join_secret[:128]}
        else:
            final_buttons = buttons if buttons is not None else [{"label": "regama.xyz", "url": website_url}]
            clean_buttons = [
                {"label": b["label"][:32], "url": b["url"]}
                for b in final_buttons[:2]
                if b.get("label") and b.get("url")
            ]
            if clean_buttons:
                activity["buttons"] = clean_buttons

        with self._lock:
            self._activity = activity
            self._dirty = True

    def clear_activity(self) -> None:
        with self._lock:
            self._activity = None
            self._dirty = True

    # -------------------------------------------------------- Low-level IPC --

    @staticmethod
    def encode_frame(opcode: int, payload: dict) -> bytes:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        return struct.pack("<II", opcode, len(body)) + body

    def _send_locked(self, opcode: int, payload: dict) -> None:
        if self._sock is None:
            raise OSError("Discord IPC socket is not connected")
        self._sock.sendall(self.encode_frame(opcode, payload))

    def _recv_exact_locked(self, n: int) -> bytes:
        assert self._sock is not None
        buf = bytearray()
        while len(buf) < n:
            chunk = self._sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("Discord IPC closed connection")
            buf.extend(chunk)
        return bytes(buf)

    def _recv_frame_locked(self) -> tuple[int, dict]:
        header = self._recv_exact_locked(8)
        opcode, length = struct.unpack("<II", header)
        if length > 1024 * 1024:
            raise ValueError(f"Discord IPC frame too large: {length}")
        raw = self._recv_exact_locked(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8", errors="replace"))
        except Exception:
            data = {}
        return opcode, data

    def _handle_incoming_frame_locked(self, opcode: int, data: dict) -> None:
        if opcode == OP_PING:
            try:
                self._send_locked(OP_PONG, data)
            except Exception:
                pass
            return
        if opcode == OP_CLOSE:
            raise ConnectionError("Discord IPC requested close")
        if opcode == OP_FRAME:
            evt = data.get("evt")
            if evt == "ACTIVITY_JOIN":
                secret = str((data.get("data") or {}).get("secret") or "")
                if secret and self._on_join:
                    cb = self._on_join
                    threading.Thread(target=cb, args=(secret,), daemon=True).start()

    def _connect_locked(self) -> bool:
        for sock_path in find_discord_ipc_sockets():
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(3.0)
            try:
                s.connect(sock_path)
                self._sock = s
                self._send_locked(OP_HANDSHAKE, {"v": 1, "client_id": self.client_id})
                opcode, _data = self._recv_frame_locked()
                if opcode == OP_FRAME:
                    # Subscribe to ACTIVITY_JOIN so clicking Join on Discord chat invites opens the map
                    try:
                        self._send_locked(
                            OP_FRAME,
                            {
                                "cmd": "SUBSCRIBE",
                                "evt": "ACTIVITY_JOIN",
                                "args": {},
                                "nonce": str(uuid.uuid4()),
                            },
                        )
                        op_sub, data_sub = self._recv_frame_locked()
                        self._handle_incoming_frame_locked(op_sub, data_sub)
                    except Exception:
                        pass

                    self._socket_path = sock_path
                    self._connected = True
                    self._dirty = True
                    self._log(f"Discord RPC connected ({sock_path}).")
                    return True
            except Exception:
                try:
                    s.close()
                except Exception:
                    pass
                self._sock = None
        return False

    def _push_activity_locked(self) -> None:
        payload = {
            "cmd": "SET_ACTIVITY",
            "args": {
                "pid": os.getpid(),
                "activity": self._activity,
            },
            "nonce": str(uuid.uuid4()),
        }
        self._send_locked(OP_FRAME, payload)
        try:
            op, data = self._recv_frame_locked()
            self._handle_incoming_frame_locked(op, data)
        except socket.timeout:
            pass
        self._dirty = False

    def _clear_and_close_locked(self) -> None:
        if self._sock is not None:
            try:
                if self._connected:
                    self._send_locked(
                        OP_FRAME,
                        {
                            "cmd": "SET_ACTIVITY",
                            "args": {"pid": os.getpid(), "activity": None},
                            "nonce": str(uuid.uuid4()),
                        },
                    )
            except Exception:
                pass
            try:
                self._sock.close()
            except Exception:
                pass
        self._sock = None
        self._socket_path = None
        self._connected = False

    def _loop(self) -> None:
        reconnect_backoff = 0.0
        while not self._stop_event.is_set():
            sock_to_poll: Optional[socket.socket] = None
            with self._lock:
                if not self._enabled:
                    self._clear_and_close_locked()
                    return

                if not self._connected:
                    if time.monotonic() >= reconnect_backoff:
                        ok = self._connect_locked()
                        if not ok:
                            reconnect_backoff = time.monotonic() + 8.0
                if self._connected and self._dirty:
                    try:
                        self._push_activity_locked()
                    except Exception:
                        self._clear_and_close_locked()
                        reconnect_backoff = time.monotonic() + 5.0
                if self._connected and self._sock is not None:
                    sock_to_poll = self._sock

            if sock_to_poll is not None:
                try:
                    readable, _, _ = select.select([sock_to_poll], [], [], 0.35)
                except Exception:
                    readable = []
                if readable:
                    with self._lock:
                        if self._connected and self._sock is sock_to_poll:
                            try:
                                op, data = self._recv_frame_locked()
                                self._handle_incoming_frame_locked(op, data)
                            except socket.timeout:
                                pass
                            except Exception:
                                self._clear_and_close_locked()
                                reconnect_backoff = time.monotonic() + 5.0
            else:
                self._stop_event.wait(0.5)
