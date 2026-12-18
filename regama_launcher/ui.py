"""GTK 3 user interface modeled authentically after the official Regama Launcher."""

from __future__ import annotations

import datetime
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Optional

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango

from . import APP_NAME, __version__
from .api import (
    LatestVersionInfo,
    fetch_latest_version,
    get_installed_game_version,
    install_or_update_game,
    is_game_installed,
)
from .config import (
    LauncherConfig,
    ensure_directories,
    get_assets_dir,
    get_game_dir,
    get_logs_dir,
    get_prefix_dir,
)
from .discord_rpc import (
    JOIN_SECRET_PREFIX,
    REGAMA_DISCORD_LARGE_IMAGE,
    DiscordRPC,
    RegamaSessionInfo,
    RegamaSessionWatcher,
    parse_join_secret_planet_id,
)
from .i18n import SUPPORTED_LANGUAGES, set_language, tr
from .protocol import (
    build_game_launch_arg,
    check_protocol_registration,
    install_desktop_integration,
    is_regama_launch_uri,
)
from .runner import (
    RunnerOption,
    detect_runners,
    download_and_install_ge_proton,
    fetch_latest_ge_proton,
    find_installed_ge_proton_matching,
    has_ge_proton,
    launch_game,
    resolve_runner,
)

# Authentic RegamaLauncher.exe palette:
#   MainForm BackColor : rgb(48, 97, 148)   -> #306194
#   panel1 BackColor   : rgb(241, 240, 241) -> #f1f0f1
#   panel1 BorderColor : rgb(153, 153, 153) -> #999999 (2px, radius 15px)
#   panel2 BackColor   : #ffffff
CSS = b"""
window.regama-window {
    background-color: #306194;
    color: #222222;
}

.regama-panel {
    background-color: #f1f0f1;
    border: 2px solid #999999;
    border-radius: 14px;
    color: #222222;
}

.regama-inset {
    background-color: #ffffff;
    border: 1px solid #c4c6cc;
    border-radius: 6px;
    color: #222222;
    padding: 12px 14px;
}

.regama-tab-bar {
    background-color: transparent;
}

.regama-tab-bar button {
    background-image: none;
    background-color: #e2e2e4;
    color: #333333;
    border: 1px solid #b5b5b8;
    border-radius: 5px;
    padding: 5px 14px;
    font-weight: 600;
    font-size: 12px;
    box-shadow: none;
}

.regama-tab-bar button:hover {
    background-color: #d6dce4;
    color: #1a2d42;
}

.regama-tab-bar button:checked {
    background-color: #306194;
    color: #ffffff;
    border-color: #244b73;
}

.section-heading {
    color: #306194;
    font-weight: 700;
    font-size: 13px;
}

.field-label {
    color: #333333;
    font-size: 12px;
}

.sub-text {
    color: #60646c;
    font-size: 11px;
}

.status-ok {
    color: #247a38;
    font-weight: 700;
}

.status-warn {
    color: #a86400;
    font-weight: 700;
}

.status-err {
    color: #b42318;
    font-weight: 700;
}

button.regama-btn-play {
    background-image: linear-gradient(to bottom, #4b8bc7, #306194);
    color: #ffffff;
    border: 1px solid #244a72;
    border-radius: 6px;
    padding: 9px 14px;
    font-weight: 700;
    font-size: 13px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.25);
}

button.regama-btn-play:hover {
    background-image: linear-gradient(to bottom, #5798d4, #376da5);
}

button.regama-btn-play:active {
    background-image: none;
    background-color: #264f7a;
}

button.regama-btn-play:disabled,
button.regama-btn-green:disabled,
button.regama-btn-default:disabled {
    background-image: none;
    background-color: #dcdde0;
    color: #777b84;
    border-color: #c2c4ca;
    box-shadow: none;
}

button.regama-btn-green {
    background-image: linear-gradient(to bottom, #5cb85c, #449d44);
    color: #ffffff;
    border: 1px solid #398439;
    border-radius: 6px;
    padding: 9px 14px;
    font-weight: 700;
    font-size: 13px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.25);
}

button.regama-btn-green:hover {
    background-image: linear-gradient(to bottom, #68c468, #4cae4c);
}

button.regama-btn-default {
    background-image: linear-gradient(to bottom, #ffffff, #e8e8ea);
    color: #222222;
    border: 1px solid #b8b8bc;
    border-radius: 6px;
    padding: 7px 12px;
    font-weight: 600;
    font-size: 12px;
}

button.regama-btn-default:hover {
    background-image: linear-gradient(to bottom, #ffffff, #dcdce0);
    border-color: #9a9aa0;
}

button.regama-btn-danger {
    background-image: linear-gradient(to bottom, #d9534f, #c12e2a);
    color: #ffffff;
    border: 1px solid #a02622;
    border-radius: 6px;
    padding: 7px 12px;
    font-weight: 600;
    font-size: 12px;
}

button.regama-btn-danger:hover {
    background-image: linear-gradient(to bottom, #e0625e, #c9302c);
}

.regama-panel entry {
    background-image: none;
    background-color: #ffffff;
    color: #222222;
    border: 1px solid #bdbdc2;
    border-radius: 4px;
    padding: 5px 8px;
}

.regama-panel entry:focus {
    border-color: #306194;
}

.regama-panel combobox button {
    background-image: linear-gradient(to bottom, #ffffff, #ededef);
    color: #222222;
    border: 1px solid #bdbdc2;
    border-radius: 4px;
    padding: 4px 8px;
}

.regama-panel checkbutton {
    color: #222222;
    font-size: 12px;
}

.regama-panel checkbutton check {
    background-image: none;
    border-image: none;
    -gtk-icon-source: none;
    background-color: #ffffff;
    border: 1px solid #969ba4;
    border-radius: 3px;
    min-width: 15px;
    min-height: 15px;
    color: #ffffff;
    box-shadow: none;
}

.regama-panel checkbutton check:checked {
    background-image: none;
    border-image: none;
    -gtk-icon-source: -gtk-icontheme("object-select-symbolic");
    background-color: #306194;
    border-color: #244b73;
    color: #ffffff;
}

.regama-panel checkbutton:disabled {
    color: #8a8f98;
}

.regama-panel checkbutton:disabled check {
    background-color: #ededef;
    border-color: #c8cbd1;
}

.regama-panel scrollbar,
.regama-panel scrollbar trough {
    background-image: none;
    background-color: #eef0f3;
    border: none;
}

.regama-panel scrollbar slider {
    background-image: none;
    background-color: #b8bdc7;
    border-radius: 4px;
    min-width: 8px;
    min-height: 24px;
    margin: 2px;
}

.regama-panel scrollbar slider:hover {
    background-color: #969da9;
}

.regama-panel scrollbar button {
    background-image: none;
    background-color: #eef0f3;
    color: #666c75;
    border: none;
}

.regama-panel separator {
    background-color: #dcdce0;
    min-height: 1px;
}

.regama-panel expander title {
    color: #306194;
    font-size: 12px;
    font-weight: 600;
}

.feed-view, .feed-view text {
    background-color: #ffffff;
    color: #2d3138;
    font-size: 12px;
}

.log-view, .log-view text {
    background-color: #f7f8fa;
    color: #1f242b;
    font-family: monospace;
    font-size: 11px;
}

progressbar.horizontal trough,
progressbar trough {
    background-image: none;
    border-image: none;
    min-height: 14px;
    border-radius: 4px;
    background-color: #e6e8ec;
    border: 1px solid #bcbec4;
    box-shadow: none;
}

progressbar.horizontal progress,
progressbar progress {
    border-image: none;
    min-height: 14px;
    border-radius: 3px;
    background-image: linear-gradient(to bottom, #5cb85c, #449d44);
    background-size: 100% 100%;
    border: none;
    box-shadow: none;
}
"""


