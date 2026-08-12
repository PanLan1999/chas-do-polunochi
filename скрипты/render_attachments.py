#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генерирует таблицы обвесов из данные/attachments.yaml.

    python скрипты/render_attachments.py

Каждая таблица вставляется между своими маркерами:

    <!-- ATTACH:sight -->
    <!-- ATTACH:END -->

Ключ — категория из YAML. Проза между таблицами не трогается.
Руками таблицы не править — перезапишутся.
"""
import sys, re, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = yaml.safe_load((ROOT / "данные" / "attachments.yaml").read_text(encoding="utf-8"))
TARGET = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "правила/01-oruzhie.md")

ITEMS = DATA["attachments"]
CATS = DATA["categories"]

HEAD = "| ТУ | Обвес | Что даёт | Вес | Цена | LC |"
SEP = "|---|---|---|---|---|---|"


def money(v):
    return f"${v:,}".replace(",", " ")


def price(it):
    """Цена бывает трёх видов: за штуку, за ступень и за фунт оружия."""
    if "cost" in it:
        return money(it["cost"])
    if "cost_per_acc" in it:
        return f"{money(it['cost_per_acc'])} за +1 Acc"
    if "cost_per_step" in it:
        return f"{money(it['cost_per_step'])} за −1 слышимости"
    if "cost_per_lb" in it:
        base = f"{money(it['cost_base'])} + " if it.get("cost_base") else ""
        return f"{base}{money(it['cost_per_lb'])} за фунт ствола"
    if "cost_percent_of_weapon" in it:
        mn = it.get("cost_min")
        tail = f", не меньше {money(mn)}" if mn else ""
        return f"+{it['cost_percent_of_weapon']}% цены ствола{tail}"
    if "cost_base" in it:
        return money(it["cost_base"])
    return "—"


def weight(it):
    if "weight_per_lb" in it:
        return f"{it['weight_per_lb']:g} фнт на фунт ствола"
    w = it.get("weight")
    if w in (None, 0):
        return "—"
    return f"{w:g}"


def clean(s):
    """Многострочный текст YAML в одну строку таблицы."""
    return " ".join(str(s).split())


def table(rows):
    out = [HEAD, SEP]
    for key, it in sorted(rows, key=lambda kv: (kv[1].get("tl", 0),
                                                kv[1].get("name", ""))):
        mark = " ⚙" if it.get("homerule") else ""
        out.append(f"| {it.get('tl', '')} | {it['name']}{mark} | "
                   f"{clean(it.get('effect', ''))} | {weight(it)} | "
                   f"{price(it)} | {it.get('lc', '')} |")
    return "\n".join(out)


groups = {}
for key, it in ITEMS.items():
    groups.setdefault(it.get("category", "прочее"), []).append((key, it))

txt = TARGET.read_text(encoding="utf-8")
BLOCK = re.compile(r"<!-- ATTACH:([a-z_]+) -->.*?<!-- ATTACH:END -->", re.S)

found = set()


def sub(m):
    key = m.group(1)
    found.add(key)
    rows = groups.get(key)
    if not rows:
        return (f"<!-- ATTACH:{key} -->\n"
                f"*(в данные/attachments.yaml нет обвесов категории {key})*\n"
                f"<!-- ATTACH:END -->")
    return f"<!-- ATTACH:{key} -->\n{table(rows)}\n<!-- ATTACH:END -->"


new = BLOCK.sub(sub, txt)
if not found:
    print(f"в {TARGET} нет ни одного маркера <!-- ATTACH:категория -->")
    print("доступные ключи:", ", ".join(sorted(groups)))
    sys.exit(1)

TARGET.write_text(new, encoding="utf-8")
print(f"обновлено таблиц: {len(found)} в {TARGET.name}")
for k in sorted(found):
    print(f"   {k:12} {CATS.get(k, k):24} {len(groups.get(k, []))} позиций")
missing = set(groups) - found
if missing:
    print("\nбез маркера в тексте (не попадут в документ):")
    for k in sorted(missing):
        print(f"   {k:12} {CATS.get(k, k):24} {len(groups[k])} позиций")
