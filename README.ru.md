# Hyprland + Waybar dotfiles

[English](README.md) | **Русский**

Мой рабочий стол на CachyOS / Arch: Hyprland (конфиг на Lua) с панелью Waybar, своими окнами на Python + GTK и экраном входа в том же стиле.

![panel](screenshots/panel.png)

## Возможности

- Справка по горячим клавишам: нажми `Win + /`.
- Календарь: клик по времени на панели.
- Центр управления: Wi-Fi (iwd), Bluetooth, яркость монитора (DDC/CI) и громкость.
- Меню питания и окно с нагрузкой системы.
- Палитра акцентного цвета (ПКМ по аватарке); цвет хранится в `~/.config/waybar/accent.json`.
- Управление музыкой из браузера через playerctl.
- Аудиовизуализатор в панели (cava).
- Уведомления (mako) в стиле панели.
- Тема лаунчера (wofi).
- Тема экрана входа SDDM (см. ниже).

## Требования

- Arch Linux или CachyOS (установщик использует `pacman`)
- Hyprland 0.55 или новее: конфиг написан на Lua (`hyprland.lua`)
- Конфиг сделан под одну машину, поэтому сверь его со своим железом: два монитора `eDP-1` (ноутбук, слева) и `HDMI-A-1` (справа, панель показывается на нём), Wi-Fi через `iwd`, яркость внешнего монитора по DDC/CI, видеокарта NVIDIA.

## Установка

```bash
git clone https://github.com/Gelepik/hyprland-dotfiles.git
cd hyprland-dotfiles
./install.sh --dry-run   # посмотреть, что будет сделано
./install.sh
```

Параметры: `--dry-run` (ничего не менять), `--no-aur` (не ставить пакеты из AUR), `-y` (без вопросов).

Установщик ставит пакеты из `packages-official.txt` и `packages-aur.txt` и копирует файлы из `config/` в `~/.config/`. Существующие файлы сначала сохраняются в `~/.config-backup/dotfiles-<дата>/`, так что ничего не перезаписывается молча.

Пакеты можно поставить и вручную:

```bash
sudo pacman -S --needed - < packages-official.txt
yay -S --needed - < packages-aur.txt
```

## После установки

1. Выйди из сессии и выбери сеанс **Hyprland** в SDDM.
2. Впиши имена своих мониторов (`hyprctl monitors`) в `~/.config/hypr/hyprland.lua` и в `"output"` в `~/.config/waybar/config`.
3. Включи службы: `sudo systemctl enable --now iwd bluetooth` (`iwd` не нужен, если ты используешь NetworkManager: страница Wi-Fi в центре управления работает с `iwd`).
4. Для яркости внешнего монитора (DDC/CI):

```bash
echo i2c-dev | sudo tee /etc/modules-load.d/i2c-dev.conf
sudo groupadd --system i2c 2>/dev/null; sudo usermod -aG i2c $USER
```

   Затем выйди и войди снова.
5. Положи свою аватарку в `~/.config/waybar/ava.png` и выбери обои через `waypaper`.

## Использование

Список клавиш открывается по `Win + /`. Все бинды:

### Приложения

| Клавиши | Действие |
|---|---|
| `Win + Enter` | Терминал (kitty) |
| `Win + E` | Файловый менеджер (yazi) |
| `Win + R` | Меню приложений (wofi) |
| `Win + B` | Браузер Zen |
| `Win + T` | Telegram |
| `Win + W` | Выбор обоев (waypaper) |
| `Win + P` | Скриншот области в буфер |

### Окна

| Клавиши | Действие |
|---|---|
| `Win + C` | Закрыть окно |
| `Win + D` | Плавающий режим вкл/выкл |
| `Win + F` | Полноэкранный режим |

### Навигация

| Клавиши | Действие |
|---|---|
| `Win + J` | Фокус влево |
| `Win + L` | Фокус вправо |
| `Win + I` | Фокус вверх |
| `Win + K` | Фокус вниз |

### Мышь

| Клавиши | Действие |
|---|---|
| `Win + Колесо вниз` | Следующий рабочий стол |
| `Win + Колесо вверх` | Предыдущий рабочий стол |
| `Win + ЛКМ` | Двигать окно |
| `Win + ПКМ` | Менять размер окна |

### Рабочие столы

| Клавиши | Действие |
|---|---|
| `Win + 1–9` | Рабочий стол на HDMI (1-9) |
| `Win + Shift + 1–9` | Перенести окно на HDMI (1-9) |
| `Win + Ctrl + 1–9` | Рабочий стол на ноуте (1-9) |
| `Win + Ctrl + Shift + 1–9` | Перенести окно на ноут (1-9) |

### Система

| Клавиши | Действие |
|---|---|
| `Win + /` | Список биндов (это окно) |

## Тема экрана входа SDDM

Тема лежит в `sddm/` и автоматически не ставится. Чтобы её включить:

```bash
sudo mkdir -p /usr/share/sddm/themes/gelepa-glass
sudo cp -r sddm/. /usr/share/sddm/themes/gelepa-glass/
# добавь размытые обои 1920x1080 как background.jpg и avatar.png рядом с Main.qml
printf '[Theme]\nCurrent=gelepa-glass\n' | sudo tee /etc/sddm.conf.d/zz-theme.conf
```

Сначала проверь: `sddm-greeter-qt6 --test-mode --theme /usr/share/sddm/themes/gelepa-glass`. Отключить тему: `sudo rm /etc/sddm.conf.d/zz-theme.conf`.

## Решение проблем

- Панель не запускается: запусти `waybar` в терминале, ошибка выведется там.
- Окно не открывается: запусти его скрипт из `~/.config/hypr/scripts/` в терминале.
- Нет яркости монитора: проверь `ddcutil detect`, включи DDC/CI в меню монитора и убедись, что ты в группе `i2c` (перелогинься).
- Hyprland не стартует: смотри `~/.cache/hyprland/hyprland.log`.

## Удаление и откат

Старые конфиги лежат в `~/.config-backup/dotfiles-<дата>/`. Чтобы вернуть их:

```bash
cp -a ~/.config-backup/dotfiles-<date>/. ~/.config/
```

## Пакеты

Из официальных репозиториев:

```text
7zip atuin awww bash bind binutils
bluez-utils brightnessctl btop cava cmake code
coreutils curl ddcutil discord docker dunst
fastfetch file findutils flac git graphicsmagick
graphviz grep grim gts hypridle hyprland
impala inetutils iproute2 iw iwd java-runtime-common
jq kitty libcap libnotify libpaper libproxy
libpulse llvm lm_sensors lua make meson
ncurses networkmanager noto-fonts noto-fonts-cjk nvidia-utils p11-kit
pavucontrol perl playerctl plocate procps-ng python
python-pip qt6ct rust sd sddm sed
slurp smbclient steam sudo swaylock systemd
systemd-sysvcompat telegram-desktop texinfo tk tmux ttf-cascadia-code-nerd
ttf-jetbrains-mono-nerd ttf-nerd-fonts-symbols util-linux vim waybar waypaper
wget which wl-clipboard wofi yazi zip
zsh
```

Из AUR:

(none)
