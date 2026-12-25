"""Okna dialogowe: Pomoc, logowanie (Garmin/Zwift), aplikacja API Stravy i Ustawienia."""

from __future__ import annotations

import json
import platform
import re
import threading
import time
import tkinter as tk
import webbrowser
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING
import urllib.error
import urllib.request

import background
import devices
import i18n
import settings as cfg
import theme
from merge_preview import Merged, MergeRide, Preview, on_map, project, route_preview, stats_rows
from power_stats import FTP_MAX, FTP_MIN, valid_ftp
from strava_api import SETTINGS_URL as STRAVA_SETTINGS_URL
from zwift_feed import FEED_MAX_DAYS
from i18n import tr

if TYPE_CHECKING:
    from app import App

FEEDBACK_FORM_URL = "https://formspree.io/f/myejnelv"  # formularz Formspree autora — zgłoszenia przychodzą mailem


TITLE_BAR = 32       # wysokość paska tytułu okna (px przy 100%), do mieszczenia okien na ekranie


def work_area(w: tk.Misc) -> tuple[int, int, int, int]:
    """Obszar roboczy (bez paska zadań) monitora, na którym jest okno w: left, top, right, bottom."""
    try:
        import ctypes
        from ctypes import wintypes as wt

        class MonitorInfo(ctypes.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]

        u = ctypes.windll.user32
        hwnd = u.GetParent(w.winfo_id()) or w.winfo_id()
        mi = MonitorInfo()
        mi.cbSize = ctypes.sizeof(MonitorInfo)
        if u.GetMonitorInfoW(u.MonitorFromWindow(hwnd, 2), ctypes.byref(mi)):
            r = mi.rcWork
            return r.left, r.top, r.right, r.bottom
    except Exception:  # noqa: BLE001 — poza Windows albo bez okna: cały ekran
        pass
    return 0, 0, w.winfo_screenwidth(), w.winfo_screenheight()


class Dialog(tk.Toplevel):
    def __init__(self, parent: App, title: str) -> None:
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.configure(background=parent.ui["bg"])
        self.sc = parent.ui["scale"]

    def show(self) -> None:
        self.update_idletasks()
        p = self.master
        left, top, right, bottom = work_area(p)
        w, h = self.winfo_reqwidth(), self.winfo_reqheight() + int(TITLE_BAR * self.sc)
        x = p.winfo_rootx() + (p.winfo_width() - w) // 2
        y = p.winfo_rooty() + (p.winfo_height() - h) // 3
        x = max(left, min(x, right - w))
        y = max(top, min(y, bottom - h))
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        theme.dark_title_bar(self)
        self.grab_set()
        self.wait_window()


class HelpWindow(tk.Toplevel):
    """Okno pomocy (niemodalne — można korzystać z aplikacji przy otwartej pomocy)."""

    def __init__(self, parent: App) -> None:
        if i18n.current() == "en":
            from help_text_en import HELP_EN as HELP
        else:
            from help_text import HELP
        super().__init__(parent)
        self.transient(parent)
        sc = parent.ui["scale"]
        self.title(tr("Pomoc — Trainers2Connect"))
        self.configure(background=parent.ui["bg"])
        self.geometry(f"{int(760 * sc)}x{int(640 * sc)}")
        self.minsize(int(480 * sc), int(320 * sc))
        frm = ttk.Frame(self, padding=(int(18 * sc), int(14 * sc), int(18 * sc), int(14 * sc)))
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=tr("Pomoc"), style="Title.TLabel").pack(anchor="w")
        ttk.Label(frm, text=tr("Trainers2Connect {VERSION}").format(VERSION=parent.VERSION), style="Subtitle.TLabel").pack(anchor="w")
        ttk.Button(frm, text=tr("Zamknij"), style="Accent.TButton", command=self.destroy).pack(
            side="bottom", anchor="e", pady=(int(12 * sc), 0))
        body = ttk.Frame(frm)
        body.pack(fill="both", expand=True, pady=(int(10 * sc), 0))
        txt = tk.Text(body, wrap="word", cursor="arrow")
        theme.style_text(txt)
        txt.configure(font=(theme.FONT, 10), padx=int(14 * sc), pady=int(10 * sc), spacing1=2, spacing3=4)
        sb = ttk.Scrollbar(body, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        txt.tag_configure("h", font=(theme.FONT, 12, "bold"), foreground=theme.ACCENT,
                          spacing1=int(14 * sc), spacing3=int(2 * sc))
        txt.tag_configure("p", lmargin1=0, lmargin2=0)
        ind = int(18 * sc)
        txt.tag_configure("li", lmargin1=int(6 * sc), lmargin2=ind)
        txt.tag_configure("sub", lmargin1=ind, lmargin2=ind)
        for head, paras in HELP:
            txt.insert("end", head + "\n", "h")
            for p in paras:
                txt.insert("end", p.lstrip("\t") + "\n", {"•": "li", "\t": "sub"}.get(p[0], "p"))
        txt.configure(state="disabled")
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
        y = parent.winfo_rooty() + int(40 * sc)
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        theme.dark_title_bar(self)
        self.focus_set()


class StravaAppDialog(Dialog):
    """Client ID i Client Secret własnej aplikacji API Stravy (potrzebne do logowania przez OAuth)."""

    def __init__(self, parent: App, client_id: str, client_secret: str) -> None:
        super().__init__(parent, tr("Połączenie ze Stravą"))
        self.result = None
        sc = self.sc
        frm = ttk.Frame(self, padding=int(18 * sc))
        frm.pack(fill="both")
        ttk.Label(frm, text=tr("Połącz ze Stravą"), style="Section.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        steps = (
            tr("Strava wymaga własnej „aplikacji API”, a od czerwca 2026 do jej używania zwykle także płatnej subskrypcji "
               "Stravy. Bez połączenia ze Stravą reszta programu działa normalnie.\n\nJednorazowo:\n1. Otwórz "
               "strava.com/settings/api (przycisk niżej) i utwórz aplikację: nazwa dowolna, np. "
               "„Trainers2Connect”, kategoria dowolna, Website np. http://localhost, Authorization Callback "
               "Domain: localhost.\n2. Skopiuj tutaj „Client ID” i „Client Secret”.\n3. Kliknij „Połącz” — w "
               "przeglądarce otworzy się strona Stravy; kliknij tam „Autoryzuj”.\n\nAplikacja tylko czyta "
               "listę Twoich aktywności. Zmienić może wyłącznie nazwę i opis scalonego treningu — jeśli włączysz to przy "
               "scalaniu, Strava poprosi o osobną zgodę. Hasło do Stravy "
               "wpisujesz wyłącznie na stronie Stravy."))
        ttk.Label(frm, text=steps, style="Muted.TLabel", wraplength=int(460 * sc), justify="left").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 10))
        ttk.Button(frm, text=tr("Otwórz strava.com/settings/api"),
                   command=lambda: webbrowser.open(STRAVA_SETTINGS_URL)).grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(0, 10))
        ttk.Label(frm, text="Client ID").grid(row=3, column=0, sticky="w")
        self.e_id = ttk.Entry(frm, width=40)
        self.e_id.insert(0, client_id)
        self.e_id.grid(row=3, column=1, pady=4, padx=(12, 0), sticky="w")
        ttk.Label(frm, text="Client Secret").grid(row=4, column=0, sticky="w")
        self.e_secret = ttk.Entry(frm, width=40, show="•")
        self.e_secret.insert(0, client_secret)
        self.e_secret.grid(row=4, column=1, pady=4, padx=(12, 0), sticky="w")
        self.err = ttk.Label(frm, text="", style="Error.TLabel")
        self.err.grid(row=5, column=0, columnspan=3, sticky="w")
        btns = ttk.Frame(frm)
        btns.grid(row=6, column=0, columnspan=3, pady=(12, 0), sticky="e")
        ttk.Button(btns, text=tr("Anuluj"), command=self.destroy).pack(side="right")
        ttk.Button(btns, text=tr("Połącz"), style="Accent.TButton", command=self._ok).pack(side="right", padx=8)
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        (self.e_secret if client_id else self.e_id).focus_set()
        self.show()

    def _ok(self) -> None:
        cid, secret = self.e_id.get().strip(), self.e_secret.get().strip()
        if not cid.isdigit():
            self.err.configure(text=tr("Client ID to liczba (np. 123456)."))
            return
        if len(secret) < 20:
            self.err.configure(text=tr("Wklej cały Client Secret (40 znaków; na stronie Stravy kliknij „Pokaż”)."))
            return
        self.result = (cid, secret)
        self.destroy()


