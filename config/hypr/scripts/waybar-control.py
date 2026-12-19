#!/usr/bin/env python3
"""Центр управления для Waybar (ЛКМ по аватару): Wi-Fi, Bluetooth, яркость, звук.
   Esc: назад / закрыть. Повторный запуск или клик мимо окна закрывают."""
import glob, json, math, os, re, shutil, subprocess, sys, threading, time

HOME = os.path.expanduser("~")
ACCENT = f"{HOME}/.config/waybar/accent.json"
DDC_CACHE = f"{HOME}/.config/waybar/ddc-bus.json"

# ---- настройки ----
WIDTH = 340
LEFT_OFFSET = 6        # отступ слева (под аватаром)
GAP = 4                # зазор между панелью и окном
PILL_MARGIN = 0        # внешний отступ плашек в style.css
BAR_FALLBACK = 28      # высота панели, если узнать не удалось
BRIGHT_MONITOR = "HDMI-A-1"   # "eDP-1" -> подсветка ноутбука через brightnessctl
LIST_HEIGHT = 210      # высота списка сетей/устройств

ENV = dict(os.environ, LC_ALL="C.UTF-8")

G_WIFI, G_WIFI_OFF = "\U000f05a9", "\U000f05aa"
G_BT, G_BT_OFF = "\U000f00af", "\U000f00b2"
G_SUN, G_LOCK = "\U000f00df", "\U000f033e"
G_VOL = {"mute": "\U000f0581", "low": "\U000f057f", "mid": "\U000f0580", "high": "\U000f057e"}


# ---------- утилиты ----------
def sh(*cmd, timeout=3):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=ENV).stdout.strip()
    except Exception:
        return ""


def sh_rc(*cmd, timeout=30):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=ENV)
        return r.returncode, (r.stdout + "\n" + r.stderr).strip()
    except Exception as e:
        return 1, str(e)


def run(*cmd):
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=ENV)
    except Exception:
        pass


def short_err(out):
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    s = lines[-1] if lines else "ошибка"
    return s if len(s) <= 70 else s[:67] + "…"


def split_terse(line):
    parts, cur, esc = [], "", False
    for ch in line:
        if esc:
            cur += ch
            esc = False
        elif ch == "\\":
            esc = True
        elif ch == ":":
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return parts


def load_accent():
    try:
        c = json.load(open(ACCENT)).get("color", "")
        if re.fullmatch(r"#[0-9a-fA-F]{6}", c):
            return c
    except Exception:
        pass
    return "#c9631e"


def hex_rgba(c, a):
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{a})"


def place_info():
    top, mon = BAR_FALLBACK - PILL_MARGIN + GAP, None
    try:
        x, y = (int(v) for v in re.findall(r"-?\d+", sh("hyprctl", "cursorpos"))[:2])
        for m in json.loads(sh("hyprctl", "-j", "monitors")):
            sc = m.get("scale") or 1
            w, h = int(m["width"] / sc), int(m["height"] / sc)
            if m["x"] <= x < m["x"] + w and m["y"] <= y < m["y"] + h:
                mon = m
                break
        if mon:
            layers = json.loads(sh("hyprctl", "-j", "layers"))
            for lv in layers.get(mon.get("name", ""), {}).get("levels", {}).values():
                for l in lv:
                    if l.get("namespace") == "waybar":
                        top = l["y"] + l["h"] - PILL_MARGIN + GAP
    except Exception:
        pass
    return top, mon


# ---------- яркость (DDC/CI для внешнего монитора) ----------
def ddc_cache():
    try:
        return json.load(open(DDC_CACHE))
    except Exception:
        return {}


def ddc_bus(force=False):
    cache = ddc_cache()
    if not force and isinstance(cache.get(BRIGHT_MONITOR), int):
        return cache[BRIGHT_MONITOR]
    out = sh("ddcutil", "detect", timeout=40)
    found, buses = None, []
    for block in re.split(r"\n\s*\n", out):
        if not block.strip().startswith("Display"):
            continue
        m = re.search(r"I2C bus:\s*/dev/i2c-(\d+)", block)
        if not m:
            continue
        buses.append(int(m.group(1)))
        if BRIGHT_MONITOR in block:
            found = int(m.group(1))
            break
    if found is None and len(buses) == 1:
        found = buses[0]
    if found is not None:
        cache[BRIGHT_MONITOR] = found
        try:
            json.dump(cache, open(DDC_CACHE, "w"))
        except Exception:
            pass
    return found


def ddc_get(bus):
    out = sh("ddcutil", "--bus", str(bus), "getvcp", "10", "--brief", timeout=10)
    m = re.search(r"VCP\s+10\s+C\s+(\d+)\s+(\d+)", out)
    if not m:
        return None
    cur, mx = int(m.group(1)), int(m.group(2))
    return (round(cur * 100 / mx) if mx else cur), (mx or 100)


def ddc_set(bus, pct, mx):
    sh_rc("ddcutil", "--bus", str(bus), "setvcp", "10", str(round(pct * mx / 100)), timeout=10)


def probe_brightness():
    if BRIGHT_MONITOR.lower().startswith("edp"):
        try:
            v = int(sh("brightnessctl", "-m").split(",")[3].rstrip("%"))
            return {"kind": "bl", "value": v}
        except Exception:
            return {"kind": None, "msg": "Подсветка ноутбука не найдена"}
    if not shutil.which("ddcutil"):
        return {"kind": None, "msg": "Для яркости монитора нужен ddcutil"}
    for force in (False, True):
        bus = ddc_bus(force)
        if bus is None:
            continue
        got = ddc_get(bus)
        if got:
            return {"kind": "ddc", "bus": bus, "value": got[0], "max": got[1]}
    return {"kind": None, "msg": "Монитор не отвечает по DDC/CI (см. инструкцию)"}


class LatestWriter:
    """Пишет только последнее значение, не копит очередь медленных DDC-команд."""
    def __init__(self):
        self.pending, self.busy, self.lock = None, False, threading.Lock()

    def put(self, fn, value):
        with self.lock:
            self.pending = (fn, value)
            if self.busy:
                return
            self.busy = True
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            with self.lock:
                item, self.pending = self.pending, None
                if item is None:
                    self.busy = False
                    return
            try:
                item[0](item[1])
            except Exception:
                pass


