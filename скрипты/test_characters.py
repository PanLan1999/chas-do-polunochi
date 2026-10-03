#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка проверки листов: ловит ли validate_characters.py лишние очки.

    python скрипты/test_characters.py
    python скрипты/test_characters.py -v      # показать текст замечаний

Решение 0100: лимит 250 — стартовый, очки, выданные ГМ за игру, идут
сверх него через поле earned_points. Решение 0101: лист с другим стартовым
бюджетом (флешбэк) пишет его в start_points и называет решение в
start_points_decision. Тест берёт живые листы Мосола — взрослого и
молодого, — подкладывает валидатору порченые копии и требует, чтобы о каждой
он сказал на нужном уровне, а о честной промолчал.

Листы на диске не трогаются: копии пишутся во временную папку. Поле
points_total в копиях убрано, чтобы S0 «заявлено X, посчитано Y» не
срабатывал вместо проверки лимита и не прятал её отказ.
"""
import copy, importlib.util, sys, tempfile
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
VERBOSE = "-v" in sys.argv

spec = importlib.util.spec_from_file_location(
    "validate_characters", ROOT / "скрипты" / "validate_characters.py")
vc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vc)


def sheet(name):
    s = yaml.safe_load((ROOT / "персонажи" / name).read_text(encoding="utf-8"))
    s.pop("points_total", None)
    return s


ADULT = sheet("mosol.yaml")            # 250 + 1 заработанное
YOUNG = sheet("mosol-molodoy.yaml")    # 125 по решению 0101


def run(sheet):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "sheet.yaml"
        p.write_text(yaml.safe_dump(sheet, allow_unicode=True), encoding="utf-8")
        _, total, out = vc.check(p)
    return total, out


def limit_notes(out):
    """Замечания про лимит очков — остальные (навыки, хром) тест не судит.
    Справка «стартовый бюджет N по решению» сюда не попадает: у честного
    листа флешбэка она есть всегда."""
    keys = ("лимит", "earned_points", "заработанных", "start_points")
    return [(s, m) for s, m in out if any(k in m for k in keys)]


def spoil(base, fn):
    s = copy.deepcopy(base)
    fn(s)
    return s


# имя, какой лист, как испортить, какого замечания ждём (None — молчания)
CASES = [
    ("честный лист: 250 + 1 заработанное",
     ADULT, lambda s: None, None),
    ("очко за игру не записано",
     ADULT, lambda s: s.pop("earned_points", None), "S0"),
    ("потрачено больше заработанного",
     ADULT, lambda s: s["advantages"].append({"name": "подлог", "points": 1}), "S0"),
    ("отрицательные заработанные",
     ADULT, lambda s: s.__setitem__("earned_points", -1), "S0"),
    ("дробные заработанные",
     ADULT, lambda s: s.__setitem__("earned_points", 1.5), "S0"),
    ("стартовых меньше 250",
     ADULT, lambda s: s["advantages"].pop(), "S0"),
    ("заработано больше, чем потрачено — копить можно",
     ADULT, lambda s: s.__setitem__("earned_points", 3), "S3"),
    # --- решение 0101, лист флешбэка на 125
    ("флешбэк: честный лист на 125 по решению 0101",
     YOUNG, lambda s: None, None),
    ("флешбэк: решение не названо",
     YOUNG, lambda s: s.pop("start_points_decision", None), "S0"),
    ("флешбэк: решение-призрак 9999",
     YOUNG, lambda s: s.__setitem__("start_points_decision", "9999"), "S0"),
    ("флешбэк: номер решения числом, а не строкой",
     YOUNG, lambda s: s.__setitem__("start_points_decision", 101), "S0"),
    ("флешбэк: бюджет стёрт — лист считается по 250",
     YOUNG, lambda s: s.pop("start_points", None), "S0"),
    ("флешбэк: очко сверх 125",
     YOUNG, lambda s: s["advantages"].append({"name": "подлог", "points": 1}), "S0"),
    ("флешбэк: бюджет строкой",
     YOUNG, lambda s: s.__setitem__("start_points", "125"), "S0"),
]

fail = 0
for name, base, fn, want in CASES:
    total, out = run(spoil(base, fn))
    notes = limit_notes(out)
    got = sorted({s for s, _ in notes})
    if want is None:
        ok = not notes
    else:
        ok = want in got and not (want == "S3" and "S0" in got)
    mark = "ловит " if want else "молчит"
    print(f"  [{mark if ok else 'ПРОПУСК'}] {name:<48} сумма {total}, замечания {got or '—'}")
    if VERBOSE:
        for s, m in notes:
            print(f"        [{s}] {m}")
    if not ok:
        fail += 1

print(f"подлогов: {len(CASES)}, мимо: {fail}")
sys.exit(1 if fail else 0)
