"""Okno „Podmiana aktywności w Garmin Connect” (dawniej Zwift2GarminSwitcher)."""

from __future__ import annotations

import os
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

import theme
from date_picker import DateEntry
from garmin_upload import ACTIVITY_URL
from switcher import ADD_WATCH, CONFLICT, DELETE_ONLY, DONE, READY, UNDONE, UPLOAD_ONLY, Group, classify, ride_key
from ui_common import PAD, STATE_TEXT, ColumnSorter, ProgressMixin, parse_day, text_key
from i18n import tr

if TYPE_CHECKING:
    from app import App

SW_COLUMNS = ("date", "zwift", "info", "garmin", "status", "notes")


class SwitchWindow(ProgressMixin, tk.Toplevel):
    """Podmiana w Garmin Connect jazd nagranych zegarkiem na te same jazdy z plików Zwifta
    albo MyWhoosh (dawniej Zwift2GarminSwitcher): kopia oryginału → wysyłka pliku jazdy → usunięcie starej."""

    def __init__(self, app: App) -> None:
        super().__init__(app)
        self.transient(app)       # jedna ikona na pasku; chowa się razem z oknem głównym
        self.app = app
        sc = app.ui["scale"]
        self.title(tr("Podmiana aktywności"))
        self.configure(background=app.ui["bg"])
        self.geometry(f"{int(1340 * sc)}x{int(720 * sc)}")
        self.minsize(int(900 * sc), int(420 * sc))
        self.groups: dict[str, Group] = {}
        self.checked: set[str] = set()
        frm = ttk.Frame(self, padding=(int(18 * sc), int(14 * sc), int(18 * sc), int(14 * sc)))
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=tr("Podmiana aktywności w Garmin Connect"), style="Title.TLabel").pack(anchor="w")
        ttk.Label(frm, text=tr("Zamienia w Garmin Connect jazdy nagrane zegarkiem (albo wysłane bezpośrednio przez platformę) "
                               "na te same jazdy z plików Zwifta albo MyWhoosh z podpisem wybranego urządzenia Garmin.\nKażda usuwana "
                               "aktywność jest najpierw zapisywana jako kopia, a usuwana dopiero wtedy, gdy Garmin "
                               "potwierdzi nową."),
                  style="Subtitle.TLabel", justify="left", wraplength=int(1260 * sc)).pack(anchor="w", fill="x")

        bar = ttk.Frame(frm)
        bar.pack(anchor="w", fill="x", pady=(int(10 * sc), 0))
        d1, d2 = app.default_range()
        ttk.Label(bar, text=tr("Okres od"), style="Section.TLabel").pack(side="left")
        self.var_from = tk.StringVar(value=d1.isoformat())
        DateEntry(bar, self.var_from).pack(side="left", padx=(int(8 * sc), 0))
        ttk.Label(bar, text=tr("do"), style="Section.TLabel").pack(side="left", padx=(int(8 * sc), 0))
        self.var_to = tk.StringVar(value=d2.isoformat())
        DateEntry(bar, self.var_to).pack(side="left", padx=(int(8 * sc), 0))
        self.btn_analyze = ttk.Button(bar, text=tr("Analizuj"), style="Accent.TButton", command=self.on_analyze)
        self.btn_analyze.pack(side="left", padx=(int(10 * sc), 0))
        self.btn_ready = ttk.Button(bar, text=tr("Zaznacz gotowe"), command=self.on_select_ready)
        self.btn_ready.pack(side="left", padx=(int(20 * sc), 0))
        ttk.Button(bar, text=tr("Odznacz wszystko"), command=self.on_uncheck_all).pack(side="left", padx=(8, 0))
        self.var_all = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text=tr("Pokaż pominięte"), style="Switch.TCheckbutton",
                        variable=self.var_all, command=self.fill).pack(side="left", padx=(20, 0))
        ttk.Label(bar, text="s", style="Muted.TLabel").pack(side="right")
        self.var_pause = tk.StringVar(value=str(app.settings.switch_pause_s))
        cmb = ttk.Combobox(bar, textvariable=self.var_pause, values=["5", "8", "10", "15", "20", "30"],
                           state="readonly", width=4)
        cmb.pack(side="right", padx=6)
        cmb.bind("<<ComboboxSelected>>", self._on_pause)
        ttk.Label(bar, text=tr("Przerwa między jazdami"), style="Muted.TLabel").pack(side="right")

        row = ttk.Frame(frm)
        row.pack(anchor="w", fill="x", pady=(int(8 * sc), 0))
        self.var_watch = tk.BooleanVar(value=app.settings.switch_watch)
        self.chk_watch = ttk.Checkbutton(row, text=tr("Dołącz dane z zegarka"), style="Switch.TCheckbutton",
                                         variable=self.var_watch, command=self._on_watch)
        self.chk_watch.pack(side="left")
        ttk.Label(row, text=tr("tętno, moc, stamina, oddech i HRV z nagrania, trasa i dystans z pliku jazdy"),
                  style="Muted.TLabel").pack(side="left", padx=(int(10 * sc), 0))
        self.effect_labels = [tr("liczy Garmin"), tr("z zegarka")]
        self.var_effect = tk.StringVar(value=self.effect_labels[app.settings.switch_watch_effect])
        self.cmb_effect = ttk.Combobox(row, textvariable=self.var_effect, values=self.effect_labels, state="readonly",
                                       width=max(map(len, self.effect_labels)) + 2)
        self.cmb_effect.pack(side="right")
        self.cmb_effect.bind("<<ComboboxSelected>>", self._on_effect)
        ttk.Label(row, text=tr("Efekt treningowy i obciążenie"), style="Muted.TLabel").pack(side="right", padx=6)

        foot = ttk.Frame(frm)
        foot.pack(side="bottom", fill="x", pady=(int(12 * sc), 0))
        self.btn_run = ttk.Button(foot, text=tr("Wymień zaznaczone"), style="Accent.TButton", command=self.on_run)
        self.btn_run.pack(side="left")
        self.btn_stop = ttk.Button(foot, text=tr("Zatrzymaj"), command=app.on_stop)
        self.btn_stop.pack(side="left", padx=(int(8 * sc), 0))
        ttk.Button(foot, text=tr("Kopie aktywności"), command=lambda: self._open_dir(app.settings.activity_backup_dir)).pack(
            side="left", padx=(int(20 * sc), 0))
        ttk.Button(foot, text=tr("Zamknij"), command=self.destroy).pack(side="right")
        ttk.Button(foot, text=tr("Cofnij podmiany…"), command=app.on_undo_switch).pack(side="right", padx=(0, 8))
        self.make_progress(foot, side="right", padx=int(16 * app.ui["scale"]))
        self.lbl_count = ttk.Label(foot, text="", style="Muted.TLabel")
        self.lbl_count.pack(side="right", padx=(0, int(16 * sc)))

        body = ttk.Frame(frm)
        body.pack(fill="both", expand=True, pady=(int(10 * sc), 0))
        self.tree = ttk.Treeview(body, columns=SW_COLUMNS, show="tree headings", selectmode="extended")
        self.tree.column("#0", width=app.check_col_w, minwidth=app.check_col_w, stretch=False, anchor="center")
        for c, title, w, stretch in [
            ("date", tr("Data"), 125, False), ("zwift", tr("Jazda z pliku"), 265, False),
            ("info", tr("Czas · dystans · moc · tętno"), 225, False),
            ("garmin", tr("Do usunięcia w Garmin Connect"), 330, False),
            ("status", tr("Status"), 170, False), ("notes", tr("Uwagi"), 300, True),
        ]:
            self.tree.heading(c, text=PAD + title, anchor="w")
            self.tree.column(c, width=int(w * sc), anchor="w", stretch=stretch)
        self.sorter = ColumnSorter(self.tree, self._sort_key)
        for tag, color in (("done", theme.GREEN), ("muted", theme.MUTED), ("error", theme.RED),
                           ("active", theme.ACCENT)):
            self.tree.tag_configure(tag, foreground=color)
        self.tree.tag_configure("alt", background=theme.ROW_ALT)
        sb = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<space>", self._on_space)
        self.tree.bind("<Double-1>", self._on_double)
        self.bind("<Escape>", lambda e: self.destroy())
        self.set_groups(app.sw_groups)
        theme.dark_title_bar(self)
        self.focus_set()
        if not app.sw_groups and not app.blocked and (app.uploader.logged_in or app.uploader.has_saved_tokens()):
            self.after(100, self.on_analyze)

    # ---------------------------------------------------------------- akcje
    @staticmethod
    def _open_dir(p: Path) -> None:
        p.mkdir(parents=True, exist_ok=True)
        os.startfile(p)  # noqa: S606

    def _on_pause(self, _event=None) -> None:
        self.app.settings.switch_pause_s = int(self.var_pause.get())
        self.app.settings.save()

    def _on_watch(self) -> None:
        """Inny plan dla tych samych jazd — bez ponownej analizy. Zaznaczenie zmienia się tylko tam, gdzie zmieniło się
        domyślne (np. doszło ostrzeżenie)."""
        on = self.var_watch.get()
        self.app.settings.switch_watch = on
        self.app.settings.save()
        for key, g in self.groups.items():
            before = g.default_checked
            classify(g, on)
            if g.default_checked != before:
                (self.checked.add if g.default_checked else self.checked.discard)(key)
            if not g.checkable:
                self.checked.discard(key)
        self.fill()

    def _on_effect(self, _event=None) -> None:
        self.app.settings.switch_watch_effect = self.var_effect.get() == self.effect_labels[1]
        self.app.settings.save()

    def on_analyze(self) -> None:
        if self.app.blocked:
            messagebox.showinfo(tr("Podmiana"), tr("Poczekaj, aż skończy się bieżące zadanie."), parent=self)
            return
        d1, d2 = parse_day(self.var_from.get()), parse_day(self.var_to.get())
        if not d1 or not d2 or d1 > d2:
            messagebox.showerror(tr("Okres"), tr("Podaj daty w formacie RRRR-MM-DD (np. 2024-12-19), „od” nie później "
                                             "niż „do”."), parent=self)
            return
        self.lbl_count.configure(text=tr("Analizuję… (szczegóły w logu głównego okna)"))
        self.app.start_switch_analyze(d1, d2)

    def on_run(self) -> None:
        if self.app.blocked:
            messagebox.showinfo(tr("Podmiana"), tr("Poczekaj, aż skończy się bieżące zadanie."), parent=self)
            return
        sel = [self.groups[k] for k in self.tree.get_children() if k in self.checked]
        sel += [self.groups[k] for k in self.checked if k in self.groups and not self.tree.exists(k)]
        if not sel:
            messagebox.showinfo(tr("Nic nie zaznaczono"), tr("Kliknij „Analizuj”, a potem zaznacz jazdy kwadracikiem "
                                                         "(albo „Zaznacz gotowe”)."), parent=self)
            return
        s, journal = self.app.settings, self.app.journal
        n_del = sum(len(g.delete) for g in sel)
        n_up = sum(len(g.to_send(journal.get(g.record).get("new_ids") or {})) for g in sel)
        n_watch = sum(len(g.watch) for g in sel)
        n_multi = sum(1 for g in sel if len(g.rides) > 1)
        msg = (tr("Wymienić {n} jazd?\n\n• Do Garmin Connect zostanie wysłanych {n_up} plików — każdy "
                  "jako osobna aktywność").format(n=len(sel), n_up=n_up)
               + (tr(" ({n_multi} sesji składa się z kilku plików)").format(n_multi=n_multi) if n_multi else "") + tr(".\n• Z Garmin Connect "
                                                                                              "zostanie usuniętych "
                                                                                              "{n_del} aktywności — "
                                                                                              "najpierw każda "
                                                                                              "zostanie zapisana "
                                                                                              "jako kopia w:\n  "
                                                                                              "{folder}\n\n"
                                                                                              "Usunięcia w Garmin "
                                                                                              "Connect nie da się "
                                                                                              "cofnąć — można "
                                                                                              "jedynie zaimportować "
                                                                                              "kopię. Wskaźniki "
                                                                                              "Garmina z "
                                                                                              "przeszłości "
                                                                                              "(obciążenie, efekt "
                                                                                              "treningowy, VO2max) "
                                                                                              "mogą się nie "
                                                                                              "przeliczyć.\n\nPrzerwa "
                                                                                              "między jazdami: "
                                                                                              "{switch_pause_s} s — "
                                                                                              "szacowany czas ok. "
                                                                                              "{max} min.").format(n_del=n_del, folder=s.activity_backup_dir, switch_pause_s=s.switch_pause_s, max=max(1, round((len(sel) * s.switch_pause_s + n_up * 15 + n_del * 5) / 60))))
        if n_watch:
            msg += tr("\n\nDo {n} jazd zostaną dołączone dane z zegarka — taka aktywność ma podpis zegarka, a nie urządzenia z "
                      "Ustawień. Efekt treningowy i obciążenie: {effect}.").format(n=n_watch, effect=self.var_effect.get())
        n_again = sum(1 for g in sel if g.state == ADD_WATCH)
        if n_again:
            msg += tr("\n\nW tym jazdy podmienione wcześniej: {n}. Nowa wersja zastąpi obecną i zachowa jej nazwę, ale komentarze, "
                      "polubienia i zdjęcia dodane do obecnej przepadną.").format(n=n_again)
        if not journal.our_ids() and len(sel) > 1:
            msg += (tr("\n\nTo pierwsza wymiana. Zalecamy najpierw wymienić jedną jazdę i sprawdzić wynik w Garmin "
                       "Connect (dwuklik na wierszu otwiera aktywność)."))
        if not messagebox.askyesno(tr("Wymiana jazd"), msg, parent=self, icon="warning", default="no"):
            return
        self.app.start_switch(sel)

    # ---------------------------------------------------------------- lista
    def set_groups(self, groups: list[Group]) -> None:
        old = self.groups
        self.groups = {g.key: g for g in groups}
        keep = {k for k in self.checked if k in self.groups and self.groups[k].checkable}
        fresh = {g.key for g in groups if g.default_checked and g.key not in old}
        self.checked = keep | fresh
        self.fill()

    def _visible(self, g: Group) -> bool:
        return self.var_all.get() or g.state not in (CONFLICT, UNDONE)

    @staticmethod
    def _row_tags(index: int, tag: str) -> tuple[str, ...]:
        return tuple(t for t in (tag, "alt" if index % 2 else "") if t)

    def _row_values(self, g: Group) -> tuple:
        start = datetime.fromtimestamp(g.start)
        zname = self.app.switch_name(max(g.rides, key=lambda e: e.summary.elapsed_s or 0))
        if len(g.rides) > 1:
            zname = tr("{zname}  (+{x} osobno)").format(zname=zname, x=len(g.rides) - 1)
        el = sum((e.summary.elapsed_s or 0) for e in g.rides)
        dist = sum((e.summary.distance_m or 0) for e in g.rides)
        powers = [e.summary.avg_power for e in g.rides if e.summary.avg_power]
        hrs = [e.summary.avg_hr for e in g.rides if e.summary.avg_hr]
        h, rest = divmod(int(el), 3600)
        dur = (f"{h}:{rest // 60:02d} h" if h else f"{rest // 60} min") if el else ""
        info = " · ".join(x for x in (dur, f"{dist / 1000:.1f} km" if dist else "",
                                       f"{max(powers)} W" if powers else "",
                                       f"{max(hrs)} bpm" if hrs else tr("bez tętna")) if x)
        targets = g.other if g.state == CONFLICT else g.delete
        garmin = "; ".join(tr("{x} ({source}, {minutes} min)").format(x=a.name or a.type_key, source=a.source, minutes=a.minutes) for a in targets)
        notes = "; ".join(n.lstrip("! ") for n in g.notes)
        return (PAD + start.strftime("%d.%m.%Y %H:%M"), PAD + zname, PAD + info, PAD + garmin,
                PAD + tr(STATE_TEXT[g.state]), PAD + notes)

    def _sort_key(self, key: str, col: str):
        """„Czas · dystans…” sortuje się po czasie jazdy, reszta po dacie albo tekście."""
        g = self.groups[key]
        if col == "date":
            return g.start
        if col == "info":
            return sum((e.summary.elapsed_s or 0) for e in g.rides) or None
        return text_key(self.tree.set(key, col))

    def fill(self) -> None:
        self.tree.delete(*self.tree.get_children())
        visible = [g for g in self.groups.values() if self._visible(g)]
        for i, g in enumerate(visible):
            img = "" if not g.checkable else self.app.img_on if g.key in self.checked else self.app.img_off
            tag = "muted" if g.state in (DONE, CONFLICT, UPLOAD_ONLY, UNDONE) else ""
            self.tree.insert("", "end", iid=g.key, image=img, values=self._row_values(g),
                             tags=self._row_tags(i, tag))
        self.sorter.apply()
        self.update_state()

    def update_state(self) -> None:
        busy, running = self.app.blocked, self.app.running
        sel = [self.groups[k] for k in self.checked if k in self.groups]
        n_del = sum(len(g.delete) for g in sel)
        n_ready = sum(1 for g in self.groups.values() if g.state in (READY, DELETE_ONLY))
        n_done = sum(1 for g in self.groups.values() if g.state == DONE)
        if self.groups or not busy:
            n_add = sum(1 for g in self.groups.values() if g.state == ADD_WATCH)
            text = tr("Zaznaczono: {n} (usunięcie {n_del} w Garminie)  ·  Do wymiany: {n_ready} "
                      " ·  Podmienione: {n_done}").format(n=len(sel), n_del=n_del, n_ready=n_ready, n_done=n_done + n_add)
            self.lbl_count.config(text=text + (tr(" (do uzupełnienia: {n})").format(n=n_add) if n_add else ""))
        self.btn_run.config(text=tr("Wymień zaznaczone ({n})").format(n=len(sel)) if sel else tr("Wymień zaznaczone"),
                            state="disabled" if busy or not sel else "normal")
        self.btn_analyze.config(state="disabled" if busy else "normal")
        self.btn_ready.config(state="disabled" if busy else "normal")
        self.btn_stop.config(state="normal" if running else "disabled")
        self.chk_watch.config(state="disabled" if busy else "normal")
        self.cmb_effect.config(state="readonly" if self.var_watch.get() and not busy else "disabled")
        rows = [k for k in self.tree.get_children() if self.groups[k].checkable]
        n_on = sum(1 for k in rows if k in self.checked)
        head = self.app.img_off if n_on == 0 else (self.app.img_on if n_on == len(rows) else self.app.img_part)
        self.tree.heading("#0", image=head, command=self.on_toggle_all)

    def _set_checked(self, key: str, on: bool) -> None:
        g = self.groups.get(key)
        if on and (g is None or not g.checkable):
            return
        (self.checked.add if on else self.checked.discard)(key)
        if self.tree.exists(key) and g is not None and g.checkable:
            self.tree.item(key, image=self.app.img_on if on else self.app.img_off)

    def _on_click(self, event):
        if self.tree.identify_region(event.x, event.y) in ("tree", "cell") \
                and self.tree.identify_column(event.x) == "#0":
            key = self.tree.identify_row(event.y)
            if key and not self.app.running:
                self._set_checked(key, key not in self.checked)
                self.update_state()
            return "break"
        return None

    def _on_space(self, _event):
        if self.app.running:
            return "break"
        sel = self.tree.selection()
        if sel:
            on = any(k not in self.checked for k in sel)
            for k in sel:
                self._set_checked(k, on)
            self.update_state()
        return "break"

    def on_toggle_all(self) -> None:
        if self.app.running:
            return
        rows = [k for k in self.tree.get_children() if self.groups[k].checkable]
        on = any(k not in self.checked for k in rows)
        for k in rows:
            self._set_checked(k, on)
        self.update_state()

    def on_select_ready(self) -> None:
        if self.app.running:
            return
        for k in self.tree.get_children():
            self._set_checked(k, self.groups[k].default_checked)
        self.update_state()

    def on_uncheck_all(self) -> None:
        if self.app.running:
            return
        for k in list(self.checked):
            self._set_checked(k, False)
        self.update_state()

    def _on_double(self, event):
        key = self.tree.identify_row(event.y)
        g = self.groups.get(key)
        if not g or self.tree.identify_column(event.x) == "#0":
            return
        sent = self.app.journal.get(g.record).get("new_ids") or {}
        new = [sent[ride_key(e)] for e in g.rides if ride_key(e) in sent] or list(g.covered.values())
        aid = (new[0] if new else None) or (g.delete[0].id if g.delete else None)
        if aid:
            webbrowser.open(ACTIVITY_URL.format(aid))

    def set_status(self, key: str, text: str, tag: str = "") -> None:
        if self.tree.exists(key):
            self.tree.set(key, "status", PAD + text)
            self.tree.item(key, tags=self._row_tags(self.tree.index(key), tag))

    def mark_replaced(self, key: str) -> None:
        """Wymiana udana: wiersz wyszarzony, bez kwadracika."""
        self._set_checked(key, False)
        g = self.groups.get(key)
        if g:
            g.state = DONE
            g.replaced = True
            g.notes = []
        if self.tree.exists(key):
            self.tree.item(key, image="", tags=self._row_tags(self.tree.index(key), "muted"))
            self.tree.set(key, "garmin", PAD)
            self.tree.set(key, "notes", PAD)
            self.tree.set(key, "status", PAD + tr(STATE_TEXT[DONE]))
        self.update_state()
