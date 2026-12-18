# Regama Linux Launcher

**Idiomas:** [English](../README.md) | [Türkçe](README.tr.md) | **Español** | [Polski](README.pl.md) | [Русский](README.ru.md)

Iniciador nativo de Linux (GTK 3) para [Regama](https://regama.xyz/) (KoGaMa Revive).

Funciona exactamente igual que el `RegamaLauncher.exe` oficial de Windows: descarga y actualiza el juego, captura los enlaces del protocolo `regama://launch/...` desde el navegador y ejecuta el juego con **GE-Proton (`umu-run` / Proton)** o **Wine**.

> **Nota:** Este es un iniciador comunitario no oficial de Regama para Linux.

---

## Capturas de pantalla

| Iniciador | Ajustes | Registros |
| :---: | :---: | :---: |
| ![Iniciador](screenshots/home.png) | ![Ajustes](screenshots/settings.png) | ![Registros](screenshots/logs.png) |

---

## Características

- **Descarga y actualizaciones automáticas:** Obtiene la última versión de `Regama.zip` desde `https://regama.xyz/downloads/latest` y la instala en `~/.local/share/regama/Game`.
- **Protocolo del navegador (`regama://`):** Al hacer clic en **Play** en cualquier mapa de [regama.xyz](https://regama.xyz/), captura `regama://launch/<token>` e inicia la sesión automáticamente.
- **Detección inteligente de ejecutores:** Detecta automáticamente `umu-run + GE-Proton`, Proton de Steam y `Wine` del sistema.
- **Instalador de GE-Proton en un clic:** Si GE-Proton no está instalado (o está desactualizado), descarga la última versión desde GitHub (`GloriousEggroll/proton-ge-custom`) en `~/.local/share/regama/runners/`. Omite la descarga si ya tienes la última versión instalada.
- **Interfaz multilingüe:** Soporte integrado para **Español, English, Türkçe, Polski y Русский** (detecta el idioma del sistema o se puede cambiar en Ajustes).
- **Discord Rich Presence (RPC):** Soporte nativo por IPC en Linux (Discord, Flatpak/Snap Discord, Vesktop/arRPC) mostrando tu estado y tiempo de juego en vivo, activable desde Ajustes.
- **Prefix aislado y mantenimiento:** Prefix dedicado de Wine/Proton (`~/.local/share/regama/prefix`), reparación del protocolo, restablecimiento de prefix y registros en vivo.

---

## Requisitos

- **Python 3**, **PyGObject (GTK 3)**, **requests** y **xdg-utils**
- **GE-Proton** (descargable desde el propio iniciador) o **Wine** *(opcional: se recomienda `umu-launcher`)*

### Instalación de dependencias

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

## Instalación

```bash
git clone https://github.com/M3R710/regama-linux.git
cd regama-linux
chmod +x install.sh
./install.sh
```

`install.sh` realizará lo siguiente:
1. Crea el enlace simbólico `~/.local/bin/regama-launcher`.
2. Instala `~/.local/share/applications/regama-launcher.desktop`.
3. Registra el protocolo `regama://` con `xdg-mime`.

---

## Uso

- **Desde el menú de aplicaciones:** `Regama Launcher`
- **Desde la terminal:**
  ```bash
  regama-launcher                   # Abre la interfaz gráfica
  regama-launcher --check           # Muestra versión del juego, ejecutores y estado del protocolo
  regama-launcher --update          # Descarga o actualiza el juego sin abrir la ventana
  regama-launcher --install-proton  # Instala el último GE-Proton (se omite si ya está al día)
  ```
- **Desde el navegador:** Haz clic en Jugar en [regama.xyz](https://regama.xyz/) y permite que el navegador abra `Regama Launcher`.

---

## Desinstalación

```bash
./uninstall.sh          # Elimina el acceso directo y el registro del protocolo regama://
./uninstall.sh --purge  # Elimina todo: juego, prefix, ejecutores descargados y configuración
```

---

## Licencia

Distribuido bajo la [Licencia MIT](../LICENSE).