# ---------- звук ----------
def get_volume():
    m = re.search(r"(\d+)%", sh("pactl", "get-sink-volume", "@DEFAULT_SINK@"))
    if not m:
        return None, False
    return int(m.group(1)), "yes" in sh("pactl", "get-sink-mute", "@DEFAULT_SINK@")


def vol_glyph(v, muted):
    if muted or not v:
        return G_VOL["mute"]
    return G_VOL["low"] if v < 34 else G_VOL["mid"] if v < 67 else G_VOL["high"]


# ---------- Wi-Fi (iwd / iwctl) ----------
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_DEV = None


def iw(*args, timeout=15):
    return sh_rc("iwctl", *args, timeout=timeout)


def iw_out(*args, timeout=10):
    rc, out = sh_rc("iwctl", *args, timeout=timeout)
    return ANSI.sub("", out)


def wifi_dev():
    global _DEV
    if _DEV:
        return _DEV
    for path in sorted(glob.glob("/sys/class/net/*/wireless")):
        _DEV = path.split("/")[4]
        return _DEV
    return "wlan0"


def wifi_power():
    out = iw_out("device", wifi_dev(), "show")
    m = re.search(r"Powered\s+(on|off)", out)
    return bool(m and m.group(1) == "on")


def wifi_state():
    on = wifi_power()
    name = ""
    if on:
        out = iw_out("station", wifi_dev(), "show")
        m = re.search(r"Connected network\s+(.+)", out)
        if m:
            name = m.group(1).strip()
    return on, name


def known_networks():
    out = iw_out("known-networks", "list")
    names = set()
    for line in out.splitlines():
        m = re.match(r"^\s{0,4}(\S.*?)\s{2,}(psk|open|8021x|wep)\b", line)
        if m:
            names.add(m.group(1).strip())
    return names


def wifi_data():
    on = wifi_power()
    saved = known_networks()
    rows = {}
    if on:
        out = iw_out("station", wifi_dev(), "get-networks", timeout=10)
        for line in out.splitlines():
            m = re.match(r"^\s*(>)?\s*(\S.*?)\s{2,}(psk|open|8021x|wep)\s+(\S+)\s*$", line)
            if not m:
                continue
            use, ssid, sec, sg = bool(m.group(1)), m.group(2).strip(), m.group(3), m.group(4)
            if set(sg) <= {"*"}:
                sig = len(sg) * 25
            else:
                try:
                    sig = max(0, min(100, 2 * (int(sg) + 100)))
                except ValueError:
                    sig = 0
            prev = rows.get(ssid)
            if prev:
                prev["active"] = prev["active"] or use
                prev["signal"] = max(prev["signal"], sig)
            else:
                rows[ssid] = {"ssid": ssid, "signal": sig, "secured": sec != "open",
                              "active": use, "saved": ssid in saved}
    lst = sorted(rows.values(), key=lambda r: (not r["active"], -r["signal"], r["ssid"].lower()))
    return on, lst


def bars(sig):
    n = 1 + (sig >= 25) + (sig >= 50) + (sig >= 75)
    return "▂▄▆█"[:n]


# ---------- Bluetooth ----------
def bt_power():
    out = sh("bluetoothctl", "show")
    if not out:
        return None
    return "Powered: yes" in out


def bt_state():
    on = bt_power()
    if on is None:
        return None, ""
    name = ""
    if on:
        for line in sh("bluetoothctl", "devices", "Connected").splitlines():
            parts = line.split(" ", 2)
            if len(parts) == 3:
                name = parts[2]
                break
    return on, name


def bt_data():
    on = bt_power()
    if on is None:
        return None, []
    devs = []
    if on:
        for line in sh("bluetoothctl", "devices").splitlines():
            m = re.match(r"Device\s+((?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2})\s+(.*)", line)
            if not m:
                continue
            mac, name = m.group(1), m.group(2).strip()
            info = sh("bluetoothctl", "info", mac)
            paired, conn = "Paired: yes" in info, "Connected: yes" in info
            if not (paired or conn) and name.replace("-", ":").upper() == mac.upper():
                continue    # безымянные устройства вокруг
            devs.append({"mac": mac, "name": name, "paired": paired, "connected": conn})
        devs.sort(key=lambda d: (not d["connected"], not d["paired"], d["name"].lower()))
    return on, devs


# ---------- медиаплеер (MPRIS) ----------
ART_DIR = f"{HOME}/.cache/waybar-control"


def mpris_pick():
    paused = ""
    for pl in sh("playerctl", "-l").splitlines():
        st = sh("playerctl", "-p", pl, "status")
        if st == "Playing":
            return pl
        if st == "Paused" and not paused:
            paused = pl
    return paused


def mpris_info():
    pl = mpris_pick()
    if not pl:
        return None
    out = sh("playerctl", "-p", pl, "metadata", "--format",
             "{{status}}|||{{title}}|||{{artist}}|||{{mpris:artUrl}}")
    parts = (out.split("|||") + ["", "", "", ""])[:4]
    status, title, artist, art = (x.strip() for x in parts)
    if not title:
        return None
    return {"player": pl, "playing": status == "Playing", "title": title,
            "artist": artist, "art": art}


def fetch_art(url):
    """Локальный путь к обложке или None."""
    if not url:
        return None
    if url.startswith("file://"):
        from urllib.parse import unquote
        path = unquote(url[7:])
        return path if os.path.isfile(path) else None
    if not url.startswith("http"):
        return None
    import hashlib, urllib.request
    os.makedirs(ART_DIR, exist_ok=True)
    path = os.path.join(ART_DIR, hashlib.md5(url.encode()).hexdigest())
    if not os.path.isfile(path):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=6) as r:
                data = r.read(4000000)
            open(path, "wb").write(data)
        except Exception:
            return None
    return path