class MergeDialog(Dialog):
    """Scalanie treningów. Po lewej wybór jazd (każda ze swoim światem), nazwa, usunięcie pojedynczych jazd z Garmin Connect i
    przeniesienie nazwy i opisów na Stravę, po prawej wynik: statystyki i trasa. strava_connected, strava_can_write — czy aplikacja jest połączona ze Stravą i ma zgodę na zmiany.
    result: (numery wybranych jazd, nazwa, usuń pojedyncze, przenieś opisy) albo None po anulowaniu."""

    NAME_CHARS = 48       # dłuższe nazwy na liście są ucinane
    POLL_MS = 60          # co ile sprawdzać, czy podgląd jest już policzony
    COLORS = ("#3b9eff", "#ff8a3d", "#35b36a", "#c868dc", "#cf9b00", "#ff5c7a", "#1fb0b0", "#9583f5")    # trasy kolejnych jazd

    def __init__(self, parent: App, text: str, rides: list[MergeRide], send: bool, strava_connected: bool = False,
                 strava_can_write: bool = False) -> None:
        super().__init__(parent, tr("Scal i przetwórz"))
        self.result = None
        self.rides = rides
        self.default_name = ""
        sc = self.sc
        wrap = int(480 * sc)
        in_garmin = sum(r.in_garmin for r in rides)
        self.var_rides = [tk.BooleanVar(self, value=True) for _ in rides]
        self.chk_remove: ttk.Checkbutton | None = None
        self.var_remove = tk.BooleanVar(self, value=send and in_garmin > 0)
        self.var_texts = tk.BooleanVar(self, value=send and strava_connected and strava_can_write)
        body = ttk.Frame(self, padding=int(18 * sc))
        body.pack(fill="both")
        body.rowconfigure(0, weight=1)
        frm = ttk.Frame(body)
        frm.grid(row=0, column=0, sticky="nw")
        ttk.Label(frm, text=text, wraplength=wrap, justify="left").pack(anchor="w")
        lst = ttk.Frame(frm)
        lst.pack(fill="x", pady=(int(4 * sc), 0))
        lst.columnconfigure(0, weight=1)
        self.dots: list[ttk.Label] = []       # kolor trasy danej jazdy na mapce
        for i, (r, var) in enumerate(zip(rides, self.var_rides)):
            name = r.name if len(r.name) <= self.NAME_CHARS else r.name[:self.NAME_CHARS - 1].rstrip() + "…"
            ttk.Checkbutton(lst, text=f"{r.start}  {name}  ({r.duration})", variable=var,
                            command=self._on_rides).grid(row=i, column=0, sticky="w")
            self.dots.append(ttk.Label(lst))
            self.dots[-1].grid(row=i, column=1, padx=(int(20 * sc), int(6 * sc)))
            ttk.Label(lst, text=r.place).grid(row=i, column=2, sticky="w")
        self.lbl_count = ttk.Label(frm, style="Muted.TLabel")
        self.lbl_count.pack(anchor="w", pady=(int(4 * sc), 0))
        ttk.Label(frm, text=tr("Nazwa scalonego treningu"), style="Muted.TLabel").pack(anchor="w", pady=(int(12 * sc), 2))
        self.e_name = ttk.Entry(frm, width=52)
        self.e_name.pack(anchor="w", fill="x")
        hint = {"style": "Muted.TLabel", "wraplength": wrap - int(26 * sc), "justify": "left"}
        if send and in_garmin:
            self.chk_remove = ttk.Checkbutton(frm, variable=self.var_remove)
            self.chk_remove.pack(anchor="w", pady=(int(14 * sc), 0))
            ttk.Label(frm, text=tr("Dopiero wtedy, gdy scalony trening będzie już w Garmin Connect. Wcześniej aplikacja zapisze ich "
                                   "kopie. Jeśli zostaną, dystans, TSS i obciążenie policzą się podwójnie."), **hint).pack(
                anchor="w", padx=(int(26 * sc), 0))
        if send:
            ttk.Checkbutton(frm, text=tr("Przenieś na Stravę nazwę i opisy pojedynczych jazd"), variable=self.var_texts,
                            state="normal" if strava_connected else "disabled").pack(anchor="w", pady=(int(14 * sc), 0))
            info = tr("Opisy to na przykład nazwy tras ze Zwifta. Pojedyncze jazdy usuń potem na Stravie ręcznie, bo aplikacja nie może "
                      "tego zrobić.")
            if not strava_connected:
                info += tr(" Najpierw połącz aplikację ze Stravą (przycisk u góry okna).")
            elif not strava_can_write:
                info += tr(" Za pierwszym razem Strava poprosi w przeglądarce o zgodę na zmianę aktywności.")
            ttk.Label(frm, text=info, **hint).pack(anchor="w", padx=(int(26 * sc), 0))
        self._build_result(body)
        btns = ttk.Frame(body)
        btns.grid(row=1, column=0, columnspan=2, sticky="e", pady=(int(16 * sc), 0))
        ttk.Button(btns, text=tr("Anuluj"), command=self.destroy).pack(side="right")
        self.btn_ok = ttk.Button(btns, text=tr("Scal i wyślij") if send else tr("Scal i zapisz"), style="Accent.TButton",
                                 command=self._ok)
        self.btn_ok.pack(side="right", padx=8)
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.tracks: list | None = None
        self.preview = Preview(rides)
        self._poll_id = self.after(self.POLL_MS, self._poll)
        self._on_rides()
        self.e_name.select_range(0, "end")
        self.e_name.focus_set()
        self.show()

    def _build_result(self, body: ttk.Frame) -> None:
        """Prawa strona okna: statystyki scalonego treningu, mapka i opis trasy."""
        sc = self.sc
        wrap = int(400 * sc)
        res = ttk.Frame(body)
        res.grid(row=0, column=1, sticky="nsew", padx=(int(28 * sc), 0))
        res.columnconfigure(0, weight=1)
        res.rowconfigure(3, weight=1)
        ttk.Label(res, text=tr("Po scaleniu"), style="Section.TLabel").grid(row=0, column=0, sticky="w")
        grid = ttk.Frame(res)
        grid.grid(row=1, column=0, sticky="ew", pady=(int(4 * sc), 0))
        self.stats: list[ttk.Label] = []
        for i, (label, value) in enumerate(stats_rows(None)):
            cell = ttk.Frame(grid)
            cell.grid(row=i // 3, column=i % 3, sticky="w", pady=(int(4 * sc), 0))
            grid.columnconfigure(i % 3, weight=1, uniform="stat")
            ttk.Label(cell, text=label, style="Muted.TLabel").pack(anchor="w")
            self.stats.append(ttk.Label(cell, text=value, style="Section.TLabel"))
            self.stats[-1].pack(anchor="w")
        self.lbl_error = ttk.Label(res, style="Error.TLabel", wraplength=wrap, justify="left")
        self.lbl_error.grid(row=2, column=0, sticky="w")
        self.map = tk.Canvas(res, width=wrap, height=int(230 * sc), background=theme.SURFACE, highlightthickness=1,
                             highlightbackground=theme.TRACK)
        self.map.grid(row=3, column=0, sticky="nsew", pady=(int(10 * sc), int(6 * sc)))
        self.map.bind("<Configure>", lambda e: self._draw_map())
        self.lbl_route = ttk.Label(res, wraplength=wrap, justify="left")
        self.lbl_route.grid(row=4, column=0, sticky="w")
        self.lbl_lost = ttk.Label(res, style="Muted.TLabel", wraplength=wrap, justify="left")
        self.lbl_lost.grid(row=5, column=0, sticky="w")

    def destroy(self) -> None:
        if getattr(self, "preview", None):
            self.preview.close()
            self.after_cancel(self._poll_id)
            self.preview = None
        super().destroy()

    def _poll(self) -> None:
        """Odbiera gotowe wyniki z wątku podglądu."""
        while not self.preview.out.empty():
            kind, *rest = self.preview.out.get()
            if kind == "tracks":
                self.tracks, = rest
                self._draw_map()
            elif rest[0] == tuple(self._chosen()):         # wynik dawnego wyboru już nie obowiązuje
                self._show_stats(rest[1])
        self._poll_id = self.after(self.POLL_MS, self._poll)

    def _show_stats(self, m: Merged | None) -> None:
        for lbl, (_, value) in zip(self.stats, stats_rows(m)):
            lbl.configure(text=value)
        self.lbl_error.configure(text=m.error if m else "")
        if m and m.error:                 # scalanie skończyłoby się tym samym błędem
            self.btn_ok.configure(state="disabled")

    def _draw_map(self) -> None:
        """Trasy wybranych jazd w kolorach z listy; linia przerywana łączy kolejne jazdy, tak jak zrobi to mapa w serwisie."""
        c, sc = self.map, self.sc
        c.delete("all")
        w, h = max(c.winfo_width(), c.winfo_reqwidth()), max(c.winfo_height(), c.winfo_reqheight())
        shown = self._shown()
        if self.tracks is None or not shown:
            c.create_text(w // 2, h // 2, fill=theme.MUTED, font=(theme.FONT, 10),
                          text=tr("Brak trasy na mapie") if not shown else tr("Wczytuję trasę…"))
            return
        lines = project([self.tracks[i] for i in shown], w, h, int(18 * sc))
        drawn = [(i, px) for i, px in zip(shown, lines) if px]
        for (_, a), (_, b) in zip(drawn, drawn[1:]):
            c.create_line(*a[-1], *b[0], fill=theme.MUTED, dash=(4, 4))
        for i, px in drawn:
            if len(px) > 1:
                c.create_line(px, fill=self.COLORS[i % len(self.COLORS)], width=max(2, round(2 * sc)), joinstyle="round")
        r = round(4 * sc)
        for (x, y), color in ((drawn[0][1][0], theme.GREEN), (drawn[-1][1][-1], theme.RED)) if drawn else ():
            c.create_oval(x - r, y - r, x + r, y + r, fill=color, outline=theme.SURFACE)

    def _shown(self) -> list[int]:
        """Numery wybranych jazd, które będą miały trasę na mapie."""
        chosen = self._chosen()
        if len(chosen) < 2:
            return []
        return [i for i, there in zip(chosen, on_map([self.rides[i] for i in chosen])) if there]

    def _chosen(self) -> list[int]:
        return [i for i, var in enumerate(self.var_rides) if var.get()]

    def _on_rides(self) -> None:
        """Zmiana wyboru: nazwa najdłuższej z wybranych jazd (chyba że wpisano własną), wynik scalenia, liczniki i przycisk."""
        chosen = [self.rides[i] for i in self._chosen()]
        if chosen and self.e_name.get().strip() in ("", self.default_name):
            self.default_name = max(chosen, key=lambda r: r.length_s).name
            self.e_name.delete(0, "end")
            self.e_name.insert(0, self.default_name)
        enough = len(chosen) >= 2
        self.lbl_count.configure(text=tr("Wybrano: {n} z {n_all}").format(n=len(chosen), n_all=len(self.rides)) if enough
                                 else tr("Wybierz co najmniej dwie jazdy."))
        self.btn_ok.configure(state="normal" if enough else "disabled")
        route, lost = route_preview(chosen) if enough else ("", "")
        self.lbl_route.configure(text=route)
        self.lbl_lost.configure(text=lost)
        shown = self._shown()
        for i, dot in enumerate(self.dots):
            dot.configure(text="⬤" if i in shown else "◯", font=(theme.FONT, 7),
                          foreground=self.COLORS[i % len(self.COLORS)] if i in shown else theme.MUTED)
        self._show_stats(None if enough else Merged())
        if enough:
            self.preview.ask(tuple(self._chosen()))
        self._draw_map()
        if self.chk_remove:
            n = sum(r.in_garmin for r in chosen)
            self.chk_remove.configure(text=tr("Usuń pojedyncze jazdy z Garmin Connect (jest ich tam: {n})").format(n=n),
                                      state="normal" if n else "disabled")

    def _ok(self) -> None:
        chosen = self._chosen()
        if str(self.btn_ok.cget("state")) == "disabled":           # Enter działa także przy wyłączonym przycisku
            return
        remove = self.var_remove.get() and any(self.rides[i].in_garmin for i in chosen)
        self.result = (chosen, self.e_name.get().strip() or self.default_name, remove, self.var_texts.get())
        self.destroy()


class FeedbackDialog(Dialog):
    """„Zgłoś coś”: uwaga, błąd albo pomysł do autora. „Wyślij” wysyła zgłoszenie przez formularz Formspree
    (trafia do autora); gdy się nie uda (brak internetu, limit), treść można skopiować i wysłać później."""

    KINDS = ("Błąd", "Pomysł", "Inne")

    def __init__(self, parent: App) -> None:
        super().__init__(parent, tr("Zgłoś coś"))
        self.app = parent
        self._sending = False
        sc = self.sc
        frm = ttk.Frame(self, padding=int(18 * sc))
        frm.pack(fill="both")
        frm.columnconfigure(1, weight=1)
        ttk.Label(frm, text=tr("Zgłoś coś"), style="Section.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(frm, text=tr("Znalazłeś błąd, masz pomysł albo uwagę? Napisz — zgłoszenie trafi prosto do autora "
                               "aplikacji."), style="Muted.TLabel", wraplength=int(480 * sc),
                  justify="left").grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 10))
        kind = ttk.Frame(frm)
        kind.grid(row=2, column=0, columnspan=2, sticky="w")
        self.var_kind = tk.StringVar(value=tr(self.KINDS[0]))
        for k in self.KINDS:
            ttk.Radiobutton(kind, text=tr(k), value=tr(k), variable=self.var_kind).pack(
                side="left", padx=(0, int(14 * sc)))
        self.txt = tk.Text(frm, width=60, height=9, wrap="word")
        theme.style_text(self.txt)
        self.txt.configure(font=(theme.FONT, 10), padx=int(8 * sc), pady=int(6 * sc))
        self.txt.grid(row=3, column=0, columnspan=2, sticky="we", pady=(8, 0))
        ttk.Label(frm, text=tr("Twój e-mail (jeśli chcesz odpowiedzi):")).grid(row=4, column=0, sticky="w", pady=(10, 0))
        self.e_email = ttk.Entry(frm)
        self.e_email.grid(row=4, column=1, sticky="we", padx=(10, 0), pady=(10, 0))
        self.var_log = tk.BooleanVar(value=False)
        ttk.Checkbutton(frm, text=tr("Dołącz ostatnie wpisy z logu (pomaga znaleźć przyczynę błędu)"),
                        variable=self.var_log).grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(frm, text=tr("Do zgłoszenia dołączana jest wersja aplikacji i Windows."),
                  style="Muted.TLabel", wraplength=int(480 * sc), justify="left").grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.err = ttk.Label(frm, text="", style="Error.TLabel", wraplength=int(480 * sc), justify="left")
        self.err.grid(row=7, column=0, columnspan=2, sticky="w")
        btns = ttk.Frame(frm)
        btns.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        self.btn_send = ttk.Button(btns, text=tr("Wyślij"), style="Accent.TButton", command=self._send)
        self.btn_send.pack(side="left")
        ttk.Button(btns, text=tr("Anuluj"), command=self.destroy).pack(side="right", padx=(16, 0))
        # pokazywany dopiero, gdy wysłanie się nie uda
        self.btn_copy = ttk.Button(btns, text=tr("Kopiuj treść"), command=self._copy)
        self.bind("<Escape>", lambda e: self.destroy())
        self.txt.focus_set()
        self.show()

    def _message(self) -> tuple[str, str] | None:
        text = self.txt.get("1.0", "end").strip()
        if not text:
            self.err.configure(text=tr("Wpisz treść zgłoszenia."))
            self.txt.focus_set()
            return None
        self.err.configure(text="")
        subject = tr("Trainers2Connect {VERSION} — {get}").format(VERSION=self.app.VERSION, get=self.var_kind.get())
        info = tr("Trainers2Connect {VERSION}, {platform}, {current}").format(VERSION=self.app.VERSION, platform=platform.platform(), current=i18n.current())
        body = f"{text}\n\n---\n{info}"
        if self.var_log.get():
            lines = self.app.log_lines()[-40:]
            body += "\n\n" + "Log:" + "\n" + "\n".join(lines)
        return subject, body

    def _send(self) -> None:
        if self._sending:
            return
        msg = self._message()
        if msg is None:
            return
        email = self.e_email.get().strip()
        if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            self.err.configure(text=tr("Sprawdź adres e-mail (albo zostaw pole puste)."))
            self.e_email.focus_set()
            return
        self._sending = True
        self.btn_send.configure(text=tr("Wysyłanie…"), state="disabled")
        result: list = []
        threading.Thread(target=lambda: result.append(send_feedback(*msg, email)), daemon=True).start()

        def wait() -> None:
            if not result:
                self.after(150, wait)
                return
            if not self.winfo_exists():
                return
            self._sending = False
            err = result[0]
            if err is None:
                messagebox.showinfo(tr("Zgłoś coś"), tr("Wysłano — dziękuję za zgłoszenie!"), parent=self)
                self.destroy()
                return
            self.btn_send.configure(text=tr("Wyślij ponownie"), state="normal")
            self.err.configure(text=tr("Nie udało się wysłać ({err}). Spróbuj ponownie za chwilę albo skopiuj treść i "
                                       "wyślij później.").format(err=err))
            self.btn_copy.pack(side="left", padx=(8, 0))

        wait()

    def _copy(self) -> None:
        msg = self._message()
        if msg is None:
            return
        self.clipboard_clear()
        self.clipboard_append(f"{msg[0]}\n\n{msg[1]}")
        self.err.configure(text=tr("Skopiowano treść zgłoszenia."))


