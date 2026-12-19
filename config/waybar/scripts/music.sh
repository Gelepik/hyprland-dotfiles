#!/usr/bin/env bash
# Музыка из браузера (YouTube, SoundCloud) через MPRIS. На панели только название трека.
# Без аргументов: JSON для Waybar. Аргументы: toggle | next | prev | volup | voldown

DIR="$(dirname "$(readlink -f "$0")")"

pick_player() {
  local pick="" p st
  while read -r p; do
    [ -z "$p" ] && continue
    st=$(playerctl -p "$p" status 2>/dev/null)
    if [ "$st" = "Playing" ]; then echo "$p"; return; fi
    [ -z "$pick" ] && [ "$st" = "Paused" ] && pick="$p"
  done < <(playerctl -l 2>/dev/null)
  echo "$pick"
}

player=$(pick_player)

case "$1" in
  toggle)  [ -n "$player" ] && playerctl -p "$player" play-pause; exit 0 ;;
  next)    [ -n "$player" ] && playerctl -p "$player" next; exit 0 ;;
  prev)    [ -n "$player" ] && playerctl -p "$player" previous; exit 0 ;;
  volup)   "$DIR/stream-volume.py" up "$player" >/dev/null; pkill -RTMIN+8 waybar; exit 0 ;;
  voldown) "$DIR/stream-volume.py" down "$player" >/dev/null; pkill -RTMIN+8 waybar; exit 0 ;;
esac

if [ -z "$player" ]; then echo '{"text":""}'; exit 0; fi

status=$(playerctl -p "$player" status 2>/dev/null)
title=$(playerctl -p "$player" metadata title 2>/dev/null | tr -d '\n')
artist=$(playerctl -p "$player" metadata artist 2>/dev/null | tr -d '\n')
if [ -z "$title" ]; then echo '{"text":""}'; exit 0; fi

short="$title"
[ ${#short} -gt 34 ] && short="${short:0:34}…"

esc() {
  local s="$1"
  s=${s//&/&amp;}; s=${s//</&lt;}; s=${s//>/&gt;}
  s=${s//\\/\\\\}; s=${s//\"/\\\"}
  printf '%s' "$s"
}

[ "$status" = "Playing" ] && class="playing" || class="paused"

tip="$title"; [ -n "$artist" ] && tip="$artist – $title"
vol=$("$DIR/stream-volume.py" get "$player" 2>/dev/null)
[ -n "$vol" ] && tip="$tip  ·  громкость $vol%"

printf '{"text":"%s","tooltip":"%s","class":"%s"}\n' \
  "$(esc "$short")" "$(esc "$tip")" "$class"
