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
