# Regama Linux Launcher

**Diller:** [English](../README.md) | **Türkçe** | [Español](README.es.md) | [Polski](README.pl.md) | [Русский](README.ru.md)

[Regama](https://regama.xyz/) (KoGaMa Revive) için geliştirilmiş yerel Linux (GTK 3) başlatıcısı.

Resmi Windows `RegamaLauncher.exe` ile uyumlu şekilde çalışır: oyunu indirip günceller, tarayıcıdan gelen `regama://launch/...` bağlantılarını yakalar ve **GE-Proton (`umu-run` / Proton)** veya **Wine** ile oyunu başlatır.

> **Not:** Bu proje topluluk tarafından geliştirilmiş resmi olmayan bir Linux başlatıcısıdır.

---

## Ekran Görüntüleri

| Başlatıcı | Ayarlar | Kayıtlar |
| :---: | :---: | :---: |
| ![Başlatıcı](screenshots/home.png) | ![Ayarlar](screenshots/settings.png) | ![Kayıtlar](screenshots/logs.png) |

---

## Özellikler

- **Otomatik İndirme ve Güncelleme:** `https://regama.xyz/downloads/latest` üzerinden en son `Regama.zip` sürümünü indirip `~/.local/share/regama/Game` altına kurar.
- **Tarayıcı Protokolü (`regama://`):** [regama.xyz](https://regama.xyz/) üzerinden bir haritada **Play** dediğinizde gelen `regama://launch/<token>` bağlantısını yakalar ve oyunu doğrudan oturumla başlatır.
- **Akıllı Çalıştırıcı Algılama:** Sistemdeki `umu-run + GE-Proton`, Steam Proton ve `Wine` kurulumlarını otomatik algılar.
- **Tek Tıkla GE-Proton Kurulumu:** Sistemde GE-Proton yoksa (veya güncel değilse) GitHub (`GloriousEggroll/proton-ge-custom`) üzerinden otomatik indirip `~/.local/share/regama/runners/` altına kurar. Güncel GE-Proton sistemde zaten varsa yeniden indirmez.
- **Çoklu Dil Desteği:** **Türkçe, English, Español, Polski ve Русский** dillerini destekler (sistem dilini otomatik algılar veya Ayarlar'dan anında değiştirilebilir).
- **Discord Rich Presence (RPC):** Yerel Discord, Flatpak/Snap Discord ve Vesktop (`arRPC`) ile ek kütüphane gerektirmeden çalışır; launcher ve oyun durumunu canlı süre sayacıyla gösterir (Ayarlar'dan açılıp kapatılabilir).
- **İzole Prefix & Bakım:** Oyun için ayrı Wine/Proton prefix'i (`~/.local/share/regama/prefix`), protokol onarma, prefix sıfırlama ve canlı kayıt (log) görüntüleme.

---

## Gereksinimler

- **Python 3**, **PyGObject (GTK 3)**, **requests** ve **xdg-utils**
- **GE-Proton** (launcher içinden indirilebilir) veya **Wine** *(isteğe bağlı olarak `umu-launcher` önerilir)*

### Dağıtıma Göre Paket Kurulumu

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

## Kurulum

```bash
git clone https://github.com/M3R710/regama-linux.git
cd regama-linux
chmod +x install.sh
./install.sh
```

`install.sh` betiği:
1. `~/.local/bin/regama-launcher` bağlantısını oluşturur.
2. `~/.local/share/applications/regama-launcher.desktop` uygulama kısayolunu ekler.
3. `xdg-mime` ile `regama://` protokolünü bu başlatıcıya bağlar.

---

## Kullanım

- **Uygulama menüsünden:** `Regama Launcher`
- **Terminalden:**
  ```bash
  regama-launcher                   # Arayüzü açar
  regama-launcher --check           # Sistem, oyun sürümü, runner ve protokol durumunu gösterir
  regama-launcher --update          # Arayüz açmadan oyunu indirir / günceller
  regama-launcher --install-proton  # En son GE-Proton sürümünü indirir (zaten güncelse atlar)
  ```
- **Tarayıcıdan oynama:** [regama.xyz](https://regama.xyz/) üzerinden bir oyuna tıkladığınızda tarayıcı `regama://` bağlantısını otomatik olarak launcher'a yönlendirir.

---

## Kaldırma

```bash
./uninstall.sh          # Kısayol ve regama:// protokol kaydını kaldırır
./uninstall.sh --purge  # Oyun dosyaları, prefix, indirilen runner ve ayarlar dahil her şeyi siler
```

---

## Lisans

Bu proje [MIT Lisansı](../LICENSE) ile lisanslanmıştır.
