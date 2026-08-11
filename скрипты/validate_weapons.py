#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка статблоков оружия из данные/weapons.yaml.

Урон сверяется с кривыми, выведенными из таблиц Ultra-Tech скриптом
скрипты/derive_curve.py — они лежат в данные/curve_guns.yaml.
Прежний плоский порог «урон на фунт больше 6» отменён: он браковал
собственный Holdout Pistol из Ultra-Tech (7.0 урона на фунт). См. решение 0004.
"""
import re, sys, statistics
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml\n"
             "(на Ubuntu/Debian добавь --break-system-packages)")

ROOT = Path(__file__).resolve().parent.parent
DATA = yaml.safe_load((ROOT / "данные" / "weapons.yaml").read_text(encoding="utf-8"))
W = DATA["weapons"]

CURVE_FILE = ROOT / "данные" / "curve_guns.yaml"
CURVES = {}
if CURVE_FILE.exists():
    CURVES = (yaml.safe_load(CURVE_FILE.read_text(encoding="utf-8")) or {}).get("curves", {})

# множитель кампании: во сколько раз местные стволы горячее книжных.
# 1.0 — держим книжный уровень. Меняется только через запись в решения/.
CAMPAIGN_FACTOR = DATA.get("meta", {}).get("damage_factor", 1.0)

# класс оружия из YAML -> какая кривая применяется
CLASS_MAP = {"pistol": "pistol", "smg": "pistol",
             "rifle": "rifle", "shotgun": None, "lmg": "rifle",
             # ручная пушка держится в руках, но по энергии это винтовка:
             # калибр перестаёт предсказывать урон, работает вес. Решение 0005.
             "hand_cannon": "rifle"}

problems = []
def bad(sev, wid, msg):
    problems.append((sev, wid, msg))

DMG_RE = re.compile(r"^(\d+)d([+-]\d+)?(\(\d+(\.\d+)?\))?\s+(pi--|pi-|pi\+\+|pi\+|pi|cut|imp|cr|burn|tbb)$")

def dmg_avg(d):
    m = DMG_RE.match(d)
    if not m:
        return None
    dice = int(m.group(1)); mod = int(m.group(2) or 0)
    return dice * 3.5 + mod

REQUIRED = ["id","name","tl","dmg","acc","range","weight","rof","shots","st","bulk","rcl","cost","lc"]

for w in W:
    wid = w.get("id", "<без id>")

    for f in REQUIRED:
        if f not in w:
            bad("S0", wid, f"нет обязательного поля {f}")

    if not DMG_RE.match(w.get("dmg","")):
        bad("S1", wid, f"урон '{w.get('dmg')}' не разбирается — проверь формат")

    if not 0 <= w.get("lc", -1) <= 4:
        bad("S1", wid, f"LC={w.get('lc')} вне диапазона 0-4")

    if w.get("rcl", 0) < 1:
        bad("S1", wid, f"Rcl={w.get('rcl')} — минимум 1")

    if w.get("tl", 0) > DATA["meta"]["campaign_tl"] + 1:
        bad("S2", wid, f"ТУ{w['tl']} выше ТУ кампании+1")

    r = w.get("range")
    if isinstance(r, list) and len(r) == 2 and r[0] >= r[1]:
        bad("S1", wid, f"1/2D {r[0]} не меньше Max {r[1]}")

    # урон против кривой Ultra-Tech
    a = dmg_avg(w.get("dmg", ""))
    cls = CLASS_MAP.get(w.get("class", ""), None)
    curve = CURVES.get(cls) if cls else None
    if a and curve:
        x = w.get("caliber_mm") if curve["predictor"] == "caliber" else w.get("weight", [0])[0]
        if x:
            pred = curve["a"] * x ** curve["b"] * CAMPAIGN_FACTOR
            ratio = a / pred
            tol = curve["tolerance"]
            if ratio > tol or ratio < 1 / tol:
                what = "калибре" if curve["predictor"] == "caliber" else "весе"
                bad("S1", wid,
                    f"урон {a:.1f} при {what} {x} — кривая Ultra-Tech даёт {pred:.1f} "
                    f"({ratio:.2f}x при допуске {tol:.2f}x)")

# разброс урона внутри одного калибра
by_cal = {}
for w in W:
    c = w.get("caliber_mm")
    a = dmg_avg(w.get("dmg",""))
    if c and a:
        by_cal.setdefault(c, []).append((w["id"], a))
for cal, items in by_cal.items():
    if len(items) < 2:
        continue
    lo = min(items, key=lambda x: x[1]); hi = max(items, key=lambda x: x[1])
    if hi[1] / lo[1] > 1.5:
        bad("S1", f"калибр {cal}мм",
            f"разброс урона {lo[1]:.1f} ({lo[0]}) … {hi[1]:.1f} ({hi[0]}) — "
            f"в {hi[1]/lo[1]:.1f} раза, нужно обоснование в тексте")

order = {"S0":0,"S1":1,"S2":2,"S3":3}
problems.sort(key=lambda p: order.get(p[0], 9))
for sev, wid, msg in problems:
    print(f"[{sev}] {wid}: {msg}")
print(f"\nпроверено стволов: {len(W)}, замечаний: {len(problems)}")
sys.exit(1 if any(p[0] == "S0" for p in problems) else 0)
