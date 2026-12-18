# Regama Linux Launcher

**Языки:** [English](../README.md) | [Türkçe](README.tr.md) | [Español](README.es.md) | [Polski](README.pl.md) | **Русский**

Нативный лаунчер для Linux (GTK 3) для игры [Regama](https://regama.xyz/) (KoGaMa Revive).

Полностью повторяет логику официального Windows-лаунчера `RegamaLauncher.exe`: скачивает и обновляет игру, перехватывает ссылки протокола `regama://launch/...` из браузера и запускает игру через **GE-Proton (`umu-run` / Proton)** или **Wine**.

> **Примечание:** Это неофициальный Linux-лаунчер от сообщества для проекта Regama.

---

## Скриншоты

| Лаунчер | Настройки | Логи |
| :---: | :---: | :---: |
| ![Лаунчер](screenshots/home.png) | ![Настройки](screenshots/settings.png) | ![Логи](screenshots/logs.png) |

---

## Возможности

- **Автоматическая загрузка и обновления:** Скачивает последнюю версию `Regama.zip` с `https://regama.xyz/downloads/latest` и устанавливает в `~/.local/share/regama/Game`.
- **Протокол браузера (`regama://`):** При нажатии **Play** на любой карте на [regama.xyz](https://regama.xyz/) перехватывает `regama://launch/<token>` и автоматически запускает игровую сессию.
- **Умный поиск раннеров:** Автоматически находит `umu-run + GE-Proton`, Steam Proton и системный `Wine`.
- **Установка GE-Proton в один клик:** Если GE-Proton не установлен (или устарел), скачивает последний релиз с GitHub (`GloriousEggroll/proton-ge-custom`) в `~/.local/share/regama/runners/`. Пропускает загрузку, если актуальный GE-Proton уже есть в системе.
- **Мультиязычный интерфейс:** Поддержка **Русского, English, Türkçe, Español и Polski** (автоопределение языка системы или переключение в Настройках).
- **Discord Rich Presence (RPC):** Нативная поддержка Linux IPC (Discord, Flatpak/Snap Discord, Vesktop/arRPC) с отображением статуса игры и времени сессии, включается/выключается в Настройках.
- **Изолированный префикс и обслуживание:** Отдельный префикс Wine/Proton (`~/.local/share/regama/prefix`), починка протокола, сброс префикса и просмотр логов в реальном времени.

---

## Требования

- **Python 3**, **PyGObject (GTK 3)**, **requests** и **xdg-utils**
- **GE-Proton** (можно скачать прямо из лаунчера) или **Wine** *(опционально рекомендуется `umu-launcher`)*

### Установка зависимостей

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

## Установка

```bash
git clone https://github.com/M3R710/regama-linux.git
cd regama-linux
chmod +x install.sh
./install.sh
```

Скрипт `install.sh`:
1. Создаст символическую ссылку `~/.local/bin/regama-launcher`.
2. Установит ярлык `~/.local/share/applications/regama-launcher.desktop`.
3. Зарегистрирует обработчик протокола `regama://` через `xdg-mime`.

---

## Использование

- **Из меню приложений:** `Regama Launcher`
- **Из терминала:**
  ```bash
  regama-launcher                   # Открыть интерфейс
  regama-launcher --check           # Показать версию игры, раннеры и статус протокола
  regama-launcher --update          # Скачать / обновить игру без GUI
  regama-launcher --install-proton  # Скачать последний GE-Proton (пропустит, если актуален)
  ```
- **Из браузера:** Нажмите Play на любой игре на [regama.xyz](https://regama.xyz/) и разрешите браузеру открыть `Regama Launcher`.

---

## Удаление

```bash
./uninstall.sh          # Удалит ярлык и регистрацию протокола regama://
./uninstall.sh --purge  # Удалит всё: файлы игры, префикс, скачанные раннеры и настройки
```

---

## Лицензия

Распространяется по лицензии [MIT](../LICENSE).
