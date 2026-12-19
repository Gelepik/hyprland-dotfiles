#!/usr/bin/env python3
"""Меню для Waybar:  waybar-menu.py power | stats
   Повторный запуск, Esc или клик мимо окна закрывают его."""
import glob, json, os, re, shutil, subprocess, sys, threading, time

HOME = os.path.expanduser("~")
ACCENT = f"{HOME}/.config/waybar/accent.json"
MODE = sys.argv[1] if len(sys.argv) > 1 else "power"
GAP = 4               # зазор между панелью и окном
BAR_FALLBACK = 42     # отступ сверху, если высоту панели узнать не удалось
WIDTH = {"power": 230, "stats": 330}.get(MODE, 260)


def sh(*cmd, timeout=3):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout.strip()
    except Exception:
        return ""


def load_accent():
    try:
        c = json.load(open(ACCENT)).get("color", "")
        if re.fullmatch(r"#[0-9a-fA-F]{6}", c):
            return c
    except Exception:
        pass
    return "#c9631e"


def place_info():
    """(отступ сверху, монитор под курсором, x курсора)."""
    top, mon, cx = BAR_FALLBACK, None, None
    try:
        x, y = (int(v) for v in re.findall(r"-?\d+", sh("hyprctl", "cursorpos"))[:2])
        cx = x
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
                        top = l["y"] + l["h"] + GAP
    except Exception:
        pass
    return top, mon, cx


# ---------- питание ----------
def power_items():
    items = []
    locker = shutil.which("hyprlock") or shutil.which("swaylock")
    if locker:
        items.append(("lock", "\uf023", "Заблокировать", False))
    items += [
        ("logout", "\uf2f5", "Выйти из сессии", True),
        ("suspend", "\uf186", "Сон", False),
        ("reboot", "\uf021", "Перезагрузка", True),
        ("poweroff", "\uf011", "Выключение", True),
    ]
    return items


def power_cmd(key):
    if key == "lock":
        return [shutil.which("hyprlock") and "hyprlock" or "swaylock"]
    if key == "logout":
        if shutil.which("hyprshutdown"):
            return ["hyprshutdown"]
        return ["hyprctl", "dispatch", "hl.dsp.exit()"]
    if key == "suspend":
        return ["systemctl", "suspend"]
    if key == "reboot":
        return ["systemctl", "reboot"]
    return ["systemctl", "poweroff"]


# ---------- статистика ----------
def read_cpu():
    try:
        v = [int(x) for x in open("/proc/stat").readline().split()[1:9]]
        return sum(v), v[3] + v[4]
    except Exception:
        return None


def cpu_temp():
    for hw in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            name = open(hw + "/name").read().strip()
        except Exception:
            continue
        if name in ("k10temp", "coretemp", "zenpower", "cpu_thermal"):
            for f in sorted(glob.glob(hw + "/temp*_input")):
                try:
                    return int(open(f).read()) / 1000
                except Exception:
                    pass
    for z in glob.glob("/sys/class/thermal/thermal_zone*"):
        try:
            if "x86_pkg" in open(z + "/type").read():
                return int(open(z + "/temp").read()) / 1000
        except Exception:
            pass
    return None


def meminfo():
    d = {}
    try:
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1)
            d[k] = int(v.split()[0])
    except Exception:
        pass
    return d


def uptime_text():
    try:
        s = int(float(open("/proc/uptime").read().split()[0]))
    except Exception:
        return ""
    d, h, m = s // 86400, (s % 86400) // 3600, (s % 3600) // 60
    parts = []
    if d:
        parts.append(f"{d} д")
    if h:
        parts.append(f"{h} ч")
    parts.append(f"{m} мин")
    return "Работает: " + " ".join(parts)


def battery_info():
    for b in glob.glob("/sys/class/power_supply/BAT*"):
        try:
            cap = int(open(b + "/capacity").read())
            st = open(b + "/status").read().strip()
        except Exception:
            continue
        ru = {"Charging": "заряжается", "Discharging": "разряжается", "Full": "заряжена",
              "Not charging": "не заряжается"}.get(st, st.lower())
        return cap, ru
    return None


def gpu_info():
    if not shutil.which("nvidia-smi"):
        return None
    out = sh("nvidia-smi", "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits", timeout=6)
    try:
        name, util, temp, mu, mt = [x.strip() for x in out.splitlines()[0].split(",")]
        return name, float(util), float(temp), float(mu), float(mt)
    except Exception:
        return None