def send_feedback(subject: str, body: str, reply_to: str = "") -> str | None:
    """Wysyła zgłoszenie przez Formspree (mail do autora). Zwraca None albo krótki opis błędu."""
    data = {"_subject": subject, "message": body}
    if reply_to:
        data["email"] = reply_to
    req = urllib.request.Request(FEEDBACK_FORM_URL, data=json.dumps(data).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "application/json",
                                          "User-Agent": "Trainers2Connect"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:  # noqa: S310 (stały adres https)
            ok = json.loads(r.read() or b"{}").get("ok", r.status < 300)
            return None if ok else tr("błąd serwera")
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}"
    except (urllib.error.URLError, OSError, ValueError):
        return tr("brak połączenia z internetem")


class CredentialsDialog(Dialog):
    def __init__(self, parent: App, email: str, error: str = "", service: str = "Garmin Connect") -> None:
        super().__init__(parent, tr("Połączenie ze Zwift") if service == "Zwift"
                         else tr("Połączenie z {service}").format(service=service))
        self.result = None
        frm = ttk.Frame(self, padding=int(18 * self.sc))
        frm.pack(fill="both")
        ttk.Label(frm, text=tr("Zaloguj się do {service}").format(service=service), style="Section.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(frm, text=tr("Hasło nie jest zapisywane — aplikacja zapamiętuje tylko token logowania.")
                  + (tr(" Konto Zwift służy tylko do pobrania nazw i plików .fit aktywności oraz Twojego FTP.")
                     if service == "Zwift" else
                     tr(" Konto {service} służy tylko do pobrania nazw i plików .fit aktywności oraz Twojego FTP.").format(service=service)
                     if service == "MyWhoosh" else ""),
                  style="Muted.TLabel", wraplength=int(360 * self.sc)).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(2, 12))
        ttk.Label(frm, text=tr("E-mail")).grid(row=2, column=0, sticky="w")
        self.e_email = ttk.Entry(frm, width=36)
        self.e_email.insert(0, email)
        self.e_email.grid(row=2, column=1, pady=4, padx=(12, 0))
        ttk.Label(frm, text=tr("Hasło")).grid(row=3, column=0, sticky="w")
        self.e_pw = ttk.Entry(frm, width=36, show="•")
        self.e_pw.grid(row=3, column=1, pady=4, padx=(12, 0))
        if error:
            ttk.Label(frm, text=error, style="Error.TLabel", wraplength=int(360 * self.sc),
                      justify="left").grid(row=4, column=0, columnspan=2, sticky="w", pady=(10, 0))
        btns = ttk.Frame(frm)
        btns.grid(row=5, column=0, columnspan=2, pady=(16, 0), sticky="e")
        ttk.Button(btns, text=tr("Anuluj"), command=self.destroy).pack(side="right")
        ttk.Button(btns, text=tr("Zaloguj"), style="Accent.TButton", command=self._ok).pack(side="right", padx=8)
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        (self.e_pw if email else self.e_email).focus_set()
        self.show()

    def _ok(self) -> None:
        email, pw = self.e_email.get().strip(), self.e_pw.get()
        if not email or not pw:
            return
        self.result = (email, pw)
        self.destroy()


