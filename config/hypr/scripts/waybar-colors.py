#!/usr/bin/env python3
"""Цвет акцента Waybar: выбираешь в палитре, применяется по кнопке «Сохранить».
   --apply  : применить сохранённый цвет без окна (для автозапуска)
   без флага: окно (повторный запуск выводит его вперёд)"""
import colorsys, glob, json, os, re, subprocess, sys

HOME = os.path.expanduser("~")
STYLE = f"{HOME}/.config/waybar/style.css"
STATE = f"{HOME}/.config/waybar/accent.json"
DEFAULT = "#c9631e"
PRESETS = ["#c9631e", "#b76b78", "#b09b6a", "#789c78", "#719f98",
           "#6fa6b5", "#7189b8", "#8d91c7", "#aa7f9d", "#ffffff"]


def load_color():
    try:
        with open(STATE) as f:
            c = json.load(f).get("color", DEFAULT)
        return c if re.fullmatch(r"#[0-9a-fA-F]{6}", c) else DEFAULT
    except Exception:
        return DEFAULT


def save_color(c):
    with open(STATE, "w") as f:
        json.dump({"color": c}, f)


def write_style(hexcolor):
    with open(STYLE) as f:
        css = f.read()
    new, n = re.subn(r"@define-color accent #[0-9a-fA-F]{6};",
                     f"@define-color accent {hexcolor};", css)
    if n == 0:
        print("В style.css нет строки '@define-color accent ...;'", file=sys.stderr)
        return
    if new != css:
        with open(STYLE, "w") as f:
            f.write(new)
        subprocess.run(["pkill", "-SIGUSR2", "waybar"])


def hex_to_hsv(c):
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hsv(r, g, b)


