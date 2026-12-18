"""Configuration and XDG directory management for Regama Linux Launcher."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import WEBSITE_URL


def get_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def get_assets_dir() -> Path:
    return get_project_root() / "assets"


def get_data_dir() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "regama"


def get_config_dir() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "regama"


def get_game_dir() -> Path:
    return get_data_dir() / "Game"


def get_prefix_dir() -> Path:
    return get_data_dir() / "prefix"


def get_runners_dir() -> Path:
    return get_data_dir() / "runners"


def get_logs_dir() -> Path:
    return get_data_dir() / "logs"


def get_version_meta_path() -> Path:
    return get_game_dir() / "gameVersion.meta"


def get_game_exe_path() -> Path:
    return get_game_dir() / "Regama.exe"


def get_settings_path() -> Path:
    return get_config_dir() / "settings.json"


@dataclass
class LauncherConfig:
    website_url: str = WEBSITE_URL
    language: str = "auto"  # "auto", "tr", "en", "es", "pl", "ru"
    runner_id: str = "auto"  # "auto", "umu:<proton_path>", "wine:<path>"
    auto_update: bool = True
    close_existing_sessions: bool = True
    close_after_protocol_launch: bool = True
    discord_rpc: bool = True
    prefer_ipv4: bool = True
    window_width: int = 800
    window_height: int = 600

    @classmethod
    def load(cls) -> "LauncherConfig":
        path = get_settings_path()
        if not path.exists():
            cfg = cls()
            cfg.save()
            return cfg
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            valid_fields = {f for f in cls.__dataclass_fields__}
            filtered = {k: v for k, v in raw.items() if k in valid_fields}
            return cls(**filtered)
        except Exception:
            return cls()

    def save(self) -> None:
        path = get_settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(asdict(self), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )


def ensure_directories() -> None:
    for d in (
        get_data_dir(),
        get_config_dir(),
        get_game_dir(),
        get_prefix_dir(),
        get_runners_dir(),
        get_logs_dir(),
    ):
        d.mkdir(parents=True, exist_ok=True)
