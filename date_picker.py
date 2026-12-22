"""Pole daty z kalendarzykiem: wpisanie z klawiatury (RRRR-MM-DD) albo wybór dnia z rozwijanego miesiąca."""

from __future__ import annotations

import calendar
import tkinter as tk
from datetime import date, timedelta
from tkinter import ttk

import theme
from i18n import tr
from ui_common import parse_day


def month_names() -> list[str]:
    return [tr("Styczeń"), tr("Luty"), tr("Marzec"), tr("Kwiecień"), tr("Maj"), tr("Czerwiec"), tr("Lipiec"),
            tr("Sierpień"), tr("Wrzesień"), tr("Październik"), tr("Listopad"), tr("Grudzień")]


def weekday_names() -> list[str]:
    return [tr("Pn"), tr("Wt"), tr("Śr"), tr("Cz"), tr("Pt"), tr("So"), tr("Nd")]


def month_grid(year: int, month: int) -> list[date]:
    """42 dni (6 tygodni od poniedziałku) obejmujące miesiąc — stała wysokość kalendarzyka."""
    first = date(year, month, 1)
    start = first - timedelta(days=first.weekday())
    return [start + timedelta(days=i) for i in range(42)]


def add_months(d: date, n: int) -> date:
    """Ten sam dzień n miesięcy dalej (31 → ostatni dzień krótszego miesiąca)."""
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def clamp(d: date) -> date:
    """Lata 1990–2099: kalendarzyk nie wychodzi poza zakres dat Pythona."""
    return max(date(1990, 1, 1), min(date(2099, 12, 31), d))


def _icon(master: tk.Misc) -> tk.PhotoImage:
    """Ikona kalendarza w kolorze tekstu motywu (rysowana — emoji wygląda różnie zależnie od Windows)."""
    from PIL import Image, ImageDraw, ImageTk
    size, k = max(14, int(16 * theme.scale_of(master))), 4
    n = size * k
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    w = max(k, round(n * 0.08))
    dr.rounded_rectangle((w, n * 0.14, n - w, n - w), radius=n * 0.12, outline=theme.TEXT, width=w)
    dr.line((w, n * 0.40, n - w, n * 0.40), fill=theme.TEXT, width=w)
    for x in (0.30, 0.70):
        dr.line((n * x, n * 0.02, n * x, n * 0.24), fill=theme.TEXT, width=w)
    return ImageTk.PhotoImage(img.resize((size, size), Image.LANCZOS), master=master)


class DateEntry(ttk.Frame):
    """Pole daty (zmienna tekstowa RRRR-MM-DD) z przyciskiem kalendarzyka; strzałka w dół też go otwiera."""

    def __init__(self, master: tk.Misc, variable: tk.StringVar, width: int = 11, on_return=None) -> None:
        super().__init__(master)
        self.var = variable
        self.popup: CalendarPopup | None = None
        self.entry = ttk.Entry(self, textvariable=variable, width=width)
        self.entry.pack(side="left")
        self._img = _icon(self)
        self.button = ttk.Button(self, image=self._img, command=self.open, takefocus=False)
        self.button.pack(side="left", padx=(int(3 * theme.scale_of(self)), 0), fill="y")
        self.entry.bind("<Down>", lambda e: self.open())
        self.entry.bind("<FocusOut>", lambda e: self.normalize(), add="+")
        if on_return:
            self.entry.bind("<Return>", lambda e: on_return())

    def open(self) -> None:
        if self.popup is None or not self.popup.winfo_exists():
            self.popup = CalendarPopup(self)

    def normalize(self) -> None:
        """Data wpisana inaczej (np. 1.10.2026) → RRRR-MM-DD; niepełny albo błędny tekst zostaje."""
        d = parse_day(self.var.get())
        if d and self.var.get() != d.isoformat():
            self.var.set(d.isoformat())

    def pick(self, day: date) -> None:
        self.var.set(day.isoformat())
        self.entry.icursor("end")


