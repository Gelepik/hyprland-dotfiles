# Hyprland + Waybar dotfiles

**English** | [Русский](README.ru.md)

My desktop on CachyOS / Arch: Hyprland (Lua config) with a Waybar panel, custom popups written in Python + GTK, and a matching login screen.

![panel](screenshots/panel.png)

## Features

- Keybinding cheat sheet: press `Win + /`.
- Calendar popup: click the clock in the bar.
- Control center: Wi-Fi (iwd), Bluetooth, monitor brightness (DDC/CI) and volume.
- Power menu and system stats popups.
- Accent color picker (right-click the avatar); the color is stored in `~/.config/waybar/accent.json`.
- Media controls for music playing in the browser, through playerctl.
- Audio visualizer in the bar (cava).
- Notifications (mako) styled to match the bar.
- Themed app launcher (wofi).
- SDDM login screen theme (see below).

## Requirements

- Arch Linux or CachyOS (the installer uses `pacman`)
- Hyprland 0.55 or newer: the config is written in Lua (`hyprland.lua`)
- The config was made for one machine, so check it against your hardware: two monitors `eDP-1` (laptop, left) and `HDMI-A-1` (right, the bar is shown on it), Wi-Fi managed by `iwd`, external monitor brightness over DDC/CI, an NVIDIA GPU.

## Installation

```bash
git clone https://github.com/Gelepik/hyprland-dotfiles.git
cd hyprland-dotfiles
./install.sh --dry-run   # show what will be done
./install.sh
```

Options: `--dry-run` (change nothing), `--no-aur` (skip AUR packages), `-y` (no questions).

The installer installs the packages from `packages-official.txt` and `packages-aur.txt` and copies the files from `config/` to `~/.config/`. Existing files are saved to `~/.config-backup/dotfiles-<date>/` first, so nothing is overwritten silently.

Packages can also be installed by hand:

```bash
sudo pacman -S --needed - < packages-official.txt
yay -S --needed - < packages-aur.txt
```

## After installing

1. Log out and pick the **Hyprland** session in SDDM.
2. Put your monitor names (`hyprctl monitors`) into `~/.config/hypr/hyprland.lua` and into `"output"` in `~/.config/waybar/config`.
3. Enable the services: `sudo systemctl enable --now iwd bluetooth` (skip `iwd` if you use NetworkManager: the Wi-Fi page of the control center works with `iwd`).
4. For external monitor brightness (DDC/CI):

```bash
echo i2c-dev | sudo tee /etc/modules-load.d/i2c-dev.conf
sudo groupadd --system i2c 2>/dev/null; sudo usermod -aG i2c $USER
```

   Then log out and in again.
5. Put your avatar at `~/.config/waybar/ava.png` and pick a wallpaper with `waypaper`.

## Usage

Press `Win + /` for the cheat sheet. All keybindings:

### Applications

| Keys | Action |
|---|---|
| `Win + Enter` | Terminal (kitty) |
| `Win + E` | File manager (yazi) |
| `Win + R` | App launcher (wofi) |
| `Win + B` | Zen browser |
| `Win + T` | Telegram |
| `Win + W` | Wallpaper picker (waypaper) |
| `Win + P` | Screenshot of an area to the clipboard |

### Windows

| Keys | Action |
|---|---|
| `Win + C` | Close window |
| `Win + D` | Toggle floating mode |
| `Win + F` | Toggle fullscreen |

### Navigation

| Keys | Action |
|---|---|
| `Win + J` | Focus left |
| `Win + L` | Focus right |
| `Win + I` | Focus up |
| `Win + K` | Focus down |

### Mouse

| Keys | Action |
|---|---|
| `Win + Wheel down` | Next workspace |
| `Win + Wheel up` | Previous workspace |
| `Win + Left mouse` | Move window (drag) |
| `Win + Right mouse` | Resize window (drag) |

### Workspaces

| Keys | Action |
|---|---|
| `Win + 1–9` | Workspace on the HDMI monitor (1-9) |
| `Win + Shift + 1–9` | Move window to a workspace on the HDMI monitor (1-9) |
| `Win + Ctrl + 1–9` | Workspace on the laptop screen (1-9) |
| `Win + Ctrl + Shift + 1–9` | Move window to a workspace on the laptop screen (1-9) |

### System

| Keys | Action |
|---|---|
| `Win + /` | Keybinding cheat sheet |

## SDDM login theme

The theme is in `sddm/` and is not installed automatically. To use it:

```bash
sudo mkdir -p /usr/share/sddm/themes/gelepa-glass
sudo cp -r sddm/. /usr/share/sddm/themes/gelepa-glass/
# add a blurred 1920x1080 wallpaper as background.jpg and an avatar.png next to Main.qml
printf '[Theme]\nCurrent=gelepa-glass\n' | sudo tee /etc/sddm.conf.d/zz-theme.conf
```

Test it first: `sddm-greeter-qt6 --test-mode --theme /usr/share/sddm/themes/gelepa-glass`. To undo: `sudo rm /etc/sddm.conf.d/zz-theme.conf`.

## Troubleshooting

- The bar does not start: run `waybar` in a terminal, the error will be printed there.
- A popup does not open: run its script from `~/.config/hypr/scripts/` in a terminal.
- No monitor brightness: check `ddcutil detect`, enable DDC/CI in the monitor menu, and make sure you are in the `i2c` group (log in again).
- Hyprland does not start: see `~/.cache/hyprland/hyprland.log`.

## Uninstall / restore

Old configs are in `~/.config-backup/dotfiles-<date>/`. To restore them:

```bash
cp -a ~/.config-backup/dotfiles-<date>/. ~/.config/
```

## Packages

From the official repositories:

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

From the AUR:

(none)
