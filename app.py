"""Trainers2Connect: bierze plik FIT z dysku, zmienia podpis urządzenia i wysyła do Garmina."""

from __future__ import annotations

import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
import traceback
import webbrowser
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter import font as tkfont

import devices
import i18n
import migrate
import settings as cfg
import theme
from fit_merge import merge_fit
from fit_signature import FitError, read_summary
from garmin_upload import (
    ACTIVITY_URL,
    DuplicateActivity,
    GarminBadCredentials,
    GarminError,
    GarminNeedsLogin,
    GarminRateLimited,
    GarminRejected,
    GarminUploader,
    activity_id_from,
)
import background
import strava_merge
from merge_send import MergedRejected, send_merged, strava_shift
from power_stats import sign_ride, valid_ftp
from library import (FEED_WAIT_S, Entry, History, Names, SummaryCache, auto_candidates, cleanup_candidates,
                     match_feed, scan_folder, scan_folders)
from recycle import send_to_recycle_bin
from renames import GarminAct, Rename, RenameLog, full_rides, our_rides_from_history, rename_plan, ride_key
from strava_api import StravaBadClient, StravaClient, StravaError, StravaIndex, StravaNeedsLogin
from switcher import (ADD_WATCH, CONFLICT, DELETE_ONLY, DONE, READY, UNDONE, UPLOAD_ONLY, Group, Journal, RunConfig, build_groups,
                      dedupe, merged_serial, replace_group, ride_span, titles_for)
from zwift_api import ZwiftBadCredentials, ZwiftClient, ZwiftError, ZwiftNeedsLogin
from zwift_feed import sync_feed
from date_picker import DateEntry
from dialogs import CredentialsDialog, FeedbackDialog, HelpWindow, MergeDialog, SettingsDialog, StravaAppDialog
from names_window import NamesWindow
from switch_window import SwitchWindow
from undo import ALREADY, CHANGED, MISSING, RESTORED, revert_name, saved_recordings, undo_switch
from undo_window import UndoNamesWindow, UndoSwitchWindow
from ui_common import PAD, RENAME_PAUSE_S, STATE_TEXT, ColumnSorter, DayLines, parse_day, text_key
import mywhoosh_login
from mywhoosh_api import MyWhooshClient
from feed_common import FeedBadCredentials, FeedError, FeedNeedsLogin
from i18n import tr

__version__ = "1.2"
COFFEE_URL = "https://buycoffee.to/jacur"
# w .exe pliki leżą w sys._MEIPASS, w wersji źródłowej obok app.py
_BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
ICON_PATH = _BASE / "packaging" / "app.ico"
SOURCES = {"zwift": "Zwift", "mywhoosh": "MyWhoosh"}     # filtr listy; pola ustawień: show_<klucz>
MAKERS = {260: "zwift", 331: "mywhoosh"}   # producent wpisany w pliku .fit
COLUMNS = ("name", "dist", "time", "ascent", "power", "hr", "date", "status")
MAX_ERRORS_IN_ROW = 3
GARMIN_PAUSE_S = 20 * 60     # po limicie zapytań albo błędzie Garmina automat nie próbuje wysyłać przez tyle sekund
AUTO_TRIES = 6               # tyle razy automat próbuje wysłać trening (razem ok. 2 godzin), potem zostawia go Tobie
POLL_MS = 100                # kolejka wątków tła → okno: przy widocznym oknie albo trwającej pracy
POLL_IDLE_MS = 1000          # … w zasobniku bez pracy (rzadziej budzimy procesor)
PROGRESS_STEP_MS = 40        # klatka paska „trwa praca” (theme.ActivityBar — tani w rysowaniu)
STARTUP_DELAY_S = 90         # start z Windows: wczytanie listy i logowania po tylu sekundach
FEED_RECENT_DAYS = 30        # feed Zwifta na bieżąco: tylko pliki z ostatnich dni (pełny po zalogowaniu)
OTHER_FEED_PAUSE_S = 15 * 60  # MyWhoosh w tle: nie częściej niż co tyle sekund
FTP_PAUSE_S = 3600           # FTP z profilu przed wysyłką: nie częściej niż co tyle sekund
RANGE_DAYS = 30              # okres po otwarciu: lista oraz okna „Nazwy ze Stravy…” i „Podmiana aktywności…”


def fmt_duration(sec: float | None) -> str:
    if not sec:
        return ""
    h, rest = divmod(int(sec), 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}"


class Every:
    """Zadanie na zegarze Tk (after) z jednym identyfikatorem: zaplanuj na nowo, anuluj."""

    def __init__(self, root: tk.Misc, fn) -> None:
        self.root, self.fn, self.id = root, fn, None

    def at(self, delay_ms: int) -> None:
        self.cancel()
        self.id = self.root.after(delay_ms, self._fire)

    def cancel(self) -> None:
        if self.id:
            self.root.after_cancel(self.id)
            self.id = None

    @property
    def pending(self) -> bool:
        return self.id is not None

    def _fire(self) -> None:
        self.id = None
        self.fn()


