#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка прайса боеприпасов из данные/ammunition.yaml.

    python скрипты/validate_ammunition.py

Файл сгенерирован (скрипты/derive_ammunition.py), но проверять его всё
равно надо: генератор берёт множители из данные/ammo.yaml и цену выстрела
из данные/cartridges.yaml, и разъехаться они могут независимо. Проверка
пересчитывает каждую позицию от источников заново.

Уровни: S0 роняет сборку, S1 — ошибка в цифрах, S2 — к сведению.
"""
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "данные"


def load(name):
    return yaml.safe_load((DATA / f"{name}.yaml").read_text(encoding="utf-8"))


problems = []


def bad(sev, wid, msg):
    problems.append((sev, wid, msg))


AMMO_FILE = DATA / "ammunition.yaml"
if not AMMO_FILE.exists():
    sys.exit("данные/ammunition.yaml нет — собери: python скрипты/derive_ammunition.py")

data = load("ammunition")
items = data.get("ammunition") or []
meta = data.get("meta") or {}
box = meta.get("box", 20)

types = load("ammo")["ammo"]
carts = load("cartridges")["cartridges"]

REQUIRED = ["id", "name", "cartridge", "ammo_type", "cost", "weight", "cps", "wps"]

seen = {}
for item in items:
    wid = item.get("id", "<без id>")

    for field in REQUIRED:
        if item.get(field) in (None, ""):
            bad("S0", wid, f"нет обязательного поля {field}")

    seen.setdefault(wid, 0)
    seen[wid] += 1

    tid = item.get("ammo_type")
    spec = types.get(tid) if tid != "solid" else None
    if tid != "solid" and spec is None:
        bad("S0", wid, f"тип '{tid}' не описан в данные/ammo.yaml")
        continue

    # --- цена и вес коробки должны сходиться с ценой выстрела
    cps, wps = item.get("cps"), item.get("wps")
    if cps and item.get("cost") is not None:
        want = round(cps * box, 2)
        if abs(item["cost"] - want) > 0.02:
            bad("S1", wid, f"цена ${item['cost']:g} при {cps:g} за выстрел "
                           f"и коробке {box} — ожидается ${want:g}")
    if wps and item.get("weight") is not None:
        want = round(wps * box, 4)
        if abs(item["weight"] - want) > 0.001:
            bad("S1", wid, f"вес {item['weight']:g} при {wps:g} за выстрел "
                           f"и коробке {box} — ожидается {want:g}")

    # --- множитель цены должен быть книжным
    if spec:
        mult = spec.get("cost_multiplier", 1)
        base = carts.get(item["cartridge"], {}).get("cps")
        if base and mult:
            want = round(base * mult, 4)
            if abs(cps - want) > 0.01:
                bad("S1", wid, f"цена выстрела {cps:g} — у патрона "
                               f"{item['cartridge']} она {base:g}, множитель "
                               f"типа x{mult:g}, ожидается {want:g}")

    # --- калибр должен проходить книжные ворота
    caliber = item.get("caliber_mm")
    if spec and caliber:
        lo, hi = spec.get("min_caliber_mm"), spec.get("max_caliber_mm")
        if lo and caliber < lo:
            bad("S1", wid, f"калибр {caliber:g} мм меньше книжного минимума "
                           f"{lo:g} мм для типа '{tid}'")
        if hi and caliber > hi:
            bad("S1", wid, f"калибр {caliber:g} мм больше книжного максимума "
                           f"{hi:g} мм для типа '{tid}'")

    # --- чего не бывает у гаусса
    if spec and item.get("family") == "gauss":
        unavailable = [str(x).lower() for x in (spec.get("unavailable") or [])]
        if "гаусс" in unavailable:
            bad("S1", wid, f"тип '{tid}' книга гауссу не продаёт "
                           f"(Ultra-Tech стр. 152)")

    lc = item.get("lc")
    if isinstance(lc, int) and not 0 <= lc <= 4:
        bad("S1", wid, f"LC={lc} вне диапазона 0-4")

for wid, count in seen.items():
    if count > 1:
        bad("S0", wid, f"id повторяется {count} раза")

# --- типы, которые описаны в ammo.yaml, но не попали в прайс ни разу
in_price = {i.get("ammo_type") for i in items}
NOT_AMMO = {"etc", "conventional", "liquid_propellant", "smart"}
for tid, spec in types.items():
    if tid in NOT_AMMO or tid in in_price:
        continue
    lo = spec.get("min_caliber_mm")
    why = f"нужен калибр от {lo:g} мм" if lo else "не подошёл ни одному патрону"
    bad("S2", tid, f"тип '{spec.get('name', tid)}' в прайс не попал: {why}")

order = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}
for sev, wid, msg in sorted(problems, key=lambda p: (order[p[0]], p[1])):
    print(f"[{sev}] {wid}: {msg}")

counts = {s: sum(1 for p in problems if p[0] == s) for s in order}
print(f"\nпозиций: {len(items)}, патронов {meta.get('cartridges', '?')}, "
      f"типов {meta.get('types', '?')}")
print(f"замечаний: {len(problems)}  "
      f"(S0: {counts['S0']}, S1: {counts['S1']}, S2: {counts['S2']})")

sys.exit(1 if counts["S0"] else 0)
