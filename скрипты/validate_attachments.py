#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка обвесов из данные/attachments.yaml.

    python скрипты/validate_attachments.py

Обвес — это цена, вес, класс легальности и **страница книги**. Последнее
здесь главное: обвесы легко сочинять, и без ссылки на источник каталог
за месяц зарастает выдуманными прицелами с выдуманными бонусами.

Поэтому запись без источника — ошибка уровня S0, а не замечание. Если
обвес придуман для сеттинга, он обязан нести пометку `homerule: true`
и объяснение, почему книжного аналога не хватило: хоумрул — это выбор,
а не отсутствие проверки.
"""
import re, sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
DATA = yaml.safe_load((ROOT / "данные" / "attachments.yaml").read_text(encoding="utf-8"))
ITEMS = DATA.get("attachments", {})
CATS = DATA.get("categories", {})
TL = DATA.get("meta", {}).get("campaign_tl", 10)

# Ссылка на книгу должна быть проверяемой: название и страница.
SRC_RE = re.compile(r"(Ultra-Tech|High-Tech|Basic Set|Bio-Tech|Pyramid|Action|"
                    r"Gun Fu|Tactical Shooting)\s+стр\.\s*\d+")

# Цена бывает пяти видов: за штуку, за ступень бонуса, за фунт оружия,
# долей от цены ствола и базой плюс что-то. Список закрытый нарочно:
# новая форма цены обязана быть отражена и в скрипты/render_attachments.py,
# иначе таблица напечатает прочерк вместо суммы.
PRICE_FIELDS = ("cost", "cost_per_acc", "cost_per_step", "cost_per_lb",
                "cost_percent_of_weapon", "cost_base")

problems = []


def bad(sev, key, msg):
    problems.append((sev, key, msg))


for key, it in ITEMS.items():
    name = it.get("name", "")
    if not name:
        bad("S0", key, "нет имени")

    cat = it.get("category")
    if cat not in CATS:
        bad("S1", key, f"категория '{cat}' не описана в categories")

    if not any(f in it for f in PRICE_FIELDS):
        bad("S0", key, f"нет цены: нужно одно из {', '.join(PRICE_FIELDS)}")

    if it.get("lc") is None:
        bad("S1", key, "нет класса легальности")
    elif not 0 <= it["lc"] <= 4:
        bad("S1", key, f"LC={it['lc']} вне диапазона 0-4")

    if it.get("tl") is None:
        bad("S1", key, "нет ТУ")
    elif it["tl"] > TL + 1:
        bad("S2", key, f"ТУ{it['tl']} выше ТУ кампании+1")

    if not it.get("effect"):
        bad("S1", key, "не сказано, что обвес даёт")

    src = it.get("source", "")
    if it.get("homerule"):
        # хоумрул источника не требует, но обязан объяснить себя
        if not it.get("why"):
            bad("S1", key, "хоумрул без поля why — не сказано, чем не хватило книги")
    elif not src:
        bad("S0", key, "нет источника — обвес не подтверждён книгой")
    elif not SRC_RE.search(src):
        bad("S0", key, f"источник '{src}' без страницы — ссылку нельзя проверить")

    # вес: ноль допустим (программа, кольцо), отрицательного не бывает
    w = it.get("weight")
    if isinstance(w, (int, float)) and w < 0:
        bad("S1", key, f"вес {w:g} — не бывает")

order = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}
problems.sort(key=lambda p: (order.get(p[0], 9), p[1]))
for sev, key, msg in problems:
    print(f"[{sev}] {key}: {msg}")

by_cat = {}
for it in ITEMS.values():
    by_cat[it.get("category")] = by_cat.get(it.get("category"), 0) + 1
home = sum(1 for it in ITEMS.values() if it.get("homerule"))
print(f"\nпроверено обвесов: {len(ITEMS)} "
      + "(" + ", ".join(f"{CATS.get(k, k)}: {v}" for k, v in sorted(by_cat.items())) + ")")
print(f"из них хоумрулов: {home}, книжных: {len(ITEMS) - home}")
print(f"замечаний: {len(problems)}  "
      f"(S0: {sum(1 for p in problems if p[0]=='S0')}, "
      f"S1: {sum(1 for p in problems if p[0]=='S1')}, "
      f"S2: {sum(1 for p in problems if p[0]=='S2')})")
sys.exit(1 if any(p[0] == "S0" for p in problems) else 0)
