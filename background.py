"""Praca w tle (Windows): jedna kopia aplikacji, ikona w zasobniku, uruchamianie z Windows."""

from __future__ import annotations

import ctypes
import re
import subprocess
import sys
import time
from pathlib import Path
from i18n import tr

APP_ID = "Trainers2Connect"          # autostart, blokada drugiej kopii, pasek zadań
OLD_APP_ID = "Zwift2Garmin"          # to samo sprzed zmiany nazwy aplikacji
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
TRAY_ARG = "--tray"
RESTART_ARG = "--restart"
RESTART_WAIT_S = 20.0

_k32 = ctypes.windll.kernel32 if sys.platform == "win32" else None
ERROR_ALREADY_EXISTS = 183


class SingleInstance:
    """Pierwsza kopia trzyma muteks; kolejna budzi ją zdarzeniem „pokaż okno” i kończy pracę."""

    def __init__(self, wait_s: float = 0.0) -> None:
        """wait_s > 0 (ponowne uruchomienie): poczekaj, aż poprzednia kopia się zamknie."""
        self.first = True
        self._mutex = self._event = None
        if not _k32:
            return
        _k32.CreateMutexW.restype = ctypes.c_void_p
        _k32.CreateEventW.restype = ctypes.c_void_p
        deadline = time.monotonic() + wait_s
        while True:
            self._mutex = _k32.CreateMutexW(None, False, f"Local\\{APP_ID}_instance")
            self.first = _k32.GetLastError() != ERROR_ALREADY_EXISTS
            if self.first or time.monotonic() >= deadline:
                break
            # nasz uchwyt też trzyma muteks przy życiu — zamknij go przed kolejną próbą
            _k32.CloseHandle(ctypes.c_void_p(self._mutex))
            time.sleep(0.2)
        self._event = _k32.CreateEventW(None, False, False, f"Local\\{APP_ID}_show")

    def wake_first(self) -> None:
        if self._event:
            _k32.SetEvent(ctypes.c_void_p(self._event))

    def show_requested(self) -> bool:
        return bool(self._event) and _k32.WaitForSingleObject(ctypes.c_void_p(self._event), 0) == 0


def old_version_running() -> bool:
    """Działa wersja sprzed zmiany nazwy — nie wolno wtedy przenosić jej danych."""
    if not _k32:
        return False
    _k32.OpenMutexW.restype = ctypes.c_void_p
    h = _k32.OpenMutexW(0x00100000, False, f"Local\\{OLD_APP_ID}_instance")     # SYNCHRONIZE
    if h:
        _k32.CloseHandle(ctypes.c_void_p(h))
    return bool(h)


