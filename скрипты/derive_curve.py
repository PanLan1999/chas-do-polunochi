#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Выводит кривую урона электромагнитного оружия — данные/curve_guns.yaml.

Читает книжные статблоки через скрипты/book_guns.py, оттуда же, откуда их
берут derive_form.py и derive_cartridges.py. Один разбор книг на весь
проект: пока их было два, находка в таблицах чинилась в одном месте
и оставалась сломанной в другом.

    python скрипты/derive_curve.py

## Почему здесь только гаусс

Пороху кривая больше не нужна. Его урон задаёт патрон, и проверяется он
по данные/cartridges.yaml — замер по 117 статблокам High-Tech дал R^2
0.973 по патрону против 0.652 по весу оружия (решения 0010 и 0013).
Держать вторую, более слабую модель для того же самого — значит однажды
воспользоваться не той.

У гаусса патрона нет. Есть снаряд и есть ускоритель, и урон задают оба.

## Урон гаусса зависит от калибра И от веса, а не от чего-то одного

Прежняя модель выбирала предиктор: калибр или вес, что лучше объясняет.
Выбор был ложный — нужны оба:

    по калибру          R^2 = 0.599
    по весу             R^2 = 0.797
    по калибру и весу   R^2 = 0.970

Видно это прямо в книге. Три ствола весом ровно 20 фунтов:

    Gauss LSW        4 мм   — 23.0
    Sniper Railgun   7 мм   — 42.0
    Portable Railgun 10 мм  — 52.5

Прежнее решение объявило этот разброс шумом и завело «недоверительную
область выше 20 фунтов», где проверка отключалась. Никакого шума там
не было: при одном весе разный калибр — разный урон, ровно как и должно
быть. Ускоритель даёт скорость, снаряд несёт массу, урон — произведение.

Заодно отпала поправка на пулемёт (прежде 0.82, выведенная на двух
образцах): Gauss Minigun и Gauss HMG ложатся на общую модель с
отклонением 0.96 и 0.95.

## Что кривой не проверяется

