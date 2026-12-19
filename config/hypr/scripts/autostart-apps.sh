#!/usr/bin/env bash
# ~/.config/hypr/scripts/autostart-apps.sh

LOG="$HOME/.cache/autostart-apps.log"
mkdir -p "$HOME/.cache"
exec >> "$LOG" 2>&1

echo "===== $(date) ====="

# ---------- Обёртки над hyprctl (Hyprland 0.55+) ----------

launch() {
    hyprctl dispatch 'hl.dsp.exec_cmd("'"$1"'")'
}

move_window() {
    local address="$1"
    local workspace="$2"
    hyprctl dispatch 'hl.dsp.window.move({ workspace = "'"$workspace"'", window = "address:'"$address"'", follow = false })'
}

focus_workspace() {
    hyprctl dispatch 'hl.dsp.focus({ workspace = "'"$1"'" })'
}

# ---------- 0 с: Steam + Discord параллельно ----------

if ! pgrep -x steam >/dev/null; then
    echo "Launching Steam..."
    launch "steam"
fi

if ! pgrep -x discord >/dev/null; then
    echo "Launching Discord..."
    launch "discord"
fi

# ---------- Discord ----------

echo "Checking Discord placement..."
for i in $(seq 1 10); do
    CLIENTS=$(hyprctl clients -j)
    discord_count=$(echo "$CLIENTS" | jq -r '[.[] | select((.class // "") | ascii_downcase | test("discord"))] | length')
    echo "  [discord-check $i/10] discord windows: $discord_count"
    if [[ "$discord_count" -ge 1 ]]; then
        while IFS= read -r addr; do
            [[ -n "$addr" ]] && move_window "$addr" 10
        done < <(echo "$CLIENTS" | jq -r '.[] | select((.class // "") | ascii_downcase | test("discord")) | .address')
        echo "  Discord placed on workspace 10."
        break
    fi
    sleep 1
done

# ---------- Запуск Zen ----------

if ! pgrep -x zen-bin >/dev/null && ! pgrep -x zen >/dev/null; then
    echo "Launching Zen..."
    launch "/opt/zen-browser-bin/zen-bin"
fi

# ---------- Zen ----------

echo "Checking Zen placement..."
for i in $(seq 1 10); do
    CLIENTS=$(hyprctl clients -j)
    zen_count=$(echo "$CLIENTS" | jq -r '[.[] | select(.class == "zen")] | length')
    echo "  [zen-check $i/10] zen windows: $zen_count"
    if [[ "$zen_count" -ge 1 ]]; then
        while IFS= read -r addr; do
            [[ -n "$addr" ]] && move_window "$addr" 2
        done < <(echo "$CLIENTS" | jq -r '.[] | select(.class == "zen") | .address')
        echo "  Zen placed on workspace 2."
        break
    fi
    sleep 1
done

# ---------- Ожидание полного старта Steam (~23 с) ----------

echo "Waiting 23s for Steam to fully start (no intermediate moves)..."
for i in $(seq 1 23); do
    steam_count=$(hyprctl clients -j | jq -r '[.[] | select((.class // "") | ascii_downcase | contains("steam"))] | length')
    echo "  [steam-wait $i/23] steam windows: $steam_count"
    sleep 1
done

# ---------- Финальная блокирующая проверка Steam ----------

echo "=== Final Steam verification (blocking) ==="
STABLE_SECONDS=4
HARD_LIMIT=60
stable=0
last_sig=""
steam_seen_once=0

for i in $(seq 1 "$HARD_LIMIT"); do
    if ! pgrep -x steam >/dev/null; then
        echo "  [final $i/$HARD_LIMIT] steam process not running, aborting verification."
        break
    fi

    CLIENTS=$(hyprctl clients -j)
    steam_sig=$(echo "$CLIENTS" | jq -r '
        [.[] | select((.class // "") | ascii_downcase | contains("steam"))
             | "\(.address)@\(.workspace.name // .workspace.id)"] | sort | join(";")')
    steam_count=$(echo "$CLIENTS" | jq -r '[.[] | select((.class // "") | ascii_downcase | contains("steam"))] | length')

    echo "  [final $i/$HARD_LIMIT] steam windows=$steam_count sig=$steam_sig"

    if [[ "$steam_count" -ge 1 ]]; then
        steam_seen_once=1
        while IFS= read -r addr; do
            [[ -n "$addr" ]] && move_window "$addr" 3
        done < <(echo "$CLIENTS" | jq -r '.[] | select((.class // "") | ascii_downcase | contains("steam")) | .address')
    fi

    if [[ "$steam_sig" != "$last_sig" ]]; then
        stable=0
        last_sig="$steam_sig"
    else
        stable=$((stable + 1))
        echo "    unchanged, stable $stable/$STABLE_SECONDS"
    fi

    if [[ "$steam_seen_once" -eq 1 ]] \
       && [[ "$steam_count" -ge 1 ]] \
       && [[ "$stable" -ge "$STABLE_SECONDS" ]] \
       && ! echo "$steam_sig" | tr ';' '\n' | grep -qv '@3$'; then
        echo "  Steam verified: all windows on workspace 3 and stable."
        break
    fi

    sleep 1
done

# ============================================================
# БЛОК ДЛЯ click.py:
# 1) фокус на workspace 3
# 2) запуск click.py (ждём его завершения)
# 3) фокус на workspace 1
# ============================================================

echo "=== Running click.py on Steam (workspace 3) ==="

# 1. Переключаемся на workspace 3, чтобы окно Steam было активно
focus_workspace 3
sleep 0.5

# 2. Запускаем click.py и ждём его завершения.
#    ВАЖНО: подставьте путь к python из venv, если pyautogui стоит в venv.
#    Пример: ~/.venvs/pyautogui/bin/python ~/.config/hypr/scripts/click.py
CLICK_PY="$HOME/.config/hypr/scripts/click.py"
PYTHON_BIN="python3"   # <-- при необходимости замените на ~/.venvs/pyautogui/bin/python

if [[ -f "$CLICK_PY" ]]; then
    "$PYTHON_BIN" "$CLICK_PY"
    echo "  click.py finished (exit code $?)"
else
    echo "  ERROR: $CLICK_PY not found"
fi

# 3. Возвращаемся на workspace 1
sleep 0.3
focus_workspace 1

echo "Autostart complete"