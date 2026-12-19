#!/usr/bin/env python3
# ~/.config/hypr/scripts/autostart_apps.py
#
# Зависимости: pip install pyautogui opencv-python pillow
# Рядом со скриптом должны лежать: steam.jpg, wod.jpg, pssw.conf

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
HOME = Path.home()

LOG = HOME / ".cache" / "autostart-apps.log"
STEAM_IMG = SCRIPT_DIR / "steam.jpg"
WOD_IMG = SCRIPT_DIR / "wod.jpg"
PSSW_CONF = SCRIPT_DIR / "pssw.conf"

# ---------- Лог (аналог exec >> "$LOG" 2>&1) ----------

LOG.parent.mkdir(parents=True, exist_ok=True)
_log_file = open(LOG, "a", buffering=1)
os.dup2(_log_file.fileno(), 1)
os.dup2(_log_file.fileno(), 2)
sys.stdout = sys.stderr = _log_file


def log(msg=""):
    print(msg, flush=True)


log(f"===== {datetime.now()} =====")

# ---------- Обёртки над hyprctl (Hyprland 0.55+) ----------


def hypr_dispatch(expr):
    subprocess.run(["hyprctl", "dispatch", expr])


def launch(cmd):
    hypr_dispatch(f'hl.dsp.exec_cmd("{cmd}")')


def move_window(address, workspace):
    hypr_dispatch(
        f'hl.dsp.window.move({{ workspace = "{workspace}", '
        f'window = "address:{address}", follow = false }})'
    )


def focus_workspace(ws):
    hypr_dispatch(f'hl.dsp.focus({{ workspace = "{ws}" }})')


def get_clients():
    try:
        out = subprocess.run(
            ["hyprctl", "clients", "-j"], capture_output=True, text=True
        ).stdout
        return json.loads(out)
    except (json.JSONDecodeError, OSError):
        return []


def is_running(name):
    return subprocess.run(["pgrep", "-x", name], capture_output=True).returncode == 0


def cls(c):
    return (c.get("class") or "")


def steam_clients(clients):
    return [c for c in clients if "steam" in cls(c).lower()]


def place_windows(label, match, workspace, tries=10):
    """Ждёт появления окон (match) и переносит их на workspace."""
    log(f"Checking {label} placement...")
    for i in range(1, tries + 1):
        wins = [c for c in get_clients() if match(c)]
        log(f"  [{label.lower()}-check {i}/{tries}] {label.lower()} windows: {len(wins)}")
        if wins:
            for w in wins:
                move_window(w["address"], workspace)
            log(f"  {label} placed on workspace {workspace}.")
            return True
        time.sleep(1)
    return False


# ---------- Пароль из pssw.conf ----------


def read_password():
    """
    Берёт первую непустую строку, не начинающуюся с '#'.
    Поддерживает форматы:  9434   и   password=9434
    """
    if not PSSW_CONF.is_file():
        raise FileNotFoundError(f"{PSSW_CONF} not found")
    for line in PSSW_CONF.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            line = line.split("=", 1)[1].strip()
        return line.strip("'\"")
    raise ValueError(f"{PSSW_CONF} is empty")


# ---------- Клики по картинкам (pyautogui) ----------


def click_image(pyautogui, image, timeout=30, confidence=0.8):
    """Ищет картинку на экране и кликает в её центр. True, если нашли."""
    log(f"  Looking for {image.name} (timeout {timeout}s)...")
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            try:
                pos = pyautogui.locateCenterOnScreen(str(image), confidence=confidence)
            except NotImplementedError:
                # нет opencv — поиск без confidence
                pos = pyautogui.locateCenterOnScreen(str(image))
        except Exception as e:  # ImageNotFoundException и пр.
            if type(e).__name__ != "ImageNotFoundException":
                log(f"    locate error: {e!r}")
            pos = None
        if pos is not None:
            log(f"    found {image.name} at ({pos.x}, {pos.y}), clicking")
            pyautogui.click(pos.x, pos.y)
            return True
        time.sleep(0.5)
    log(f"  ERROR: {image.name} not found on screen")
    return False


def run_click_block():
    log("=== Running image-click login on Steam (workspace 3) ===")

    for f in (STEAM_IMG, WOD_IMG):
        if not f.is_file():
            log(f"  ERROR: {f} not found")
            return

    try:
        password = read_password()
    except Exception as e:
        log(f"  ERROR: cannot read password: {e}")
        return

    try:
        import pyautogui
    except ImportError:
        log("  ERROR: pyautogui is not installed (pip install pyautogui opencv-python pillow)")
        return

    pyautogui.FAILSAFE = False

    # 1. workspace 3, чтобы окно Steam было активно
    focus_workspace(3)
    time.sleep(0.5)

    # 2. клик по steam.jpg -> клик по wod.jpg -> пароль -> Enter
    if not click_image(pyautogui, STEAM_IMG):
        return
    time.sleep(1)

    if not click_image(pyautogui, WOD_IMG):
        return
    time.sleep(0.5)

    pyautogui.write(password, interval=0.05)
    time.sleep(0.2)
    pyautogui.press("enter")
    log("  Password entered, Enter pressed.")


# ============================== MAIN ==============================

# ---------- Steam + Discord параллельно ----------

if not is_running("steam"):
    log("Launching Steam...")
    launch("steam")

if not is_running("discord"):
    log("Launching Discord...")
    launch("discord")

# ---------- Discord -> workspace 10 ----------

place_windows("Discord", lambda c: "discord" in cls(c).lower(), 10)

# ---------- Zen -> workspace 2 ----------

if not is_running("zen-bin") and not is_running("zen"):
    log("Launching Zen...")
    launch("/opt/zen-browser-bin/zen-bin")

place_windows("Zen", lambda c: cls(c) == "zen", 2)

# ---------- Ожидание полного старта Steam (~23 с) ----------

log("Waiting 23s for Steam to fully start (no intermediate moves)...")
for i in range(1, 24):
    log(f"  [steam-wait {i}/23] steam windows: {len(steam_clients(get_clients()))}")
    time.sleep(1)

# ---------- Финальная блокирующая проверка Steam ----------

log("=== Final Steam verification (blocking) ===")
STABLE_SECONDS = 4
HARD_LIMIT = 60
stable = 0
last_sig = ""
steam_seen_once = False

for i in range(1, HARD_LIMIT + 1):
    if not is_running("steam"):
        log(f"  [final {i}/{HARD_LIMIT}] steam process not running, aborting verification.")
        break

    wins = steam_clients(get_clients())
    sigs = sorted(
        f'{w["address"]}@{(w.get("workspace") or {}).get("name") or (w.get("workspace") or {}).get("id")}'
        for w in wins
    )
    sig = ";".join(sigs)
    log(f"  [final {i}/{HARD_LIMIT}] steam windows={len(wins)} sig={sig}")

    if wins:
        steam_seen_once = True
        for w in wins:
            move_window(w["address"], 3)

    if sig != last_sig:
        stable = 0
        last_sig = sig
    else:
        stable += 1
        log(f"    unchanged, stable {stable}/{STABLE_SECONDS}")

    if (
        steam_seen_once
        and wins
        and stable >= STABLE_SECONDS
        and all(s.endswith("@3") for s in sigs)
    ):
        log("  Steam verified: all windows on workspace 3 and stable.")
        break

    time.sleep(1)

# ---------- Вход в Steam по картинкам ----------

try:
    run_click_block()
except Exception as e:
    log(f"  ERROR in click block: {e!r}")

# ---------- Возврат на workspace 1 ----------

time.sleep(0.3)
focus_workspace(1)

log("Autostart complete")
