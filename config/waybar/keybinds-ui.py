#!/usr/bin/env python3
"""Справка по биндам Hyprland (Win + /). Читает ~/.config/hypr/hyprland.lua.
   --print : вывести список в терминал. Esc, кнопка закрытия или повторный запуск закрывают окно."""
import glob, json, os, re, subprocess, sys

HOME = os.path.expanduser("~")
CONFIG_DIR = os.environ.get("XDG_CONFIG_HOME") or f"{HOME}/.config"
CONF = f"{CONFIG_DIR}/hypr/hyprland.lua"
ACCENT = f"{CONFIG_DIR}/waybar/accent.json"

# ---- настройки ----
W, H = 1000, 640            # размер окна
KEYBOARD_EXCLUSIVE = False  # True: окно удерживает клавиатурный фокус

NAMES = {
    "SUPER": "Win", "CTRL": "Ctrl", "SHIFT": "Shift", "ALT": "Alt",
    "Return": "Enter", "slash": "/", "Escape": "Esc", "space": "Space", "Print": "PrtSc",
    "mouse:272": "ЛКМ", "mouse:273": "ПКМ",
    "mouse_down": "Колесо ↓", "mouse_up": "Колесо ↑",
}


def sh(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def plural(n, a, b, c):
    n10, n100 = n % 10, n % 100
    if n10 == 1 and n100 != 11:
        return a
    if 2 <= n10 <= 4 and not 12 <= n100 <= 14:
        return b
    return c


def fmt_key(expr):
    out = ""
    for tok in (t.strip() for t in expr.split("..")):
        if tok == "mainMod":
            out += "SUPER"
        elif len(tok) >= 2 and tok[0] == tok[-1] == '"':
            out += tok[1:-1]
        else:
            out += "N"          # переменная цикла (номер рабочего стола)
    parts = [p.strip() for p in out.split("+") if p.strip()]
    res = []
    for p in parts:
        if p == "N":
            res.append("1–9")
        else:
            name = NAMES.get(p, p)
            res.append(name.upper() if len(name) == 1 else name)
    return res


def parse():
    cats, order, cur = {}, [], "Прочее"
    try:
        lines = open(CONF, encoding="utf-8").read().splitlines()
    except Exception:
        return [], {}
    for line in lines:
        m = re.match(r'^\s*--\s*\[(.+?)\]\s*$', line)
        if m:
            cur = m.group(1)
            continue
        m = re.match(r'^\s*hl\.bind\(\s*([^,]+?)\s*,\s*(.*)$', line)
        if not m:
            continue
        d = re.findall(r'\)\s+--\s+(.+?)\s*$', line)
        desc = d[-1] if d else m.group(2).strip()
        if cur not in cats:
            cats[cur] = []
            order.append(cur)
        cats[cur].append((fmt_key(m.group(1)), desc))
    return order, cats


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


def cursor_monitor():
    try:
        x, y = (int(v) for v in re.findall(r"-?\d+", sh("hyprctl", "cursorpos"))[:2])
        for m in json.loads(sh("hyprctl", "-j", "monitors")):
            sc = m.get("scale") or 1
            w, h = int(m["width"] / sc), int(m["height"] / sc)
            if m["x"] <= x < m["x"] + w and m["y"] <= y < m["y"] + h:
                return m
    except Exception:
        pass
    return None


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

    order, cats = parse()
    total = sum(len(v) for v in cats.values())
    acc = load_accent()

    CSS = """
    window { background: transparent; }
    #card { background-color: #0b0b10; border: 1px solid rgba(255,255,255,0.08); border-radius: 22px; }
    #side { background-color: #07070b; border-right: 1px solid rgba(255,255,255,0.06);
            border-radius: 22px 0 0 22px; }
    label { color: #d7dae8; }
    .stitle { font-weight: 800; font-size: 17px; color: #ffffff; letter-spacing: 2px; }
    .ssub { font-size: 10px; font-weight: 700; color: #6b6d83; letter-spacing: 1px; }
    .scap { font-size: 10px; font-weight: 700; color: #6b6d83; letter-spacing: 1px; }
    button.cat { background-image: none; background-color: transparent; border: 1px solid transparent;
                 border-radius: 10px; padding: 8px 10px; box-shadow: none; }
    button.cat label { color: #8b8da3; font-size: 13px; }
    button.cat:hover { background-color: rgba(255,255,255,0.04); }
    button.cat.sel { background-color: rgba(255,255,255,0.06); border-color: rgba(255,255,255,0.06); }
    button.cat.sel label { color: #ffffff; font-weight: 700; }
    .pill { font-size: 11px; color: #8b8da3; background-color: rgba(255,255,255,0.05);
            border-radius: 8px; padding: 1px 8px; }
    button.cat.sel .pill { background-color: @ACCA@; color: @ACC@; }
    .big { font-size: 22px; font-weight: 800; color: #ffffff; }
    .tag { font-size: 12px; font-weight: 800; color: #6b6d83; letter-spacing: 1px; }
    .dot { color: @ACC@; font-size: 14px; }
    .sub { font-size: 12px; color: #6b6d83; }
    entry { background-color: rgba(255,255,255,0.05); color: #d7dae8; border: 1px solid rgba(255,255,255,0.06);
            border-radius: 12px; padding: 9px 12px; min-width: 250px; }
    entry:focus { border-color: @ACC@; }
    separator { background-color: rgba(255,255,255,0.06); min-height: 1px; }
    .sect { background-color: rgba(255,255,255,0.02); border: 1px solid rgba(255,255,255,0.06);
            border-radius: 14px; }
    .sh { font-size: 11px; font-weight: 800; color: #8b8da3; letter-spacing: 1px; }
    .sn { font-size: 11px; color: #6b6d83; }
    .rowb { border-top: 1px solid rgba(255,255,255,0.06); }
    .rd { font-size: 13px; color: #e6e8f2; }
    .cap { background-color: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.10);
           border-radius: 7px; padding: 3px 9px; font-size: 12px; font-weight: 700; color: #ffffff; }
    .plus { color: #5b5d73; font-size: 11px; }
    scrolledwindow, viewport { background: transparent; }
    scrollbar, scrollbar trough { background: transparent; border: none; }
    scrollbar slider { background-color: rgba(255,255,255,0.12); border-radius: 4px; min-width: 6px; }
    """.replace("@ACCA@", hex_rgba(acc, 0.22)).replace("@ACC@", acc)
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

    class Win(Gtk.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app)
            self.sel = None
            self.cat_btns = {}
            self.set_resizable(False)
            self.set_default_size(W, H)

            visual = self.get_screen().get_rgba_visual()
            if visual:
                self.set_visual(visual)

            if have_ls:
                GtkLayerShell.init_for_window(self)
                GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
                GtkLayerShell.set_exclusive_zone(self, -1)
                mon = cursor_monitor()
                if mon is not None:
                    display = Gdk.Display.get_default()
                    for i in range(display.get_n_monitors()):
                        g = display.get_monitor(i)
                        geo = g.get_geometry()
                        if geo.x == mon["x"] and geo.y == mon["y"]:
                            GtkLayerShell.set_monitor(self, g)
                            break
                mode = (GtkLayerShell.KeyboardMode.EXCLUSIVE if KEYBOARD_EXCLUSIVE
                        else GtkLayerShell.KeyboardMode.ON_DEMAND)
                GtkLayerShell.set_keyboard_mode(self, mode)
                GtkLayerShell.set_namespace(self, "waybar-keybinds")
            else:
                self.set_keep_above(True)
                self.set_position(Gtk.WindowPosition.CENTER)

            card = Gtk.Box()
            card.set_name("card")

            # ---------- левая колонка ----------
            side = Gtk.Box()
            side.set_name("side")
            side.set_size_request(236, -1)
            sin = vbox(4)
            for sd in ("top", "bottom", "start", "end"):
                getattr(sin, f"set_margin_{sd}")(18)
            sin.pack_start(lbl("ГОРЯЧИЕ КЛАВИШИ", "stitle"), False, False, 0)
            sin.pack_start(lbl("СПРАВКА HYPRLAND", "ssub"), False, False, 0)
            cap = lbl("КАТЕГОРИИ", "scap")
            cap.set_margin_top(22)
            cap.set_margin_bottom(4)
            sin.pack_start(cap, False, False, 0)
            self.add_cat(sin, None, "Все бинды", total)
            for c in order:
                self.add_cat(sin, c, c, len(cats[c]))
            side.pack_start(sin, True, True, 0)
            card.pack_start(side, False, False, 0)

            # ---------- правая часть ----------
            content = vbox()
            content.set_hexpand(True)
            head = Gtk.Box(spacing=12)
            head.set_margin_top(20)
            head.set_margin_bottom(14)
            head.set_margin_start(22)
            head.set_margin_end(22)
            left = vbox(2)
            row = Gtk.Box(spacing=8)
            self.big = lbl("Все бинды", "big")
            dot = lbl("•", "dot")
            tag = lbl("HYPRLAND", "tag")
            for w in (self.big, dot, tag):
                w.set_valign(Gtk.Align.CENTER)
                row.pack_start(w, False, False, 0)
            self.sub = lbl("", "sub")
            left.pack_start(row, False, False, 0)
            left.pack_start(self.sub, False, False, 0)
            self.entry = Gtk.Entry()
            self.entry.set_placeholder_text("Поиск по биндам ( / )…")
            self.entry.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, "system-search-symbolic")
            self.entry.set_valign(Gtk.Align.CENTER)
            self.entry.connect("changed", lambda *_: self.render())
            head.pack_start(left, True, True, 0)
            close = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.BUTTON)
            close.set_valign(Gtk.Align.CENTER)
            close.set_relief(Gtk.ReliefStyle.NONE)
            close.set_tooltip_text("Закрыть")
            close.connect("clicked", lambda *_: self.destroy())
            head.pack_end(close, False, False, 0)
            head.pack_end(self.entry, False, False, 0)
            content.pack_start(head, False, False, 0)
            content.pack_start(Gtk.Separator(), False, False, 0)

            self.listbox = vbox(14)
            for sd in ("top", "bottom", "start", "end"):
                getattr(self.listbox, f"set_margin_{sd}")(20)
            self.scroll = Gtk.ScrolledWindow()
            self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            self.scroll.set_vexpand(True)
            self.scroll.add(self.listbox)
            content.pack_start(self.scroll, True, True, 0)
            card.pack_start(content, True, True, 0)

            self.add(card)
            self.connect("key-press-event", self.on_key)
            self.select(None)
            self.entry.grab_focus()

        def add_cat(self, parent, key, name, count):
            b = Gtk.Button()
            b.get_style_context().add_class("cat")
            inner = Gtk.Box(spacing=8)
            inner.pack_start(lbl(name, xalign=0.0), True, True, 0)
            inner.pack_end(lbl(str(count), "pill"), False, False, 0)
            b.add(inner)
            b.connect("clicked", lambda *_: self.select(key))
            self.cat_btns[key] = b
            parent.pack_start(b, False, False, 0)

        def select(self, key):
            self.sel = key
            for k, b in self.cat_btns.items():
                ctx = b.get_style_context()
                (ctx.add_class if k == key else ctx.remove_class)("sel")
            self.render()

        def on_key(self, w, e):
            if e.keyval == Gdk.KEY_Escape:
                self.destroy()
                return True
            if e.keyval == Gdk.KEY_slash and not self.entry.is_focus():
                self.entry.grab_focus()
                return True
            return False

        def render(self):
            q = self.entry.get_text().strip().lower()
            for ch in self.listbox.get_children():
                self.listbox.remove(ch)
            self.big.set_text("Все бинды" if self.sel is None else self.sel)
            shown = 0
            for c in order:
                if self.sel is not None and c != self.sel:
                    continue
                items = [(k, d) for k, d in cats[c]
                         if not q or q in d.lower() or q in " ".join(k).lower()]
                if not items:
                    continue
                shown += len(items)
                sect = vbox()
                sect.get_style_context().add_class("sect")
                h = Gtk.Box()
                h.set_margin_start(16)
                h.set_margin_end(16)
                h.set_margin_top(12)
                h.set_margin_bottom(10)
                h.pack_start(lbl(c.upper(), "sh"), True, True, 0)
                n = len(items)
                h.pack_end(lbl(f"{n} {plural(n, 'бинд', 'бинда', 'биндов')}", "sn"), False, False, 0)
                sect.pack_start(h, False, False, 0)
                for keys, desc in items:
                    wrap = Gtk.Box()
                    wrap.get_style_context().add_class("rowb")
                    r = Gtk.Box(spacing=10)
                    r.set_margin_start(16)
                    r.set_margin_end(16)
                    r.set_margin_top(10)
                    r.set_margin_bottom(10)
                    d = lbl(desc, "rd")
                    d.set_line_wrap(True)
                    r.pack_start(d, True, True, 0)
                    kb = Gtk.Box(spacing=6)
                    for i, k in enumerate(keys):
                        if i:
                            kb.pack_start(lbl("+", "plus", 0.5), False, False, 0)
                        kb.pack_start(lbl(k, "cap", 0.5), False, False, 0)
                    r.pack_end(kb, False, False, 0)
                    wrap.pack_start(r, True, True, 0)
                    sect.pack_start(wrap, False, False, 0)
                self.listbox.pack_start(sect, False, False, 0)
            if shown == 0:
                msg = "Ничего не найдено" if q or order else "В hyprland.lua не найдено биндов"
                m = lbl(msg, "sub", 0.5)
                m.set_margin_top(40)
                self.listbox.pack_start(m, False, False, 0)
            if q:
                self.sub.set_text(f"Найдено: {shown}")
            else:
                self.sub.set_text(f"{shown} {plural(shown, 'бинд', 'бинда', 'биндов')} настроено в системе")
            self.listbox.show_all()
            self.scroll.get_vadjustment().set_value(0)

    class App(Gtk.Application):
        def __init__(self):
            super().__init__(application_id="local.hypr.keybinds")
            self.win = None

        def do_activate(self):
            if self.win:                     # повторный вызов закрывает окно
                self.win.destroy()
                return
            self.win = Win(self)
            self.win.connect("destroy", lambda *_: setattr(self, "win", None))
            self.win.show_all()

    App().run([sys.argv[0]])


if __name__ == "__main__":
    if "--print" in sys.argv:
        order, cats = parse()
        for c in order:
            print(f"━━━ {c} ━━━")
            for keys, desc in cats[c]:
                print(f"   {' + '.join(keys):<30} {desc}")
    else:
        run_gui()
