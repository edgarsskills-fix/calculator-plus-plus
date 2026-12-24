#!/usr/bin/python3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango

from engine import Calc, fmt, parse

APP_ID = "io.github.local.Calculator"
CSS = """
.keypad button { border-radius: 14px; font-size: 17px; font-weight: 400; padding: 0; min-height: 38px; min-width: 0;
  background: alpha(currentColor, .06); transition: background 80ms; }
.keypad button:hover { background: alpha(currentColor, .11); }
.keypad button:active, .keypad button.pressed { background: alpha(currentColor, .18); }
.keypad button.digit { background: alpha(currentColor, .13); font-size: 19px; font-weight: 600; }
.keypad button.digit:hover { background: alpha(currentColor, .18); }
.keypad button.digit:active, .keypad button.digit.pressed { background: alpha(currentColor, .25); }
.keypad button.equals { background: var(--accent-bg-color); color: var(--accent-fg-color); font-size: 21px; }
.keypad button.equals:hover { filter: brightness(1.1); }
.keypad button.equals:active, .keypad button.equals.pressed { filter: brightness(.85); }
.memory button { font-size: 13px; padding: 0; min-height: 30px; min-width: 0; }
.expression { font-size: 14px; }
.history-row { padding: 8px 12px; }
.history-result { font-size: 17px; font-weight: 600; }
"""
KEYS = [
    ("%", "%"), ("CE", "CE"), ("C", "C"), ("⌫", "back"),
    ("¹⁄ₓ", "inv"), ("x²", "sqr"), ("√x", "sqrt"), ("÷", "÷"),
    ("7", "7"), ("8", "8"), ("9", "9"), ("×", "×"),
    ("4", "4"), ("5", "5"), ("6", "6"), ("−", "−"),
    ("1", "1"), ("2", "2"), ("3", "3"), ("+", "+"),
    ("+/−", "neg"), ("0", "0"), (",", "."), ("=", "="),
]
TIPS = {"%": "Процент (%)", "CE": "Стереть число (Delete)", "C": "Стереть всё (Esc)", "back": "Стереть цифру (Backspace)",
        "inv": "Обратное число (R)", "sqr": "Квадрат (Q)", "sqrt": "Квадратный корень (@)", "neg": "Сменить знак (F9)"}
MEM_TIPS = {"MC": "Очистить память (Ctrl+L)", "MR": "Вызвать из памяти (Ctrl+R)", "M+": "Прибавить к памяти (Ctrl+P)",
            "M−": "Вычесть из памяти (Ctrl+Q)", "MS": "Записать в память (Ctrl+M)"}
CHARS = {**{c: c for c in "0123456789+%="}, ".": ".", ",": ".", "ю": ".", "б": ".", "-": "−", "−": "−", "*": "×", "×": "×",
         "/": "÷", "÷": "÷", ":": "÷", "@": "sqrt", "r": "inv", "к": "inv", "q": "sqr", "й": "sqr"}
NAMED = {"Return": "=", "KP_Enter": "=", "Escape": "C", "Delete": "CE", "KP_Delete": ".", "KP_Decimal": ".",
         "KP_Separator": ".", "BackSpace": "back", "F9": "neg"}