class CalendarPopup(tk.Toplevel):
    """Miesiąc pod polem daty. Klik w dzień albo Enter wybiera, Esc i klik obok zamyka;
    strzałki przesuwają dzień, PageUp / PageDown i kółko myszy — miesiąc."""

    def __init__(self, field: DateEntry) -> None:
        super().__init__(field)
        self.withdraw()
        self.overrideredirect(True)
        self.transient(field.winfo_toplevel())
        self.field = field
        self.chosen = parse_day(field.var.get())
        self.day = clamp(self.chosen or date.today())      # dzień pod kursorem klawiatury
        s = theme.scale_of(self)
        bg = ttk.Style(self).lookup(".", "background")
        self.bg = str(bg) if bg else theme.SURFACE
        self.configure(background=theme.BORDER)            # ramka 1 px
        box = tk.Frame(self, background=self.bg, padx=int(10 * s), pady=int(8 * s))
        box.pack(padx=1, pady=1)

        top = tk.Frame(box, background=self.bg)
        top.pack(fill="x", pady=(0, int(6 * s)))
        self._arrow(top, "‹", -1).pack(side="left")
        self._arrow(top, "›", 1).pack(side="right")
        self.title_lbl = tk.Label(top, background=self.bg, foreground=theme.TEXT, font=(theme.FONT, 10, "bold"))
        self.title_lbl.pack(fill="x", expand=True)

        grid = tk.Frame(box, background=self.bg)
        grid.pack()
        for c, name in enumerate(weekday_names()):
            tk.Label(grid, text=name, width=4, background=self.bg, foreground=theme.MUTED,
                     font=(theme.FONT, 9)).grid(row=0, column=c)
        self.cells: list[tk.Label] = []
        self.days: list[date] = []
        for i in range(42):
            lbl = tk.Label(grid, width=4, pady=int(4 * s), font=(theme.FONT, 9), cursor="hand2")
            lbl.grid(row=1 + i // 7, column=i % 7, padx=1, pady=1)
            lbl.bind("<ButtonRelease-1>", lambda e, i=i: self._pick(self.days[i]))
            lbl.bind("<Enter>", lambda e, i=i: self._paint(i, hover=True))
            lbl.bind("<Leave>", lambda e, i=i: self._paint(i))
            self.cells.append(lbl)
        today = tk.Label(box, text=tr("Dzisiaj"), background=self.bg, foreground=theme.ACCENT,
                         font=(theme.FONT, 10), cursor="hand2")
        today.pack(pady=(int(6 * s), 0))
        today.bind("<ButtonRelease-1>", lambda e: self._pick(date.today()))

        self._show()
        self._place()
        self.bind("<Escape>", lambda e: self.close())
        self.bind("<Return>", lambda e: self._pick(self.day))
        for key, n in (("<Left>", -1), ("<Right>", 1), ("<Up>", -7), ("<Down>", 7)):
            self.bind(key, lambda e, n=n: self._move(self.day + timedelta(days=n)))
        self.bind("<Prior>", lambda e: self._move(add_months(self.day, -1)))
        self.bind("<Next>", lambda e: self._move(add_months(self.day, 1)))
        self.bind("<MouseWheel>", lambda e: self._move(add_months(self.day, -1 if e.delta > 0 else 1)))
        self.bind("<Key>", self._on_key)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<FocusOut>", lambda e: self.after_idle(self._check_focus))
        self.deiconify()
        self.lift()
        self.wait_visibility()
        self.grab_set()           # klik obok trafia tutaj (_on_press) i tylko zamyka kalendarzyk
        self.focus_force()

    def _arrow(self, parent: tk.Misc, text: str, months: int) -> tk.Label:
        lbl = tk.Label(parent, text=text, width=3, background=self.bg, foreground=theme.TEXT,
                       font=(theme.FONT, 13), cursor="hand2")
        lbl.bind("<ButtonRelease-1>", lambda e: self._move(add_months(self.day, months)))
        lbl.bind("<Enter>", lambda e: lbl.configure(background=theme.SELECT))
        lbl.bind("<Leave>", lambda e: lbl.configure(background=self.bg))
        return lbl

    def _place(self) -> None:
        """Pod polem; gdy brakuje miejsca na dole — nad nim. Nie wychodzi poza prawą krawędź pulpitu."""
        self.update_idletasks()
        f, w, h = self.field, self.winfo_reqwidth(), self.winfo_reqheight()
        x, y = f.winfo_rootx(), f.winfo_rooty() + f.winfo_height() + 2
        x = min(x, self.winfo_vrootx() + self.winfo_vrootwidth() - w - 4)
        if y + h > self.winfo_vrooty() + self.winfo_vrootheight():
            y = f.winfo_rooty() - h - 2
        self.geometry(f"+{x}+{y}")

    def _show(self) -> None:
        self.title_lbl.configure(text=f"{month_names()[self.day.month - 1]} {self.day.year}")
        self.days = month_grid(self.day.year, self.day.month)
        for i, d in enumerate(self.days):
            self.cells[i].configure(text=str(d.day))
            self._paint(i)

    def _paint(self, i: int, hover: bool = False) -> None:
        d = self.days[i]
        bg, fg = self.bg, theme.TEXT if d.month == self.day.month else theme.MUTED
        if d == date.today():
            fg = theme.ACCENT
        if hover or d == self.day:
            bg = theme.SELECT
        if d == self.chosen:
            bg, fg = theme.ACCENT, theme.ON_MARK
        self.cells[i].configure(background=bg, foreground=fg,
                                font=(theme.FONT, 9, "bold" if d in (self.chosen, date.today()) else "normal"))

    def _move(self, day: date) -> None:
        self.day = clamp(day)
        self._show()

    def _pick(self, day: date) -> None:
        self.field.pick(day)
        self.close()

    def _on_key(self, e) -> None:
        """Pisanie przy otwartym kalendarzyku: cyfra zastępuje datę w polu, Backspace pozwala ją poprawić."""
        if not (e.char and e.char in "0123456789") and e.keysym != "BackSpace":
            return
        entry = self.field.entry
        self.close()
        if e.char.isdigit():
            entry.delete(0, "end")
            entry.insert(0, e.char)
        else:
            entry.delete(len(entry.get()) - 1, "end")
        entry.icursor("end")

    def _on_press(self, e) -> None:
        x, y = e.x_root - self.winfo_rootx(), e.y_root - self.winfo_rooty()
        if not (0 <= x < self.winfo_width() and 0 <= y < self.winfo_height()):
            self.close()

    def _check_focus(self) -> None:
        """Przełączenie na inny program zamyka kalendarzyk."""
        try:
            if self.winfo_exists() and self.focus_get() is None:
                self.close(refocus=False)
        except (tk.TclError, KeyError):
            pass

    def close(self, refocus: bool = True) -> None:
        """refocus — klawiatura wraca do pola daty. focus_set() nie wystarcza: okno bez ramki po zamknięciu
        zostawia aplikację bez fokusu i w pole nie da się pisać. Przy przejściu do innego programu — bez tego."""
        self.grab_release()
        if refocus:
            self.field.entry.focus_force()
        self.destroy()
