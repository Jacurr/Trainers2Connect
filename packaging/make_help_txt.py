"""Zapisuje treść okna „Pomoc” do Pomoc.txt i angielską do Help.txt
(UTF-8 z BOM — poprawne znaki w Notatniku).

Użycie:  python packaging/make_help_txt.py   (build.ps1 robi to automatycznie)
"""

import re
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import __version__  # noqa: E402
from help_text import HELP  # noqa: E402
from help_text_en import HELP_EN  # noqa: E402

WIDTH = 100


def render(help_: list[tuple[str, list[str]]] = HELP, title_word: str = "Pomoc") -> str:
    title = f"Trainers2Connect {__version__} — {title_word}"
    out = [title, "=" * len(title), ""]
    for head, paras in help_:
        out += [head, "-" * len(head)]
        for p in paras:
            if p.startswith("• "):
                out += textwrap.wrap(p, WIDTH, initial_indent="  ", subsequent_indent="    ")
            elif p.startswith("\t"):           # wiersz pod punktem
                out += textwrap.wrap(p.strip(), WIDTH, initial_indent="    ", subsequent_indent="      ")
            else:
                out += textwrap.wrap(p, WIDTH) + [""]
        if out[-1] != "":
            out.append("")
        out.append("")
    return re.sub(r"\n{3,}", "\n\n", "\r\n".join(out).replace("\r\n", "\n")).strip().replace("\n", "\r\n") + "\r\n"


if __name__ == "__main__":
    for name, help_, word in (("Pomoc.txt", HELP, "Pomoc"), ("Help.txt", HELP_EN, "Help")):
        dest = ROOT / name
        dest.write_text(render(help_, word), encoding="utf-8-sig", newline="")
        print(f"Zapisano {dest}")