def _apply_css() -> None:
    settings = Gtk.Settings.get_default()
    if settings is not None:
        settings.set_property("gtk-application-prefer-dark-theme", False)
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    screen = Gdk.Screen.get_default()
    if screen is not None:
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER
        )


def _load_pixbuf(filename: str, max_w: int, max_h: int) -> Optional[GdkPixbuf.Pixbuf]:
    path = get_assets_dir() / filename
    if not path.is_file():
        return None
    try:
        return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), max_w, max_h, True)
    except Exception:
        return None


def _open_path_or_url(target: str) -> None:
    opener = shutil.which("xdg-open")
    if opener:
        subprocess.Popen(
            [opener, target],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


class LogSink:
    """Thread-safe log sink writing to file and attached GTK TextViews."""

    def __init__(self) -> None:
        ensure_directories()
        self.log_file = get_logs_dir() / "launcher.log"
        self._views: list[tuple[Gtk.TextView, Gtk.TextBuffer, bool]] = []
        self._history: list[tuple[str, str]] = []
        self._lock = threading.Lock()

    def attach(self, textview: Gtk.TextView, plain: bool = False) -> None:
        buf = textview.get_buffer()
        self._views.append((textview, buf, plain))
        with self._lock:
            lines = [p if plain else t for (p, t) in self._history]
        if lines:
            buf.set_text("\n".join(lines) + "\n")

    def log(self, message: str) -> None:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        ts_line = f"[{ts}] {message}"
        with self._lock:
            self._history.append((message, ts_line))
            if len(self._history) > 2000:
                self._history = self._history[-1500:]
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(ts_line + "\n")
        except OSError:
            pass
        GLib.idle_add(self._append_ui, message, ts_line)

    def _append_ui(self, plain_msg: str, ts_line: str) -> bool:
        for tv, buf, is_plain in self._views:
            if is_plain and plain_msg.startswith("[Game]"):
                continue
            text = plain_msg if is_plain else ts_line
            end = buf.get_end_iter()
            buf.insert(end, text + "\n")
            end = buf.get_end_iter()
            mark = buf.create_mark(None, end, False)
            tv.scroll_mark_onscreen(mark)
        return False

    def clear(self) -> None:
        with self._lock:
            self._history.clear()
        for _tv, buf, _p in self._views:
            buf.set_text("")

    def get_all_text(self) -> str:
        with self._lock:
            return "\n".join(t for (_p, t) in self._history)


def _wrap_regama_shell(
    inner_content: Gtk.Widget,
    logo_width: int = 340,
    logo_height: int = 148,
    panel_top_margin: int = 76,
) -> Gtk.Widget:
    overlay = Gtk.Overlay()

    panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    panel.get_style_context().add_class("regama-panel")
    panel.set_margin_start(18)
    panel.set_margin_end(18)
    panel.set_margin_top(panel_top_margin)
    panel.set_margin_bottom(18)
    panel.pack_start(inner_content, True, True, 0)
    overlay.add(panel)

    logo_pb = _load_pixbuf("logo.png", logo_width, logo_height)
    if logo_pb:
        img = Gtk.Image.new_from_pixbuf(logo_pb)
        img.set_halign(Gtk.Align.CENTER)
        img.set_valign(Gtk.Align.START)
        img.set_margin_top(8)
        overlay.add_overlay(img)
        overlay.set_overlay_pass_through(img, True)

    return overlay


def _apply_session_rpc(
    rpc: DiscordRPC,
    config: LauncherConfig,
    session: Optional[RegamaSessionInfo],
    game_running: bool,
    start_ts: Optional[int],
    game_ver: str,
) -> None:
    """Format rich, game-aware Discord presence (map name, map cover image, mode, buttons)."""
    if not config.discord_rpc:
        rpc.stop()
        return

    rpc.start()
    base = config.website_url if config.website_url.endswith("/") else config.website_url + "/"

    if not game_running:
        rpc.set_activity(
            details=tr("rpc_launcher_details"),
            state=tr("rpc_in_launcher", ver=game_ver),
            large_image=REGAMA_DISCORD_LARGE_IMAGE,
            large_text=f"Regama Linux Launcher v{__version__}",
            buttons=[{"label": "regama.xyz", "url": base}],
            website_url=base,
        )
        return

    mode_map = {
        0: tr("rpc_mode_build"),
        1: tr("rpc_mode_play"),
        2: tr("rpc_mode_avatar"),
        3: tr("rpc_mode_model"),
    }

    if session and session.game_mode in (2, 3):
        details = mode_map[session.game_mode]
        state = f"Regama • v{game_ver}"
        rpc.set_activity(
            details=details,
            state=state,
            start_timestamp=start_ts or int(time.time()),
            large_image=REGAMA_DISCORD_LARGE_IMAGE,
            large_text=f"Regama v{game_ver} (Linux)",
            buttons=[{"label": "regama.xyz", "url": base}],
            website_url=base,
        )
        return

    if session and (session.planet_name or session.planet_id):
        map_name = session.planet_name or f"Map #{session.planet_id}"
        mode_label = mode_map.get(session.game_mode, tr("rpc_mode_play"))
        party_id = f"regama-planet-{session.planet_id}" if session.planet_id else None
        party_size = (max(1, session.player_count), 16) if session.planet_id else None
        buttons = []
        if session.planet_id:
            buttons.append({"label": tr("rpc_btn_open_game"), "url": f"{base}games/play/{session.planet_id}"})
        buttons.append({"label": "regama.xyz", "url": base})

        if session.image_url:
            rpc.set_activity(
                details=map_name,
                state=mode_label,
                start_timestamp=start_ts or int(time.time()),
                large_image=session.image_url,
                large_text=map_name,
                small_image=REGAMA_DISCORD_LARGE_IMAGE,
                small_text=f"Regama v{game_ver} • Linux",
                party_id=party_id,
                party_size=party_size,
                buttons=buttons,
                website_url=base,
            )
        else:
            rpc.set_activity(
                details=map_name,
                state=mode_label,
                start_timestamp=start_ts or int(time.time()),
                large_image=REGAMA_DISCORD_LARGE_IMAGE,
                large_text=f"Regama v{game_ver} • Linux",
                party_id=party_id,
                party_size=party_size,
                buttons=buttons,
                website_url=base,
            )
        return

    # Initial loading state before Player.log writes WEBPARAMS / planet name
    rpc.set_activity(
        details=tr("rpc_playing_details"),
        state=tr("rpc_playing_state"),
        start_timestamp=start_ts or int(time.time()),
        large_image=REGAMA_DISCORD_LARGE_IMAGE,
        large_text=f"Regama v{game_ver} • Linux",
        buttons=[{"label": "regama.xyz", "url": base}],
        website_url=base,
    )


class RegamaLauncherWindow(Gtk.Window):
    """Main Regama Linux Launcher window styled faithfully after RegamaLauncher.exe."""

    def __init__(self, initial_uri: Optional[str] = None) -> None:
        super().__init__(title=APP_NAME)
        self.config = LauncherConfig.load()
        set_language(self.config.language)

        self.logs = LogSink()
        self.rpc = DiscordRPC(on_log=self.logs.log, on_join=self._on_discord_join_invite)
        self._game_running = False
        self._game_start_ts: Optional[int] = None
        self._session_info: Optional[RegamaSessionInfo] = None
        self._session_watcher = RegamaSessionWatcher(
            on_update=self._on_session_info_update,
            website_url=self.config.website_url,
            on_log=self.logs.log,
        )
        self.runners: list[RunnerOption] = detect_runners()
        self.latest_info: Optional[LatestVersionInfo] = None
        self._proton_up_to_date = False
        self._busy = False
        self._cancel_requested = False
        self._updating_combos = False
        self._initial_uri = initial_uri

        self.get_style_context().add_class("regama-window")
        self.set_default_size(max(800, self.config.window_width), max(580, self.config.window_height))
        self.set_size_request(780, 560)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_wmclass("regama-launcher", "regama-launcher")

        icon_pb = _load_pixbuf("icon.png", 48, 48)
        if icon_pb:
            self.set_icon(icon_pb)

        self._build_ui()
        self._apply_translations()
        self.connect("delete-event", self._on_close)

        self.logs.log(tr("log_ready", app=APP_NAME, version=__version__))
        self._sync_discord_rpc()
        self._refresh_status_labels()
        self._check_updates_async(then_launch_uri=initial_uri)

    # ------------------------------------------------------------------ UI --

    def _build_ui(self) -> None:
        panel_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        panel_body.set_margin_start(18)
        panel_body.set_margin_end(18)
        panel_body.set_margin_top(78)
        panel_body.set_margin_bottom(14)

        nav_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)

        switcher = Gtk.StackSwitcher()
        switcher.set_stack(self.stack)
        switcher.get_style_context().add_class("regama-tab-bar")
        nav_row.pack_start(switcher, False, False, 0)

        self.lbl_top_version = Gtk.Label(label="")
        self.lbl_top_version.get_style_context().add_class("sub-text")
        nav_row.pack_end(self.lbl_top_version, False, False, 0)

        panel_body.pack_start(nav_row, False, False, 0)

        self.tab_home_widget = self._build_home_tab()
        self.tab_settings_widget = self._build_settings_tab()
        self.tab_logs_widget = self._build_logs_tab()

        self.stack.add_titled(self.tab_home_widget, "home", tr("tab_home"))
        self.stack.add_titled(self.tab_settings_widget, "settings", tr("tab_settings"))
        self.stack.add_titled(self.tab_logs_widget, "logs", tr("tab_logs"))

        panel_body.pack_start(self.stack, True, True, 0)

        shell = _wrap_regama_shell(panel_body, logo_width=320, logo_height=134, panel_top_margin=72)
        self.add(shell)

    def _make_mascot_column(self, filename: str, max_w: int, max_h: int) -> tuple[Gtk.Widget, Gtk.Label]:
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        col.set_size_request(164, -1)
        col.set_valign(Gtk.Align.CENTER)

        pb = _load_pixbuf(filename, max_w, max_h)
        if pb:
            img = Gtk.Image.new_from_pixbuf(pb)
            img.set_halign(Gtk.Align.CENTER)
            col.pack_start(img, False, False, 6)

        lbl = Gtk.Label(label="")
        lbl.set_justify(Gtk.Justification.CENTER)
        lbl.set_line_wrap(True)
        lbl.set_max_width_chars(20)
        lbl.get_style_context().add_class("sub-text")
        col.pack_start(lbl, False, False, 0)
        return col, lbl

    def _build_home_tab(self) -> Gtk.Widget:
        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)

        left_inset = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        left_inset.get_style_context().add_class("regama-inset")

        info_grid = Gtk.Grid(column_spacing=12, row_spacing=5)

        def _info_row(row_idx: int) -> tuple[Gtk.Label, Gtk.Label]:
            k = Gtk.Label(label="")
            k.set_xalign(0)
            k.get_style_context().add_class("sub-text")
            v = Gtk.Label(label="...")
            v.set_xalign(0)
            v.set_ellipsize(Pango.EllipsizeMode.END)
            v.set_hexpand(True)
            v.get_style_context().add_class("field-label")
            info_grid.attach(k, 0, row_idx, 1, 1)
            info_grid.attach(v, 1, row_idx, 1, 1)
            return k, v

        self.lbl_k_game, self.lbl_game_status = _info_row(0)
        self.lbl_k_runner, self.lbl_runner_status = _info_row(1)
        self.lbl_k_proto, self.lbl_proto_status = _info_row(2)

        self.btn_install_proton_home = Gtk.Button(label="")
        self.btn_install_proton_home.get_style_context().add_class("regama-btn-play")
        self.btn_install_proton_home.connect("clicked", self._on_install_ge_proton)
        self.btn_install_proton_home.set_no_show_all(True)
        info_grid.attach(self.btn_install_proton_home, 2, 1, 1, 1)

        self.btn_fix_proto = Gtk.Button(label="")
        self.btn_fix_proto.get_style_context().add_class("regama-btn-default")
        self.btn_fix_proto.connect("clicked", self._on_install_protocol)
        info_grid.attach(self.btn_fix_proto, 2, 2, 1, 1)

        left_inset.pack_start(info_grid, False, False, 0)
        left_inset.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2)

        feed_scroll = Gtk.ScrolledWindow()
        feed_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.feed_view = Gtk.TextView()
        self.feed_view.set_editable(False)
        self.feed_view.set_cursor_visible(False)
        self.feed_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.feed_view.get_style_context().add_class("feed-view")
        feed_scroll.add(self.feed_view)
        self.logs.attach(self.feed_view, plain=True)
        left_inset.pack_start(feed_scroll, True, True, 0)

        prog_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.lbl_progress = Gtk.Label(label="")
        self.lbl_progress.set_xalign(0)
        self.lbl_progress.get_style_context().add_class("sub-text")
        self.progressbar = Gtk.ProgressBar()
        self.progressbar.set_fraction(0.0)
        prog_box.pack_start(self.lbl_progress, False, False, 0)
        prog_box.pack_start(self.progressbar, False, False, 0)
        left_inset.pack_start(prog_box, False, False, 0)

        self.exp_manual_uri = Gtk.Expander(label="")
        uri_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        uri_box.set_margin_top(6)
        self.entry_manual_uri = Gtk.Entry()
        self.entry_manual_uri.set_placeholder_text("regama://launch/...")
        self.btn_manual_go = Gtk.Button(label="")
        self.btn_manual_go.get_style_context().add_class("regama-btn-default")
        self.btn_manual_go.connect("clicked", self._on_launch_manual_uri)
        uri_box.pack_start(self.entry_manual_uri, True, True, 0)
        uri_box.pack_start(self.btn_manual_go, False, False, 0)
        self.exp_manual_uri.add(uri_box)
        left_inset.pack_start(self.exp_manual_uri, False, False, 0)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        self.btn_open_site = Gtk.Button(label="")
        self.btn_open_site.get_style_context().add_class("regama-btn-play")
        self.btn_open_site.connect("clicked", self._on_open_website)
        btn_row.pack_start(self.btn_open_site, True, True, 0)

        self.btn_install_update = Gtk.Button(label="")
        self.btn_install_update.get_style_context().add_class("regama-btn-green")
        self.btn_install_update.connect("clicked", self._on_install_or_update)
        btn_row.pack_start(self.btn_install_update, True, True, 0)

        self.btn_copy_invite = Gtk.Button(label="")
        self.btn_copy_invite.get_style_context().add_class("regama-btn-default")
        self.btn_copy_invite.connect("clicked", self._on_copy_invite_link)
        self.btn_copy_invite.set_no_show_all(True)
        self.btn_copy_invite.hide()
        btn_row.pack_start(self.btn_copy_invite, False, False, 0)

        self.btn_cancel = Gtk.Button(label="")
        self.btn_cancel.get_style_context().add_class("regama-btn-danger")
        self.btn_cancel.connect("clicked", self._on_cancel_download)
        self.btn_cancel.set_no_show_all(True)
        self.btn_cancel.hide()
        btn_row.pack_start(self.btn_cancel, False, False, 0)

        left_inset.pack_start(btn_row, False, False, 0)

        hbox.pack_start(left_inset, True, True, 0)
        col, self.lbl_mascot_home = self._make_mascot_column("blockboy.png", 148, 204)
        hbox.pack_end(col, False, False, 0)
        return hbox

    def _build_settings_tab(self) -> Gtk.Widget:
        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        box.get_style_context().add_class("regama-inset")

        # Runner selection
        self.lbl_sec_runner = Gtk.Label(label="")
        self.lbl_sec_runner.set_xalign(0)
        self.lbl_sec_runner.get_style_context().add_class("section-heading")
        box.pack_start(self.lbl_sec_runner, False, False, 0)

        runner_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.combo_runner = Gtk.ComboBoxText()
        self.combo_runner.set_hexpand(True)
        self.combo_runner.connect("changed", self._on_setting_changed)

        self.btn_install_proton_settings = Gtk.Button(label="")
        self.btn_install_proton_settings.get_style_context().add_class("regama-btn-play")
        self.btn_install_proton_settings.connect("clicked", self._on_install_ge_proton)

        runner_row.pack_start(self.combo_runner, True, True, 0)
        runner_row.pack_end(self.btn_install_proton_settings, False, False, 0)
        box.pack_start(runner_row, False, False, 0)

        box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2)

        # General behavior + Language
        self.lbl_sec_general = Gtk.Label(label="")
        self.lbl_sec_general.set_xalign(0)
        self.lbl_sec_general.get_style_context().add_class("section-heading")
        box.pack_start(self.lbl_sec_general, False, False, 0)

        lang_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.lbl_language = Gtk.Label(label="")
        self.lbl_language.set_xalign(0)
        self.lbl_language.get_style_context().add_class("field-label")

        self.combo_language = Gtk.ComboBoxText()
        self.combo_language.set_hexpand(True)
        self.combo_language.connect("changed", self._on_language_changed)

        lang_row.pack_start(self.lbl_language, False, False, 0)
        lang_row.pack_start(self.combo_language, True, True, 0)
        box.pack_start(lang_row, False, False, 0)

        self.chk_auto_update = Gtk.CheckButton(label="")
        self.chk_auto_update.set_active(self.config.auto_update)
        self.chk_auto_update.connect("toggled", self._on_setting_changed)

        self.chk_close_sessions = Gtk.CheckButton(label="")
        self.chk_close_sessions.set_active(self.config.close_existing_sessions)
        self.chk_close_sessions.connect("toggled", self._on_setting_changed)

        self.chk_close_proto = Gtk.CheckButton(label="")
        self.chk_close_proto.set_active(self.config.close_after_protocol_launch)
        self.chk_close_proto.connect("toggled", self._on_setting_changed)

        self.chk_discord_rpc = Gtk.CheckButton(label="")
        self.chk_discord_rpc.set_active(self.config.discord_rpc)
        self.chk_discord_rpc.connect("toggled", self._on_setting_changed)

        for chk in (
            self.chk_auto_update,
            self.chk_close_sessions,
            self.chk_close_proto,
            self.chk_discord_rpc,
        ):
            box.pack_start(chk, False, False, 0)

        box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2)

        # Maintenance
        self.lbl_sec_maintenance = Gtk.Label(label="")
        self.lbl_sec_maintenance.set_xalign(0)
        self.lbl_sec_maintenance.get_style_context().add_class("section-heading")
        box.pack_start(self.lbl_sec_maintenance, False, False, 0)

        m_row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.btn_proto_maint = Gtk.Button(label="")
        self.btn_proto_maint.get_style_context().add_class("regama-btn-default")
        self.btn_proto_maint.connect("clicked", self._on_install_protocol)

        self.btn_open_game = Gtk.Button(label="")
        self.btn_open_game.get_style_context().add_class("regama-btn-default")
        self.btn_open_game.connect("clicked", lambda _w: _open_path_or_url(str(get_game_dir())))

        m_row1.pack_start(self.btn_proto_maint, True, True, 0)
        m_row1.pack_start(self.btn_open_game, True, True, 0)
        box.pack_start(m_row1, False, False, 0)

        m_row2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.btn_reset_prefix = Gtk.Button(label="")
        self.btn_reset_prefix.get_style_context().add_class("regama-btn-danger")
        self.btn_reset_prefix.connect("clicked", self._on_reset_prefix)

        self.btn_remove_game = Gtk.Button(label="")
        self.btn_remove_game.get_style_context().add_class("regama-btn-danger")
        self.btn_remove_game.connect("clicked", self._on_remove_game)

        m_row2.pack_start(self.btn_reset_prefix, True, True, 0)
        m_row2.pack_start(self.btn_remove_game, True, True, 0)
        box.pack_start(m_row2, False, False, 0)

        hbox.pack_start(box, True, True, 0)
        col, self.lbl_mascot_settings = self._make_mascot_column("blockboy_settings.png", 160, 195)
        hbox.pack_end(col, False, False, 0)
        return hbox

    def _build_logs_tab(self) -> Gtk.Widget:
        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)

        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        frame.get_style_context().add_class("regama-inset")

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.lbl_sec_logs = Gtk.Label(label="")
        self.lbl_sec_logs.set_xalign(0)
        self.lbl_sec_logs.get_style_context().add_class("section-heading")
        toolbar.pack_start(self.lbl_sec_logs, True, True, 0)

        self.btn_copy_logs = Gtk.Button(label="")
        self.btn_copy_logs.get_style_context().add_class("regama-btn-default")
        self.btn_copy_logs.connect("clicked", self._on_copy_logs)

        self.btn_clear_logs = Gtk.Button(label="")
        self.btn_clear_logs.get_style_context().add_class("regama-btn-default")
        self.btn_clear_logs.connect("clicked", lambda _w: self.logs.clear())

        self.btn_dir_logs = Gtk.Button(label="")
        self.btn_dir_logs.get_style_context().add_class("regama-btn-default")
        self.btn_dir_logs.connect("clicked", lambda _w: _open_path_or_url(str(get_logs_dir())))

        toolbar.pack_end(self.btn_dir_logs, False, False, 0)
        toolbar.pack_end(self.btn_clear_logs, False, False, 0)
        toolbar.pack_end(self.btn_copy_logs, False, False, 0)
        frame.pack_start(toolbar, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.text_logs = Gtk.TextView()
        self.text_logs.set_editable(False)
        self.text_logs.set_cursor_visible(False)
        self.text_logs.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.text_logs.get_style_context().add_class("log-view")
        scroll.add(self.text_logs)
        self.logs.attach(self.text_logs, plain=False)

        frame.pack_start(scroll, True, True, 0)

        hbox.pack_start(frame, True, True, 0)
        col, self.lbl_mascot_logs = self._make_mascot_column("blockboy_logs.png", 148, 210)
        hbox.pack_end(col, False, False, 0)
        return hbox

    # ------------------------------------------------------------ i18n --

    def _populate_language_combo(self) -> None:
        self._updating_combos = True
        try:
            self.combo_language.remove_all()
            for code, native_label in SUPPORTED_LANGUAGES:
                label = tr("lang_auto") if code == "auto" else native_label
                self.combo_language.append(code, label)
            if not self.combo_language.set_active_id(self.config.language):
                self.combo_language.set_active_id("auto")
        finally:
            self._updating_combos = False

    def _populate_runner_combo(self) -> None:
        self._updating_combos = True
        try:
            self.combo_runner.remove_all()
            self.combo_runner.append("auto", tr("runner_auto"))
            for r in self.runners:
                self.combo_runner.append(r.id, r.label)
            if not self.combo_runner.set_active_id(self.config.runner_id):
                self.combo_runner.set_active_id("auto")
        finally:
            self._updating_combos = False

    def _apply_translations(self) -> None:
        # Stack tab titles
        self.stack.child_set_property(self.tab_home_widget, "title", tr("tab_home"))
        self.stack.child_set_property(self.tab_settings_widget, "title", tr("tab_settings"))
        self.stack.child_set_property(self.tab_logs_widget, "title", tr("tab_logs"))

        self.lbl_top_version.set_text(tr("top_version", version=__version__))

        # Home tab static labels
        self.lbl_k_game.set_text(tr("lbl_game_version"))
        self.lbl_k_runner.set_text(tr("lbl_runner"))
        self.lbl_k_proto.set_text(tr("lbl_protocol"))
        self.btn_install_proton_home.set_label(tr("btn_install_proton"))
        self.exp_manual_uri.set_label(tr("exp_manual_uri"))
        self.btn_manual_go.set_label(tr("btn_launch"))
        self.btn_open_site.set_label(tr("btn_open_site"))
        self.btn_copy_invite.set_label(tr("btn_copy_invite"))
        self.btn_cancel.set_label(tr("btn_cancel"))
        if not self._busy:
            self.lbl_progress.set_text(tr("status_ready"))
        self.lbl_mascot_home.set_text(tr("mascot_home"))

        # Settings tab static labels
        self.lbl_sec_runner.set_text(tr("sec_runner"))
        self.lbl_sec_general.set_text(tr("sec_general"))
        self.lbl_language.set_text(tr("lbl_language"))
        self.chk_auto_update.set_label(tr("chk_auto_update"))
        self.chk_close_sessions.set_label(tr("chk_close_sessions"))
        self.chk_close_proto.set_label(tr("chk_close_proto"))
        self.chk_discord_rpc.set_label(tr("chk_discord_rpc"))
        self.lbl_sec_maintenance.set_text(tr("sec_maintenance"))
        self.btn_proto_maint.set_label(tr("btn_repair_proto_full"))
        self.btn_open_game.set_label(tr("btn_game_folder"))
        self.btn_reset_prefix.set_label(tr("btn_reset_prefix"))
        self.btn_remove_game.set_label(tr("btn_remove_game"))
        self.lbl_mascot_settings.set_text(tr("mascot_settings"))

        # Logs tab static labels
        self.lbl_sec_logs.set_text(tr("sec_logs"))
        self.btn_copy_logs.set_label(tr("btn_copy"))
        self.btn_clear_logs.set_label(tr("btn_clear"))
        self.btn_dir_logs.set_label(tr("btn_log_folder"))
        self.lbl_mascot_logs.set_text(tr("mascot_logs"))

        # Rebuild combos with localized strings
        self.runners = detect_runners()
        self._populate_language_combo()
        self._populate_runner_combo()
        self._refresh_status_labels()
        self._sync_discord_rpc()

    def _on_discord_join_invite(self, secret: str) -> None:
        planet_id = parse_join_secret_planet_id(secret)
        if not planet_id:
            return
        self.logs.log(tr("log_discord_join", id=planet_id))
        base = self.config.website_url if self.config.website_url.endswith("/") else self.config.website_url + "/"
        _open_path_or_url(f"{base}games/play/{planet_id}")

    def _on_session_info_update(self, info: RegamaSessionInfo) -> None:
        self._session_info = info
        if info.planet_name:
            self.logs.log(f"Discord RPC: {info.planet_name}")
        GLib.idle_add(self._sync_discord_rpc)

    def _sync_discord_rpc(self) -> None:
        ver = get_installed_game_version() or (self.latest_info.game_version if self.latest_info else "?")
        if self._game_running and self._session_info and self._session_info.planet_id:
            self.btn_copy_invite.show()
        else:
            self.btn_copy_invite.hide()
        _apply_session_rpc(
            self.rpc,
            self.config,
            self._session_info,
            self._game_running,
            self._game_start_ts,
            ver,
        )

    def _on_copy_invite_link(self, _btn: Gtk.Button) -> None:
        if not (self._session_info and self._session_info.planet_id):
            return
        base = self.config.website_url if self.config.website_url.endswith("/") else self.config.website_url + "/"
        url = f"{base}games/play/{self._session_info.planet_id}"
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_text(url, -1)
        msg = tr("log_invite_copied", url=url)
        self.logs.log(msg)
        self._set_progress(1.0, msg)

    # ------------------------------------------------------------ Actions --

    def _set_busy(self, busy: bool, allow_cancel: bool = False) -> None:
        self._busy = busy
        self.btn_install_update.set_sensitive(not busy)
        self.btn_install_proton_home.set_sensitive(not busy)
        self.btn_install_proton_settings.set_sensitive((not busy) and (not self._proton_up_to_date))
        if busy and allow_cancel:
            self.btn_cancel.show()
        else:
            self.btn_cancel.hide()

    def _set_progress(self, fraction: float, text: str) -> None:
        GLib.idle_add(self._set_progress_ui, fraction, text)

    def _set_progress_ui(self, fraction: float, text: str) -> bool:
        self.progressbar.set_fraction(max(0.0, min(1.0, fraction)))
        self.lbl_progress.set_text(text)
        return False

    def _refresh_status_labels(self) -> None:
        installed_ver = get_installed_game_version()
        latest_ver = self.latest_info.game_version if self.latest_info else None

        ctx = self.lbl_game_status.get_style_context()
        for c in ("status-ok", "status-warn", "status-err"):
            ctx.remove_class(c)

        if installed_ver and latest_ver:
            if installed_ver == latest_ver:
                self.lbl_game_status.set_text(tr("status_game_uptodate", ver=installed_ver))
                ctx.add_class("status-ok")
                self.btn_install_update.set_label(tr("btn_reinstall_game"))
            else:
                self.lbl_game_status.set_text(tr("status_game_update_avail", cur=installed_ver, latest=latest_ver))
                ctx.add_class("status-warn")
                self.btn_install_update.set_label(tr("btn_update_game_ver", ver=latest_ver))
        elif installed_ver:
            self.lbl_game_status.set_text(f"v{installed_ver}")
            ctx.add_class("status-ok")
            self.btn_install_update.set_label(tr("btn_check_updates"))
        elif latest_ver:
            self.lbl_game_status.set_text(tr("status_game_not_installed_ver", latest=latest_ver))
            ctx.add_class("status-warn")
            self.btn_install_update.set_label(tr("btn_download_game_ver", ver=latest_ver))
        else:
            self.lbl_game_status.set_text(tr("status_game_not_installed"))
            ctx.add_class("status-warn")
            self.btn_install_update.set_label(tr("btn_download_game"))

        rctx = self.lbl_runner_status.get_style_context()
        for c in ("status-ok", "status-warn", "status-err"):
            rctx.remove_class(c)

        ge_found = has_ge_proton(self.runners)
        try:
            r = resolve_runner(self.config, self.runners)
            if ge_found:
                self.lbl_runner_status.set_text(r.label)
                self.btn_install_proton_home.hide()
            else:
                self.lbl_runner_status.set_text(tr("status_runner_no_ge", label=r.label))
                rctx.add_class("status-warn")
                self.btn_install_proton_home.show()
        except Exception:
            self.lbl_runner_status.set_text(tr("status_runner_missing"))
            rctx.add_class("status-err")
            self.btn_install_proton_home.show()

        if self._proton_up_to_date and ge_found:
            self.btn_install_proton_settings.set_label(tr("btn_proton_uptodate"))
            self.btn_install_proton_settings.set_sensitive(False)
        else:
            self.btn_install_proton_settings.set_label(
                tr("btn_update_proton") if ge_found else tr("btn_install_proton")
            )
            self.btn_install_proton_settings.set_sensitive(not self._busy)

        ok, detail = check_protocol_registration()
        pctx = self.lbl_proto_status.get_style_context()
        for c in ("status-ok", "status-warn"):
            pctx.remove_class(c)
        self.lbl_proto_status.set_text(detail)
        pctx.add_class("status-ok" if ok else "status-warn")
        self.btn_fix_proto.set_label(tr("btn_repair_proto") if ok else tr("btn_fix_proto"))

    def _on_language_changed(self, _widget: Gtk.Widget) -> None:
        if self._updating_combos:
            return
        lang = self.combo_language.get_active_id() or "auto"
        self.config.language = lang
        self.config.save()
        set_language(lang)
        self._apply_translations()

    def _on_setting_changed(self, _widget: Gtk.Widget) -> None:
        if self._updating_combos:
            return
        self.config.runner_id = self.combo_runner.get_active_id() or "auto"
        self.config.auto_update = self.chk_auto_update.get_active()
        self.config.close_existing_sessions = self.chk_close_sessions.get_active()
        self.config.close_after_protocol_launch = self.chk_close_proto.get_active()
        self.config.discord_rpc = self.chk_discord_rpc.get_active()
        self.config.save()
        self._sync_discord_rpc()
        self._refresh_status_labels()

    def _check_updates_async(self, then_launch_uri: Optional[str] = None) -> None:
        def _worker() -> None:
            self.logs.log(tr("log_fetching_ver"))
            self._set_progress(0.15, tr("prog_checking_ver"))
            try:
                info = fetch_latest_version(self.config.website_url, prefer_ipv4=self.config.prefer_ipv4)
                self.latest_info = info
                self.logs.log(tr("log_latest_ver", ver=info.game_version))
            except Exception as e:
                self.logs.log(tr("log_check_failed", err=e))
                GLib.idle_add(self._refresh_status_labels)
                self._set_progress(0.0, tr("prog_server_unreachable", err=e))
                if then_launch_uri and is_game_installed():
                    self._launch_with_uri_worker(then_launch_uri)
                return

            GLib.idle_add(self._refresh_status_labels)

            if has_ge_proton(self.runners):
                try:
                    rel = fetch_latest_ge_proton(timeout=8)
                    if find_installed_ge_proton_matching(rel) is not None:
                        self._proton_up_to_date = True
                        GLib.idle_add(self._refresh_status_labels)
                except Exception:
                    pass

            installed_ver = get_installed_game_version()
            needs_install = (not is_game_installed()) or (
                self.config.auto_update and installed_ver != self.latest_info.game_version
            )

            if then_launch_uri:
                if needs_install:
                    self._run_download_sync()
                self._launch_with_uri_worker(then_launch_uri)
            else:
                if not needs_install:
                    self.logs.log(tr("log_all_uptodate"))
                    self._set_progress(1.0, tr("prog_ready_to_play"))
                else:
                    self._set_progress(0.0, tr("prog_ready_to_download", ver=self.latest_info.game_version))

        threading.Thread(target=_worker, daemon=True).start()

    def _run_download_sync(self) -> bool:
        self._cancel_requested = False
        GLib.idle_add(self._set_busy, True, True)
        try:
            if not self.latest_info:
                self.latest_info = fetch_latest_version(self.config.website_url, prefer_ipv4=self.config.prefer_ipv4)
            install_or_update_game(
                self.latest_info,
                prefer_ipv4=self.config.prefer_ipv4,
                on_progress=self._set_progress,
                on_log=self.logs.log,
                cancel_check=lambda: self._cancel_requested,
            )
            return True
        except Exception as e:
            self.logs.log(tr("log_install_err", err=e))
            self._set_progress(0.0, tr("prog_err", err=e))
            GLib.idle_add(self._show_error, tr("dlg_install_err"), str(e))
            return False
        finally:
            GLib.idle_add(self._set_busy, False, False)
            GLib.idle_add(self._refresh_status_labels)

    def _on_install_or_update(self, _btn: Gtk.Button) -> None:
        if self._busy:
            return
        threading.Thread(target=self._run_download_sync, daemon=True).start()

    def _on_install_ge_proton(self, _btn: Gtk.Button) -> None:
        if self._busy:
            return
        self.stack.set_visible_child_name("home")
        threading.Thread(target=self._run_install_ge_proton_worker, daemon=True).start()

    def _run_install_ge_proton_worker(self) -> None:
        self._cancel_requested = False
        GLib.idle_add(self._set_busy, True, True)
        try:
            result = download_and_install_ge_proton(
                on_progress=self._set_progress,
                on_log=self.logs.log,
                cancel_check=lambda: self._cancel_requested,
            )

            def _after_install() -> bool:
                self._proton_up_to_date = True
                self.runners = detect_runners()
                for r in self.runners:
                    if r.proton_path and str(Path(r.proton_path).resolve()) == str(result.path.resolve()):
                        self.config.runner_id = r.id
                        self.config.save()
                        break
                self._populate_runner_combo()
                self._refresh_status_labels()
                if result.already_installed:
                    self._show_info(
                        tr("dlg_proton_already_title"),
                        tr("dlg_proton_already_body", tag=result.tag, path=result.path),
                    )
                else:
                    self._show_info(
                        tr("dlg_proton_installed_title"),
                        tr("dlg_proton_installed_body", name=result.path.name),
                    )
                return False

            GLib.idle_add(_after_install)
        except Exception as e:
            self.logs.log(tr("log_proton_err", err=e))
            self._set_progress(0.0, tr("prog_proton_err", err=e))
            GLib.idle_add(self._show_error, tr("dlg_proton_err"), str(e))
        finally:
            GLib.idle_add(self._set_busy, False, False)
            GLib.idle_add(self._refresh_status_labels)

    def _on_cancel_download(self, _btn: Gtk.Button) -> None:
        self._cancel_requested = True
        self.logs.log(tr("log_cancelling"))

    def _on_open_website(self, _btn: Gtk.Button) -> None:
        ok, _ = check_protocol_registration()
        if not ok:
            try:
                install_desktop_integration()
                self.logs.log(tr("log_proto_saved"))
                self._refresh_status_labels()
            except Exception as e:
                self.logs.log(tr("log_proto_warn", err=e))
        self.logs.log(tr("log_opening_site", url=self.config.website_url))
        _open_path_or_url(self.config.website_url)

    def _on_launch_manual_uri(self, _btn: Gtk.Button) -> None:
        uri = self.entry_manual_uri.get_text().strip()
        if not is_regama_launch_uri(uri):
            self._show_error(tr("dlg_invalid_uri_title"), tr("dlg_invalid_uri_body"))
            return
        threading.Thread(target=self._ensure_and_launch_worker, args=(uri,), daemon=True).start()

    def _ensure_and_launch_worker(self, uri: str) -> None:
        if not is_game_installed():
            if not self._run_download_sync():
                return
        self._launch_with_uri_worker(uri)

    def _launch_with_uri_worker(self, uri: Optional[str]) -> None:
        try:
            launch_arg = None
            if uri:
                self.logs.log(tr("log_decoding_uri"))
                launch_arg = build_game_launch_arg(uri, website_url=self.config.website_url)
            self._set_progress(1.0, tr("prog_launching"))
            self._game_running = True
            self._game_start_ts = int(time.time())
            self._session_info = None
            self._sync_discord_rpc()
            self._session_watcher.start(launch_ts=time.time())

            def _on_game_exit(_code: int) -> None:
                self._session_watcher.stop()
                self._game_running = False
                self._game_start_ts = None
                self._session_info = None
                GLib.idle_add(self._sync_discord_rpc)

            launch_game(self.config, launch_arg=launch_arg, on_log=self.logs.log, on_exit=_on_game_exit)
            self.logs.log(tr("log_launched"))
            self._set_progress(1.0, tr("prog_running"))
            if uri and self._initial_uri and self.config.close_after_protocol_launch:
                GLib.timeout_add(1600, self._quit_cleanly)
        except Exception as e:
            self.logs.log(tr("log_launch_err", err=e))
            self._set_progress(0.0, tr("prog_launch_err", err=e))
            GLib.idle_add(self._show_error, tr("dlg_launch_err"), str(e))

    def _on_install_protocol(self, _btn: Gtk.Button) -> None:
        try:
            path, note = install_desktop_integration()
            self.logs.log(tr("log_proto_saved_detail", path=path, note=note))
            self._refresh_status_labels()
            self._show_info(tr("dlg_proto_saved_title"), tr("dlg_proto_saved_body", note=note))
        except Exception as e:
            self.logs.log(tr("log_proto_err", err=e))
            self._show_error(tr("dlg_proto_err"), str(e))

    def _on_reset_prefix(self, _btn: Gtk.Button) -> None:
        if not self._confirm(
            tr("dlg_reset_prefix_title"),
            tr("dlg_reset_prefix_body", path=get_prefix_dir()),
        ):
            return
        shutil.rmtree(get_prefix_dir(), ignore_errors=True)
        get_prefix_dir().mkdir(parents=True, exist_ok=True)
        self.logs.log(tr("log_prefix_reset"))
        self._show_info(tr("dlg_done"), tr("dlg_prefix_reset_done"))

    def _on_remove_game(self, _btn: Gtk.Button) -> None:
        if not self._confirm(
            tr("dlg_remove_game_title"),
            tr("dlg_remove_game_body", path=get_game_dir()),
        ):
            return
        shutil.rmtree(get_game_dir(), ignore_errors=True)
        get_game_dir().mkdir(parents=True, exist_ok=True)
        self.logs.log(tr("log_game_removed"))
        self._refresh_status_labels()

    def _on_copy_logs(self, _btn: Gtk.Button) -> None:
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_text(self.logs.get_all_text(), -1)
        self.logs.log(tr("log_logs_copied"))

    def _show_error(self, title: str, message: str) -> bool:
        dlg = Gtk.MessageDialog(
            transient_for=self,
            flags=0,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.OK,
            text=title,
        )
        dlg.format_secondary_text(message)
        dlg.run()
        dlg.destroy()
        return False

    def _show_info(self, title: str, message: str) -> bool:
        dlg = Gtk.MessageDialog(
            transient_for=self,
            flags=0,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK,
            text=title,
        )
        dlg.format_secondary_text(message)
        dlg.run()
        dlg.destroy()
        return False

    def _confirm(self, title: str, message: str) -> bool:
        dlg = Gtk.MessageDialog(
            transient_for=self,
            flags=0,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.YES_NO,
            text=title,
        )
        dlg.format_secondary_text(message)
        resp = dlg.run()
        dlg.destroy()
        return resp == Gtk.ResponseType.YES

    def _quit_cleanly(self) -> bool:
        self._session_watcher.stop()
        self.rpc.stop()
        Gtk.main_quit()
        return False

    def _on_close(self, _widget: Gtk.Widget, _event: Gdk.Event) -> bool:
        w, h = self.get_size()
        self.config.window_width = w
        self.config.window_height = h
        self.config.save()
        self._session_watcher.stop()
        self.rpc.stop()
        Gtk.main_quit()
        return False


class ProtocolSplashWindow(Gtk.Window):
    """Compact Regama splash window shown when launched from the browser via regama://launch/<token>."""

    def __init__(self, uri: str) -> None:
        super().__init__(title=APP_NAME)
        self.uri = uri
        self.config = LauncherConfig.load()
        set_language(self.config.language)
        self.logs = LogSink()
        self.rpc = DiscordRPC(on_log=self.logs.log, on_join=self._on_discord_join_invite)
        self._switched_to_full = False
        self._game_exited = False
        self._hidden_for_rpc = False
        self._game_start_ts: Optional[int] = None
        self._session_info: Optional[RegamaSessionInfo] = None
        self._session_watcher = RegamaSessionWatcher(
            on_update=self._on_session_info_update,
            website_url=self.config.website_url,
            on_log=self.logs.log,
        )

        if self.config.discord_rpc:
            self.rpc.start()
            self.rpc.set_activity(
                details=tr("rpc_launcher_details"),
                state=tr("splash_starting"),
                large_image=REGAMA_DISCORD_LARGE_IMAGE,
                large_text=f"Regama Linux Launcher v{__version__}",
                buttons=[{"label": "regama.xyz", "url": self.config.website_url}],
                website_url=self.config.website_url,
            )

        self.get_style_context().add_class("regama-window")
        self.set_default_size(640, 420)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_wmclass("regama-launcher", "regama-launcher")

        icon_pb = _load_pixbuf("icon.png", 48, 48)
        if icon_pb:
            self.set_icon(icon_pb)

        self._build_ui()
        self.connect("delete-event", self._on_splash_close)

        threading.Thread(target=self._run_protocol_flow, daemon=True).start()

    def _build_ui(self) -> None:
        inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        inner.set_margin_start(16)
        inner.set_margin_end(16)
        inner.set_margin_top(70)
        inner.set_margin_bottom(14)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        left.get_style_context().add_class("regama-inset")

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.feed = Gtk.TextView()
        self.feed.set_editable(False)
        self.feed.set_cursor_visible(False)
        self.feed.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.feed.get_style_context().add_class("feed-view")
        scroll.add(self.feed)
        self.logs.attach(self.feed, plain=True)
        left.pack_start(scroll, True, True, 0)

        self.progressbar = Gtk.ProgressBar()
        self.progressbar.set_fraction(0.1)
        left.pack_start(self.progressbar, False, False, 0)

        bottom = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.lbl_status = Gtk.Label(label=tr("splash_preparing"))
        self.lbl_status.set_xalign(0)
        self.lbl_status.get_style_context().add_class("sub-text")
        bottom.pack_start(self.lbl_status, True, True, 0)

        btn_full = Gtk.Button(label=tr("tab_settings"))
        btn_full.get_style_context().add_class("regama-btn-default")
        btn_full.connect("clicked", self._open_full_ui)
        bottom.pack_end(btn_full, False, False, 0)

        left.pack_start(bottom, False, False, 0)
        inner.pack_start(left, True, True, 0)

        blockboy_pb = _load_pixbuf("blockboy.png", 122, 168)
        if blockboy_pb:
            img_bb = Gtk.Image.new_from_pixbuf(blockboy_pb)
            img_bb.set_valign(Gtk.Align.CENTER)
            inner.pack_end(img_bb, False, False, 0)

        shell = _wrap_regama_shell(inner, logo_width=280, logo_height=118, panel_top_margin=64)
        self.add(shell)

    def _set_status(self, frac: float, text: str) -> None:
        GLib.idle_add(self._set_status_ui, frac, text)

    def _set_status_ui(self, frac: float, text: str) -> bool:
        self.progressbar.set_fraction(max(0.0, min(1.0, frac)))
        self.lbl_status.set_text(text)
        return False

    def _on_discord_join_invite(self, secret: str) -> None:
        planet_id = parse_join_secret_planet_id(secret)
        if not planet_id:
            return
        self.logs.log(tr("log_discord_join", id=planet_id))
        base = self.config.website_url if self.config.website_url.endswith("/") else self.config.website_url + "/"
        _open_path_or_url(f"{base}games/play/{planet_id}")

    def _on_session_info_update(self, info: RegamaSessionInfo) -> None:
        self._session_info = info
        ver = get_installed_game_version() or "?"
        _apply_session_rpc(
            self.rpc,
            self.config,
            self._session_info,
            True,
            self._game_start_ts,
            ver,
        )

    def _on_splash_close(self, _w: Gtk.Widget, _e: Gdk.Event) -> bool:
        self._session_watcher.stop()
        self.rpc.stop()
        Gtk.main_quit()
        return False

    def _open_full_ui(self, _btn: Gtk.Button) -> None:
        self._switched_to_full = True
        self._session_watcher.stop()
        self.rpc.stop()
        win = RegamaLauncherWindow(initial_uri=None)
        win.show_all()
        self.hide()

    def _run_protocol_flow(self) -> None:
        try:
            self.logs.log(tr("splash_starting"))
            self._set_status(0.15, tr("prog_checking_ver"))

            latest = None
            try:
                self.logs.log(tr("log_fetching_ver"))
                latest = fetch_latest_version(self.config.website_url, prefer_ipv4=self.config.prefer_ipv4)
                self.logs.log(tr("log_latest_ver", ver=latest.game_version))
            except Exception as e:
                self.logs.log(tr("splash_skip_ver", err=e))

            installed_ver = get_installed_game_version()
            if latest and ((not is_game_installed()) or (self.config.auto_update and installed_ver != latest.game_version)):
                self.logs.log(tr("splash_updating", ver=latest.game_version))
                install_or_update_game(
                    latest,
                    prefer_ipv4=self.config.prefer_ipv4,
                    on_progress=self._set_status,
                    on_log=self.logs.log,
                )
            elif not is_game_installed():
                raise RuntimeError(tr("splash_not_installed_err"))
            else:
                self.logs.log(tr("splash_uptodate"))

            if not detect_runners():
                self.logs.log(tr("splash_auto_proton"))
                download_and_install_ge_proton(
                    on_progress=self._set_status,
                    on_log=self.logs.log,
                )

            self._set_status(0.95, tr("prog_launching"))
            self.logs.log(tr("prog_launching"))
            launch_arg = build_game_launch_arg(self.uri, website_url=self.config.website_url)

            self._game_start_ts = int(time.time())
            self._session_info = None
            ver = get_installed_game_version() or "?"
            _apply_session_rpc(self.rpc, self.config, None, True, self._game_start_ts, ver)
            if self.config.discord_rpc:
                self._session_watcher.start(launch_ts=time.time())

            def _on_game_exit(_code: int) -> None:
                self._game_exited = True
                self._session_watcher.stop()
                if self._hidden_for_rpc and not self._switched_to_full:
                    GLib.idle_add(self._shutdown_after_game)

            launch_game(self.config, launch_arg=launch_arg, on_log=self.logs.log, on_exit=_on_game_exit)
            self._set_status(1.0, tr("splash_launched"))

            if self.config.close_after_protocol_launch:
                GLib.timeout_add(1600, self._auto_close)
        except Exception as e:
            self.logs.log(tr("prog_err", err=e))
            self._set_status(0.0, tr("prog_err", err=e))

    def _shutdown_after_game(self) -> bool:
        self._session_watcher.stop()
        self.rpc.stop()
        Gtk.main_quit()
        return False

    def _auto_close(self) -> bool:
        if not self._switched_to_full:
            if self.config.discord_rpc and not self._game_exited:
                # Hide splash immediately while keeping Discord Rich Presence alive until Regama.exe exits
                self._hidden_for_rpc = True
                self.hide()
            else:
                self.rpc.stop()
                Gtk.main_quit()
        return False


def run_gui(uri: Optional[str] = None, force_full: bool = False) -> int:
    _apply_css()
    if uri and is_regama_launch_uri(uri) and not force_full:
        win = ProtocolSplashWindow(uri)
    else:
        win = RegamaLauncherWindow(initial_uri=uri if (uri and is_regama_launch_uri(uri)) else None)
    win.show_all()
    Gtk.main()
    return 0
