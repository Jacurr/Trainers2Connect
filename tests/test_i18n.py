"""Tłumaczenie angielskie: każdy tekst w tr("…") ma wpis w i18n_en.EN z tymi samymi polami {…},
a angielska Pomoc ma ten sam układ co polska."""

import ast
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import i18n  # noqa: E402
from i18n_en import EN  # noqa: E402

FIELDS = re.compile(r"(?<!\{)\{([^{}]*)\}(?!\})")


def tr_literals() -> dict[str, str]:
    out = {}
    for p in sorted(ROOT.glob("*.py")):
        if p.name.startswith("i18n"):
            continue
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "tr" and n.args \
                    and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                out.setdefault(n.args[0].value, f"{p.name}:{n.lineno}")
    return out


class CatalogTest(unittest.TestCase):
    def test_every_text_translated(self):
        missing = {t: w for t, w in tr_literals().items() if t not in EN}
        self.assertEqual(missing, {}, "teksty bez tłumaczenia w i18n_en.py")

    def test_no_polish_text_outside_tr(self):
        """Polski tekst wpisany wprost zostałby po polsku także w angielskiej wersji."""
        polish = re.compile("[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")
        # stałe tłumaczone przy użyciu (test_constants_translated), nazwy folderów i dziennik błędów
        skipped = {"i18n.py", "i18n_en.py", "help_text.py", "help_text_en.py", "devices.py", "theme.py", "ui_common.py",
                   "settings.py", "mywhoosh_login.py"}
        found = []
        for p in sorted(ROOT.glob("*.py")):
            if p.name in skipped:
                continue
            tree = ast.parse(p.read_text(encoding="utf-8"))
            ok = set()
            for n in ast.walk(tree):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "tr":
                    ok |= {id(c) for c in ast.walk(n)}
                elif isinstance(n, ast.Expr):                                   # opisy funkcji i klas
                    ok.add(id(n.value))
                elif isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) \
                        and n.targets[0].id in ("ZWIFT_WORLDS", "SPORT_NAMES", "KINDS"):
                    ok |= {id(c) for c in ast.walk(n)}
                elif isinstance(n, ast.FunctionDef) and p.name == "fit_signature.py" and n.name == "main":
                    ok |= {id(c) for c in ast.walk(n)}                          # narzędzie wiersza poleceń
            found += [f"{p.name}:{n.lineno} {n.value!r}" for n in ast.walk(tree)
                      if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in ok
                      and polish.search(n.value)]
        self.assertEqual(found, [])

    def test_constants_translated(self):
        import devices
        import dialogs
        import fit_signature
        import theme
        import ui_common
        consts = (list(dialogs.FeedbackDialog.KINDS) + list(theme.THEMES.values())
                  + list(ui_common.STATE_TEXT.values()) + [devices.CUSTOM, i18n.LANGUAGES["system"]]
                  + [d[0] for d in devices.DEVICES] + [w[0] for w in fit_signature.ZWIFT_WORLDS])
        self.assertEqual([c for c in consts if c not in EN], [])

    def test_same_fields(self):
        bad = [(pl, en) for pl, en in EN.items() if sorted(FIELDS.findall(pl)) != sorted(FIELDS.findall(en))]
        self.assertEqual(bad, [])

    def test_tr_switches_language(self):
        try:
            i18n.set_language("en")
            self.assertEqual(i18n.tr("Ustawienia"), "Settings")
            self.assertEqual(i18n.tr("tekst spoza słownika"), "tekst spoza słownika")
            i18n.set_language("pl")
            self.assertEqual(i18n.tr("Ustawienia"), "Ustawienia")
        finally:
            i18n.set_language("pl")


class HelpTest(unittest.TestCase):
    def test_english_help_matches_polish(self):
        from help_text import HELP
        from help_text_en import HELP_EN
        self.assertEqual([len(p) for _, p in HELP], [len(p) for _, p in HELP_EN])
        for (_, pl), (_, en) in zip(HELP, HELP_EN):
            self.assertEqual([x.startswith("• ") for x in pl], [x.startswith("• ") for x in en])


if __name__ == "__main__":
    unittest.main()
