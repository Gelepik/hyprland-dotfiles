#!/usr/bin/env bash
# Подгоняет уведомления mako под Waybar: цвет акцента и положение под панелью
OUT=HDMI-A-1
ACC=$(grep -oE '#[0-9a-fA-F]{6}' "$HOME/.config/waybar/accent.json" 2>/dev/null | head -1)
ACC=${ACC:-#c9631e}

BOTTOM=$(hyprctl -j layers 2>/dev/null | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
    for lv in d.get(sys.argv[1], {}).get("levels", {}).values():
        for l in lv:
            if l.get("namespace") == "waybar":
                print(l["y"] + l["h"])
                sys.exit()
except Exception:
    pass
print(26)
' "$OUT")
TOP=$((BOTTOM + 4))

mkdir -p "$HOME/.config/mako"
cat > "$HOME/.config/mako/config" <<CFG
font=JetBrainsMono NF 9
output=$OUT
anchor=top-right
layer=overlay
margin=$TOP,8,0,0
width=280
height=120
padding=8,12
border-size=0
border-radius=10
background-color=#0c0c12e0
text-color=#d7dae8
progress-color=over $ACC
icons=0
markup=1
format=<b>%s</b>\n%b
default-timeout=1000
ignore-timeout=1
on-button-left=dismiss
on-button-right=dismiss --all

[urgency=low]
text-color=#8b8da3
default-timeout=1000

[urgency=critical]
text-color=#ffffff
border-size=1
border-color=#f38ba8
default-timeout=5000
CFG

makoctl reload 2>/dev/null || true