class App(tk.Tk):
    VERSION = __version__

    def __init__(self, autoload: bool = True, start_hidden: bool = False,
                 instance: background.SingleInstance | None = None) -> None:
        super().__init__()
        self.withdraw()               # okno pokazuje się gotowe i od razu zmaksymalizowane (niżej)
        self.title("Trainers2Connect")
        self.settings = cfg.Settings.load()
        i18n.set_language(self.settings.language)
        self.ui = theme.apply(self, self.settings.theme)
        sc = self.ui["scale"]
        self.check_col_w = int(46 * sc)     # szerokość kolumny z kwadracikami
        self.geometry(f"{int(1120 * sc)}x{int(720 * sc)}")
        self.minsize(int(900 * sc), int(520 * sc))
        if ICON_PATH.exists():
            try:
                self.iconbitmap(default=str(ICON_PATH))   # też dla okien dialogowych
            except tk.TclError:
                pass
        theme.dark_title_bar(self)

        self.uploader = GarminUploader(cfg.GARMIN_TOKENS)
        self.history = History(cfg.HISTORY_PATH)
        self.names = Names(cfg.NAMES_PATH, cfg.ZWIFT_NAMES_PATH)
        self.zwift = ZwiftClient(cfg.ZWIFT_TOKENS)
        self.zwift_checking = False
        self.feeds = {"mywhoosh": MyWhooshClient(cfg.MYWHOOSH_TOKENS)}
        self._feed_checked: dict[str, float] = {}    # kiedy ostatnio pytano MyWhoosh
        self._ftp_checked: dict[str, float] = {}     # kiedy ostatnio pobrano FTP z profilu
        self.strava = StravaClient(cfg.STRAVA_TOKENS)
        self.strava_cancel = threading.Event()   # przerwanie czekania na zgodę w przeglądarce
        self._strava_waiting = False
        self.rename_log = RenameLog(cfg.RENAMES_PATH, self.settings.names_backup_path)
        self.renames: list[Rename] = []          # plan zmian nazw z ostatniego sprawdzenia
        self.renames_info = ""
        self._names_range: tuple[date, date] | None = None    # okres ostatniego sprawdzenia nazw
        self._switch_range: tuple[date, date] | None = None   # okres ostatniej analizy podmian
        self.running = False                     # trwa zmiana nazw (można zatrzymać)
        self.stop_event = threading.Event()
        self._names_win: NamesWindow | None = None
        self.journal: Journal | None = None      # dziennik podmian (wczytywany przy pierwszym użyciu)
        self.sw_groups: list[Group] = []          # wynik ostatniej analizy podmian
        self._switch_win: SwitchWindow | None = None
        self._undo_win: UndoNamesWindow | UndoSwitchWindow | None = None
        self.cache = SummaryCache(cfg.CACHE_PATH)
        self.entries: dict[str, Entry] = {}
        self.checked: set[str] = set()
        self.added: set[str] = set()      # pliki dodane ręcznie (zawsze widoczne)
        self.n_hidden = 0
        self.list_range = self.saved_range()     # okres listy (od, do)
        self._range_today = date.today()         # dzień, w którym ustawiono okres (_roll_range)
        self.q: queue.Queue = queue.Queue()
        self.busy = False
        self._ui_busy = False         # okno pokazuje pracę (pasek, wyłączone przyciski)
        self._progress_on = False
        self._busy_owner = None       # okno narzędzia, z którego uruchomiono zadanie (tam jest pasek)
        self._main_bar_packed = False
        self.garmin_checking = False
        self._editor: ttk.Entry | None = None
        # obrazek tak szeroki jak kolumna kwadracików — kwadracik wypada na jej środku
        # (w wierszach motyw kładzie obrazek przy lewej krawędzi, w nagłówku przy prawej)
        self.img_off, self.img_on, self.img_part = theme.checkbox_images(self, width=self.check_col_w)

        self._build()
        self.update_idletasks()     # okno nie węższe niż pasek narzędzi — nic nie wychodzi poza krawędź
        self.minsize(max(int(900 * sc), self._head.winfo_reqwidth(),
                         self._foot.winfo_reqwidth()), int(520 * sc))
        self._update_garmin_ui()
        self._update_strava_ui()
        self._update_zwift_ui()
        self.instance = instance
        self.tray: background.Tray | None = None
        self._auto_timer = Every(self, self._auto_tick)          # automatyczna wysyłka
        self._names_timer = Every(self, self._names_auto_tick)   # automatyczne nazwy ze Stravy
        self._strava_timer = Every(self, self._strava_tick)      # nazwa i opisy dla scalonego treningu na Stravie
        self._strava_todo = strava_merge.PendingStore(cfg.STRAVA_MERGED)
        self._auto_names_warned = False        # „brak połączenia” logujemy raz, nie co 30 min
        self._feed_failed: set[str] = set()    # już zalogowane błędy pobierania plików z feedu
        self._auto_waiting: set[str] = set()   # już zalogowane „czekam na nazwę z feedu”
        self._garmin_pause_until = 0.0         # po limicie zapytań albo błędzie Garmina automat czeka do tej chwili
        self._auto_tries: dict[str, int] = {}  # nieudane próby automatu (klucz listy → ile)
        self._auto_login_warned = False        # powiadomiono już, że automat czeka na zalogowanie do Garmina
        self._queued: tuple | None = None      # zadanie kliknięte w czasie cichego sprawdzania (fn, args, owner)
        self._hidden_hint_shown = False
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind("<Map>", self._on_map_change, add="+")
        self.bind("<Unmap>", self._on_map_change, add="+")
        self._poll_id = self.after(POLL_MS, self._poll)
        if self.background_on or start_hidden:
            self._ensure_tray()
        if start_hidden and not (self.tray and self.tray.available):
            start_hidden = False      # bez ikony w zasobniku nie chowamy okna
        if not start_hidden:
            self._maximize()
        # start z Windows (od razu w zasobniku): wczytanie listy i logowania dopiero po chwili —
        # chyba że ktoś wcześniej otworzy okno (show_window uruchamia start od razu)
        self._started_hidden = start_hidden
        self._startup_done = not autoload
        self._startup_id = self.after(STARTUP_DELAY_S * 1000 if start_hidden else 150,
                                      self._startup) if autoload else None
        background.repair_autostart()          # przeniesiony folder (np. wersja portable)
        self._auto_schedule(first=True)
        self._names_auto_schedule(first=True)
        self._strava_schedule()

    # ------------------------------------------------------------------ UI
    def _logo_image(self, size: int) -> tk.PhotoImage | None:
        """Ikona aplikacji do nagłówka okna; bez pliku ikony nagłówek ma sam tekst."""
        try:
            from PIL import Image, ImageTk
            with Image.open(ICON_PATH) as img:       # największy rozmiar z pliku .ico
                return ImageTk.PhotoImage(img.convert("RGBA").resize((size, size), Image.LANCZOS), master=self)
        except (ImportError, OSError):
            return None

    def _build(self) -> None:
        sc = self.ui["scale"]
        px = int(18 * sc)

        # --- góra okna: jedna siatka, żeby kafelki, przyciski i pola miały wspólne krawędzie i równe odstępy
        #   tytuł             | połączenia (2×2) | narzędzia | ustawienia i pomoc
        #   przyciski, filtry | urządzenie       | przełączniki pracy w tle
        # gap — między przyciskami, sec — między grupami; wolne miejsce zostaje za pierwszą kolumną
        gap, sec, vsec = int(8 * sc), int(20 * sc), int(14 * sc)
        head = ttk.Frame(self, padding=(px, vsec, px, vsec))
        head.pack(fill="x")
        self._head = head
        head.columnconfigure(1, weight=1, minsize=sec)
        head.columnconfigure((3, 5), minsize=sec)
        head.rowconfigure(1, minsize=vsec)

        def two_rows(row: int, column: int, span: int = 1, sticky: str = "nsew") -> ttk.Frame:
            """Grupa w dwóch równych rzędach (0 i 2) — rzędy sąsiednich grup leżą na tych samych liniach."""
            f = ttk.Frame(head)
            f.grid(row=row, column=column, columnspan=span, sticky=sticky)
            f.rowconfigure((0, 2), weight=1, uniform="row")
            f.rowconfigure(1, minsize=gap)
            return f

        # ikona i tytuł
        brand = ttk.Frame(head)
        brand.grid(row=0, column=0, sticky="w")
        left = ttk.Frame(brand)
        left.pack(side="right")
        title = ttk.Frame(left)
        title.pack(anchor="w")
        ttk.Label(title, text="Trainers2Connect", style="Title.TLabel").pack(side="left")
        coffee = ttk.Label(title, text=tr("Przydało się? Postaw mi kawę! ☕"), style="Link.TLabel", cursor="hand2")
        coffee.pack(side="left", padx=(int(20 * sc), 0), pady=(int(6 * sc), 0))   # niżej — na linii tekstu nazwy
        coffee.bind("<Button-1>", lambda e: webbrowser.open(COFFEE_URL))
        coffee.bind("<Enter>", lambda e: coffee.configure(style="LinkHover.TLabel"))
        coffee.bind("<Leave>", lambda e: coffee.configure(style="Link.TLabel"))
        ttk.Label(left, text=tr("Automatycznie przenieś treningi ze Zwifta i MyWhoosh do Garmin Connect\n"
                                "z możliwością wyboru urządzenia Garmin."), style="Subtitle.TLabel").pack(anchor="w")
        left.update_idletasks()
        self._logo = self._logo_image(left.winfo_reqheight())     # wysoka jak tytuł z podtytułem
        if self._logo:
            ttk.Label(brand, image=self._logo).pack(side="left", padx=(0, int(14 * sc)))

        # kafelki połączeń
        tiles = two_rows(0, 2)
        tiles.columnconfigure((0, 2), weight=1, uniform="tile")
        tiles.columnconfigure(1, minsize=gap)

        def tile(row: int, column: int, command) -> ttk.Button:
            b = ttk.Button(tiles, width=21, style="Tile.TButton", command=command)
            b.grid(row=row, column=column, sticky="nsew")
            return b

        self.btn_garmin = tile(0, 0, self.on_garmin_button)
        self.btn_strava = tile(0, 2, self.on_strava_button)
        self.btn_zwift = tile(2, 0, self.on_zwift_button)
        self.btn_feeds: dict[str, ttk.Button] = {"mywhoosh": tile(2, 2, lambda: self.on_feed_button("mywhoosh"))}

        # narzędzia dla historii w Garmin Connect
        tools = two_rows(0, 4)
        tools.columnconfigure(0, weight=1)
        ttk.Button(tools, text=tr("Podmiana aktywności w Garmin Connect"), style="Tile.TButton",
                   command=self.on_switch).grid(row=0, column=0, sticky="nsew")
        ttk.Button(tools, text=tr("Nazwy ze Stravy w Garmin Connect"), style="Tile.TButton",
                   command=self.on_names).grid(row=2, column=0, sticky="nsew")

        # trzy przyciski wyznaczają wysokość rzędu; dwa rzędy kafelków dzielą ją po równo
        menu = ttk.Frame(head)
        menu.grid(row=0, column=6, sticky="nsew")
        for i, (text, command) in enumerate(((tr("Ustawienia"), self.on_settings), (tr("Pomoc"), self.on_help),
                                             (tr("Zgłoś coś"), self.on_feedback))):
            ttk.Button(menu, text=text, command=command).pack(fill="x", pady=(gap if i else 0, 0))

        # przyciski listy: w kolumnie ta sama szerokość (folder z treningami wybiera się w Ustawieniach)
        grid = two_rows(2, 0, sticky="nsw")
        grid.columnconfigure(1, minsize=gap)
        grid.columnconfigure(3, minsize=sec)
        self.btn_new = ttk.Button(grid, text=tr("Zaznacz niewysłane"), command=self.on_select_new)
        self.btn_new.grid(row=0, column=0, sticky="ew")
        ttk.Button(grid, text=tr("Odznacz wszystko"), command=self.on_uncheck_all).grid(row=2, column=0, sticky="ew")
        self.btn_file = ttk.Button(grid, text=tr("Dodaj plik…"), command=self.on_add_file)
        self.btn_file.grid(row=0, column=2, sticky="ew")
        self.btn_refresh = ttk.Button(grid, text=tr("Odśwież"), command=self.on_refresh)
        self.btn_refresh.grid(row=2, column=2, sticky="ew")
        # które źródła pokazywać na liście
        show = ttk.Frame(grid)
        show.grid(row=0, column=4, sticky="w")
        ttk.Label(show, text=tr("Pokaż treningi:"), style="Section.TLabel").pack(side="left")
        self.var_source = {}
        for key, label in SOURCES.items():
            self.var_source[key] = tk.BooleanVar(value=getattr(self.settings, f"show_{key}"))
            ttk.Checkbutton(show, text=label, variable=self.var_source[key], command=self.on_toggle_source).pack(
                side="left", padx=(gap, 0))
        # okres listy — jak w oknach narzędzi; stosuje go „Odśwież” albo Enter w polu daty
        period = ttk.Frame(grid)
        period.grid(row=2, column=4, sticky="w")
        ttk.Label(period, text=tr("Okres od"), style="Section.TLabel").pack(side="left")
        self.var_from = tk.StringVar(value=self.list_range[0].isoformat())
        self.var_to = tk.StringVar(value=self.list_range[1].isoformat())
        DateEntry(period, self.var_from, on_return=self.on_refresh).pack(side="left", padx=(gap, 0))
        ttk.Label(period, text=tr("do"), style="Section.TLabel").pack(side="left", padx=(gap, 0))
        DateEntry(period, self.var_to, on_return=self.on_refresh).pack(side="left", padx=(gap, 0))

        # urządzenie Garmin, którego podpis dostaje plik (to samo co w Ustawieniach) — pod kafelkami połączeń
        dev = two_rows(2, 2)
        dev.columnconfigure(0, weight=1)
        ttk.Label(dev, text=tr("Urządzenie:"), style="Section.TLabel").grid(row=0, column=0, sticky="w")
        self.var_device = tk.StringVar()
        # co najmniej na najdłuższą nazwę (szerokość ttk liczona w znakach „0”)
        f = tkfont.Font(self, family=theme.FONT, size=10)
        longest = max(f.measure(lbl) for lbl in devices.labels())
        self.cmb_device = ttk.Combobox(dev, textvariable=self.var_device, values=devices.labels(),
                                       state="readonly", width=-(-longest // f.measure("0")) + 1, height=20)
        self.cmb_device.grid(row=2, column=0, sticky="ew")
        self.cmb_device.bind("<<ComboboxSelected>>", self._on_device_selected)
        self._update_device_label()

        # dwa niezależne przełączniki pracy w tle — pod narzędziami
        autos = two_rows(2, 4, span=3, sticky="nsw")
        self.var_auto = tk.BooleanVar(value=self.settings.auto_send)
        txt = tr("Automatycznie przetwarzaj nowe treningi do GC")
        theme.BigSwitch(autos, self.var_auto, command=self.on_toggle_auto,
                        text_on=txt, text_off=txt).grid(row=0, column=0, sticky="w")
        self.var_auto_names = tk.BooleanVar(value=self.settings.auto_strava_names)
        txt = tr("Automatycznie zmieniaj nazwy nowych treningów w GC")
        theme.BigSwitch(autos, self.var_auto_names, text_on=txt, text_off=txt,
                        command=lambda: self.set_auto_names(self.var_auto_names.get())).grid(
            row=2, column=0, sticky="w")
        self.bind("<F1>", lambda e: self.on_help())

        # --- lista
        mid = ttk.Frame(self, padding=(px, 0, px, 0))
        mid.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(mid, columns=COLUMNS, show="tree headings", selectmode="extended")
        self.tree.heading("#0", image=self.img_off, anchor="center", command=self.on_toggle_all)
        self.tree.column("#0", width=self.check_col_w, minwidth=self.check_col_w, stretch=False, anchor="center")
        for c, title, w, anchor, stretch in [
            ("name", tr("Nazwa"), 360, "w", False), ("dist", tr("Dystans"), 90, "e", False),
            ("time", tr("Czas"), 80, "center", False), ("ascent", tr("Przewyższenie"), 140, "center", False),
            ("power", tr("Średnia moc"), 120, "center", False), ("hr", tr("Średnie tętno"), 130, "center", False),
            ("date", tr("Data"), 150, "center", False), ("status", tr("Status"), 175, "w", True),
        ]:
            if c in ("name", "status"):           # nagłówki kolumn tekstowych przy lewej krawędzi
                self.tree.heading(c, text=PAD + title, anchor="w")
            else:                                 # pozostałe nagłówki wyśrodkowane
                self.tree.heading(c, text=title, anchor="center")
            self.tree.column(c, width=int(w * sc), anchor=anchor, stretch=stretch)
        self.tree.column("status", minwidth=int(175 * sc))
        self.sorter = ColumnSorter(self.tree, self._sort_key)
        self.tree.tag_configure("done", foreground=theme.GREEN)
        self.tree.tag_configure("muted", foreground=theme.MUTED)
        self.tree.tag_configure("error", foreground=theme.RED)
        self.tree.tag_configure("alt", background=theme.ROW_ALT)   # co drugi wiersz odrobinę jaśniejszy
        self.font_row = tkfont.Font(self, family=theme.FONT, size=10)
        self.font_head = tkfont.Font(self, family=theme.FONT, size=10, weight="bold")
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        sbx = ttk.Scrollbar(mid, orient="horizontal", command=self.tree.xview)
        def xset(first, last, sbx=sbx):     # poziomy pasek tylko, gdy kolumny się nie mieszczą
            if float(first) <= 0.0 and float(last) >= 0.999:
                sbx.grid_remove()
            else:
                sbx.grid()
            sbx.set(first, last)

        self.day_lines = DayLines(self.tree, lambda k: self.entries[k].start.date(), lambda: self.sorter.col in (None, "date"),
                                  theme.DAY_LINE, sc)
        self.sorter.on_apply = self.day_lines.refresh

        def yset(first, last):
            sb.set(first, last)
            self.day_lines.refresh()

        self.tree.configure(yscrollcommand=yset, xscrollcommand=xset)
        self._name_need = int(360 * sc)
        self.tree.bind("<Configure>", self._apply_name_width, add="+")
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        sbx.grid(row=1, column=0, sticky="ew")
        mid.rowconfigure(0, weight=1)
        mid.columnconfigure(0, weight=1)
        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<Double-1>", self._on_tree_double)
        self.tree.bind("<space>", self._on_space)

        # --- stopka z akcjami
        foot = ttk.Frame(self, padding=(px, int(20 * sc), px, int(10 * sc)))
        foot.pack(fill="x")
        # po lewej (pod kwadracikami) akcje, po prawej liczniki i podpis urządzenia
        self.btn_run = ttk.Button(foot, text=tr("Przetwórz zaznaczone"), style="Accent.TButton",
                                  command=self.on_process)
        self.btn_run.pack(side="left")
        self.btn_merge = ttk.Button(foot, text=tr("Scal i przetwórz"), command=self.on_merge)
        self.btn_merge.pack(side="left", padx=(int(8 * sc), 0))
        self.var_send = tk.BooleanVar(value=self.settings.send_to_garmin)
        theme.BigSwitch(foot, self.var_send, command=self._save_send_flag,
                        text_on=tr("Wyślij do Garmin Connect"),
                        text_off=tr("Wyślij do Garmin Connect")).pack(side="left", padx=(int(20 * sc), 0))
        ttk.Button(foot, text=tr("Przetworzone pliki"), command=self.on_open_output).pack(
            side="left", padx=(int(20 * sc), 0))
        self.btn_log = ttk.Button(foot, width=7, command=self.on_toggle_log)
        self.btn_log.pack(side="right")
        self.btn_clean = ttk.Button(foot, text=tr("Wyczyść krótkie (888)"), command=self.on_clean_short)
        self.btn_clean.pack(side="right", padx=(0, int(8 * sc)))
        self.var_short = tk.BooleanVar(value=self.settings.show_short)
        self.chk_short = ttk.Checkbutton(foot, text=self._short_text(888), style="Switch.TCheckbutton",
                                         variable=self.var_short, command=self.on_toggle_short)
        self.chk_short.pack(side="right", padx=(0, int(12 * sc)))
        # na starcie najdłuższy możliwy tekst — z niego liczona jest minimalna szerokość okna
        self.lbl_count = ttk.Label(foot, text=self._count_text(888, 888, 888), style="Muted.TLabel")
        self.lbl_count.pack(side="right", padx=(0, int(16 * sc)))
        self.progress = theme.ActivityBar(foot, int(120 * sc), self.ui["bg"])
        self._foot = foot

        # --- dziennik (rozwijany przyciskiem „Log” w stopce)
        self._logf = ttk.Frame(self, padding=(px, int(6 * sc), px, int(14 * sc)))
        self.txt = tk.Text(self._logf, height=6, wrap="word", state="disabled")
        theme.style_text(self.txt)
        self.txt.pack(fill="x")
        self._show_log(self.settings.show_log)

    def _show_log(self, show: bool) -> None:
        sc = self.ui["scale"]
        px = int(18 * sc)
        if show:
            self._foot.configure(padding=(px, int(20 * sc), px, int(10 * sc)))
            self._logf.pack(fill="x")
            self.after_idle(lambda: self.txt.see("end"))
        else:
            self._foot.configure(padding=(px, int(20 * sc), px, int(22 * sc)))
            self._logf.pack_forget()
        self.btn_log.configure(text=tr("Log  ▴") if show else tr("Log  ▾"))

    def on_toggle_log(self) -> None:
        self.settings.show_log = not self.settings.show_log
        self.settings.save()
        self._show_log(self.settings.show_log)

    # ------------------------------------------------------- Garmin: przycisk
    def _set_tile(self, btn: ttk.Button, connected: bool, text_on: str, text_off: str, checking: bool = False,
                  main: bool = False) -> None:
        """Kafelek połączenia: „Połącz z …” → „✓ … połączony”. main — wyróżniony, dopóki nie ma połączenia."""
        if checking:
            btn.config(text=tr("Sprawdzam…"), style="Tile.TButton", state="disabled")
            return
        style = "Connected.Tile.TButton" if connected else "Tile.Accent.TButton" if main else "Tile.TButton"
        btn.config(text="✓  " + text_on if connected else text_off, style=style,
                   state="disabled" if self.blocked else "normal")

    def _update_garmin_ui(self) -> None:
        self._set_tile(self.btn_garmin, self.uploader.logged_in or self.uploader.has_saved_tokens(),
                       tr("Garmin połączony"), tr("Połącz z Garmin"), checking=self.garmin_checking, main=True)

    def on_garmin_button(self) -> None:
        if self.uploader.logged_in or self.uploader.has_saved_tokens():
            who = tr(" jako {garmin_email}").format(garmin_email=self.settings.garmin_email) if self.settings.garmin_email else ""
            if messagebox.askyesno("Garmin Connect", tr("Jesteś połączony z Garmin Connect{who}.\n\nWylogować? "
                                                        "Zapisany token zostanie usunięty.").format(who=who), parent=self):
                self.uploader.logout()
                self.log(tr("Garmin: wylogowano."))
                self._update_garmin_ui()
            return
        self.run_bg(self._ensure_garmin, True)

    # -------------------------------------------------------- Zwift: przycisk
    def _update_zwift_ui(self) -> None:
        self._set_tile(self.btn_zwift, self.zwift.logged_in or self.zwift.has_saved_tokens(),
                       tr("Zwift połączony"), tr("Połącz ze Zwift"), checking=self.zwift_checking)
        self._set_tile(self.btn_feeds["mywhoosh"], self.feeds["mywhoosh"].has_saved_tokens(),
                       tr("MyWhoosh połączony"), tr("Połącz z MyWhoosh"))

    def on_zwift_button(self) -> None:
        if self.zwift.logged_in or self.zwift.has_saved_tokens():
            who = tr(" jako {zwift_email}").format(zwift_email=self.settings.zwift_email) if self.settings.zwift_email else ""
            if messagebox.askyesno("Zwift", tr("Jesteś połączony ze Zwift{who}.\n\nWylogować? Zapisany token zostanie "
                                               "usunięty (pobrane nazwy zostaną).").format(who=who), parent=self):
                self.zwift.logout()
                self.settings.zwift_full_sync_at = 0.0   # po ponownym zalogowaniu znów cały feed
                self._forget_ftp("zwift")
                self.log(tr("Zwift: wylogowano."))
                self._update_zwift_ui()
            return
        self.run_bg(self._login_zwift)

    def _login_zwift(self) -> None:
        email, error = "", ""
        while True:
            creds = self.call_main(lambda: CredentialsDialog(
                self, email or self.settings.zwift_email, error, service="Zwift").result)
            if not creds:
                self.log(tr("Zwift: logowanie anulowane."))
                return
            email, password = creds
            self.log(tr("Zwift: loguję…"))
            try:
                self.zwift.login_with_password(email, password)
                break
            except ZwiftBadCredentials as e:
                self.log(tr("Zwift: {e}").format(e=e))
                error = str(e)
            except ZwiftError as e:
                self.log(tr("Zwift: {e}").format(e=e))
                self.call_main(lambda: messagebox.showerror("Zwift", str(e), parent=self))
                return
        if self.settings.zwift_email != email:
            self.settings.zwift_email = email
            self.settings.save()
        self.q.put(("zwift",))
        if self.settings.from_feed:              # pliki .fit z feedu — pobierz je i wczytaj listę
            self.log(tr("Zwift: zalogowano."))
            self._refresh_worker()
            return
        self.log(tr("Zwift: zalogowano. Pobieram nazwy aktywności z całego feedu…"))
        self._sync_zwift_full(list(self.entries.values()))
        self._update_ftp(force=True)

    # ------------------------------------------------- MyWhoosh: przycisk
    def on_feed_button(self, key: str) -> None:
        client = self.feeds[key]
        if not client.has_saved_tokens():
            self.run_bg(self._login_feed, key)
            return
        email = getattr(self.settings, f"{key}_email")
        who = tr(" jako {zwift_email}").format(zwift_email=email) if email else ""
        if messagebox.askyesno(client.service, tr(
                "Jesteś połączony z {service}{who}.\n\nWylogować? Zapisany token zostanie usunięty, a treningi "
                "{service} znikną z listy. Pobrane pliki zostaną w folderze.").format(
                    service=client.service, who=who), parent=self):
            client.logout()
            setattr(self.settings, f"{key}_on", False)
            self._forget_ftp(key)
            self.log(tr("{service}: wylogowano.").format(service=client.service))
            self._update_zwift_ui()
            self.run_bg(self._refresh_worker)

    def _login_feed(self, key: str) -> None:
        client, error = self.feeds[key], ""
        email = getattr(self.settings, f"{key}_email")
        if key == "mywhoosh":
            self.log(tr("MyWhoosh: zaloguj się na stronie, która otworzy się w osobnym oknie…"))
            code = mywhoosh_login.open_login()
            if code == mywhoosh_login.OK:
                client.login_with_tokens()
                self._feed_logged_in(key, client.tok.get("email") or email)
                return
            if code == mywhoosh_login.CANCELLED:
                self.log(tr("{service}: logowanie anulowane.").format(service=client.service))
                return
            error = tr("Okno ze stroną MyWhoosh nie działa na tym komputerze (brak składnika Microsoft Edge WebView2). "
                       "Zaloguj się tutaj — MyWhoosh musi być wtedy zamknięty na innych urządzeniach.")
            self.log(f"{client.service}: {error}")
        while True:
            creds = self.call_main(lambda: CredentialsDialog(self, email, error, service=client.service).result)
            if not creds:
                self.log(tr("{service}: logowanie anulowane.").format(service=client.service))
                return
            email, password = creds
            self.log(tr("{service}: loguję…").format(service=client.service))
            try:
                client.login_with_password(email, password)
                break
            except FeedBadCredentials as e:
                error = str(e)
                self.log(f"{client.service}: {e}")
            except FeedError as e:
                msg = str(e)
                self.log(f"{client.service}: {msg}")
                self.call_main(lambda: messagebox.showerror(client.service, msg, parent=self))
                return
        self._feed_logged_in(key, email)

    def _feed_logged_in(self, key: str, email: str) -> None:
        client = self.feeds[key]
        setattr(self.settings, f"{key}_email", email)
        if not getattr(self.settings, f"{key}_on"):      # ponowne logowanie po wygaśnięciu tokenu nie przesuwa daty
            setattr(self.settings, f"{key}_on", True)
            setattr(self.settings, f"{key}_since", time.time())
        self.settings.save()
        self.q.put(("zwift",))
        self.log(tr("{service}: zalogowano.").format(service=client.service))
        self._refresh_worker()

    def _is_other(self, e: Entry) -> bool:
        """Trening z MyWhoosh — nie szukamy mu nazwy w feedzie Zwifta."""
        return e.path.name.lower().startswith(tuple(c.file_prefix for c in self.feeds.values()))

    def _auto_allowed(self, e: Entry) -> bool:
        """Automat nie wysyła jazd z MyWhoosh sprzed zalogowania (mogą już być w Garminie)."""
        key = next((k for k, c in self.feeds.items() if e.path.name.lower().startswith(c.file_prefix)), None)
        return key is None or e.mtime >= getattr(self.settings, f"{key}_since")

    def _download_others(self, quiet: bool = False) -> None:
        """Nowe treningi z konta MyWhoosh (wątek w tle)."""
        for key, client in self.feeds.items():
            if not getattr(self.settings, f"{key}_on"):
                continue
            if quiet and time.time() - self._feed_checked.get(key, 0) < OTHER_FEED_PAUSE_S:
                continue
            self._feed_checked[key] = time.time()
            self._sync_feed(client, client.service, client.service, Path(getattr(self.settings, f"{key}_dir")),
                            self.settings.other_feed_days, quiet)

    def _update_ftp(self, force: bool = False) -> None:
        """FTP z profilu Zwift i MyWhoosh — do TSS (wątek w tle). Przed wysyłką najwyżej raz na godzinę; gdy się nie uda,
        zostaje ostatnio pobrane."""
        s, changed = self.settings, False
        if not s.ftp_auto:
            return
        for key, client in {"zwift": self.zwift, **self.feeds}.items():
            if not (client.logged_in or client.has_saved_tokens()):
                continue
            if not force and time.time() - self._ftp_checked.get(key, 0) < FTP_PAUSE_S:
                continue
            try:
                if not client.logged_in:
                    client.login_with_tokens()
                ftp = valid_ftp(client.ftp())
            except FeedError as e:
                self.log(tr("{service}: nie udało się pobrać FTP ({e}).").format(service=SOURCES[key], e=e))
                continue
            self._ftp_checked[key] = time.time()
            if ftp and ftp != getattr(s, f"ftp_{key}"):
                setattr(s, f"ftp_{key}", ftp)
                changed = True
                self.log(tr("{service}: FTP z profilu: {ftp} W.").format(service=SOURCES[key], ftp=ftp))
        if changed:
            s.save()

    def _forget_ftp(self, key: str) -> None:
        """Po wylogowaniu nie ma skąd wziąć nowego FTP, a stare z czasem przestałoby być prawdziwe."""
        setattr(self.settings, f"ftp_{key}", 0)
        self._ftp_checked.pop(key, None)
        self.settings.save()

    def _download_feed(self, quiet: bool = False) -> None:
        """Tryb „pliki .fit z feedu”: pobiera nowe pliki z konta Zwift do folderu (wątek w tle).
        quiet — sprawdzanie w tle: bez wpisu, gdy nie ma nic nowego, i tylko ostatnie dni (cały okres
        z Ustawień przegląda start i „Odśwież”)."""
        self._sync_feed(self.zwift, "Zwift", tr("Feed Zwifta"), Path(self.settings.feed_dir), self.settings.feed_days, quiet)

    def _sync_feed(self, client, service: str, feed: str, folder: Path, days: int, quiet: bool) -> None:
        """Pobiera nowe pliki .fit z konta do folderu; `feed` — początek wpisów w logu."""
        if quiet:
            days = min(days, FEED_RECENT_DAYS)
        if not (client.logged_in or client.has_saved_tokens()):
            if not quiet:
                self.log(tr("{feed}: zaloguj się do {service} (kafelek u góry okna), żeby pobrać pliki .fit.").format(
                    feed=feed, service=service))
            return
        if not quiet:
            self.log(tr("{feed}: sprawdzam aktywności z ostatnich {days} dni…").format(feed=feed, days=days))
        try:
            folder.mkdir(parents=True, exist_ok=True)
            if not client.logged_in:
                client.login_with_tokens()
            res = sync_feed(client, folder, days,
                            progress=lambda n: self.log(tr("  pobrano {n} plików…").format(n=n)) if n % 10 == 0 else None)
        except FeedNeedsLogin as e:
            client.logout()
            self.log(f"{service}: {e}")
            if quiet and client is not self.zwift:     # token MyWhoosh wygasa — w zasobniku nikt nie patrzy na log
                self.q.put(("notify", f"{service}: {e}"))
            return
        except FeedError as e:
            self.log(tr("{feed}: nie udało się pobrać plików ({e}).").format(feed=feed, e=e))
            return
        except OSError as e:
            self.log(tr("{feed}: nie można zapisać pliku w {folder} ({e}).").format(feed=feed, folder=folder, e=e))
            return
        finally:
            self.q.put(("zwift",))
        if self.names.update_feed(res.names):
            self.q.put(("names",))
        for msg in res.failed:                # ten sam błąd (np. aktywność bez pliku) logujemy raz
            if msg not in self._feed_failed:
                self._feed_failed.add(msg)
                self.log(f"{feed}: {msg}")
        if res.downloaded or not quiet:
            self.log(tr("{feed}: aktywności {n}, pobrano nowych plików: {n2}.").format(
                feed=feed, n=res.activities, n2=len(res.downloaded)))

    def _sync_zwift_full(self, entries: list[Entry]) -> None:
        """Cały feed (wszystkie pliki z listy) — po zalogowaniu albo gdy jeszcze nigdy go nie było."""
        if self._sync_zwift(entries, recent_days=None):
            self.q.put(("feed_full_done",))

    def _sync_zwift(self, entries: list[Entry], max_pages: int = 40,
                    recent_days: int | None = FEED_RECENT_DAYS) -> bool:
        """Pobiera aktywności z konta Zwift i przypisuje ich nazwy do plików (wątek w tle).
        recent_days — tylko pliki z ostatnich dni (zwykle 1 strona feedu); None — wszystkie podane.
        Zwraca True, gdy feed pobrano."""
        entries = [e for e in entries if not self._is_other(e)]
        if recent_days is not None:
            lo = time.time() - recent_days * 86400
            entries = [e for e in entries if e.start.timestamp() >= lo]
        try:
            starts = [e.start.timestamp() for e in entries if not e.is_short and not e.error]
            if not starts:
                return True
            if not self.zwift.logged_in:
                self.zwift.login_with_tokens()
            acts = self.zwift.activities(min(starts) - 86400, max_pages=max_pages)
            mapping = match_feed(entries, acts)
            changed = self.names.update_feed(mapping)
            self.log(tr("Zwift: pobrano {n} aktywności z feedu, dopasowano {n2} plików").format(n=len(acts), n2=len(mapping))
                     + (tr(" (nowe nazwy: {changed}).").format(changed=changed) if changed else "."))
            self.q.put(("names",))
            return True
        except ZwiftNeedsLogin as e:
            self.zwift.logout()
            self.log(tr("Zwift: {e}").format(e=e))
        except ZwiftError as e:
            self.log(tr("Zwift: nie udało się pobrać nazw ({e}).").format(e=e))
        finally:
            self.q.put(("zwift",))
        return False

    # ------------------------------------------------------- Strava: przycisk
    def _update_strava_ui(self) -> None:
        connected = self.strava.logged_in or self.strava.has_saved_tokens()
        self._set_tile(self.btn_strava, connected, tr("Strava połączona"), tr("Połącz ze Stravą"))
        if self._strava_waiting:
            self.btn_strava.config(text=tr("Przerwij łączenie"), state="normal")

    def on_strava_button(self) -> None:
        if self._strava_waiting:                              # czekamy na zgodę w przeglądarce
            self.strava_cancel.set()
            return
        if self.strava.logged_in or self.strava.has_saved_tokens():
            who = tr(" jako {athlete}").format(athlete=self.strava.athlete) if self.strava.athlete else ""
            if messagebox.askyesno("Strava", tr("Jesteś połączony ze Stravą{who}.\n\nRozłączyć? Zapisany token "
                                                "zostanie usunięty, a zgoda dla aplikacji cofnięta na Stravie.").format(who=who), parent=self):
                self.strava.logout()
                self.log(tr("Strava: rozłączono."))
                self._update_strava_ui()
            return
        d = StravaAppDialog(self, self.settings.strava_client_id, self.settings.strava_client_secret)
        if not d.result:
            return
        cid, secret = d.result
        if (cid, secret) != (self.settings.strava_client_id, self.settings.strava_client_secret):
            self.settings.strava_client_id, self.settings.strava_client_secret = cid, secret
            self.settings.save()
        self.run_bg(self._login_strava, cid, secret)

    def _login_strava(self, cid: str, secret: str, write: bool = False) -> None:
        self.strava_cancel.clear()
        self._strava_waiting = True
        self.q.put(("strava",))
        self.log(tr("Strava: otwieram stronę zgody w przeglądarce — kliknij tam „Autoryzuj” (czekam do 3 min; "
                    "przycisk „Przerwij” kończy czekanie)."))
        try:
            self.strava.login_in_browser(cid, secret, cancel=self.strava_cancel, write=write)
        except StravaBadClient as e:
            self.log(tr("Strava: {e}").format(e=e))
            self.call_main(lambda: messagebox.showerror("Strava", str(e), parent=self))
            return
        except StravaError as e:
            self.log(tr("Strava: {e}").format(e=e))
            return
        finally:
            self._strava_waiting = False
            self.q.put(("strava",))
        who = tr(" jako {athlete}").format(athlete=self.strava.athlete) if self.strava.athlete else ""
        self.log(tr("Strava: połączono{who}. Okno „Nazwy ze Stravy w Garmin Connect” pobierze nazwy aktywności.").format(who=who))
        if not self.strava.sees_private:
            text = tr("Strava połączona, ale bez zgody na prywatne aktywności („tylko ja”) — aplikacja nie zobaczy ich "
                      "nazw. Aby to zmienić, rozłącz Stravę i połącz ponownie, zostawiając zaznaczone wszystkie zgody.")
            self.log(text)
            self.call_main(lambda: messagebox.showwarning("Strava", text, parent=self))

    def _ensure_strava(self) -> bool:
        """Zalogowanie zapisanym tokenem (wątek w tle). False — brak połączenia (bez okien)."""
        if self.strava.logged_in:
            return True
        if not self.strava.has_saved_tokens():
            return False
        try:
            self.strava.login_with_tokens()
            return True
        except StravaNeedsLogin as e:
            self.strava.logout()
            self.log(tr("Strava: {e}").format(e=e))
        except StravaError as e:
            self.log(tr("Strava: {e}").format(e=e))
        finally:
            self.q.put(("strava",))
        return False

    def _ensure_strava_write(self) -> bool:
        """Zgoda na zmianę aktywności na Stravie; gdy jej nie ma, prosi o nią w przeglądarce (wątek w tle)."""
        if not self._ensure_strava():
            return False
        if not self.strava.can_write:
            self._login_strava(self.strava.tok.get("client_id") or self.settings.strava_client_id,
                               self.strava.tok.get("client_secret") or self.settings.strava_client_secret, write=True)
        return self.strava.can_write

    # ---------------------------------------- nazwa i opisy scalonego treningu na Stravie
    def _strava_schedule(self, delay_ms: int | None = None) -> None:
        """Scalony trening zwykle pojawia się na Stravie w ciągu kilku minut: przez kwadrans pytamy co minutę, potem co kwadrans."""
        items = self._strava_todo.items
        if not items:
            self._strava_timer.cancel()
            return
        if delay_ms is None:
            fresh = time.time() - max(p.added for p in items) < 15 * 60
            delay_ms = 60_000 if fresh else 15 * 60_000
        self._strava_timer.at(delay_ms)

    def _strava_tick(self) -> None:
        if self.busy:                       # coś trwa — spróbuj za chwilę
            self._strava_schedule(15_000)
            return
        self.run_bg(self._strava_worker, quiet=True)
        self._strava_schedule()

    def _strava_worker(self) -> None:
        for p in list(self._strava_todo.items):
            if time.time() - p.added > strava_merge.GIVE_UP_S:
                self._strava_todo.remove(p)
                self._strava_failed(p, tr("scalony trening nie pojawił się tam w ciągu doby"))
                continue
            if not self._ensure_strava():
                return
            if not self.strava.can_write:
                self._strava_todo.remove(p)
                self._strava_failed(p, tr("brak zgody na zmianę aktywności"))
                continue
            try:
                result, aid = strava_merge.apply(self.strava, p)
            except StravaNeedsLogin as e:
                self._strava_todo.remove(p)
                self._strava_failed(p, str(e))
                continue
            except StravaError:                 # brak sieci albo limit zapytań — następna próba za chwilę
                return
            if result == strava_merge.WAIT:
                continue
            self._strava_todo.remove(p)
            link = strava_merge.ACTIVITY_URL.format(aid)
            if result == strava_merge.HAS_TEXT:
                self.log(tr("Strava: „{name}” ma już opis, więc nic tam nie zmieniono — {link}").format(name=p.name, link=link))
                continue
            text = tr("Strava: „{name}” ma już nazwę i opisy pojedynczych jazd. Pojedyncze jazdy możesz tam usunąć.").format(name=p.name)
            self.log(f"{text} {link}")
            self.q.put(("notify", text))

    def _strava_failed(self, p: strava_merge.Pending, why: str) -> None:
        text = tr("Strava: nie udało się wpisać nazwy i opisów dla „{name}” ({why}).").format(name=p.name, why=why)
        self.log(text + (tr(" Opisy do wklejenia:\n{text}").format(text=p.text) if p.text else ""))
        self.q.put(("notify", text + tr(" Szczegóły w logu.")))

    def _queue_strava_texts(self, entries: list[Entry], span: tuple[float, float], name: str) -> str:
        """Odczytuje opisy pojedynczych jazd i zapamiętuje je dla scalonego treningu. Zwraca opis problemu albo pusty tekst."""
        try:
            if not self._ensure_strava():
                raise StravaError(tr("brak połączenia ze Stravą"))
            p = strava_merge.prepare(self.strava, [ride_span(e) for e in entries], span, name)
        except StravaError as e:
            return tr("Nie odczytano opisów pojedynczych jazd ze Stravy ({e}). Nie usuwaj ich tam jeszcze — scal te same jazdy "
                      "jeszcze raz, a aplikacja tylko uzupełni opis.").format(e=e)
        self._strava_todo.add(p)
        self.log(tr("Strava: odczytano opisy z {n} pojedynczych jazd. Wpiszę je razem z nazwą, gdy scalony trening tam dotrze.").format(
            n=len(p.singles)))
        self.q.put(("strava_todo",))
        return ""

    # ---------------------------------------------------------- stan pracy
    def _set_busy(self, busy: bool, ui: bool = True) -> None:
        """busy — trwa zadanie w wątku tła (jedno naraz). ui=False — ciche zadanie w tle
        (auto-sprawdzanie): bez paska i blokady przycisków, dopóki nie ma realnej pracy."""
        self.busy = busy
        if not ui:
            return
        self._ui_busy = busy
        state = "disabled" if busy else "normal"
        for b in (self.btn_refresh, self.btn_new, self.btn_file, self.btn_run):
            b.config(state=state)
        self._update_clean_button()
        self._update_merge_button()
        if not busy:
            self.running = False
        self._sync_progress()
        if not busy:
            self._busy_owner = None
        self._update_garmin_ui()
        self._update_zwift_ui()
        self._update_strava_ui()
        if self._names_win is not None and self._names_win.winfo_exists():
            self._names_win.update_state()
        if self._switch_win is not None and self._switch_win.winfo_exists():
            self._switch_win.update_state()
        if self._undo_win is not None and self._undo_win.winfo_exists():
            self._undo_win.update_state()

    @property
    def blocked(self) -> bool:
        """Trwa praca widoczna w oknie: przyciski są wyłączone. Ciche sprawdzanie w tle ich nie blokuje (run_bg)."""
        return self._ui_busy

    def _window_hidden(self) -> bool:
        try:
            return self.state() in ("withdrawn", "iconic")
        except tk.TclError:
            return True

    def _sync_progress(self) -> None:
        """Animacja paska tylko przy widocznym oknie i rzadko — w motywie sv-ttk każda klatka
        jest kosztowna (start(12) zajmowało 30–47% rdzenia, start(PROGRESS_STEP_MS) kilka %)."""
        owner = self._busy_owner
        try:
            if owner is not None and not owner.winfo_exists():
                owner = self._busy_owner = None
        except tk.TclError:
            owner = self._busy_owner = None
        if owner is not None:                # zadanie z okna narzędzia — pasek tam
            owner.show_progress(self._ui_busy and not self._window_hidden())
        show_main = self._ui_busy and owner is None
        if show_main != self._main_bar_packed:
            self._main_bar_packed = show_main
            if show_main:
                self.progress.pack(side="right", padx=int(16 * self.ui["scale"]))
            else:
                self.progress.pack_forget()
        on = show_main and not self._window_hidden()
        if on != self._progress_on:
            self._progress_on = on
            if on:
                self.progress.start(PROGRESS_STEP_MS)
            else:
                self.progress.stop()

    def _update_device_label(self) -> None:
        pid = self.settings.product
        lbl = devices.label_of(pid)
        self.var_device.set(lbl if lbl != devices.custom() else tr("Inne — ID produktu {pid}").format(pid=pid))

    def _on_device_selected(self, _event=None) -> None:
        self.cmb_device.selection_clear()
        pid = devices.pid_of(self.var_device.get())
        if pid is None:                       # „Inne — własne ID produktu” → wpisanie ID w Ustawieniach
            self._update_device_label()
            self.on_settings()
            return
        if pid != self.settings.product:
            self.settings.product = pid
            self.settings.save()
            self.log(tr("Podpis urządzenia: Garmin {name_of} (ID {pid}).").format(name_of=devices.name_of(pid), pid=pid))

    def _save_send_flag(self) -> None:
        self.settings.send_to_garmin = self.var_send.get()
        self.settings.save()

    # ------------------------------------------------- komunikacja wątków
    def _poll(self) -> None:
        if self.instance and self.instance.show_requested():
            self.q.put(("show",))         # ktoś uruchomił aplikację drugi raz
        try:
            while True:
                kind, *args = self.q.get_nowait()
                try:
                    if self._handle(kind, args):
                        return            # okno zniszczone — koniec pętli
                except Exception as e:  # noqa: BLE001 — błąd jednego komunikatu nie może zatrzymać kolejki
                    if kind == "log":
                        traceback.print_exc()
                    else:
                        self.log(tr("Błąd: {e}").format(e=e))
                        self.log(traceback.format_exc(limit=3))
        except queue.Empty:
            pass
        # schowane w zasobniku i bezczynne — rzadziej budzimy procesor
        idle_hidden = not self.busy and self._window_hidden()
        self._poll_id = self.after(POLL_IDLE_MS if idle_hidden else POLL_MS, self._poll)

    def _handle(self, kind: str, args: list) -> bool:
        """Jeden komunikat z kolejki wątków tła. True — okno zostało zamknięte."""
        if kind == "log":
            self._append_log(args[0])
        elif kind == "status":
            key, text, tag = args
            if self.tree.exists(key):
                self.tree.set(key, "status", PAD + text)
                self.tree.item(key, tags=self._row_tags(self.tree.index(key), tag))
        elif kind == "uncheck":
            self._set_checked(args[0], False)
            self._update_counts()
        elif kind == "entries":
            found = {e.key: e for e in args[0]}
            # pliki dodane ręcznie nie leżą w folderach z listy — zostają, dopóki są na dysku
            added = {k: e for k, e in self.entries.items()
                     if k in self.added and k not in found and e.path.exists()}
            self.entries = {**added, **found}
            self.checked &= set(self.entries)
            self._fill_tree()
        elif kind == "garmin":
            self.garmin_checking = False
            self._update_garmin_ui()
        elif kind == "zwift":
            self.zwift_checking = False
            self._update_zwift_ui()
        elif kind == "strava":
            self._update_strava_ui()
        elif kind == "strava_todo":
            self._strava_schedule(5_000)
        elif kind == "renames":
            self.renames, self.renames_info = args
            if self._names_win is not None and self._names_win.winfo_exists():
                self._names_win.fill()
        elif kind == "renamed":
            if self._names_win is not None and self._names_win.winfo_exists():
                self._names_win.mark(*args)
        elif kind in ("groups", "sw_status", "replaced"):
            if kind == "groups":
                self.sw_groups = args[0]
            win = self._switch_win
            if win is not None and win.winfo_exists():
                {"groups": win.set_groups, "sw_status": win.set_status,
                 "replaced": win.mark_replaced}[kind](*args)
        elif kind == "undo":
            if self._undo_win is not None and self._undo_win.winfo_exists():
                self._undo_win.set_status(*args)
        elif kind == "refill":
            self._fill_tree()
        elif kind == "names":
            for key in self.tree.get_children():
                if key in self.entries:
                    self.tree.set(key, "name", PAD + self.names.get(self.entries[key]))
            self._fit_name_column()
        elif kind == "call":
            fn, done, box = args
            try:
                box.append(fn())
            except Exception as e:  # noqa: BLE001
                box.append(e)
            done.set()
        elif kind == "done":
            if self._queued is None:
                self._set_busy(False)
            else:
                (fn, fn_args, owner), self._queued = self._queued, None
                self.busy = False
                self.run_bg(fn, *fn_args, owner=owner)
        elif kind == "feed_full_done":   # odtąd na bieżąco tylko ostatnie dni
            self.settings.zwift_full_sync_at = time.time()
            self.settings.save()
        elif kind == "busy_ui":          # ciche zadanie w tle znalazło realną pracę
            if self.busy and not self._ui_busy:
                self._set_busy(True)
        elif kind == "show":
            self.show_window()
        elif kind == "check":
            self.check_now()
        elif kind == "quit":
            return bool(self.quit_app())
        elif kind == "notify":
            if self.tray:
                self.tray.notify(args[0])
        return False

    def destroy(self) -> None:
        for attr in ("_poll_id", "_startup_id"):
            if getattr(self, attr, None):
                self.after_cancel(getattr(self, attr))
                setattr(self, attr, None)
        for attr in ("_auto_timer", "_names_timer", "_strava_timer"):
            if getattr(self, attr, None):
                getattr(self, attr).cancel()
        if getattr(self, "tray", None):
            self.tray.stop()
            self.tray = None
        super().destroy()

    # ------------------------------------------------------- praca w tle
    def _ensure_tray(self) -> None:
        if self.tray is None:
            self.tray = background.Tray(ICON_PATH, "Trainers2Connect",
                                        on_show=lambda: self.q.put(("show",)),
                                        on_check=lambda: self.q.put(("check",)),
                                        on_quit=lambda: self.q.put(("quit",)))

    def _maximize(self) -> None:
        self.state("zoomed")
        theme.dark_title_bar(self)

    def show_window(self) -> None:
        self._maximize()              # z zasobnika zawsze w pełnym rozmiarze
        self.lift()
        self.focus_force()
        self._sync_progress()
        if not self._startup_done and self._startup_id:   # start z Windows, okno otwarte wcześniej
            self.after_cancel(self._startup_id)
            self._startup_id = self.after(50, self._startup)

    def _on_map_change(self, event) -> None:
        if event.widget is self:              # minimalizacja / przywrócenie okna głównego
            self._sync_progress()

    @property
    def background_on(self) -> bool:
        """Czy coś ma działać w tle (ikona w zasobniku jest wtedy od startu, inaczej od pierwszego zamknięcia okna)."""
        return self.settings.auto_send or self.settings.auto_strava_names

    def on_close(self) -> None:
        """X zawsze chowa aplikację do zasobnika; kończy ją „Zakończ” w menu ikony. Bez ikony nie byłoby jak wrócić do
        okna, więc wtedy zamknięcie kończy aplikację."""
        self._ensure_tray()
        if self.tray.available:
            self.withdraw()
            self._sync_progress()
            if not self._hidden_hint_shown:
                self._hidden_hint_shown = True
                what = tr(" i ").join(x for x in (
                    tr("wysyła nowe treningi") if self.settings.auto_send else "",
                    tr("nadaje nazwy ze Stravy") if self.settings.auto_strava_names else "") if x)
                self.tray.notify(tr("Aplikacja działa w tle i {what}. Ikona jest w zasobniku obok zegara (prawy "
                                    "klik → Zakończ).").format(what=what) if what else
                                 tr("Aplikacja jest w zasobniku obok zegara. Żeby ją zamknąć, kliknij ikonę prawym "
                                    "przyciskiem i wybierz „Zakończ”."))
            return
        self.quit_app()

    def _restart(self) -> bool:
        """Zamyka aplikację i uruchamia ją ponownie (nowy motyw / język). False — nie zamknięto
        (np. trwa wysyłka i użytkownik się rozmyślił) albo nie udało się uruchomić nowej kopii."""
        if self.busy:
            self.show_window()
            if not messagebox.askyesno(tr("Uruchomić ponownie?"),
                                       tr("Trwa przetwarzanie lub wysyłka. Uruchomić ponownie mimo to?"), parent=self):
                return False
        if not background.spawn_restart():
            return False
        self.quit_app(ask=False)                # już zapytano wyżej
        return True

    def quit_app(self, ask: bool = True) -> bool:
        if ask and self.busy:
            self.show_window()
            if not messagebox.askyesno(tr("Zakończyć?"), tr("Trwa przetwarzanie lub wysyłka. Zakończyć mimo to?"),
                                       parent=self):
                return False
        self.stop_event.set()
        self.strava_cancel.set()
        self.rename_log.flush()
        self.destroy()
        return True

    def on_toggle_auto(self) -> None:
        on = self.var_auto.get()
        self.settings.auto_send = on
        if on:
            self.settings.auto_since = time.time()
        self.settings.save()
        self._apply_auto()
        if on:
            self.log(tr("Automatyczne wysyłanie włączone: treningi zapisane od teraz będą wysyłane do Garmina "
                        "(sprawdzanie co {auto_interval_min} min), także po zamknięciu okna. "
                        "Wcześniejsze niewysłane treningi wyślij ręcznie.").format(auto_interval_min=self.settings.auto_interval_min))
            if not (self.uploader.logged_in or self.uploader.has_saved_tokens()):
                self.log(tr("Uwaga: zaloguj się do Garmin Connect, inaczej automatyczna wysyłka nie zadziała."))
        else:
            self.log(tr("Automatyczne wysyłanie wyłączone."))

    def _apply_auto(self) -> None:
        self.var_auto.set(self.settings.auto_send)
        self.var_auto_names.set(self.settings.auto_strava_names)
        if self.background_on:
            self._ensure_tray()
        self._auto_schedule()
        self._names_auto_schedule(first=True)
        if self._names_win is not None and self._names_win.winfo_exists():
            self._names_win.var_auto.set(self.settings.auto_strava_names)

    # ------------------------------------------------ nazwy ze Stravy w tle
    def set_auto_names(self, on: bool) -> None:
        """Osobny przełącznik: automatyczne nazwy ze Stravy dla nowych aktywności."""
        if self.settings.auto_strava_names == on:
            return
        self.settings.auto_strava_names = on
        self.settings.save()
        self._auto_names_warned = False
        self._apply_auto()
        s = self.settings
        if on:
            self.log(tr("Automatyczne nazwy ze Stravy włączone: co {auto_names_interval_min} min aktywności z "
                        "ostatnich {auto_names_days} dni w Garmin Connect dostają nazwę ze Stravy, także po "
                        "zamknięciu okna.").format(auto_names_interval_min=s.auto_names_interval_min, auto_names_days=s.auto_names_days))
            if not (self.strava.logged_in or self.strava.has_saved_tokens()):
                self.log(tr("Uwaga: połącz się ze Stravą, inaczej automatyczne nazwy nie zadziałają."))
            if not (self.uploader.logged_in or self.uploader.has_saved_tokens()):
                self.log(tr("Uwaga: zaloguj się do Garmin Connect, inaczej automatyczne nazwy nie zadziałają."))
        else:
            self.log(tr("Automatyczne nazwy ze Stravy wyłączone."))

    def _first_delay(self, normal_ms: int, after_login_ms: int) -> int:
        """Pierwsze sprawdzenie: krótko po starcie, a po starcie z Windows później (sieć, system)."""
        return after_login_ms if self._started_hidden else normal_ms

    def _names_auto_schedule(self, first: bool = False, delay_ms: int | None = None) -> None:
        if not self.settings.auto_strava_names:
            self._names_timer.cancel()
            return
        if delay_ms is None:
            delay_ms = (self._first_delay(60_000, (STARTUP_DELAY_S + 60) * 1000) if first
                        else max(5, self.settings.auto_names_interval_min) * 60_000)
        self._names_timer.at(delay_ms)

    def _names_auto_tick(self) -> None:
        if not self.settings.auto_strava_names:
            return
        if self.busy:                       # coś trwa — spróbuj za minutę
            self._names_auto_schedule(delay_ms=60_000)
            return
        self.run_bg(self._auto_names_worker, quiet=True)
        self._names_auto_schedule()

    def _auto_names_worker(self) -> None:
        """W tle: plan nazw dla ostatnich dni i zmiana bez pytania (te same zasady co w oknie)."""
        if not (self.uploader.has_saved_tokens() or self.uploader.logged_in) or \
                not (self.strava.has_saved_tokens() or self.strava.logged_in):
            if not self._auto_names_warned:
                self._auto_names_warned = True
                self.log(tr("Auto-nazwy: brak połączenia z Garmin Connect albo ze Stravą — pomijam."))
            return
        d2 = date.today()
        d1 = d2 - timedelta(days=max(1, self.settings.auto_names_days) - 1)
        res = self._plan_names(d1, d2, quiet=True, interactive=False)
        if res is None:
            return
        plan, _info = res
        if not plan:
            return
        self.log(tr("Auto-nazwy: {n} aktywności z ostatnich {auto_names_days} dni do zmiany.").format(n=len(plan), auto_names_days=self.settings.auto_names_days))
        self.q.put(("busy_ui",))
        self.stop_event.clear()
        ok, _failed = self._do_renames(plan, interactive=False)
        if ok and self.tray:
            names = ", ".join(f"„{r.new}”" for r in plan[:3]) + (" …" if len(plan) > 3 else "")
            self.q.put(("notify", tr("Nazwy ze Stravy w Garmin Connect: {names}").format(names=names)))

    def _auto_schedule(self, first: bool = False, delay_ms: int | None = None) -> None:
        if not self.settings.auto_send:
            self._auto_timer.cancel()
            return
        if delay_ms is None:
            delay_ms = (self._first_delay(20_000, (STARTUP_DELAY_S + 30) * 1000) if first
                        else max(1, self.settings.auto_interval_min) * 60_000)
        self._auto_timer.at(delay_ms)

    def _auto_tick(self) -> None:
        if not self.settings.auto_send:
            return
        if self.busy:                       # coś trwa — spróbuj za pół minuty
            self._auto_schedule(delay_ms=30_000)
            return
        self.run_bg(self._auto_worker, quiet=True)
        self._auto_schedule()

    def check_now(self) -> None:
        """Zasobnik → „Sprawdź nowe treningi teraz”."""
        if self.busy:
            self.log(tr("Auto: trwa inne zadanie — spróbuj za chwilę."))
            return
        self.run_bg(self._auto_worker, True)

    def _auto_worker(self, manual: bool = False) -> None:
        if self.settings.from_feed and (self.settings.auto_send or manual):
            self._download_feed(quiet=not manual)
        if self.settings.auto_send or manual:
            self._download_others(quiet=not manual)
        missing: list[str] = []
        folders = self.settings.source_dirs()
        entries = scan_folders(folders, self.cache, on_missing=missing.append)
        for msg in missing:
            self.log(tr("Auto: {e}").format(e=msg))
        if len(missing) == len(folders):
            return
        if ({e.key for e in entries} ^ set(self.entries)) - self.added:     # plik dodany ręcznie to nie zmiana
            self.q.put(("entries", entries))
        since = self.settings.auto_since if self.settings.auto_send else 0.0
        if manual and not self.settings.auto_send:
            self.log(tr("Auto: automatyczne wysyłanie jest wyłączone — włącz je przełącznikiem."))
            return
        cands = [e for e in auto_candidates(entries, self.history, since, time.time()) if self._auto_allowed(e)]
        if not cands:
            if manual:
                self.log(tr("Auto: brak nowych treningów."))
            return
        if not manual and time.time() < self._garmin_pause_until:     # Garmin ograniczył zapytania
            return
        if self.settings.from_feed:              # pliki z feedu przyszły razem z nazwami
            ready = cands
        elif self.zwift.logged_in or self.zwift.has_saved_tokens():
            self._sync_zwift(cands)             # tylko nowe pliki → 1 strona feedu
            ready = [e for e in cands if self._is_other(e)]     # te przyszły razem z nazwami
            for e in cands:
                if self._is_other(e):
                    continue
                has_feed = e.file_id in self.names.feed
                if has_feed or time.time() - e.mtime >= FEED_WAIT_S:
                    ready.append(e)
                elif e.key not in self._auto_waiting:
                    self._auto_waiting.add(e.key)
                    self.log(tr("Auto: {start:%d.%m %H:%M} — czekam na nazwę z feedu Zwifta (do 15 min).").format(start=e.start))
        else:
            ready = cands
        if not ready:
            return
        if not self._ensure_garmin(interactive=False):
            self.q.put(("garmin",))
            # bez zapisanego logowania pomoże tylko użytkownik — mówimy to raz; brak sieci minie sam
            if not self.uploader.has_saved_tokens() and (manual or not self._auto_login_warned):
                self._auto_login_warned = True
                text = tr("Nie udało się wysłać nowego treningu — zaloguj się do Garmin Connect.")
                self.log(tr("Auto: {e}").format(e=text))
                self.q.put(("notify", text))
            return
        self._auto_login_warned = False
        names = {e.key: self.names.get(e) for e in ready}
        self.log(tr("Auto: nowe treningi do wysłania: {n}.").format(n=len(ready)))
        self.q.put(("busy_ui",))
        sent = self._process_worker([e.key for e in ready], names, True,
                                    {e.key: e for e in entries}, interactive=False)
        lines = [tr("Wysłano do Garmin Connect: ") + ", ".join(sent)] if sent else []
        failed = [names[e.key] for e in ready if (self.history.get(e) or {}).get("status") == "failed"]
        if failed:
            lines.append(tr("Nie udało się wysłać: {names}. Wyślij ręcznie — szczegóły w logu.").format(
                names=", ".join(failed)))
        if lines:
            self.q.put(("notify", "\n".join(lines)))

    def _auto_give_up(self, key: str, ex: Exception) -> bool:
        """Nieudana wysyłka w automacie: True — kolejne próby nic nie dadzą, False — spróbuje ponownie po przerwie."""
        self._auto_tries[key] = self._auto_tries.get(key, 0) + 1
        if isinstance(ex, (FitError, GarminRejected)) or self._auto_tries[key] >= AUTO_TRIES:
            return True
        self._garmin_pause_until = time.time() + GARMIN_PAUSE_S
        return False

    def log(self, msg: str) -> None:
        self.q.put(("log", msg))

    def _append_log(self, msg: str) -> None:
        self.txt.config(state="normal")
        self.txt.insert("end", msg + "\n")
        self.txt.see("end")
        self.txt.config(state="disabled")

    def log_lines(self) -> list[str]:
        """Wpisy z logu (do „Zgłoś coś”)."""
        return [ln for ln in self.txt.get("1.0", "end").splitlines() if ln.strip()]

    def status(self, key: str, text: str, tag: str = "") -> None:
        self.q.put(("status", key, text, tag))

    def call_main(self, fn):
        """Wywołuje fn w wątku okna i czeka na wynik (dla okien dialogowych)."""
        done, box = threading.Event(), []
        self.q.put(("call", fn, done, box))
        done.wait()
        if isinstance(box[0], Exception):
            raise box[0]
        return box[0]

    def run_bg(self, fn, *args, quiet: bool = False, owner=None) -> None:
        """Zadanie w wątku tła (jedno naraz). quiet — sprawdzanie w tle bez paska i blokady
        przycisków; wątek wysyła ("busy_ui",), gdy zaczyna realną pracę (wysyłka, zmiana nazw).
        owner — okno narzędzia, z którego uruchomiono zadanie: pasek postępu pokazuje się w nim.
        Zadanie kliknięte w czasie cichego sprawdzania rusza zaraz po nim (komunikat „done”)."""
        if self.busy:
            if not quiet and not self.blocked:
                self._queued = (fn, args, owner)
                self._busy_owner = owner
                self._set_busy(True)
                self.log(tr("Kończę sprawdzanie w tle — zaraz zacznę."))
            return
        self._busy_owner = owner
        self._set_busy(True, ui=not quiet)

        def target():
            try:
                fn(*args)
            except Exception as e:  # noqa: BLE001
                self.log(tr("Błąd: {e}").format(e=e))
                self.log(traceback.format_exc(limit=3))
            finally:
                self.q.put(("done",))

        threading.Thread(target=target, daemon=True).start()

    # ---------------------------------------------------------- start
    def _startup(self) -> None:
        self._startup_id = None
        if self._startup_done:
            return
        if self.busy:                     # np. wcześniejsze sprawdzenie w tle — za chwilę
            self._startup_id = self.after(2000, self._startup)
            return
        self._startup_done = True
        if self.uploader.has_saved_tokens():
            self.garmin_checking = True
            self._update_garmin_ui()
        if self.zwift.has_saved_tokens():
            self.zwift_checking = True
            self._update_zwift_ui()
        self.run_bg(self._startup_worker)

    def _startup_worker(self) -> None:
        try:
            self._refresh_worker()
            if self.uploader.has_saved_tokens():
                try:
                    self.uploader.login_with_tokens()
                    self.log(tr("Garmin: połączono zapisanym logowaniem."))
                except GarminNeedsLogin:
                    self.uploader.logout()
                    self.log(tr("Garmin: zapisane logowanie wygasło — kliknij „Połącz z Garmin”."))
                except GarminError as e:
                    self.log(tr("Garmin: nie udało się sprawdzić połączenia ({e}).").format(e=e))
        finally:                          # kafelki nie mogą zostać na „Sprawdzam…”
            self.q.put(("garmin",))
            self.q.put(("zwift",))

    # ------------------------------------------------------------- folder i lista
    def on_refresh(self) -> None:
        if self._apply_range():
            self.run_bg(self._refresh_worker)

    def _apply_range(self) -> bool:
        """Okres z pól nad listą → lista. False — błędne daty (lista zostaje bez zmian)."""
        d1, d2 = parse_day(self.var_from.get()), parse_day(self.var_to.get())
        if not d1 or not d2 or d1 > d2:
            messagebox.showerror(tr("Okres"), tr("Podaj daty w formacie RRRR-MM-DD (np. 2026-11-20), „od” nie później "
                                             "niż „do”."), parent=self)
            return False
        if (d1, d2) != self.list_range:
            self.list_range, self._range_today = (d1, d2), date.today()
            # koniec „dzisiaj” zapisujemy jako pusty — jutro lista też ma sięgać do bieżącego dnia
            self.settings.list_from = d1.isoformat()
            self.settings.list_to = "" if d2 >= date.today() else d2.isoformat()
            self.settings.save()
            self._fill_tree()
        return True

    def saved_range(self) -> tuple[date, date]:
        """Okres listy po uruchomieniu: ostatnio ustawiony, a gdy żadnego nie ustawiono — ostatnie 30 dni."""
        d1, d2 = parse_day(self.settings.list_from), parse_day(self.settings.list_to) or date.today()
        return (d1, d2) if d1 and d1 <= d2 else self.default_range()

    def _roll_range(self) -> None:
        """Aplikacja działa w zasobniku całymi dniami: okres kończący się „dzisiaj” przesuwa się po północy,
        żeby nowe treningi były na liście. Daty właśnie wpisywane w pola zostają nietknięte."""
        today, (d1, d2) = date.today(), self.list_range
        if today == self._range_today:
            return
        if d2 == self._range_today:
            new = (d1, today) if self.settings.list_from else self.default_range()
            for var, old, day in zip((self.var_from, self.var_to), (d1, d2), new):
                if parse_day(var.get()) == old:
                    var.set(day.isoformat())
            self.list_range = new
        self._range_today = today

    def _refresh_worker(self) -> None:
        if self.settings.from_feed:
            self._download_feed()
        self._download_others()
        folders = self.settings.source_dirs()
        for folder in folders:
            self.log(tr("Wczytuję treningi z: {folder}").format(folder=folder))
        entries = scan_folders(folders, self.cache, on_missing=self.log,
                               progress=lambda i, n: self.log(tr("  odczytano {i} nowych plików…").format(i=i)))
        self.q.put(("entries", entries))
        n_new = sum(1 for e in entries if self._is_new(e))
        self.log(tr("Znaleziono {n} plików. Niewysłanych treningów: {n_new}.").format(n=len(entries), n_new=n_new))
        if not self.settings.from_feed and (self.zwift.logged_in or self.zwift.has_saved_tokens()):
            if not self.settings.zwift_full_sync_at:      # pierwszy raz (albo nowy folder)
                self.log(tr("Zwift: pobieram nazwy z całego feedu (jednorazowo, potem tylko ostatnie "
                            "{FEED_RECENT_DAYS} dni)…").format(FEED_RECENT_DAYS=FEED_RECENT_DAYS))
                self._sync_zwift_full(entries)
            else:
                self._sync_zwift(entries)
        self._update_ftp(force=True)

    def _is_new(self, e: Entry) -> bool:
        return not e.error and not e.is_short and self.history.is_open(e)

    def _row_values(self, e: Entry) -> tuple:
        s = e.summary
        dist = f"{s.distance_m / 1000:.2f} km" if s and s.distance_m else ""
        power = f"{s.avg_power} W" if s and s.avg_power else ""
        hr = str(s.avg_hr) if s and s.avg_hr else ""
        ascent = f"{s.ascent_m} m" if s and s.ascent_m is not None and s.distance_m else ""
        text, _ = self._row_status(e)
        return (PAD + self.names.get(e), dist + PAD, fmt_duration(s.elapsed_s if s else None),
                ascent, power, hr, e.start.strftime("%d.%m.%Y  %H:%M"),
                PAD + text)

    def _sort_key(self, key: str, col: str):
        """Wartość do sortowania listy po kolumnie (None — brak danych, zawsze na końcu)."""
        e = self.entries[key]
        s = e.summary
        if col == "name":
            return text_key(self.names.get(e))
        if col == "date":
            return e.start
        if col == "status":
            return text_key(self.tree.set(key, "status"))
        if s is None:
            return None
        if col == "ascent":
            return s.ascent_m if s.distance_m else None
        return {"dist": s.distance_m, "time": s.elapsed_s, "power": s.avg_power, "hr": s.avg_hr}[col] or None

    def _row_status(self, e: Entry) -> tuple[str, str]:
        if e.error:
            return tr("błąd odczytu: {error}").format(error=e.error), "error"
        h = self.history.describe(e)
        if h:
            return h, "done" if self.history.is_done(e) else ""
        if e.summary and e.summary.manufacturer == 1:
            return tr("plik ma już podpis Garmina"), "muted"
        if e.is_short:
            return tr("krótki / pusty"), "muted"
        return "", ""

    def _in_range(self, e: Entry) -> bool:
        """Trening z wybranego okresu; pliki dodane ręcznie są na liście zawsze."""
        return self.list_range[0] <= e.start.date() <= self.list_range[1] or e.key in self.added

    def _source_of(self, e: Entry) -> str | None:
        """Skąd jest trening (klucz SOURCES); None — inny plik, np. z licznika dodany ręcznie."""
        name = e.path.name.lower()
        key = next((k for k, c in self.feeds.items() if name.startswith(c.file_prefix)), None)
        if key:
            return key
        maker = MAKERS.get(e.summary.manufacturer) if e.summary else None
        if maker or not any(cfg.same_path(e.path.parent, d) for d in self.settings.zwift_dirs()):
            return maker
        return "zwift"

    def _listed(self, e: Entry) -> bool:
        """Trening z okresu listy i z zaznaczonego źródła; pliki dodane ręcznie są na liście zawsze."""
        if e.key in self.added:
            return True
        key = self._source_of(e)
        return self._in_range(e) and (key is None or self.var_source[key].get())

    def on_toggle_source(self) -> None:
        for key, var in self.var_source.items():
            setattr(self.settings, f"show_{key}", var.get())
        self.settings.save()
        self._fill_tree()

    def _visible(self, e: Entry) -> bool:
        # krótkie pliki z błędem odczytu i dodane ręcznie widać mimo wyłączonego przełącznika
        return self._listed(e) and self._long_enough(e)

    def _long_enough(self, e: Entry) -> bool:
        return self.var_short.get() or not e.is_short or bool(e.error) or e.key in self.added

    def on_toggle_short(self) -> None:
        self.settings.show_short = self.var_short.get()
        self.settings.save()
        self._fill_tree()

    @staticmethod
    def _row_tags(index: int, tag: str) -> tuple[str, ...]:
        """Kolor tekstu (status) + naprzemienne tło wierszy."""
        return tuple(t for t in (tag, "alt" if index % 2 else "") if t)

    def _fill_tree(self) -> None:
        self._roll_range()
        self.tree.delete(*self.tree.get_children())
        visible = [e for e in self.entries.values() if self._visible(e)]
        self.checked &= {e.key for e in visible}
        self.n_hidden = sum(1 for e in self.entries.values() if self._listed(e)) - len(visible)
        for i, e in enumerate(visible):
            _, tag = self._row_status(e)
            img = self.img_on if e.key in self.checked else self.img_off
            self.tree.insert("", "end", iid=e.key, image=img, values=self._row_values(e),
                             tags=self._row_tags(i, tag))
        self.sorter.apply()
        self.day_lines.refresh()
        self._update_counts()
        self._fit_name_column()

    def _fit_name_column(self) -> None:
        """Kolumna Nazwa tak szeroka jak najdłuższa nazwa; okno poszerzane, jeśli się mieści na ekranie.
        Gdy okno jest za wąskie, Nazwa się zwęża (długie nazwy są ucinane) — lista nigdy nie przewija się w poziomie."""
        sc = self.ui["scale"]
        texts = [self.tree.set(k, "name") for k in self.tree.get_children()]
        w = max([self.font_row.measure(t) for t in texts] + [self.font_head.measure(PAD + tr("Nazwa"))])
        self._name_need = w + int(20 * sc)
        # ile brakuje do pokazania wszystkich kolumn (Status może się zwęzić do swojej minimalnej szerokości)
        self.update_idletasks()
        missing = self._name_need + self._other_cols_width() - self.tree.winfo_width()
        if missing > 0:
            new_w = min(self.winfo_width() + missing, self.winfo_screenwidth() - int(40 * sc))
            if new_w > self.winfo_width() and self.state() == "normal":
                x = max(0, min(self.winfo_x(), self.winfo_screenwidth() - new_w))
                self.geometry(f"{new_w}x{self.winfo_height()}+{x}+{self.winfo_y()}")
                self.update_idletasks()
        self._apply_name_width()

    def _other_cols_width(self) -> int:
        """Szerokość wszystkich kolumn poza Nazwą (Status liczony w minimalnej szerokości)."""
        return (sum(int(self.tree.column(c, "width")) for c in ("#0",) + COLUMNS[1:-1])
                + int(self.tree.column("status", "minwidth")))

    def _apply_name_width(self, _e=None) -> None:
        """Nazwa: najdłuższa nazwa, ale nie szerzej niż zostaje miejsca w liście (bez poziomego paska)."""
        avail = self.tree.winfo_width() - self._other_cols_width() - int(16 * self.ui["scale"])  # ramka listy
        w = max(int(160 * self.ui["scale"]), min(self._name_need, avail))
        if w != int(self.tree.column("name", "width")):
            self.tree.column("name", width=w)

    # ------------------------------------------------------------- checkboxy
    def _set_checked(self, key: str, on: bool) -> None:
        if on:
            self.checked.add(key)
        else:
            self.checked.discard(key)
        if self.tree.exists(key):
            self.tree.item(key, image=self.img_on if on else self.img_off)

    # --------------------------------------------------- czyszczenie krótkich plików
    def _clean_candidates(self) -> list[Entry]:
        # tylko z okresu listy i pokazywanych źródeł — do Kosza nie trafia nic, czego nie da się na niej zobaczyć
        return cleanup_candidates([e for e in self.entries.values() if self._listed(e)],
                                  self.settings.source_dirs(), time.time())

    def _update_clean_button(self) -> None:
        if not hasattr(self, "btn_clean"):
            return
        n = len(self._clean_candidates())
        self.btn_clean.config(text=tr("Wyczyść krótkie ({n})").format(n=n) if n else tr("Wyczyść krótkie"),
                              state="normal" if n and not self.blocked else "disabled")

    def on_clean_short(self) -> None:
        cands = self._clean_candidates()
        if not cands or self.blocked:
            return
        folder = "\n".join(sorted({str(e.path.parent) for e in cands}))
        if not messagebox.askyesno(
                tr("Wyczyść krótkie / puste"),
                tr("Przenieść do Kosza {n} plików krótszych niż 2 minuty z folderu:\n{folder}\n\nTo przerwane "
                   "starty bez treningu. Można je przywrócić z Kosza.\nPliki, których nie da się odczytać, "
                   "zostaną na miejscu.").format(n=len(cands), folder=folder),
                parent=self, icon="warning"):
            return
        self.run_bg(self._clean_worker, [e.path for e in cands])

    def _clean_worker(self, paths: list[Path]) -> None:
        failed = send_to_recycle_bin(paths)
        moved = len(paths) - len(failed)
        self.log(tr("Przeniesiono do Kosza: {moved} krótkich plików.").format(moved=moved))
        for p in failed:
            self.log(tr("  nie udało się przenieść: {name}").format(name=p.name))
        gone = {str(p) for p in paths if not p.exists()}     # klucze listy to pełne ścieżki
        self.checked -= gone
        self.added -= gone
        self._refresh_worker()

    @staticmethod
    def _count_text(n: int, n_new: int, n_all: int) -> str:
        return tr("Zaznaczono: {n}  ·  Niewysłanych: {n_new}  ·  Na liście: {n_all}").format(n=n, n_new=n_new, n_all=n_all)

    @staticmethod
    def _short_text(hidden: int) -> str:
        """Przełącznik krótkich plików, w nawiasie liczba ukrytych."""
        return tr("Pokaż krótkie / puste") + (f" ({hidden})" if hidden else "")

    def _update_counts(self) -> None:
        n_all = len(self.tree.get_children())
        n = len(self.checked)
        n_new = sum(1 for e in self.entries.values() if self._listed(e) and self._is_new(e))
        self.lbl_count.config(text=self._count_text(n, n_new, n_all))
        self.chk_short.config(text=self._short_text(self.n_hidden))
        self._update_clean_button()
        self._update_merge_button()
        self.btn_run.config(text=tr("Przetwórz zaznaczone ({n})").format(n=n) if n else tr("Przetwórz zaznaczone"))
        head = self.img_off if n == 0 else (self.img_on if n == n_all else self.img_part)
        self.tree.heading("#0", image=head)

    def _on_tree_click(self, event):
        if self.tree.identify_region(event.x, event.y) in ("tree", "cell") \
                and self.tree.identify_column(event.x) == "#0":
            key = self.tree.identify_row(event.y)
            if key:
                self._set_checked(key, key not in self.checked)
                self._update_counts()
            return "break"
        return None

    def _on_space(self, _event):
        sel = self.tree.selection()
        if sel:
            on = any(k not in self.checked for k in sel)
            for k in sel:
                self._set_checked(k, on)
            self._update_counts()
        return "break"

    def on_toggle_all(self) -> None:
        keys = self.tree.get_children()
        on = len(self.checked) < len(keys)
        for k in keys:
            self._set_checked(k, on)
        self._update_counts()

    def on_uncheck_all(self) -> None:
        for k in list(self.checked):
            self._set_checked(k, False)
        self._update_counts()

    def on_select_new(self) -> None:
        keys = [k for k in self.tree.get_children() if (e := self.entries.get(k)) and self._is_new(e)]
        for k in self.tree.get_children():
            self._set_checked(k, k in keys)
        if keys:
            self.tree.see(keys[0])
        self._update_counts()
        self.log(tr("Zaznaczono {n} niewysłanych treningów.").format(n=len(keys)) if keys
                 else tr("Wszystkie treningi są już wysłane."))

    # ------------------------------------------------------- zmiana nazwy
    def _on_tree_double(self, event):
        key = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        if self.tree.identify_region(event.x, event.y) == "heading":
            return None                       # szybkie klikanie nagłówka — każde kliknięcie sortuje
        if not key or self.tree.identify_region(event.x, event.y) != "cell":
            return "break"
        name = self.tree.column(col, "id")
        if name == "name":
            self._edit_name(key)
        elif name == "status":
            info = (self.history.get(self.entries[key]) or {}).get("info", "")
            if info.startswith("http"):
                webbrowser.open(info)
        return "break"

    def _edit_name(self, key: str) -> None:
        if self._editor is not None:
            self._editor.destroy()
        bbox = self.tree.bbox(key, "name")
        if not bbox:
            return
        x, y, w, h = bbox
        var = tk.StringVar(value=self.names.get(self.entries[key]))
        ed = ttk.Entry(self.tree, textvariable=var)
        ed.place(x=x, y=y, width=w, height=h)
        ed.focus_set()
        ed.select_range(0, "end")
        self._editor = ed

        def finish(save: bool):
            if self._editor is not ed:
                return
            self._editor = None
            if save and key in self.entries:
                self.names.set(self.entries[key], var.get())
                self.tree.set(key, "name", PAD + self.names.get(self.entries[key]))
            ed.destroy()
            self._fit_name_column()

        ed.bind("<Return>", lambda e: finish(True))
        ed.bind("<KP_Enter>", lambda e: finish(True))
        ed.bind("<Escape>", lambda e: finish(False))
        ed.bind("<FocusOut>", lambda e: finish(True))

    def on_add_file(self) -> None:
        paths = filedialog.askopenfilenames(parent=self, title=tr("Wybierz pliki FIT"),
                                            filetypes=[(tr("Pliki FIT"), "*.fit *.fit.gz"), (tr("Wszystkie"), "*.*")])
        for p in paths:
            path = Path(p)
            st = path.stat()
            try:
                e = Entry(path, st.st_size, st.st_mtime, read_summary(path.read_bytes()))
            except (FitError, OSError, IndexError, ValueError) as ex:
                e = Entry(path, st.st_size, st.st_mtime, None, str(ex) or tr("nie można odczytać pliku"))
            self.entries = {e.key: e, **{k: v for k, v in self.entries.items() if k != e.key}}
            self.checked.add(e.key)
            self.added.add(e.key)
            self._fill_tree()

    # ----------------------------------------------------------- Garmin
    def _ask_credentials(self, email: str = "", error: str = ""):
        return CredentialsDialog(self, email or self.settings.garmin_email, error).result

    def _ask_mfa(self) -> str:
        return self.call_main(lambda: simpledialog.askstring(
            tr("Garmin – weryfikacja dwuetapowa"),
            tr("Podaj kod weryfikacyjny od Garmina (e-mail/SMS/aplikacja):"), parent=self)) or ""

    def _ensure_garmin(self, force_dialog: bool = False, interactive: bool = True) -> bool:
        if self.uploader.logged_in and not force_dialog:
            return True
        if self.uploader.has_saved_tokens():
            try:
                self.uploader.login_with_tokens()
                self.log(tr("Garmin: połączono zapisanym logowaniem."))
                return True
            except GarminNeedsLogin as e:
                self.uploader.logout()
                self.log(str(e))
            except GarminRateLimited as e:
                self._garmin_pause_until = time.time() + GARMIN_PAUSE_S
                self.log(str(e))
                return False
            except GarminError as e:
                self.log(str(e))
                return False
        if not interactive:       # praca w tle — bez okien logowania
            return False
        email, error = "", ""
        while True:
            creds = self.call_main(lambda: self._ask_credentials(email, error))
            if not creds:
                self.log(tr("Garmin: logowanie anulowane."))
                return False
            email, password = creds
            self.log(tr("Garmin: loguję…"))
            try:
                self.uploader.login_with_password(email, password, self._ask_mfa)
                break
            except GarminBadCredentials as e:
                self.log(tr("Garmin: {e}").format(e=e))
                error = str(e)
            except GarminError as e:
                self.log(tr("Garmin: {e}").format(e=e))
                self.call_main(lambda: messagebox.showerror("Garmin Connect", str(e), parent=self))
                return False
        if self.settings.garmin_email != email:
            self.settings.garmin_email = email
            self.settings.save()
        self.log(tr("Garmin: zalogowano. Logowanie zapisane — następnym razem nie trzeba podawać hasła."))
        return True

    # -------------------------------------------------- przetwarzanie
    def on_process(self) -> None:
        keys = [k for k in self.tree.get_children() if k in self.checked]
        if not keys:
            messagebox.showinfo(tr("Nic nie zaznaczono"), tr("Zaznacz treningi kwadracikiem w pierwszej kolumnie (albo "
                                                         "kliknij „Zaznacz niewysłane”)."), parent=self)
            return
        again = [k for k in keys if self.history.is_done(self.entries[k])]
        if again and self.var_send.get() and not messagebox.askyesno(
                tr("Już wysłane"), tr("{n} z zaznaczonych treningów było już wysłanych do Garmina. Wysłać je ponownie?").format(n=len(again)), parent=self):
            keys = [k for k in keys if k not in again]
            if not keys:
                return
        names = {k: self.names.get(self.entries[k]) for k in keys}
        self.run_bg(self._process_worker, keys, names, self.var_send.get(), self.entries)

    def _process_worker(self, keys: list[str], names: dict[str, str], send: bool,
                        entries: dict[str, Entry] | None = None, interactive: bool = True) -> list[str]:
        """Zwraca nazwy treningów wysłanych do Garmina."""
        self._update_ftp()
        s = self.settings
        entries = entries if entries is not None else self.entries
        out_dir = s.processed_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        garmin_ok = None
        sent: list[str] = []
        for key in keys:
            e = entries[key]
            label = names[key]
            try:
                self.status(key, tr("przetwarzanie…"))
                data = e.path.read_bytes()
                res, power = sign_ride(data, s.product, s.serial, s.ftp_for(self._source_of(e)))
                out_path = out_dir / f"{e.out_stem}_garmin.fit"
                out_path.write_bytes(res.data)
                self.log(f"{label}: {res.before}  →  {res.after}")
                if power:
                    self.log(f"{label}: {power}")
                for w in res.warnings:
                    self.log(tr("{label}: uwaga — {w}").format(label=label, w=w))

                if not send:
                    self.history.mark(e, "saved", str(out_path))
                    self.status(key, self.history.describe(e))
                    self.q.put(("uncheck", key))
                    continue
                if garmin_ok is None:
                    garmin_ok = self._ensure_garmin(interactive=interactive)
                    self.q.put(("garmin",))
                if not garmin_ok:
                    self.status(key, tr("zapisano plik (bez wysyłki)"))
                    self.log(tr("{label}: plik do ręcznego importu: {out_path}").format(label=label, out_path=out_path))
                    continue
                self.status(key, tr("wysyłanie do Garmina…"))
                try:
                    try:
                        info = self.uploader.send(out_path, s.garmin_mode)
                    except GarminNeedsLogin:
                        if not self._ensure_garmin(interactive=interactive):
                            raise
                        info = self.uploader.send(out_path, s.garmin_mode)
                    self.status(key, tr("nadawanie nazwy w Garmin…"))
                    info = self.uploader.name_uploaded(e.summary.start if e.summary else None, s.serial, label,
                                                       activity_id_from(info)) or info
                    self.history.mark(e, "sent", info)
                    self.status(key, self.history.describe(e), "done")
                    self.q.put(("uncheck", key))
                    self.log(tr("{label}: wysłano do Garmin Connect — {info}").format(label=label, info=info))
                    sent.append(label)
                except DuplicateActivity as ex:
                    self.history.mark(e, "duplicate", str(ex))
                    self.status(key, self.history.describe(e), "done")
                    self.q.put(("uncheck", key))
                    self.log(f"{label}: {ex}")
                except GarminRateLimited as ex:
                    # kolejne pliki też by odrzucił; bez wpisu w historii — trening zostaje do następnej próby
                    self._garmin_pause_until = time.time() + GARMIN_PAUSE_S
                    self.status(key, tr("limit zapytań — przerwano"), "error")
                    self.log(f"{label}: {ex}")
                    if interactive:
                        self.call_main(lambda m=str(ex): messagebox.showwarning("Garmin Connect", m, parent=self))
                    break
                except GarminError as ex:
                    if not interactive and not self._auto_give_up(key, ex):
                        self.status(key, tr("błąd wysyłki — spróbuję ponownie"), "error")
                        self.log(tr("{label}: wysyłka nieudana ({ex}) — spróbuję ponownie później.").format(label=label, ex=ex))
                        continue
                    self.history.mark(e, "failed", str(ex))
                    self.status(key, tr("błąd wysyłki — plik zapisany"), "error")
                    self.log(tr("{label}: wysyłka nieudana ({ex}). Zaimportuj ręcznie: {out_path}").format(label=label, ex=ex, out_path=out_path))
            except (FitError, OSError) as ex:
                if not interactive and self._auto_give_up(key, ex):
                    self.history.mark(e, "failed", str(ex))
                self.status(key, tr("błąd: {ex}").format(ex=ex), "error")
                self.log(f"{label}: {ex}")
            except Exception as ex:  # noqa: BLE001
                if not interactive and self._auto_give_up(key, ex):
                    self.history.mark(e, "failed", str(ex))
                self.status(key, tr("błąd"), "error")
                self.log(tr("{label}: nieoczekiwany błąd: {ex}").format(label=label, ex=ex))
                self.log(traceback.format_exc(limit=3))
        self.log(tr("Zakończono."))
        return sent

    # ------------------------------------------------------------ scalanie
    def _merge_keys(self) -> list[str] | None:
        """Zaznaczone treningi, jeśli da się je scalić (co najmniej 2, czytelne, z jednego dnia)."""
        keys = [k for k in self.tree.get_children() if k in self.checked]
        entries = [self.entries[k] for k in keys]
        if len(entries) < 2 or any(e.error or not (e.summary and e.summary.start) for e in entries):
            return None
        if len({e.start.date() for e in entries}) != 1:
            return None
        return [e.key for e in sorted(entries, key=lambda e: e.summary.start)]

    def _update_merge_button(self) -> None:
        """„Scal i przetwórz” widać tylko przy kilku zaznaczonych treningach z jednego dnia."""
        if not hasattr(self, "btn_merge"):
            return
        if self._merge_keys():
            if not self.btn_merge.winfo_manager():
                self.btn_merge.pack(side="left", padx=(int(8 * self.ui["scale"]), 0), after=self.btn_run)
            self.btn_merge.config(state="disabled" if self.blocked else "normal")
        else:
            self.btn_merge.pack_forget()

    def on_merge(self) -> None:
        keys = self._merge_keys()
        if not keys:
            messagebox.showinfo(tr("Scal i przetwórz"), tr("Zaznacz co najmniej dwa treningi z tego samego dnia."),
                                parent=self)
            return
        entries = [self.entries[k] for k in keys]
        send = self.var_send.get()
        longest = max(entries, key=lambda e: e.summary.timer_s or e.summary.elapsed_s or 0)
        lines = "\n".join(f"• {e.start:%H:%M}  {self.names.get(e)}  ({fmt_duration(e.summary.elapsed_s)})"
                          for e in entries)
        dlg = MergeDialog(self, tr("Treningi z {start:%d.%m.%Y} do scalenia w jeden ({n}):\n{lines}").format(
            n=len(entries), start=entries[0].start, lines=lines), self.names.get(longest), send,
            sum(self._single_in_garmin(e) for e in entries), self.strava.logged_in or self.strava.has_saved_tokens(),
            self.strava.can_write)
        if dlg.result is None:
            return
        name, remove, texts = dlg.result
        self.run_bg(self._merge_worker, entries, name, send, remove, texts)

    def _single_in_garmin(self, e: Entry) -> bool:
        """Jazda jest w Garmin Connect jako osobna aktywność (a nie w scalonym treningu)."""
        rec = self.history.get(e) or {}
        return self.history.is_done(e) and not (rec.get("status") == "merged" and activity_id_from(str(rec.get("info") or "")))

    def _merge_worker(self, entries: list[Entry], name: str, send: bool, remove: bool = False,
                      texts: bool = False) -> None:
        """Scala treningi i wysyła jako jeden. remove — po potwierdzeniu usuwa z Garmina pojedyncze jazdy; texts — przenosi na
        Stravę nazwę i opisy jazd. Data utworzenia pliku jest zawsze przesunięta, żeby Strava nie wzięła go za duplikat pierwszej jazdy."""
        self._update_ftp()
        s = self.settings
        keys = [e.key for e in entries]

        def status_all(text: str, tag: str = "") -> None:
            for k in keys:
                self.status(k, text, tag)

        def finish(info: str) -> None:
            for e in entries:
                self.history.mark(e, "merged", info)
                self.status(e.key, self.history.describe(e), "done")
                self.q.put(("uncheck", e.key))

        def not_sent(status: str, info: str, text: str, tag: str = "") -> None:
            """Scalony nie trafił do Garmina: jazda, która już tam jest, zachowuje swój wpis w historii."""
            for e in entries:
                if not self.history.is_done(e):
                    self.history.mark(e, status, info)
            status_all(text, tag)

        def tell(text: str) -> None:
            self.call_main(lambda: messagebox.showwarning(tr("Scal i przetwórz"), text, parent=self))

        try:
            status_all(tr("scalanie…"))
            out_dir = s.processed_dir
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path = out_dir / f"{entries[0].out_stem}_scalone_garmin.fit"
            res = merge_fit([e.path.read_bytes() for e in entries], strava_shift(entries[0].path, out_path))
            sig, power = sign_ride(res.data, s.product, merged_serial(s.serial), s.ftp_for(self._source_of(entries[0])))
            out_path.write_bytes(sig.data)
            summ = read_summary(sig.data)
            gaps = ", ".join(fmt_duration(g) for g in res.gaps_s)
            self.log(tr("{name}: scalono {parts} pliki — {x:.2f} km, czas jazdy {fmt_duration}, łącznie z przerwami "
                        "{fmt_duration2} (przerwy: {gaps}).").format(name=name, parts=res.parts, x=(summ.distance_m or 0) / 1000, fmt_duration=fmt_duration(summ.timer_s), fmt_duration2=fmt_duration(summ.elapsed_s), gaps=gaps))
            if res.gps_removed:
                when = ", ".join(time.strftime("%H:%M", time.localtime(t)) for t in res.gps_removed)
                self.log(tr("{name}: jazda z {when} była w innym świecie Zwifta — bez trasy GPS, żeby mapa nie "
                            "skakała (moc, tętno i dystans zostają).").format(name=name, when=when))
            self.log(tr("{name}: podpis {after}").format(name=name, after=sig.after))
            if power:
                self.log(f"{name}: {power}")
            for w in res.warnings + sig.warnings:
                self.log(tr("{name}: uwaga — {w}").format(name=name, w=w))
            if not send:
                not_sent("merged_saved", str(out_path), tr("zapisano scalony plik (bez wysyłki)"))
                for k in keys:
                    self.q.put(("uncheck", k))
                self.log(tr("{name}: plik do ręcznego importu: {out_path}").format(name=name, out_path=out_path))
                return
            ok = self._ensure_garmin()
            self.q.put(("garmin",))
            if not ok:
                status_all(tr("zapisano scalony plik (bez wysyłki)"))
                self.log(tr("{name}: plik do ręcznego importu: {out_path}").format(name=name, out_path=out_path))
                return
            notes = []
            if texts:
                status_all(tr("czekam na zgodę Stravy…") if not self.strava.can_write else tr("wysyłanie do Garmina…"))
                if not self._ensure_strava_write():
                    texts = False
                    notes.append(tr("Nazwa i opisy nie zostaną przeniesione na Stravę, bo aplikacja nie ma na to zgody. Żeby to "
                                    "zrobić, scal te same jazdy jeszcze raz — drugi raz się nie wyślą."))
            journal = self.journal or Journal(cfg.JOURNAL_PATH)
            span = (summ.start, summ.start + (summ.elapsed_s or 0))
            args = (out_path, span, entries, self.uploader,
                    RunConfig(out_dir, s.activity_backup_dir, s.product, s.serial, s.garmin_mode), name, remove,
                    journal.our_ids() | set(our_rides_from_history(self.history.data)), journal.merged_ids(), self.log, status_all)
            try:
                try:
                    sent = send_merged(*args)
                except GarminNeedsLogin:
                    if not self._ensure_garmin():
                        raise
                    sent = send_merged(*args)
            except MergedRejected as ex:
                not_sent("failed", str(ex), tr("Garmin odrzucił scalony plik"), "error")
                self.log(f"{name}: {ex}")
                tell(tr("{ex}\n\nPojedyncze jazdy zostają w Garmin Connect bez zmian.").format(ex=ex))
                return
            except GarminError as ex:
                not_sent("failed", str(ex), tr("błąd wysyłki — scalony plik zapisany"), "error")
                self.log(tr("{name}: wysyłka nieudana ({ex}). Zaimportuj ręcznie: {out_path}").format(name=name, ex=ex, out_path=out_path))
                return
            info = ACTIVITY_URL.format(sent.id) if sent.id else tr("wysłano (Garmin przetwarza plik)")
            finish(info)
            if sent.already:
                self.log(tr("{name}: scalony trening już jest w Garmin Connect, nie wysłano go drugi raz — {info}").format(name=name, info=info))
            else:
                self.log(tr("{name}: wysłano do Garmin Connect — {info}").format(name=name, info=info))
            if sent.deleted:
                self.log(tr("{name}: usunięto z Garmin Connect pojedyncze jazdy: {n}. Kopie są w folderze {folder}").format(
                    name=name, n=len(sent.deleted), folder=s.activity_backup_dir))
            if texts and (problem := self._queue_strava_texts(entries, span, name)):
                notes.append(problem)
            if notes := sent.problems + notes:
                for text in notes:
                    self.log(tr("{name}: uwaga — {w}").format(name=name, w=text))
                tell(tr("Scalony trening został wysłany, ale:\n\n{text}").format(text="\n\n".join(notes)))
        except (FitError, OSError) as ex:
            status_all(tr("błąd scalania: {ex}").format(ex=ex), "error")
            self.log(tr("Scalanie: {ex}").format(ex=ex))
        except Exception as ex:  # noqa: BLE001
            status_all(tr("błąd"), "error")
            self.log(tr("Scalanie: nieoczekiwany błąd: {ex}").format(ex=ex))
            self.log(traceback.format_exc(limit=3))
        finally:
            self.log(tr("Zakończono."))

    def on_open_output(self) -> None:
        p = self.settings.processed_dir
        p.mkdir(parents=True, exist_ok=True)
        os.startfile(p)  # noqa: S606 (Windows)

    def on_feedback(self) -> None:
        FeedbackDialog(self)

    def on_help(self) -> None:
        if getattr(self, "_help", None) is not None and self._help.winfo_exists():
            self._help.lift()
            return
        self._help = HelpWindow(self)

    # ------------------------------------------------------ nazwy ze Stravy
    def on_names(self) -> None:
        if self._names_win is not None and self._names_win.winfo_exists():
            self._names_win.lift()
            return
        if not self.blocked and self._names_range != self.default_range():
            self.renames, self.renames_info = [], ""     # wynik innego okresu niż ten w oknie — sprawdź od nowa
        self._names_win = NamesWindow(self)

    @staticmethod
    def default_range() -> tuple[date, date]:
        """Ostatnie 30 dni: okna narzędzi po otwarciu i lista, dopóki nie ustawiono jej okresu."""
        d2 = date.today()
        return d2 - timedelta(days=RANGE_DAYS), d2

    def start_names_check(self, d1: date, d2: date) -> None:
        self._names_range = (d1, d2)
        self.run_bg(self._names_worker, d1, d2, owner=self._names_win)

    def _zwift_name(self, e: Entry) -> str | None:
        """Nazwa treningu Zwift: zmieniona ręcznie na liście albo z feedu Zwifta (automatycznej nie dajemy)."""
        return self.names.known(e)

    def _names_worker(self, d1: date, d2: date) -> None:
        """Okno „Nazwy ze Stravy w Garmin Connect” — tylko odczyt, wynik trafia na listę."""
        self.log(tr("Nazwy: sprawdzam okres {d1:%d.%m.%Y}–{d2:%d.%m.%Y}…").format(d1=d1, d2=d2))
        res = self._plan_names(d1, d2)
        if res is None:
            self.q.put(("renames", [], tr("Nie udało się sprawdzić — szczegóły w logu.")))
            return
        plan, info = res
        self.log(tr("Nazwy: ") + info + tr(" Nic jeszcze nie zmieniono."))
        self.q.put(("renames", plan, info))

    def _plan_names(self, d1: date, d2: date, quiet: bool = False,
                    interactive: bool = True) -> tuple[list[Rename], str] | None:
        """Tylko odczyt: aktywności z Garmina i Stravy, nazwy treningów Zwift z listy → plan zmian.
        quiet — tryb w tle (mniej wpisów w logu, bez Stravy nic nie robi). None — błąd/brak połączenia."""
        say = (lambda m: None) if quiet else self.log
        if not self._ensure_garmin(interactive=interactive):
            self.q.put(("garmin",))
            if not quiet:
                self.log(tr("Nie połączono z Garmin Connect — zaloguj się i spróbuj ponownie."))
            return None
        self.q.put(("garmin",))
        try:
            raw = self.uploader.list_activities((d1 - timedelta(days=1)).isoformat(),
                                                (d2 + timedelta(days=1)).isoformat())
        except GarminError as e:
            self.log(tr("Garmin: {e}").format(e=e))
            return None
        acts = [a for a in (GarminAct.from_api(r) for r in raw) if a]
        acts = [a for a in acts if d1 <= datetime.fromtimestamp(a.start).date() <= d2]
        say(tr("Garmin: {n} aktywności w tym okresie.").format(n=len(acts)))

        strava = None
        if self._ensure_strava():
            after = datetime.combine(d1 - timedelta(days=1), datetime.min.time()).timestamp()
            before = datetime.combine(d2 + timedelta(days=2), datetime.min.time()).timestamp()
            try:
                sacts = self.strava.activities(after, before)
                strava = StravaIndex(sacts)
                say(tr("Strava: {n} aktywności w tym okresie (API").format(n=len(sacts))
                    + (tr(", wykorzystanie limitu: {last_usage}").format(last_usage=self.strava.last_usage) if self.strava.last_usage else "")
                    + ").")
            except StravaNeedsLogin as e:
                self.strava.logout()
                self.q.put(("strava",))
                self.log(tr("Strava: {e} — nazwy ze Stravy pominięte.").format(e=e))
            except StravaError as e:
                self.log(tr("Strava: {e} — nazwy ze Stravy pominięte.").format(e=e))
        else:
            say(tr("Strava: nie połączono — kliknij „Połącz ze Stravą”, żeby nadać nazwy ze Stravy."))
        if quiet and strava is None:
            return None

        # tylko jazdy z tego okresu — feed Zwifta przeglądamy wtedy tylko do jego początku
        lo = datetime.combine(d1 - timedelta(days=1), datetime.min.time()).timestamp()
        hi = datetime.combine(d2 + timedelta(days=2), datetime.min.time()).timestamp()
        rides = [e for e in full_rides(list(self.entries.values())) if lo <= e.summary.start < hi]
        if rides and (self.zwift.logged_in or self.zwift.has_saved_tokens()):
            self._sync_zwift(rides, recent_days=None)   # okres wybrany w oknie
        plan, st = rename_plan(acts, rides, self._zwift_name, strava.name_for if strava else None,
                               our_rides_from_history(self.history.data),
                               zwift="strava" if self.settings.names_include_zwift else "skip")
        undone = self.rename_log.undone_ids()
        for r in plan:
            r.undone = r.act.id in undone
        n_undone = sum(1 for r in plan if r.undone)
        if quiet:                            # automat nie wraca do cofniętych zmian i zostawia scalonym nazwę z okna scalania
            merged = {activity_id_from(str(r.get("info") or "")) for r in self.history.data.values() if r.get("status") == "merged"}
            plan = [r for r in plan if not r.undone and r.act.id not in merged]
        n_z = sum(1 for r in plan if r.source == "Zwift")
        info = tr("Do zmiany: {n} — {x} ze Stravy, {n_z} z listy Trainers2Connect.").format(n=len(plan), x=len(plan) - n_z, n_z=n_z)
        if st["zwift_skipped"]:
            info += tr(" Treningi Zwift pominięte (Ustawienia): {zwift_skipped}.").format(zwift_skipped=st['zwift_skipped'])
        if strava:
            info += tr(" Bez odpowiednika na Stravie: {no_strava} (zostają bez zmian).").format(no_strava=st['no_strava'])
        else:
            info += tr(" Strava nie jest połączona — są tylko nazwy ze Zwifta.")
        if st["zwift_unknown"]:
            info += tr(" Treningi Zwift bez znanej nazwy: {zwift_unknown}.").format(zwift_unknown=st['zwift_unknown'])
        if n_undone and not quiet:
            info += tr(" Wcześniej cofnięte: {n} (niezaznaczone).").format(n=n_undone)
        return plan, info

    def start_renames(self, items: list[Rename]) -> None:
        if self.blocked or not items:
            return
        self.stop_event.clear()
        self.running = True
        self.run_bg(self._rename_worker, items, owner=self._names_win)

    def on_stop(self) -> None:
        if self._queued is not None:         # jeszcze nie ruszyło — czeka na koniec sprawdzania w tle
            self._queued = None
            self._set_busy(False)
            self.busy = True                 # samo sprawdzanie trwa dalej
            self.log(tr("Zatrzymano."))
        elif self.running:
            self.stop_event.set()
            self.log(tr("Zatrzymuję po bieżącej pozycji…"))

    def _rename_worker(self, items: list[Rename]) -> None:
        if not self._ensure_garmin():
            self.q.put(("garmin",))
            return
        self.log(tr("Zmiana nazw: {n} aktywności (stare nazwy zapisuję w renames.json).").format(n=len(items)))
        self._do_renames(items)

    def _do_renames(self, items: list[Rename], interactive: bool = True) -> tuple[int, int]:
        """Zmiana nazw po kolei (wątek w tle). Zwraca (zmienione, błędy)."""
        ok = failed = errors_in_row = 0
        try:
            for i, r in enumerate(items):
                if self.stop_event.is_set():
                    self.log(tr("Zatrzymano."))
                    break
                try:
                    self.uploader.rename(r.act.id, r.new)
                    self.rename_log.record(r.act.id, r.act.name, r.new, r.source)
                    self.log(f"  {datetime.fromtimestamp(r.act.start):%d.%m.%Y %H:%M}  „{r.act.name}” → „{r.new}” "
                             f"({r.source})")
                    r.act.name = r.new
                    self.q.put(("renamed", r.act.id, True))
                    ok += 1
                    errors_in_row = 0
                except GarminRateLimited as e:
                    self.q.put(("renamed", r.act.id, False))
                    self.log(str(e))
                    if interactive:
                        self.call_main(lambda: messagebox.showwarning("Garmin Connect", str(e), parent=self))
                    failed += 1
                    break
                except GarminError as e:
                    self.q.put(("renamed", r.act.id, False))
                    self.log(tr("  błąd ({id}): {e}").format(id=r.act.id, e=e))
                    failed += 1
                    errors_in_row += 1
                    if errors_in_row >= MAX_ERRORS_IN_ROW:
                        self.log(tr("{MAX_ERRORS_IN_ROW} błędy z rzędu — przerywam.").format(MAX_ERRORS_IN_ROW=MAX_ERRORS_IN_ROW))
                        break
                if i < len(items) - 1 and self.stop_event.wait(RENAME_PAUSE_S):
                    self.log(tr("Zatrzymano."))
                    break
        finally:
            self.rename_log.flush()          # zapis partiami — reszta na koniec
        self.log(tr("Koniec zmiany nazw: zmieniono {ok}, błędy {failed}.").format(ok=ok, failed=failed))
        return ok, failed

    # ------------------------------------------- podmiana aktywności w Garmin Connect
    def on_switch(self) -> None:
        if self._switch_win is not None and self._switch_win.winfo_exists():
            self._switch_win.lift()
            return
        if self.journal is None:
            if cfg.import_switcher_journal():
                self.log(tr("Podmiana: przejęto dziennik z Zwift2GarminSwitcher (jazdy już podmienione zostają "
                            "rozpoznane)."))
            self.journal = Journal(cfg.JOURNAL_PATH)
        if not self.blocked and self._switch_range != self.default_range():
            self.sw_groups = []                          # jw. — analiza innego okresu
        self._switch_win = SwitchWindow(self)

    def switch_folders(self) -> list[Path]:
        """Foldery Zwifta: z Ustawień i oba znane (te same pliki liczą się raz) oraz włączone MyWhoosh."""
        out: list[Path] = []
        for p in [*self.settings.source_dirs(), *cfg.zwift_activity_dirs()]:
            try:
                key = p.resolve()
            except OSError:
                key = p
            if p.is_dir() and key not in [q.resolve() for q in out]:
                out.append(p)
        return out

    def _switchable(self, e: Entry) -> bool:
        """W folderze MyWhoosh bierzemy tylko pliki tej platformy. Obcy plik (np. pobrany z zegarka) mógłby
        zastąpić w Garminie sam siebie, a powtórnie pobrana jazda trafiłaby tam dwa razy."""
        for key in cfg.OTHER_SOURCES:
            if cfg.same_path(e.path.parent, Path(getattr(self.settings, f"{key}_dir"))):
                return e.path.name.lower().startswith(f"{key}-")
        return True

    def switch_name(self, e: Entry) -> str:
        """Nazwa jazdy w oknie podmiany; przy MyWhoosh widać też platformę."""
        name, label = self.names.get(e), SOURCES.get(self._source_of(e) or "zwift", "")
        return name if label == "Zwift" or name.lower().startswith(label.lower()) else f"{label}: {name}"

    def _switch_known(self) -> tuple[set[int], set[int]]:
        """(nasze aktywności, usunięte przez nas): dziennik podmian, dziennik Switchera (jeśli nadal
        używany) i aktywności wysłane przez Trainers2Connect (historia)."""
        ours = set(self.journal.our_ids()) | set(our_rides_from_history(self.history.data))
        gone = set(self.journal.deleted_ids())
        if cfg.SWITCHER_JOURNAL.exists():
            other = Journal(cfg.SWITCHER_JOURNAL)
            ours |= other.our_ids()
            gone |= other.deleted_ids()
        return ours, gone

    def start_switch_analyze(self, d1: date, d2: date) -> None:
        self._switch_range = (d1, d2)
        self.run_bg(self._switch_analyze_worker, d1, d2, owner=self._switch_win)

    def _switch_analyze_worker(self, d1: date, d2: date) -> None:
        """Tylko odczyt: pliki jazd z dysku, lista aktywności z Garmina, nazwy z feedu Zwifta."""
        entries: list[Entry] = []
        for folder in self.switch_folders():
            try:
                found = scan_folder(folder, self.cache,
                                    progress=lambda i, n: self.log(tr("  odczytano {i} nowych plików…").format(i=i)))
                found = [e for e in found if self._switchable(e)]
                entries += found
                self.log(tr("Podmiana: {n} plików w {folder}").format(n=len(found), folder=folder))
            except FileNotFoundError as e:
                self.log(str(e))
        rides = [e for e in dedupe(entries) if d1 <= e.start.date() <= d2]
        self.log(tr("Podmiana: {n} pełnych jazd w okresie {d1:%d.%m.%Y}–{d2:%d.%m.%Y}.").format(n=len(rides), d1=d1, d2=d2))
        if not self._ensure_garmin():
            self.q.put(("garmin",))
            self.q.put(("groups", []))
            return
        self.q.put(("garmin",))
        self.log(tr("Garmin: pobieram listę aktywności…"))
        try:
            raw = self.uploader.list_activities((d1 - timedelta(days=1)).isoformat(),
                                                (d2 + timedelta(days=1)).isoformat())
        except GarminError as e:
            self.log(tr("Garmin: {e}").format(e=e))
            self.q.put(("groups", []))
            return
        acts = [a for a in (GarminAct.from_api(r) for r in raw) if a]
        self.log(tr("Garmin: {n} aktywności w tym okresie.").format(n=len(acts)))
        if rides and (self.zwift.logged_in or self.zwift.has_saved_tokens()):
            self._sync_zwift(rides, max_pages=60, recent_days=None)
        ours, gone = self._switch_known()
        groups = build_groups(entries, acts, d1, d2, ours, self.settings.serial, gone=gone,
                              undone=self.journal.undone_keys(), merged=self.journal.merged_ids(),
                              watch=self.settings.switch_watch,
                              saved=saved_recordings(self.journal.data, self.settings.backup_search_dirs(), d1, d2))
        by = {s: sum(1 for g in groups if g.state == s) for s in STATE_TEXT}  # klucze stanów
        n_del = sum(len(g.delete) for g in groups if g.state in (READY, DELETE_ONLY))
        self.log(tr("Podmiana: do wymiany {x} (usunięcie {n_del} aktywności w Garminie), do dokończenia {x2}, "
                    "podmienione {x3}, bez pary {x4}, pominięte {x5}. Nic jeszcze nie zmieniono.").format(x=by[READY], n_del=n_del, x2=by[DELETE_ONLY], x3=by[DONE] + by[ADD_WATCH], x4=by[UPLOAD_ONLY], x5=by[CONFLICT] + by[UNDONE]))
        if by[ADD_WATCH]:
            self.log(tr("Podmiana: jazdy podmienione wcześniej, do których można dołączyć dane z zegarka z kopii: {n} "
                        "(niezaznaczone).").format(n=by[ADD_WATCH]))
        warn = sum(1 for g in groups if g.state in (READY, DELETE_ONLY) and not g.default_checked)
        if warn:
            self.log(tr("Uwaga: {warn} jazd z ostrzeżeniem (np. brak tętna w pliku jazdy) nie zaznaczono — sprawdź "
                        "kolumnę Uwagi.").format(warn=warn))
        self.q.put(("groups", groups))

    def start_switch(self, groups: list[Group]) -> None:
        if self.blocked or not groups:
            return
        self.stop_event.clear()
        self.running = True
        titles = {g.key: titles_for(g, self.names.get) for g in groups}
        self.run_bg(self._switch_worker, groups, titles, owner=self._switch_win)

    def _switch_worker(self, groups: list[Group], titles: dict[str, dict[str, str]]) -> None:
        if not self._ensure_garmin():
            self.q.put(("garmin",))
            return
        self._update_ftp()
        s = self.settings
        rc = RunConfig(s.processed_dir, s.activity_backup_dir, s.product, s.serial, s.garmin_mode,
                       ftp=lambda e: s.ftp_for(self._source_of(e)), watch_effect=s.switch_watch_effect)
        ok = failed = errors_in_row = 0
        for i, g in enumerate(groups):
            if self.stop_event.is_set():
                self.log(tr("Zatrzymano."))
                break
            label = f"{datetime.fromtimestamp(g.start):%d.%m.%Y %H:%M} " + " + ".join(titles[g.key].values())
            self.log(f"[{i + 1}/{len(groups)}] {label}")
            self.q.put(("sw_status", g.key, tr("wymiana…"), "active"))
            step = lambda t, k=g.key: self.q.put(("sw_status", k, t, "active"))  # noqa: E731
            try:
                try:
                    new_ids = replace_group(g, self.uploader, self.journal, rc, titles[g.key], self.log, step=step)
                except GarminNeedsLogin:
                    if not self._ensure_garmin():
                        raise
                    new_ids = replace_group(g, self.uploader, self.journal, rc, titles[g.key], self.log, step=step)
                # pliki jazd są już w Garmin Connect — główna lista pokaże je jako wysłane
                done = self.journal.get(g.record).get("new_ids") or {}
                for e in g.rides:
                    aid = done.get(ride_key(e))
                    if aid:
                        self.history.mark(e, "sent", ACTIVITY_URL.format(aid))
                self.q.put(("replaced", g.key))
                for nid in new_ids:
                    self.log(tr("  gotowe: {format}").format(format=ACTIVITY_URL.format(nid)))
                ok += 1
                errors_in_row = 0
            except GarminRateLimited as e:
                self.q.put(("sw_status", g.key, tr("limit zapytań — przerwano"), "error"))
                self.log(str(e))
                self.call_main(lambda: messagebox.showwarning("Garmin Connect", str(e), parent=self))
                failed += 1
                break
            except (GarminError, FitError, OSError) as e:
                self.q.put(("sw_status", g.key, tr("błąd — patrz log"), "error"))
                self.log(tr("  błąd: {e}").format(e=e))
                failed += 1
                errors_in_row += 1
            except Exception as e:  # noqa: BLE001
                self.q.put(("sw_status", g.key, tr("błąd — patrz log"), "error"))
                self.log(tr("  nieoczekiwany błąd: {e}").format(e=e))
                self.log(traceback.format_exc(limit=3))
                failed += 1
                errors_in_row += 1
            if errors_in_row >= MAX_ERRORS_IN_ROW:
                self.log(tr("{MAX_ERRORS_IN_ROW} błędy z rzędu — przerywam, żeby nie pogarszać sytuacji.").format(MAX_ERRORS_IN_ROW=MAX_ERRORS_IN_ROW))
                break
            if i < len(groups) - 1 and self.stop_event.wait(s.switch_pause_s):
                self.log(tr("Zatrzymano."))
                break
        self.log(tr("Koniec podmiany: wymieniono {ok}, błędy {failed}. Kopie aktywności: {folder}").format(ok=ok, failed=failed, folder=s.activity_backup_dir))
        self.q.put(("refill",))

    # ------------------------------------------------------------ cofanie
    def _open_undo(self, cls) -> None:
        w = self._undo_win
        if w is not None and w.winfo_exists():
            if isinstance(w, cls):
                w.lift()
                return
            w.destroy()
        self._undo_win = cls(self)

    def on_undo_names(self) -> None:
        self._open_undo(UndoNamesWindow)

    def on_undo_switch(self) -> None:
        if self.journal is None:
            self.journal = Journal(cfg.JOURNAL_PATH)
        self._open_undo(UndoSwitchWindow)

    def start_undo_names(self, items) -> None:
        if self.blocked or not items:
            return
        self.stop_event.clear()
        self.running = True
        self.run_bg(self._undo_names_worker, items, owner=self._undo_win)

    def _undo_names_worker(self, items) -> None:
        """Przywraca dawne nazwy (undo.revert_name) po kolei, z przerwą jak przy zmianie nazw."""
        if not self._ensure_garmin():
            self.q.put(("garmin",))
            return
        self.q.put(("garmin",))
        self.log(tr("Cofanie nazw: {n} aktywności.").format(n=len(items)))
        texts = {RESTORED: tr("przywrócono"), CHANGED: tr("zmieniona ręcznie — pominięto"),
                 ALREADY: tr("już ma dawną nazwę"), MISSING: tr("nie ma w Garminie")}
        counts = dict.fromkeys(list(texts) + ["error"], 0)
        errors_in_row = 0
        try:
            for i, c in enumerate(items):
                if self.stop_event.is_set():
                    self.log(tr("Zatrzymano."))
                    break
                key = str(c.id)
                self.q.put(("undo", key, tr("cofanie…"), ""))
                try:
                    res = revert_name(self.uploader, c)
                    counts[res] += 1
                    errors_in_row = 0
                    if res in (RESTORED, ALREADY):
                        self.rename_log.mark_undone(c.id)
                    if res == RESTORED:
                        self.log(f"  „{c.new}” → „{c.old}”")
                    self.q.put(("undo", key, texts[res], "done" if res in (RESTORED, ALREADY) else "muted"))
                except GarminRateLimited as e:
                    self.q.put(("undo", key, tr("limit zapytań — przerwano"), "error"))
                    self.log(str(e))
                    self.call_main(lambda: messagebox.showwarning("Garmin Connect", str(e), parent=self))
                    counts["error"] += 1
                    break
                except GarminError as e:
                    self.q.put(("undo", key, tr("błąd — patrz log"), "error"))
                    self.log(tr("  błąd ({id}): {e}").format(id=c.id, e=e))
                    counts["error"] += 1
                    errors_in_row += 1
                    if errors_in_row >= MAX_ERRORS_IN_ROW:
                        self.log(tr("{MAX_ERRORS_IN_ROW} błędy z rzędu — przerywam.").format(
                            MAX_ERRORS_IN_ROW=MAX_ERRORS_IN_ROW))
                        break
                if i < len(items) - 1 and self.stop_event.wait(RENAME_PAUSE_S):
                    self.log(tr("Zatrzymano."))
                    break
        finally:
            self.rename_log.flush()
        self.log(tr("Koniec cofania nazw: przywrócono {ok}, pominięto (zmienione ręcznie) {changed}, już miały dawną "
                    "nazwę {already}, brak w Garminie {missing}, błędy {failed}.").format(
            ok=counts[RESTORED], changed=counts[CHANGED], already=counts[ALREADY], missing=counts[MISSING],
            failed=counts["error"]))
        if counts[RESTORED]:              # plan w oknie nazw jest nieaktualny
            self.q.put(("renames", [], tr("Nazwy zmieniły się po cofnięciu — kliknij „Sprawdź”, żeby odświeżyć "
                                          "listę.")))

    def start_undo_switch(self, items) -> None:
        if self.blocked or not items:
            return
        self.stop_event.clear()
        self.running = True
        self.run_bg(self._undo_switch_worker, items, owner=self._undo_win)

    def _undo_switch_worker(self, items) -> None:
        """Cofa podmiany po kolei (undo.undo_switch), z przerwą między jazdami jak przy podmianie."""
        if not self._ensure_garmin():
            self.q.put(("garmin",))
            return
        self.q.put(("garmin",))
        s = self.settings
        out = s.processed_dir
        ok = failed = errors_in_row = 0
        for i, c in enumerate(items):
            if self.stop_event.is_set():
                self.log(tr("Zatrzymano."))
                break
            when = f"{datetime.fromtimestamp(c.start):%d.%m.%Y %H:%M}" if c.start else c.key
            self.log(tr("[{i}/{n}] Cofanie podmiany: {when}").format(i=i + 1, n=len(items), when=when))
            self.q.put(("undo", c.key, tr("cofanie…"), ""))
            step = lambda t, k=c.key: self.q.put(("undo", k, t, ""))  # noqa: E731
            try:
                try:
                    ids = undo_switch(c, self.uploader, self.journal, out, self.log, step=step)
                except GarminNeedsLogin:
                    if not self._ensure_garmin():
                        raise
                    ids = undo_switch(c, self.uploader, self.journal, out, self.log, step=step)
                for k in c.new_ids:              # pliki Zwifta nie są już w Garmin Connect
                    self.history.mark_undone(k)
                for nid in ids:
                    self.log(tr("  gotowe: {format}").format(format=ACTIVITY_URL.format(nid)))
                self.q.put(("undo", c.key, tr("Cofnięto"), "done"))
                ok += 1
                errors_in_row = 0
            except GarminRateLimited as e:
                self.q.put(("undo", c.key, tr("limit zapytań — przerwano"), "error"))
                self.log(str(e))
                self.call_main(lambda: messagebox.showwarning("Garmin Connect", str(e), parent=self))
                failed += 1
                break
            except Exception as e:  # noqa: BLE001 — błąd jednej jazdy nie przerywa reszty
                self.q.put(("undo", c.key, tr("błąd — patrz log"), "error"))
                self.log(tr("  błąd: {e}").format(e=e))
                failed += 1
                errors_in_row += 1
            if errors_in_row >= MAX_ERRORS_IN_ROW:
                self.log(tr("{MAX_ERRORS_IN_ROW} błędy z rzędu — przerywam, żeby nie pogarszać sytuacji.").format(
                    MAX_ERRORS_IN_ROW=MAX_ERRORS_IN_ROW))
                break
            if i < len(items) - 1 and self.stop_event.wait(s.switch_pause_s):
                self.log(tr("Zatrzymano."))
                break
        self.log(tr("Koniec cofania podmian: cofnięto {ok}, błędy {failed}.").format(ok=ok, failed=failed))
        if ok:                               # analiza w oknie podmiany jest nieaktualna
            self.q.put(("groups", []))
        self.q.put(("refill",))

    # --------------------------------------------------------- ustawienia
    def _source_key(self) -> tuple:
        """Skąd są treningi — po zmianie w Ustawieniach lista wczytuje się od nowa."""
        s = self.settings
        return s.fit_source, s.source_dirs(), s.feed_days if s.from_feed else None, s.other_feed_days

    def on_settings(self) -> None:
        old_source, old_theme, old_lang = self._source_key(), self.settings.theme, self.settings.language
        dlg = SettingsDialog(self, self.settings)
        if dlg.saved and dlg.restart and self._restart():
            return
        if dlg.saved:
            if self.settings.theme != old_theme:
                self.log(tr("Motyw: {theme} — zmieni się po ponownym uruchomieniu aplikacji (zamknij okno, a potem "
                            "prawy klik na ikonie w zasobniku → Zakończ).").format(
                    theme=theme.theme_labels().get(self.settings.theme, "")))
            if self.settings.language != old_lang:
                self.log(tr("Język: {lang} — zmieni się po ponownym uruchomieniu aplikacji (zamknij okno, a potem "
                            "prawy klik na ikonie w zasobniku → Zakończ).").format(
                    lang=i18n.language_labels().get(self.settings.language, "")))
            self.settings = cfg.Settings.load()
            self.rename_log.set_copy(self.settings.names_backup_path)
            self.var_send.set(self.settings.send_to_garmin)
            self._update_device_label()
            self._apply_auto()
            self.log(tr("Zapisano ustawienia. Podpis urządzenia: Garmin {name_of} (ID {product}). Automatyczne "
                        "wysyłanie: ").format(name_of=devices.name_of(self.settings.product), product=self.settings.product)
                     + (tr("włączone, co {auto_interval_min} min.").format(auto_interval_min=self.settings.auto_interval_min) if self.settings.auto_send
                        else tr("wyłączone.")) + tr(" Automatyczne nazwy ze Stravy: ")
                     + (tr("włączone, co {auto_names_interval_min} min (ostatnie {auto_names_days} dni).").format(auto_names_interval_min=self.settings.auto_names_interval_min, auto_names_days=self.settings.auto_names_days) if self.settings.auto_strava_names
                        else tr("wyłączone.")))
            if self._source_key() != old_source:
                self.settings.zwift_full_sync_at = 0.0     # nowy folder — nazwy z całego feedu
                self.settings.save()
                self.run_bg(self._refresh_worker)


def _redirect_output_if_frozen() -> None:
    """W spakowanym .exe nie ma konsoli — komunikaty i błędy trafiają do app.log."""
    if getattr(sys, "frozen", False) and (sys.stdout is None or sys.stderr is None):
        try:
            cfg.APP_DIR.mkdir(parents=True, exist_ok=True)
            log = open(cfg.APP_DIR / "app.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115
        except OSError:
            log = open(os.devnull, "w")  # noqa: SIM115
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def _move_old_data() -> bool:
    """Dane sprzed zmiany nazwy aplikacji (migrate.py). False — trzeba zakończyć, komunikat już był."""
    if not migrate.needed():
        return True
    try:
        i18n.set_language(json.loads((migrate.OLD_APP_DIR / "config.json").read_text(encoding="utf-8"))["language"])
    except (OSError, ValueError, KeyError, TypeError):
        i18n.set_language(cfg.Settings().language)
    if background.old_version_running():
        error = tr("Działa jeszcze stara wersja (Zwift2Garmin). Zamknij ją — także ikonę przy zegarze — i uruchom "
                   "Trainers2Connect ponownie.")
    else:
        try:
            migrate.run()
            return True
        except (OSError, ValueError) as e:
            error = tr("Nie udało się przenieść ustawień ze starej wersji:\n{e}\n\nNic nie zostało usunięte. Zamknij "
                       "programy korzystające z folderu {folder} i spróbuj ponownie.").format(
                e=e, folder=migrate.OLD_APP_DIR)
    root = tk.Tk()
    root.withdraw()
    messagebox.showwarning("Trainers2Connect", error, parent=root)
    root.destroy()
    return False


def main() -> None:
    if mywhoosh_login.LOGIN_ARG in sys.argv[1:]:      # osobny proces z oknem logowania, bez głównego okna
        _redirect_output_if_frozen()
        i18n.set_language(cfg.Settings.load().language)
        sys.exit(mywhoosh_login.run(cfg.MYWHOOSH_TOKENS))
    restarting = background.RESTART_ARG in sys.argv[1:]
    instance = background.SingleInstance(wait_s=background.RESTART_WAIT_S if restarting else 0.0)
    if not instance.first:
        instance.wake_first()     # aplikacja już działa (np. w zasobniku) — pokaż jej okno
        return
    if not _move_old_data():
        return
    _redirect_output_if_frozen()
    try:
        background.migrate_autostart()
    except OSError:
        pass                      # autostart można włączyć ponownie w Ustawieniach
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        # własny identyfikator, żeby pasek zadań pokazywał ikonę aplikacji, a nie Pythona
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(background.APP_ID)
    except Exception:  # noqa: BLE001
        pass
    App(start_hidden=background.TRAY_ARG in sys.argv[1:], instance=instance).mainloop()


if __name__ == "__main__":
    main()
