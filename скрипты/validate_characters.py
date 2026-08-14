#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка листов персонажей: персонажи/*.yaml

Лимиты кампании: 250 очков, недостатки до −50, причуды до 5 штук (−5).
Стоимости атрибутов и навыков — по Basic Set, GURPS 4e.
Скрипт не заглядывает в книги: он проверяет арифметику, а не существование
трейтов. Существование проверяет отдельная задача через books_index.
"""
import math, sys
from pathlib import Path
try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml\n"
             "(на Ubuntu/Debian добавь --break-system-packages)")

ROOT = Path(__file__).resolve().parent.parent
LIMIT_POINTS, LIMIT_DISAD, LIMIT_QUIRKS = 250, -50, 5

ATTR_COST = {"st": 10, "dx": 20, "iq": 20, "ht": 10}
SEC_COST  = {"hp": 2, "fp": 3, "will": 5, "per": 5, "move": 5}   # speed отдельно
# базовые уровни навыка при 1/2/4 очках, по сложности
DIFF_BASE = {"E": 0, "A": -1, "H": -2, "VH": -3}

def skill_cost(rel, diff):
    """Сколько очков стоит навык на уровне attr+rel при данной сложности."""
    steps = rel - DIFF_BASE[diff]          # 0 → 1 очко, 1 → 2, 2 → 4, дальше +4
    if steps < 0:  return 0
    if steps == 0: return 1
    if steps == 1: return 2
    return 4 * (steps - 1)

def check(path):
    c = yaml.safe_load(path.read_text(encoding="utf-8"))
    name = c.get("name", path.stem)
    out, total = [], 0

    a = c["attributes"]
    for k, base in (("st",10), ("dx",10), ("iq",10), ("ht",10)):
        total += (a[k] - base) * ATTR_COST[k]

    s = c.get("secondary", {})
    total += (s.get("hp",   a["st"]) - a["st"]) * SEC_COST["hp"]
    total += (s.get("fp",   a["ht"]) - a["ht"]) * SEC_COST["fp"]
    total += (s.get("will", a["iq"]) - a["iq"]) * SEC_COST["will"]
    total += (s.get("per",  a["iq"]) - a["iq"]) * SEC_COST["per"]

    base_speed = (a["dx"] + a["ht"]) / 4
    speed = s.get("basic_speed", base_speed)
    total += round((speed - base_speed) / 0.25) * 5
    base_move = int(speed)
    total += (s.get("basic_move", base_move) - base_move) * SEC_COST["move"]

    adv  = sum(x["points"] for x in c.get("advantages", []))
    disad= sum(x["points"] for x in c.get("disadvantages", []))
    quirks = c.get("quirks", [])
    qpts = sum(x["points"] for x in quirks) if quirks and isinstance(quirks[0], dict) else -len(quirks)
    skills = 0
    for sk in c.get("skills", []):
        if "points" in sk:
            skills += sk["points"]
            attr = a[sk["attr"].lower()] if "attr" in sk else None
            if attr is not None and "level" in sk:
                exp = skill_cost(sk["level"] - attr, sk["difficulty"])
                if exp != sk["points"]:
                    out.append(("S1", f"навык «{sk['name']}»: уровень {sk['level']} при "
                                      f"{sk['attr'].upper()} {attr} и сложности {sk['difficulty']} "
                                      f"стоит {exp}, на листе {sk['points']}"))
    tech = sum(x["points"] for x in c.get("techniques", []))
    total += adv + disad + qpts + skills + tech

    claimed = c.get("points_total")
    if claimed is not None and claimed != total:
        out.append(("S0", f"заявлено {claimed} очков, посчитано {total}"))
    if total != LIMIT_POINTS:
        out.append(("S0", f"сумма {total} ≠ лимит кампании {LIMIT_POINTS} "
                          f"(разница {total - LIMIT_POINTS:+d})"))
    if disad < LIMIT_DISAD:
        out.append(("S0", f"недостатки {disad} превышают лимит {LIMIT_DISAD}"))
    if len(quirks) > LIMIT_QUIRKS:
        out.append(("S0", f"причуд {len(quirks)}, лимит {LIMIT_QUIRKS}"))
    if qpts < -LIMIT_QUIRKS:
        out.append(("S0", f"причуды дают {qpts}, лимит −{LIMIT_QUIRKS}"))

    # Хром 2.0 (решения 0008, 0033). Порог расколот на два: Телесный держит
    # отторжение, Разумный — дрейф Диссонанса. Старая единая формула
    # (HT + Воля) × 2 заводила Волю в бросок отторжения, то есть сила
    # характера защищала от иммунного ответа.
    ch = c.get("chrome", {})
    if ch:
        load = ch.get("load")
        will = s.get("will", a["iq"])
        body_thr = a["ht"] * 4
        mind_thr = will * 4
        body_exc = max(0, load - body_thr)
        mind_exc = max(0, load - mind_thr)
        tier = math.ceil(body_exc / 25)
        for label, got, exp in (
                ("Телесный порог",  ch.get("body_threshold"),  body_thr),
                ("Разумный порог",  ch.get("mind_threshold"),  mind_thr),
                ("Телесное превышение", ch.get("body_excess"), body_exc),
                ("Разумное превышение", ch.get("mind_excess"), mind_exc),
                ("Тир",             ch.get("tier"),            tier),
                ("Диссонанс на старте", ch.get("dissonance_start"),
                 math.ceil(mind_exc / 5))):
            if got is not None and got != exp:
                out.append(("S1", f"{label}: на листе {got}, по формуле {exp}"))

        # Категория с наибольшей Нагрузкой задаёт дугу распада (§2).
        cats = ch.get("by_category") or {}
        if cats:
            if sum(cats.values()) != load:
                out.append(("S0", f"Нагрузка по категориям {sum(cats.values())} "
                                  f"≠ заявленной {load}"))
            top = max(cats.values())
            dom = [k for k, v in cats.items() if v == top]
            got = ch.get("dominant")
            if got is not None and got not in dom:
                out.append(("S1", f"доминанта: на листе «{got}», "
                                  f"по Нагрузке {dom}"))
    return name, total, out

files = sorted((ROOT / "персонажи").glob("*.yaml"))
if not files:
    print("нет листов в персонажи/*.yaml — пока нечего проверять")
    sys.exit(0)

fail = 0
for f in files:
    name, total, problems = check(f)
    print(f"\n--- {name} ({f.name}): {total} очков")
    for sev, msg in problems:
        print(f"  [{sev}] {msg}")
        if sev == "S0": fail += 1
    if not problems:
        print("  всё сходится")
sys.exit(1 if fail else 0)
