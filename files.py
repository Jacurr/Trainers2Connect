"""Zapis plików aplikacji (ustawienia, historia, nazwy, logowania) odporny na przerwanie.

Zwykły zapis najpierw czyści plik, więc zamknięcie systemu w złej chwili zostawiało go uciętego, a taki plik aplikacja
czyta jak pusty (historia wysyłek znikała). Tutaj stary plik zostaje, dopóki nowy nie jest w całości na dysku.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

REPLACE_TRIES = 5
_LOCK = threading.Lock()      # okno i wątek w tle zapisują te same pliki


def write_text(path: Path, text: str, encoding: str = "utf-8") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with _LOCK:
        with open(tmp, "w", encoding=encoding) as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        for left in reversed(range(REPLACE_TRIES)):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:       # antywirus albo OneDrive właśnie czyta plik
                if not left:
                    raise
                time.sleep(0.1)
