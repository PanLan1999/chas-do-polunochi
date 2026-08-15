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

# Хром 2.0, решение 0037. Множители и веса — источник истины в
# данные/implants.yaml (meta.chrome_classes, meta.category_mind_weight);
# здесь читаются оттуда, чтобы правка YAML не требовала правки скрипта.
_IMPL = yaml.safe_load((ROOT / "данные" / "implants.yaml").read_text(encoding="utf-8"))
CLASS_LOAD = {k: v["load_mult"] for k, v in _IMPL["meta"]["chrome_classes"].items()}
MIND_WEIGHT = dict(_IMPL["meta"]["category_mind_weight"])
# Бонус иммика к Телесному порогу по классу препарата (§7.1 правила).
IMMIK_THRESHOLD = {0: 0, 1: 5, 2: 10, 3: 20, 4: 30}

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

    # Хром 2.0 (решения 0008, 0033, 0037). Два фронта, и у каждого своя
    # Нагрузка. ТЕЛЕСНАЯ множится на класс хрома: качество сборки решает,
    # как железо приживается. РАЗУМНАЯ взвешивается по категории: с ума
    # сводит то, что лезет в голову. Порог тоже двойной — Телесный держит
    # отторжение и поднимается иммиком, Разумный держит дрейф Диссонанса
    # и не поднимается ничем.
    ch = c.get("chrome", {})
    if ch:
        implants = ch.get("implants") or []
        will = s.get("will", a["iq"])

        # --- сырая Нагрузка и обе производные, по списку имплантов
        load_raw = sum(i.get("points", 0) for i in implants)
        load_body = load_mind = 0.0
        for i in implants:
            pts = i.get("points", 0)
            cls = i.get("class", "стандартный")
            cat = i.get("category")
            if cls not in CLASS_LOAD:
                out.append(("S0", f"имплант {i.get('id')}: класс «{cls}» "
                                  f"не из {sorted(CLASS_LOAD)}"))
                continue
            if cat not in MIND_WEIGHT:
                out.append(("S0", f"имплант {i.get('id')}: категория «{cat}» "
                                  f"не из {sorted(MIND_WEIGHT)}"))
                continue
            load_body += pts * CLASS_LOAD[cls]
            load_mind += pts * MIND_WEIGHT[cat]
        load_body = math.ceil(load_body)
        load_mind = math.ceil(load_mind)

        immik = ch.get("immik_class", 0)
        if immik not in IMMIK_THRESHOLD:
            out.append(("S0", f"класс иммика {immik} не из {sorted(IMMIK_THRESHOLD)}"))
            immik = 0
        body_thr = a["ht"] * 4 + IMMIK_THRESHOLD[immik]
        mind_thr = will * 4
        body_exc = max(0, load_body - body_thr)
        mind_exc = max(0, load_mind - mind_thr)

        checks = [
            ("сырая Нагрузка",       ch.get("load_raw"),        load_raw),
            ("Телесная Нагрузка",    ch.get("load_body"),       load_body),
            ("Разумная Нагрузка",    ch.get("load_mind"),       load_mind),
            ("Телесный порог",       ch.get("body_threshold"),  body_thr),
            ("Разумный порог",       ch.get("mind_threshold"),  mind_thr),
            ("Телесное превышение",  ch.get("body_excess"),     body_exc),
            ("Разумное превышение",  ch.get("mind_excess"),     mind_exc),
            ("Тир",                  ch.get("tier"),            math.ceil(body_exc / 25)),
            ("Дрейф",                ch.get("drift"),           math.ceil(mind_exc / 25)),
            ("Диссонанс на старте",  ch.get("dissonance_start"), math.ceil(mind_exc / 5)),
        ]
        for label, got, exp in checks:
            if got is not None and got != exp:
                out.append(("S1", f"{label}: на листе {got}, по формуле {exp}"))

        # Отменённое поле: единая Нагрузка больше не существует (решение 0037).
        if ch.get("load") is not None:
            out.append(("S0", "поле chrome.load отменено решением 0037 — "
                              "нужны load_raw, load_body, load_mind"))

        # Категория с наибольшей СЫРОЙ Нагрузкой задаёт дугу распада (§2):
        # дуга про то, чего в тебе больше, а не про то, что сильнее давит.
        cats = ch.get("by_category") or {}
        if cats:
            if sum(cats.values()) != load_raw:
                out.append(("S0", f"Нагрузка по категориям {sum(cats.values())} "
                                  f"≠ сырой {load_raw}"))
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
