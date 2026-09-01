#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Считает книжно-легальный статблок для нового ствола.

ГЛАВНОЕ: урон задаёт ПАТРОН, а не ствол.

Замер по 117 статблокам High-Tech (60 патронов):

    по патрону       R^2 = 0.973
    по весу оружия   R^2 = 0.652
    по калибру       R^2 = 0.111

7.62x51mm выдаёт 24.5 и из семифунтовой винтовки, и из шестидесятифунтового
пулемёта — размах ровно 1.00x. И наоборот, Glock под .45 ACP даёт 2d, а тот
же Glock под 10x25mm при том же весе 2.4 фунта — 3d-1: калибр больше,
урон меньше.

Порядок сборки ствола:

    1. выбрать патрон — он задаёт урон и класс поражения;
    2. длина ствола двигает урон: холдаут 0.78, короткий 0.90,
       полный 1.00, длинный 1.10 — и больше ничем;
    3. остальное (Acc, дальность, вес, RoF, Shots, ST, Bulk, Rcl, цена, LC)
       принадлежит оружию и патроном не определяется;
    4. разнообразие даёт ТИП боеприпаса — данные/ammo.yaml.

Если урон не лезет в допуск, дело не в стволе: ствол столько не двигает.
Значит заявлен не тот патрон.

    python скрипты/design_weapon.py --list
    python скрипты/design_weapon.py --ammo
    python скрипты/design_weapon.py --class pistol --caliber 10
    python скрипты/design_weapon.py --cartridge 8mmCL --barrel short
    python скрипты/design_weapon.py --cartridge 8mmCL --dmg "9d pi+"
    python скрипты/design_weapon.py --family gauss --class rifle --weight 6
