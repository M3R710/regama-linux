"""GTK 3 user interface modeled authentically after the official Regama Launcher."""

from __future__ import annotations

import datetime
import shutil
import subprocess
import threading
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

.regama-inset-nopad {
    background-color: #ffffff;
    border: 1px solid #c4c6cc;
    border-radius: 6px;
    color: #222222;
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
    padding: 9px 16px;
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
    padding: 9px 16px;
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
    padding: 7px 13px;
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
    padding: 7px 13px;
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
        self._history: list[tuple[str, str]] = []  # (plain_msg, timestamped_line)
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
            # Skip verbose [Game] lines in the compact home status feed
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
    """
    Build the signature RegamaLauncher.exe visual shell:
    Deep Regama blue background (#306194), light-gray rounded panel (#f1f0f1)
    with gray 2px border, and the jagged REGAMA logo overlapping the top edge.
    """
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


class RegamaLauncherWindow(Gtk.Window):
    """Main Regama Linux Launcher window styled faithfully after RegamaLauncher.exe."""

    def __init__(self, initial_uri: Optional[str] = None) -> None:
        super().__init__(title=APP_NAME)
        self.config = LauncherConfig.load()
        self.logs = LogSink()
        self.runners: list[RunnerOption] = detect_runners()
        self.latest_info: Optional[LatestVersionInfo] = None
        self._proton_up_to_date = False
        self._busy = False
        self._cancel_requested = False
        self._initial_uri = initial_uri

        self.get_style_context().add_class("regama-window")
        self.set_default_size(max(760, self.config.window_width), max(560, self.config.window_height))
        self.set_size_request(740, 540)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_wmclass("regama-launcher", "regama-launcher")

        icon_pb = _load_pixbuf("icon.png", 48, 48)
        if icon_pb:
            self.set_icon(icon_pb)

        self._build_ui()
        self.connect("delete-event", self._on_close)

        self.logs.log(f"{APP_NAME} Linux v{__version__} hazır.")
        self._refresh_status_labels()
        self._check_updates_async(then_launch_uri=initial_uri)

    # ------------------------------------------------------------------ UI --

    def _build_ui(self) -> None:
        panel_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        panel_body.set_margin_start(18)
        panel_body.set_margin_end(18)
        panel_body.set_margin_top(78)  # Clear breathing room below overlapping REGAMA logo
        panel_body.set_margin_bottom(14)

        # Compact tab bar right under the logo overlap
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

        self.stack.add_titled(self._build_home_tab(), "home", "Başlatıcı")
        self.stack.add_titled(self._build_settings_tab(), "settings", "Ayarlar")
        self.stack.add_titled(self._build_logs_tab(), "logs", "Kayıtlar")

        panel_body.pack_start(self.stack, True, True, 0)

        shell = _wrap_regama_shell(panel_body, logo_width=320, logo_height=134, panel_top_margin=72)
        self.add(shell)

    def _build_home_tab(self) -> Gtk.Widget:
        # Matches official MainForm layout:
        # Left: white inset box (panel2) with status info, activity feed, actions, progress bar
        # Right: Blockboy standing on the #f1f0f1 panel + compact status indicators below him
        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)

        # --- Left white inset box ---
        left_inset = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        left_inset.get_style_context().add_class("regama-inset")

        # Compact status summary rows
        info_grid = Gtk.Grid(column_spacing=12, row_spacing=5)

        def _info_row(row_idx: int, key_txt: str) -> Gtk.Label:
            k = Gtk.Label(label=key_txt)
            k.set_xalign(0)
            k.get_style_context().add_class("sub-text")
            v = Gtk.Label(label="...")
            v.set_xalign(0)
            v.set_ellipsize(Pango.EllipsizeMode.END)
            v.set_hexpand(True)
            v.get_style_context().add_class("field-label")
            info_grid.attach(k, 0, row_idx, 1, 1)
            info_grid.attach(v, 1, row_idx, 1, 1)
            return v

        self.lbl_game_status = _info_row(0, "Oyun sürümü:")
        self.lbl_runner_status = _info_row(1, "Çalıştırıcı:")
        self.lbl_proto_status = _info_row(2, "Protokol:")

        self.btn_install_proton_home = Gtk.Button(label="GE-Proton İndir")
        self.btn_install_proton_home.get_style_context().add_class("regama-btn-play")
        self.btn_install_proton_home.connect("clicked", self._on_install_ge_proton)
        self.btn_install_proton_home.set_no_show_all(True)
        info_grid.attach(self.btn_install_proton_home, 2, 1, 1, 1)

        self.btn_fix_proto = Gtk.Button(label="Kaydet")
        self.btn_fix_proto.get_style_context().add_class("regama-btn-default")
        self.btn_fix_proto.connect("clicked", self._on_install_protocol)
        info_grid.attach(self.btn_fix_proto, 2, 2, 1, 1)

        left_inset.pack_start(info_grid, False, False, 0)
        left_inset.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2)

        # Classic launcher status feed (just like official flowLayoutPanel1)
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

        # Progress bar + status line
        prog_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.lbl_progress = Gtk.Label(label="Hazır.")
        self.lbl_progress.set_xalign(0)
        self.lbl_progress.get_style_context().add_class("sub-text")
        self.progressbar = Gtk.ProgressBar()
        self.progressbar.set_fraction(0.0)
        prog_box.pack_start(self.lbl_progress, False, False, 0)
        prog_box.pack_start(self.progressbar, False, False, 0)
        left_inset.pack_start(prog_box, False, False, 0)

        # Manual regama:// URI expander
        expander = Gtk.Expander(label="regama:// bağlantısı ile başlat")
        uri_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        uri_box.set_margin_top(6)
        self.entry_manual_uri = Gtk.Entry()
        self.entry_manual_uri.set_placeholder_text("regama://launch/...")
        btn_manual_go = Gtk.Button(label="Başlat")
        btn_manual_go.get_style_context().add_class("regama-btn-default")
        btn_manual_go.connect("clicked", self._on_launch_manual_uri)
        uri_box.pack_start(self.entry_manual_uri, True, True, 0)
        uri_box.pack_start(btn_manual_go, False, False, 0)
        expander.add(uri_box)
        left_inset.pack_start(expander, False, False, 0)

        # Action buttons row
        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        self.btn_open_site = Gtk.Button(label="Regama Sitesini Aç")
        self.btn_open_site.get_style_context().add_class("regama-btn-play")
        self.btn_open_site.connect("clicked", self._on_open_website)
        btn_row.pack_start(self.btn_open_site, True, True, 0)

        self.btn_install_update = Gtk.Button(label="Oyunu İndir")
        self.btn_install_update.get_style_context().add_class("regama-btn-green")
        self.btn_install_update.connect("clicked", self._on_install_or_update)
        btn_row.pack_start(self.btn_install_update, True, True, 0)

        self.btn_cancel = Gtk.Button(label="İptal")
        self.btn_cancel.get_style_context().add_class("regama-btn-danger")
        self.btn_cancel.connect("clicked", self._on_cancel_download)
        self.btn_cancel.set_no_show_all(True)
        self.btn_cancel.hide()
        btn_row.pack_start(self.btn_cancel, False, False, 0)

        left_inset.pack_start(btn_row, False, False, 0)

        hbox.pack_start(left_inset, True, True, 0)
        hbox.pack_end(
            self._make_mascot_column(
                "blockboy.png",
                "Oyunu oynamak için regama.xyz üzerinden bir haritaya tıklaman yeterli.",
                148,
                204,
            ),
            False,
            False,
            0,
        )
        return hbox

    def _make_mascot_column(self, filename: str, caption: str, max_w: int, max_h: int) -> Gtk.Widget:
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        col.set_size_request(164, -1)
        col.set_valign(Gtk.Align.CENTER)

        pb = _load_pixbuf(filename, max_w, max_h)
        if pb:
            img = Gtk.Image.new_from_pixbuf(pb)
            img.set_halign(Gtk.Align.CENTER)
            col.pack_start(img, False, False, 6)

        lbl = Gtk.Label(label=caption)
        lbl.set_justify(Gtk.Justification.CENTER)
        lbl.set_line_wrap(True)
        lbl.set_max_width_chars(20)
        lbl.get_style_context().add_class("sub-text")
        col.pack_start(lbl, False, False, 0)
        return col

    def _build_settings_tab(self) -> Gtk.Widget:
        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.get_style_context().add_class("regama-inset")

        # Runner selection
        h1 = Gtk.Label(label="Çalıştırıcı (Wine / Proton)")
        h1.set_xalign(0)
        h1.get_style_context().add_class("section-heading")
        box.pack_start(h1, False, False, 0)

        runner_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.combo_runner = Gtk.ComboBoxText()
        self.combo_runner.set_hexpand(True)
        self._populate_runner_combo()
        self.combo_runner.connect("changed", self._on_setting_changed)

        self.btn_install_proton_settings = Gtk.Button(label="GE-Proton İndir")
        self.btn_install_proton_settings.get_style_context().add_class("regama-btn-play")
        self.btn_install_proton_settings.connect("clicked", self._on_install_ge_proton)

        runner_row.pack_start(self.combo_runner, True, True, 0)
        runner_row.pack_end(self.btn_install_proton_settings, False, False, 0)
        box.pack_start(runner_row, False, False, 0)

        box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2)

        # General behavior
        h2 = Gtk.Label(label="Genel")
        h2.set_xalign(0)
        h2.get_style_context().add_class("section-heading")
        box.pack_start(h2, False, False, 0)

        self.chk_auto_update = Gtk.CheckButton(label="Başlatmadan önce güncellemeleri otomatik kontrol et")
        self.chk_auto_update.set_active(self.config.auto_update)
        self.chk_auto_update.connect("toggled", self._on_setting_changed)

        self.chk_close_sessions = Gtk.CheckButton(label="Yeni oturum açılırken çalışan eski Regama.exe süreçlerini kapat")
        self.chk_close_sessions.set_active(self.config.close_existing_sessions)
        self.chk_close_sessions.connect("toggled", self._on_setting_changed)

        self.chk_close_proto = Gtk.CheckButton(label="Tarayıcıdan (regama://) oyun başlatılınca pencereyi kapat")
        self.chk_close_proto.set_active(self.config.close_after_protocol_launch)
        self.chk_close_proto.connect("toggled", self._on_setting_changed)

        for chk in (self.chk_auto_update, self.chk_close_sessions, self.chk_close_proto):
            box.pack_start(chk, False, False, 0)

        box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2)

        # Maintenance
        h3 = Gtk.Label(label="Dosyalar ve Bakım")
        h3.set_xalign(0)
        h3.get_style_context().add_class("section-heading")
        box.pack_start(h3, False, False, 0)

        m_row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_proto = Gtk.Button(label="regama:// Protokolünü Onar")
        btn_proto.get_style_context().add_class("regama-btn-default")
        btn_proto.connect("clicked", self._on_install_protocol)

        btn_open_game = Gtk.Button(label="Oyun Klasörü")
        btn_open_game.get_style_context().add_class("regama-btn-default")
        btn_open_game.connect("clicked", lambda _w: _open_path_or_url(str(get_game_dir())))

        m_row1.pack_start(btn_proto, True, True, 0)
        m_row1.pack_start(btn_open_game, True, True, 0)
        box.pack_start(m_row1, False, False, 0)

        m_row2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_reset_prefix = Gtk.Button(label="Prefix'i Sıfırla")
        btn_reset_prefix.get_style_context().add_class("regama-btn-danger")
        btn_reset_prefix.connect("clicked", self._on_reset_prefix)

        btn_remove_game = Gtk.Button(label="Oyunu Kaldır")
        btn_remove_game.get_style_context().add_class("regama-btn-danger")
        btn_remove_game.connect("clicked", self._on_remove_game)

        m_row2.pack_start(btn_reset_prefix, True, True, 0)
        m_row2.pack_start(btn_remove_game, True, True, 0)
        box.pack_start(m_row2, False, False, 0)

        hbox.pack_start(box, True, True, 0)
        hbox.pack_end(
            self._make_mascot_column(
                "blockboy_settings.png",
                "Çalıştırıcı ve bakım ayarlarını buradan yönetebilirsin.",
                160,
                195,
            ),
            False,
            False,
            0,
        )
        return hbox

    def _build_logs_tab(self) -> Gtk.Widget:
        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)

        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        frame.get_style_context().add_class("regama-inset")

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl = Gtk.Label(label="Launcher ve Wine / Proton Çıktısı")
        lbl.set_xalign(0)
        lbl.get_style_context().add_class("section-heading")
        toolbar.pack_start(lbl, True, True, 0)

        btn_copy = Gtk.Button(label="Kopyala")
        btn_copy.get_style_context().add_class("regama-btn-default")
        btn_copy.connect("clicked", self._on_copy_logs)

        btn_clear = Gtk.Button(label="Temizle")
        btn_clear.get_style_context().add_class("regama-btn-default")
        btn_clear.connect("clicked", lambda _w: self.logs.clear())

        btn_dir = Gtk.Button(label="Log Klasörü")
        btn_dir.get_style_context().add_class("regama-btn-default")
        btn_dir.connect("clicked", lambda _w: _open_path_or_url(str(get_logs_dir())))

        toolbar.pack_end(btn_dir, False, False, 0)
        toolbar.pack_end(btn_clear, False, False, 0)
        toolbar.pack_end(btn_copy, False, False, 0)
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
        hbox.pack_end(
            self._make_mascot_column(
                "blockboy_logs.png",
                "Bir sorun olursa kayıtları kopyalayıp inceleyebilirsin.",
                148,
                210,
            ),
            False,
            False,
            0,
        )
        return hbox

    # ------------------------------------------------------------ Actions --

    def _populate_runner_combo(self) -> None:
        self.combo_runner.remove_all()
        self.combo_runner.append("auto", "Otomatik (Önerilen)")
        for r in self.runners:
            self.combo_runner.append(r.id, r.label)
        if not self.combo_runner.set_active_id(self.config.runner_id):
            self.combo_runner.set_active_id("auto")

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
        self.lbl_top_version.set_text(f"Linux Launcher v{__version__}")

        ctx = self.lbl_game_status.get_style_context()
        for c in ("status-ok", "status-warn", "status-err"):
            ctx.remove_class(c)

        if installed_ver and latest_ver:
            if installed_ver == latest_ver:
                self.lbl_game_status.set_text(f"v{installed_ver} (Güncel)")
                ctx.add_class("status-ok")
                self.btn_install_update.set_label("Yeniden Kur / Doğrula")
            else:
                self.lbl_game_status.set_text(f"v{installed_ver} -> v{latest_ver} mevcut")
                ctx.add_class("status-warn")
                self.btn_install_update.set_label(f"Güncelle (v{latest_ver})")
        elif installed_ver:
            self.lbl_game_status.set_text(f"v{installed_ver}")
            ctx.add_class("status-ok")
            self.btn_install_update.set_label("Güncellemeyi Kontrol Et")
        elif latest_ver:
            self.lbl_game_status.set_text(f"Kurulu değil (En son: v{latest_ver})")
            ctx.add_class("status-warn")
            self.btn_install_update.set_label(f"Oyunu İndir (v{latest_ver})")
        else:
            self.lbl_game_status.set_text("Kurulu değil")
            ctx.add_class("status-warn")
            self.btn_install_update.set_label("Oyunu İndir")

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
                self.lbl_runner_status.set_text(f"{r.label} (GE-Proton kurulu değil)")
                rctx.add_class("status-warn")
                self.btn_install_proton_home.show()
        except Exception:
            self.lbl_runner_status.set_text("GE-Proton / Wine bulunamadı")
            rctx.add_class("status-err")
            self.btn_install_proton_home.show()

        if self._proton_up_to_date and ge_found:
            self.btn_install_proton_settings.set_label("GE-Proton Güncel")
            self.btn_install_proton_settings.set_sensitive(False)
        else:
            self.btn_install_proton_settings.set_label(
                "GE-Proton Güncelle" if ge_found else "GE-Proton İndir"
            )
            self.btn_install_proton_settings.set_sensitive(not self._busy)

        ok, detail = check_protocol_registration()
        pctx = self.lbl_proto_status.get_style_context()
        for c in ("status-ok", "status-warn"):
            pctx.remove_class(c)
        self.lbl_proto_status.set_text(detail)
        pctx.add_class("status-ok" if ok else "status-warn")
        self.btn_fix_proto.set_label("Onar" if ok else "Kaydet")

    def _on_setting_changed(self, _widget: Gtk.Widget) -> None:
        self.config.runner_id = self.combo_runner.get_active_id() or "auto"
        self.config.auto_update = self.chk_auto_update.get_active()
        self.config.close_existing_sessions = self.chk_close_sessions.get_active()
        self.config.close_after_protocol_launch = self.chk_close_proto.get_active()
        self.config.save()
        self._refresh_status_labels()

    def _check_updates_async(self, then_launch_uri: Optional[str] = None) -> None:
        def _worker() -> None:
            self.logs.log("En son sürüm bilgisi alınıyor...")
            self._set_progress(0.15, "Sürüm kontrol ediliyor...")
            try:
                info = fetch_latest_version(self.config.website_url, prefer_ipv4=self.config.prefer_ipv4)
                self.latest_info = info
                self.logs.log(f"En son oyun sürümü: v{info.game_version}")
            except Exception as e:
                self.logs.log(f"Sürüm kontrolü başarısız: {e}")
                GLib.idle_add(self._refresh_status_labels)
                self._set_progress(0.0, f"Sunucuya ulaşılamadı: {e}")
                if then_launch_uri and is_game_installed():
                    self._launch_with_uri_worker(then_launch_uri)
                return

            GLib.idle_add(self._refresh_status_labels)

            # Quietly check if system already has the latest GE-Proton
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
                    self.logs.log("Her şey güncel.")
                    self._set_progress(1.0, "Oyun güncel ve oynamaya hazır.")
                else:
                    self._set_progress(0.0, f"v{self.latest_info.game_version} indirilmeye hazır.")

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
            self.logs.log(f"Kurulum hatası: {e}")
            self._set_progress(0.0, f"Hata: {e}")
            GLib.idle_add(self._show_error, "Kurulum Hatası", str(e))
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
                        "GE-Proton Zaten Güncel",
                        f"En son sürüm ({result.tag}) sisteminde zaten kurulu:\n{result.path}",
                    )
                else:
                    self._show_info(
                        "GE-Proton Kuruldu",
                        f"{result.path.name} başarıyla kuruldu ve aktif çalıştırıcı olarak ayarlandı.",
                    )
                return False

            GLib.idle_add(_after_install)
        except Exception as e:
            self.logs.log(f"GE-Proton kurulum hatası: {e}")
            self._set_progress(0.0, f"GE-Proton hatası: {e}")
            GLib.idle_add(self._show_error, "GE-Proton İndirilemedi", str(e))
        finally:
            GLib.idle_add(self._set_busy, False, False)
            GLib.idle_add(self._refresh_status_labels)

    def _on_cancel_download(self, _btn: Gtk.Button) -> None:
        self._cancel_requested = True
        self.logs.log("İndirme iptal ediliyor...")

    def _on_open_website(self, _btn: Gtk.Button) -> None:
        ok, _ = check_protocol_registration()
        if not ok:
            try:
                install_desktop_integration()
                self.logs.log("regama:// protokolü kaydedildi.")
                self._refresh_status_labels()
            except Exception as e:
                self.logs.log(f"Protokol kaydı uyarısı: {e}")
        self.logs.log(f"Tarayıcıda açılıyor: {self.config.website_url}")
        _open_path_or_url(self.config.website_url)

    def _on_launch_manual_uri(self, _btn: Gtk.Button) -> None:
        uri = self.entry_manual_uri.get_text().strip()
        if not is_regama_launch_uri(uri):
            self._show_error("Geçersiz Bağlantı", "Bağlantı 'regama://launch/' ile başlamalıdır.")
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
                self.logs.log("Oturum bağlantısı çözümleniyor...")
                launch_arg = build_game_launch_arg(uri, website_url=self.config.website_url)
            self._set_progress(1.0, "Regama başlatılıyor...")
            launch_game(self.config, launch_arg=launch_arg, on_log=self.logs.log)
            self.logs.log("Regama başlatıldı.")
            self._set_progress(1.0, "Regama çalışıyor.")
            if uri and self._initial_uri and self.config.close_after_protocol_launch:
                GLib.timeout_add(1600, self._quit_cleanly)
        except Exception as e:
            self.logs.log(f"Başlatma hatası: {e}")
            self._set_progress(0.0, f"Başlatma hatası: {e}")
            GLib.idle_add(self._show_error, "Oyun Başlatılamadı", str(e))

    def _on_install_protocol(self, _btn: Gtk.Button) -> None:
        try:
            path, note = install_desktop_integration()
            self.logs.log(f"Protokol kaydedildi: {path} ({note})")
            self._refresh_status_labels()
            self._show_info("Protokol Kaydedildi", f"regama:// protokolü başarıyla kaydedildi.\n({note})")
        except Exception as e:
            self.logs.log(f"Protokol kayıt hatası: {e}")
            self._show_error("Protokol Hatası", str(e))

    def _on_reset_prefix(self, _btn: Gtk.Button) -> None:
        if not self._confirm(
            "Prefix'i Sıfırla",
            f"Wine/Proton prefix klasörü silinecek:\n{get_prefix_dir()}\n\nDevam etmek istiyor musunuz?",
        ):
            return
        shutil.rmtree(get_prefix_dir(), ignore_errors=True)
        get_prefix_dir().mkdir(parents=True, exist_ok=True)
        self.logs.log("Wine/Proton prefix sıfırlandı.")
        self._show_info("Tamamlandı", "Wine/Proton prefix sıfırlandı.")

    def _on_remove_game(self, _btn: Gtk.Button) -> None:
        if not self._confirm(
            "Oyunu Kaldır",
            f"Oyun dosyaları silinecek:\n{get_game_dir()}\n\nDevam etmek istiyor musunuz?",
        ):
            return
        shutil.rmtree(get_game_dir(), ignore_errors=True)
        get_game_dir().mkdir(parents=True, exist_ok=True)
        self.logs.log("Oyun dosyaları kaldırıldı.")
        self._refresh_status_labels()

    def _on_copy_logs(self, _btn: Gtk.Button) -> None:
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_text(self.logs.get_all_text(), -1)
        self.logs.log("Kayıtlar panoya kopyalandı.")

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
        Gtk.main_quit()
        return False

    def _on_close(self, _widget: Gtk.Widget, _event: Gdk.Event) -> bool:
        w, h = self.get_size()
        self.config.window_width = w
        self.config.window_height = h
        self.config.save()
        Gtk.main_quit()
        return False


