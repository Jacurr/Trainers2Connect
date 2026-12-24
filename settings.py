"""Ustawienia aplikacji: %USERPROFILE%\\.trainers2connect\\config.json"""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path

from files import write_text
from fit_signature import DEFAULT_PRODUCT, DEFAULT_SERIAL

APP_NAME = "Trainers2Connect"
APP_DIR = Path.home() / ".trainers2connect"      # dane ze starego .zwift2garmin przenosi migrate.py
CONFIG_PATH = APP_DIR / "config.json"
GARMIN_TOKENS = APP_DIR / "garmin_tokens.json"
HISTORY_PATH = APP_DIR / "history.json"
CACHE_PATH = APP_DIR / "summary_cache.json"
NAMES_PATH = APP_DIR / "names.json"
ZWIFT_NAMES_PATH = APP_DIR / "zwift_names.json"
ZWIFT_TOKENS = APP_DIR / "zwift_tokens.json"
STRAVA_TOKENS = APP_DIR / "strava_tokens.json"
STRAVA_MERGED = APP_DIR / "strava_merged.json"   # scalone treningi czekające na nazwę i opis na Stravie
MYWHOOSH_TOKENS = APP_DIR / "mywhoosh_tokens.json"
OTHER_SOURCES = ("mywhoosh",)                    # źródła poza Zwiftem; pola ustawień: <klucz>_on, _since, _dir
RENAMES_PATH = APP_DIR / "renames.json"
JOURNAL_PATH = APP_DIR / "journal.json"          # dziennik podmian aktywności
# Zwift2GarminSwitcher — z niego przejmujemy dziennik podmian; jego kopie nadal służą do cofania
SWITCHER_DIR = Path.home() / ".zwift2garminswitcher"
SWITCHER_JOURNAL = SWITCHER_DIR / "journal.json"
# podfoldery folderu na przetworzone pliki i kopie zapasowe (stałe — niezależne od języka aplikacji)
PROCESSED_SUBDIR = "Przetworzone pliki"
ACTIVITY_BACKUP_SUBDIR = "Kopie aktywności"
NAMES_BACKUP_SUBDIR = "Kopie nazw"


