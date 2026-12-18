# Regama Linux Launcher

**Języki:** [English](../README.md) | [Türkçe](README.tr.md) | [Español](README.es.md) | **Polski** | [Русский](README.ru.md)

Natywny launcher dla systemu Linux (GTK 3) do gry [Regama](https://regama.xyz/) (KoGaMa Revive).

Działa w pełni zgodnie z oficjalnym `RegamaLauncher.exe` dla Windows: pobiera i aktualizuje grę, obsługuje linki przeglądarkowe `regama://launch/...` i uruchamia grę przez **GE-Proton (`umu-run` / Proton)** lub **Wine**.

> **Uwaga:** Jest to nieoficjalny, społecznościowy launcher gry Regama dla systemu Linux.

---

## Zrzuty ekranu

| Launcher | Ustawienia | Logi |
| :---: | :---: | :---: |
| ![Launcher](screenshots/home.png) | ![Ustawienia](screenshots/settings.png) | ![Logi](screenshots/logs.png) |

---

## Funkcje

- **Automatyczne pobieranie i aktualizacje:** Pobiera najnowszą wersję `Regama.zip` z `https://regama.xyz/downloads/latest` i instaluje ją w `~/.local/share/regama/Game`.
- **Obsługa protokołu `regama://`:** Kliknięcie **Play** na dowolnej mapie na [regama.xyz](https://regama.xyz/) przechwytuje link `regama://launch/<token>` i automatycznie uruchamia sesję gry.
- **Wykrywanie środowisk:** Automatycznie wykrywa `umu-run + GE-Proton`, Proton ze Steama oraz systemowe `Wine`.
- **Instalator GE-Proton jednym kliknięciem:** Jeśli nie masz GE-Proton (lub masz starszą wersję), pobiera najnowsze wydanie z GitHuba (`GloriousEggroll/proton-ge-custom`) do `~/.local/share/regama/runners/`. Pomija pobieranie, jeśli najnowszy GE-Proton jest już zainstalowany w systemie.
- **Wielojęzyczny interfejs:** Wbudowana obsługa języków **Polski, English, Türkçe, Español i Русский** (automatyczne wykrywanie języka systemu lub zmiana w Ustawieniach).
- **Discord Rich Presence (RPC):** Natywna obsługa Linux IPC (Discord, Flatpak/Snap Discord, Vesktop/arRPC) pokazująca status gry i czas rozgrywki na żywo, z przełącznikiem w Ustawieniach.
- **Izolowany prefix i konserwacja:** Osobny prefix Wine/Proton (`~/.local/share/regama/prefix`), naprawa protokołu, reset prefixu i podgląd logów na żywo.

---

## Wymagania

- **Python 3**, **PyGObject (GTK 3)**, **requests** oraz **xdg-utils**
- **GE-Proton** (można pobrać z poziomu launchera) lub **Wine** *(opcjonalnie zalecane `umu-launcher`)*

### Instalacja zależności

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

## Instalacja

```bash
git clone https://github.com/M3R710/regama-linux.git
cd regama-linux
chmod +x install.sh
./install.sh
```

Skrypt `install.sh`:
1. Tworzy dowiązanie `~/.local/bin/regama-launcher`.
2. Instaluje skrót `~/.local/share/applications/regama-launcher.desktop`.
3. Rejestruje obsługę protokołu `regama://` przez `xdg-mime`.

---

## Użycie

- **Z menu aplikacji:** `Regama Launcher`
- **Z terminala:**
  ```bash
  regama-launcher                   # Otwiera interfejs graficzny
  regama-launcher --check           # Wyświetla wersję gry, wykryte środowiska i stan protokołu
  regama-launcher --update          # Pobiera / aktualizuje grę bez otwierania okna
  regama-launcher --install-proton  # Instaluje najnowszy GE-Proton (pomija, jeśli aktualny)
  ```
- **Z przeglądarki:** Kliknij Graj na [regama.xyz](https://regama.xyz/) i zezwól przeglądarce na otwarcie `Regama Launcher`.

---

## Odinstalowanie

```bash
./uninstall.sh          # Usuwa skrót i rejestrację protokołu regama://
./uninstall.sh --purge  # Usuwa wszystko: pliki gry, prefix, pobrane środowiska i ustawienia
```

---

## Licencja

Projekt udostępniany na licencji [MIT](../LICENSE).
