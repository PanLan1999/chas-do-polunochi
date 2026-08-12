#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Строит таблицу патронов кампании — данные/cartridges.yaml.

## Почему таблица, а не кривая

Урон в GURPS задаёт патрон, а не ствол. Это не мнение, а замер по 117
статблокам High-Tech (60 патронов):

    предсказание урона по калибру      R^2 = 0.111
    предсказание урона по весу оружия  R^2 = 0.652
    предсказание урона по патрону      R^2 = 0.973

Нагляднее всего 7.62x51mm: семь стволов весом от 7.8 до 61 фунта, урон
у всех 24.5 — размах ровно 1.00x. Вес меняется в восемь раз, урон не
меняется никак. И наоборот, Glock 21 под .45 ACP даёт 2d, а Glock 20 под
10x25mm при том же весе 2.4 фунта — 3d-1: больший калибр, меньший урон.

Поэтому проверять оружие кривой по калибру или весу — принципиально
неверно. Проверять надо так: какой патрон, такой и урон.

## Откуда берётся сама таблица

Ultra-Tech задаёт для ТУ9-10 девять патронов. Внутри этой выдуманной
лесенки калибр работает хорошо (R^2 0.90 для CLP, 0.92 для CL) — именно
потому, что лесенку так и строили. Этим и пользуемся: кривая Ultra-Tech
применяется **один раз**, чтобы достроить лесенку до калибров сеттинга,
которых в книге нет (5, 8, 9, 12, 12.7, 20 мм).

Дальше кривая не участвует. Оружие сверяется с готовой таблицей.

    python скрипты/derive_cartridges.py
