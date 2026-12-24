"""Nazwa i opisy tras dla scalonego treningu na Stravie (logika bez okna — do testów).

Scalony trening trafia na Stravę przez Garmin Connect: po chwili, z domyślną nazwą i bez opisu. Zwift wpisuje w opisie każdej
jazdy nazwę trasy, więc opisy pojedynczych jazd odczytujemy zaraz po scaleniu (potem można je usunąć), a wpisujemy, gdy scalony
trening pojawi się na Stravie. Czeka na to wpis w strava_merged.json, więc zamknięcie aplikacji niczego nie gubi.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from files import write_text
from strava_api import StravaAct, StravaClient

SAME_S = 120                  # ta sama jazda: początek i koniec różnią się najwyżej o tyle
GIVE_UP_S = 24 * 3600         # tyle czekamy, aż scalony trening pojawi się na Stravie

ACTIVITY_URL = "https://www.strava.com/activities/{}"
WAIT, DONE, HAS_TEXT = "wait", "done", "has_text"      # wyniki apply()

Span = tuple[float, float]


@dataclass
class Pending:
    start: float
    end: float
    name: str
    text: str                                          # opisy pojedynczych jazd, po jednym w wierszu
    singles: list[str] = field(default_factory=list)   # ich ID na Stravie — tych nigdy nie zmieniamy
    added: float = 0.0


def _distance(a: StravaAct, s: Span) -> float:
    return max(abs(a.start - s[0]), abs(a.start + a.elapsed_s - s[1]))


def find_singles(acts: list[StravaAct], rides: list[Span], merged: Span) -> list[StravaAct]:
    """Pojedyncze jazdy na Stravie, w kolejności jazd. Scalony trening zaczyna się razem z pierwszą z nich, a po krótkiej ostatniej
    jeździe kończy niewiele później, więc aktywność należy do tego czasu, który pasuje najlepiej."""
    out: dict[int, StravaAct] = {}
    for a in acts:
        n = min(range(len(rides) + 1), key=lambda i: _distance(a, [*rides, merged][i]))
        if n < len(rides) and _distance(a, rides[n]) <= SAME_S and (n not in out or _distance(a, rides[n]) < _distance(out[n], rides[n])):
            out[n] = a
    return [out[n] for n in sorted(out)]


def prepare(client: StravaClient, rides: list[Span], merged: Span, name: str, now: float | None = None) -> Pending:
    """Odczytuje opisy pojedynczych jazd. Niczego na Stravie nie zmienia."""
    singles = find_singles(client.activities(merged[0] - 3600, merged[1] + 3600), rides, merged)
    texts = [str(client.activity(a.id).get("description") or "").strip() for a in singles]
    return Pending(*merged, name, "\n".join(dict.fromkeys(t for t in texts if t)), [a.id for a in singles],
                   time.time() if now is None else now)


def apply(client: StravaClient, p: Pending) -> tuple[str, str]:
    """Wpisuje nazwę i opisy w scalonym treningu: (wynik, ID). Treningu, który ma już opis, nie zmienia — ktoś go uzupełnił."""
    found = [a for a in client.activities(p.start - 3600, p.end + 3600)
             if a.id not in p.singles and _distance(a, (p.start, p.end)) <= SAME_S]
    if not found:
        return WAIT, ""
    a = min(found, key=lambda x: _distance(x, (p.start, p.end)))
    if str(client.activity(a.id).get("description") or "").strip():
        return HAS_TEXT, a.id
    changes = {}
    if p.name and p.name != a.name:
        changes["name"] = p.name
    if p.text:
        changes["description"] = p.text
    if changes:
        client.update(a.id, changes)
    return DONE, a.id


class PendingStore:
    """Scalone treningi, które czekają na nazwę i opis na Stravie (strava_merged.json)."""

    def __init__(self, path: Path):
        self.path, self.lock = path, threading.Lock()
        try:
            self.items = [Pending(**p) for p in json.loads(path.read_text(encoding="utf-8"))]
        except (OSError, ValueError, TypeError):
            self.items = []

    def _change(self, fn: Callable[[list[Pending]], list[Pending]]) -> None:
        with self.lock:
            self.items = fn(self.items)
            write_text(self.path, json.dumps([asdict(p) for p in self.items], indent=1, ensure_ascii=False))

    def add(self, p: Pending) -> None:
        """Ten sam trening scalony ponownie zastępuje swój wcześniejszy wpis."""
        self._change(lambda items: [x for x in items if (x.start, x.end) != (p.start, p.end)] + [p])

    def remove(self, p: Pending) -> None:
        self._change(lambda items: [x for x in items if x is not p])
