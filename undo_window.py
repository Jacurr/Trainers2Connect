"""Okna „Cofnij zmiany nazw” i „Cofnij podmiany” (logika w undo.py, praca w tle w app.py)."""

from __future__ import annotations

import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

import theme
from garmin_upload import ACTIVITY_URL
from i18n import tr
from ui_common import PAD, RENAME_PAUSE_S, ColumnSorter, ProgressMixin, text_key
from undo import NameChange, SwitchChange, name_changes, switch_changes

if TYPE_CHECKING:
    from app import App


def _when(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return iso


class _UndoWindow(ProgressMixin, tk.Toplevel):
    """Wspólne: lista z kwadracikami, wyszukiwanie, Cofnij zaznaczone / Zatrzymaj / Zamknij."""

    KIND = ""                                    # "names" / "switch" — wiadomości z wątku w tle
    COLS: tuple[str, ...] = ()

    def __init__(self, app: App, title: str, heading: str, subtitle: str, columns: list) -> None:
        super().__init__(app)
        self.transient(app)
        self.app = app
        sc = self.sc = app.ui["scale"]
        self.title(title)
        self.configure(background=app.ui["bg"])
        self.geometry(f"{int(1100 * sc)}x{int(600 * sc)}")
        self.minsize(int(720 * sc), int(360 * sc))
        self.items: dict[str, object] = {}
        self.checked: set[str] = set()
        self.done: set[str] = set()
        frm = ttk.Frame(self, padding=(int(18 * sc), int(14 * sc), int(18 * sc), int(14 * sc)))
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=heading, style="Title.TLabel").pack(anchor="w")
        sub = ttk.Label(frm, text=subtitle, style="Subtitle.TLabel", justify="left", wraplength=int(1040 * sc))
        sub.pack(anchor="w", fill="x")
        sub.bind("<Configure>", lambda e: sub.configure(wraplength=max(200, e.width - 4)))
        row = ttk.Frame(frm)
        row.pack(anchor="w", fill="x", pady=(int(10 * sc), 0))
        ttk.Label(row, text=tr("Szukaj:"), style="Section.TLabel").pack(side="left")
        self.var_find = tk.StringVar()
        e = ttk.Entry(row, textvariable=self.var_find, width=34)
        e.pack(side="left", padx=(int(8 * sc), 0))
        self.var_find.trace_add("write", lambda *_: self.fill())
        self.lbl = ttk.Label(row, style="Muted.TLabel")
        self.lbl.pack(side="left", padx=(int(14 * sc), 0))

        btns = ttk.Frame(frm)
        btns.pack(side="bottom", fill="x", pady=(int(12 * sc), 0))
        self.btn_run = ttk.Button(btns, text=tr("Cofnij zaznaczone"), style="Accent.TButton", command=self.on_run)
        self.btn_run.pack(side="left")
        self.btn_stop = ttk.Button(btns, text=tr("Zatrzymaj"), command=app.on_stop)
        self.btn_stop.pack(side="left", padx=(int(8 * sc), 0))
        ttk.Button(btns, text=tr("Zaznacz wszystkie widoczne"), command=lambda: self._all(True)).pack(
            side="left", padx=(int(20 * sc), 0))
        ttk.Button(btns, text=tr("Odznacz wszystkie"), command=lambda: self._all(False, every=True)).pack(
            side="left", padx=(int(8 * sc), 0))
        ttk.Button(btns, text=tr("Zamknij"), command=self.destroy).pack(side="right")
        self.make_progress(btns, side="right", padx=int(16 * sc))

        body = ttk.Frame(frm)
        body.pack(fill="both", expand=True, pady=(int(10 * sc), 0))
        self.tree = ttk.Treeview(body, columns=self.COLS, show="tree headings", selectmode="extended")
        self.tree.column("#0", width=app.check_col_w, minwidth=app.check_col_w, stretch=False, anchor="center")
        for c, text, w, stretch in columns:
            self.tree.heading(c, text=PAD + text, anchor="w")
            self.tree.column(c, width=int(w * sc), anchor="w", stretch=stretch)
        self.sorter = ColumnSorter(self.tree, self.sort_key)
        self.tree.tag_configure("muted", foreground=theme.MUTED)
        self.tree.tag_configure("done", foreground=theme.GREEN)
        self.tree.tag_configure("error", foreground=theme.RED)
        self.tree.tag_configure("alt", background=theme.ROW_ALT)
        sb = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<space>", self._on_space)
        self.tree.bind("<Double-1>", self._on_double)
        self.bind("<Escape>", lambda e: self.destroy())
        self.reload()
        theme.dark_title_bar(self)
        e.focus_set()

    # --- do nadpisania
    def load(self) -> dict[str, object]:
        raise NotImplementedError

    def values(self, item) -> tuple:
        raise NotImplementedError

    def text_of(self, item) -> str:
        raise NotImplementedError

    def link_of(self, item) -> int | None:
        return None

    def sort_key(self, key: str, col: str):
        return text_key(self.tree.set(key, col))

    def confirm(self, items: list) -> bool:
        raise NotImplementedError

    def start(self, items: list) -> None:
        raise NotImplementedError

    # --- wspólne
    def reload(self) -> None:
        self.items = self.load()
        self.checked &= set(self.items)
        self.fill()

    def visible(self) -> list[str]:
        q = self.var_find.get().strip().lower()
        return [k for k, it in self.items.items() if not q or q in self.text_of(it).lower()]

    def fill(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for i, k in enumerate(self.visible()):
            self.tree.insert("", "end", iid=k, image=self.app.img_on if k in self.checked else self.app.img_off,
                             values=self.values(self.items[k]), tags=("alt",) if i % 2 else ())
        self.sorter.apply()
        self.update_state()

    def update_state(self) -> None:
        n = len(self.checked)
        busy, running = self.app.blocked, self.app.running
        self.btn_run.config(text=tr("Cofnij zaznaczone ({n})").format(n=n) if n else tr("Cofnij zaznaczone"),
                            state="disabled" if busy or not n else "normal")
        self.btn_stop.config(state="normal" if running else "disabled")
        vis = [k for k in self.tree.get_children() if k in self.items]
        on = sum(1 for k in vis if k in self.checked)
        head = self.app.img_off if not on else (self.app.img_on if on == len(vis) else self.app.img_part)
        self.tree.heading("#0", image=head, command=lambda: self._all(on != len(vis)))
        self.lbl.configure(text=tr("Do cofnięcia: {n_all}  ·  na liście: {n_vis}  ·  zaznaczono: {n}").format(
            n_all=len(self.items), n_vis=len(vis), n=n))

    def _set(self, k: str, on: bool) -> None:
        if k not in self.items or k in self.done:
            return
        (self.checked.add if on else self.checked.discard)(k)
        if self.tree.exists(k):
            self.tree.item(k, image=self.app.img_on if on else self.app.img_off)

    def _all(self, on: bool, every: bool = False) -> None:
        if self.app.running:
            return
        for k in list(self.items) if every else self.tree.get_children():
            self._set(k, on)
        self.update_state()

    def _on_click(self, event):
        if self.tree.identify_region(event.x, event.y) in ("tree", "cell") \
                and self.tree.identify_column(event.x) == "#0":
            row = self.tree.identify_row(event.y)
            if row and not self.app.running:
                self._set(row, row not in self.checked)
                self.update_state()
            return "break"
        return None

    def _on_space(self, _event):
        sel = [k for k in self.tree.selection() if k in self.items]
        if sel and not self.app.running:
            on = any(k not in self.checked for k in sel)
            for k in sel:
                self._set(k, on)
            self.update_state()
        return "break"

    def _on_double(self, event):
        row = self.tree.identify_row(event.y)
        if row in self.items and self.tree.identify_column(event.x) != "#0":
            aid = self.link_of(self.items[row])
            if aid:
                webbrowser.open(ACTIVITY_URL.format(aid))

    def set_status(self, key: str, text: str, tag: str = "") -> None:
        """Wynik z wątku w tle; tag "done" — cofnięto (pozycja znika z zaznaczonych)."""
        if tag == "done":
            self.done.add(key)
            self.checked.discard(key)
        if self.tree.exists(key):
            if tag == "done":
                self.tree.item(key, image="")
            self.tree.set(key, "status", PAD + text)
            idx = self.tree.index(key)
            self.tree.item(key, tags=tuple(t for t in (tag, "alt" if idx % 2 else "") if t))
        self.update_state()

    def on_run(self) -> None:
        if self.app.blocked:
            messagebox.showinfo(self.title(), tr("Poczekaj, aż skończy się bieżące zadanie."), parent=self)
            return
        items = [self.items[k] for k in self.items if k in self.checked]
        if items and self.confirm(items):
            self.start(items)


class UndoNamesWindow(_UndoWindow):
    KIND = "names"
    COLS = ("at", "new", "old", "source", "status")

    def __init__(self, app: App) -> None:
        super().__init__(
            app, tr("Cofnij zmiany nazw"), tr("Cofnij zmiany nazw"),
            tr("Aktywności w Garmin Connect wracają do nazwy sprzed zmiany (z renames.json). Nazwa wraca tylko "
               "wtedy, gdy w Garminie nadal jest ta nadana przez aplikację — nazw zmienionych później ręcznie "
               "nie ruszam.\nCofnięte aktywności automatyczne nazwy pomijają; w oknie nazw są niezaznaczone. "
               "Dwuklik otwiera aktywność."),
            [("at", tr("Zmieniono"), 130, False), ("new", tr("Obecna nazwa (nadana)"), 260, True),
             ("old", tr("Wróci nazwa"), 260, True), ("source", tr("Źródło"), 95, False),
             ("status", tr("Status"), 200, False)])

    def load(self) -> dict[str, object]:
        return {str(c.id): c for c in name_changes(self.app.rename_log.data) if str(c.id) not in self.done}

    def values(self, c: NameChange) -> tuple:
        return (PAD + _when(c.at), PAD + c.new, PAD + c.old, PAD + c.source, PAD)

    def text_of(self, c: NameChange) -> str:
        return f"{c.new} {c.old} {_when(c.at)}"

    def sort_key(self, key: str, col: str):
        return self.items[key].at or None if col == "at" else super().sort_key(key, col)

    def link_of(self, c: NameChange) -> int:
        return c.id

    def confirm(self, items: list[NameChange]) -> bool:
        minutes = max(1, round(len(items) * (RENAME_PAUSE_S + 2) / 60))
        return messagebox.askyesno(
            tr("Cofnij zmiany nazw"),
            tr("Przywrócić dawne nazwy {n} aktywności w Garmin Connect?\n\nNazwa wraca tylko tam, gdzie w Garminie "
               "nadal jest nazwa nadana przez aplikację. Szacowany czas ok. {minutes} min.").format(
                n=len(items), minutes=minutes), parent=self, default="no")

    def start(self, items: list[NameChange]) -> None:
        self.app.start_undo_names(items)


class UndoSwitchWindow(_UndoWindow):
    KIND = "switch"
    COLS = ("date", "restore", "remove", "status")

    def __init__(self, app: App) -> None:
        super().__init__(
            app, tr("Cofnij podmiany"), tr("Cofnij podmiany"),
            tr("Usunięta aktywność z zegarka wraca do Garmin Connect z kopii (jako import — nie trafi drugi raz "
               "do Stravy) i dostaje dawną nazwę. Dopiero gdy wróci, podmienione aktywności są usuwane.\nPrzywrócona "
               "aktywność jest nowa w Garmin Connect: dane z zegarka wracają w całości, ale komentarze, polubienia, "
               "zdjęcia, sprzęt i notatki dodane w Garminie — nie."),
            [("date", tr("Jazda"), 130, False), ("restore", tr("Wróci z kopii"), 290, True),
             ("remove", tr("Zostanie usunięte"), 230, True), ("status", tr("Status"), 230, False)])

    def load(self) -> dict[str, object]:
        folders = self.app.settings.backup_search_dirs()
        return {c.key: c for c in switch_changes(self.app.journal.data, folders) if c.key not in self.done}

    def values(self, c: SwitchChange) -> tuple:
        when = datetime.fromtimestamp(c.start).strftime("%d.%m.%Y %H:%M") if c.start else c.key
        restore = "; ".join(b.name or b.path.name for b in c.backups)
        remove = tr("{n} aktywności").format(n=len(c.new_ids)) if len(c.new_ids) > 1 else \
            tr("1 aktywność")
        status = tr("brak kopii na dysku") if c.missing else ""
        return (PAD + when, PAD + restore, PAD + remove, PAD + status)

    def text_of(self, c: SwitchChange) -> str:
        return " ".join([c.key] + [b.name for b in c.backups])

    def sort_key(self, key: str, col: str):
        c = self.items[key]
        if col == "date":
            return c.start or None
        return len(c.new_ids) if col == "remove" else super().sort_key(key, col)

    def link_of(self, c: SwitchChange) -> int | None:
        return next(iter(c.new_ids.values()), None)

    def _set(self, k: str, on: bool) -> None:
        c = self.items.get(k)
        if on and c is not None and not c.can_undo:
            return
        super()._set(k, on)

    def confirm(self, items: list[SwitchChange]) -> bool:
        n_rest = sum(len(c.backups) for c in items)
        n_del = sum(len(c.new_ids) for c in items)
        minutes = max(1, round(len(items) * (self.app.settings.switch_pause_s + 25) / 60))
        return messagebox.askyesno(
            tr("Cofnij podmiany"),
            tr("Cofnąć {n} podmian?\n\n• {n_rest} aktywności wróci z kopii do Garmin Connect (jako nowe aktywności, "
               "z dawną nazwą),\n• potem {n_del} podmienionych aktywności zostanie usuniętych z Garmin Connect.\n\n"
               "Nie wrócą komentarze, polubienia, zdjęcia, sprzęt i notatki dodane w Garminie. Pliki jazd "
               "zostają na dysku. Szacowany czas ok. {minutes} min.").format(
                n=len(items), n_rest=n_rest, n_del=n_del, minutes=minutes), parent=self, default="no")

    def start(self, items: list[SwitchChange]) -> None:
        self.app.start_undo_switch(items)
