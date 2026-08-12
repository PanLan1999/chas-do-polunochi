#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генерирует таблицы оружия из данные/weapons.yaml.

    python скрипты/render_weapons.py

Каждая таблица вставляется между своими маркерами:

    <!-- WEAPONS:powder/pistol -->
    <!-- WEAPONS:END -->

Ключ — семейство и класс, как в YAML. Проза и врезки между таблицами
не трогаются: скрипт переписывает только то, что между маркерами.
Руками таблицы не править — перезапишутся.
"""
import sys, re, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = yaml.safe_load((ROOT / "данные" / "weapons.yaml").read_text(encoding="utf-8"))
CARTS = (yaml.safe_load((ROOT / "данные" / "cartridges.yaml").read_text(
    encoding="utf-8")) or {}).get("cartridges", {})
FORM = (yaml.safe_load((ROOT / "данные" / "weapon_form.yaml").read_text(
    encoding="utf-8")) if (ROOT / "данные" / "weapon_form.yaml").exists() else {}) or {}
TARGET = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "правила/01-oruzhie.md")

HEAD = ("| ТУ | Оружие | Урон | Acc | Дальность | Вес | RoF | Выстр. | "
        "ST | Bulk | Rcl | Цена | LC |")
SEP = "|---|---|---|---|---|---|---|---|---|---|---|---|---|"


def money(v):
    return f"${v:,}".replace(",", " ") if isinstance(v, (int, float)) else "—"


def shot_cost(w):
    """Цена одного выстрела. У пороха — из патрона, у гаусса — из калибра.

    Книга пишет цену снаряжённого магазина вторым числом через дробь:
    «$950/$34» у M4A1 — это 30 патронов по $1.13. Здесь так же."""
    cart = CARTS.get(w.get("cartridge") or "")
    if cart and cart.get("cps"):
        return cart["cps"]
    g = FORM.get("gauss_ammo")
    cal = w.get("caliber_mm")
    if w.get("family") == "gauss" and g and cal:
        per_lb = FORM.get("ammo_price_per_lb", {}).get("gauss", 10)
        return g["a"] * cal ** g["b"] * per_lb
    return None


def mag_money(w):
    """«$1 080/$6» — ствол и снаряжённый магазин, как в книжных таблицах."""
    base = money(w.get("cost"))
    cps = shot_cost(w)
    m = re.match(r"^\s*([\d,]+)", str(w.get("shots", "")))
    if not cps or not m:
        return base
    n = int(m.group(1).replace(",", ""))
    total = cps * n
    # до десяти долларов копейки важны: магазин к пистолету стоит $5.60,
    # и округление до «$6» съедает разницу между патронами
    return (f"{base}/${total:.2f}" if total < 10
            else f"{base}/${total:,.0f}".replace(",", " "))


def seq(v):
    if not isinstance(v, list):
        return "—"
    return "/".join(f"{x:g}" for x in v)


def table(rows):
    out = [HEAD, SEP]
    for w in sorted(rows, key=lambda x: (x.get("tl", 0), x.get("name", ""))):
        out.append(
            f"| {w.get('tl','')} | {w.get('name','')} | {w.get('dmg','')} | "
            f"{w.get('acc','')} | {seq(w.get('range'))} | {seq(w.get('weight'))} | "
            f"{w.get('rof','')} | {w.get('shots','')} | {w.get('st','')} | "
            f"{w.get('bulk','')} | {w.get('rcl','')} | {mag_money(w)} | "
            f"{w.get('lc','')} |")
    return "\n".join(out)


groups = {}
for w in DATA["weapons"]:
    groups.setdefault(f"{w.get('family')}/{w.get('class')}", []).append(w)

txt = TARGET.read_text(encoding="utf-8")
BLOCK = re.compile(r"<!-- WEAPONS:([a-z_]+/[a-z_]+) -->.*?<!-- WEAPONS:END -->",
                   re.S)

found = set()
def sub(m):
    key = m.group(1)
    found.add(key)
    rows = groups.get(key)
    if not rows:
        return (f"<!-- WEAPONS:{key} -->\n"
                f"*(в данные/weapons.yaml нет стволов с ключом {key})*\n"
                f"<!-- WEAPONS:END -->")
    return f"<!-- WEAPONS:{key} -->\n{table(rows)}\n<!-- WEAPONS:END -->"

new = BLOCK.sub(sub, txt)

if not found:
    print(f"в {TARGET} нет ни одного маркера <!-- WEAPONS:семейство/класс -->")
    print("доступные ключи:", ", ".join(sorted(groups)))
    sys.exit(1)

TARGET.write_text(new, encoding="utf-8")
print(f"обновлено таблиц: {len(found)} в {TARGET.name}")
for k in sorted(found):
    print(f"   {k:24} {len(groups.get(k, []))} стволов")
missing = set(groups) - found
if missing:
    print("\nбез маркера в тексте (не попадут в документ):")
    for k in sorted(missing):
        print(f"   {k:24} {len(groups[k])} стволов")
