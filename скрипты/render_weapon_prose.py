#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает читаемый каталог описаний оружия из данные/weapon_prose.yaml.

    python скрипты/render_weapon_prose.py

Выход — каталог/оружие/_draft-opisaniya.md: проза по всем стволам,
сгруппированная так же, как библиотека Ментора (семейство → роль ствола,
решение 0041), с короткой строкой цифр под каждым описанием.

Файл помечен черновиком и назван с префиксом `_draft-`: текст сгенерирован
и ждёт ручной правки голоса. Цифры в строке под описанием берутся из
данные/weapons.yaml на момент сборки — если правится статблок, каталог
пересобирается, а не правится руками.
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "каталог" / "оружие" / "_draft-opisaniya.md"

sys.path.insert(0, str(ROOT / "скрипты"))

WEAPONS = yaml.safe_load(
    (ROOT / "данные" / "weapons.yaml").read_text(encoding="utf-8"))["weapons"]
PROSE = (yaml.safe_load(
    (ROOT / "данные" / "weapon_prose.yaml").read_text(encoding="utf-8"))
    or {}).get("prose", {})

FAMILY = [("gauss", "Гаусс Пушки"), ("powder", "Пули и Порох"),
          ("gyroc", "Гирганы")]
CLASSES = [("pistol", "Пистолеты"), ("hand_cannon", "Ручные пушки"),
           ("smg", "Пистолеты-пулемёты"), ("rifle", "Винтовки автоматические"),
           ("shotgun", "Ружья и дробовики"), ("sniper", "Винтовки снайперские"),
           ("lmg", "Пулемёты"), ("gatling", "Пулемёты роторные"),
           ("autocannon", "Автопушки")]


def group_of(w):
    if w.get("class") == "rifle" and w.get("role") == "sniper":
        return "sniper"
    return w.get("class")


def money(value):
    return "$" + f"{value:,.0f}".replace(",", " ") if value else "—"


def stat_line(w):
    rng = w.get("range")
    rng = "/".join(str(x) for x in rng) if isinstance(rng, list) else rng
    weight = w.get("weight")
    weight = weight[0] if isinstance(weight, list) else weight
    bits = [f"ТУ{w.get('tl')}", str(w.get("dmg")), f"дальность {rng}",
            f"RoF {w.get('rof')}", f"{w.get('shots')} выстр.",
            f"{weight:g} фн", money(w.get("cost")), f"LC{w.get('lc')}"]
    return " · ".join(str(b) for b in bits if b and b != "None")


out = ["<!-- ЧЕРНОВИК: сгенерировано, требует ручной правки голоса -->",
       "<!-- СГЕНЕРИРОВАНО скриптом скрипты/render_weapon_prose.py —",
       "     руками не править: перезапишется. Текст живёт в",
       "     данные/weapon_prose.yaml, цифры — в данные/weapons.yaml. -->",
       "",
       "# Оружие: описания",
       "",
       "Проза к стволам из `данные/weapon_prose.yaml`. Строка цифр под каждым",
       "описанием собрана из `данные/weapons.yaml` — она справочная, источник",
       "истины по механике там же, а таблицы лежат в `правила/01-oruzhie.md`.",
       "",
       "Все пороховые стволы в каталоге — ETC-исполнения (решение 0040):",
       "урон и дальность в полтора раза выше книжного конвенционного,",
       "цена вдвое. Простая версия покупается за половину цены.",
       ""]

count = 0
missing = []
for fam, fam_title in FAMILY:
    in_family = [w for w in WEAPONS if w.get("family") == fam]
    if not in_family:
        continue
    out.append(f"## {fam_title}")
    out.append("")
    for key, title in CLASSES:
        group = sorted([w for w in in_family if group_of(w) == key],
                       key=lambda x: x.get("name", ""))
        if not group:
            continue
        out.append(f"### {title}")
        out.append("")
        for w in group:
            text = PROSE.get(w["id"])
            if not text:
                missing.append(w["id"])
                text = "*(описания нет)*"
            out.append(f"**{w.get('name')}**")
            out.append("")
            out.append(f"*{text.strip()}*")
            out.append("")
            out.append(stat_line(w))
            out.append("")
            count += 1

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("\n".join(out), encoding="utf-8")
print(f"{OUT.relative_to(ROOT)}: {count} стволов")
if missing:
    print("без описания:", ", ".join(missing))
