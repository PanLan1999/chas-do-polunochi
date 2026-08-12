#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Выводит модель формы оружия — данные/weapon_form.yaml.

Патрон задаёт урон, отдачу и дальность (данные/cartridges.yaml).
Остальное принадлежит самому стволу, и определяется оно так:

    ST    — вес и хват      (одноручное / двуручное / станковое)
    Bulk  — вес
    Acc   — класс оружия
    цена  — вес И ТУ

Статблоки читает скрипты/book_guns.py из сводных таблиц Weapon Tables.
Числа руками не вписываются — иначе через полгода никто не вспомнит,
откуда они.

    python скрипты/derive_form.py

## Что изменилось с приходом Weapon Tables

Прежде разбор шёл регулярным выражением по основным книгам и вытаскивал
185 статблоков из примерно четырёхсот; какие терялись — никто не знал.
Сводные таблицы дают 268 стволов огнестрела, разобранных по столбцам,
и три вывода поменялись:

**Цену определяет не только вес, но и ТУ.** Прежняя модель считала цену
по одному весу и обучалась на выборке, где две трети стволов — ТУ5-8.
Поэтому ТУ10 она оценивала по цене дульнозарядного ружья, и весь каталог
сеттинга выглядел «дороже книжного в 5-14 раз». Внутри одного класса при
одном весе книга даёт: пистолет ТУ5 $280, ТУ10 $800; винтовка ТУ5 $500,
ТУ10 $5050. Каждая ступень ТУ — примерно x1.3. С ТУ в модели R^2 растёт
с 0.70 до 0.76, а замечаний по цене в каталоге становится 3 вместо 30.

**Полоса Acc сузилась и стала осмысленной.** В прежнюю выборку винтовок
затесался ствол с Acc 0, и полоса растянулась до 0..7 — проверка не ловила
ничего. Теперь у винтовок 1..7 при p5..p95 = 2..6, и полоса берётся
процентильная, а не «минимум-максимум».

