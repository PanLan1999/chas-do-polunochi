#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка гранат из данные/grenades.yaml.

    python скрипты/validate_grenades.py

Файл генерируется скриптом derive_grenades.py, поэтому проверка здесь —
не за автором, а за разбором книг. Она ловит то, что молча ломается при
смене вёрстки PDF: пропавшие калибры, съеденные заголовки, потерянные
множители цены.

Главная проверка — **связность**: под каждый корпус должна существовать
боевая часть его калибра. Если корпус на 64 мм есть, а фугасной начинки
на 64 мм нет, значит разбор потерял строку таблицы, и граната, которую
игрок держит в руках, не имеет урона.
"""
import re, sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
DATA = yaml.safe_load((ROOT / "данные" / "grenades.yaml").read_text(encoding="utf-8"))
BODIES = DATA.get("bodies", {})
WARHEADS = DATA.get("warheads", {})
# Готовые изделия ТУ5-8 убраны решением 0086 — секции больше нет.
HIST = DATA.get("historical", {})
TL = DATA.get("meta", {}).get("campaign_tl", 10)

# Урон в GURPS записывается кубиками, множителем или словом. У дымовой и
# зажигательной гранаты урона нет вовсе: у первой в графе стоит радиус
# «(7 yd.)», у второй — просто «Special». Это книжные значения, а не пропуск.
DMG_OK = re.compile(r"(\d+d|spec\.|special|HT-\d|ST \d+|\d+[- ]?yard|"
                    r"\(\d+(?:\.\d+)? ?yd)", re.I)

problems = []


def bad(sev, key, msg):
    problems.append((sev, key, msg))


if not BODIES:
    bad("S0", "<корпуса>", "нет ни одного корпуса — разбор книг сломался")
if not WARHEADS:
    bad("S0", "<боевые части>", "нет ни одной боевой части — разбор сломался")

for key, b in BODIES.items():
    for f in ("name", "tl", "caliber_mm", "weight", "cost", "st", "bulk"):
        if b.get(f) in (None, ""):
            bad("S0", key, f"нет поля {f}")
    if b.get("weight", 0) <= 0:
        bad("S1", key, f"вес {b.get('weight')} — не бывает")
    if b.get("tl", 0) > TL + 1:
        bad("S2", key, f"ТУ{b['tl']} выше ТУ кампании+1")

for key, w in WARHEADS.items():
    if not w.get("damage"):
        bad("S0", key, "нет ни одного значения урона")
        continue
    for cal, d in w["damage"].items():
        if not DMG_OK.search(str(d)):
            bad("S1", key, f"урон '{d}' при {cal} мм не разбирается")
    if w.get("cost_multiplier") in (None, 0):
        bad("S1", key, "нет множителя цены")
    if w.get("lc") is not None and not 0 <= w["lc"] <= 4:
        bad("S1", key, f"LC={w['lc']} вне диапазона 0-4")
    if not w.get("source"):
        bad("S0", key, "нет источника")

# --- связность: под каждый корпус есть чем стрелять
for bkey, b in BODIES.items():
    cal = b.get("caliber_mm")
    have = [k for k, w in WARHEADS.items()
            if cal in w.get("damage", {}) or float(cal) in w.get("damage", {})]
    if not have:
        bad("S0", bkey, f"под калибр {cal:g} мм нет ни одной боевой части — "
                        f"граната без урона")
    elif len(have) < 3:
        bad("S2", bkey, f"под калибр {cal:g} мм всего {len(have)} боевых частей "
                        f"— похоже, разбор потерял таблицы")

LAUNCHERS = DATA.get("launchers", {})
ROUNDS = DATA.get("launcher_rounds", {})
MINES = DATA.get("mines", {})

for key, g in LAUNCHERS.items():
    for f in ("name", "tl", "dmg", "weight", "cost"):
        if g.get(f) in (None, ""):
            bad("S1", key, f"нет поля {f}")
    if g.get("lc") is not None and not 0 <= g["lc"] <= 4:
        bad("S1", key, f"LC={g['lc']} вне диапазона 0-4")
    r = g.get("range")
    if isinstance(r, list) and len(r) == 2 and r[0] >= r[1]:
        bad("S1", key, f"1/2D {r[0]:g} не меньше Max {r[1]:g}")

for name, r in ROUNDS.items():
    for f in ("caliber_mm", "wps", "cps", "tl"):
        if r.get(f) in (None, ""):
            bad("S1", name, f"нет поля {f}")
    if (r.get("wps") or 0) <= 0 or (r.get("cps") or 0) <= 0:
        bad("S1", name, "вес или цена выстрела не положительны")
    # связность в другую сторону: выстрел без боевой части своего калибра
    # бесполезен — стрелять есть чем, а попадать нечем
    cal = r.get("caliber_mm")
    if cal is not None and not any(
            cal in w.get("damage", {}) or float(cal) in w.get("damage", {})
            for w in WARHEADS.values()):
        bad("S0", name, f"под калибр {cal:g} мм нет ни одной боевой части — "
                        f"выстрел без урона")

for key, m in MINES.items():
    for f in ("name", "tl", "dmg", "weight", "cost"):
        if m.get(f) in (None, ""):
            bad("S1", key, f"нет поля {f}")
    d = str(m.get("dmg", ""))
    # у липучки урона своего нет: он приходит от 25-мм боевой части
    if d and not DMG_OK.search(d) and not m.get("caliber_mm"):
        bad("S1", key, f"урон '{d}' не разбирается и калибр не указан")
    if m.get("caliber_mm") and not any(
            m["caliber_mm"] in w.get("damage", {})
            for w in WARHEADS.values()):
        bad("S1", key, f"мина ссылается на калибр {m['caliber_mm']:g} мм, "
                       f"которого нет ни в одной боевой части")

for key, g in HIST.items():
    for f in ("name", "tl", "dmg", "weight", "cost", "lc"):
        if g.get(f) in (None, ""):
            bad("S1", key, f"нет поля {f}")
    if g.get("dmg") and not DMG_OK.search(str(g["dmg"])):
        bad("S1", key, f"урон '{g['dmg']}' не разбирается")

order = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}
problems.sort(key=lambda p: (order.get(p[0], 9), p[1]))
for sev, key, msg in problems:
    print(f"[{sev}] {key}: {msg}")

at_tl = sum(1 for w in WARHEADS.values() if (w.get("tl") or 99) <= TL)
print(f"\nпроверено: корпусов {len(BODIES)}, боевых частей {len(WARHEADS)} "
      f"(доступно на ТУ{TL}: {at_tl}), готовых изделий {len(HIST)}")
print(f"           гранатомётов {len(LAUNCHERS)}, выстрелов {len(ROUNDS)}, "
      f"мин {len(MINES)}")
print(f"сочетаний корпус x начинка: {len(BODIES) * at_tl} на ТУ{TL}")
print(f"замечаний: {len(problems)}  "
      f"(S0: {sum(1 for p in problems if p[0]=='S0')}, "
      f"S1: {sum(1 for p in problems if p[0]=='S1')}, "
      f"S2: {sum(1 for p in problems if p[0]=='S2')})")
sys.exit(1 if any(p[0] == "S0" for p in problems) else 0)
