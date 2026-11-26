# regama-linux

Linux `regama://` URL protocol handler for playing [ReGaMa](https://regama.xyz) when the Windows launcher is installed through **Lutris**, **Proton / umu-run**, or **Wine**.

## Why is this needed?

When you open a game on `https://regama.xyz/games/play/<id>`, the website passes your session token to the standalone client using a custom URI scheme:

```text
regama://launch/<base64-token>
```

On Linux, installing `RegamaLauncher.exe` inside a Lutris / Wine / Proton prefix only registers `regama://` inside the Wine registry (`user.reg`). Your Linux browser does not know how to forward `regama://` links into the Wine prefix, and starting `RegamaLauncher.exe` directly from Lutris without a token fails with:

```text
IndexOutOfRangeException: Index was outside the bounds of the array.
  at MVGameController.InitStandAlone (System.Boolean developmentMode)
```

`regama-linux` registers a native XDG desktop protocol handler (`x-scheme-handler/regama`) that forwards `regama://` links from your browser straight into `RegamaLauncher.exe` inside your Wine/Proton prefix.

## Requirements

- ReGaMa installed in a Lutris / Wine / Proton prefix (so `RegamaLauncher.exe` exists under `drive_c/users/<user>/AppData/Local/Regama/Launcher/`)
- Either **Lutris (`umu-run` + GE-Proton)** or **Wine**
- `xdg-utils` (`xdg-mime`) and `desktop-file-utils` (`update-desktop-database`)

## Installation

```bash
git clone https://github.com/M3R710/regama-linux.git
cd regama-linux
./install.sh
```

The handler automatically detects:
1. Your Lutris Wine prefix (by inspecting `~/.local/share/lutris/games/*.yml` and common paths such as `~/Games/regama`, `~/Games/kogama`, and `~/.wine`)
2. `RegamaLauncher.exe` inside the prefix
3. `umu-run` + the newest `GE-Proton*` in `~/.local/share/Steam/compatibilitytools.d` (falling back to system `wine`)

### Customizing paths

You can pass explicit paths during installation:

```bash
./install.sh --prefix "$HOME/Games/kogama" --proton "$HOME/.local/share/Steam/compatibilitytools.d/GE-Proton11-14-x86_64"
```

Or edit `~/.config/regama-linux/config.env` later (see [`config.env.example`](config.env.example)).

## Usage

1. Log in to [regama.xyz](https://regama.xyz) in your browser.
2. Open any game page (for example `https://regama.xyz/games/play/5499`).
3. When your browser prompts to open the `regama://` link with **ReGaMa Launcher**, approve it (you can check "Always allow").

Works with native browsers as well as sandboxed browsers (such as **Snap Firefox** or Flatpak browsers) through `xdg-desktop-portal`.

## Troubleshooting

- **Handler log:** `~/.local/state/regama-linux/launcher.log` (session tokens are not printed to this log)
- **Unity game log:** `<WINEPREFIX>/drive_c/users/steamuser/AppData/LocalLow/Regama/Regama/Player.log`
- **Verify MIME registration:**
  ```bash
  xdg-mime query default x-scheme-handler/regama
  # Expected: regama-launcher.desktop
  ```

## Uninstall

```bash
./uninstall.sh
# Or also remove config and logs:
./uninstall.sh --purge
```

## License

[MIT](LICENSE)
