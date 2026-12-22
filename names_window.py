"""Okno „Nazwy ze Stravy w Garmin Connect”: plan zmian nazw (nazwa ze Stravy; treningi Zwift też,
chyba że wyłączono to w Ustawieniach) i ich zmiana."""

from __future__ import annotations

import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

import theme
from date_picker import DateEntry
from garmin_upload import ACTIVITY_URL
from renames import Rename
from ui_common import PAD, RENAME_PAUSE_S, ColumnSorter, ProgressMixin, parse_day, text_key
from i18n import tr

if TYPE_CHECKING:
    from app import App


class NamesWindow(ProgressMixin, tk.Toplevel):
    """Plan zmian nazw w Garmin Connect (renames.rename_plan)."""

    COLS = ("date", "type", "old", "new", "source", "status")

    def __init__(self, app: App) -> None:
        super().__init__(app)
        self.transient(app)       # jedna ikona na pasku; chowa się razem z oknem głównym
        self.app = app
        sc = app.ui["scale"]
        self.title(tr("Nazwy ze Stravy w Garmin Connect"))
        self.configure(background=app.ui["bg"])
        self.geometry(f"{int(1180 * sc)}x{int(640 * sc)}")
        self.minsize(int(760 * sc), int(380 * sc))
        self.checked: set[int] = set()
        self.items: dict[int, Rename] = {}
        self._starts: dict[str, float] = {}      # do sortowania po dacie (także już zmienionych wierszy)
        frm = ttk.Frame(self, padding=(int(18 * sc), int(14 * sc), int(18 * sc), int(14 * sc)))
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=tr("Nazwy ze Stravy w Garmin Connect"), style="Title.TLabel").pack(anchor="w")
        zwift = (tr("Treningi ze Zwifta też — a te, których nie ma na Stravie, dostają nazwę z listy Trainers2Connect.")
                 if app.settings.names_include_zwift else
                 tr("Treningi ze Zwifta zostają bez zmian (wyłączone w Ustawieniach)."))
        ttk.Label(frm, text=tr("Aktywności w Garmin Connect dostają nazwę tej samej aktywności na Stravie (pobraną "
                               "przez API Stravy).\n{zwift}\nZmienia się tylko nazwa — stara zostaje zapisana w "
                               "renames.json.").format(zwift=zwift), style="Subtitle.TLabel", justify="left",
                  wraplength=int(1100 * sc)).pack(anchor="w", fill="x")

        rng = ttk.Frame(frm)
        rng.pack(anchor="w", fill="x", pady=(int(10 * sc), 0))
        d1, d2 = app.default_range()
        ttk.Label(rng, text=tr("Okres od"), style="Section.TLabel").pack(side="left")
        self.var_from = tk.StringVar(value=d1.isoformat())
        DateEntry(rng, self.var_from, width=12).pack(side="left", padx=(int(8 * sc), 0))
        ttk.Label(rng, text=tr("do"), style="Section.TLabel").pack(side="left", padx=(int(10 * sc), 0))
        self.var_to = tk.StringVar(value=d2.isoformat())
        DateEntry(rng, self.var_to, width=12).pack(side="left", padx=(int(8 * sc), 0))
        self.btn_check = ttk.Button(rng, text=tr("Sprawdź"), style="Accent.TButton", command=self.on_check)
        self.btn_check.pack(side="left", padx=(int(12 * sc), 0))
        ttk.Label(rng, text=tr("RRRR-MM-DD. Sprawdzanie tylko czyta dane z Garmina i Stravy."),
                  style="Muted.TLabel").pack(side="left", padx=(int(12 * sc), 0))
        s = app.settings
        self.var_auto = tk.BooleanVar(value=s.auto_strava_names)
        ttk.Checkbutton(frm, text=tr("Automatycznie dla nowych aktywności — w tle co {auto_names_interval_min} min, "
                                     "ostatnie {auto_names_days} dni (zmiana w Ustawieniach)").format(auto_names_interval_min=s.auto_names_interval_min, auto_names_days=s.auto_names_days),
                        style="Switch.TCheckbutton", variable=self.var_auto,
                        command=lambda: app.set_auto_names(self.var_auto.get())).pack(
            anchor="w", pady=(int(8 * sc), 0))
        self.lbl = ttk.Label(frm, style="Muted.TLabel", justify="left", wraplength=int(1100 * sc))
        self.lbl.pack(anchor="w", fill="x", pady=(int(8 * sc), 0))

        btns = ttk.Frame(frm)
        btns.pack(side="bottom", fill="x", pady=(int(12 * sc), 0))
        self.btn_run = ttk.Button(btns, text=tr("Zmień nazwy zaznaczonych"), style="Accent.TButton", command=self.on_run)
        self.btn_run.pack(side="left")
        self.btn_stop = ttk.Button(btns, text=tr("Zatrzymaj"), command=app.on_stop)
        self.btn_stop.pack(side="left", padx=(int(8 * sc), 0))
        ttk.Button(btns, text=tr("Zaznacz wszystkie"), command=lambda: self._all(True)).pack(
            side="left", padx=(int(20 * sc), 0))
        ttk.Button(btns, text=tr("Odznacz wszystkie"), command=lambda: self._all(False)).pack(
            side="left", padx=(int(8 * sc), 0))
        ttk.Button(btns, text=tr("Zamknij"), command=self.destroy).pack(side="right")
        ttk.Button(btns, text=tr("Cofnij zmiany…"), command=app.on_undo_names).pack(
            side="right", padx=(0, int(8 * sc)))
        self.make_progress(btns, side="right", padx=int(16 * sc))

        body = ttk.Frame(frm)
        body.pack(fill="both", expand=True, pady=(int(10 * sc), 0))
        self.tree = ttk.Treeview(body, columns=self.COLS, show="tree headings", selectmode="extended")
        self.tree.column("#0", width=app.check_col_w, minwidth=app.check_col_w, stretch=False, anchor="center")
        for c, title, w, stretch in [
            ("date", tr("Data"), 125, False), ("type", tr("Typ"), 130, False),
            ("old", tr("Obecna nazwa w Garminie"), 330, True), ("new", tr("Nowa nazwa"), 330, True),
            ("source", tr("Źródło"), 95, False), ("status", tr("Status"), 110, False),
        ]:
            self.tree.heading(c, text=PAD + title, anchor="w")
            self.tree.column(c, width=int(w * sc), anchor="w", stretch=stretch)
        self.sorter = ColumnSorter(self.tree, self._sort_key)
        self.tree.tag_configure("muted", foreground=theme.MUTED)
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
        self.fill()
        theme.dark_title_bar(self)
        self.focus_set()
        if not app.renames and not app.blocked and (app.uploader.logged_in or app.uploader.has_saved_tokens()):
            self.after(100, self.on_check)

    def on_check(self) -> None:
        if self.app.blocked:
            messagebox.showinfo(tr("Nazwy"), tr("Poczekaj, aż skończy się bieżące zadanie."), parent=self)
            return
        d1, d2 = parse_day(self.var_from.get()), parse_day(self.var_to.get())
        if not d1 or not d2 or d1 > d2:
            messagebox.showerror(tr("Okres"), tr("Podaj daty w formacie RRRR-MM-DD (np. 2026-11-20), „od” nie później "
                                             "niż „do”."), parent=self)
            return
        self.lbl.configure(text=tr("Sprawdzam… (szczegóły w logu głównego okna)"))
        self.app.start_names_check(d1, d2)

    def _sort_key(self, key: str, col: str):
        return self._starts.get(key) if col == "date" else text_key(self.tree.set(key, col))

    def fill(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self.items = {r.act.id: r for r in self.app.renames}
        self._starts = {str(r.act.id): r.act.start for r in self.app.renames}
        self.checked = {aid for aid, r in self.items.items() if not r.undone}
        for i, r in enumerate(self.app.renames):
            when = datetime.fromtimestamp(r.act.start).strftime("%d.%m.%Y %H:%M")
            self.tree.insert("", "end", iid=str(r.act.id), image=self.app.img_off if r.undone else self.app.img_on,
                             values=(PAD + when, PAD + r.act.type_key, PAD + r.act.name, PAD + r.new,
                                     PAD + r.source, PAD + (tr("cofnięte wcześniej") if r.undone else "")),
                             tags=("alt",) if i % 2 else ())
        self.sorter.apply()
        text = self.app.renames_info or tr("Wybierz okres i kliknij „Sprawdź”.")
        if self.app.renames_info and not self.items:
            text += tr("  Wszystko jest już nazwane.")
        self.lbl.configure(text=text)
        self.update_state()

    def update_state(self) -> None:
        n = len(self.checked)
        busy, running = self.app.blocked, self.app.running
        self.btn_run.config(text=tr("Zmień nazwy zaznaczonych ({n})").format(n=n) if n else tr("Zmień nazwy zaznaczonych"),
                            state="disabled" if busy or not n else "normal")
        self.btn_check.config(state="disabled" if busy else "normal")
        self.btn_stop.config(state="normal" if running else "disabled")
        rows = list(self.items)
        head = self.app.img_off if not n else (self.app.img_on if n == len(rows) else self.app.img_part)
        self.tree.heading("#0", image=head, command=lambda: self._all(n != len(rows)))

    def _set(self, aid: int, on: bool) -> None:
        if aid not in self.items:
            return
        (self.checked.add if on else self.checked.discard)(aid)
        if self.tree.exists(str(aid)):
            self.tree.item(str(aid), image=self.app.img_on if on else self.app.img_off)

    def _all(self, on: bool) -> None:
        if self.app.running:
            return
        for aid in list(self.items):
            self._set(aid, on)
        self.update_state()

    def _on_click(self, event):
        if self.tree.identify_region(event.x, event.y) in ("tree", "cell") \
                and self.tree.identify_column(event.x) == "#0":
            row = self.tree.identify_row(event.y)
            if row and not self.app.running:
                self._set(int(row), int(row) not in self.checked)
                self.update_state()
            return "break"
        return None

    def _on_space(self, _event):
        sel = [int(k) for k in self.tree.selection() if int(k) in self.items]
        if sel and not self.app.running:
            on = any(k not in self.checked for k in sel)
            for k in sel:
                self._set(k, on)
            self.update_state()
        return "break"

    def _on_double(self, event):
        row = self.tree.identify_row(event.y)
        if row and self.tree.identify_column(event.x) != "#0":
            webbrowser.open(ACTIVITY_URL.format(row))

    def mark(self, aid: int, ok: bool) -> None:
        """Wynik zmiany nazwy jednej aktywności: zmieniona → wyszarzona, bez kwadracika."""
        key = str(aid)
        if ok:
            self.checked.discard(aid)
            self.items.pop(aid, None)
        if self.tree.exists(key):
            if ok:
                self.tree.item(key, image="", tags=("muted",))
                self.tree.set(key, "old", PAD + self.tree.set(key, "new").strip())
            else:
                self.tree.item(key, tags=("error",))
            self.tree.set(key, "status", PAD + (tr("zmieniono") if ok else tr("błąd — log")))
        if ok:
            self.app.renames = [r for r in self.app.renames if r.act.id != aid]
        self.update_state()

    def on_run(self) -> None:
        if self.app.blocked:
            messagebox.showinfo(tr("Nazwy"), tr("Poczekaj, aż skończy się bieżące zadanie."), parent=self)
            return
        items = [self.items[int(k)] for k in self.tree.get_children() if int(k) in self.checked]
        if not items:
            return
        n_s = sum(1 for r in items if r.source == "Strava")
        if not messagebox.askyesno(
                tr("Zmiana nazw"),
                tr("Zmienić nazwy {n} aktywności w Garmin Connect?\n\n• ze Stravy: {n_s}\n• z listy Trainers2Connect: {x}\n\n"
                   "Zmieniana jest tylko nazwa — dane aktywności zostają. Stare nazwy zapisuję w renames.json. "
                   "Szacowany czas ok. {max} min.").format(n=len(items), n_s=n_s, x=len(items) - n_s, max=max(1, round(len(items) * (RENAME_PAUSE_S + 1) / 60))),
                parent=self, default="no"):
            return
        self.app.start_renames(items)
