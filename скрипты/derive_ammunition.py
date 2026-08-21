#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Строит прайс боеприпасов — данные/ammunition.yaml.

    python скрипты/derive_ammunition.py

## Зачем отдельный файл

`данные/ammo.yaml` описывает **типы** боеприпасов: что APDS добавляет
делитель брони и стоит впятеро, а путанка вяжет цель. Это справочник
механики, из него нельзя ничего купить: у типа нет ни цены, ни веса —
только множитель.

Здесь из тех же типов собирается **прайс**: патрон × тип = товар с ценой
и весом. Ровно так же устроены гранаты (корпус × боевая часть,
`скрипты/derive_grenades.py`) — и по той же причине: перечислять руками
две сотни позиций значит завести две сотни опечаток.

## Что с чем сочетается

Тип боеприпаса подходит патрону, если проходит по трём воротам:

    калибр      min_caliber_mm / max_caliber_mm из ammo.yaml
    метание     unavailable: гауссу не продают APHC, APEP и APHD —
                у него свой сердечник (Ultra-Tech стр. 152, 156)
    носитель    available_for у дроби, homing_only у SEFOP

Ядерные и антиматериальные боевые части отсеиваются сами: им нужен
калибр от 100 мм, а самый крупный ствол кампании — 25-мм автопушка.
Это не цензура, а арифметика; в `ammo.yaml` они описаны.

## Единица товара

Коробка **20 выстрелов**. Книга даёт цену за выстрел (CPS) и вес за
выстрел (WPS) — числа порядка цента и грамма, за столом ими неудобно
торговать. Коробка — привычная упаковка, а цена и вес одного выстрела
всё равно печатаются в заметке предмета.

## Откуда цифры

    пороховые патроны   данные/cartridges.yaml (cps, wps — из книжных
                        таблиц, недостающие калибры достроены кривой)
    гаусс-снаряды       данные/weapon_form.yaml, модель gauss_ammo:
                        вес = a * калибр^b, цена = вес * $10/фунт
    множители цены      данные/ammo.yaml (книжные: APDS x5, APEP x10 …)
    урон и эффекты      данные/ammo.yaml, оттуда же в заметку предмета