# Физические клавиши: сочетания с Ctrl работают и в русской раскладке.
CTRL = {46: "MC", 27: "MR", 33: "M+", 24: "M−", 58: "MS", 54: "copy", 55: "paste", 43: "history"}
FONT = 46


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Калькулятор", default_width=330, default_height=530)
        self.set_size_request(270, 420)
        self.calc = Calc()
        self.buttons = {}

        self.history_button = Gtk.ToggleButton(icon_name="document-open-recent-symbolic", tooltip_text="Журнал (Ctrl+H)")
        header = Adw.HeaderBar()
        header.pack_start(self.history_button)

        self.expression = Gtk.Label(xalign=1, ellipsize=Pango.EllipsizeMode.START, css_classes=["expression", "dim-label"])
        self.display = Gtk.Label(xalign=1, ellipsize=Pango.EllipsizeMode.START, height_request=64)
        screen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.END,
                         margin_start=14, margin_end=14, margin_bottom=2)
        ruler = Gtk.DrawingArea(content_height=1, hexpand=True)  # сообщает о смене ширины
        ruler.connect("resize", lambda *_: GLib.idle_add(self.fit))
        screen.append(ruler)
        screen.append(self.expression)
        screen.append(self.display)

        memory = Gtk.Box(homogeneous=True, margin_start=4, margin_end=4, css_classes=["memory"])
        self.memory_buttons = {}
        for name, tip in MEM_TIPS.items():
            b = Gtk.Button(label=name, tooltip_text=tip, css_classes=["flat"], focusable=False)
            b.connect("clicked", lambda _b, n=name: self.press(n))
            memory.append(b)
            self.memory_buttons[name] = b
        self.memory_list = Gtk.ListBox(css_classes=["navigation-sidebar"], selection_mode=Gtk.SelectionMode.NONE)
        self.memory_list.connect("row-activated", self.on_memory_row)
        popover = Gtk.Popover(child=Gtk.ScrolledWindow(child=self.memory_list, propagate_natural_height=True,
                                                       propagate_natural_width=True, max_content_height=260,
                                                       min_content_width=180, hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.memory_menu = Gtk.MenuButton(label="M", tooltip_text="Всё, что в памяти", popover=popover,
                                          css_classes=["flat"], focusable=False, always_show_arrow=True)
        memory.append(self.memory_menu)
        self.memory_buttons["list"] = self.memory_menu

        grid = Gtk.Grid(row_homogeneous=True, column_homogeneous=True, row_spacing=5, column_spacing=5, vexpand=True,
                        margin_start=8, margin_end=8, margin_bottom=8, margin_top=2, css_classes=["keypad"])
        for i, (label, action) in enumerate(KEYS):
            b = Gtk.Button(label=label, tooltip_text=TIPS.get(action), hexpand=True, focusable=False)
            if action == "back":
                b.set_child(Gtk.Image(icon_name="edit-clear-symbolic"))
            b.add_css_class("flat")
            if action.isdigit() or action in (".", "neg"):
                b.add_css_class("digit")
            if action == "=":
                b.add_css_class("equals")
            b.connect("clicked", lambda _b, a=action: self.press(a))
            grid.attach(b, i % 4, i // 4, 1, 1)
            self.buttons[action] = b

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for w in (screen, memory, grid):
            body.append(w)
        main = Adw.ToolbarView(content=body)
        main.add_top_bar(header)

        self.history_list = Gtk.ListBox(css_classes=["navigation-sidebar"], selection_mode=Gtk.SelectionMode.NONE)
        self.history_list.set_placeholder(Gtk.Label(label="Журнал пуст", margin_top=32, css_classes=["dim-label"]))
        self.history_list.connect("row-activated", self.on_history_row)
        side_header = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False,
                                    title_widget=Adw.WindowTitle(title="Журнал"))
        wipe = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text="Очистить журнал", focusable=False)
        wipe.connect("clicked", lambda _b: (self.calc.history.clear(), self.refresh()))
        side_header.pack_end(wipe)
        side = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=self.history_list, hscrollbar_policy=Gtk.PolicyType.NEVER))
        side.add_top_bar(side_header)

        self.split = Adw.OverlaySplitView(content=main, sidebar=side, sidebar_position=Gtk.PackType.END,
                                          show_sidebar=False, min_sidebar_width=230, max_sidebar_width=300,
                                          sidebar_width_fraction=.45)
        self.split.bind_property("show-sidebar", self.history_button, "active",
                                 2 | 1)  # BIDIRECTIONAL | SYNC_CREATE
        self.toasts = Adw.ToastOverlay(child=self.split)
        self.set_content(self.toasts)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 540sp"))
        narrow.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(narrow)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)
        self.shown_history = None
        self.refresh()

    def press(self, action):
        c = self.calc
        if action.isdigit() or action == ".":
            c.digit(action)
        elif action in "+−×÷":
            c.operator(action)
        elif action in MEM_TIPS:
            c.mem(action)
        elif action in ("inv", "sqr", "sqrt", "neg"):
            c.unary(action)
        elif action == "copy":
            self.copy()
        elif action == "paste":
            self.get_clipboard().read_text_async(None, self.on_paste)
        elif action == "history":
            self.split.set_show_sidebar(not self.split.get_show_sidebar())
        else:
            {"=": c.equals, "%": c.percent, "C": c.clear, "CE": c.clear_entry, "back": c.backspace}[action]()
        self.refresh()

    def on_key(self, _ctl, keyval, keycode, state):
        mods = state & Gtk.accelerator_get_default_mod_mask()
        if mods & Gdk.ModifierType.CONTROL_MASK:
            action = CTRL.get(keycode)
        elif mods & (Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK):
            action = None
        else:
            name = Gdk.keyval_name(keyval) or ""
            if name == "Escape" and self.split.get_collapsed() and self.split.get_show_sidebar():
                self.split.set_show_sidebar(False)
                return True
            char = chr(Gdk.keyval_to_unicode(keyval) or 0).lower()
            action = NAMED.get(name) or CHARS.get(char)
        if not action:
            return False
        self.press(action)
        if button := self.buttons.get(action):
            button.add_css_class("pressed")
            GLib.timeout_add(90, lambda: button.remove_css_class("pressed"))
        return True

    def copy(self):
        if not self.calc.error:
            self.get_clipboard().set(self.calc.display.replace("\u00a0", ""))
            self.toasts.add_toast(Adw.Toast(title="Скопировано", timeout=1))

    def on_paste(self, clipboard, result):
        try:
            value = parse(clipboard.read_text_finish(result) or "")
        except GLib.Error:
            value = None
        if value is None:
            self.toasts.add_toast(Adw.Toast(title="В буфере нет числа", timeout=2))
        else:
            self.calc.put(value)
            self.refresh()

    def on_history_row(self, _list, row):
        self.calc.put(row.value)
        if self.split.get_collapsed():
            self.split.set_show_sidebar(False)
        self.refresh()

    def on_memory_row(self, _list, row):
        self.calc.put(row.value)
        self.memory_menu.popdown()
        self.refresh()

    def fill(self, box, items):
        box.remove_all()
        for text, value in items:
            cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["history-row"])
            if text:
                cell.append(Gtk.Label(label=text, xalign=1, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR,
                                      css_classes=["dim-label"]))
            cell.append(Gtk.Label(label=fmt(value), xalign=1, wrap=True, wrap_mode=Pango.WrapMode.CHAR, justify=Gtk.Justification.RIGHT,
                                  css_classes=["history-result", "numeric"]))
            row = Gtk.ListBoxRow(child=cell, focusable=False)
            row.value = value
            box.append(row)

    def refresh(self):
        c = self.calc
        self.expression.set_label(c.expression or " ")
        self.display.set_label(c.display)
        self.fit()
        for name in ("MC", "MR", "list"):
            self.memory_buttons[name].set_sensitive(bool(c.memory))
        stamp = (len(c.history), c.history[0] if c.history else None)
        if stamp != self.shown_history:
            self.shown_history = stamp
            self.fill(self.history_list, c.history)
        self.fill(self.memory_list, [("", v) for v in c.memory])

    def fit(self):
        """Уменьшает шрифт, чтобы длинное число помещалось целиком."""
        room = (self.display.get_width() or 302) - 4
        layout = self.display.create_pango_layout(self.display.get_label())
        digits = Pango.AttrList()
        digits.insert(Pango.attr_font_features_new("tnum=1"))
        layout.set_attributes(digits)
        size = FONT
        for _ in range(4):  # мелкий шрифт относительно шире, поэтому уточняем
            font = Pango.FontDescription()
            font.set_weight(Pango.Weight.SEMIBOLD)
            font.set_absolute_size(size * Pango.SCALE)
            layout.set_font_description(self.merge(layout, font))
            width = layout.get_pixel_size()[0]
            if width <= room or size <= 12:
                break
            size = max(12, size * room / width * .99)
        attrs = Pango.AttrList()
        attrs.insert(Pango.attr_size_new_absolute(int(size * Pango.SCALE)))
        attrs.insert(Pango.attr_weight_new(Pango.Weight.SEMIBOLD))
        attrs.insert(Pango.attr_font_features_new("tnum=1"))
        self.display.set_attributes(attrs)
        return False

    @staticmethod
    def merge(layout, font):
        base = layout.get_context().get_font_description().copy()
        base.merge(font, True)
        return base


class App(Adw.Application):
    def __init__(self, **kw):
        super().__init__(application_id=APP_ID, **kw)

    def do_startup(self):
        Adw.Application.do_startup(self)
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self):
        (self.props.active_window or Window(self)).present()


if __name__ == "__main__":
    GLib.set_prgname(APP_ID)
    GLib.set_application_name("Калькулятор")
    sys.exit(App().run(sys.argv))