"""
import math, sys, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "данные" / "cartridges.yaml"

# Книжная лесенка Ultra-Tech стр. 137-139. Это опора, её не трогаем.
BOOK = {
    "CLP": [(7.5, 9.0), (10.0, 10.5), (15.0, 15.0)],
    "CL":  [(5.7, 14.0), (7.0, 21.5), (10.0, 24.5), (15.0, 52.5)],
}
# Магнум-заряд задан одной точкой: 10mmCL 24.5 -> 10mmCLR 31.5.
CLR_FACTOR = 31.5 / 24.5

# ---- Отдача и дальность тоже принадлежат патрону, а не стволу.
#
# Замер по 185 книжным статблокам (High-Tech + Ultra-Tech):
#     Rcl по патрону      R^2 = 0.885
#     Rcl по весу оружия  R^2 = 0.019   <- вес не влияет вообще
#     Rcl по урону        R^2 = 0.009
#     1/2D по патрону     R^2 = 0.978
#     Max  по патрону     R^2 = 0.969
#
# Это контринтуитивно: кажется, что тяжёлый ствол должен гасить отдачу.
# В книге он её не гасит — Rcl прописан боеприпасу и не меняется от того,
# из чего им стреляют. Медианный размах 1/2D внутри одного патрона — 1.10x.
#
# Отдача по книжным патронам Ultra-Tech:
#     7.5mmCLP 2 | 10mmCLP 3 | 15mmCLP 4
#     5.7mmCL  2 | 7mmCL   2 | 10mmCL  3 | 15mmCL 4 | 25mmCL 4
#     10mmCLR  3 | 18.5mmPC 4-5
# То есть Rcl растёт ступенями по калибру, а не по заряду.
RCL_BY_CALIBER = [(8.0, 2), (12.5, 3), (99, 4)]

# Отношение дальности к урону, по книжным патронам:
#     CLP: 1/2D 15.6-17.1 x урон   CL: 25-38 x урон   CLR: 41 x урон
# Винтовочный заряд держит энергию дольше, поэтому половинная дальность
# у него пропорционально больше. Max почти постоянен: около 190 x урон.
HALF_PER_DMG = {"CLP": 16.0, "CL": 30.0, "CLR": 41.0}
MAX_PER_DMG = 190.0

# Где книга даёт значение — берётся значение, а не интерполяция.
#
# Вес патрона (WPS) и цена выстрела (CPS) читаются из книжной таблицы
# боеприпасов скриптом скрипты/book_guns.py. Прежде WPS стоял здесь
# списком из десяти чисел, переписанных руками, и в одном из них была
# ошибка: 5.7mmCL значился как 0.013 при книжных 0.009. Цены выстрела
# не было вовсе — а без неё нельзя сказать, во что обходится очередь.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from book_guns import load_ammo

BOOK_AMMO = {k: v for k, v in load_ammo().items() if v["family"] == "chemical"}
WPS_BOOK = {k: v["wps"] for k, v in BOOK_AMMO.items()}
CPS_BOOK = {k: v["cps"] for k, v in BOOK_AMMO.items()}

# Цена выстрела в книге пропорциональна весу патрона: $20 за фунт
# химического боеприпаса. Проверено по 15 книжным патронам — от
# 7.5mmCLP ($0.12 за 0.006 фунта) до 25mmCL ($20 за фунт).
PRICE_PER_LB = 20

BOOK_STATS = {
    "7.5mmCLP":  {"rcl": 2, "half": 150,  "max": 1900},
    "10mmCLP":   {"rcl": 3, "half": 180,  "max": 2000},
    "15mmCLP":   {"rcl": 4, "half": 235,  "max": 2600},
    "5.7mmCL":   {"rcl": 2, "half": 350,  "max": 3000},
    "7mmCL":     {"rcl": 2, "half": 750,  "max": 4200},
    "10mmCL":    {"rcl": 3, "half": 700,  "max": 2100},
    "15mmCL":    {"rcl": 4, "half": 2000, "max": 9000},
    "25mmCL":    {"rcl": 4, "half": 700,  "max": 8500},
    "10mmCLR":   {"rcl": 3, "half": 1300, "max": 5800},
}


def rcl_for(cal):
    for lim, v in RCL_BY_CALIBER:
        if cal <= lim:
            return v
    return 4

# Калибры, которые нужны сеттингу. Пороховые.
SETTING_CAL = [5, 5.7, 7, 7.5, 8, 9, 10, 11, 12, 12.7, 15, 20, 25]

# Патроны сеттинга, отличающиеся от книжной лесенки. Это не ошибки, а выбор:
# у «Часа до полуночи» свой высокоскоростной малокалиберный боеприпас, и на
# малых калибрах он бьёт сильнее книжного, а на больших сходится с ним.
# Значения взяты по согласию самих стволов (медиана по калибру), отношение
# к книжной лесенке проставлено рядом, чтобы отступление было видно.
#
# Считано по данные/weapons.yaml: 5mmCL 1.94x, 8mmCL 1.48x, 12mmCL 1.32x,
# 10mmCL 0.95x, 15mmCL 0.86x, 25mmCL 1.06x. Пистолетные патроны сеттинга
# с книгой совпадают (8, 10, 11 мм — ровно 1.00x), их не переопределяем.
# Отступлений от книжной лесенки НЕТ. Проверено по тексту сеттинга: раздел
# «Боеприпасы» в правила/01-oruzhie.md — заглушка из одного слова, а
# единственное упоминание боеприпаса в лоре звучит так: «безгильзовые
# боеприпасы стали обыденностью… применяет синтетические пороха, часто
# воспламеняемые электричеством». Это дословное описание CLP/CL/CLR
# из Ultra-Tech. Никакого особого высокоскоростного патрона в сеттинге
# не задумано — стволы были написаны на глаз. Решение 0010.
SETTING_OVERRIDE = {}
# Реальные боеприпасы для ретро-стволов ТУ9. Взяты из High-Tech как есть:
# это не лесенка сеттинга, а настоящие патроны, которые в мире 2121 года
# остались у коллекционных и дешёвых пистолетов.
REAL = {
    "18.5mmPC":    (18.0, "4d+4", "pi++", "Ultra-Tech стр. 138, дробовик"),
    ".357 Magnum": (10.5, "3d", "pi",  "High-Tech"),
    ".25 ACP":     (3.5,  "1d", "pi-", "High-Tech"),
    ".44 Special": (7.0,  "2d", "pi+", "High-Tech"),
}

# Короткий ствол теряет урон. По High-Tech разброс внутри одного патрона
# составляет 1.09x по медиане и до 1.25x в пределе; у Ultra-Tech холдаут
# под 7.5mmCLP даёт 7.0 против 9.0 у полноразмерного — это 0.78x.
BARREL = {"holdout": 0.78, "short": 0.90, "full": 1.00, "long": 1.10}
TOLERANCE = 1.20        # допуск на ствол, из разброса High-Tech


def fit(pts):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    lx = [math.log(v) for v in xs]; ly = [math.log(v) for v in ys]
    n = len(lx); mx = sum(lx) / n; my = sum(ly) / n
    sxx = sum((x - mx) ** 2 for x in lx)
    b = sum((x - mx) * (y - my) for x, y in zip(lx, ly)) / sxx
    la = my - b * mx
    ssr = sum((y - (la + b * x)) ** 2 for x, y in zip(lx, ly))
    sst = sum((y - my) ** 2 for y in ly)
    return math.exp(la), b, (1 - ssr / sst if sst else 1.0)


def dice(target):
    best = None
    for d in range(1, 40):
        for m in (-2, -1, 0, 1, 2):
            k = (abs(d * 3.5 + m - target), abs(m))
            if best is None or k < best[0]:
                best = (k, d, m)
    _, d, m = best
    return (f"{d}d{m:+d}" if m else f"{d}d"), d * 3.5 + m


models = {p: fit(pts) for p, pts in BOOK.items()}

lines = [
    "# Патроны кампании — от них оружие наследует урон.",
    "# СГЕНЕРИРОВАНО скриптом скрипты/derive_cartridges.py — руками не править.",
    "#",
    "# Урон задаёт патрон, а не ствол: замер по 117 статблокам High-Tech даёт",
    "# R^2 0.973 по патрону против 0.111 по калибру и 0.652 по весу оружия.",
    "# 7.62x51mm: семь стволов от 7.8 до 61 фунта, урон у всех одинаковый.",
    "#",
    "# Лесенка Ultra-Tech (стр. 137-139) достроена до калибров сеттинга её же",
    "# кривой — внутри выдуманной книжной лесенки калибр работает:",
]
for p, (a, b, r2) in models.items():
    lines.append(f"#   {p:4} урон = {a:.4f} * калибр^{b:.4f}   R^2 = {r2:.4f}")
lines += [
    "#",
    "# CLR (магнум-заряд) выведен из единственной книжной пары:",
    f"#   10mmCL 24.5 -> 10mmCLR 31.5, то есть x{CLR_FACTOR:.3f}",
    "",
    "meta:",
    f"  tolerance: {TOLERANCE}      # допуск на длину ствола, из разброса High-Tech",
    "  barrel_factors:",
]
for k, v in BARREL.items():
    lines.append(f"    {k}: {v}")
lines += [
    "  note: >",
    "    Ствол урон почти не меняет. Холдаут теряет 22% (Ultra-Tech: 7.5mmCLP",
    "    даёт 7.0 из холдаута против 9.0 из полноразмерного), всё остальное",
    "    укладывается в 10%. Если ствол выбивается сильнее — дело не в стволе,",
    "    а в патроне: значит, заявлен не тот.",
    "",
    "cartridges:",
]

for prop in ("CLP", "CL", "CLR"):
    lines.append(f"  # --- {prop} ---")
    for cal in SETTING_CAL:
        # Где книга даёт точку — берём точку, а не кривую. Кривая проходит
        # мимо своих же опор (7mmCL на 0.86x, 10mmCL на 1.20x), и без этой
        # привязки книжные калибры получали бы небиблейские значения.
        exact = dict(BOOK.get("CL" if prop == "CLR" else prop, [])).get(cal)
        if exact is not None:
            avg = exact * (CLR_FACTOR if prop == "CLR" else 1.0)
        elif prop == "CLR":
            a, b, _ = models["CL"]
            avg = a * cal ** b * CLR_FACTOR
        else:
            a, b, _ = models[prop]
            avg = a * cal ** b
        key = f"{cal:g}mm{prop}"
        book = exact is not None
        src = "Ultra-Tech" if book else "достроено кривой Ultra-Tech"
        ladder = avg
        if key in SETTING_OVERRIDE:
            avg, why = SETTING_OVERRIDE[key]
            src = f"сеттинг: {why}"
        note, real = dice(avg)
        bs = BOOK_STATS.get(key)
        if bs:
            rcl, half, mx = bs["rcl"], bs["half"], bs["max"]
            stats_src = "Ultra-Tech"
        else:
            rcl = rcl_for(cal)
            half = round(real * HALF_PER_DMG[prop] / 5) * 5
            mx = round(real * MAX_PER_DMG / 50) * 50
            stats_src = "выведено"
        lines.append(f"  {key}:")
        lines.append(f"    caliber_mm: {cal:g}")
        lines.append(f"    propellant: {prop}")
        lines.append(f"    dmg: \"{note}\"")
        lines.append(f"    avg: {real:g}")
        lines.append(f"    rcl: {rcl}")
        lines.append(f"    half: {half:g}")
        lines.append(f"    max: {mx:g}")
        lines.append(f"    stats_source: \"{stats_src}\"")
        # вес патрона: книжный где есть, иначе по кубу калибра от опоры 10мм
        w = WPS_BOOK.get(key)
        if w is None:
            base = {"CLP": (10.0, 0.014), "CL": (10.0, 0.04), "CLR": (10.0, 0.06)}[prop]
            w = round(base[1] * (cal / base[0]) ** 3, 4)
        lines.append(f"    wps: {w:g}")
        # цена выстрела: книжная где есть, иначе по весу — книга держит
        # химический боеприпас ровно на $20 за фунт
        cps = CPS_BOOK.get(key)
        cps_src = "Ultra-Tech" if cps is not None else f"${PRICE_PER_LB}/фунт"
        if cps is None:
            cps = round(w * PRICE_PER_LB, 3)
        lines.append(f"    cps: {cps:g}")
        lines.append(f"    cps_source: \"{cps_src}\"")
        lines.append(f"    source: \"{src}\"")
        if key in SETTING_OVERRIDE:
            lines.append(f"    ultratech_ladder: {ladder:.1f}")
            lines.append(f"    vs_ultratech: \"{real/ladder:.2f}x\"")

lines.append("  # --- реальные боеприпасы, ретро-стволы ТУ9 ---")
for name, (avg, note, typ, src) in REAL.items():
    lines.append(f"  \"{name}\":")
    lines.append(f"    dmg: \"{note} {typ}\"")
    lines.append(f"    avg: {avg:g}")
    lines.append(f"    source: \"{src}\"")

OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("ТАБЛИЦА ПАТРОНОВ\n")
for prop in ("CLP", "CL", "CLR"):
    row = []
    for cal in SETTING_CAL:
        if prop == "CLR":
            a, b, _ = models["CL"]; avg = a * cal ** b * CLR_FACTOR
        else:
            a, b, _ = models[prop]; avg = a * cal ** b
        row.append(f"{cal:g}:{dice(avg)[0]}")
    print(f"  {prop:4} " + "  ".join(row))
print(f"\n-> {OUT}")
