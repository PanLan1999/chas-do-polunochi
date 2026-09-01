#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генерирует таблицы боеприпасов из данные/ammo.yaml и данные/ammunition.yaml.

    python скрипты/render_ammo.py

Две таблицы, два маркера:

    <!-- AMMO:types -->    типы боеприпасов: что делает, чего стоит
    <!-- AMMO:price -->    цена коробки обычного патрона по калибрам

Полный прайс (патрон × тип, больше двухсот позиций) в текст не выносится:
его место — библиотека Ментора, каталог/gmentor/boepripasy.eqp. В правилах
нужен принцип и порядок цены, а не двести строк.
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TYPES = yaml.safe_load((ROOT / "данные" / "ammo.yaml").read_text(encoding="utf-8"))["ammo"]
PRICE_FILE = ROOT / "данные" / "ammunition.yaml"
PRICE = yaml.safe_load(PRICE_FILE.read_text(encoding="utf-8")) if PRICE_FILE.exists() else {}
TARGET = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "правила/01-oruzhie.md")

# Исполнения ствола — не боеприпас: они живут в своей врезке (решение 0040).
NOT_AMMO = {"etc", "conventional", "liquid_propellant", "smart"}

# Короткая формула эффекта. Собирается из полей, а не пишется руками:
# иначе таблица разъедется с данными на первой же правке.
def effect(spec):
    bits = []
    ad = spec.get("armor_divisor")
    if ad:
        bits.append(f"делитель брони ({ad:g})")
    shift = spec.get("damage_type_shift")
    if shift:
        bits.append("класс поражения ниже" if shift < 0 else "класс поражения выше")
    if spec.get("damage_per_die"):
        bits.append(f"+{spec['damage_per_die']:g} урона за кубик")
    dm = spec.get("damage_multiplier")
    if dm:
        bits.append(f"урон x{dm:g}")
    if spec.get("damage_divide"):
        bits.append(f"урон ÷{spec['damage_divide']:g}")
    rm = spec.get("range_multiplier")
    if rm:
        bits.append(f"дальность x{rm:g}")
    if spec.get("rof_multiplier"):
        bits.append(f"RoF x{spec['rof_multiplier']:g}")
    if spec.get("to_hit"):
        bits.append(f"{spec['to_hit']:+d} к попаданию")
    if spec.get("damage_by_caliber") or spec.get("damage_by_yield"):
        bits.append("свой урон по калибру")
    if spec.get("knockback_multiplier"):
        bits.append(f"отбрасывание x{spec['knockback_multiplier']:g}")
    if spec.get("doses_by_caliber"):
        bits.append("плюс наполнитель за дозу")
    if spec.get("homing_only"):
        bits.append("только самонаводящимся")
    return ", ".join(bits) or "—"


def caliber_gate(spec):
    lo, hi = spec.get("min_caliber_mm"), spec.get("max_caliber_mm")
    gate = "любой"
    if lo and hi:
        gate = f"{lo:g}–{hi:g} мм"
    elif lo:
        gate = f"от {lo:g} мм"
    elif hi:
        gate = f"до {hi:g} мм"
    # ворота бывают не только по миллиметрам: дробь книга разрешает
    # не всякому стволу, а перечисленным
    allowed = spec.get("available_for")
    if allowed:
        gate += f", только {', '.join(allowed)}"
    return gate


def money(value):
    if value is None:
        return "—"
    if value >= 100:
        return "$" + f"{value:,.0f}".replace(",", " ")
    return f"${value:g}"


def types_table():
    rows = []
    for tid, spec in TYPES.items():
        if tid in NOT_AMMO:
            continue
        mult = spec.get("cost_multiplier")
        cost = f"x{mult:g}" if mult else "—"
        lc = spec.get("lc")
        lc = "—" if lc is None else str(lc)
        rows.append((spec.get("tl", 9), spec.get("name", tid), tid, effect(spec),
                     caliber_gate(spec), cost, lc))
    rows.sort(key=lambda r: (r[0], r[1]))

    out = ["| ТУ | Боеприпас | Что делает | Калибр | Цена | LC |",
           "|---|---|---|---|---|---|"]
    for tl, name, tid, eff, gate, cost, lc in rows:
        out.append(f"| {tl} | **{name}** | {eff} | {gate} | {cost} | {lc} |")
    return "\n".join(out)


def price_table():
    items = PRICE.get("ammunition") or []
    box = (PRICE.get("meta") or {}).get("box", 20)
    solid = [i for i in items if i.get("ammo_type") == "solid"]
    if not solid:
        return "*(прайс не собран: python скрипты/derive_ammunition.py)*"

    solid.sort(key=lambda i: (i.get("family") or "", i.get("caliber_mm") or 0))
    out = [f"| Патрон | Калибр | $/выстрел | фн/выстрел | Коробка {box} шт. |",
           "|---|---|---|---|---|"]
    for i in solid:
        out.append(f"| {i['cartridge_title']} | {i['caliber_mm']:g} мм | "
                   f"${i['cps']:g} | {i['wps']:g} | {money(i['cost'])} |")
    return "\n".join(out)


TABLES = {"types": types_table, "price": price_table}

txt = TARGET.read_text(encoding="utf-8")
BLOCK = re.compile(r"<!-- AMMO:([a-z_]+) -->.*?<!-- AMMO:END -->", re.S)
found = set()


def sub(m):
    key = m.group(1)
    found.add(key)
    fn = TABLES.get(key)
    if not fn:
        return f"<!-- AMMO:{key} -->\n*(нет таблицы с ключом {key})*\n<!-- AMMO:END -->"
    return f"<!-- AMMO:{key} -->\n{fn()}\n<!-- AMMO:END -->"


new = BLOCK.sub(sub, txt)
if not found:
    print(f"в {TARGET} нет ни одного маркера <!-- AMMO:ключ -->")
    print("доступные ключи:", ", ".join(TABLES))
    sys.exit(1)
TARGET.write_text(new, encoding="utf-8")
print(f"обновлено таблиц: {len(found)} в {TARGET.name}")
for k in sorted(found):
    print(f"   {k}")