Ничего не выдумывается: если у патрона нет cps, позиция не попадает
в прайс, а её id печатается в отчёте.
"""
import sys
from datetime import date
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "данные"
OUT = DATA / "ammunition.yaml"

BOX = 20                      # выстрелов в коробке

FAMILY_RU = {"gauss": "гаусс", "gyroc": "гирган", "powder": "порох"}

# Типы, которые описывают исполнение ствола, а не боеприпас.
NOT_AMMO = {"etc", "conventional", "liquid_propellant", "smart"}

# Обычная пуля в книге отдельным разделом не описана — это то, чем ствол
# стреляет по умолчанию («inert metal projectile», UT152). В прайсе она
# нужнее всех остальных вместе взятых.
SOLID = {
    "name": "Обычный",
    "tl": 9,
    "cost_multiplier": 1,
    "lc": None,
    "note": "Штатный боеприпас: инертный металлический снаряд. Урон и "
            "дальность — как в статблоке ствола, класс легальности тоже.",
}


def load(name):
    return yaml.safe_load((DATA / f"{name}.yaml").read_text(encoding="utf-8"))


def caliber_of(cart_id, spec):
    if spec.get("caliber_mm"):
        return float(spec["caliber_mm"])
    head = ""
    for ch in cart_id:
        if ch.isdigit() or ch == ".":
            head += ch
        else:
            break
    return float(head) if head else None


def fits(kind, spec, caliber, family, carrier):
    """Подходит ли тип боеприпаса этому патрону."""
    lo = spec.get("min_caliber_mm")
    hi = spec.get("max_caliber_mm")
    if lo and caliber < lo:
        return False
    if hi and caliber > hi:
        return False

    unavailable = [str(x).lower() for x in (spec.get("unavailable") or [])]
    if family == "gauss" and "гаусс" in unavailable:
        return False

    # SEFOP ставится только в самонаводящийся снаряд — у нас это гирган.
    if spec.get("homing_only") and carrier != "gyroc":
        return False

    # Дробь — только тем, кому книга её разрешает.
    allowed = spec.get("available_for")
    if allowed:
        ok = ("дробовик" in allowed and carrier == "shotgun") or \
             ("гирган" in allowed and carrier == "gyroc") or \
             ("гаусс-дробовик" in allowed and family == "gauss"
              and carrier == "shotgun")
        if not ok:
            return False
    return True


def slug(text):
    out = []
    for ch in str(text).lower():
        out.append(ch if ch.isalnum() else "-")
    return "-".join(x for x in "".join(out).split("-") if x)


def main():
    carts = load("cartridges")["cartridges"]
    ammo = load("ammo")["ammo"]
    form = load("weapon_form")
    weapons = load("weapons")["weapons"]

    # Патроны берём не все подряд, а те, из которых в кампании реально
    # стреляют: прайс на боеприпас к несуществующему стволу — мусор.
    used, carriers = {}, {}
    for w in weapons:
        key = w.get("cartridge")
        if key:
            used[key] = w.get("family")
        elif w.get("caliber_mm"):
            key = f"{w['caliber_mm']:g}mm-{w.get('family')}"
            used[key] = w.get("family")
        carriers.setdefault(key, set()).add(w.get("class"))

    gauss_model = form.get("gauss_ammo") or {}
    per_lb = (form.get("ammo_price_per_lb") or {}).get("gauss", 10)

    items, skipped = [], []

    for key, family in sorted(used.items()):
        spec = carts.get(key)
        if spec:
            caliber = caliber_of(key, spec)
            cps, wps = spec.get("cps"), spec.get("wps")
            title = key
        else:
            # гаусс и гирган: патрона в каталоге нет, снаряд считается моделью
            caliber = float(key.split("mm")[0])
            # модель даёт хвост в десяток знаков; в прайсе он шум
            wps = round(gauss_model["a"] * caliber ** gauss_model["b"], 5)
            cps = round(wps * per_lb, 4)
            # семейство в названии обязательно: 15-мм снаряд гаусса и
            # 15-мм ракета гиргана — разные товары с одинаковым калибром
            title = f"{caliber:g} мм ({FAMILY_RU.get(family, family)})"
        if not cps or not wps or not caliber:
            skipped.append(key)
            continue

        cls = carriers.get(key) or set()
        carrier = ("shotgun" if "shotgun" in cls else
                   "gyroc" if family == "gyroc" else "gun")

        for tid, tspec in [("solid", SOLID)] + sorted(ammo.items()):
            if tid in NOT_AMMO:
                continue
            if tid != "solid" and not fits(tid, tspec, caliber, family, carrier):
                continue

            mult = tspec.get("cost_multiplier", 1)
            cost = round(cps * mult * BOX, 2)
            weight = round(wps * BOX, 4)

            dmg = None
            by_cal = tspec.get("damage_by_caliber") or {}
            if by_cal:
                # берём строку ровно того калибра, а если его нет —
                # ближайшего меньшего: книга даёт ступеньки, не формулу
                steps = sorted(float(k) for k in by_cal)
                fit = [s for s in steps if s <= caliber]
                if fit:
                    src = fit[-1]
                    dmg = by_cal.get(src) or by_cal.get(int(src))

            items.append({
                "id": f"{slug(key)}-{slug(tid)}",
                "name": f"{tspec['name']} — {title}, {BOX} шт.",
                "cartridge": key,
                "cartridge_title": title,
                "ammo_type": tid,
                "type_name": tspec["name"],
                "family": family,
                "caliber_mm": caliber,
                "tl": tspec.get("tl", 9),
                "lc": tspec.get("lc"),
                "cost": cost,
                "weight": weight,
                "cps": round(cps * mult, 4),
                "wps": wps,
                "shots": BOX,
                "damage": dmg,
                "note": (tspec.get("note") or "").strip(),
            })

    meta = {
        "generated": str(date.today()),
        "generator": "скрипты/derive_ammunition.py",
        "box": BOX,
        "cartridges": len(used) - len(skipped),
        "types": len({i["ammo_type"] for i in items}),
        "items": len(items),
        "source": "Ultra-Tech стр. 152-156 (типы), данные/cartridges.yaml "
                  "и данные/weapon_form.yaml (цена и вес выстрела)",
    }

    head = (
        "# Прайс боеприпасов: патрон x тип = товар.\n"
        "# СГЕНЕРИРОВАНО скриптом скрипты/derive_ammunition.py — руками не править.\n"
        "#\n"
        "# Механика типов живёт в данные/ammo.yaml, цена и вес выстрела —\n"
        "# в данные/cartridges.yaml (порох) и данные/weapon_form.yaml (гаусс).\n"
        f"# Единица товара — коробка {BOX} выстрелов.\n\n"
    )
    body = yaml.safe_dump({"meta": meta, "ammunition": items},
                          allow_unicode=True, sort_keys=False, width=100)
    OUT.write_text(head + body, encoding="utf-8")

    print(f"{OUT.relative_to(ROOT)}: {len(items)} позиций, "
          f"патронов {meta['cartridges']}, типов {meta['types']}")
    if skipped:
        print("пропущено без цены выстрела:", ", ".join(sorted(skipped)))


if __name__ == "__main__":
    main()