def hsv_to_hex(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def run_gui():
    # gtk-layer-shell в Python должен грузиться раньше libwayland-client
    if "gtk-layer-shell" not in os.environ.get("LD_PRELOAD", ""):
        libs = glob.glob("/usr/lib/libgtk-layer-shell.so*") + glob.glob("/usr/lib64/libgtk-layer-shell.so*")
        if libs:
            os.environ["LD_PRELOAD"] = libs[0]
            os.execv(sys.executable, [sys.executable] + sys.argv)

    import math
    import cairo
    import gi
    gi.require_version("Gtk", "3.0")
    try:
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import GtkLayerShell
        have_ls = True
    except Exception:
        have_ls = False
    from gi.repository import Gtk, Gdk

    CSS = b"""
    window { background-color: rgba(17, 17, 27, 0.92);
             border: 1px solid rgba(255, 255, 255, 0.10); border-radius: 14px; }
    label { color: #c6c9df; }
    entry { background: rgba(37, 37, 54, 0.55); color: #c6c9df;
            border: 1px solid rgba(255, 255, 255, 0.10); border-radius: 8px; padding: 4px 8px; }
    button { background-image: none; background-color: rgba(37, 37, 54, 0.55); color: #c6c9df;
             border: 1px solid rgba(255, 255, 255, 0.10); border-radius: 8px; padding: 4px 12px; }
    button:hover { background-color: rgba(59, 59, 82, 0.70); }
    button.close { background-color: transparent; border-color: transparent; padding: 0 6px; }
    button.save { background-color: rgba(113, 137, 184, 0.85); color: #0d0d14; font-weight: bold; }
    button.save:hover { background-color: rgba(141, 145, 199, 0.95); }
    scale trough { min-height: 14px; border: none; border-radius: 7px;
        background-image: linear-gradient(to right, #f00, #ff0, #0f0, #0ff, #00f, #f0f, #f00); }
    scale highlight { background: none; border: none; }
    scale slider { min-width: 18px; min-height: 18px; margin: -4px; border-radius: 9px;
                   background: #fff; border: 2px solid rgba(17, 17, 27, 0.9); }
    """
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, 800)

    class Win(Gtk.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app)
            self.saved = load_color()
            self.h, self.s, self.v = hex_to_hsv(self.saved)
            self.busy = True
            self.set_resizable(False)
            self.set_default_size(340, -1)

            screen = self.get_screen()
            visual = screen.get_rgba_visual()
            if visual:
                self.set_visual(visual)

            if have_ls:
                GtkLayerShell.init_for_window(self)
                GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
                GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
                GtkLayerShell.set_namespace(self, "waybar-colors")
            else:
                self.set_keep_above(True)
                self.set_position(Gtk.WindowPosition.CENTER)

            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            for side in ("top", "bottom", "start", "end"):
                getattr(box, f"set_margin_{side}")(14)
            self.add(box)

            # только крестик справа
            head = Gtk.Box()
            close = Gtk.Button.new_with_label("✕")
            close.get_style_context().add_class("close")
            close.connect("clicked", lambda *_: self.destroy())
            head.pack_end(close, False, False, 0)
            box.pack_start(head, False, False, 0)

            # квадрат насыщенность / яркость
            self.area = Gtk.DrawingArea()
            self.area.set_size_request(312, 190)
            self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK |
                                 Gdk.EventMask.BUTTON_MOTION_MASK)
            self.area.connect("draw", self.draw_sv)
            self.area.connect("button-press-event", self.pick)
            self.area.connect("motion-notify-event", self.pick)
            box.pack_start(self.area, False, False, 0)

            # оттенок
            self.hue = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 360, 1)
            self.hue.set_draw_value(False)
            self.hue.connect("value-changed", self.on_hue)
            box.pack_start(self.hue, False, False, 4)

            # превью + hex
            row = Gtk.Box(spacing=8)
            self.preview = Gtk.DrawingArea()
            self.preview.set_size_request(36, 30)
            self.preview.connect("draw", self.draw_preview)
            self.entry = Gtk.Entry(max_length=7, width_chars=9)
            self.entry.connect("changed", self.on_entry)
            row.pack_start(self.preview, False, False, 0)
            row.pack_start(self.entry, False, False, 0)
            box.pack_start(row, False, False, 0)

            # готовые цвета
            sw_row = Gtk.Box(spacing=6)
            for c in PRESETS:
                b = Gtk.Button()
                b.set_size_request(26, 26)
                p = Gtk.CssProvider()
                p.load_from_data(
                    ("button { background-image: none; background-color: %s; "
                     "border-radius: 13px; padding: 0; min-width: 26px; min-height: 26px; }" % c).encode())
                b.get_style_context().add_provider(p, 900)
                b.connect("clicked", lambda _b, col=c: self.set_hex(col))
                sw_row.pack_start(b, False, False, 0)
            box.pack_start(sw_row, False, False, 0)

            # кнопки
            bottom = Gtk.Box(spacing=8)
            reset = Gtk.Button.new_with_label("Сбросить")
            reset.connect("clicked", lambda *_: self.set_hex(self.saved))
            save = Gtk.Button.new_with_label("Сохранить")
            save.get_style_context().add_class("save")
            save.connect("clicked", self.on_save)
            bottom.pack_end(save, False, False, 0)
            bottom.pack_end(reset, False, False, 0)
            box.pack_start(bottom, False, False, 0)

            self.connect("key-press-event",
                         lambda w, e: w.destroy() if e.keyval == Gdk.KEY_Escape else False)
            self.refresh()

        def cur(self):
            return hsv_to_hex(self.h, self.s, self.v)

        def refresh(self, skip_entry=False):
            self.busy = True
            self.hue.set_value(self.h * 360)
            if not skip_entry:
                self.entry.set_text(self.cur())
            self.area.queue_draw()
            self.preview.queue_draw()
            self.busy = False

        def set_hex(self, c):
            self.h, self.s, self.v = hex_to_hsv(c)
            self.refresh()

        def pick(self, widget, ev):
            if ev.type == Gdk.EventType.MOTION_NOTIFY and not (ev.state & Gdk.ModifierType.BUTTON1_MASK):
                return False
            w, h = widget.get_allocated_width(), widget.get_allocated_height()
            self.s = min(max(ev.x / w, 0.0), 1.0)
            self.v = 1.0 - min(max(ev.y / h, 0.0), 1.0)
            self.refresh()
            return True

        def on_hue(self, scale):
            if self.busy:
                return
            self.h = min(scale.get_value() / 360, 0.9999)
            self.refresh()

        def on_entry(self, entry):
            if self.busy:
                return
            t = entry.get_text().strip()
            if re.fullmatch(r"#[0-9a-fA-F]{6}", t):
                self.h, self.s, self.v = hex_to_hsv(t.lower())
                self.refresh(skip_entry=True)

        def on_save(self, *_):
            self.saved = self.cur()
            save_color(self.saved)
            write_style(self.saved)

        def draw_sv(self, area, cr):
            w, h = area.get_allocated_width(), area.get_allocated_height()
            r, g, b = colorsys.hsv_to_rgb(self.h, 1, 1)
            rad = 8
            cr.new_sub_path()
            cr.arc(w - rad, rad, rad, -math.pi / 2, 0)
            cr.arc(w - rad, h - rad, rad, 0, math.pi / 2)
            cr.arc(rad, h - rad, rad, math.pi / 2, math.pi)
            cr.arc(rad, rad, rad, math.pi, 1.5 * math.pi)
            cr.close_path()
            cr.clip()
            g1 = cairo.LinearGradient(0, 0, w, 0)
            g1.add_color_stop_rgb(0, 1, 1, 1)
            g1.add_color_stop_rgb(1, r, g, b)
            cr.set_source(g1)
            cr.paint()
            g2 = cairo.LinearGradient(0, 0, 0, h)
            g2.add_color_stop_rgba(0, 0, 0, 0, 0)
            g2.add_color_stop_rgba(1, 0, 0, 0, 1)
            cr.set_source(g2)
            cr.paint()
            x, y = self.s * w, (1 - self.v) * h
            cr.set_line_width(2)
            cr.arc(x, y, 7, 0, 2 * math.pi)
            cr.set_source_rgb(1, 1, 1)
            cr.stroke()
            cr.arc(x, y, 8.5, 0, 2 * math.pi)
            cr.set_source_rgba(0, 0, 0, 0.6)
            cr.set_line_width(1)
            cr.stroke()
            return False

        def draw_preview(self, area, cr):
            w, h = area.get_allocated_width(), area.get_allocated_height()
            r, g, b = colorsys.hsv_to_rgb(self.h, self.s, self.v)
            cr.set_source_rgb(r, g, b)
            cr.rectangle(0, 0, w, h)
            cr.fill()
            return False

    class App(Gtk.Application):
        def __init__(self):
            super().__init__(application_id="local.waybar.colors")
            self.win = None

        def do_activate(self):
            if self.win:
                self.win.present()
                return
            self.win = Win(self)
            self.win.connect("destroy", lambda *_: setattr(self, "win", None))
            self.win.show_all()

    App().run([sys.argv[0]])


if __name__ == "__main__":
    if "--apply" in sys.argv:
        c = load_color()
        write_style(c)
        print(c)
    else:
        run_gui()