class ProtocolSplashWindow(Gtk.Window):
    """
    1:1 faithful compact Regama splash window shown when launched from the browser
    via regama://launch/<token>.
    """

    def __init__(self, uri: str) -> None:
        super().__init__(title=APP_NAME)
        self.uri = uri
        self.config = LauncherConfig.load()
        self.logs = LogSink()
        self._switched_to_full = False

        self.get_style_context().add_class("regama-window")
        self.set_default_size(640, 420)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_wmclass("regama-launcher", "regama-launcher")

        icon_pb = _load_pixbuf("icon.png", 48, 48)
        if icon_pb:
            self.set_icon(icon_pb)

        self._build_ui()
        self.connect("delete-event", lambda _w, _e: (Gtk.main_quit(), False)[1])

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
        self.lbl_status = Gtk.Label(label="Hazırlanıyor...")
        self.lbl_status.set_xalign(0)
        self.lbl_status.get_style_context().add_class("sub-text")
        bottom.pack_start(self.lbl_status, True, True, 0)

        btn_full = Gtk.Button(label="Ayarlar")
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

    def _open_full_ui(self, _btn: Gtk.Button) -> None:
        self._switched_to_full = True
        win = RegamaLauncherWindow(initial_uri=None)
        win.show_all()
        self.hide()

    def _run_protocol_flow(self) -> None:
        try:
            self.logs.log("Başlatılıyor...")
            self._set_status(0.15, "Sürüm kontrol ediliyor...")

            latest = None
            try:
                self.logs.log("En son sürüm bilgisi alınıyor...")
                latest = fetch_latest_version(self.config.website_url, prefer_ipv4=self.config.prefer_ipv4)
                self.logs.log(f"En son sürüm: v{latest.game_version}")
            except Exception as e:
                self.logs.log(f"Sürüm kontrolü atlandı: {e}")

            installed_ver = get_installed_game_version()
            if latest and ((not is_game_installed()) or (self.config.auto_update and installed_ver != latest.game_version)):
                self.logs.log(f"Oyun güncelleniyor (v{latest.game_version})...")
                install_or_update_game(
                    latest,
                    prefer_ipv4=self.config.prefer_ipv4,
                    on_progress=self._set_status,
                    on_log=self.logs.log,
                )
            elif not is_game_installed():
                raise RuntimeError("Oyun kurulu değil ve sunucudan indirilemedi.")
            else:
                self.logs.log("Oyun güncel.")

            if not detect_runners():
                self.logs.log("Sistemde GE-Proton veya Wine bulunamadı, GE-Proton indiriliyor...")
                download_and_install_ge_proton(
                    on_progress=self._set_status,
                    on_log=self.logs.log,
                )

            self._set_status(0.95, "Regama başlatılıyor...")
            self.logs.log("Regama başlatılıyor...")
            launch_arg = build_game_launch_arg(self.uri, website_url=self.config.website_url)
            launch_game(self.config, launch_arg=launch_arg, on_log=self.logs.log)
            self._set_status(1.0, "Regama başlatıldı.")

            if self.config.close_after_protocol_launch:
                GLib.timeout_add(1600, self._auto_close)
        except Exception as e:
            self.logs.log(f"Hata: {e}")
            self._set_status(0.0, f"Hata: {e}")

    def _auto_close(self) -> bool:
        if not self._switched_to_full:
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