def run_gui():
    # gtk-layer-shell в Python должен грузиться раньше libwayland-client
    if "gtk-layer-shell" not in os.environ.get("LD_PRELOAD", ""):
        libs = glob.glob("/usr/lib/libgtk-layer-shell.so*") + glob.glob("/usr/lib64/libgtk-layer-shell.so*")
        if libs:
            os.environ["LD_PRELOAD"] = libs[0]
            os.execv(sys.executable, [sys.executable] + sys.argv)

    import gi
    gi.require_version("Gtk", "3.0")
    try:
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import GtkLayerShell
        have_ls = True
    except Exception:
        have_ls = False
    from gi.repository import Gtk, Gdk, GLib, Pango, GdkPixbuf

    acc = load_accent()
    CSS = """
    window { background: transparent; }
    #card { background-color: rgba(17,17,27,1.0);
            border: 1px solid rgba(255,255,255,0.10); border-radius: 16px; }
    label { color: #c6c9df; }
    .ico { font-family: "JetBrainsMono NF", "Symbols Nerd Font"; font-size: 16px;
           min-width: 34px; min-height: 34px; border-radius: 17px;
           background-color: #252536; color: #c6c9df; }
    .on .ico { background-color: @ACC@; color: #0d0d14; }
    .tt { font-weight: bold; font-size: 13px; }
    .ss { color: #9296ad; font-size: 11px; }
    .pct { color: #9296ad; font-size: 12px; min-width: 34px; }
    .hd { font-weight: bold; font-size: 15px; }
    .sigl { font-family: "JetBrainsMono NF", monospace; color: @ACC@; font-size: 12px; min-width: 30px; }
    .lock { font-family: "JetBrainsMono NF", "Symbols Nerd Font"; color: #9296ad; }
    button { background-image: none; box-shadow: none; }
    .tile { background-color: #181825; border: 1px solid transparent; border-radius: 14px; }
    .tile.on { background-color: @ACCA@; border-color: @ACC@; }
    .tile button { background-color: transparent; border: none; border-radius: 14px; padding: 8px 8px; }
    .tile button:hover { background-color: rgba(255,255,255,0.06); }
    .tile button.arrow { font-size: 18px; padding: 8px 10px; color: #9296ad; }
    button.circ { background-color: transparent; border: none; padding: 0; min-width: 34px; }
    button.circ label { font-family: "JetBrainsMono NF", "Symbols Nerd Font"; font-size: 16px; }
    button.nav { background-color: transparent; border: none; border-radius: 10px;
                 font-size: 20px; padding: 0 10px; min-width: 0; }
    button.nav:hover { background-color: #252536; }
    button.net { background-color: #181825; border: 1px solid transparent;
                 border-radius: 10px; padding: 7px 10px; }
    button.net:hover { background-color: #252536; }
    button.net.active { background-color: @ACCA@; border-color: @ACC@; }
    button.pri { background-color: @ACC@; color: #0d0d14; border: none;
                 border-radius: 10px; padding: 5px 14px; font-weight: bold; }
    button.sec { background-color: #252536; color: #c6c9df; border: none;
                 border-radius: 10px; padding: 5px 14px; }
    entry { background-color: #181825; color: #c6c9df; border: 1px solid #303044;
            border-radius: 8px; padding: 6px 8px; }
    .row { background-color: #181825; border-radius: 14px; }
    scale trough { min-height: 8px; border: none; border-radius: 4px;
                   background-image: none; background-color: #303044; }
    scale trough highlight { background-image: none; background-color: @ACC@;
                             border: none; border-radius: 4px; }
    scale slider { min-width: 16px; min-height: 16px; margin: -5px; border-radius: 8px;
                   background-image: none; background-color: #ffffff; border: none; }
    switch { background-color: #303044; border: none; border-radius: 12px; }
    switch:checked { background-color: @ACC@; }
    switch slider { background-color: #ffffff; border: none; border-radius: 10px; min-width: 20px; }
    scrolledwindow { background: transparent; }
    """.replace("@ACCA@", hex_rgba(acc, 0.28)).replace("@ACC@", acc)
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, 800)

    def bg(fn, *args):
        threading.Thread(target=fn, args=args, daemon=True).start()

    class Tile(Gtk.Box):
        def __init__(self, title, g_on, g_off, on_toggle, on_open):
            super().__init__(spacing=0)
            self.get_style_context().add_class("tile")
            self.g_on, self.g_off = g_on, g_off
            self.main = Gtk.Button()
            self.main.set_relief(Gtk.ReliefStyle.NONE)
            inner = Gtk.Box(spacing=10)
            self.ico = Gtk.Label(label=g_off)
            self.ico.get_style_context().add_class("ico")
            txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
            self.t = Gtk.Label(label=title, xalign=0)
            self.t.get_style_context().add_class("tt")
            self.s = Gtk.Label(label="", xalign=0)
            self.s.get_style_context().add_class("ss")
            for l in (self.t, self.s):
                l.set_ellipsize(Pango.EllipsizeMode.END)
                l.set_max_width_chars(10)
                txt.pack_start(l, False, False, 0)
            inner.pack_start(self.ico, False, False, 0)
            inner.pack_start(txt, True, True, 0)
            self.main.add(inner)
            self.main.connect("clicked", lambda *_: on_toggle())
            self.arrow = Gtk.Button.new_with_label("›")
            self.arrow.set_relief(Gtk.ReliefStyle.NONE)
            self.arrow.get_style_context().add_class("arrow")
            self.arrow.connect("clicked", lambda *_: on_open())
            self.pack_start(self.main, True, True, 0)
            self.pack_start(self.arrow, False, False, 0)

        def set_state(self, on, sub, available=True):
            ctx = self.get_style_context()
            (ctx.add_class if on else ctx.remove_class)("on")
            self.ico.set_text(self.g_on if on else self.g_off)
            self.s.set_text(sub)
            self.set_sensitive(available)

    MEDIA_CSS = """
    .media { background-color: #181825; border-radius: 14px; }
    .mtitle { font-weight: 700; font-size: 13px; color: #ffffff; }
    button.mbtn { background-image: none; background-color: transparent; border: none;
                  border-radius: 14px; box-shadow: none; min-width: 34px; min-height: 28px; padding: 0; }
    button.mbtn:hover { background-color: rgba(255,255,255,0.08); }
    button.mbtn.main { background-color: @ACC@; }
    button.mbtn.main:hover { background-color: @ACC@; }
    """
    mprov = Gtk.CssProvider()
    mprov.load_from_data(MEDIA_CSS.replace("@ACC@", acc).encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), mprov, 801)

    def media_icon(area, cr, kind, dark=False):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        cx, cy, sz = w / 2, h / 2, 5
        cr.set_source_rgb(*((0.05, 0.05, 0.08) if dark else (0.84, 0.85, 0.91)))
        if kind == "play":
            cr.move_to(cx - sz * 0.7, cy - sz)
            cr.line_to(cx + sz, cy)
            cr.line_to(cx - sz * 0.7, cy + sz)
            cr.close_path()
            cr.fill()
        elif kind == "pause":
            cr.rectangle(cx - sz * 0.85, cy - sz, sz * 0.6, 2 * sz)
            cr.rectangle(cx + sz * 0.25, cy - sz, sz * 0.6, 2 * sz)
            cr.fill()
        elif kind == "next":
            cr.move_to(cx - sz, cy - sz)
            cr.line_to(cx + sz * 0.4, cy)
            cr.line_to(cx - sz, cy + sz)
            cr.close_path()
            cr.fill()
            cr.rectangle(cx + sz * 0.6, cy - sz, sz * 0.4, 2 * sz)
            cr.fill()
        elif kind == "prev":
            cr.move_to(cx + sz, cy - sz)
            cr.line_to(cx - sz * 0.4, cy)
            cr.line_to(cx + sz, cy + sz)
            cr.close_path()
            cr.fill()
            cr.rectangle(cx - sz, cy - sz, sz * 0.4, 2 * sz)
            cr.fill()
        return False

    class MBtn(Gtk.Button):
        def __init__(self, kind, main=False):
            super().__init__()
            self.kind = kind
            self.main = main
            ctx = self.get_style_context()
            ctx.add_class("mbtn")
            if main:
                ctx.add_class("main")
            self.area = Gtk.DrawingArea()
            self.area.set_size_request(18, 18)
            self.area.connect("draw", lambda a, cr: media_icon(a, cr, self.kind, self.main))
            self.add(self.area)

        def set_kind(self, kind):
            self.kind = kind
            self.area.queue_draw()

    class MediaCard:
        def __init__(self, win):
            self.win = win
            self.player = ""
            self.path = None
            self.pix = None
            self.busy = False
            self.art_cache = {}

            self.box = Gtk.Box()
            self.box.get_style_context().add_class("media")
            self.box.set_no_show_all(True)

            inner = Gtk.Box(spacing=12)
            inner.set_margin_start(10)
            inner.set_margin_end(12)
            inner.set_margin_top(10)
            inner.set_margin_bottom(10)

            self.cover = Gtk.DrawingArea()
            self.cover.set_size_request(48, 48)
            self.cover.set_valign(Gtk.Align.CENTER)
            self.cover.connect("draw", self.draw_cover)

            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            col.set_valign(Gtk.Align.CENTER)
            self.title = Gtk.Label(label="", xalign=0)
            self.title.get_style_context().add_class("mtitle")
            self.title.set_ellipsize(Pango.EllipsizeMode.END)
            self.title.set_max_width_chars(24)

            btns = Gtk.Box(spacing=4)
            self.prev = MBtn("prev")
            self.play = MBtn("play", main=True)
            self.next = MBtn("next")
            self.prev.connect("clicked", lambda *_: self.ctl("previous"))
            self.play.connect("clicked", lambda *_: self.ctl("play-pause"))
            self.next.connect("clicked", lambda *_: self.ctl("next"))
            for b in (self.prev, self.play, self.next):
                btns.pack_start(b, False, False, 0)

            col.pack_start(self.title, False, False, 0)
            col.pack_start(btns, False, False, 0)
            inner.pack_start(self.cover, False, False, 0)
            inner.pack_start(col, True, True, 0)
            self.box.pack_start(inner, True, True, 0)

        def start(self):
            self.refresh()
            GLib.timeout_add(2000, self.tick)

        def tick(self):
            if self.win.alive:
                self.refresh()
            return self.win.alive

        def refresh(self):
            if self.busy:
                return
            self.busy = True
            def work():
                info, path = None, None
                try:
                    info = mpris_info()
                    if info:
                        url = info["art"]
                        if url not in self.art_cache:
                            self.art_cache[url] = fetch_art(url)
                        path = self.art_cache[url]
                except Exception:
                    pass
                self.busy = False
                GLib.idle_add(self.apply, info, path)
            threading.Thread(target=work, daemon=True).start()

        def apply(self, info, path):
            if not self.win.alive:
                return False
            if info is None:
                self.player = ""
                self.box.hide()
                self.box.set_no_show_all(True)
                return False
            self.player = info["player"]
            self.title.set_text(info["title"])
            self.play.set_kind("pause" if info["playing"] else "play")
            if path != self.path:
                self.path = path
                self.pix = None
                if path:
                    try:
                        self.pix = GdkPixbuf.Pixbuf.new_from_file(path)
                    except Exception:
                        self.pix = None
                self.cover.queue_draw()
            self.box.set_no_show_all(False)
            self.box.show_all()
            return False

        def ctl(self, cmd):
            if not self.player:
                return
            try:
                subprocess.Popen(["playerctl", "-p", self.player, cmd],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass
            GLib.timeout_add(300, lambda: (self.refresh(), False)[1])

        def draw_cover(self, area, cr):
            w, h = area.get_allocated_width(), area.get_allocated_height()
            r = 10
            cr.new_sub_path()
            cr.arc(w - r, r, r, -math.pi / 2, 0)
            cr.arc(w - r, h - r, r, 0, math.pi / 2)
            cr.arc(r, h - r, r, math.pi / 2, math.pi)
            cr.arc(r, r, r, math.pi, 1.5 * math.pi)
            cr.close_path()
            cr.clip()
            if self.pix is not None:
                pw, ph = self.pix.get_width(), self.pix.get_height()
                sc = max(w / pw, h / ph)
                cr.translate((w - pw * sc) / 2, (h - ph * sc) / 2)
                cr.scale(sc, sc)
                Gdk.cairo_set_source_pixbuf(cr, self.pix, 0, 0)
                cr.paint()
            else:
                cr.set_source_rgb(0.15, 0.15, 0.21)
                cr.paint()
                cr.set_source_rgb(0.42, 0.43, 0.51)
                cr.select_font_face("sans-serif")
                cr.set_font_size(22)
                cr.move_to(w / 2 - 7, h / 2 + 8)
                cr.show_text("♪")
            return False

    class Win(Gtk.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app)
            self.alive = True
            self.was_active = False
            self.dragging = 0
            self.updating = False
            self.last_user = {"b": 0.0, "v": 0.0}
            self.timers = {}
            self.muted = False
            self.bright = {"kind": None}
            self.writer = LatestWriter()
            self.wifi_dev = ""
            self.pw_ssid = ""
            self._wifi_sig = None
            self._bt_sig = None
            self._wifi_busy = False
            self._bt_busy = False
            self.status_timer = None
            self.set_resizable(False)
            self.set_default_size(WIDTH, -1)

            visual = self.get_screen().get_rgba_visual()
            if visual:
                self.set_visual(visual)

            if have_ls:
                GtkLayerShell.init_for_window(self)
                GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
                GtkLayerShell.set_exclusive_zone(self, -1)
                GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
                GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
                top, mon = place_info()
                if mon is not None:
                    display = Gdk.Display.get_default()
                    for i in range(display.get_n_monitors()):
                        g = display.get_monitor(i)
                        geo = g.get_geometry()
                        if geo.x == mon["x"] and geo.y == mon["y"]:
                            GtkLayerShell.set_monitor(self, g)
                            break
                GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, top)
                left = LEFT_OFFSET
                try:
                    if mon is not None:
                        cx = int(re.findall(r"-?\d+", sh("hyprctl", "cursorpos"))[0])
                        mw = int(mon["width"] / (mon.get("scale") or 1))
                        left = max(8, min(cx - mon["x"] - WIDTH // 2, mw - WIDTH - 8))
                except Exception:
                    pass
                GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, left)
                GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
                GtkLayerShell.set_namespace(self, "waybar-control")
            else:
                self.set_keep_above(True)
                self.set_position(Gtk.WindowPosition.CENTER)

            self.stack = Gtk.Stack()
            self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
            self.stack.set_transition_duration(160)
            self.stack.set_interpolate_size(True)
            self.stack.add_named(self.build_main(), "main")
            self.stack.add_named(self.build_wifi(), "wifi")
            self.stack.add_named(self.build_bt(), "bt")

            card = Gtk.Box()
            card.set_name("card")
            card.add(self.stack)
            self.add(card)

            self.connect("key-press-event", self.on_key)
            self.connect("notify::is-active", self.on_active)
            self.connect("destroy", lambda *_: setattr(self, "alive", False))
            GLib.timeout_add(2500, self.tick_main)
            GLib.timeout_add(4000, self.tick_lists)
            self.refresh_main()
            bg(self.init_brightness)

        def post_show(self):
            self.pw_box.hide()
            self.media.start()

        # ---------- общие ----------
        def vbox(self, spacing=8):
            b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)
            for side in ("top", "bottom", "start", "end"):
                getattr(b, f"set_margin_{side}")(12)
            b.set_size_request(WIDTH - 26, -1)
            return b

        def header(self, title, on_switch, on_refresh):
            h = Gtk.Box(spacing=6)
            back = Gtk.Button.new_with_label("‹")
            back.get_style_context().add_class("nav")
            back.connect("clicked", lambda *_: self.go("main"))
            lbl = Gtk.Label(label=title, xalign=0)
            lbl.get_style_context().add_class("hd")
            ref = Gtk.Button.new_with_label("⟳")
            ref.get_style_context().add_class("nav")
            ref.connect("clicked", lambda *_: on_refresh())
            sw = Gtk.Switch(valign=Gtk.Align.CENTER)
            sw.connect("notify::active", on_switch)
            h.pack_start(back, False, False, 0)
            h.pack_start(lbl, True, True, 0)
            h.pack_end(sw, False, False, 0)
            h.pack_end(ref, False, False, 0)
            return h, sw

        def list_area(self):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            sc = Gtk.ScrolledWindow()
            sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            sc.set_min_content_height(LIST_HEIGHT)
            sc.add(box)
            return box, sc

        def clear(self, box):
            for ch in box.get_children():
                box.remove(ch)

        def dim_label(self, text):
            l = Gtk.Label(label=text, xalign=0.5)
            l.get_style_context().add_class("ss")
            l.set_margin_top(20)
            return l

        def set_status(self, label, text, keep=0):
            label.set_text(text)
            if self.status_timer:
                GLib.source_remove(self.status_timer)
                self.status_timer = None
            if text and keep:
                def clr():
                    self.status_timer = None
                    label.set_text("")
                    return False
                self.status_timer = GLib.timeout_add(keep, clr)

        def go(self, name):
            self.stack.set_visible_child_name(name)
            if name != "wifi":
                self.pw_box.hide()
            if name == "wifi":
                self.refresh_wifi()
            elif name == "bt":
                self.refresh_bt()

        def on_key(self, w, e):
            if e.keyval == Gdk.KEY_Escape:
                if self.stack.get_visible_child_name() != "main":
                    self.go("main")
                else:
                    self.destroy()
                return True
            return False

        def on_active(self, *_):
            if self.is_active():
                self.was_active = True
            elif self.was_active and not self.dragging:
                self.destroy()

        def debounce(self, key, fn, delay=60):
            if key in self.timers:
                GLib.source_remove(self.timers[key])
            def go():
                self.timers.pop(key, None)
                fn()
                return False
            self.timers[key] = GLib.timeout_add(delay, go)

        # ---------- главная страница ----------
        def build_main(self):
            page = self.vbox()
            tiles = Gtk.Box(spacing=8, homogeneous=True)
            self.wifi_t = Tile("Wi-Fi", G_WIFI, G_WIFI_OFF, self.toggle_wifi, lambda: self.go("wifi"))
            self.bt_t = Tile("Bluetooth", G_BT, G_BT_OFF, self.toggle_bt, lambda: self.go("bt"))
            tiles.pack_start(self.wifi_t, True, True, 0)
            tiles.pack_start(self.bt_t, True, True, 0)
            page.pack_start(tiles, False, False, 0)

            self.b_scale, self.b_pct = self.make_scale()
            self.b_scale.set_sensitive(False)
            page.pack_start(self.make_row(self.make_ico(G_SUN), self.b_scale, self.b_pct), False, False, 0)
            self.b_scale.connect("value-changed", self.on_brightness)
            self.b_hint = Gtk.Label(label="Определяю монитор…", xalign=0)
            self.b_hint.get_style_context().add_class("ss")
            self.b_hint.set_line_wrap(True)
            page.pack_start(self.b_hint, False, False, 0)

            self.v_scale, self.v_pct = self.make_scale()
            self.v_btn = Gtk.Button()
            self.v_btn.get_style_context().add_class("circ")
            self.v_ico = Gtk.Label(label=G_VOL["high"])
            self.v_btn.add(self.v_ico)
            self.v_btn.connect("clicked", self.toggle_mute)
            page.pack_start(self.make_row(self.v_btn, self.v_scale, self.v_pct), False, False, 0)
            self.v_scale.connect("value-changed", self.on_volume)
            self.media = MediaCard(self)
            page.pack_start(self.media.box, False, False, 0)
            return page

        def make_ico(self, glyph):
            l = Gtk.Label(label=glyph)
            l.get_style_context().add_class("ico")
            return l

        def make_scale(self):
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
            sc.set_draw_value(False)
            sc.set_hexpand(True)
            sc.connect("button-press-event", lambda *_: setattr(self, "dragging", self.dragging + 1) or False)
            sc.connect("button-release-event", lambda *_: setattr(self, "dragging", max(0, self.dragging - 1)) or False)
            pct = Gtk.Label(label="")
            pct.get_style_context().add_class("pct")
            return sc, pct

        def make_row(self, icon, scale, pct):
            row = Gtk.Box()
            row.get_style_context().add_class("row")
            inner = Gtk.Box(spacing=8)
            inner.set_margin_start(8)
            inner.set_margin_end(10)
            inner.set_margin_top(6)
            inner.set_margin_bottom(6)
            inner.pack_start(icon, False, False, 0)
            inner.pack_start(scale, True, True, 0)
            inner.pack_start(pct, False, False, 0)
            row.pack_start(inner, True, True, 0)
            return row

        def toggle_wifi(self):
            on = not self.wifi_on
            self.wifi_on = on
            self.wifi_t.set_state(on, "Включается…" if on else "Выключен")
            bg(self.set_wifi_power, on)
        def toggle_bt(self):
            if self.bt_on is None:
                return
            on = not self.bt_on
            self.bt_on = on
            self.bt_t.set_state(on, "Включается…" if on else "Выключен")
            def work():
                if on:
                    sh_rc("rfkill", "unblock", "bluetooth", timeout=5)
                sh_rc("bluetoothctl", "power", "on" if on else "off", timeout=10)
                GLib.idle_add(self.later_refresh)
            bg(work)

        def later_refresh(self, delay=1500):
            GLib.timeout_add(delay, self.refresh_all)
            return False

        def refresh_all(self):
            if self.alive:
                self.refresh_main()
                self.refresh_current_list()
            return False

        def toggle_mute(self, *_):
            self.muted = not self.muted
            run("pactl", "set-sink-mute", "@DEFAULT_SINK@", "1" if self.muted else "0")
            self.v_ico.set_text(vol_glyph(self.v_scale.get_value(), self.muted))
            self.last_user["v"] = time.time()

        def on_volume(self, scale):
            v = int(scale.get_value())
            self.v_pct.set_text(f"{v}%")
            self.v_ico.set_text(vol_glyph(v, self.muted))
            if self.updating:
                return
            self.last_user["v"] = time.time()
            self.debounce("v", lambda: run("pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{v}%"))

        def on_brightness(self, scale):
            v = int(scale.get_value())
            self.b_pct.set_text(f"{v}%")
            if self.updating:
                return
            self.last_user["b"] = time.time()
            b = self.bright
            if b.get("kind") == "ddc":
                bus, mx = b["bus"], b["max"]
                self.debounce("b", lambda: self.writer.put(lambda val: ddc_set(bus, val, mx), v), 250)
            elif b.get("kind") == "bl":
                self.debounce("b", lambda: run("brightnessctl", "set", f"{max(1, v)}%"))

        def init_brightness(self):
            res = probe_brightness()
            GLib.idle_add(self.apply_brightness, res)

        def apply_brightness(self, res):
            if not self.alive:
                return False
            self.bright = res
            if res.get("kind"):
                self.updating = True
                self.b_scale.set_value(res["value"])
                self.b_pct.set_text(f"{res['value']}%")
                self.updating = False
                self.b_scale.set_sensitive(True)
                self.b_hint.set_visible(False)
            else:
                self.b_scale.set_sensitive(False)
                self.b_hint.set_text(res.get("msg", ""))
            return False

        # ---------- опрос главной ----------
        wifi_on = False
        bt_on = None

        def tick_main(self):
            if self.alive and self.stack.get_visible_child_name() == "main":
                self.refresh_main()
            return self.alive

        def refresh_main(self):
            def work():
                data = (wifi_state(), bt_state(), get_volume())
                GLib.idle_add(self.apply_main, data)
            bg(work)

        def apply_main(self, data):
            if not self.alive:
                return False
            (w_on, w_name), (b_on, b_name), (vol, muted) = data
            self.wifi_on = w_on
            self.wifi_t.set_state(w_on, (w_name or "Не подключён") if w_on else "Выключен")
            self.bt_on = b_on
            if b_on is None:
                self.bt_t.set_state(False, "Недоступно", available=False)
            else:
                self.bt_t.set_state(b_on, (b_name or "Включён") if b_on else "Выключен")
            if vol is not None and not self.dragging and time.time() - self.last_user["v"] > 1.5:
                self.updating = True
                self.muted = muted
                self.v_scale.set_value(vol)
                self.v_pct.set_text(f"{vol}%")
                self.v_ico.set_text(vol_glyph(vol, muted))
                self.updating = False
            return False

        # ---------- страница Wi-Fi ----------
        def build_wifi(self):
            page = self.vbox()
            head, self.wifi_sw = self.header("Wi-Fi", self.on_wifi_switch, self.scan_wifi)
            page.pack_start(head, False, False, 0)
            self.wifi_list, sc = self.list_area()
            page.pack_start(sc, False, False, 0)

            self.pw_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            self.pw_label = Gtk.Label(label="", xalign=0)
            self.pw_label.get_style_context().add_class("ss")
            self.pw_entry = Gtk.Entry()
            self.pw_entry.set_visibility(False)
            self.pw_entry.set_placeholder_text("Пароль")
            self.pw_entry.connect("activate", lambda *_: self.submit_password())
            btns = Gtk.Box(spacing=8)
            ok = Gtk.Button.new_with_label("Подключить")
            ok.get_style_context().add_class("pri")
            ok.connect("clicked", lambda *_: self.submit_password())
            cancel = Gtk.Button.new_with_label("Отмена")
            cancel.get_style_context().add_class("sec")
            cancel.connect("clicked", lambda *_: self.pw_box.hide())
            btns.pack_end(ok, False, False, 0)
            btns.pack_end(cancel, False, False, 0)
            for w in (self.pw_label, self.pw_entry, btns):
                self.pw_box.pack_start(w, False, False, 0)
            page.pack_start(self.pw_box, False, False, 0)

            self.wifi_status = Gtk.Label(label="", xalign=0)
            self.wifi_status.get_style_context().add_class("ss")
            self.wifi_status.set_line_wrap(True)
            page.pack_start(self.wifi_status, False, False, 0)
            hint = Gtk.Label(label="Клик: подключить/отключить · ПКМ: забыть сеть", xalign=0)
            hint.get_style_context().add_class("ss")
            page.pack_start(hint, False, False, 0)
            return page

        def set_wifi_power(self, on):
            if on:
                sh_rc("rfkill", "unblock", "wifi", timeout=5)
            iw("device", wifi_dev(), "set-property", "Powered", "on" if on else "off")
            GLib.idle_add(self.later_refresh)

        def on_wifi_switch(self, sw, _):
            if self.updating:
                return
            bg(self.set_wifi_power, sw.get_active())
        def scan_wifi(self):
            self.set_status(self.wifi_status, "Поиск сетей…", 6000)
            def work():
                iw("station", wifi_dev(), "scan")
                time.sleep(3)
                GLib.idle_add(self.refresh_wifi)
            bg(work)
        def refresh_wifi(self):
            if self._wifi_busy:
                return False
            self._wifi_busy = True
            def work():
                try:
                    data = (wifi_dev(), *wifi_data())
                finally:
                    self._wifi_busy = False
                GLib.idle_add(self.fill_wifi, data)
            bg(work)
            return False

        def fill_wifi(self, data):
            if not self.alive:
                return False
            dev, on, rows = data
            self.wifi_dev = dev
            self.updating = True
            self.wifi_sw.set_active(on)
            self.updating = False
            sig = (on, tuple((r["ssid"], r["signal"] // 10, r["active"], r["saved"]) for r in rows))
            if sig == self._wifi_sig:
                return False
            self._wifi_sig = sig
            self.clear(self.wifi_list)
            if not on:
                self.wifi_list.pack_start(self.dim_label("Wi-Fi выключен"), False, False, 0)
            elif not rows:
                self.wifi_list.pack_start(self.dim_label("Сети не найдены, нажми ⟳"), False, False, 0)
            for r in rows:
                self.wifi_list.pack_start(self.net_row(r), False, False, 0)
            self.wifi_list.show_all()
            return False

        def net_row(self, r):
            btn = Gtk.Button()
            btn.get_style_context().add_class("net")
            if r["active"]:
                btn.get_style_context().add_class("active")
            box = Gtk.Box(spacing=8)
            s = Gtk.Label(label=bars(r["signal"]), xalign=0)
            s.get_style_context().add_class("sigl")
            name = Gtk.Label(label=r["ssid"], xalign=0)
            name.set_ellipsize(Pango.EllipsizeMode.END)
            name.set_max_width_chars(24)
            tail = Gtk.Label(label="✓" if r["active"] else (G_LOCK if r["secured"] else ""))
            tail.get_style_context().add_class("lock")
            box.pack_start(s, False, False, 0)
            box.pack_start(name, True, True, 0)
            box.pack_end(tail, False, False, 0)
            btn.add(box)
            btn.connect("clicked", lambda *_, r=r: self.on_net(r))
            btn.connect("button-press-event",
                        lambda w, e, r=r: (self.forget_net(r), True)[1] if e.button == 3 else False)
            return btn

        def on_net(self, r):
            ssid = r["ssid"]
            if r["active"]:
                self.set_status(self.wifi_status, "Отключение…")
                bg(self.do_wifi_disconnect)
            elif r["saved"] or not r["secured"]:
                self.set_status(self.wifi_status, f"Подключение к {ssid}…")
                bg(self.do_wifi_connect, ssid, None, r["saved"])
            else:
                self.pw_ssid = ssid
                self.pw_label.set_text(f"Пароль для «{ssid}»")
                self.pw_entry.set_text("")
                self.pw_box.show_all()
                self.pw_entry.grab_focus()

        def submit_password(self):
            pw, ssid = self.pw_entry.get_text(), self.pw_ssid
            if not pw or not ssid:
                return
            self.pw_box.hide()
            self.set_status(self.wifi_status, f"Подключение к {ssid}…")
            bg(self.do_wifi_connect, ssid, pw, False)

        def do_wifi_connect(self, ssid, pw, saved):
            dev = wifi_dev()
            cmd = ["iwctl"]
            if pw:
                cmd.append("--passphrase=" + pw)
            cmd += ["station", dev, "connect", ssid]
            rc, out = sh_rc(*cmd, timeout=40)
            ok = False
            for _ in range(10):
                if wifi_state()[1] == ssid:
                    ok = True
                    break
                time.sleep(0.5)
            if not ok and pw:
                iw("known-networks", ssid, "forget")      # не оставлять битый профиль
            msg = "Подключено" if ok else "Не удалось: " + short_err(ANSI.sub("", out))
            GLib.idle_add(self.wifi_done, msg)
        def do_wifi_disconnect(self):
            rc, out = iw("station", wifi_dev(), "disconnect")
            GLib.idle_add(self.wifi_done,
                          "Отключено" if rc == 0 else "Не удалось: " + short_err(ANSI.sub("", out)))
        def forget_net(self, r):
            if not r["saved"]:
                return
            self.set_status(self.wifi_status, f"Забываю «{r['ssid']}»…")
            def work():
                rc, out = iw("known-networks", r["ssid"], "forget")
                GLib.idle_add(self.wifi_done,
                              "Сеть забыта" if rc == 0 else "Не удалось: " + short_err(ANSI.sub("", out)))
            bg(work)
        def wifi_done(self, msg):
            if self.alive:
                self.set_status(self.wifi_status, msg, 6000)
                self._wifi_sig = None
                self.later_refresh(800)
            return False

        # ---------- страница Bluetooth ----------
        def build_bt(self):
            page = self.vbox()
            head, self.bt_sw = self.header("Bluetooth", self.on_bt_switch, self.scan_bt)
            page.pack_start(head, False, False, 0)
            self.bt_list, sc = self.list_area()
            page.pack_start(sc, False, False, 0)
            self.bt_status = Gtk.Label(label="", xalign=0)
            self.bt_status.get_style_context().add_class("ss")
            self.bt_status.set_line_wrap(True)
            page.pack_start(self.bt_status, False, False, 0)
            hint = Gtk.Label(label="Клик: подключить/отключить · ПКМ: забыть устройство", xalign=0)
            hint.get_style_context().add_class("ss")
            page.pack_start(hint, False, False, 0)
            return page

        def on_bt_switch(self, sw, _):
            if self.updating:
                return
            on = sw.get_active()
            def work():
                if on:
                    sh_rc("rfkill", "unblock", "bluetooth", timeout=5)
                sh_rc("bluetoothctl", "power", "on" if on else "off", timeout=10)
                GLib.idle_add(self.later_refresh)
            bg(work)

        def scan_bt(self):
            self.set_status(self.bt_status, "Поиск устройств (8 сек)…", 9000)
            def work():
                sh_rc("bluetoothctl", "--timeout", "8", "scan", "on", timeout=15)
                GLib.idle_add(self.refresh_bt)
            bg(work)

        def refresh_bt(self):
            if self._bt_busy:
                return False
            self._bt_busy = True
            def work():
                try:
                    data = bt_data()
                finally:
                    self._bt_busy = False
                GLib.idle_add(self.fill_bt, data)
            bg(work)
            return False

        def fill_bt(self, data):
            if not self.alive:
                return False
            on, devs = data
            self.updating = True
            self.bt_sw.set_active(bool(on))
            self.bt_sw.set_sensitive(on is not None)
            self.updating = False
            sig = (on, tuple((d["mac"], d["connected"], d["paired"]) for d in devs))
            if sig == self._bt_sig:
                return False
            self._bt_sig = sig
            self.clear(self.bt_list)
            if on is None:
                self.bt_list.pack_start(self.dim_label("Bluetooth недоступен"), False, False, 0)
            elif not on:
                self.bt_list.pack_start(self.dim_label("Bluetooth выключен"), False, False, 0)
            elif not devs:
                self.bt_list.pack_start(self.dim_label("Устройства не найдены, нажми ⟳"), False, False, 0)
            for d in devs:
                self.bt_list.pack_start(self.bt_row(d), False, False, 0)
            self.bt_list.show_all()
            return False

        def bt_row(self, d):
            btn = Gtk.Button()
            btn.get_style_context().add_class("net")
            if d["connected"]:
                btn.get_style_context().add_class("active")
            box = Gtk.Box(spacing=8)
            name = Gtk.Label(label=d["name"], xalign=0)
            name.set_ellipsize(Pango.EllipsizeMode.END)
            name.set_max_width_chars(24)
            state = "Подключено" if d["connected"] else ("Сопряжено" if d["paired"] else "")
            tail = Gtk.Label(label=state)
            tail.get_style_context().add_class("ss")
            box.pack_start(name, True, True, 0)
            box.pack_end(tail, False, False, 0)
            btn.add(box)
            btn.connect("clicked", lambda *_, d=d: self.on_bt(d))
            btn.connect("button-press-event",
                        lambda w, e, d=d: (self.forget_bt(d), True)[1] if e.button == 3 else False)
            return btn

        def on_bt(self, d):
            if d["connected"]:
                self.set_status(self.bt_status, f"Отключение {d['name']}…")
                def work():
                    rc, out = sh_rc("bluetoothctl", "disconnect", d["mac"], timeout=15)
                    GLib.idle_add(self.bt_done, "Отключено" if rc == 0 else "Не удалось: " + short_err(out))
            else:
                self.set_status(self.bt_status, f"Подключение к {d['name']}…")
                def work():
                    if not d["paired"]:
                        sh_rc("bluetoothctl", "pair", d["mac"], timeout=40)
                        sh_rc("bluetoothctl", "trust", d["mac"], timeout=10)
                    rc, out = sh_rc("bluetoothctl", "connect", d["mac"], timeout=30)
                    GLib.idle_add(self.bt_done, "Подключено" if rc == 0 else "Не удалось: " + short_err(out))
            bg(work)

        def forget_bt(self, d):
            if not d["paired"] and not d["connected"]:
                return
            self.set_status(self.bt_status, f"Забываю {d['name']}…")
            def work():
                rc, out = sh_rc("bluetoothctl", "remove", d["mac"], timeout=15)
                GLib.idle_add(self.bt_done, "Устройство забыто" if rc == 0 else "Не удалось: " + short_err(out))
            bg(work)

        def bt_done(self, msg):
            if self.alive:
                self.set_status(self.bt_status, msg, 6000)
                self._bt_sig = None
                self.later_refresh(800)
            return False

        # ---------- периодическое обновление списков ----------
        def refresh_current_list(self):
            name = self.stack.get_visible_child_name()
            if name == "wifi":
                self.refresh_wifi()
            elif name == "bt":
                self.refresh_bt()

        def tick_lists(self):
            if self.alive:
                self.refresh_current_list()
            return self.alive

    class App(Gtk.Application):
        def __init__(self):
            super().__init__(application_id="local.waybar.controlcenter")
            self.win = None

        def do_activate(self):
            if self.win:                     # повторный клик закрывает окно
                self.win.destroy()
                return
            self.win = Win(self)
            self.win.connect("destroy", lambda *_: setattr(self, "win", None))
            self.win.show_all()
            self.win.post_show()

    App().run([sys.argv[0]])


if __name__ == "__main__":
    run_gui()