def gib(kb):
    return f"{kb / 1048576:.1f}"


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
    from gi.repository import Gtk, Gdk, GLib

    acc = load_accent()
    CSS = """
    window { background: transparent; }
    #card { background-color: rgba(12,12,18,1.0); border: 1px solid rgba(255,255,255,0.08);
            border-radius: 18px; }
    label { color: #d7dae8; }
    .big { font-weight: 800; font-size: 16px; color: #ffffff; }
    .sub { font-size: 11px; color: #6b6d83; }
    .gl { font-family: "JetBrainsMono NF", "Symbols Nerd Font"; font-size: 16px;
          color: @ACC@; min-width: 26px; }
    button.item { background-image: none; background-color: transparent; border: 1px solid transparent;
                  border-radius: 12px; padding: 10px 12px; box-shadow: none; }
    button.item:hover { background-color: rgba(255,255,255,0.06); }
    button.item.armed { background-color: rgba(243,139,168,0.16); border-color: #f38ba8; }
    button.item.armed label { color: #f38ba8; }
    .rt { font-size: 12px; font-weight: 700; color: #d7dae8; }
    .rv { font-size: 12px; color: #8b8da3; }
    progressbar trough { min-height: 6px; border: none; border-radius: 3px;
                         background-color: rgba(255,255,255,0.08); }
    progressbar progress { min-height: 6px; border: none; border-radius: 3px;
                           background-image: none; background-color: @ACC@; }
    progressbar.warn progress { background-color: #f38ba8; }
    separator { background-color: rgba(255,255,255,0.06); min-height: 1px; }
    """.replace("@ACC@", acc)
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, 800)

    def lbl(text, cls=None, xalign=0.0):
        l = Gtk.Label(label=text, xalign=xalign)
        if cls:
            l.get_style_context().add_class(cls)
        return l

    def vbox(spacing=0):
        return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)

    class Row:
        def __init__(self, title):
            self.box = vbox(5)
            top = Gtk.Box()
            self.t = lbl(title, "rt")
            self.v = lbl("", "rv", 1.0)
            top.pack_start(self.t, True, True, 0)
            top.pack_end(self.v, False, False, 0)
            self.bar = Gtk.ProgressBar()
            self.box.pack_start(top, False, False, 0)
            self.box.pack_start(self.bar, False, False, 0)

        def set(self, frac, text, warn=False):
            self.bar.set_fraction(max(0.0, min(1.0, frac)))
            self.v.set_text(text)
            ctx = self.bar.get_style_context()
            (ctx.add_class if warn else ctx.remove_class)("warn")

        def hide(self):
            self.box.set_no_show_all(True)
            self.box.hide()

        def show(self):
            self.box.set_no_show_all(False)
            self.box.show_all()

    class Popup(Gtk.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app)
            self.was_active = False
            self.alive = True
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
                top, mon, cx = place_info()
                left = 8
                if mon is not None:
                    display = Gdk.Display.get_default()
                    for i in range(display.get_n_monitors()):
                        g = display.get_monitor(i)
                        geo = g.get_geometry()
                        if geo.x == mon["x"] and geo.y == mon["y"]:
                            GtkLayerShell.set_monitor(self, g)
                            break
                    if cx is not None:
                        mw = int(mon["width"] / (mon.get("scale") or 1))
                        left = max(8, min(cx - mon["x"] - WIDTH // 2, mw - WIDTH - 8))
                GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, top)
                GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, left)
                GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
                GtkLayerShell.set_namespace(self, "waybar-menu-" + MODE)
            else:
                self.set_keep_above(True)
                self.set_position(Gtk.WindowPosition.CENTER)

            self.card = Gtk.Box()
            self.card.set_name("card")
            self.add(self.card)
            self.connect("key-press-event",
                         lambda w, e: w.destroy() if e.keyval == Gdk.KEY_Escape else False)
            self.connect("notify::is-active", self.on_active)
            self.connect("destroy", lambda *_: setattr(self, "alive", False))

        def on_active(self, *_):
            if self.is_active():
                self.was_active = True
            elif self.was_active:
                self.destroy()

    class PowerMenu(Popup):
        def __init__(self, app):
            super().__init__(app)
            body = vbox(2)
            for sd in ("top", "bottom", "start", "end"):
                getattr(body, f"set_margin_{sd}")(8)
            self.armed = None
            self.arm_timer = None
            self.items = {}
            for key, glyph, text, danger in power_items():
                b = Gtk.Button()
                b.get_style_context().add_class("item")
                row = Gtk.Box(spacing=12)
                t = lbl(text)
                row.pack_start(lbl(glyph, "gl"), False, False, 0)
                row.pack_start(t, True, True, 0)
                b.add(row)
                b.connect("clicked", lambda *_, k=key: self.on_click(k))
                self.items[key] = (b, t, text, danger)
                body.pack_start(b, False, False, 0)
            self.card.add(body)

        def disarm(self):
            if self.armed in self.items:
                b, t, text, _ = self.items[self.armed]
                t.set_text(text)
                b.get_style_context().remove_class("armed")
            self.armed = None
            self.arm_timer = None
            return False

        def on_click(self, key):
            b, t, text, danger = self.items[key]
            if danger and self.armed != key:
                self.disarm()
                self.armed = key
                t.set_text("Нажми ещё раз")
                b.get_style_context().add_class("armed")
                self.arm_timer = GLib.timeout_add(3000, self.disarm)
                return
            try:
                subprocess.Popen(power_cmd(key), stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
            except Exception:
                pass
            self.destroy()

    class StatsMenu(Popup):
        def __init__(self, app):
            super().__init__(app)
            body = vbox(12)
            for sd in ("top", "bottom", "start", "end"):
                getattr(body, f"set_margin_{sd}")(16)
            body.set_size_request(WIDTH - 34, -1)

            head = vbox(2)
            head.pack_start(lbl("Система", "big"), False, False, 0)
            self.up = lbl("", "sub")
            head.pack_start(self.up, False, False, 0)
            body.pack_start(head, False, False, 0)

            self.cpu = Row("Процессор")
            self.mem = Row("Память")
            self.gpu = Row("Видеокарта")
            self.vram = Row("Видеопамять")
            self.disks = [("/", Row("Системный диск"))]
            try:
                if os.path.isdir("/mnt/disk") and os.path.ismount("/mnt/disk"):
                    self.disks.append(("/mnt/disk", Row("Внешний диск")))
            except Exception:
                pass
            self.bat = Row("Батарея") if battery_info() else None

            rows = [self.cpu, self.mem, self.gpu, self.vram] + [r for _, r in self.disks]
            if self.bat:
                rows.append(self.bat)
            for r in rows:
                body.pack_start(r.box, False, False, 0)
            self.card.add(body)

            self.prev = read_cpu()
            self.gpu_busy = False
            self.update()
            GLib.timeout_add(400, self.once)
            GLib.timeout_add(2000, self.loop)

        def show_all(self):
            super().show_all()
            self.gpu.hide()
            self.vram.hide()

        def once(self):
            self.update()
            return False

        def loop(self):
            if self.alive:
                self.update()
            return self.alive

        def update(self):
            self.up.set_text(uptime_text())

            cur = read_cpu()
            usage = 0.0
            if cur and self.prev:
                dt, di = cur[0] - self.prev[0], cur[1] - self.prev[1]
                usage = 100.0 * (dt - di) / dt if dt > 0 else 0.0
            self.prev = cur or self.prev
            t = cpu_temp()
            self.cpu.set(usage / 100, f"{usage:.0f}%" + (f"  ·  {t:.0f}°C" if t else ""),
                         usage > 90 or bool(t and t > 85))

            mi = meminfo()
            total, avail = mi.get("MemTotal", 0), mi.get("MemAvailable", 0)
            if total:
                used = total - avail
                self.mem.set(used / total, f"{gib(used)} / {gib(total)} ГБ", used / total > 0.9)

            for path, row in self.disks:
                try:
                    du = shutil.disk_usage(path)
                    row.set(du.used / du.total, f"{du.used / 1e9:.0f} / {du.total / 1e9:.0f} ГБ",
                            du.used / du.total > 0.92)
                except Exception:
                    row.set(0, "недоступен")

            if self.bat:
                bi = battery_info()
                if bi:
                    self.bat.set(bi[0] / 100, f"{bi[0]}%  ·  {bi[1]}", bi[0] < 15 and "разряж" in bi[1])

            if not self.gpu_busy and shutil.which("nvidia-smi"):
                self.gpu_busy = True
                threading.Thread(target=self.gpu_worker, daemon=True).start()

        def gpu_worker(self):
            info = gpu_info()
            self.gpu_busy = False
            if info:
                GLib.idle_add(self.apply_gpu, info)

        def apply_gpu(self, info):
            if not self.alive:
                return False
            name, util, temp, mu, mt = info
            self.gpu.t.set_text(name if len(name) < 28 else "Видеокарта")
            self.gpu.set(util / 100, f"{util:.0f}%  ·  {temp:.0f}°C", util > 95 or temp > 85)
            self.vram.set(mu / mt if mt else 0, f"{mu / 1024:.1f} / {mt / 1024:.1f} ГБ",
                          bool(mt and mu / mt > 0.92))
            self.gpu.show()
            self.vram.show()
            return False

    class App(Gtk.Application):
        def __init__(self):
            super().__init__(application_id="local.waybar.menu." + MODE)
            self.win = None

        def do_activate(self):
            if self.win:                       # повторный клик закрывает окно
                self.win.destroy()
                return
            self.win = StatsMenu(self) if MODE == "stats" else PowerMenu(self)
            self.win.connect("destroy", lambda *_: setattr(self, "win", None))
            self.win.show_all()

    App().run([sys.argv[0]])


if __name__ == "__main__":
    if MODE not in ("power", "stats"):
        sys.exit("использование: waybar-menu.py power | stats")
    run_gui()
