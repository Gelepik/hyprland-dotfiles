#!/usr/bin/env python3
"""Календарь для Waybar (клик по времени). Открывается под часами, на русском.
   Повторный запуск или Esc закрывают окно."""
import glob, json, os, re, subprocess, sys
from datetime import date, timedelta

HOME = os.path.expanduser("~")
ACCENT = f"{HOME}/.config/waybar/accent.json"

# ---- настройки ----
WIDTH = 300
GAP = 4               # зазор между панелью и окном
BAR_FALLBACK = 28     # отступ сверху, если высоту панели узнать не удалось

MONTHS = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август",
          "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
WD = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


def sh(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout.strip()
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


def hex_rgba(c, a):
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{a})"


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
    from gi.repository import Gtk, Gdk

    acc = load_accent()
    CSS = """
    window { background: transparent; }
    #card { background-color: rgba(12,12,18,0.97);
            border: 1px solid rgba(255,255,255,0.08); border-radius: 16px; }
    label { color: #d7dae8; }
    .month { color: @ACC@; font-weight: bold; font-size: 15px; }
    .wd { color: #6b6d83; font-size: 11px; }
    .wd.we { color: @ACC@; }
    button { background-image: none; background-color: rgba(255,255,255,0.04); color: #d7dae8;
             border: 1px solid transparent; border-radius: 10px; padding: 4px 10px; box-shadow: none; }
    button:hover { background-color: rgba(255,255,255,0.10); }
    button.day { min-width: 36px; min-height: 30px; padding: 0; }
    button.day.other { color: #4a4c60; background-color: transparent; }
    button.day.we { color: @ACC@; }
    button.day.today { border-color: @ACC@; }
    button.day.sel { background-color: @ACCA@; }
    button.nav { padding: 2px 10px; background-color: transparent; font-size: 16px; }
    button.today-btn { font-size: 12px; padding: 4px 10px; }
    """.replace("@ACCA@", hex_rgba(acc, 0.30)).replace("@ACC@", acc)
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, 800)

    def btn(text, cls=None, cb=None):
        b = Gtk.Button.new_with_label(text)
        if cls:
            b.get_style_context().add_class(cls)
        if cb:
            b.connect("clicked", cb)
        return b

    class Win(Gtk.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app)
            today = date.today()
            self.sel, self.year, self.month = today, today.year, today.month
            self.was_active = False
            self.cells = [None] * 42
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
                left = 600
                if mon is not None:
                    display = Gdk.Display.get_default()
                    for i in range(display.get_n_monitors()):
                        g = display.get_monitor(i)
                        geo = g.get_geometry()
                        if geo.x == mon["x"] and geo.y == mon["y"]:
                            GtkLayerShell.set_monitor(self, g)
                            break
                    mw = int(mon["width"] / (mon.get("scale") or 1))
                    centre = (cx - mon["x"]) if cx is not None else mw // 2
                    left = max(8, min(centre - WIDTH // 2, mw - WIDTH - 8))
                GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, top)
                GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, left)
                GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
                GtkLayerShell.set_namespace(self, "waybar-calendar")
            else:
                self.set_keep_above(True)
                self.set_position(Gtk.WindowPosition.CENTER)

            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            for side in ("top", "bottom", "start", "end"):
                getattr(body, f"set_margin_{side}")(12)
            body.set_size_request(WIDTH - 26, -1)

            head = Gtk.Box(spacing=4)
            self.month_lbl = Gtk.Label(xalign=0.5)
            self.month_lbl.get_style_context().add_class("month")
            head.pack_start(btn("‹", "nav", lambda *_: self.shift(-1)), False, False, 0)
            head.pack_start(self.month_lbl, True, True, 0)
            head.pack_start(btn("›", "nav", lambda *_: self.shift(1)), False, False, 0)
            body.pack_start(head, False, False, 0)

            grid = Gtk.Grid(column_spacing=4, row_spacing=4, column_homogeneous=True)
            for c, name in enumerate(WD):
                l = Gtk.Label(label=name)
                l.get_style_context().add_class("wd")
                if c >= 5:
                    l.get_style_context().add_class("we")
                grid.attach(l, c, 0, 1, 1)
            self.day_btns = []
            for i in range(42):
                b = Gtk.Button.new_with_label("")
                b.get_style_context().add_class("day")
                b.connect("clicked", lambda _b, i=i: self.pick(i))
                grid.attach(b, i % 7, 1 + i // 7, 1, 1)
                self.day_btns.append(b)
            body.pack_start(grid, False, False, 0)

            foot = Gtk.Box()
            foot.pack_end(btn("Сегодня", "today-btn", self.go_today), False, False, 0)
            body.pack_start(foot, False, False, 0)

            card = Gtk.Box()
            card.set_name("card")
            card.add(body)
            self.add(card)

            self.connect("key-press-event",
                         lambda w, e: w.destroy() if e.keyval == Gdk.KEY_Escape else False)
            self.connect("notify::is-active", self.on_active)
            self.render()

        def on_active(self, *_):
            if self.is_active():
                self.was_active = True
            elif self.was_active:
                self.destroy()

        def shift(self, d):
            m = self.month + d
            self.year += (m - 1) // 12
            self.month = (m - 1) % 12 + 1
            self.render()

        def go_today(self, *_):
            t = date.today()
            self.sel, self.year, self.month = t, t.year, t.month
            self.render()

        def pick(self, i):
            self.sel = self.cells[i]
            self.year, self.month = self.sel.year, self.sel.month
            self.render()

        def render(self):
            self.month_lbl.set_text(f"{MONTHS[self.month - 1]} {self.year}")
            first = date(self.year, self.month, 1)
            start = first - timedelta(days=first.weekday())
            today = date.today()
            for i, b in enumerate(self.day_btns):
                d = start + timedelta(days=i)
                self.cells[i] = d
                b.set_label(str(d.day))
                ctx = b.get_style_context()
                for c in ("other", "today", "sel", "we"):
                    ctx.remove_class(c)
                if d.month != self.month:
                    ctx.add_class("other")
                elif d.weekday() >= 5:
                    ctx.add_class("we")
                if d == today:
                    ctx.add_class("today")
                if d == self.sel:
                    ctx.add_class("sel")

    class App(Gtk.Application):
        def __init__(self):
            super().__init__(application_id="local.waybar.calendar")
            self.win = None

        def do_activate(self):
            if self.win:                     # повторный клик закрывает окно
                self.win.destroy()
                return
            self.win = Win(self)
            self.win.connect("destroy", lambda *_: setattr(self, "win", None))
            self.win.show_all()

    App().run([sys.argv[0]])


if __name__ == "__main__":
    run_gui()
