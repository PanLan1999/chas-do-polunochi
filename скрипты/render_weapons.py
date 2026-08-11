#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генерирует markdown-таблицу оружия из данные/weapons.yaml.
Вставляет её между маркерами <!-- WEAPONS:START --> и <!-- WEAPONS:END -->
в указанном файле. Руками таблицу не править — она перезапишется."""
import sys, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
data = yaml.safe_load((ROOT / "данные" / "weapons.yaml").read_text(encoding="utf-8"))
target = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "правила/01-oruzhie.md")

HEAD = "| ТУ | Оружие | Урон | Acc | Дальность | Вес | RoF | Выстр. | ST | Bulk | Rcl | Цена | LC |"
SEP  = "|---|---|---|---|---|---|---|---|---|---|---|---|---|"

rows = [HEAD, SEP]
for w in sorted(data["weapons"], key=lambda x: (x.get("class",""), x["name"])):
    rng = "/".join(str(x) for x in w["range"])
    wt  = "/".join(str(x) for x in w["weight"])
    rows.append(f"| {w['tl']} | {w['name']} | {w['dmg']} | {w['acc']} | {rng} | {wt} | "
                f"{w['rof']} | {w['shots']} | {w['st']} | {w['bulk']} | {w['rcl']} | "
                f"${w['cost']:,} | {w['lc']} |".replace(",", " "))
table = "\n".join(rows)

txt = target.read_text(encoding="utf-8")
S, E = "<!-- WEAPONS:START -->", "<!-- WEAPONS:END -->"
if S not in txt:
    print(f"в {target} нет маркера {S} — вставь его туда, где должна быть таблица")
    print(table)
    sys.exit(0)
pre, rest = txt.split(S, 1)
_, post = rest.split(E, 1)
target.write_text(f"{pre}{S}\n{table}\n{E}{post}", encoding="utf-8")
print(f"таблица обновлена: {target} ({len(data['weapons'])} стволов)")
