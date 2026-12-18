# Regama Linux Launcher

**Languages:** **English** | [Türkçe](docs/README.tr.md) | [Español](docs/README.es.md) | [Polski](docs/README.pl.md) | [Русский](docs/README.ru.md)

Native Linux (GTK 3) launcher for [Regama](https://regama.xyz/) (KoGaMa Revive).

Implements the same workflow as the official Windows `RegamaLauncher.exe`: downloads and updates the game, handles `regama://launch/...` browser protocol links, and launches the game with **GE-Proton (`umu-run` / Proton)** or **Wine**.

> **Note:** This is an unofficial community-made Linux launcher for Regama.

---

## Screenshots

| Launcher | Settings | Logs |
| :---: | :---: | :---: |
| ![Launcher](docs/screenshots/home.png) | ![Settings](docs/screenshots/settings.png) | ![Logs](docs/screenshots/logs.png) |

---

## Features

- **Automatic Download & Updates:** Fetches the latest `Regama.zip` from `https://regama.xyz/downloads/latest` and installs it to `~/.local/share/regama/Game`.
- **Browser Protocol (`regama://`):** Clicking **Play** on any game at [regama.xyz](https://regama.xyz/) triggers `regama://launch/<token>` and starts the game automatically.
- **Smart Runner Detection:** Automatically detects `umu-run + GE-Proton`, Steam Proton, and system `Wine`.
- **One-Click GE-Proton Installer:** If GE-Proton is not installed (or outdated), downloads the latest release from GitHub (`GloriousEggroll/proton-ge-custom`) into `~/.local/share/regama/runners/`. Skips downloading if the latest GE-Proton is already installed on your system.
- **Multilingual UI:** Built-in support for **English, Türkçe, Español, Polski, and Русский** (auto-detects your system language or switch anytime in Settings).
- **Discord Rich Presence (RPC):** Native Linux IPC support (Discord, Flatpak/Snap Discord, Vesktop/arRPC) showing your live Regama status & elapsed playtime, with a toggle in Settings.
- **Isolated Prefix & Maintenance:** Dedicated Wine/Proton prefix (`~/.local/share/regama/prefix`), protocol repair, prefix reset, and live logs.

---

## Requirements

- **Python 3**, **PyGObject (GTK 3)**, **requests**, and **xdg-utils**
- **GE-Proton** (can be downloaded from inside the launcher) or **Wine** *(optional: `umu-launcher` recommended)*

### Install Dependencies

**Ubuntu / Debian / Mint:**
```bash
sudo apt install python3 python3-gi gir1.2-gtk-3.0 python3-requests xdg-utils
```

**Arch Linux / Manjaro:**
```bash
sudo pacman -S python python-gobject gtk3 python-requests xdg-utils
```

**Fedora:**
```bash
sudo dnf install python3 python3-gobject gtk3 python3-requests xdg-utils
```

---

## Installation

```bash
git clone https://github.com/M3R710/regama-linux.git
cd regama-linux
chmod +x install.sh
./install.sh
```

`install.sh` will:
1. Symlink `~/.local/bin/regama-launcher`.
2. Install `~/.local/share/applications/regama-launcher.desktop`.
3. Register the `regama://` URI handler via `xdg-mime`.

---

## Usage

- **From application menu:** `Regama Launcher`
- **From terminal:**
  ```bash
  regama-launcher                   # Open the GUI
  regama-launcher --check           # Show game version, runners, and protocol status
  regama-launcher --update          # Download / update the game headlessly
  regama-launcher --install-proton  # Install latest GE-Proton (skips if already up to date)
  ```
- **From browser:** Click Play on any game at [regama.xyz](https://regama.xyz/) and allow your browser to open `Regama Launcher`.

---

## Uninstall

```bash
./uninstall.sh          # Remove desktop shortcut and regama:// protocol registration
./uninstall.sh --purge  # Remove everything including game files, prefix, runners, and config
```

---

## License

Licensed under the [MIT License](LICENSE).
