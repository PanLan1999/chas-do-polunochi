#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Арифметика компьютеров: собрать модель с опциями и посчитать итог.

Модуль, а не скрипт: им пользуются `validate_computers.py`,
`render_gmentor_computers.py` и `render_computers.py`. Одна арифметика
на всех — иначе таблица и библиотека разойдутся между собой.

## Правила, по которым считается (Ultra-Tech стр. 22-23)

    Сложность = модель + сумма модификаторов опций + надбавка за ТУ
    Цена      = цена модели × произведение множителей опций
    Вес       = вес модели  × произведение множителей опций
    КЛ        = КЛ модели + сумма модификаторов опций, но не ниже 0

Дословно: «Cost and weight multipliers are multiplied together…
Complexity and LC modifiers are additive, but LC cannot go below LC0».

Надбавка за ТУ — оттуда же, стр. 22: «At TL10, add +2 to each model's
Complexity. Each further TL adds +1». Цена железа при этом НЕ падает:
дешевеет с ТУ только софт (стр. 25), и это разные правила.

## Слоты

Basic Set стр. 472: две программы своей Сложности, 20 на уровень ниже,
200 на два ниже. Опция High-Capacity умножает всё на 1.5.

## Кибердеки (Pyramid: Cyberpunk стр. 6)

ВР зашита в железо и слота не занимает, за это цена железа ×1.25.
Способ проверен на семи печатных моделях статьи — см. validate_computers.py.
"""
import yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    return yaml.safe_load((ROOT / "данные" / f"{name}.yaml").read_text(encoding="utf-8"))


def data():
    return load("computers")


def software_cost_table():
    """Таблица стоимости софта живёт в software.yaml — она одна на проект
    (решение 0090). Второй копии здесь нет нарочно."""
    return load("software")["meta"]["cost_table"]


def vr_cost(vr_key, tl, comp):
    """Цена программы ВР по Таблице стоимости софта на нужном ТУ."""
    if not vr_key:
        return 0
    level = comp["vr"][vr_key]
    table = software_cost_table()
    row = table.get(tl) or {}
    return row.get(level["complexity"], 0)


def tl_bonus(tl, comp):
    """Надбавка к Сложности за ТУ покупки (Ultra-Tech стр. 22)."""
    return (comp["meta"]["complexity_za_tu"] or {}).get(tl, 0)


def slots(complexity, slots_mult, levels=4):
    """Сколько программ тянет машина: список (Сложность, штук) сверху вниз."""
    out, count = [], 2 * slots_mult
    for i in range(levels):
        c = complexity - i
        if c < 1:
            break
        n = count * (10 ** i)
        out.append((c, int(n) if n == int(n) else n))
    return out


def build_stats(build, comp=None, tl=None):
    """Считает одну сборку. Возвращает словарь с готовыми числами.

    `tl` — ТУ покупки; по умолчанию ТУ кампании, но у книжных примеров
    в данных стоит `book_tl`, потому что книга печатала их на ТУ9.
    """
    comp = comp or data()
    meta = comp["meta"]
    tl = tl or build.get("book_tl") or meta["campaign_tl"]

    model = comp["models"][build["model"]]
    shell = comp["shells"][build["shell"]]
    opts = [comp["options"][o] for o in (build.get("options") or [])]

    complexity = model["complexity"] + tl_bonus(tl, comp)
    cost = float(model["cost"])
    weight = float(model["weight"])
    lc = model["lc"]
    slots_mult = 1.0
    storage = float(model["storage_tb"]) * (1000 ** max(0, tl - model["tl"]))

    for o in opts:
        complexity += o.get("complexity", 0)
        cost *= o.get("cost_mult", 1)
        weight *= o.get("weight_mult", 1)
        lc += o.get("lc", 0)
        slots_mult *= o.get("slots_mult", 1)
        storage /= o.get("storage_div", 1)
    lc = max(0, lc)

    # Кибердека: ВР даром, но железо дороже.
    if shell.get("cyberdeck"):
        cost *= meta["cyberdeck_cost_mult"]

    hardware = cost

    # Терминал: у деки свой по умолчанию, у сборки может быть свой.
    term_key = build.get("terminal") or shell.get("terminal")
    term = comp["terminals"].get(term_key) if term_key else None
    if term:
        cost += term["cost"]
        weight += term["weight"]

    # ВР. У кибердеки она зашита и слота не занимает; у обычной машины
    # это обычная программа, и её пришлось бы держать в слоте.
    vr_key = build.get("vr")
    vr_price = vr_cost(vr_key, tl, comp)
    cost += vr_price

    total = cost + shell.get("cost", 0)

    return {
        "id": build["id"],
        "name": build["name"],
        "tl": tl,
        "model": model,
        "shell": shell,
        "options": opts,
        "complexity": complexity,
        "hardware_cost": hardware,
        "vr": vr_key,
        "vr_cost": vr_price,
        "terminal": term,
        "gear_cost": cost,
        "shell_cost": shell.get("cost", 0),
        "total_cost": total,
        "weight": weight,
        "lc": lc,
        "storage_tb": storage,
        "slots": slots(complexity, slots_mult),
        "slots_mult": slots_mult,
        "points": shell.get("points", 0),
        "implant": bool(shell.get("implant")),
        "surgery": (shell.get("surgery_tl10") if tl >= 10 else shell.get("surgery")),
    }


# Счёт клиники за операцию — Ultra-Tech стр. 207, решение 0034.
SURGERY_COST = {"simple": 100, "minor": 1000, "major": 10000, "radical": 100000}
SURGERY_RU = {"simple": "простая", "minor": "малая",
              "major": "серьёзная", "radical": "радикальная"}


def money(value):
    if value is None:
        return None
    if value == int(value):
        return f"${int(value):,}".replace(",", " ")
    return f"${value:,.2f}".replace(",", " ")


def slots_str(rows):
    return " / ".join(f"{n}×Сл.{c}" for c, n in rows)


def all_builds(comp=None, tl=None):
    comp = comp or data()
    return [build_stats(b, comp, tl) for b in comp["builds"]]
