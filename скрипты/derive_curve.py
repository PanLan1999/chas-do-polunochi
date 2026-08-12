#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Выводит кривую урона обычного огнестрела из таблиц Ultra-Tech.

Пишет коэффициенты в данные/curve_guns.yaml, оттуда их читает
скрипты/validate_weapons.py.

## Что было не так

В validate_weapons.py стоял плоский порог: урон на фунт больше 6 — замечание.
Порог был помечен авторским TODO и взят на глаз. Он неверен принципиально:
у книжного Holdout Pistol отношение 7.0, то есть Ultra-Tech забраковал бы
сам себя.

## Почему вес плохой предиктор

Отношение урон/вес не постоянно и падает с ростом оружия: у пистолета 4-7,
у штурмовой винтовки около 3, у противоматериальной 1.75, у 25-мм 0.92.
Хуже того, при одном весе урон различается кратно: при 3 фунтах Magnum 15мм
даёт 15.0, а Machine Pistol 10мм — 10.5. Вес несёт механизм, магазин и ствол,
а урон определяется калибром и метательным зарядом.

## Что вместо этого

Урон подгоняется по калибру, отдельно для пистолетного класса и для
винтовочного. Разделение принципиально: один и тот же калибр даёт разный урон
в зависимости от заряда и длины ствола — 10mmCLP даёт 3d, 10mmCL даёт 7d,
10mmCLR даёт 9d. Смешивать их в одну выборку нельзя.

Из выборки исключены гранатомёты (урон наносит граната, а не ствол),
гатлинги и станковое (вес уходит в механизм), дробовики (иная модель урона
через множественные снаряды).

Полосу допуска задаёт не вкус, а разброс самих книжных стволов: границей
берётся кратность, накрывающая почти весь книжный разброс. Кривая не строже
к авторским стволам, чем Ultra-Tech к своим.

    python скрипты/index_books.py     # сначала собрать индекс
    python скрипты/derive_curve.py