Гирган — урон несёт ракета, а не ствол: все книжные дают 6d pi++, от
холдаута в четверть фунта до двенадцатифунтового ручника. Дробовик —
урон задаёт снаряд. Игольник — не слабая гауссовка, а отдельный класс:
кидает дротик, и низкий урон у него замысел. Всем троим профиль берётся
из книги целиком, и здесь он тоже считается по данным, а не вписывается.
"""
import re, sys, math, statistics
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from book_guns import load, load_ammo, weapon_family

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "данные" / "curve_guns.yaml"
SRC = "High-Tech Weapon Tables, Ultra-Tech Weapon Tables"

# Из выборки ускорителя исключается то, у чего урон задан не ускорителем.
# Гранатомёт и миномёт несут заряд; дробовик бьёт своим снарядом; игольник
# кидает дротик и меряется отдельной полосой.
EXCLUDE = re.compile(r"needle|shotgun|caw|mortar|emgl|grenade", re.I)
EXCLUDE_SECTION = {"CANNON", "SHOTGUN", "GRENADE LAUNCHER", "LAW", "ROCKETS",
                   "ARTILLERY (GUIDED MISSILE)", "ARTILLERY (BOMBS)"}

# Управляемые ракеты (IML, MLAWS — 64 мм) попадали в выборку ускорителя
# через обозначение снаряда: голый калибр на ТУ10 разбор считает
# электромагнитным. Урон там несёт боевая часть, а не разгон, и эти двое
# роняли качество модели с 0.970 до 0.872. Отсекаются калибром: у книжного
# ручного гаусса он от 3 до 18.5 мм, всё крупнее — это уже не стрелковое.
MAX_CALIBER = 25.0


def caliber(rec):
    """Калибр из обозначения снаряда: «4mm» -> 4.0."""
    m = re.match(r"([\d.]+)", rec.get("cartridge") or "")
    return float(m.group(1)) if m else None


def fit1(xs, ys):
    lx = [math.log(v) for v in xs]; ly = [math.log(v) for v in ys]
    n = len(lx); mx = sum(lx) / n; my = sum(ly) / n
    sxx = sum((x - mx) ** 2 for x in lx)
    if sxx == 0:
        return None
    b = sum((x - mx) * (y - my) for x, y in zip(lx, ly)) / sxx
    la = my - b * mx
    ssr = sum((y - (la + b * x)) ** 2 for x, y in zip(lx, ly))
    sst = sum((y - my) ** 2 for y in ly)
    return {"a": math.exp(la), "b": b, "r2": (1 - ssr / sst) if sst else 0.0}


def fit2(rows):
    """урон = a * калибр^b * вес^c. Нормальные уравнения, три параметра."""
    X = [[1.0, math.log(caliber(r)), math.log(r["wt"])] for r in rows]
    Y = [math.log(r["dmg"]) for r in rows]
    p, n = 3, len(rows)
    M = [[sum(X[i][a] * X[i][b] for i in range(n)) for b in range(p)] +
         [sum(X[i][a] * Y[i] for i in range(n))] for a in range(p)]
    for c in range(p):
        piv = max(range(c, p), key=lambda r_: abs(M[r_][c]))
        M[c], M[piv] = M[piv], M[c]
        d = M[c][c]
        if abs(d) < 1e-12:
            return None
        M[c] = [v / d for v in M[c]]
        for r_ in range(p):
            if r_ != c:
                f = M[r_][c]
                M[r_] = [v - f * w for v, w in zip(M[r_], M[c])]
    k = [M[i][p] for i in range(p)]
    my = sum(Y) / n
    ssr = sum((Y[i] - sum(k[a] * X[i][a] for a in range(p))) ** 2 for i in range(n))
    sst = sum((y - my) ** 2 for y in Y)
    return {"a": math.exp(k[0]), "b": k[1], "c": k[2],
            "r2": (1 - ssr / sst) if sst else 0.0, "n": n}


def band_of(ratios):
    """Допуск — разброс самих книжных стволов, и ни на волос уже.

    Берётся большее из двух: две сигмы и **наибольшее книжное отклонение**.
    Второе слагаемое не украшение. Без него допуск выходил 1.24, а книжный
    Gauss Rifle отклоняется от собственной кривой на 1.30 — и проверка
    браковала бы ствол сеттинга, скопированный с него один в один.
    Правило простое: пока модель не объясняет книгу лучше, она не вправе
    требовать от автора большего, чем от книги."""
    if len(ratios) < 3:
        return 1.5
    sd = statistics.pstdev([math.log(r) for r in ratios])
    worst = max(max(r, 1 / r) for r in ratios)
    return max(1.15, math.exp(2 * sd), worst)


def main():
    AMMO = load_ammo()
    R = load(sections=None)
    em = [r for r in R if weapon_family(r, AMMO) == "em" and r["dmg"] and r["wt"]]

    core = [r for r in em
            if not EXCLUDE.search(r["name"])
            and r["section"] not in EXCLUDE_SECTION
            and caliber(r) and caliber(r) <= MAX_CALIBER]
    if len(core) < 6:
        sys.exit(f"ускорителей в выборке всего {len(core)} — проверь books/")

    m = fit2(core)
    by_cal = fit1([caliber(r) for r in core], [r["dmg"] for r in core])
    by_wt = fit1([r["wt"] for r in core], [r["dmg"] for r in core])
    ratios = [r["dmg"] / (m["a"] * caliber(r) ** m["b"] * r["wt"] ** m["c"])
              for r in core]
    band = band_of(ratios)

    print(f"источник: {SRC}")
    print(f"электромагнитных стволов в книгах: {len(em)}, "
          f"в выборке ускорителя: {len(core)}\n")
    print(f"{'ствол':30}{'клб':>6}{'вес':>7}{'урон':>7}{'модель':>8}{'откл.':>8}")
    for r, ratio in sorted(zip(core, ratios), key=lambda p: p[0]["wt"]):
        pred = m["a"] * caliber(r) ** m["b"] * r["wt"] ** m["c"]
        print(f"{r['name'][:30]:30}{caliber(r):6g}{r['wt']:7g}{r['dmg']:7g}"
              f"{pred:8.1f}{ratio:7.2f}x")
    print()
    print(f"  принято:    урон = {m['a']:.4f} * калибр^{m['b']:.3f} * "
          f"вес^{m['c']:.3f}   R^2 = {m['r2']:.3f}")
    print(f"  отвергнуто: только калибр R^2 = {by_cal['r2']:.3f}, "
          f"только вес R^2 = {by_wt['r2']:.3f}")
    print(f"  допуск: {band:.2f}x  "
          f"(разброс книжных {min(ratios):.2f}..{max(ratios):.2f})")

    # ---- полосы для того, что кривой не проверяется
    needles = [r for r in em if re.search(r"needle", r["name"], re.I) and r["dmg"]]
    gyro = [r for r in load(sections=("GYROC",)) if r["dmg"]]
    shot = [r for r in R if r["section"] == "SHOTGUN"
            and weapon_family(r, AMMO) == "powder" and r["dmg"]]

    print(f"\nигольники ({len(needles)}): урон "
          f"{min(r['dmg'] for r in needles):g}..{max(r['dmg'] for r in needles):g}"
          f" — полоса, а не кривая")
    import collections
    gcount = collections.Counter(r["dmg_text"] for r in gyro)
    gyro_dmg, gyro_n = gcount.most_common(1)[0]
    print(f"гирганы ({len(gyro)}): {dict(gcount)} — "
          f"профиль кампании {gyro_dmg} ({gyro_n} из {len(gyro)})")

    L = [
        "# Кривая урона электромагнитного оружия.",
        "# СГЕНЕРИРОВАНО скриптом скрипты/derive_curve.py — руками не править.",
        f"# Источник: {SRC}",
        "#",
        "# Пороху кривая не нужна: его урон задаёт патрон, и проверяется он",
        "# по данные/cartridges.yaml (решения 0010 и 0013). Держать вторую,",
        "# более слабую модель для того же самого — значит однажды",
        "# воспользоваться не той.",
        "#",
        "# У гаусса урон задают ДВА показателя, а не один:",
        f"#   только калибр       R^2 = {by_cal['r2']:.3f}",
        f"#   только вес          R^2 = {by_wt['r2']:.3f}",
        f"#   калибр и вес        R^2 = {m['r2']:.3f}",
        "#",
        "# Три книжных ствола весом ровно 20 фунтов: 4 мм дают 23, 7 мм — 42,",
        "# 10 мм — 52.5. Прежняя модель звала этот разброс шумом и отключала",
        "# проверку выше 20 фунтов. Это был не шум, а калибр.",
        "",
        "curves:",
        "  gauss:",
        "    predictor: caliber_and_weight",
        "    formula: \"урон = a * калибр^b * вес^c\"",
        f"    a: {m['a']:.4f}",
        f"    b: {m['b']:.4f}",
        f"    c: {m['c']:.4f}",
        f"    r2: {m['r2']:.4f}",
        # округление вверх: допуск, записанный с усечением, оказывается
        # на волос уже собственного книжного разброса — и первым же ловит
        # ствол, скопированный с книги один в один
        f"    tolerance: {math.ceil(band * 1000) / 1000:.3f}",
        f"    sample: {m['n']}",
        f"    rejected: {{caliber_only_r2: {by_cal['r2']:.4f}, "
        f"weight_only_r2: {by_wt['r2']:.4f}}}",
        "",
        "# Семейства, которым кривая не считается: урон задан не ускорителем.",
        "fixed_profiles:",
    ]
    if gyro:
        L += ["  gyroc:",
              "    source: \"Ultra-Tech стр. 145 и таблицы гирганов\"",
              f"    dmg: \"{gyro_dmg}\"",
              f"    sample: {gyro_n}",
              f"    seen: {dict(gcount)}",
              "    note: >",
              "      Урон несёт ракета, ствол на него не влияет. Профиль взят",
              "      преобладающий: единственное отступление — MBA Gyrojet ТУ7,",
              "      музейный образец вековой давности, а не норма ТУ9+."]
    if needles:
        L += ["  needler:",
              "    source: \"Ultra-Tech, игольники\"",
              f"    lo: {min(r['dmg'] for r in needles):g}",
              f"    hi: {max(r['dmg'] for r in needles):g}",
              f"    sample: {len(needles)}",
              "    note: >",
              "      Игольник не слабая гауссовка, а отдельный класс: кидает",
              "      дротик, и низкий урон у него замысел — платят за впрыск",
              "      и бронебойность. Три образца — не выборка для регрессии,",
              "      поэтому полоса.",
              ]
    if shot:
        L += ["  shotgun:",
              "    source: \"Basic Set стр. 279 (12G), Ultra-Tech стр. 138 (18.5mmPC)\"",
              "    basic_12g: \"1d+1 pi, RoF x9, Rcl 1, дальность 50/125\"",
              "    ultratech: \"4d+4 pi++, Rcl 4, дальность 100/500\"",
              f"    sample: {len(shot)}",
              "    note: \"две несовместимые модели; какая принята — "
              "meta.shotgun_model в данные/weapons.yaml\""]

    L += ["", "# Книжные образцы, на которых стоит модель.", "reference:"]
    for r in sorted(core, key=lambda r: (caliber(r), r["wt"])):
        L.append(f"  - {{name: \"{r['name']}\", cls: gauss, "
                 f"caliber: {caliber(r):g}, dmg: {r['dmg']:g}, "
                 f"weight: {r['wt']:g}, section: \"{r['section']}\"}}")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"\nзаписано: {OUT}")


if __name__ == "__main__":
    main()
