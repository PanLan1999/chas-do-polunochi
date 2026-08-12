#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генерирует таблицы гранат из данные/grenades.yaml.

    python скрипты/render_grenades.py

Три таблицы, три маркера:

    <!-- GRENADES:bodies -->      корпуса
    <!-- GRENADES:warheads -->    боевые части
    <!-- GRENADES:historical -->  готовые изделия ТУ5-8

Колонки боевых частей — 25, 40 и 64 мм: ровно те калибры, под которые
есть корпуса. Остальные (10, 15, 18.5, 100) существуют для подствольников
и миномётов, в руку их не возьмёшь.
"""
import sys, re, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = yaml.safe_load((ROOT / "данные" / "grenades.yaml").read_text(encoding="utf-8"))
TARGET = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "правила/01-oruzhie.md")

HAND_CALIBERS = (25, 40, 64)


# Запись урона остаётся книжной («8d cr ex [2d]» — это термины GURPS, они
# и в русском тексте пишутся так же), а прозаические довески переводятся.
# Переводить их в данных нельзя: данные — это то, что написано в книге.
PHRASES = [
    (r"(\d+)-square-yard swarm", r"рой на \1 кв. ярдов"),
    (r"\bsquare-yard swarm\b", "рой на квадратный ярд"),
    (r"\bper additional layer\b", "за каждый следующий слой"),
    # «40-yard radius» -> «радиус 40 ярдов»: порядок слов, а не подстановка
    (r"(\d+(?:\.\d+)?)[- ]yards? radius", r"радиус \1 ярдов"),
    (r"\byards?\b", "ярдов"),
    (r"\bradius\b", "радиус"),
    (r"\blinked\b", "связанный"),
    (r"\bspec\.", "особый"),
    (r"\(face\)", "(в лицо)"),
    (r"\bper ST\b", "по силе броска"),
]


def yard_word(n):
    """Ярд, ярда, ярдов — иначе в таблице стоит «радиус 1 ярдов»."""
    try:
        v = float(n)
    except ValueError:
        return "ярдов"
    if v != int(v):
        return "ярда"
    v = int(v) % 100
    if 11 <= v <= 14:
        return "ярдов"
    return {1: "ярд", 2: "ярда", 3: "ярда", 4: "ярда"}.get(v % 10, "ярдов")


def ru(s):
    s = str(s)
    for pat, rep in PHRASES:
        s = re.sub(pat, rep, s)
    # число и слово согласуются после всех подстановок разом
    s = re.sub(r"(\d+(?:\.\d+)?)\s+ярдов",
               lambda m: f"{m.group(1)} {yard_word(m.group(1))}", s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s+кв\. ярдов",
               lambda m: f"{m.group(1)} кв. {yard_word(m.group(1))}", s)
    return s


def money(v):
    return f"${v:,g}".replace(",", " ")


def bodies_table():
    out = ["| ТУ | Корпус | Калибр | Вес | Цена корпуса | ST | Bulk | Дальность |",
           "|---|---|---|---|---|---|---|---|"]
    for b in sorted(DATA["bodies"].values(), key=lambda x: -x["caliber_mm"]):
        out.append(f"| {b['tl']} | {b['name']} | {b['caliber_mm']:g} мм | "
                   f"{b['weight']:g} | {money(b['cost'])} | {b['st']} | "
                   f"{b['bulk']} | {ru(b['range'])} |")
    return "\n".join(out)


def warheads_table():
    head = "| ТУ | Боевая часть | " + " | ".join(f"{c} мм" for c in HAND_CALIBERS) \
           + " | Цена | LC |"
    out = [head, "|---|---|" + "---|" * (len(HAND_CALIBERS) + 2)]
    for w in sorted(DATA["warheads"].values(),
                    key=lambda x: (x["tl"] or 99, x["name"])):
        cells = []
        for c in HAND_CALIBERS:
            d = w["damage"].get(c) or w["damage"].get(float(c))
            cells.append(ru(d) if d else "—")
        mult = w["cost_multiplier"]
        price = "обычная" if mult == 1 else f"x{mult}"
        bonus = " ⁺" if w.get("tl10_bonus") else ""
        lc = w["lc"] if w["lc"] is not None else "—"
        out.append(f"| {w['tl'] or '—'} | {w['name']}{bonus} | "
                   + " | ".join(cells) + f" | {price} | {lc} |")
    return "\n".join(out)


def historical_table():
    out = ["| ТУ | Граната | Урон | Вес | Запал | Bulk | Цена | LC |",
           "|---|---|---|---|---|---|---|---|"]
    for g in sorted(DATA["historical"].values(), key=lambda x: (x["tl"], x["name"])):
        out.append(f"| {g['tl']} | {g['name']} | {ru(g['dmg'])} | {g['weight']:g} | "
                   f"{g['fuse']} | {g['bulk']} | {money(g['cost'])} | {g['lc']} |")
    return "\n".join(out)


TABLES = {"bodies": bodies_table, "warheads": warheads_table,
          "historical": historical_table}

txt = TARGET.read_text(encoding="utf-8")
BLOCK = re.compile(r"<!-- GRENADES:([a-z_]+) -->.*?<!-- GRENADES:END -->", re.S)
found = set()


def sub(m):
    key = m.group(1)
    found.add(key)
    fn = TABLES.get(key)
    if not fn:
        return (f"<!-- GRENADES:{key} -->\n"
                f"*(нет таблицы с ключом {key})*\n<!-- GRENADES:END -->")
    return f"<!-- GRENADES:{key} -->\n{fn()}\n<!-- GRENADES:END -->"


new = BLOCK.sub(sub, txt)
if not found:
    print(f"в {TARGET} нет ни одного маркера <!-- GRENADES:ключ -->")
    print("доступные ключи:", ", ".join(TABLES))
    sys.exit(1)
TARGET.write_text(new, encoding="utf-8")
print(f"обновлено таблиц: {len(found)} в {TARGET.name}")
for k in sorted(found):
    n = len(DATA.get(k, {}))
    print(f"   {k:12} {n} записей")