def documents_dir() -> Path:
    """Folder Dokumenty (także gdy jest przekierowany do OneDrive)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            value, _ = winreg.QueryValueEx(k, "Personal")
        p = Path(os.path.expandvars(value))
        if p.is_dir():
            return p
    except OSError:
        pass
    return Path.home() / "Documents"


def default_activities_dir() -> str:
    """Nowy adres plików Zwifta (od kwietnia 2026): AppData\\Local\\Zwift\\Activities."""
    local = os.environ.get("LOCALAPPDATA")
    return str((Path(local) if local else Path.home() / "AppData" / "Local") / "Zwift" / "Activities")


def default_old_activities_dir() -> str:
    """Stary adres plików Zwifta: Dokumenty\\Zwift\\Activities. Windows potrafi wskazywać Dokumenty
    w OneDrive, którego już nie ma — wtedy szukamy w zwykłych folderach użytkownika."""
    home = Path.home()
    docs = [documents_dir(), home / "Documents", home / "Dokumenty",
            home / "OneDrive" / "Documents", home / "OneDrive" / "Dokumenty"]
    found = [p for d in docs if (p := d / "Zwift" / "Activities").is_dir()]
    return str(found[0] if found else docs[0] / "Zwift" / "Activities")


def zwift_activity_dirs() -> list[Path]:
    """Istniejące foldery plików Zwifta: nowy (od 2026) i stary (Dokumenty)."""
    return [p for p in (Path(default_activities_dir()), Path(default_old_activities_dir())) if p.is_dir()]


def _only_old_exists() -> bool:
    return not Path(default_activities_dir()).is_dir() and Path(default_old_activities_dir()).is_dir()


def _switcher_setting(key: str):
    try:
        return json.loads((SWITCHER_DIR / "config.json").read_text(encoding="utf-8")).get(key)
    except (OSError, ValueError, AttributeError):
        return None


def old_backup_dirs() -> list[Path]:
    """Dawne foldery kopii aktywności (Zwift2GarminSwitcher i „Kopie z Garmina”). Także po przeniesieniu
    Dokumentów, np. z OneDrive — dziennik podmian ma wtedy nieaktualne ścieżki."""
    home = Path.home()
    docs = [documents_dir(), home / "Documents", home / "Dokumenty",
            home / "OneDrive" / "Documents", home / "OneDrive" / "Dokumenty"]
    own = _switcher_setting("backup_dir")
    return ([Path(own)] if own else []) + [d / app / "Kopie z Garmina" for d in docs
                                           for app in ("Zwift2GarminSwitcher", "Zwift2Garmin", APP_NAME)]


def import_switcher_journal() -> bool:
    """Pierwsze użycie podmiany: kopia dziennika z Zwift2GarminSwitcher (żeby nie ruszać
    już podmienionych jazd). Zwraca True, jeśli skopiowano."""
    if JOURNAL_PATH.exists() or not SWITCHER_JOURNAL.exists():
        return False
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SWITCHER_JOURNAL, JOURNAL_PATH)
        return True
    except OSError:
        return False


def default_feed_dir() -> str:
    """Folder na pliki .fit pobrane z feedu Zwifta."""
    return str(documents_dir() / APP_NAME / "Feed Zwifta")


def default_mywhoosh_dir() -> str:
    """Folder na pliki .fit pobrane z konta MyWhoosh."""
    return str(documents_dir() / APP_NAME / "Feed MyWhoosh")


def same_path(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


@dataclass
class Settings:
    fit_source: str = "folder"    # skąd pliki .fit Zwift: "folder" (dysk) albo "feed" (pobierane z konta Zwift)
    activities_dir: str = field(default_factory=default_activities_dir)           # nowy adres
    old_activities_dir: str = field(default_factory=default_old_activities_dir)   # stary adres
    use_activities_dir: bool = field(default_factory=lambda: not _only_old_exists())
    use_old_activities_dir: bool = field(default_factory=_only_old_exists)
    feed_dir: str = field(default_factory=default_feed_dir)
    feed_days: int = 30           # z ilu ostatnich dni pobierać pliki .fit z feedu
    # MyWhoosh: pobierane z konta obok treningów Zwift; _on włącza zalogowanie, wyłącza wylogowanie
    mywhoosh_on: bool = False
    mywhoosh_since: float = 0.0   # kiedy włączono — automat nie wysyła starszych jazd (czas uniksowy)
    mywhoosh_email: str = ""
    mywhoosh_dir: str = field(default_factory=default_mywhoosh_dir)
    other_feed_days: int = 30     # z ilu ostatnich dni pobierać treningi MyWhoosh
    # folder główny na przetworzone pliki i kopie zapasowe — podfoldery niżej (processed_dir…)
    output_dir: str = field(default_factory=lambda: str(documents_dir() / APP_NAME))
    product: int = DEFAULT_PRODUCT
    serial: int = DEFAULT_SERIAL
    # FTP w watach — aplikacja liczy z niego TSS i IF (power_stats.py); 0 — nie liczy
    ftp_auto: bool = True         # z profilu Zwift / MyWhoosh; False — własne, z pola ftp
    ftp: int = 0
    ftp_zwift: int = 0            # ostatnio pobrane z profilu (0 — nie pobrano)
    ftp_mywhoosh: int = 0
    send_to_garmin: bool = True
    garmin_mode: str = "import"   # "import" albo "upload"
    garmin_email: str = ""
    zwift_email: str = ""
    show_short: bool = False      # pokazuj krótkie / puste pliki (< 2 min)
    show_zwift: bool = True       # filtr listy: które źródła pokazywać
    show_mywhoosh: bool = True
    list_from: str = ""           # okres listy ustawiony ręcznie (RRRR-MM-DD); pusty — ostatnie 30 dni
    list_to: str = ""             # pusty — do dzisiaj
    show_log: bool = False        # dziennik pod listą rozwinięty
    auto_send: bool = False       # automatycznie wysyłaj nowe treningi (praca w tle)
    auto_interval_min: int = 5    # co ile minut sprawdzać folder
    auto_since: float = 0.0       # wysyłaj tylko pliki zapisane po włączeniu opcji (czas uniksowy)
    strava_client_id: str = ""    # własna aplikacja API Stravy (strava.com/settings/api)
    strava_client_secret: str = ""
    zwift_full_sync_at: float = 0.0   # kiedy pobrano cały feed Zwifta (0 — jeszcze nie; potem 30 dni)
    theme: str = "system"             # motyw: system / dark / light (stosowany przy uruchomieniu)
    auto_strava_names: bool = False   # w tle: nazwy ze Stravy dla nowych aktywności w Garmin Connect
    names_include_zwift: bool = True  # nazwy ze Stravy także dla treningów Zwift (False — zostają bez zmian)
    language: str = "system"          # język: system / pl / en (stosowany przy uruchomieniu)
    auto_names_interval_min: int = 30
    auto_names_days: int = 3          # ile ostatnich dni sprawdzać (nazwa na Stravie bywa zmieniana później)
    switch_pause_s: int = 8       # przerwa między podmianami (limit zapytań Garmina)
    switch_watch: bool = False    # podmiana: dołącz do jazdy dane z nagrania zegarka (watch_merge.py)
    switch_watch_effect: bool = False   # …razem z jego efektem treningowym i obciążeniem (False — liczy je Garmin)

    @property
    def from_feed(self) -> bool:
        return self.fit_source == "feed"

    @property
    def processed_dir(self) -> Path:
        """Pliki .fit z podpisem Garmina."""
        return Path(self.output_dir) / PROCESSED_SUBDIR

    @property
    def activity_backup_dir(self) -> Path:
        """Kopie aktywności usuwanych z Garmin Connect przy podmianie."""
        return Path(self.output_dir) / ACTIVITY_BACKUP_SUBDIR

    @property
    def names_backup_path(self) -> Path:
        """Kopia renames.json — dawne nazwy aktywności zmienionych w Garmin Connect."""
        return Path(self.output_dir) / NAMES_BACKUP_SUBDIR / RENAMES_PATH.name

    def ftp_for(self, source: str | None) -> int:
        """FTP dla jazdy ze źródła „zwift” albo „mywhoosh” (None — inny plik); gdy jej platforma go nie podała — z drugiej."""
        if not self.ftp_auto:
            return self.ftp
        own = self.ftp_mywhoosh if source == "mywhoosh" else self.ftp_zwift
        return own or self.ftp_zwift or self.ftp_mywhoosh

    def backup_search_dirs(self) -> list[Path]:
        """Gdzie szukać kopii aktywności, której nie ma pod ścieżką z dziennika podmian."""
        return [self.activity_backup_dir, Path(self.output_dir) / "Kopie z Garmina", *old_backup_dirs()]

    def make_output_dirs(self) -> None:
        for p in (self.processed_dir, self.activity_backup_dir, self.names_backup_path.parent):
            p.mkdir(parents=True, exist_ok=True)

    def source_dirs(self) -> list[Path]:
        """Foldery, z których aplikacja czyta treningi: Zwift oraz włączone MyWhoosh."""
        return self.zwift_dirs() + [Path(getattr(self, f"{k}_dir")) for k in OTHER_SOURCES if getattr(self, f"{k}_on")]

    def zwift_dirs(self) -> list[Path]:
        """Zaznaczone foldery Zwifta albo folder plików z feedu Zwifta."""
        if self.from_feed:
            return [Path(self.feed_dir)]
        dirs = [Path(d) for d, on in ((self.activities_dir, self.use_activities_dir),
                                      (self.old_activities_dir, self.use_old_activities_dir)) if on and d]
        return dirs[:1] if len(dirs) == 2 and same_path(*dirs) else dirs

    @classmethod
    def load(cls) -> "Settings":
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        if not isinstance(data, dict):
            return cls()
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        if "use_activities_dir" not in known:     # ustawienia sprzed dwóch folderów: był jeden, dowolny
            old = known.get("activities_dir")
            use_old = bool(old) and same_path(Path(old), Path(default_old_activities_dir()))
            if use_old:
                known["activities_dir"] = default_activities_dir()
            known["use_activities_dir"], known["use_old_activities_dir"] = not use_old, use_old
        return cls(**known)

    def save(self) -> None:
        write_text(CONFIG_PATH, json.dumps(asdict(self), indent=2, ensure_ascii=False))
