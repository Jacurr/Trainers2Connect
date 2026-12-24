"""Motyw aplikacji (sv-ttk, styl Windows 11: ciemny albo jasny) i drobne elementy graficzne.

Kolory są zmiennymi modułu (theme.TEXT itd.) — apply() ustawia paletę, zanim powstaną okna."""

from __future__ import annotations

import ctypes
import tkinter as tk
from tkinter import ttk

import sv_ttk

from i18n import tr

FONT = "Segoe UI"
THEMES = {"system": "Jak w Windows", "dark": "Ciemny", "light": "Jasny"}


def theme_labels() -> dict[str, str]:
    """Nazwy motywów w bieżącym języku (THEMES — polskie, tłumaczone w chwili wyświetlania)."""
    return {k: tr(v) for k, v in THEMES.items()}

PALETTES = {
    "dark": dict(
        TEXT="#f3f3f3", MUTED="#9d9d9d", ACCENT="#4cc2ff", GREEN="#6ccb5f", RED="#ff99a4",
        SURFACE="#202020",      # tło logu
        ROW_ALT="#252525",      # tło co drugiego wiersza listy
        BORDER="#8a8a8a", SELECT="#3a3a3a",
        DAY_LINE="#6b6b6b",     # kreska między dniami na liście
        SWITCH_OFF="#2b2b2b", KNOB_OFF="#d6d6d6", ON_MARK="#101010", TRACK="#3a3a3a"),
    "light": dict(
        TEXT="#1b1b1b", MUTED="#5f5f5f", ACCENT="#005fb8", GREEN="#0f7b0f", RED="#c42b1c",
        SURFACE="#f3f3f3", ROW_ALT="#f3f3f3", BORDER="#8a8a8a", SELECT="#cce4f7", DAY_LINE="#a3a3a3",
        SWITCH_OFF="#f6f6f6", KNOB_OFF="#5d5d5d", ON_MARK="#ffffff", TRACK="#d9d9d9"),
}
DARK = True
TEXT = MUTED = ACCENT = GREEN = RED = SURFACE = ROW_ALT = BORDER = SELECT = DAY_LINE = ""
SWITCH_OFF = KNOB_OFF = ON_MARK = TRACK = ""


def _set_palette(name: str) -> None:
    global DARK
    DARK = name == "dark"
    globals().update(PALETTES[name])


_set_palette("dark")


