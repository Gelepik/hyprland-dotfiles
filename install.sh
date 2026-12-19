#!/usr/bin/env bash
# Установка dotfiles. Списки пакетов: packages-official.txt и packages-aur.txt
set -u
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKUP="$HOME/.config-backup/dotfiles-$(date +%F-%H%M)"
DRY=0; AUR=1; YES=0
for a in "$@"; do
  case "$a" in
    --dry-run) DRY=1 ;;
    --no-aur) AUR=0 ;;
    -y|--yes) YES=1 ;;
    -h|--help) echo "Использование: ./install.sh [--dry-run] [--no-aur] [-y]"; exit 0 ;;
  esac
done
run() { if [ "$DRY" = 1 ]; then echo "[dry-run] $*"; else "$@"; fi; }
[ "$(id -u)" -eq 0 ] && { echo "Запусти от обычного пользователя"; exit 1; }
command -v pacman >/dev/null || { echo "Нужен Arch / CachyOS"; exit 1; }

list() { sed 's/#.*//' "$1" | awk 'NF{print $1}'; }
FLAGS=(--needed); [ "$YES" = 1 ] && FLAGS+=(--noconfirm)

echo "==> Пакеты из репозиториев"
mapfile -t OFF < <(list "$DIR/packages-official.txt")
AVAIL=(); MISS=()
for p in "${OFF[@]}"; do
  if pacman -Si "$p" >/dev/null 2>&1; then AVAIL+=("$p"); else MISS+=("$p"); fi
done
[ "${#MISS[@]}" -gt 0 ] && echo "нет в репозиториях (пропускаю): ${MISS[*]}"
[ "${#AVAIL[@]}" -gt 0 ] && run sudo pacman -S "${FLAGS[@]}" "${AVAIL[@]}"

if [ "$AUR" = 1 ] && [ -s "$DIR/packages-aur.txt" ]; then
  echo "==> Пакеты из AUR"
  H=""; for h in yay paru; do command -v "$h" >/dev/null && { H="$h"; break; }; done
  if [ -n "$H" ]; then
    mapfile -t FOR < <(list "$DIR/packages-aur.txt")
    [ "${#FOR[@]}" -gt 0 ] && run "$H" -S --needed "${FOR[@]}"
  else
    echo "нет yay/paru: поставь вручную пакеты из packages-aur.txt"
  fi
fi

echo "==> Конфиги (старые сохраню в $BACKUP)"
cd "$DIR/config" || exit 0
find . -type f | while read -r f; do
  rel="${f#./}"; dst="$HOME/.config/$rel"
  if [ -e "$dst" ]; then run mkdir -p "$BACKUP/$(dirname "$rel")"; run cp -a "$dst" "$BACKUP/$rel"; fi
  run mkdir -p "$(dirname "$dst")"
  run cp -p "$f" "$dst"
  if [ "$DRY" = 0 ] && grep -qI __HOME__ "$dst"; then sed -i "s|__HOME__|$HOME|g" "$dst"; fi
done
if [ "$DRY" = 0 ]; then
  mkdir -p "$HOME/.config/waybar"
  [ -f "$HOME/.config/waybar/accent.json" ] || echo '{"color": "#c9631e"}' > "$HOME/.config/waybar/accent.json"
fi

echo "Готово. Перелогинься и выбери сеанс Hyprland. Старые конфиги: $BACKUP"