class SettingsDialog(Dialog):
    def __init__(self, parent: App, s: cfg.Settings) -> None:
        super().__init__(parent, tr("Ustawienia"))
        self.s, self.saved = s, False
        sc = self.sc
        btns = ttk.Frame(self, padding=(int(18 * sc), int(10 * sc), int(18 * sc), int(14 * sc)))
        btns.pack(side="bottom", fill="x")
        ttk.Separator(self, orient="horizontal").pack(side="bottom", fill="x")
        body = ttk.Frame(self)
        body.pack(side="top", fill="both", expand=True)
        canvas = tk.Canvas(body, highlightthickness=0, borderwidth=0, background=parent.ui["bg"])
        vsb = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        frm = ttk.Frame(canvas, padding=(int(18 * sc), int(16 * sc), int(18 * sc), int(12 * sc)))
        canvas.create_window((0, 0), window=frm, anchor="nw")
        canvas.pack(side="left", fill="both", expand=True)
        gap = int(14 * sc)

        def section(text: str, row: int) -> None:
            if not row:
                ttk.Label(frm, text=text, style="Section.TLabel").grid(row=row, column=0, columnspan=3,
                                                                       sticky="w", pady=(0, 4))
                return
            head = ttk.Frame(frm)
            head.grid(row=row, column=0, columnspan=3, sticky="we", pady=(gap, 4))
            ttk.Separator(head, orient="horizontal").pack(fill="x", pady=(0, gap))
            ttk.Label(head, text=text, style="Section.TLabel").pack(anchor="w")

        # skąd pliki .fit Zwift: foldery na dysku albo pobieranie z feedu (konta) Zwifta
        section(tr("Pliki .fit Zwift"), 0)
        self.var_source = tk.StringVar(value="feed" if s.from_feed else "folder")
        radios = ttk.Frame(frm)
        radios.grid(row=1, column=0, columnspan=3, sticky="w")
        ttk.Radiobutton(radios, value="folder", variable=self.var_source, command=self._on_source,
                        text=tr("Pobieranie plików .fit Zwift z folderu")).grid(row=0, column=0, sticky="w")
        ttk.Radiobutton(radios, value="feed", variable=self.var_source, command=self._on_source,
                        text=tr("Pobieranie plików .fit Zwift z feedu")).grid(row=1, column=0, sticky="w", pady=(4, 0))
        days = ttk.Frame(radios)
        days.grid(row=1, column=1, sticky="w", padx=(int(16 * sc), 0), pady=(4, 0))
        ttk.Label(days, text=tr("z ostatnich")).pack(side="left")
        self.var_feed_days = tk.StringVar(value=str(s.feed_days))
        self.e_feed_days = ttk.Entry(days, textvariable=self.var_feed_days, width=6, justify="center")
        self.e_feed_days.pack(side="left", padx=6)
        ttk.Label(days, text=tr("dni")).pack(side="left")
        # sekcja pod przełącznikiem: foldery Zwifta albo folder na pliki z feedu (widać jedną)
        src_box = ttk.Frame(frm)
        src_box.grid(row=2, column=0, columnspan=3, sticky="we")
        src_box.columnconfigure(0, weight=1)
        self.box_folder, self.box_feed = ttk.Frame(src_box), ttk.Frame(src_box)
        for box, title in ((self.box_folder, tr("Pobierz aktywności z folderów")),
                           (self.box_feed, tr("Folder na pliki .fit pobrane z feedu Zwifta"))):
            ttk.Separator(box, orient="horizontal").grid(row=0, column=0, columnspan=3, sticky="we",
                                                         pady=(gap, gap))
            ttk.Label(box, text=title, style="Section.TLabel").grid(row=1, column=0, columnspan=3, sticky="w",
                                                                   pady=(0, 4))
        self.box_folder.columnconfigure(1, weight=1)
        self.var_use_new = tk.BooleanVar(value=s.use_activities_dir)
        self.var_src = tk.StringVar(value=s.activities_dir)
        self.var_use_old = tk.BooleanVar(value=s.use_old_activities_dir)
        self.var_src_old = tk.StringVar(value=s.old_activities_dir)
        for r, label, use, var in ((2, tr("Nowy adres:"), self.var_use_new, self.var_src),
                                   (3, tr("Stary adres:"), self.var_use_old, self.var_src_old)):
            top = 0 if r == 2 else 6
            ttk.Checkbutton(self.box_folder, text=label, variable=use).grid(row=r, column=0, sticky="w", pady=(top, 0))
            ttk.Entry(self.box_folder, textvariable=var, width=50).grid(row=r, column=1, sticky="we", padx=(8, 0),
                                                                        pady=(top, 0))
            ttk.Button(self.box_folder, text=tr("Wybierz…"), command=lambda v=var: self._pick(v)).grid(
                row=r, column=2, padx=(8, 0), pady=(top, 0))
        self.box_feed.columnconfigure(0, weight=1)
        self.var_feed_dir = tk.StringVar(value=s.feed_dir)
        ttk.Entry(self.box_feed, textvariable=self.var_feed_dir, width=60).grid(row=2, column=0, sticky="we")
        ttk.Button(self.box_feed, text=tr("Wybierz…"), command=lambda: self._pick(self.var_feed_dir)).grid(
            row=2, column=1, padx=(8, 0))
        ttk.Label(self.box_feed, text=tr("Aplikacja pobiera z konta Zwift pliki .fit razem z nazwami. Przy dużej "
                                         "liczbie dni pierwsze pobieranie może potrwać kilka minut. Wymaga "
                                         "połączenia ze Zwift — „Połącz ze Zwift” w głównym oknie."),
                  style="Muted.TLabel", wraplength=int(560 * sc)).grid(row=3, column=0, columnspan=2, sticky="w",
                                                                      pady=(4, 0))
        self._on_source()
        # MyWhoosh (z konta) — obok treningów Zwift
        other = ttk.Frame(src_box)
        other.grid(row=1, column=0, sticky="we")
        other.columnconfigure(1, weight=1)
        ttk.Separator(other, orient="horizontal").grid(row=0, column=0, columnspan=3, sticky="we", pady=(gap, gap))
        head = ttk.Frame(other)
        head.grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 4))
        ttk.Label(head, text=tr("Treningi z MyWhoosh"), style="Section.TLabel").pack(side="left")
        ttk.Label(head, text=tr("z ostatnich")).pack(side="left", padx=(int(16 * sc), 0))
        self.var_other_days = tk.StringVar(value=str(s.other_feed_days))
        ttk.Entry(head, textvariable=self.var_other_days, width=6, justify="center").pack(side="left", padx=6)
        ttk.Label(head, text=tr("dni")).pack(side="left")
        self.var_mywhoosh_dir = tk.StringVar(value=s.mywhoosh_dir)
        ttk.Label(other, text="MyWhoosh:").grid(row=2, column=0, sticky="w")
        ttk.Entry(other, textvariable=self.var_mywhoosh_dir, width=50).grid(row=2, column=1, sticky="we", padx=(8, 0))
        ttk.Button(other, text=tr("Wybierz…"), command=lambda: self._pick(self.var_mywhoosh_dir)).grid(
            row=2, column=2, padx=(8, 0))
        ttk.Label(other, text=tr("Pliki .fit pobierają się same po zalogowaniu w głównym oknie."),
                  style="Muted.TLabel", wraplength=int(560 * sc)).grid(row=3, column=0, columnspan=3, sticky="w",
                                                                      pady=(4, 0))

        section(tr("Folder na przetworzone pliki i kopie zapasowe"), 3)
        self.var_out = tk.StringVar(value=s.output_dir)
        out = ttk.Frame(frm)
        out.grid(row=4, column=0, columnspan=3, sticky="we")
        out.columnconfigure(0, weight=1)
        ttk.Entry(out, textvariable=self.var_out, width=60).grid(row=0, column=0, sticky="we")
        ttk.Button(out, text=tr("Wybierz…"), command=lambda: self._pick(self.var_out)).grid(row=0, column=1, padx=(8, 0))
        ttk.Label(out, text=tr("Podfoldery:\n• {processed} — pliki .fit z podpisem Garmina\n• {activities} — aktywności "
                               "usunięte z Garmin Connect przy podmianie\n• {names} — dawne nazwy aktywności "
                               "zmienionych w Garmin Connect").format(
                      processed=cfg.PROCESSED_SUBDIR, activities=cfg.ACTIVITY_BACKUP_SUBDIR,
                      names=cfg.NAMES_BACKUP_SUBDIR),
                  style="Muted.TLabel", justify="left", wraplength=int(560 * sc)).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))

        section(tr("Podpis urządzenia w pliku FIT"), 5)
        sig = ttk.Frame(frm)
        sig.grid(row=6, column=0, columnspan=3, sticky="w")
        ttk.Label(sig, text=tr("Urządzenie Garmin"), style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        self.var_dev = tk.StringVar(value=devices.label_of(s.product))
        cmb = ttk.Combobox(sig, textvariable=self.var_dev, values=devices.labels(), state="readonly",
                           width=36, height=20)
        cmb.grid(row=1, column=0, sticky="w", padx=(0, 16))
        cmb.bind("<<ComboboxSelected>>", lambda e: self._on_device())
        ttk.Label(sig, text=tr("ID produktu"), style="Muted.TLabel").grid(row=0, column=1, sticky="w")
        self.var_prod = tk.StringVar(value=str(s.product))
        self.e_prod = ttk.Entry(sig, textvariable=self.var_prod, width=8)
        self.e_prod.grid(row=1, column=1, sticky="w", padx=(0, 16))
        ttk.Label(sig, text=tr("Numer seryjny"), style="Muted.TLabel").grid(row=0, column=2, sticky="w")
        self.var_serial = tk.StringVar(value=str(s.serial))
        ttk.Entry(sig, textvariable=self.var_serial, width=12).grid(row=1, column=2, sticky="w")
        ttk.Label(sig, text=tr("Producent w pliku zawsze: garmin (1). Numery modeli z oficjalnego Garmin FIT SDK."),
                  style="Muted.TLabel").grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self._on_device()

        section(tr("Sposób wysyłki do Garmin Connect"), 7)
        self.var_mode = tk.StringVar(value=s.garmin_mode)
        ttk.Radiobutton(frm, value="import", variable=self.var_mode,
                        text=tr("Import (zalecane)")).grid(
            row=8, column=0, columnspan=3, sticky="w")
        ttk.Radiobutton(frm, value="upload", variable=self.var_mode,
                        text=tr("Zwykły upload — jak przez stronę Garmin Connect")).grid(
            row=9, column=0, columnspan=3, sticky="w", pady=(4, 0))

        power = ttk.Frame(frm)
        power.grid(row=10, column=0, columnspan=3, sticky="we", pady=(gap, 0))
        ttk.Separator(power, orient="horizontal").pack(fill="x", pady=(0, gap))
        ttk.Label(power, text=tr("Moc progowa (FTP)"), style="Section.TLabel").pack(anchor="w", pady=(0, 4))
        self.var_ftp_auto = tk.BooleanVar(value=s.ftp_auto)
        known = [f"{name} {ftp} W" for name, ftp in (("Zwift", s.ftp_zwift), ("MyWhoosh", s.ftp_mywhoosh)) if ftp]
        ttk.Radiobutton(power, value=True, variable=self.var_ftp_auto, command=self._on_ftp,
                        text=tr("Z profilu Zwift / MyWhoosh ({values})").format(
                            values=", ".join(known) or tr("jeszcze nie pobrano"))).pack(anchor="w")
        ftp_row = ttk.Frame(power)
        ftp_row.pack(anchor="w", pady=(4, 0))
        ttk.Radiobutton(ftp_row, value=False, variable=self.var_ftp_auto, command=self._on_ftp,
                        text=tr("Własne:")).pack(side="left")
        self.var_ftp = tk.StringVar(value=str(s.ftp or ""))
        self.e_ftp = ttk.Entry(ftp_row, textvariable=self.var_ftp, width=6, justify="center")
        self.e_ftp.pack(side="left", padx=6)
        ttk.Label(ftp_row, text=tr("W (puste — bez TSS)")).pack(side="left")
        self._on_ftp()
        ttk.Label(power, text=tr("Z FTP aplikacja liczy TSS, IF i moc znormalizowaną i dopisuje je do wysyłanych jazd, "
                                 "także tych z danymi z zegarka."),
                  style="Muted.TLabel", wraplength=int(560 * sc)).pack(anchor="w", pady=(4, 0))

        section(tr("Praca w tle"), 11)
        self.var_auto = tk.BooleanVar(value=s.auto_send)
        ttk.Checkbutton(frm, text=tr("Automatycznie wysyłaj nowe treningi (także po zamknięciu okna)"),
                        variable=self.var_auto).grid(row=12, column=0, columnspan=3, sticky="w")
        row = ttk.Frame(frm)
        row.grid(row=13, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Label(row, text=tr("Sprawdzaj folder co")).pack(side="left")
        self.var_interval = tk.StringVar(value=str(s.auto_interval_min))
        ttk.Combobox(row, textvariable=self.var_interval, values=["1", "2", "5", "10", "15", "30"],
                     state="readonly", width=4).pack(side="left", padx=6)
        ttk.Label(row, text=tr("min")).pack(side="left")
        ttk.Label(frm, text=tr("Wysyłane są tylko treningi zapisane po włączeniu tej opcji. Gdy jesteś zalogowany "
                               "do Zwifta, aplikacja czeka do 15 min na nazwę z feedu."), style="Muted.TLabel",
                  wraplength=int(560 * sc)).grid(row=14, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.var_auto_names = tk.BooleanVar(value=s.auto_strava_names)
        ttk.Checkbutton(frm, text=tr("Automatycznie nadawaj nazwy ze Stravy nowym aktywnościom w Garmin Connect"),
                        variable=self.var_auto_names).grid(row=15, column=0, columnspan=3, sticky="w",
                                                           pady=(int(12 * sc), 0))
        row2 = ttk.Frame(frm)
        row2.grid(row=16, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Label(row2, text=tr("Sprawdzaj co")).pack(side="left")
        self.var_names_interval = tk.StringVar(value=str(s.auto_names_interval_min))
        ttk.Combobox(row2, textvariable=self.var_names_interval, values=["15", "30", "60", "120"],
                     state="readonly", width=4).pack(side="left", padx=6)
        ttk.Label(row2, text=tr("min aktywności z ostatnich")).pack(side="left")
        self.var_names_days = tk.StringVar(value=str(s.auto_names_days))
        ttk.Combobox(row2, textvariable=self.var_names_days, values=["1", "2", "3", "5", "7"],
                     state="readonly", width=3).pack(side="left", padx=6)
        ttk.Label(row2, text=tr("dni")).pack(side="left")
        ttk.Label(frm, text=tr("Działa niezależnie od automatycznego wysyłania. Wymaga połączenia ze Stravą i "
                               "Garmin Connect."), style="Muted.TLabel",
                  wraplength=int(560 * sc)).grid(row=17, column=0, columnspan=3, sticky="w", pady=(4, 0))

        section(tr("Nazwy ze Stravy w Garmin Connect"), 18)
        self.var_names_zwift = tk.BooleanVar(value=s.names_include_zwift)
        ttk.Checkbutton(frm, text=tr("Zmieniaj też nazwy treningów Zwift na nazwy ze Stravy"),
                        variable=self.var_names_zwift).grid(row=19, column=0, columnspan=3, sticky="w")
        ttk.Label(frm, text=tr("Wyłączone: treningi Zwift zostają z nazwą, z którą je wysłano (z feedu Zwifta), a "
                               "nazwy ze Stravy dostają tylko pozostałe aktywności. Treningi Zwift, których nie ma "
                               "na Stravie, dostają nazwę z listy Trainers2Connect."), style="Muted.TLabel",
                  wraplength=int(560 * sc)).grid(row=20, column=0, columnspan=3, sticky="w", pady=(4, 0))

        self.var_autostart = tk.BooleanVar(value=background.autostart_enabled())
        arow = ttk.Frame(frm)
        arow.grid(row=21, column=0, columnspan=3, sticky="we", pady=(gap, 0))
        ttk.Separator(arow, orient="horizontal").pack(fill="x", pady=(0, gap))
        ttk.Checkbutton(arow, text=tr("Uruchamiaj razem z Windows (od razu w zasobniku)"),
                        variable=self.var_autostart).pack(anchor="w")
        # która kopia startuje z Windows / czy Windows jej nie wyłączył (pusto — wszystko w porządku)
        self._astat = ttk.Frame(arow)
        self.lbl_autostart = ttk.Label(self._astat, style="Error.TLabel", wraplength=int(430 * sc),
                                       justify="left")
        self.lbl_autostart.pack(side="left", anchor="w")
        self.btn_autostart = ttk.Button(self._astat, text=tr("Przełącz na tę kopię"), command=self._autostart_here)
        self._autostart_status()

        ttk.Label(btns, text=tr("Motyw:"), style="Section.TLabel").pack(side="left")
        themes = theme.theme_labels()
        self.var_theme = tk.StringVar(value=themes.get(s.theme, themes["system"]))
        cmb_theme = ttk.Combobox(btns, textvariable=self.var_theme, values=list(themes.values()),
                                 state="readonly", width=17)
        cmb_theme.pack(side="left", padx=(8, 0))
        ttk.Label(btns, text=tr("Język:"), style="Section.TLabel").pack(side="left", padx=(int(16 * sc), 0))
        langs = i18n.language_labels()
        self.var_lang = tk.StringVar(value=langs.get(s.language, langs["system"]))
        cmb_lang = ttk.Combobox(btns, textvariable=self.var_lang, values=list(langs.values()),
                                state="readonly", width=14)
        cmb_lang.pack(side="left", padx=(8, 0))
        # motyw i język wymagają ponownego uruchomienia — przycisk mówi o tym, gdy się zmieniły
        self._initial_look = (self.var_theme.get(), self.var_lang.get())
        self.restart = False
        ttk.Button(btns, text=tr("Anuluj"), command=self.destroy).pack(side="right")
        self.btn_save = ttk.Button(btns, text=tr("Zapisz"), style="Accent.TButton", command=self._save)
        self.btn_save.pack(side="right", padx=8)
        for c in (cmb_theme, cmb_lang):
            c.bind("<<ComboboxSelected>>", lambda e: self._on_look_change(), add="+")
        self.bind("<Escape>", lambda e: self.destroy())
        self._fit(canvas, vsb, frm, btns)
        self.show()

    def _fit(self, canvas: tk.Canvas, vsb: ttk.Scrollbar, frm: ttk.Frame, btns: ttk.Frame) -> None:
        """Wysokość okna dopasowana do ekranu; gdy treść się nie mieści, przewija się (kółko myszy, pasek)."""
        self._fit_parts = (canvas, vsb, frm, btns)
        self.update_idletasks()
        w, h = frm.winfo_reqwidth(), frm.winfo_reqheight()
        top, bottom = work_area(self.master)[1::2]
        avail = bottom - top - btns.winfo_reqheight() - int((TITLE_BAR + 8) * self.sc)
        canvas.configure(width=w, height=min(h, avail), scrollregion=(0, 0, w, h))
        if h <= avail or vsb.winfo_ismapped():
            return
        vsb.pack(side="left", fill="y")

        def wheel(e: tk.Event) -> None:
            try:
                if e.widget.winfo_class() in ("TCombobox", "Text"):
                    return
            except (AttributeError, tk.TclError):
                return
            canvas.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")

        self.bind("<MouseWheel>", wheel)

    def _autostart_status(self) -> None:
        """Która kopia startuje z Windows (instalowana / przenośna / źródłowa) i czy Windows jej
        nie wyłączył."""
        here = background.autostart_is_this_copy()
        text, show_btn = "", False
        if here is False:
            target = background.command_target(background.autostart_command() or "")
            text = (tr("Startuje inna kopia: {target}").format(target=target) if target and target.exists()
                    else tr("Autostart wskazuje nieistniejący plik: {target}").format(target=target))
            show_btn = True
        elif here and background.autostart_blocked_by_windows():
            text = tr("Wyłączone w Windows: Ustawienia → Aplikacje → Uruchamianie")
        self.lbl_autostart.configure(text=text)
        if text:
            self._astat.pack(anchor="w", padx=(int(28 * self.sc), 0), pady=(4, 0))
        else:
            self._astat.pack_forget()
        if show_btn:
            self.btn_autostart.pack(side="left", anchor="n", padx=(int(10 * self.sc), 0))
        else:
            self.btn_autostart.pack_forget()

    def _needs_restart(self) -> bool:
        return (self.var_theme.get(), self.var_lang.get()) != self._initial_look

    def _on_look_change(self) -> None:
        self.btn_save.configure(text=tr("Zapisz i uruchom ponownie") if self._needs_restart() else tr("Zapisz"))

    def _autostart_here(self) -> None:
        try:
            background.set_autostart(True)
        except OSError as e:
            messagebox.showerror(tr("Ustawienia"), tr("Nie udało się zmienić autostartu: {e}").format(e=e), parent=self)
            return
        self.var_autostart.set(True)
        self._autostart_status()

    def _on_device(self) -> None:
        pid = devices.pid_of(self.var_dev.get())
        if pid is None:                      # "Inne" — wpisz własne ID
            self.e_prod.config(state="normal")
            self.e_prod.focus_set()
        else:
            self.var_prod.set(str(pid))
            self.e_prod.config(state="disabled")

    def _on_ftp(self) -> None:
        self.e_ftp.configure(state="disabled" if self.var_ftp_auto.get() else "normal")

    def _on_source(self) -> None:
        """Pod przełącznikiem widać foldery Zwifta albo folder na pliki z feedu."""
        feed = self.var_source.get() == "feed"
        self.e_feed_days.configure(state="normal" if feed else "disabled")
        show, hide = (self.box_feed, self.box_folder) if feed else (self.box_folder, self.box_feed)
        hide.grid_remove()
        show.grid(row=0, column=0, sticky="we")
        if hasattr(self, "_fit_parts"):           # treść zmieniła wysokość — przelicz okno i przewijanie
            self._fit(*self._fit_parts)

    def _pick(self, var: tk.StringVar) -> None:
        start = var.get() if Path(var.get()).is_dir() else str(Path.home())
        d = filedialog.askdirectory(parent=self, initialdir=start)
        if d:
            var.set(str(Path(d)))

    def _save(self) -> None:
        try:
            prod = int(self.var_prod.get())
            serial = int(self.var_serial.get())
            if not (1 <= prod <= 0xFFFE and 1 <= serial <= 0xFFFFFFFE):
                raise ValueError
        except ValueError:
            messagebox.showerror(tr("Ustawienia"), tr("ID produktu: 1–65534, numer seryjny: 1–4294967294."), parent=self)
            return
        ftp_text, ftp_auto = self.var_ftp.get().strip(), self.var_ftp_auto.get()
        ftp = valid_ftp(ftp_text) if ftp_text not in ("", "0") else 0
        if ftp is None and ftp_auto:              # pole jest wtedy nieczynne — zostaje poprzednia wartość
            ftp = self.s.ftp
        if ftp is None:
            messagebox.showerror(tr("Ustawienia"), tr("FTP: od {min} do {max} W albo puste pole.").format(
                min=FTP_MIN, max=FTP_MAX), parent=self)
            return
        def path_of(var: tk.StringVar) -> str:
            return var.get().strip().strip('"')

        src, src_old = path_of(self.var_src), path_of(self.var_src_old)
        use_new, use_old = self.var_use_new.get(), self.var_use_old.get()
        feed = self.var_source.get() == "feed"
        target = replace(self.s, output_dir=path_of(self.var_out) or self.s.output_dir)
        try:
            target.make_output_dirs()
        except OSError as e:
            messagebox.showerror(tr("Ustawienia"), tr("Nie można utworzyć folderu na przetworzone pliki i kopie:\n"
                                                     "{folder}\n({e})").format(folder=target.output_dir, e=e), parent=self)
            return
        if feed:
            text = self.var_feed_days.get().strip()
            if not (text.isascii() and text.isdigit() and 1 <= int(text) <= FEED_MAX_DAYS):
                messagebox.showerror(tr("Ustawienia"), tr("Liczba dni feedu: od 1 do {max}.").format(max=FEED_MAX_DAYS),
                                     parent=self)
                return
            feed_dir = path_of(self.var_feed_dir) or cfg.default_feed_dir()
            try:
                Path(feed_dir).mkdir(parents=True, exist_ok=True)
            except OSError as e:
                messagebox.showerror(tr("Ustawienia"), tr("Nie można utworzyć folderu na pliki z feedu:\n{src}\n"
                                                         "({e})").format(src=feed_dir, e=e), parent=self)
                return
        else:
            if not (use_new or use_old or self.s.mywhoosh_on):
                messagebox.showerror(tr("Ustawienia"), tr("Zaznacz co najmniej jeden folder z treningami."), parent=self)
                return
            for used, p in ((use_new, src), (use_old, src_old)):
                if used and not (p and Path(p).is_dir()):
                    messagebox.showerror(tr("Ustawienia"), tr("Folder z treningami nie istnieje:\n{src}").format(src=p),
                                         parent=self)
                    return
        other_days = self.var_other_days.get().strip()
        if not (other_days.isascii() and other_days.isdigit() and 1 <= int(other_days) <= FEED_MAX_DAYS):
            messagebox.showerror(tr("Ustawienia"), tr("Liczba dni dla MyWhoosh: od 1 do {max}.").format(
                max=FEED_MAX_DAYS), parent=self)
            return
        mywhoosh_dir = path_of(self.var_mywhoosh_dir) or self.s.mywhoosh_dir
        # każde źródło ma własny folder: wspólny pomieszałby spisy pobranych plików
        if cfg.same_path(Path(mywhoosh_dir), Path(feed_dir if feed else self.s.feed_dir)):
            messagebox.showerror(tr("Ustawienia"), tr("Wybierz osobne foldery na pliki ze Zwifta i MyWhoosh."),
                                 parent=self)
            return
        if feed:
            self.s.feed_dir, self.s.feed_days = feed_dir, int(text)
        self.s.mywhoosh_dir = mywhoosh_dir
        self.s.other_feed_days = int(other_days)
        self.s.activities_dir = src or cfg.default_activities_dir()
        self.s.old_activities_dir = src_old or cfg.default_old_activities_dir()
        if use_new or use_old or not feed:        # w trybie feedu puste zaznaczenie nie kasuje poprzedniego
            self.s.use_activities_dir, self.s.use_old_activities_dir = use_new, use_old
        self.s.fit_source = "feed" if feed else "folder"
        self.s.output_dir = target.output_dir
        self.s.product, self.s.serial = prod, serial
        self.s.ftp_auto, self.s.ftp = ftp_auto, ftp
        self.s.garmin_mode = self.var_mode.get()
        if self.var_auto.get() and not self.s.auto_send:
            self.s.auto_since = time.time()       # tylko treningi zapisane od teraz
        self.s.auto_send = self.var_auto.get()
        self.s.auto_interval_min = int(self.var_interval.get())
        self.s.auto_strava_names = self.var_auto_names.get()
        self.s.auto_names_interval_min = int(self.var_names_interval.get())
        self.s.auto_names_days = int(self.var_names_days.get())
        self.s.theme = next((k for k, v in theme.theme_labels().items() if v == self.var_theme.get()), "system")
        self.s.language = next((k for k, v in i18n.language_labels().items() if v == self.var_lang.get()),
                               "system")
        self.s.names_include_zwift = self.var_names_zwift.get()
        if self.var_autostart.get() != background.autostart_enabled():
            try:
                background.set_autostart(self.var_autostart.get())
            except OSError as e:
                messagebox.showerror(tr("Ustawienia"), tr("Nie udało się zmienić autostartu: {e}").format(e=e), parent=self)
        self.s.save()
        self.saved = True
        self.restart = self._needs_restart()
        self.destroy()