"""
import re, sys, math, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IDX = ROOT / "аудит" / "books_index" / "ultra-tech.txt"
OUT = ROOT / "данные" / "curve_guns.yaml"

# Семейства оружия лежат в Ultra-Tech на разных страницах и живут по разным
# законам. Порох и гаусс получают каждый свою кривую: у гаусса иной механизм
# разгона, и мерить его пороховой кривой — то же самое, что мерить винтовку
# пистолетной.
FAMILIES = {
    "powder": (137, 138),       # обычные смоллармы
    "gauss":  (142, 143),       # Electromagnetic Gun Table
}
PAGES = tuple(sorted(set(p for ps in FAMILIES.values() for p in ps)))
SRC = "Ultra-Tech, стр. 137, 138 (порох), 142, 143 (гаусс)"

# Дробовики и гирганы кривой не проверяются, и это не лень.
# Дробовик бьёт множественными снарядами: урон задаёт не ствол, а картечина,
# и профиль берётся из книги целиком (Basic Set стр. 279, 12G: 1d+1 pi x9).
# У гиргана урон несёт сама ракета, а не ствол: все гирганы Ultra-Tech стр. 145
# дают 6d pi++ независимо от размера пусковой — от холдаута в четверть фунта
# до двенадцатифунтового ручника. Поэтому и то, и другое проверяется
# сверкой с эталонным профилем, а не регрессией.
FIXED_PROFILES = {
    "gyroc": {
        "source": "Ultra-Tech стр. 145",
        "dmg": "6d pi++",
        "note": "урон несёт ракета, ствол на него не влияет",
    },
    "shotgun": {
        "source": "Basic Set стр. 279 (12G), Ultra-Tech стр. 138 (18.5mmPC)",
        "basic_12g": "1d+1 pi, RoF x9, Rcl 1, дальность 50/125",
        "ultratech": "4d+4 pi++, Rcl 4, дальность 100/500",
        "note": "две несовместимые модели; сеттинг выбрал книжную из Basic Set",
    },
}

# маркер может нести пометку «(номер восстановлен)» — якорь на конец строки нельзя
PAGE_RE = re.compile(r"^=== стр\. (-?\d+) ===")

# Страницы 137-138 извлекаются построчно, 142-143 — по одному полю на строку.
# Поэтому текст страницы сначала схлопывается в одну строку, а разделы
# и статблоки ищутся уже в ней. Иначе гаусс-таблица не разбирается вовсе.
SECTION_RE = re.compile(r"GUNS?\s*\(([A-Z ]+)\)|GUNNER\s*\(([A-Z ]+)\)")
ROW_RE = re.compile(
    r"(?P<tl>\d{1,2})\s+"
    r"(?P<name>[A-Z][A-Za-z0-9 .'’\-]{2,40}),\s*"
    r"(?P<cal>[\d.]+)\s*mm(?P<prop>[A-Z]*)\s*"
    r"(?P<dice>\d+)d(?P<mod>[+-]\d+)?"
    r"(?:\s*[¥x×]\s*(?P<mult>\d+))?"
    r"(?:\s*\((?P<div>[\d.]+)\))?\s*"
    r"(?P<type>pi[+\-]{0,2}|cr|imp|cut|burn)\s+"
    r"(?P<acc>\d+(?:\+\d+)?)\s+"
    r"(?P<range>[\d,]+/[\d,]+)\s+"
    r"(?P<weight>[\d.]+)/(?P<ammo>[\d.]+)"
)

# ствол не наносит урон сам / вес уходит в механизм / иная модель урона
EXCLUDE_NAME = re.compile(
    r"grenade launcher|gatling|minigun|chaingun|cannon|mortar|tank|splat|"
    r"support weapon|close assault|emgl|"
    # Игольники — отдельный класс, а не слабые гауссовки. Они кидают дротик,
    # и низкий урон у них замысел: платят за бронебойность и за впрыск, а не
    # за поражение. В общей выборке Gauss Needle Rifle даёт отклонение 0.49x
    # и тянет кривую вниз, наказывая нормальные гауссовки.
    r"needle", re.I)
EXCLUDE_SECTION = {"SHOTGUN", "GRENADE LAUNCHER", "LAW", "LIGHT MACHINE GUN", "LMG"}

PISTOL_SECTIONS = {"PISTOL", "SMG"}     # короткий ствол, пистолетный заряд

# Патрон, а не класс ствола. Это видно прямо в таблице Ultra-Tech:
# Heavy Pistol (PISTOL) и Machine Pistol (SMG) оба под 10mmCLP и оба дают 3d.
# Тот же калибр под винтовочным зарядом даёт втрое больше: 10mmCL — 7d,
# 10mmCLR — 9d. Поэтому кривая строится по калибру ОТДЕЛЬНО ДЛЯ КАЖДОГО
# ЗАРЯДА, а не по классу оружия.
#
# Payload Rifle 25mmCL из выборки исключён: он несёт заряд, а не пулю,
# и потому даёт меньше пятнадцатимиллиметровой (35 против 52.5).
# Это не выброс, это другое оружие под тем же обозначением заряда.
PROP_CLASSES = {"CLP": "clp", "CL": "cl", "CLR": "clr"}
PAYLOAD = re.compile(r"payload", re.I)


def page_texts():
    """{номер страницы: текст в одну строку}. Только проза, без секции таблиц."""
    if not IDX.exists():
        sys.exit(f"нет индекса {IDX} — собери: python скрипты/index_books.py")
    out, cur, buf = {}, None, []
    for line in IDX.read_text(encoding="utf-8").split("\n"):
        m = PAGE_RE.match(line)
        if m:
            if cur is not None:
                out[cur] = " ".join(buf)
            cur, buf = int(m.group(1)), []
            continue
        if line.startswith("--- строки таблиц ---"):
            if cur is not None:
                out[cur] = " ".join(buf)
            cur = None
            continue
        if cur is not None:
            buf.append(line.strip())
    if cur is not None:
        out[cur] = " ".join(buf)
    return out


def load_rows():
    texts = page_texts()
    rows = []
    for family, pages in FAMILIES.items():
        for pg in pages:
            body = texts.get(pg, "")
            if not body:
                continue
            # где начинается каждый раздел — чтобы приписать статблок к нему
            marks = [(m.start(), (m.group(1) or m.group(2) or "").strip())
                     for m in SECTION_RE.finditer(body)]
            for m in ROW_RE.finditer(body):
                section = ""
                for pos, nm in marks:
                    if pos < m.start():
                        section = nm
                    else:
                        break
                name = m.group("name").strip()
                if EXCLUDE_NAME.search(name) or section in EXCLUDE_SECTION:
                    continue
                dice = int(m.group("dice")); mod = int(m.group("mod") or 0)
                dmg = (dice * 3.5 + mod) * int(m.group("mult") or 1)
                wt = float(m.group("weight")); cal = float(m.group("cal"))
                if min(dmg, wt, cal) <= 0:
                    continue
                prop = m.group("prop") or "-"
                if family == "gauss":
                    cls = "gauss"
                elif PAYLOAD.search(name):
                    cls = "payload"          # несёт заряд, а не пулю
                else:
                    cls = PROP_CLASSES.get(prop, "прочее")
                rows.append({"name": name, "tl": int(m.group("tl")), "caliber": cal,
                             "prop": prop, "dmg": dmg, "weight": wt,
                             "section": section, "cls": cls, "family": family})
    # один и тот же ствол встречается в прозе дважды (колонка и подпись)
    seen, uniq = set(), []
    for r in rows:
        key = (r["name"], r["caliber"], r["dmg"])
        if key in seen:
            continue
        seen.add(key); uniq.append(r)
    return uniq


def fit(xs, ys):
    """Наименьшие квадраты log(y) = log(a) + b*log(x). Возвращает a, b, R^2."""
    lx = [math.log(v) for v in xs]; ly = [math.log(v) for v in ys]
    n = len(lx); mx = sum(lx) / n; my = sum(ly) / n
    sxx = sum((x - mx) ** 2 for x in lx)
    if sxx == 0:
        return math.exp(my), 0.0, 0.0
    b = sum((x - mx) * (y - my) for x, y in zip(lx, ly)) / sxx
    loga = my - b * mx
    ss_res = sum((y - (loga + b * x)) ** 2 for x, y in zip(lx, ly))
    ss_tot = sum((y - my) ** 2 for y in ly)
    return math.exp(loga), b, (1 - ss_res / ss_tot if ss_tot else 0.0)


def band_of(ratios):
    """Полоса допуска: две сигмы разброса книжных стволов в логарифме."""
    if len(ratios) < 3:
        return 1.5
    sd = statistics.pstdev([math.log(r) for r in ratios])
    return max(1.15, math.exp(2 * sd))


def analyse(rows, cls):
    """Строит обе модели и выбирает ту, что лучше объясняет данные.

    Предиктор не назначается заранее: у пистолетов выигрывает калибр,
    у винтовок — вес. Навязывать один и тот же означало бы подгонять
    данные под замысел."""
    sub = [r for r in rows if r["cls"] == cls]
    if len(sub) < 3:
        return None
    ac, bc, r2c = fit([r["caliber"] for r in sub], [r["dmg"] for r in sub])
    aw, bw, r2w = fit([r["weight"] for r in sub], [r["dmg"] for r in sub])

    by_caliber = r2c >= r2w
    pred_key = "caliber" if by_caliber else "weight"
    a, b, r2 = (ac, bc, r2c) if by_caliber else (aw, bw, r2w)
    other = {"predictor": "weight" if by_caliber else "caliber",
             "a": aw if by_caliber else ac,
             "b": bw if by_caliber else bc,
             "r2": r2w if by_caliber else r2c}

    ratios = [r["dmg"] / (a * r[pred_key] ** b) for r in sub]
    return {"cls": cls, "rows": sub, "predictor": pred_key,
            "a": a, "b": b, "r2": r2, "other": other,
            "ratios": ratios, "band": band_of(ratios)}


def main():
    rows = load_rows()
    if len(rows) < 8:
        sys.exit(f"разобрано всего {len(rows)} стволов — проверь PAGES и ROW_RE")

    print(f"разобрано стволов Ultra-Tech: {len(rows)}   источник: {SRC}\n")
    models = []
    for cls, title in (("clp", "ПАТРОН CLP — пистолетный безгильзовый"),
                       ("cl",  "ПАТРОН CL — винтовочный безгильзовый"),
                       ("gauss", "ГАУСС — ускоритель, а не патрон")):
        m = analyse(rows, cls)
        if not m:
            print(f"{title}: образцов мало, кривая не строится\n"); continue
        models.append(m)
        pk = m["predictor"]
        pname = "калибр" if pk == "caliber" else "вес"
        print(f"--- {title} ({len(m['rows'])} стволов, предиктор: {pname}) ---")
        print(f"{'ствол':30}{'клб':>6}{'вес':>6}{'заряд':>7}{'урон':>7}{'кривая':>8}{'откл.':>8}")
        for r, ratio in sorted(zip(m["rows"], m["ratios"]), key=lambda p: p[0][pk]):
            pred = m["a"] * r[pk] ** m["b"]
            print(f"{r['name'][:30]:30}{r['caliber']:6.1f}{r['weight']:6.1f}{r['prop']:>7}"
                  f"{r['dmg']:7.1f}{pred:8.1f}{ratio:7.2f}x")
        o = m["other"]
        oname = "калибр" if o["predictor"] == "caliber" else "вес"
        print(f"\n  принято:  урон = {m['a']:.3f} * {pname}^{m['b']:.3f}   R^2 = {m['r2']:.3f}")
        print(f"  отвергнуто: урон = {o['a']:.3f} * {oname}^{o['b']:.3f}   R^2 = {o['r2']:.3f}")
        print(f"  допуск: {m['band']:.2f}x  "
              f"(разброс книжных {min(m['ratios']):.2f}..{max(m['ratios']):.2f})\n")

    lines = [
        "# Кривая урона обычного огнестрела.",
        "# СГЕНЕРИРОВАНО скриптом скрипты/derive_curve.py — руками не править.",
        f"# Источник: {SRC}",
        "#",
        "# Предиктор не назначен заранее, а выбран по данным: строятся обе модели,",
        "# берётся та, у которой R^2 выше. У пистолетов выигрывает калибр,",
        "# у винтовок — вес. Поле predictor указывает, что взято.",
        "# Пистолетный и винтовочный класс разделены — один калибр даёт разный",
        "# урон при разном заряде (10mmCLP = 3d, 10mmCL = 7d, 10mmCLR = 9d).",
        "#",
        "# Допуск — две сигмы разброса самих книжных стволов: проверка не строже",
        "# к авторским стволам, чем Ultra-Tech к своим.",
        "",
        "curves:",
    ]
    for m in models:
        o = m["other"]
        lines += [
            f"  {m['cls']}:",
            f"    predictor: {m['predictor']}",
            f"    a: {m['a']:.4f}",
            f"    b: {m['b']:.4f}",
            f"    r2: {m['r2']:.4f}",
            f"    tolerance: {m['band']:.3f}",
            f"    sample: {len(m['rows'])}",
            f"    rejected: {{predictor: {o['predictor']}, a: {o['a']:.4f}, "
            f"b: {o['b']:.4f}, r2: {o['r2']:.4f}}}",
        ]
    lines += ["", "# Семейства, которые кривой не проверяются: урон задан не стволом.",
              "fixed_profiles:"]
    for name, spec in FIXED_PROFILES.items():
        lines.append(f"  {name}:")
        for k, v in spec.items():
            lines.append(f"    {k}: \"{v}\"")

    lines += ["", "reference:"]
    for r in sorted(rows, key=lambda r: (r["cls"], r["caliber"])):
        lines.append(f"  - {{name: \"{r['name']}\", cls: {r['cls']}, "
                     f"caliber: {r['caliber']}, prop: {r['prop']}, "
                     f"dmg: {r['dmg']}, weight: {r['weight']}}}")

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"записано: {OUT}")


if __name__ == "__main__":
    main()
