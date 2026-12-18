"""Zero-dependency Linux Discord Rich Presence (Unix IPC) client for Regama."""

from __future__ import annotations

import json
import os
import socket
import struct
import threading
import time
import uuid
from pathlib import Path
from typing import Callable, Optional

# Official Regama Discord Application ID & icon extracted from Regama game metadata
REGAMA_DISCORD_CLIENT_ID = "1517879792962244758"
REGAMA_DISCORD_LARGE_IMAGE = (
    "https://cdn.discordapp.com/app-icons/1517879792962244758/0216f0972aed2bfdc691a779a4bf157a.png"
)

OP_HANDSHAKE = 0
OP_FRAME = 1
OP_CLOSE = 2
OP_PING = 3
OP_PONG = 4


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


class DiscordRPC:
    """Thread-safe Discord IPC Rich Presence manager with background auto-reconnect."""

    def __init__(
        self,
        client_id: str = REGAMA_DISCORD_CLIENT_ID,
        on_log: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.client_id = client_id
        self._log = on_log or (lambda _m: None)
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
        large_text: str = "Regama",
        website_url: str = "https://regama.xyz/",
    ) -> None:
        activity: dict = {
            "details": details[:128],
            "state": state[:128],
            "assets": {
                "large_image": REGAMA_DISCORD_LARGE_IMAGE,
                "large_text": large_text[:128],
            },
            "buttons": [
                {"label": "regama.xyz", "url": website_url},
            ],
        }
        if start_timestamp is not None:
            activity["timestamps"] = {"start": int(start_timestamp)}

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
            self._recv_frame_locked()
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

            self._stop_event.wait(0.8)
