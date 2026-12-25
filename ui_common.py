"""Wspólne elementy okien: sortowanie list, odstęp w kolumnach, opis stanów podmiany, daty, tempo zmiany nazw."""

from __future__ import annotations

from datetime import date, datetime

from switcher import ADD_WATCH, CONFLICT, DELETE_ONLY, DONE, READY, UNDONE, UPLOAD_ONLY

PAD = "  "   # odstęp od krawędzi kolumny (Treeview nie ma marginesu komórek)
RENAME_PAUSE_S = 2           # przerwa między zmianami nazw w Garmin Connect
STATE_TEXT = {
    READY: "do wymiany",
    DELETE_ONLY: "do dokończenia (usunięcie)",
    UPLOAD_ONLY: "bez pary w Garminie",
    DONE: "Podmieniono",
    ADD_WATCH: "do uzupełnienia",
    CONFLICT: "pominięto — inna aktywność",
    UNDONE: "cofnięta podmiana",
}


# polskie litery tuż po swoich odpowiednikach (a, ą, b…), a nie za „z”
_PL = str.maketrans({p: b + c for p, b, c in zip("ąćęłńóśźż", "acelnoszz", "\uffff" * 7 + "\ufffe\uffff")})


def fmt_duration(sec: float | None) -> str:
    if not sec:
        return ""
    h, rest = divmod(int(sec), 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}"


def text_key(text: str) -> str | None:
    """Klucz sortowania tekstu: bez wielkości liter, po polsku; pusty tekst → None (na końcu)."""
    return text.strip().casefold().translate(_PL) or None


class ColumnSorter:
    """Sortowanie listy (Treeview) kliknięciem nagłówka: pierwszy raz rosnąco, drugi — malejąco.

    key(iid, kolumna) zwraca wartość do porównania; None (brak danych) jest zawsze na końcu.
    Po ponownym wypełnieniu listy trzeba wywołać apply() — wybrane sortowanie zostaje."""

    def __init__(self, tree, key) -> None:
        self.tree, self.key = tree, key
        self.col: str | None = None
        self.reverse = False
        self.on_apply = lambda: None         # wołane po ułożeniu wierszy od nowa
        self.titles = {c: tree.heading(c, "text") for c in tree["columns"]}
        for c in self.titles:
            tree.heading(c, command=lambda c=c: self.click(c))

    def click(self, col: str) -> None:
        self.tree.focus_set()                 # zamyka (i zapisuje) otwartą edycję nazwy
        self.tree.update_idletasks()
        self.reverse = not self.reverse if col == self.col else False
        self.col = col
        for c, title in self.titles.items():
            self.tree.heading(c, text=title + ("" if c != col else "  ▼" if self.reverse else "  ▲"))
        self.apply()
        self.tree.yview_moveto(0)

    def apply(self) -> None:
        if self.col is None:
            return
        keyed = [(self.key(k, self.col), k) for k in self.tree.get_children()]
        rows = sorted((p for p in keyed if p[0] is not None), key=lambda p: p[0], reverse=self.reverse)
        for i, (_v, k) in enumerate(rows + [p for p in keyed if p[0] is None]):
            self.tree.move(k, "", i)
            tags = [t for t in self.tree.item(k, "tags") if t != "alt"]
            self.tree.item(k, tags=tags + ["alt"] if i % 2 else tags)     # naprzemienne tło od nowa
        self.on_apply()


class DayLines:
    """Grubsza kreska między treningami z różnych dni. Treeview nie rysuje linii, więc na granicach dni leżą na nim wąskie
    ramki, ustawiane od nowa po przewinięciu, zmianie rozmiaru i ułożeniu listy.

    day(iid) zwraca dzień wiersza; on() — czy lista jest teraz ułożona według dni (inaczej kresek nie ma)."""

    def __init__(self, tree, day, on, color: str, scale: float) -> None:
        self.tree, self.day, self.on = tree, day, on
        self.color, self.thick, self.inset = color, max(2, round(2 * scale)), round(4 * scale)
        self.lines: list = []
        self._pending = None
        tree.bind("<Configure>", self.refresh, add="+")
        tree.bind("<Destroy>", self._stop, add="+")

    def refresh(self, _event=None) -> None:
        if self._pending is None:                # kilka zmian naraz (wypełnianie listy) — jedno rysowanie
            self._pending = self.tree.after_idle(self._draw)

    def _stop(self, _event=None) -> None:
        if self._pending is not None:
            self.tree.after_cancel(self._pending)
            self._pending = None

    def _draw(self) -> None:
        self._pending = None
        rows = self.tree.get_children()
        first, last = self.tree.yview()
        lo, hi = int(first * len(rows)), int(last * len(rows)) + 2           # tylko wiersze, które widać
        tops = []
        if self.on():
            for i in day_breaks([self.day(k) for k in rows[lo:hi]]):
                if box := self.tree.bbox(rows[lo + i]):
                    tops.append(box[1])
        while len(self.lines) < len(tops):
            self.lines.append(self._line())
        for line, y in zip(self.lines, tops):
            line.place(x=self.inset, y=y - self.thick // 2, relwidth=1, width=-2 * self.inset, height=self.thick)
        for line in self.lines[len(tops):]:
            line.place_forget()

    def _line(self):
        import tkinter as tk
        line = tk.Frame(self.tree, background=self.color)
        line.lower()                             # pod polem edycji nazwy
        for event in ("<Button-1>", "<Double-1>", "<MouseWheel>"):     # kreska nie zasłania wierszy przed myszą
            line.bind(event, lambda e, name=event: self._pass_on(line, name, e))
        return line

    def _pass_on(self, line, name: str, e) -> str:
        more = {"delta": e.delta} if name == "<MouseWheel>" else {}
        self.tree.event_generate("<Button-1>" if name == "<Double-1>" else name, x=line.winfo_x() + e.x, y=line.winfo_y() + e.y,
                                 state=e.state, **more)
        return "break"


def day_breaks(days: list) -> list[int]:
    """Numery wierszy, od których zaczyna się inny dzień niż w wierszu wyżej."""
    return [i for i in range(1, len(days)) if days[i] != days[i - 1]]


class ProgressMixin:
    """Pasek „trwa praca” w oknie narzędzia: zadanie uruchomione z tego okna pokazuje postęp tutaj,
    a nie w oknie głównym (App._sync_progress). Zamknięcie okna w trakcie przenosi pasek do głównego."""

    def make_progress(self, parent, **pack) -> None:
        import theme
        self._bar = theme.ActivityBar(parent, int(120 * self.app.ui["scale"]), self.app.ui["bg"])
        self._bar_pack = pack
        self._bar_on = False

    def show_progress(self, on: bool) -> None:
        if on == self._bar_on:
            return
        self._bar_on = on
        if on:
            self._bar.pack(**self._bar_pack)
            self._bar.start()
        else:
            self._bar.stop()
            self._bar.pack_forget()

    def destroy(self) -> None:
        app = self.app
        owner = getattr(app, "_busy_owner", None) is self
        if owner:
            app._busy_owner = None
        super().destroy()
        if owner:
            app._sync_progress()


def parse_day(text: str) -> date | None:
    text = text.strip()
    for f in ("%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y", "%Y.%m.%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, f).date()
        except ValueError:
            pass
    return None