"""
import sys, re, argparse
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
CUR = yaml.safe_load((ROOT / "данные" / "curve_guns.yaml").read_text(encoding="utf-8"))
CURVES = CUR["curves"]
REF = CUR.get("reference", [])
CDATA = yaml.safe_load((ROOT / "данные" / "cartridges.yaml").read_text(encoding="utf-8"))
CARTS = CDATA["cartridges"]
CMETA = CDATA.get("meta", {})
BARREL = CMETA.get("barrel_factors",
                   {"holdout": 0.78, "short": 0.90, "full": 1.0, "long": 1.10})

AMMO_FILE = ROOT / "данные" / "ammo.yaml"
AMMO = {}
if AMMO_FILE.exists():
    AMMO = (yaml.safe_load(AMMO_FILE.read_text(encoding="utf-8")) or {}).get("ammo", {})

# ETC — стандарт рынка (решение 0040): каталог хранит ETC-версии пороховых
# стволов, значит и конструктор собирает ETC. Патрон в cartridges.yaml
# остаётся книжным конвенционным — множитель применяется поверх него.
_WMETA = (yaml.safe_load((ROOT / "данные" / "weapons.yaml").read_text(
    encoding="utf-8")) or {}).get("meta", {})
# Со сменой сборки каталога блок переехал из meta.etc_standard в meta.etc,
# а поле applies_to исчезло: теперь порох виден по наличию prototype.
# Обе схемы читаются, иначе конструктор молча перестанет собирать ETC
# и разойдётся с проверкой — ровно это и ловит скрипты/test_validators.py.
_ETC = _WMETA.get("etc") or _WMETA.get("etc_standard") or {}
_ETC_ON = "applies_to" not in _ETC or _ETC.get("applies_to") == "powder"
ETC_DMG = _ETC.get("damage_multiplier", 1.0) if _ETC_ON else 1.0
ETC_RANGE = _ETC.get("range_multiplier", 1.0) if _ETC_ON else 1.0
ETC_COST = _ETC.get("cost_multiplier", 1.0) if _ETC_ON else 1.0

PROP_BY_CLASS = {"pistol": "CLP", "smg": "CLP", "hand_cannon": "CLP",
                 "rifle": "CL", "lmg": "CL", "gatling": "CL", "autocannon": "CL"}
GAUSS_MAP = {"pistol": "gauss", "smg": "gauss", "rifle": "gauss", "lmg": "gauss"}
SECTION = {"pistol": "PISTOL", "hand_cannon": "PISTOL", "smg": "SMG",
           "rifle": "RIFLE", "shotgun": "SHOTGUN", "lmg": "LMG",
           "gatling": "MACHINE GUN", "autocannon": "CANNON"}
# класс поражения по заряду: пистолетный патрон тупее и шире, винтовочный
# острее. Ultra-Tech стр. 137-139.
DMG_TYPE = {"CLP": "pi+", "CL": "pi", "CLR": "pi+"}

# мета каталога: сдвиг легальности объявлен там одной строкой
WEAPONS_FILE = ROOT / "данные" / "weapons.yaml"
WEAPONS_META = {}
if WEAPONS_FILE.exists():
    WEAPONS_META = (yaml.safe_load(WEAPONS_FILE.read_text(encoding="utf-8"))
                    or {}).get("meta", {})

ap = argparse.ArgumentParser(description=__doc__,
                             formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--family", default="powder", choices=["powder", "gauss", "gyroc"])
ap.add_argument("--class", dest="cls",
                choices=["pistol", "smg", "rifle", "lmg", "hand_cannon",
                         "gatling", "autocannon", "shotgun"])
ap.add_argument("--cartridge", default="")
ap.add_argument("--caliber", type=float)
ap.add_argument("--weight", type=float)
ap.add_argument("--tl", type=int, default=10,
                help="ТУ ствола: цена зависит от него не меньше, чем от веса")
ap.add_argument("--barrel", default="full", choices=sorted(BARREL))
ap.add_argument("--dmg", default="")
ap.add_argument("--yaml", action="store_true",
                help="напечатать готовую запись для данные/weapons.yaml")
ap.add_argument("--rof", type=int, help="темп: выбор схемы, а не расчёт")
ap.add_argument("--shots", type=int, help="ёмкость магазина")
ap.add_argument("--lc", type=int, help="класс легальности")
ap.add_argument("--list", action="store_true", help="все патроны")
ap.add_argument("--ammo", action="store_true", help="все типы боеприпасов")
a = ap.parse_args()

DMG_RE = re.compile(r"^(?P<dice>\d+)d(?P<mod>[+-]\d+)?(?:\s*x\s*(?P<mult>\d+))?"
                    r"(?:\s*\((?P<div>[\d.]+)\))?\s*"
                    r"(?P<type>pi--|pi-|pi\+\+|pi\+|pi|cut|imp|cr|burn)?$")


def dice_for(target):
    best = None
    for n in range(1, 40):
        for m in (-2, -1, 0, 1, 2):
            k = (abs(n * 3.5 + m - target), abs(m))
            if best is None or k < best[0]:
                best = (k, n, m)
    _, n, m = best
    return (f"{n}d{m:+d}" if m else f"{n}d"), n * 3.5 + m


def round_rng(v):
    """Округление дальности — то же, что в скрипты/derive_weapons.py
    и в проверке: до 5 ниже 100, до 10 ниже 1000, до 50 выше."""
    if v < 100:
        return int(round(v / 5.0) * 5)
    if v < 1000:
        return int(round(v / 10.0) * 10)
    return int(round(v / 50.0) * 50)


def etc_from(pre_text, factor):
    """Запись урона после ETC, посчитанная ровно так же, как её считает
    проверка: от УЖЕ ОКРУГЛЁННОЙ книжной записи, а не от сырого среднего.

    Разница не косметическая. 21 x 0.9 = 18.9 округляется до «6d-2» (19),
    и полтора от девятнадцати — не то же самое, что полтора от 18.9.
    Пока конструктор считал от сырого, а проверка от записи, они расходились
    на единицу и ловили друг друга как ошибку."""
    m = DMG_RE.match(pre_text.strip())
    if not m:
        return pre_text
    target = (int(m.group("dice")) * 3.5 + int(m.group("mod") or 0)) * factor
    best = None
    for n in range(1, 80):
        for mm in range(-2, 5):
            val = n * 3.5 + mm
            if val <= 0:
                continue
            k = (round(abs(val - target), 4), abs(mm), n)
            if best is None or k < best[0]:
                best = (k, n, mm)
    _, n, mm = best
    return f"{n}d{mm:+d}" if mm else f"{n}d"


def parse_dmg(s):
    m = DMG_RE.match(s.strip())
    if not m:
        return None
    return ((int(m.group("dice")) * 3.5 + int(m.group("mod") or 0))
            * int(m.group("mult") or 1))


if a.ammo:
    print("ТИПЫ БОЕПРИПАСОВ   (данные/ammo.yaml, Ultra-Tech стр. 152-156)")
    print()
    for k, v in AMMO.items():
        bits = []
        if v.get("armor_divisor"):
            bits.append(f"делитель ({v['armor_divisor']:g})")
        if v.get("damage_type_shift"):
            bits.append(f"класс поражения {v['damage_type_shift']:+d}")
        if v.get("damage_divide"):
            bits.append(f"урон /{v['damage_divide']}")
        if v.get("rof_multiplier"):
            bits.append(f"RoF x{v['rof_multiplier']}")
        if v.get("range_multiplier"):
            bits.append(f"дальность x{v['range_multiplier']:g}")
        if v.get("cost_multiplier", 1) != 1:
            bits.append(f"цена x{v['cost_multiplier']}")
        print(f"  {k:16} {v['name']}")
        if bits:
            print(f"  {'':16} {', '.join(bits)}")
    sys.exit(0)

if a.list:
    print("ПАТРОНЫ КАМПАНИИ   (данные/cartridges.yaml)")
    print()
    print(f"{'патрон':16}{'урон':>10}{'средн.':>9}   источник")
    for k, v in CARTS.items():
        print(f"{k:16}{v['dmg']:>10}{v['avg']:>9g}   {str(v.get('source', ''))[:40]}")
    sys.exit(0)

if not a.cls and not a.cartridge:
    sys.exit("нужен --class или --cartridge (или --list / --ammo)")

if a.family == "gyroc":
    print("Гирган урон не считает: его несёт ракета, а не ствол.")
    print("Ultra-Tech стр. 145 — все гирганы дают 6d pi++, от холдаута")
    print("в четверть фунта до двенадцатифунтового ручника.")
    print()
    print("Свободны: Acc, дальность (у книжных 1900), вес, RoF, Shots, цена.")
    sys.exit(0)

if a.cls == "shotgun":
    print("Дробовик: базовый выстрел пулевой, Ultra-Tech стр. 138.")
    print("  длинный (от 5 фунтов): 4d+4 pi++, дальность 100/500, Rcl 4")
    print("  пистолетный:           4d pi++,   дальность 100/500, Rcl 5")
    print()
    print("Дробовой режим — это ТИП боеприпаса shotshell (Ultra-Tech стр. 155):")
    print("  урон /4, pi++ -> pi, дальность вдвое короче, RoF x9, Rcl 1")
    print("  то есть 4d+4 pi++ превращается в 1d+1 pi, RoF x9, 50/250")
    sys.exit(0)

if a.family == "powder":
    cart = a.cartridge
    if not cart:
        if not a.caliber:
            sys.exit("для пороха нужен --cartridge или --caliber")
        cart = f"{a.caliber:g}mm{PROP_BY_CLASS.get(a.cls, 'CL')}"
    spec = CARTS.get(cart)
    if not spec:
        sys.exit(f"патрона '{cart}' нет. Список: --list")

    f = BARREL[a.barrel]
    base = spec["avg"] * f                 # книжный конвенционный ствол
    target = base * ETC_DMG                # то, что стоит в каталоге
    note, real = dice_for(target)
    cls_name = a.cls if a.cls else "класс не указан"

    print(f"=== порох / {cls_name}, патрон {cart} ===")
    print()
    print(f"патрон задаёт:    {spec['dmg']}   ({spec['avg']:g} среднего)")
    print(f"источник:         {spec.get('source', '—')}")
    if f != 1.0:
        print(f"ствол {a.barrel:9} x{f:g}  ->  {base:.1f}")
    if ETC_DMG != 1.0:
        print(f"ETC-стандарт    x{ETC_DMG:g}  ->  {target:.1f}   (решение 0040)")
    print(f"ближайшая запись: {note}   ({real:.1f})")
    print()
    print("длина ствола двигает так и не больше:")
    for k in ("holdout", "short", "full", "long"):
        dn, dv = dice_for(spec["avg"] * BARREL[k] * ETC_DMG)
        print(f"   {k:9} x{BARREL[k]:<5g} {dn:>7}   ({dv:.1f})")

    # Рынок ТУ10 продаёт ETC (решение 0040). Обратная опция — простой ствол:
    # назад к книжному числу Ultra-Tech стр. 135, вдвое дешевле.
    plain = AMMO.get("conventional")
    etc = AMMO.get("etc")
    if plain and ETC_DMG != 1.0:
        pn, pv = dice_for(base)
        print()
        print(f"простое исполнение (не-ETC): урон и дальность /{ETC_DMG:g}, "
              f"цена x{plain['cost_multiplier']:g}")
        print(f"   {pn}   ({pv:.1f})  — это ровно книжное число патрона")
        print("   зато не глохнет от EMP и чинится в любом гараже")
    if etc:
        cell = etc.get("power_cell", {}).get(
            "pistol" if a.cls in ("pistol", "hand_cannon") else
            "heavy" if a.cls in ("lmg", "gatling", "autocannon") else "rifle", "B")
        print()
        print(f"питание ETC: ячейка {cell} — уже стоит в стволе как батарея "
              f"смартгана (решение 0002), отдельно не считается")
        print("   отдача НЕ растёт: сгорание полнее, импульс тот же")

    if a.dmg:
        got = parse_dmg(a.dmg)
        if got is None:
            sys.exit(f"урон '{a.dmg}' не разбирается")
        ok = abs(got - target) <= 2.0
        print()
        print(f"твоя запись {a.dmg}: {got:.1f} — ожидается {target:.1f}. "
              f"{'проходит' if ok else 'НЕ ПРОХОДИТ'}.")
        if not ok:
            print("  ствол столько не двигает. Значит патрон другой:")
            best = min(CARTS.items(), key=lambda kv: abs(kv[1]["avg"] - got))
            print(f"  ближе всего {best[0]} ({best[1]['dmg']}, {best[1]['avg']:g})")

    # ---- полный статблок: остальные поля берутся у модели формы
    FORM_FILE = ROOT / "данные" / "weapon_form.yaml"
    if FORM_FILE.exists() and a.weight and a.cls:
        FORM = yaml.safe_load(FORM_FILE.read_text(encoding="utf-8"))
        wt = a.weight
        grip = ("mounted" if a.cls == "autocannon" else
                "two_handed" if a.cls in ("rifle", "lmg", "gatling", "smg", "shotgun")
                else "one_handed")
        st = FORM["st"].get(grip)
        bulk = FORM["bulk"]
        cost = FORM["cost"]
        # полосы Acc и RoF раздельные по семейству; здесь ветка пороха
        acc = (FORM["acc"].get(
            {"pistol": "PISTOL", "hand_cannon": "PISTOL", "smg": "SMG",
             "rifle": "RIFLE", "shotgun": "SHOTGUN", "lmg": "LMG",
             "gatling": "MACHINE GUN", "autocannon": "CANNON"}.get(a.cls, ""))
            or {}).get("powder")
        mark = {"one_handed": "", "two_handed": "†", "mounted": "M"}[grip]
        rf = f ** 1.7
        rcl = spec.get("rcl", 2)
        tl = a.tl
        # цена — «база плюс за фунт», умноженная на ТУ; у пороха и
        # электромагнита свои числа. Здесь ветка пороха.
        cm = cost["powder"]
        price = ((cm["base"] + cm["per_lb"] * wt)
                 * cm["tl_factor"] ** (tl - 10)) * ETC_COST
        print()
        print(f"--- ПОЛНЫЙ СТАТБЛОК при весе {wt:g} фунтов, ТУ{tl} ---")
        print(f"  Урон       {note}")
        print(f"  Дальность  {spec['half'] * rf * ETC_RANGE:.0f}/"
              f"{spec['max'] * rf * ETC_RANGE:.0f}")
        print(f"  Rcl        {rcl}")
        if acc:
            print(f"  Acc        {acc['base']}")
        if st:
            print(f"  ST         "
                  f"{st['a'] * wt ** st['b'] * rcl ** st.get('rcl', 0):.0f}{mark}")
        print(f"  Bulk       {-bulk['a'] * wt ** bulk['b']:.0f}")
        print(f"  Цена       ~${price:,.0f}".replace(",", " "))
        if spec.get("cps"):
            print(f"  Патрон     ${spec['cps']:g} за выстрел "
                  f"({spec.get('wps', 0):g} фунта)")
        print()
        print("  откуда что:")
        print(f"    урон, дальность, Rcl — патрон {cart}")
        print(f"    дальность ещё x{rf:.2f} за ствол {a.barrel}")
        print(f"    Rcl от веса НЕ зависит (R^2 0.02) — только от патрона")
        if acc:
            print(f"    Acc — класс {a.cls}, книжный разброс "
                  f"{acc['observed'][0]}..{acc['observed'][1]}")
        if st:
            print(f"    ST — вес, хват {grip} и отдача "
                  f"(медиана ошибки {st['median_error']:g})")
        print(f"    Bulk — вес (медиана ошибки {bulk['median_error']:g})")
        print(f"    цена — база ${cm['base']} плюс ${cm['per_lb']} за фунт, "
              f"каждая ступень ТУ x{cm['tl_factor']} (медиана ошибки x{cm['median_error']:g})")
        print()
        print("  Ёмкость магазина выбирается замыслом, а из неё считается вес:")
        # множитель на корпус магазина принадлежит заряду, а не классу
        mf = FORM.get("shots", {}).get("magazine_factor", {})
        kind = spec.get("propellant")
        if spec.get("wps") and mf.get(kind):
            for n in (10, 20, 30, 50, 100):
                w_mag = n * spec["wps"] * mf[kind]
                c_mag = n * spec.get("cps", 0)
                print(f"    {n:>4} патронов — {w_mag:.2f} фунта, ${c_mag:.2f}")
        print()
        print("  Замыслом выбираются: RoF, Shots, LC и сам вес.")

        # --- готовая запись каталога.
        #
        # Нужна не для удобства, а чтобы замкнуть круг: то, что посчитал
        # конструктор, обязано проходить проверку. Если конструктор и
        # валидатор разойдутся, это видно сразу и на одной команде, а не
        # через полгода на чужом стволе. Проверяется в
        # скрипты/test_validators.py.
        if a.yaml:
            # Каталог проверяется по прототипу: «от чего считали и что
            # получили». У конструктора прототип не книжная строка, а
            # патрон с длиной ствола — но записать его надо так же, иначе
            # собранный статблок не пройдёт собственную проверку.
            pre_note = dice_for(base)[0]
            # каталожные числа считаются ИЗ прототипа теми же правилами,
            # что и в проверке, — иначе они разойдутся на округлении
            entry_dmg = etc_from(pre_note, ETC_DMG)
            pre_half, pre_max = round_rng(spec["half"] * rf), round_rng(spec["max"] * rf)
            entry_half = round_rng(pre_half * ETC_RANGE)
            entry_max = round_rng(pre_max * ETC_RANGE)
            rof_m = (FORM.get("rof", {}).get(SECTION.get(a.cls, ""))
                     or {}).get("powder") or {}
            lc_m = FORM.get("lc", {}).get(SECTION.get(a.cls, "")) or {}
            shots = a.shots or 20
            rof = a.rof or rof_m.get("median", 3)
            # LC по умолчанию — книжная норма роли, БЕЗ сдвига кампании.
            # Сдвиг разрешает поднять на ступень, но не обязывает: у книги
            # в классе «винтовка» лежат и охотничьи, и штурмовые, и норма
            # там средняя. Ставить черновику самый мягкий режим — врать
            # в сторону, которую потом никто не перепроверит.
            lc = a.lc if a.lc is not None else lc_m.get("typical", 3)
            mag = shots * spec["wps"] * mf.get(kind, 1)
            slug = re.sub(r"[^a-z0-9]+", "-",
                          f"{cart}-{a.cls}-{wt:g}".lower()).strip("-")
            print()
            print("--- ЗАПИСЬ ДЛЯ данные/weapons.yaml ---")
            print(f"""  - id: novyy-{slug}
    name: "Безымянный {cart} {a.cls}"
    family: "powder"
    class: "{a.cls}"
    tl: {tl}
    caliber_mm: {spec.get('caliber_mm', 0):g}
    cartridge: "{cart}"
    barrel: "{a.barrel}"
    dmg: "{entry_dmg} {spec['dmg_type'] if spec.get('dmg_type') else DMG_TYPE.get(spec.get('propellant'), 'pi')}"
    acc: "{acc['base'] if acc else 2}"
    range: [{entry_half}, {entry_max}]
    weight: [{wt:g}, {mag:.2f}]
    rof: "{rof}"
    shots: "{shots}"
    st: "{st['a'] * wt ** st['b'] * rcl ** st.get('rcl', 0):.0f}{mark}"
    bulk: "{-bulk['a'] * wt ** bulk['b']:.0f}"
    rcl: "{rcl}"
    cost: {round(price)}
    lc: {lc}
    prototype:
      book: "конструктор"
      name: "патрон {cart}, ствол {a.barrel}"
      cartridge: "{cart}"
      tl: {tl}
      dmg: "{pre_note} {spec['dmg_type'] if spec.get('dmg_type') else DMG_TYPE.get(spec.get('propellant'), 'pi')}"
      range: [{pre_half}, {pre_max}]
      cost: {round(price / ETC_COST) if ETC_COST else round(price)}
      rcl: {rcl}
      etc: true""")
            shift = WEAPONS_META.get("lc_shift", 0)
            if shift and a.lc is None:
                print()
                print(f"  LC поставлен книжной нормой роли. Сдвиг кампании "
                      f"(+{shift}) разрешает до LC{min(4, lc + shift)}, "
                      f"если ствол продаётся легально.")
    elif not a.weight:
        print()
        print("Добавь --weight (и --class), и посчитаются ST, Bulk, Acc и цена.")

    print()
    print("Разнообразие даёт тип боеприпаса, а не урон:  --ammo")
    sys.exit(0)

# ---------------- гаусс ----------------
key = GAUSS_MAP.get(a.cls)
curve = CURVES.get(key) if key else None
if not curve:
    sys.exit(f"для gauss/{a.cls} кривой нет")
if not a.weight:
    sys.exit("у гаусса урон предсказывается по весу оружия: нужен --weight")

target = curve["a"] * a.weight ** curve["b"]
tol = curve["tolerance"]
note, avg = dice_for(target)

print(f"=== гаусс / {a.cls}, вес {a.weight:g} фунтов ===")
print()
print("у гаусса урон даёт ускоритель, а не снаряд — поэтому предиктор вес,")
print("и один калибр при разном ускорителе законно даёт разное")
print()
print(f"кривая:           урон = {curve['a']:.3f} * вес^{curve['b']:.3f}"
      f"   (R^2 {curve['r2']:.3f}, выборка {curve['sample']})")
print(f"книжный уровень:  {target:.1f}")
print(f"ближайшая запись: {note}   ({avg:.1f})")
print(f"допуск:           {target / tol:.1f} … {target * tol:.1f}   (x{tol:.2f})")

if a.dmg:
    got = parse_dmg(a.dmg)
    if got is not None:
        r = got / target
        print()
        print(f"твоя запись {a.dmg}: {got:.1f} — {r:.2f}x. "
              f"{'проходит' if 1 / tol <= r <= tol else 'НЕ ПРОХОДИТ'}.")

near = sorted((r for r in REF if r.get("cls") == key),
              key=lambda r: abs(r["weight"] - a.weight))[:4]
if near:
    print()
    print("ближайшие книжные стволы:")
    for r in near:
        print(f"   {r['name'][:34]:34} вес {r['weight']:>5g}   урон {r['dmg']:>5g}")