**Вес патрона перестал быть списком из десяти чисел.** Таблица боеприпасов
Ultra-Tech разбирается целиком, и в ней 27 патронов с весом и ценой
выстрела. Заодно нашлась ошибка переписывания: 5.7mmCL стоял как 0.013,
в книге 0.009.
"""
import math, collections, statistics, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from book_guns import load, load_ammo, FIREARM

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "данные" / "weapon_form.yaml"

CLASSES = ("PISTOL", "SMG", "RIFLE", "SHOTGUN", "LMG", "MACHINE GUN", "CANNON")


def fit(xs, ys, min_n=6):
    """Степенная регрессия y = a * x^b по логарифмам."""
    pts = [(x, y) for x, y in zip(xs, ys) if x and y and x > 0 and y > 0]
    if len(pts) < min_n:
        return None
    lx = [math.log(p[0]) for p in pts]
    ly = [math.log(p[1]) for p in pts]
    n = len(lx); mx = sum(lx) / n; my = sum(ly) / n
    sxx = sum((x - mx) ** 2 for x in lx)
    if sxx == 0:
        return None
    b = sum((x - mx) * (y - my) for x, y in zip(lx, ly)) / sxx
    la = my - b * mx
    ssr = sum((y - (la + b * x)) ** 2 for x, y in zip(lx, ly))
    sst = sum((y - my) ** 2 for y in ly)
    return {"a": math.exp(la), "b": b, "r2": (1 - ssr / sst) if sst else 0.0,
            "n": len(pts)}


def fit_l1(rows, y, use_rcl=False):
    """Подбор ST = a * вес^b * Rcl^c по медиане ошибки, а не по логарифмам.

    Обычная регрессия в логарифмах здесь врёт. ST — маленькое целое от 1
    до 60, и в выборке есть карманные стволы в 0.1 фунта с ST 1: в
    логарифмической шкале они весят столько же, сколько станковый пулемёт,
    и тянут кривую на себя. Замер: подгонка по логарифмам даёт медианную
    ошибку 1.44 единицы ST, подгонка по медиане — 0.51.

    Отдача входит потому, что ST в GURPS — это и удержать, и погасить.
    Она уменьшает ошибку вдвое: 0.51 -> 0.27 у одноручных."""
    pts = [r for r in rows if r.get("wt") and y(r)]
    if len(pts) < 6:
        return None
    best = None
    for b in [i / 100 for i in range(5, 61)]:
        for c in ([i / 100 for i in range(0, 76, 5)] if use_rcl else [0.0]):
            xs = [r["wt"] ** b * ((r["rcl"] or 1) ** c) for r in pts]
            a = statistics.median(y(r) / x for r, x in zip(pts, xs))
            e = statistics.median(abs(y(r) - a * x) for r, x in zip(pts, xs))
            if best is None or e < best[0]:
                best = (e, a, b, c)
    e, a, b, c = best
    off = sum(1 for r, x in zip(pts, [r["wt"] ** b * ((r["rcl"] or 1) ** c)
                                      for r in pts]) if abs(y(r) - a * x) > 2)
    return {"a": a, "b": b, "rcl": c, "err": e, "n": len(pts),
            "off": round(off / len(pts), 3)}


def fit_cost(rows):
    """Цена = (база + за фунт x вес) x k^(ТУ-10). Не степенная — линейная.

    Степенная кривая по весу — первое, что приходит в голову, и она врёт
    на обоих концах. Внизу: книжный Gauss Minineedler весит 0.1 фунта и
    стоит $800, а кривая давала ему $73 — она не знает, что у ствола есть
    цена самого механизма, не зависящая от размера. Вверху она тянется
    за наличием у книги наплечных пушек по $600 000.

    Линейная модель с порогом описывает книгу заметно лучше:

        степенная  медиана ошибки x1.67, у ЭМx2.51
        линейная   медиана ошибки x1.51, у ЭМx1.13

    ТУ входит множителем: технология умножает цену, а не прибавляет.
    Подбор идёт по медиане ОТНОСИТЕЛЬНОЙ ошибки — цены разнесены на четыре
    порядка, и обычный МНК смотрел бы только на самые дорогие стволы."""
    pts = [r for r in rows if r.get("cost") and r.get("wt") and r["cost"] > 0]
    if len(pts) < 10:
        return None
    best = None
    for c0 in range(0, 1600, 50):
        for c1 in range(20, 1200, 20):
            for k in (1.15, 1.2, 1.25, 1.3, 1.35, 1.4):
                e = [abs(math.log(((c0 + c1 * r["wt"]) * k ** (r["tl"] - 10))
                                  / r["cost"])) for r in pts]
                m = statistics.median(e)
                if best is None or m < best[0]:
                    best = (m, c0, c1, k, e)
    m, c0, c1, k, e = best
    return {"base": c0, "per_lb": c1, "tl": k, "err": math.exp(m),
            "off5": round(sum(1 for x in e if x > math.log(5)) / len(pts), 3),
            "n": len(pts)}


def quant(vals, p):
    v = sorted(vals)
    if not v:
        return None
    i = (len(v) - 1) * p
    lo = int(i); hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (i - lo)


def main():
    R = load()
    if len(R) < 150:
        raise SystemExit(f"разобрано всего {len(R)} статблоков — "
                         f"проверь books/ и скрипты/book_guns.py")
    print(f"разобрано книжных статблоков огнестрела: {len(R)}")
    print(f"  {dict(collections.Counter(r['book'][8:-4] for r in R))}\n")

    # ---- ST: вес, хват и отдача
    st = {}
    for g in ("one_handed", "two_handed", "mounted"):
        sub = [r for r in R if r["grip"] == g and r["st"]]
        f = fit_l1(sub, lambda r: r["st"], use_rcl=True)
        if f:
            st[g] = f
            print(f"ST {g:12} ST = {f['a']:.2f} * вес^{f['b']:.2f} * "
                  f"Rcl^{f['rcl']:.2f}   медиана ошибки {f['err']:.2f}  "
                  f"n={f['n']}  мимо на 2+: {f['off']:.0%}")

    # ---- Гирган мерится отдельно. Модель ST выведена на оружии, которое
    # отдачей нагружает руку; у гиргана отдачи нет вовсе (Rcl 1, снаряд —
    # ракета), и модель занижает ему ST вдвое. Книга при этом даёт ровно
    # обратное: Gyroc Pistol весит 1 фунт и требует ST 9. Держать пусковую
    # трубу с ракетой тяжелее, чем весит труба.
    gyro = [r for r in load(sections=("GYROC",)) if r["st"]]
    gyro_st = None
    if len(gyro) >= 5:
        vals = [r["st"] for r in gyro]
        gyro_st = {"lo": min(vals), "hi": max(vals), "n": len(vals)}
        print(f"\nГИРГАН        ST {gyro_st['lo']}..{gyro_st['hi']} "
              f"на весах {min(r['wt'] for r in gyro):g}..{max(r['wt'] for r in gyro):g} "
              f"фунта — полоса, а не кривая (n={gyro_st['n']})")

    # ---- Тяжёлый электромагнит: выше 20 фунтов вес урона не предсказывает.
    # Это видно прямо в книге: при одном весе 20 фунтов Gauss LSW даёт 23,
    # Sniper Railgun 42, Portable Railgun 52.5 — разброс 2.3 раза. Решает
    # не масса, а роль: поддержка или бронебойный. Поэтому вместо кривой
    # берётся полоса того, что книга вообще показывает в этом весе.
    # Наплечное и станковое считаются вместе, наземная пушка в 4000 фунтов
    # отброшена — на ней проверять нечего.
    heavy = [r for r in R if r["family"] == "em" and 15 <= r["wt"] <= 100
             and r["dmg"]]
    gauss_heavy = None
    if len(heavy) >= 5:
        d = [r["dmg"] for r in heavy]
        gauss_heavy = {"wt_lo": min(r["wt"] for r in heavy),
                       "wt_hi": max(r["wt"] for r in heavy),
                       "lo": min(d), "hi": max(d), "n": len(heavy)}
        print(f"\nТЯЖЁЛЫЙ ЭМ    {gauss_heavy['wt_lo']:g}..{gauss_heavy['wt_hi']:g} "
              f"фунта — урон {gauss_heavy['lo']:g}..{gauss_heavy['hi']:g} "
              f"(n={gauss_heavy['n']}); вес внутри этой полосы не решает ничего")

    # ---- Bulk: вес
    bulk = fit_l1([r for r in R if r["bulk"]], lambda r: -r["bulk"])
    print(f"\nBULK          -Bulk = {bulk['a']:.2f} * вес^{bulk['b']:.2f}   "
          f"медиана ошибки {bulk['err']:.2f}  n={bulk['n']}  "
          f"мимо на 2+: {bulk['off']:.0%}")

    # ---- Цена: база, вес и ТУ, по семействам.
    # Электромагнитный ствол стоит втрое дороже порохового за фунт: платят
    # за ускоритель и питание. Одной моделью они не описываются.
    cost = {}
    print("\nЦЕНА (линейная с порогом, подбор по медиане относительной ошибки):")
    for famk in ("powder", "em"):
        sub = [r for r in R if r["family"] == famk]
        c = fit_cost(sub)
        if not c:
            continue
        cost[famk] = c
        print(f"   {famk:7} цена = (${c['base']} + ${c['per_lb']}/фунт x вес)"
              f" x {c['tl']}^(ТУ-10)   медиана x{c['err']:.2f}  "
              f"мимо впятеро {c['off5']:.0%}  n={c['n']}")

    # ---- Acc и RoF: свойство класса И семейства.
    #
    # Электромагнитный ствол не имеет ни отдачи, ни газоотвода, и книга
    # платит ему за это точностью: Gauss Rifle — Acc 7 при пороховых
    # винтовках 1..6, Gauss LSW — Acc 7 и RoF 20 при пулемётных 5 и 7..20.
    # Пока полоса считалась по всей выборке, где 90% пороха, каждая
    # книжно-верная гауссовка выглядела нарушением.
    #
    # Электромагнитных стволов в книгах всего семнадцать — процентиль по
    # ним не считается. Поэтому полоса ЭМ строится как объединение: полоса
    # своего класса по пороху плюс всё, что книга показала у ЭМ.
    def band(vals):
        return {"base": int(statistics.median(vals)),
                "lo": int(math.floor(quant(vals, 0.05))),
                "hi": int(math.ceil(quant(vals, 0.95))),
                "hard": [min(vals), max(vals)], "n": len(vals)}

    acc, rof_by = {}, {}
    print("\nACC и RoF по классу и семейству:")
    for s in CLASSES:
        sub_all = [r for r in R if r["section"] == s]
        pw = [r for r in sub_all if r["family"] == "powder"]
        em = [r for r in sub_all if r["family"] == "em"]
        for key, store in (("acc", acc), ("rof", rof_by)):
            vals_pw = [r[key] for r in pw if r.get(key) is not None]
            if len(vals_pw) < 5:
                continue
            b = band(vals_pw)
            if key == "acc":
                sc = [r["acc_scope"] for r in pw if r["acc_scope"]]
                b["scope"] = int(statistics.median(sc)) if sc else 0
            entry = {"powder": b}
            vals_em = [r[key] for r in em if r.get(key) is not None]
            if vals_em:
                # объединение: у ЭМ мало образцов, но каждый — книжный факт
                e = {"base": int(statistics.median(vals_em)),
                     "lo": min(b["lo"], min(vals_em)),
                     "hi": max(b["hi"], max(vals_em)),
                     "hard": [min(b["hard"][0], min(vals_em)),
                              max(b["hard"][1], max(vals_em))],
                     "n": len(vals_em), "basis": "порох плюс книжные ЭМ"}
                if key == "acc":
                    e["scope"] = b.get("scope", 0)
                entry["em"] = e
            store[s] = entry
        if s in acc:
            a = acc[s]["powder"]
            em_txt = ""
            if "em" in acc[s]:
                em_txt = (f"   ЭМ {acc[s]['em']['lo']}..{acc[s]['em']['hi']} "
                          f"(n={acc[s]['em']['n']})")
            print(f"   {s:13} Acc порох {a['lo']}..{a['hi']} "
                  f"(база {a['base']}, n={a['n']}){em_txt}")
        if s in rof_by:
            v = rof_by[s]["powder"]
            em_txt = ""
            if "em" in rof_by[s]:
                em_txt = (f"   ЭМ {rof_by[s]['em']['lo']}..{rof_by[s]['em']['hi']}")
            print(f"   {s:13} RoF порох {v['lo']}..{v['hi']} "
                  f"(медиана {v['base']}){em_txt}")

    # ---- LC: правовая категория роли (Basic Set стр. 267)
    lc_by = {}
    for s in CLASSES:
        sub = [r["lc"] for r in R if r["section"] == s and r["lc"] is not None]
        if len(sub) >= 3:
            c = collections.Counter(sub)
            lc_by[s] = {"typical": c.most_common(1)[0][0],
                        "share": round(c.most_common(1)[0][1] / len(sub), 2),
                        "seen": sorted(c), "n": len(sub)}
    print("\nLC по классам:")
    for s, v in lc_by.items():
        print(f"   {s:14} обычно LC{v['typical']}  ({v['share']:.0%} случаев), "
              f"встречается {v['seen']}")

    # ---- Shots: вес снаряжённого магазина против суммы патронов.
    # Считается только по химическому боеприпасу — тому, который и стоит
    # в сеттинге. Игольники и пневматика мерялись бы этой же меркой неверно:
    # у Wrist Needler «магазин» весит вчетверо меньше самих дротиков (x0.24),
    # потому что это кассета, а не коробка с пружиной. Смешанная выборка
    # роняла множитель пистолета с 2.17 до 1.45 и портила проверку.
    # Множитель принадлежит ПАТРОНУ, а не классу ствола. Проверяется тем же
    # приёмом, что и всё остальное, — группировкой:
    #     CLP у пистолета x2.18, CLP у ПП x2.38   — одно и то же
    #     CL  у винтовки  x1.11, CL  у пулемёта x0.93
    # То есть коробка под пистолетный патрон весит вдвое больше самих
    # патронов независимо от того, что за ствол её держит, а лента под
    # винтовочный не весит почти ничего. Прежде ключом был класс, и
    # машинный пистолет, переехав в ПП, начинал мериться лентой.
    AMMO = load_ammo()
    feed = collections.defaultdict(list)
    for r in R:
        a = AMMO.get(r["cartridge"])
        if not a or not r["awt"] or not r["shots"] or a["family"] != "chemical":
            continue
        c = r["cartridge"].upper()
        prop = next((s for s in ("CLP", "CLR", "CL", "PC", "PLB")
                     if c.endswith(s)), None)
        if prop:
            feed[prop].append(r["awt"] / (r["shots"] * a["wps"]))
    mag = {k: round(statistics.median(v), 2) for k, v in feed.items() if len(v) >= 2}
    print("\nВес магазина против суммы патронов (множитель на корпус,"
          " по типу заряда):")
    for k, v in sorted(mag.items()):
        print(f"   {k:5} x{v}   (n={len(feed[k])})")

    # ---- Цена выстрела: книга держит её пропорционально весу патрона
    price = collections.defaultdict(list)
    for a in AMMO.values():
        price[a["family"]].append(a["cps"] / a["wps"])
    ammo_price = {k: round(statistics.median(v)) for k, v in price.items()}

    # ---- Гаусс-снаряд патрона не имеет: его вес задаёт калибр. В сеттинге
    # двадцать гауссовок, и без этой опоры у них нельзя посчитать ни вес
    # магазина, ни цену выстрела. Берутся четыре чистых книжных снаряда
    # (3, 4, 7 и 10 мм); 25mmG и 40mmG сюда не входят — это гранаты,
    # и вес у них живёт по своим правилам.
    gp = [(3, 0.004), (4, 0.006), (7, 0.024), (10, 0.08)]
    gauss_ammo = fit([c for c, _ in gp], [w for _, w in gp], min_n=4)
    print(f"\nВес гаусс-снаряда = {gauss_ammo['a']:.6f} * калибр^"
          f"{gauss_ammo['b']:.3f}   R^2={gauss_ammo['r2']:.4f}  n={gauss_ammo['n']}")
    print("\nЦена выстрела на фунт боеприпаса:")
    for k, v in ammo_price.items():
        print(f"   {k:9} ${v}/фунт   (n={len(price[k])})")

    # ---------------- запись ----------------
    L = [
        "# Форма оружия: что определяется самим стволом, а не патроном.",
        "# СГЕНЕРИРОВАНО скриптом скрипты/derive_form.py — руками не править.",
        "#",
        "# Урон, отдачу и дальность задаёт ПАТРОН — данные/cartridges.yaml.",
        "# Здесь то, что принадлежит железу: ST, Bulk, Acc, цена, RoF, LC.",
        "#",
        f"# Выборка: {len(R)} книжных статблоков огнестрела из сводных таблиц",
        "# High-Tech Weapon Tables и Ultra-Tech Weapon Tables.",
        "",
        "meta:",
        f"  sample: {len(R)}",
        "  source: \"High-Tech Weapon Tables, Ultra-Tech Weapon Tables\"",
        "",
        "# ST зависит от веса, хвата И отдачи: ствол надо и удержать, и",
        "# погасить. Двуручный упор снижает требование — при одном весе",
        "# двуручному нужно меньше силы. Сошки (B) считаются двуручным",
        "# хватом: они снимают нагрузку так же.",
        "#",
        "# Модель подобрана по медиане ошибки, а не по логарифмам: ST — это",
        "# маленькое целое, и в логарифмической шкале карманный ствол в",
        "# 0.1 фунта весит столько же, сколько станковый пулемёт.",
        "#     ST = a * вес^b * Rcl^rcl",
        "st:",
    ]
    for k, f in st.items():
        L += [f"  {k}:",
              f"    a: {f['a']:.4f}", f"    b: {f['b']:.4f}",
              f"    rcl: {f['rcl']:.4f}",
              f"    median_error: {f['err']:.2f}",
              f"    off_by_2_plus: {f['off']}",
              f"    sample: {f['n']}"]
    if gyro_st:
        L += ["  # Гирган мерится полосой, а не моделью: отдачи у него нет,",
              "  # и модель, выведенная на отдаче, занижает ему ST вдвое.",
              "  # Книжный Gyroc Pistol весит фунт и требует ST 9.",
              "  gyroc_band:",
              f"    lo: {gyro_st['lo']}", f"    hi: {gyro_st['hi']}",
              f"    sample: {gyro_st['n']}",
              "    source: \"Ultra-Tech стр. 145 и High-Tech, таблица гирганов\""]
    if gauss_heavy:
        L += ["",
              "# Тяжёлый электромагнит урон весом не задаёт. Это видно прямо",
              "# в книге: при одном весе 20 фунтов Gauss LSW даёт 23, Sniper",
              "# Railgun 42, Portable Railgun 52.5 — разброс в 2.3 раза.",
              "# Решает роль ствола, а не масса, поэтому здесь полоса того,",
              "# что книга вообще показывает в этом весе, а не кривая.",
              "gauss_heavy:",
              f"  weight_from: {gauss_heavy['wt_lo']:g}",
              f"  weight_to: {gauss_heavy['wt_hi']:g}",
              f"  dmg: [{gauss_heavy['lo']:g}, {gauss_heavy['hi']:g}]",
              f"  sample: {gauss_heavy['n']}",
              "  source: \"Ultra-Tech, электромагнитное оружие 15-100 фунтов\""]
    L += ["",
          "# Габарит растёт с весом. Знак в статблоке отрицательный,",
          "# модель считает модуль.",
          "bulk:",
          f"  a: {bulk['a']:.4f}", f"  b: {bulk['b']:.4f}",
          f"  median_error: {bulk['err']:.2f}",
          f"  off_by_2_plus: {bulk['off']}",
          f"  sample: {bulk['n']}",
          "",
          "# Acc — свойство класса И семейства. Оптика записывается вторым",
          "# числом (Acc 6+3), в базу не входит.",
          "#",
          "# Полоса процентильная (p5..p95): по крайним значениям она",
          "# растягивалась одним нетипичным стволом и не ловила ничего.",
          "# observed — где класс держится обычно, hard — крайние книжные",
          "# значения. Проверка идёт по hard: процентиль отсекает хвост",
          "# распределения, а не ошибку, и под нож шли снайперки с Acc 6.",
          "acc:"]
    for s, v in acc.items():
        L += [f"  {s}:"]
        for fam, b in v.items():
            L += [f"    {fam}:",
                  f"      base: {b['base']}",
                  f"      observed: [{b['lo']}, {b['hi']}]",
                  f"      hard: [{b['hard'][0]}, {b['hard'][1]}]",
                  f"      scope_bonus: {b.get('scope', 0)}",
                  f"      sample: {b['n']}"]
            if b.get("basis"):
                L += [f"      basis: \"{b['basis']}\""]
    L += ["",
          "# Цена — не степенная кривая по весу, а «база плюс за фунт»,",
          "# умноженная на ТУ. У ствола есть цена самого механизма, не",
          "# зависящая от размера: книжный Gauss Minineedler весит 0.1 фунта",
          "# и стоит $800, а степенная кривая давала ему $73 и браковала",
          "# каждый лёгкий высокотехнологичный ствол.",
          "#",
          "# Семейства считаются отдельно: электромагнитный ствол стоит",
          "# втрое дороже порохового за фунт — платят за ускоритель.",
          "#     цена = (base + per_lb x вес) x tl_factor^(ТУ - 10)",
          "cost:"]
    for famk, c in cost.items():
        L += [f"  {famk}:",
              f"    base: {c['base']}",
              f"    per_lb: {c['per_lb']}",
              f"    tl_factor: {c['tl']}",
              f"    median_error: {c['err']:.2f}",
              f"    off_by_5x: {c['off5']}",
              f"    sample: {c['n']}"]
    L += ["  note: >",
          "    Годится, чтобы поймать порядок величины, и не годится, чтобы",
          "    браковать ствол: половина разброса остаётся необъяснённой.",
          "    Валидатор ругается только на отклонение больше чем в пять раз.",
          "",
          "# RoF задаётся схемой оружия, а не выводится числом. Но выбор не",
          "# свободен: в книгах встречается узкий набор значений, и каждому",
          "# соответствует механизм.",
          "#   1      — однозарядное, болтовое, переломка, револьвер под точность",
          "#   2-3    — самозарядное (обычный пистолет, охотничья винтовка)",
          "#   8-12   — отсечка очередью, штурмовое и ручной пулемёт",
          "#   15-20  — полный автомат с высоким темпом (ПП, PDW)",
          "#   40-100 — многоствольная схема с приводом (гатлинг)",
          "# Электромагнитный ствол темпом не связан пороховой полосой:",
          "# Gauss LSW даёт RoF 20 там, где пороховой пулемёт держится 7..20,",
          "# а Gauss Minigun — 100.",
          "rof:"]
    for s, v in rof_by.items():
        L += [f"  {s}:"]
        for fam, b in v.items():
            L += [f"    {fam}:",
                  f"      median: {b['base']}",
                  f"      observed: [{b['lo']}, {b['hi']}]",
                  f"      hard: [{b['hard'][0]}, {b['hard'][1]}]",
                  f"      sample: {b['n']}"]
            if b.get("basis"):
                L += [f"      basis: \"{b['basis']}\""]
    L += ["",
          "# LC — не расчёт, а правовая категория роли. Basic Set стр. 267:",
          "#   LC4 открыто     — дробовик спортивный, меч",
          "#   LC3 по лицензии — пистолет, охотничья винтовка",
          "#   LC2 ограничено  — штурмовая винтовка, ПП",
          "#   LC1 военное     — пулемёт, автопушка, противотанковое",
          "#   LC0 запрещено   — оружие массового поражения",
          "# Сдвиг кампании объявлен одной строкой в данные/weapons.yaml,",
          "# meta.lc_shift, и здесь не учитывается: тут книжная норма.",
          "lc:"]
    for s, v in lc_by.items():
        L += [f"  {s}:", f"    typical: {v['typical']}",
              f"    share: {v['share']}",
              f"    seen: [{', '.join(str(x) for x in v['seen'])}]",
              f"    sample: {v['n']}"]
    L += ["",
          "# Ёмкость не свободна: вес снаряжённого магазина = число патронов",
          "# x вес патрона x множитель на корпус и пружину. Множитель",
          "# принадлежит ЗАРЯДУ, а не классу ствола: коробка под пистолетный",
          "# патрон весит вдвое больше самих патронов и у пистолета, и у ПП",
          "# (x2.18 против x2.38), а лента под винтовочный не весит почти",
          "# ничего (x1.11 у винтовки, x0.93 у пулемёта).",
          "shots:",
          "  magazine_factor:"]
    for k, v in sorted(mag.items()):
        L += [f"    {k}: {v}"]
    L += ["  note: >",
          "    Проверка простая: ёмкость x WPS патрона x множитель должно",
          "    сходиться со вторым числом в поле веса. WPS берётся из книжной",
          "    таблицы боеприпасов, а не вписывается руками.",
          "",
          "# Цена выстрела в книге пропорциональна весу патрона, и коэффициент",
          "# зависит от того, чем разгоняют снаряд: у химического заряда дороже,",
          "# у электромагнитного дешевле — там платят за энергию, а не за порох.",
          "ammo_price_per_lb:"]
    for k, v in ammo_price.items():
        L += [f"  {k}: {v}"]
    L += ["",
          "# У гаусса патрона нет — есть снаряд, и его вес задаёт калибр.",
          "# Опоры: 3мм 0.004, 4мм 0.006, 7мм 0.024, 10мм 0.08 фунта.",
          "# Гранаты (25mmG, 40mmG) в опоры не берутся: у них своя начинка.",
          "gauss_ammo:",
          f"  a: {gauss_ammo['a']:.6f}",
          f"  b: {gauss_ammo['b']:.4f}",
          f"  r2: {gauss_ammo['r2']:.4f}",
          f"  sample: {gauss_ammo['n']}",
          "  formula: \"вес снаряда = a * калибр^b, цена = вес * "
          "ammo_price_per_lb.gauss\"",
          ""]
    OUT.write_text("\n".join(L), encoding="utf-8")
    print(f"\nзаписано: {OUT}")


if __name__ == "__main__":
    main()