# ------------------------------------------------------------------ zasobnik
class Tray:
    """Ikona w zasobniku (pystray). Bez biblioteki — po prostu nie ma ikony."""

    def __init__(self, icon_path: Path, title: str, on_show, on_check, on_quit) -> None:
        self.icon = None
        try:
            import pystray
            from PIL import Image
        except ImportError:
            return
        image = Image.open(icon_path) if icon_path.exists() else Image.new("RGB", (64, 64), "#4cc2ff")
        menu = pystray.Menu(
            pystray.MenuItem(tr("Pokaż okno"), lambda: on_show(), default=True),
            pystray.MenuItem(tr("Sprawdź nowe treningi teraz"), lambda: on_check()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(tr("Zakończ"), lambda: on_quit()),
        )
        self.icon = pystray.Icon(APP_ID, image, title, menu)
        self.icon.run_detached()

    @property
    def available(self) -> bool:
        return self.icon is not None

    def notify(self, message: str, title: str = "Trainers2Connect") -> None:
        if self.icon is not None:
            try:
                self.icon.notify(message, title)
            except Exception:  # noqa: BLE001 — powiadomienie to dodatek
                pass

    def set_title(self, title: str) -> None:
        if self.icon is not None:
            self.icon.title = title[:120]

    def stop(self) -> None:
        if self.icon is not None:
            try:
                self.icon.stop()
            except Exception:  # noqa: BLE001
                pass
            self.icon = None


# ---------------------------------------------------------------- autostart
def launch_command() -> str:
    """Polecenie uruchamiające aplikację od razu w zasobniku."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" {TRAY_ARG}'
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    script = Path(__file__).resolve().with_name("app.py")
    return f'"{pyw if pyw.exists() else exe}" "{script}" {TRAY_ARG}'


def spawn_restart() -> bool:
    """Uruchamia nową kopię, która poczeka, aż ta się zamknie (muteks jednej kopii)."""
    if getattr(sys, "frozen", False):
        args = [sys.executable, RESTART_ARG]
    else:
        exe = Path(sys.executable)
        pyw = exe.with_name("pythonw.exe")
        args = [str(pyw if pyw.exists() else exe), str(Path(__file__).resolve().with_name("app.py")), RESTART_ARG]
    try:
        subprocess.Popen(args, close_fds=True,  # noqa: S603 (własny program)
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
                         | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        return True
    except OSError:
        return False


APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"


def autostart_command(name: str = APP_ID) -> str | None:
    """Polecenie zapisane w autostarcie Windows (None — autostart wyłączony)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return str(winreg.QueryValueEx(k, name)[0])
    except OSError:
        return None


def autostart_enabled() -> bool:
    return autostart_command() is not None


def command_target(command: str) -> Path | None:
    """Co uruchamia autostart: exe (wersja instalowana/przenośna) albo app.py (wersja źródłowa)."""
    parts = [a or b for a, b in re.findall(r'"([^"]*)"|(\S+)', command)]
    if not parts:
        return None
    exe = Path(parts[0])
    if exe.name.lower() in ("python.exe", "pythonw.exe") and len(parts) > 1 and parts[1].lower().endswith(".py"):
        return Path(parts[1])
    return exe


def autostart_is_this_copy() -> bool | None:
    """True — autostart uruchamia tę kopię; False — inną (np. instalowaną zamiast przenośnej);
    None — autostart wyłączony."""
    cmd = autostart_command()
    if cmd is None:
        return None
    mine, theirs = command_target(launch_command()), command_target(cmd)
    try:
        return bool(mine and theirs and mine.resolve() == theirs.resolve())
    except OSError:
        return False


def autostart_blocked_by_windows(name: str = APP_ID) -> bool:
    """Windows (Ustawienia → Aplikacje → Uruchamianie) wyłączył wpis — wtedy pierwszy bajt
    wartości w StartupApproved\\Run jest nieparzysty (0x03), włączony to 0x02."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED_KEY) as k:
            data = winreg.QueryValueEx(k, name)[0]
        return isinstance(data, (bytes, bytearray)) and len(data) > 0 and data[0] & 1 == 1
    except OSError:
        return False


def repair_autostart() -> bool:
    """Autostart wskazuje plik, którego już nie ma (przeniesiony albo usunięty folder, np. wersji
    przenośnej) → przepisz na tę kopię. Wpisu wskazującego inną istniejącą kopię nie ruszamy."""
    cmd = autostart_command()
    if cmd is None:
        return False
    target = command_target(cmd)
    if target is not None and target.exists():
        return False
    try:
        set_autostart(True)
        return True
    except OSError:
        return False


def migrate_autostart() -> None:
    """Wpis autostartu sprzed zmiany nazwy → nowy wpis. Stary program (Zwift2Garmin.exe) zastępuje ta kopia."""
    import winreg
    old = autostart_command(OLD_APP_ID)
    if old is None:
        return
    if autostart_command() is None and not autostart_blocked_by_windows(OLD_APP_ID):
        target = command_target(old)
        keep = target is not None and target.name.lower() != f"{OLD_APP_ID}.exe".lower() and target.exists()
        set_autostart(True, old if keep else None)
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        winreg.DeleteValue(k, OLD_APP_ID)


def set_autostart(enabled: bool, command: str | None = None) -> None:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            winreg.SetValueEx(k, APP_ID, 0, winreg.REG_SZ, command or launch_command())
        else:
            try:
                winreg.DeleteValue(k, APP_ID)
            except FileNotFoundError:
                pass