def windows_uses_light() -> bool:
    """Ustawienie Windows „Tryb aplikacji: jasny”."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 1
    except OSError:
        return False


def resolve(mode: str) -> str:
    """'system' / 'dark' / 'light' → 'dark' albo 'light'."""
    if mode == "light":
        return "light"
    if mode == "system":
        return "light" if windows_uses_light() else "dark"
    return "dark"


def scale_of(root: tk.Misc) -> float:
    """1.0 przy 100% skalowania Windows, 1.5 przy 150% itd."""
    return float(root.tk.call("tk", "scaling")) / (96 / 72)


def dark_title_bar(win: tk.Misc) -> None:
    """Pasek tytułu okna w kolorze motywu (Windows 10 20H1+ / 11)."""
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        value = ctypes.c_int(1 if DARK else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (nowy, stary numer)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(value),
                                                          ctypes.sizeof(value)) == 0:
                break
    except Exception:  # noqa: BLE001 — inny system: zostaje zwykły pasek
        pass


def apply(root: tk.Tk, mode: str = "dark") -> dict:
    """mode: 'system', 'dark' albo 'light' (ustawienie użytkownika)."""
    name = resolve(mode)
    _set_palette(name)
    sv_ttk.set_theme(name)
    # sv-ttk ustawia kolory w reakcji na <<ThemeChanged>>, które w Tk 9 nie dociera
    # do okna głównego — wywołujemy tę procedurę wprost.
    try:
        root.tk.call("configure_colors")
    except tk.TclError:
        pass
    # Czcionki motywu sv-ttk są w pikselach (np. -14), więc przy skalowaniu Windows 125–150% wychodzą
    # za małe, a motyw potrafi je ponownie nałożyć po <<ThemeChanged>>. Zmieniamy same czcionki
    # (w punktach, skalują się z DPI) — wtedy kolejność zdarzeń nie ma znaczenia.
    from tkinter import font as tkfont
    for name, size, weight in (("SunValleyCaptionFont", 9, "normal"), ("SunValleyBodyFont", 10, "normal"),
                               ("SunValleyBodyStrongFont", 10, "bold"), ("SunValleyBodyLargeFont", 12, "normal"),
                               ("SunValleySubtitleFont", 14, "bold"), ("SunValleyTitleFont", 18, "bold")):
        try:
            tkfont.nametofont(name, root=root).configure(family=FONT, size=size, weight=weight)
        except tk.TclError:
            pass
    s = scale_of(root)
    style = ttk.Style(root)
    bg = style.lookup(".", "background") or ("#1c1c1c" if DARK else "#fafafa")
    # bez strzałki rozwijania (lista nie ma podpozycji)
    style.layout("Treeview.Item", [("Treeitem.padding", {"sticky": "nswe", "children": [
        ("Treeitem.image", {"side": "left", "sticky": ""}),
        ("Treeitem.text", {"sticky": "nswe"}),
    ]})])

    style.configure(".", font=(FONT, 10))
    style.configure("Treeview", rowheight=int(34 * s), font=(FONT, 10))
    style.configure("Treeview.Heading", font=(FONT, 10, "bold"))
    style.configure("Title.TLabel", font=(FONT, 17, "bold"))
    style.configure("Subtitle.TLabel", font=(FONT, 10), foreground=MUTED)
    style.configure("Section.TLabel", font=(FONT, 10, "bold"))
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Error.TLabel", foreground=RED)
    for name in ("Tile.TButton", "Tile.Accent.TButton"):          # kafelki połączeń w nagłówku
        style.configure(name, padding=(int(8 * s), int(8 * s)), font=(FONT, 10, "bold"))
    style.configure("Connected.Tile.TButton", foreground=GREEN)
    style.configure("Link.TLabel", foreground=ACCENT, font=(FONT, 10))
    style.configure("LinkHover.TLabel", foreground=ACCENT, font=(FONT, 10, "underline"))

    root.configure(background=bg)
    # Uwaga: bez option_add("*Font") — nadpisałoby czcionki stylów ttk (tytuł, sekcje).
    for cls in ("*TEntry.font", "*TCombobox.font", "*TCombobox*Listbox.font"):
        root.option_add(cls, (FONT, 10))
    return {"bg": bg, "scale": s}


def style_text(widget: tk.Text) -> None:
    widget.configure(background=SURFACE, foreground=TEXT, insertbackground=TEXT,
                     selectbackground=SELECT, selectforeground=TEXT, relief="flat", borderwidth=0,
                     highlightthickness=0, padx=10, pady=8, font=(FONT, 9))


def switch_images(root: tk.Misc, width: int = 56, height: int = 30) -> tuple[tk.PhotoImage, tk.PhotoImage]:
    """Duży przełącznik (wyłączony, włączony) — rysowany przez Pillow z wygładzaniem."""
    import base64
    import io

    from PIL import Image, ImageDraw

    s = scale_of(root)
    w, h, k = int(width * s), int(height * s), 4      # k — nadpróbkowanie dla gładkich krawędzi

    def make(on: bool) -> tk.PhotoImage:
        img = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        box = (0, 0, w * k - 1, h * k - 1)
        if on:
            d.rounded_rectangle(box, radius=h * k // 2, fill=ACCENT)
        else:
            d.rounded_rectangle(box, radius=h * k // 2, fill=SWITCH_OFF, outline=BORDER,
                                width=max(2, round(1.5 * s)) * k)
        r, cy = h * k * 0.29, h * k / 2
        cx = w * k - h * k / 2 if on else h * k / 2
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=ON_MARK if on else KNOB_OFF)
        buf = io.BytesIO()
        img.resize((w, h), Image.LANCZOS).save(buf, "PNG")
        return tk.PhotoImage(master=root, data=base64.b64encode(buf.getvalue()))

    return make(False), make(True)


class BigSwitch(ttk.Frame):
    """Duży przełącznik z opisem stanu (Włączone/Wyłączone); klik lub spacja przełącza."""

    def __init__(self, master: tk.Misc, variable: tk.BooleanVar, command=None,
                 text_on: str = "Włączone", text_off: str = "Wyłączone") -> None:
        super().__init__(master)
        self.var, self.command = variable, command
        text_on, text_off = tr(text_on), tr(text_off)
        self.text_on, self.text_off = text_on, text_off
        self._off, self._on = switch_images(self, 44, 22)
        self.knob = ttk.Label(self, cursor="hand2", takefocus=True)
        self.knob.pack(side="left")
        self.label = ttk.Label(self, cursor="hand2", font=(FONT, 10))
        if text_on != text_off:            # stała szerokość — napis nie skacze przy przełączaniu
            self.label.configure(width=max(len(text_on), len(text_off)) + 2)
        self.label.pack(side="left", padx=(int(10 * scale_of(self)), 0))
        for w in (self.knob, self.label):
            w.bind("<Button-1>", self._toggle)
        self.knob.bind("<space>", self._toggle)
        variable.trace_add("write", lambda *_: self._render())
        self._render()

    def _render(self) -> None:
        on = bool(self.var.get())
        self.knob.configure(image=self._on if on else self._off)
        if self.text_on == self.text_off:  # stały opis — stan pokazuje sam przełącznik
            self.label.configure(text=self.text_on, foreground=TEXT)
        else:
            self.label.configure(text=self.text_on if on else self.text_off,
                                 foreground=ACCENT if on else MUTED)

    def _toggle(self, _event=None) -> str:
        self.var.set(not self.var.get())
        if self.command:
            self.command()
        return "break"


class ActivityBar(tk.Canvas):
    """Lekki pasek „trwa praca” (jak ttk.Progressbar w trybie indeterminate): przesuwający się odcinek
    w kolorze akcentu. Klatka Progressbara w motywie sv-ttk kosztuje ok. 6 ms, ta — ułamek
    milisekundy (pomiar: ok. 2% rdzenia przy 25 kl./s zamiast 30–47% przy start(12))."""

    def __init__(self, master: tk.Misc, length: int, background: str) -> None:
        s = scale_of(master)
        self.w, self.h = length, max(3, round(4 * s))
        super().__init__(master, width=self.w, height=self.h, highlightthickness=0, borderwidth=0,
                         background=background)
        self.create_rectangle(0, 0, self.w, self.h, fill=TRACK, width=0)
        self.seg = max(20, self.w * 3 // 10)
        self.bar = self.create_rectangle(0, 0, 0, self.h, fill=ACCENT, width=0)
        self._x, self._id, self._step_ms = 0, None, 40

    def start(self, step_ms: int = 40) -> None:
        self._step_ms = step_ms
        if self._id is None:
            self._tick()

    def stop(self) -> None:
        if self._id is not None:
            self.after_cancel(self._id)
            self._id = None

    def _tick(self) -> None:
        self._x = (self._x + max(2, self.w // 30)) % (self.w + self.seg)
        self.coords(self.bar, self._x - self.seg, 0, self._x, self.h)
        self._id = self.after(self._step_ms, self._tick)

    def destroy(self) -> None:
        self.stop()
        super().destroy()


def checkbox_images(root: tk.Misc, width: int | None = None) -> tuple[tk.PhotoImage, tk.PhotoImage, tk.PhotoImage]:
    """Obrazki: pusty, zaznaczony, częściowo zaznaczony (dla nagłówka).
    width — szerokość obrazka; kwadracik jest rysowany na środku (Treeview nie centruje obrazków)."""
    size = max(16, int(20 * scale_of(root)))
    img_w = max(width or size, size)
    pad = size // 8
    dx = (img_w - size) // 2
    x0, y0, x1, y1 = dx + pad, pad, dx + size - pad, size - pad
    b = max(1, size // 14)

    def box(img: tk.PhotoImage, color: str) -> None:
        img.put(color, to=(x0 + 1, y0, x1 - 1, y0 + b))
        img.put(color, to=(x0 + 1, y1 - b, x1 - 1, y1))
        img.put(color, to=(x0, y0 + 1, x0 + b, y1 - 1))
        img.put(color, to=(x1 - b, y0 + 1, x1, y1 - 1))

    def line(img: tk.PhotoImage, p1, p2, color: str, t: int) -> None:
        steps = int(max(abs(p2[0] - p1[0]), abs(p2[1] - p1[1])) * 3) + 1
        for i in range(steps + 1):
            x = p1[0] + (p2[0] - p1[0]) * i / steps
            y = p1[1] + (p2[1] - p1[1]) * i / steps
            img.put(color, to=(int(x), int(y), int(x) + t, int(y) + t))

    off = tk.PhotoImage(master=root, width=img_w, height=size)
    box(off, BORDER)

    on = tk.PhotoImage(master=root, width=img_w, height=size)
    on.put(ACCENT, to=(x0 + 1, y0, x1 - 1, y1))
    on.put(ACCENT, to=(x0, y0 + 1, x1, y1 - 1))
    w = x1 - x0
    t = max(2, size // 9)
    a = (x0 + w * 0.20, y0 + w * 0.50)
    m = (x0 + w * 0.40, y0 + w * 0.68)
    z = (x0 + w * 0.74, y0 + w * 0.28)
    line(on, a, m, ON_MARK, t)
    line(on, m, z, ON_MARK, t)

    part = tk.PhotoImage(master=root, width=img_w, height=size)
    part.put(ACCENT, to=(x0 + 1, y0, x1 - 1, y1))
    part.put(ACCENT, to=(x0, y0 + 1, x1, y1 - 1))
    part.put(ON_MARK, to=(x0 + w // 4, y0 + w // 2 - t // 2, x1 - w // 4, y0 + w // 2 - t // 2 + t))
    return off, on, part
