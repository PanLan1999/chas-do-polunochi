#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка статблоков оружия из данные/weapons.yaml.

    python скрипты/validate_weapons.py            # всё
    python скрипты/validate_weapons.py --family gauss

Оружие делится на четыре семейства, и мерить их одной меркой нельзя.

**Порох и гаусс** проверяются кривыми, выведенными из таблиц Ultra-Tech
скриптом скрипты/derive_curve.py (данные/curve_guns.yaml). У пороха
предиктор разный по классам: у пистолетов калибр, у винтовок вес.
У гаусса — вес. Прежний плоский порог «урон на фунт больше 6» отменён:
он браковал собственный Holdout Pistol из Ultra-Tech. См. решение 0004.

**Гирган** кривой не проверяется. Урон несёт сама ракета, а не ствол:
все гирганы Ultra-Tech стр. 145 дают 6d pi++ — и холдаут в четверть
фунта, и двенадцатифунтовый ручник. Поэтому проверка одна: совпадает ли
урон с книжным профилем.

**Дробовик** кривой не проверяется. Он бьёт множественными снарядами,
урон задаёт картечина. Профиль берётся из книги целиком: Basic Set
стр. 279, 12G — 1d+1 pi, RoF x9, Rcl 1, дальность 50/125.
"""
import re, sys, argparse, statistics
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml\n"
             "(на Ubuntu/Debian добавь --break-system-packages)")

ROOT = Path(__file__).resolve().parent.parent

ap = argparse.ArgumentParser()
ap.add_argument("--family", default="", help="проверять только одно семейство")
# нужен, чтобы проверку можно было натравить на подпорченную копию каталога
# и убедиться, что она краснеет: скрипты/test_validators.py
ap.add_argument("--file", default="", help="другой файл каталога вместо "
                                           "данные/weapons.yaml")
a = ap.parse_args()

DATA = yaml.safe_load(Path(a.file if a.file else ROOT / "данные" / "weapons.yaml")
                      .read_text(encoding="utf-8"))
W = DATA["weapons"]
if a.family:
    W = [w for w in W if w.get("family") == a.family]

AMMO_FILE = ROOT / "данные" / "ammo.yaml"
AMMO = {}
if AMMO_FILE.exists():
    AMMO = (yaml.safe_load(AMMO_FILE.read_text(encoding="utf-8")) or {}).get("ammo", {})

CART_FILE = ROOT / "данные" / "cartridges.yaml"
CARTS, CART_TOL, CART_LOW, BARRELS = {}, 1.20, 0.78, {}
if CART_FILE.exists():
    _c = yaml.safe_load(CART_FILE.read_text(encoding="utf-8")) or {}
    CARTS = _c.get("cartridges", {})
    CART_TOL = _c.get("meta", {}).get("tolerance", 1.20)
    CART_LOW = _c.get("meta", {}).get("barrel_factors", {}).get("holdout", 0.78)
    BARRELS = _c.get("meta", {}).get("barrel_factors", {})

FORM_FILE = ROOT / "данные" / "weapon_form.yaml"
FORM = {}
if FORM_FILE.exists():
    FORM = yaml.safe_load(FORM_FILE.read_text(encoding="utf-8")) or {}

# класс сеттинга -> раздел книги, из которого взят базовый Acc
ACC_SECTION = {"pistol": "PISTOL", "hand_cannon": "PISTOL", "smg": "SMG",
               "rifle": "RIFLE", "shotgun": "SHOTGUN", "lmg": "LMG",
               "gatling": "MACHINE GUN", "autocannon": "CANNON"}

CURVE_FILE = ROOT / "данные" / "curve_guns.yaml"
CURVES = {}
if CURVE_FILE.exists():
    CURVES = (yaml.safe_load(CURVE_FILE.read_text(encoding="utf-8")) or {}).get("curves", {})

# множитель кампании: во сколько раз местные стволы горячее книжных.
# 1.0 — держим книжный уровень. Меняется только через запись в решения/.
CAMPAIGN_FACTOR = DATA.get("meta", {}).get("damage_factor", 1.0)
CAMPAIGN_TL = DATA.get("meta", {}).get("campaign_tl", 10)
LC_SHIFT = DATA.get("meta", {}).get("lc_shift", 0)

# класс оружия -> какая кривая применяется
# Урон задаёт ПАТРОН, а не класс ствола: в Ultra-Tech Heavy Pistol (пистолет)
# и Machine Pistol (ПП) оба под 10mmCLP и оба дают 3d, а Storm Carbine под
# 10mmCL — 7d. Поэтому класс оружия здесь лишь указывает, какой заряд
# у него по умолчанию; сам заряд можно задать полем cartridge у ствола.
CLASS_MAP = {
    "powder": {"pistol": "clp", "smg": "clp", "hand_cannon": "clp",
               "rifle": "cl", "lmg": "cl",
               "shotgun": None},
    # гатлинг и автопушка — те же ускорители, только многоствольные:
    # кривая та же, а что выше 20 фунтов она не предсказывает — скажет
    # проверка доверительной области ниже
    "gauss": {"pistol": "gauss", "smg": "gauss", "rifle": "gauss",
              "lmg": "gauss", "gatling": "gauss", "hand_cannon": "gauss"},
    "gyroc": {"pistol": None, "rifle": None, "lmg": None},
}

# Пулемёты кривой мерить нельзя в лоб. Кривые выведены без них намеренно:
# вес пулемёта уходит в станок, ленту и питание, поэтому весовая кривая его
# переоценивает. Проверить это можно на самой книге: два пулемёта Ultra-Tech
# стр. 138 ложатся на винтовочную кривую с отклонением
#   Light Support Weapon 7mmCL  — 21.0 при 15 фунтах, кривая 29.5 -> 0.71x
#   Storm Chaingun 10mmCLR      — 31.5 при 20 фунтах, кривая 33.7 -> 0.93x
# Поэтому предсказание для пулемёта поправляется на среднее из этих двух.
# Образцов всего два, и это не кривая, а поправка: замечания по пулемётам
# идут уровнем ниже, как ориентировочные.
LMG_FACTOR = 0.82
LMG_SRC = "Ultra-Tech стр. 138, Light Support Weapon и Storm Chaingun"

# Игольник — не слабая гауссовка, а отдельный класс: кидает дротик, и низкий
# урон у него замысел. В Ultra-Tech их всего три и урон почти не растёт:
# Minineedler 1d, Needler 2d, Needle Rifle 2d+1. Три точки — не выборка для
# регрессии, поэтому проверка идёт полосой, а не кривой.
NEEDLE_MAX_CAL = 3.0
NEEDLE_BAND = (3.5, 8.0)
NEEDLE_SRC = "Ultra-Tech стр. 142-143, игольники 1d…2d+1"

# книжные эталоны для семейств без кривой
GYROC_DMG = "6d pi++"                 # Ultra-Tech стр. 145, все без исключения
GYROC_SRC = "Ultra-Tech стр. 145"
SHOTGUN_BOOK = {                      # Basic Set стр. 279
    "dmg": "1d+1 pi", "rof_mult": 9, "rcl": 1, "range": (50, 125),
    "src": "Basic Set стр. 279 (Pump Shotgun, 12G)",
}
# Ultra-Tech идёт другой моделью: один снаряд 4d+4 pi++, дальность 100/500.
SHOTGUN_UT = {"dmg": "4d+4 pi++", "dmg_pistol": "4d pi++",
              "range": (100, 500), "src": "Ultra-Tech стр. 138"}

# Какая модель дробовика принята в кампании. Решение 0009 — ultratech.
SHOTGUN_MODEL = DATA.get("meta", {}).get("shotgun_model", "ultratech")

problems = []
PENDING = {}          # id ствола -> номер записи в решения/

def bad(sev, wid, msg):
    """Замечание. Если по стволу заведена запись в решения/, S0 понижается
    до S1: вопрос виден, сборка не красная. Ссылка на несуществующее решение
    сама даёт S0 — иначе поле стало бы способом заткнуть валидатор."""
    pend = PENDING.get(wid)
    if pend and sev == "S0":
        if not list((ROOT / "решения").glob(f"{pend}-*.md")):
            problems.append(("S0", wid, f"ссылается на решение {pend}, которого нет"))
            return
        sev, msg = "S1", msg + f" — ждёт решения {pend}"
    problems.append((sev, wid, msg))


for _w in W:
    if _w.get("pending"):
        PENDING[_w.get("id")] = str(_w["pending"])

# 3d, 3d+1, 3d-1(2), 14d x2 pi++, 5d x3 (3) pi+
DMG_RE = re.compile(
    r"^(?P<dice>\d+)d(?P<mod>[+-]\d+)?"
    r"(?:\s*x\s*(?P<mult>\d+))?"
    r"(?:\s*\((?P<div>[\d.]+)\))?\s*"
    r"(?P<type>pi--|pi-|pi\+\+|pi\+|pi|cut|imp|cr|burn|tbb)$")


def dmg_parse(d):
    m = DMG_RE.match((d or "").strip())
    if not m:
        return None
    dice = int(m.group("dice")); mod = int(m.group("mod") or 0)
    mult = int(m.group("mult") or 1)
    return {"avg": (dice * 3.5 + mod) * mult,
            "div": float(m.group("div")) if m.group("div") else 1.0,
            "type": m.group("type"), "mult": mult}


REQUIRED = ["id", "name", "family", "class", "tl", "dmg", "range", "weight", "cost"]

# ---------- поштучные проверки ----------
seen = {}
for w in W:
    wid = w.get("id", "<без id>")
    fam = w.get("family", "")
    cls = w.get("class", "")

    for f in REQUIRED:
        if w.get(f) in (None, ""):
            bad("S0", wid, f"нет обязательного поля {f}")

    seen.setdefault(wid, []).append(w.get("name"))

    for opt in w.get("ammo_options") or []:
        if opt not in AMMO:
            bad("S1", wid, f"тип боеприпаса '{opt}' не описан в данные/ammo.yaml")

    d = dmg_parse(w.get("dmg"))
    if d is None:
        bad("S0", wid, f"урон '{w.get('dmg')}' не разбирается — проверь формат")

    lc = w.get("lc")
    if lc is not None and not 0 <= lc <= 4:
        bad("S1", wid, f"LC={lc} вне диапазона 0-4")

    if w.get("tl", 0) > CAMPAIGN_TL + 1:
        bad("S2", wid, f"ТУ{w['tl']} выше ТУ кампании+1")

    r = w.get("range")
    if isinstance(r, list) and len(r) == 2 and r[0] >= r[1]:
        bad("S1", wid, f"1/2D {r[0]:g} не меньше Max {r[1]:g}")

    wt = w.get("weight")
    if isinstance(wt, list) and wt and wt[0] <= 0:
        bad("S1", wid, f"вес {wt[0]:g} — не бывает")

    # --- семейства без кривой
    if fam == "gyroc":
        if w.get("dmg", "").strip() != GYROC_DMG:
            bad("S1", wid, f"гирган с уроном '{w.get('dmg')}' — по {GYROC_SRC} "
                           f"все гирганы дают {GYROC_DMG}: урон несёт ракета, не ствол")
        continue

    if cls == "shotgun":
        # Какая из двух моделей принята — записано в meta, а не выбрано здесь.
        # Решение 0009: кампания идёт по Ultra-Tech, один снаряд вместо картечи.
        if SHOTGUN_MODEL == "ultratech":
            heavy = (w.get("weight") or [0])[0] >= 5
            want = SHOTGUN_UT["dmg"] if heavy else SHOTGUN_UT["dmg_pistol"]
            if (w.get("dmg") or "").strip() != want:
                bad("S1", wid, f"урон '{w.get('dmg')}' — по модели Ultra-Tech "
                               f"({SHOTGUN_UT['src']}) ожидается {want}")
            if re.search(r"[xх]\s*\d+$", str(w.get("rof", ""))):
                bad("S1", wid, f"RoF '{w.get('rof')}' несёт множитель картечи — "
                               f"в модели Ultra-Tech снаряд один")
            if isinstance(r, list) and len(r) == 2 and tuple(r) != SHOTGUN_UT["range"]:
                bad("S2", wid, f"дальность {r[0]:g}/{r[1]:g}, книжная "
                               f"{SHOTGUN_UT['range'][0]}/{SHOTGUN_UT['range'][1]}")
        else:
            rof = str(w.get("rof", ""))
            m = re.match(r"^(\d+)\s*[xх]\s*(\d+)$", rof)
            if not m:
                bad("S1", wid, f"RoF '{rof}' — у дробовика ожидается вид «3x9» "
                               f"(снарядов в выстреле), {SHOTGUN_BOOK['src']}")
            if d and d["avg"] > 8:
                bad("S1", wid, f"урон {w.get('dmg')} для картечи великоват: "
                               f"книжный профиль {SHOTGUN_BOOK['dmg']}")
        rcl = str(w.get("rcl", ""))
        if "/" in rcl:
            bad("S1", wid, f"Rcl '{rcl}' — в GURPS это одно число "
                           f"(у книжных дробовиков 4-5)")
        continue

    # --- игольники: полоса, а не кривая
    if fam == "gauss" and (w.get("caliber_mm") or 99) <= NEEDLE_MAX_CAL:
        if d and not (NEEDLE_BAND[0] <= d["avg"] <= NEEDLE_BAND[1]):
            bad("S1", wid,
                f"игольник {w.get('caliber_mm'):g}мм с уроном {d['avg']:.1f} — "
                f"по книге игольники дают {NEEDLE_BAND[0]:.1f}…{NEEDLE_BAND[1]:.1f} "
                f"({NEEDLE_SRC})")
        continue

    # --- порох: сверка с патроном, а не с кривой
    # Урон задаёт патрон. Замер по 117 статблокам High-Tech: R^2 0.973 по
    # патрону против 0.111 по калибру и 0.652 по весу оружия. 7.62x51mm —
    # семь стволов от 7.8 до 61 фунта, урон у всех одинаковый.
    if fam == "powder":
        cart = w.get("cartridge")
        if not cart:
            bad("S1", wid, "не указан патрон — урон не с чем сверить")
            continue
        spec = CARTS.get(cart)
        if not spec:
            bad("S0", wid, f"патрона '{cart}' нет в данные/cartridges.yaml")
            continue
        if d:
            # Если ствол объявил свою длину — считаем от неё, а не от полосы.
            # Округление до легальной записи NdM даёт до двух единиц люфта:
            # 10.5 * 0.78 = 8.19, а ближайшее «2d+1» это ровно 8.0.
            bf = BARRELS.get(w.get("barrel"))
            if bf:
                want = spec["avg"] * bf
                if abs(d["avg"] - want) > 2.0:
                    bad("S1", wid,
                        f"урон {d['avg']:.1f} при патроне {cart} ({spec['dmg']}) "
                        f"и стволе '{w['barrel']}' (x{bf:g}) — ожидается {want:.1f}")
                continue
            ratio = d["avg"] / spec["avg"]
            # Допуск несимметричен намеренно. Короткий ствол реально теряет
            # до 22% (Ultra-Tech: 7.5mmCLP даёт 7.0 из холдаута против 9.0
            # из полноразмерного), а длинный столько не добавляет.
            if not (CART_LOW <= ratio <= CART_TOL):
                bad("S1", wid,
                    f"урон {d['avg']:.1f} при патроне {cart} ({spec['dmg']}, "
                    f"{spec['avg']:g}) — {ratio:.2f}x при допуске {CART_TOL:.2f}x "
                    f"на длину ствола")
        continue

    # --- гаусс: кривая по весу, урон даёт ускоритель, а не снаряд
    curve_key = CLASS_MAP.get(fam, {}).get(cls, "нет")
    if curve_key == "нет":
        bad("S2", wid, f"класс '{cls}' семейства '{fam}' не привязан к кривой")
        continue
    curve = CURVES.get(curve_key) if curve_key else None
    if curve_key and not curve:
        # молчаливый пропуск здесь уже случался: кривые переименовали, и
        # валидатор перестал проверять порох, не сказав об этом ни слова
        bad("S0", wid, f"кривой '{curve_key}' нет в данные/curve_guns.yaml — "
                       f"ствол не проверен")
        continue
    if not (d and curve):
        continue

    x = w.get("caliber_mm") if curve["predictor"] == "caliber" else (w.get("weight") or [0])[0]
    if not x:
        bad("S2", wid, f"нет {curve['predictor']} — урон не с чем сверить")
        continue

    # Выше двадцати фунтов кривая гаусса перестаёт что-либо предсказывать:
    # книга в этой области сама себе противоречит. При одном весе 20 фунтов
    # Sniper Railgun даёт 42, а Portable Railgun 52.5 — разброс 1.25x; при
    # утроении веса до 64 фунтов Gauss HMG прибавляет всего 1.33x. Причина
    # та же, что у пулемётов: вес там уходит в ствол, ленту и станок, а не
    # в ускоритель. Экстраполировать по нему — выдавать шум за меру.
    if curve_key == "gauss" and curve["predictor"] == "weight" and x > 20:
        # Прежде здесь стояло «проверено глазами, правдоподобно» — то есть
        # не проверка, а расписка. Теперь у тяжёлого ЭМ есть своя полоса,
        # выведенная из книги: при одном весе 20 фунтов Gauss LSW даёт 23,
        # а Portable Railgun 52.5, и решает роль ствола, а не масса.
        hv = FORM.get("gauss_heavy")
        if hv:
            lo, hi = hv["dmg"]
            if not (lo <= d["avg"] <= hi):
                bad("S2", wid, f"урон {d['avg']:.1f} при весе {x:g} фунтов — "
                               f"книжное электромагнитное оружие этого веса "
                               f"держится в {lo:g}..{hi:g} ({hv['source']}, "
                               f"выборка {hv['sample']})")
        continue

    pred = curve["a"] * x ** curve["b"] * CAMPAIGN_FACTOR
    note = ""
    if cls == "lmg":
        pred *= LMG_FACTOR
        note = f"; поправка на пулемёт {LMG_FACTOR:g} по {LMG_SRC}"
    ratio = d["avg"] / pred
    tol = curve["tolerance"]
    if ratio > tol or ratio < 1 / tol:
        what = "калибре" if curve["predictor"] == "caliber" else "весе"
        # по пулемётам поправка стоит на двух книжных образцах — это
        # ориентир, а не мера, поэтому уровнем ниже
        sev = "S2" if cls == "lmg" else "S1"
        bad(sev, wid,
            f"урон {d['avg']:.1f} при {what} {x:g} — кривая {curve_key} даёт "
            f"{pred:.1f} ({ratio:.2f}x при допуске {tol:.2f}x){note}")

# ---------- поля формы: ST, Bulk, Acc, цена, отдача, дальность ----------
#
# Патрон задаёт урон, отдачу и дальность. Форма ствола задаёт ST, Bulk и Acc.
# Модель — данные/weapon_form.yaml, выводится скрипты/derive_form.py
# из 185 книжных статблоков.

def num_of(s):
    d = "".join(c for c in str(s) if c.isdigit())
    return int(d) if d else None


def grip_of(w):
    s = str(w.get("st", ""))
    if "M" in s:
        return "mounted"
    # B — сошки, † — двуручный хват. И то и другое снимает нагрузку
    # с рук так же, как упор в плечо: мерить их одноручной моделью нельзя.
    if "†" in s or "B" in s:
        return "two_handed"
    return "one_handed"


# Молчаливый пропуск здесь уже случался однажды с кривыми: файл переименовали,
# проверка перестала работать и не сказала об этом ни слова — замечаний стало
# «11 -> 4», что выглядело улучшением. Модель формы несёт двенадцать полей
# из тринадцати, и её отсутствие обязано быть громким.
if not FORM:
    bad("S0", "<модель>", "нет данные/weapon_form.yaml — двенадцать полей "
                          "статблока из тринадцати не проверены. "
                          "Собери: python скрипты/derive_form.py")
if not CARTS:
    bad("S0", "<модель>", "нет данные/cartridges.yaml — урон, отдача и "
                          "дальность не проверены. "
                          "Собери: python скрипты/derive_cartridges.py")

if FORM:
    for w in W:
        wid = w.get("id", "<без id>")
        fam, cls = w.get("family", ""), w.get("class", "")
        wt = (w.get("weight") or [0])[0]
        if not wt:
            continue

        # --- ST по весу, хвату и отдаче
        # Отдача входит в модель потому, что ST в GURPS — это и удержать,
        # и погасить: с нею медианная ошибка вдвое меньше (0.27 против 0.51).
        m = FORM.get("st", {}).get(grip_of(w))
        got = num_of(w.get("st"))
        rcl_w = num_of(w.get("rcl")) or 1
        band = FORM.get("st", {}).get("gyroc_band")
        if fam == "gyroc" and band and got:
            # У гиргана отдачи нет, и общая модель занижает ему ST вдвое.
            # Книга: Gyroc Pistol 1 фунт — ST 9, Gyroc LSW 12 фунтов — ST 10.
            if not (band["lo"] <= got <= band["hi"]):
                bad("S2", wid, f"ST {got} у гиргана — книжные держатся "
                               f"в {band['lo']}..{band['hi']} "
                               f"({band['source']}, выборка {band['sample']})")
        elif m and got:
            pred = m["a"] * wt ** m["b"] * rcl_w ** m.get("rcl", 0)
            if abs(got - pred) > 3:
                bad("S2", wid, f"ST {got} при весе {wt:g}, хвате {grip_of(w)} "
                               f"и отдаче {rcl_w} — книжная модель даёт "
                               f"{pred:.0f} (медиана ошибки "
                               f"{m['median_error']:g}, выборка {m['sample']})")

        # --- Bulk по весу
        mb = FORM.get("bulk")
        gb = w.get("bulk")
        # в статблоках попадается «-5*» — звёздочка это сноска, не значение
        gbn = re.match(r"^\s*(-?\d+)", str(gb)) if gb is not None else None
        if mb and gbn:
            pred = -round(mb["a"] * wt ** mb["b"])
            if abs(int(gbn.group(1)) - pred) > 2:
                bad("S2", wid, f"Bulk {gb} при весе {wt:g} — модель даёт "
                               f"{pred:.0f} (медиана ошибки "
                               f"{mb['median_error']:g})")

        # --- Acc и RoF смотрят на полосу своего СЕМЕЙСТВА.
        # Электромагнитный ствол не имеет ни отдачи, ни газоотвода, и книга
        # платит ему точностью и темпом: Gauss Rifle — Acc 7 при пороховых
        # 3..5, Gauss LSW — Acc 7 и RoF 20 при пулемётных 5 и 7..17.
        # Пока полоса считалась по всей выборке, где девять десятых — порох,
        # каждая книжно-верная гауссовка выглядела нарушением.
        fam_key = {"gauss": "em"}.get(fam, "powder")

        def pick(model):
            """Полоса своего семейства, а нет её — пороховая."""
            if not model:
                return None
            return model.get(fam_key) or model.get("powder")

        # --- Acc по классу и семейству.
        #
        # Проверка идёт по КРАЙНИМ книжным значениям, а не по процентилям.
        # Процентильная полоса выглядела строже и была умнее ровно до тех
        # пор, пока её не применили: у пороховых винтовок p5..p95 даёт 3..5,
        # и под нож шли Acc 6 — то есть все снайперские, при том что в книге
        # их трое (Barrett M82A1, AI AW, Anti-Materiel Rifle). Отсечь хвост
        # распределения и отсечь ошибку — разные вещи. Вопрос, на который
        # проверка отвечает осмысленно, один: показывает книга такое
        # значение у такого класса или не показывает вовсе.
        ma = pick(FORM.get("acc", {}).get(ACC_SECTION.get(cls, "")))
        ga = num_of(str(w.get("acc", "")).split("+")[0])
        if ma and ga is not None:
            lo, hi = ma["observed"]
            hlo, hhi = ma.get("hard", [lo, hi])
            if not (hlo <= ga <= hhi):
                bad("S2", wid, f"Acc {ga} у класса {cls} ({fam_key}) — в книге "
                               f"у этого класса не встречается вовсе: там "
                               f"{hlo}..{hhi}, обычно {lo}..{hi}")

        # --- цена: только порядок величины, и обязательно с оглядкой на ТУ.
        # Модель по одному весу мерила ТУ10 ценой дульнозарядного ружья того
        # же веса и браковала треть каталога. Каждая ступень ТУ умножает
        # цену примерно на 1.3 — это книжная закономерность, а не поправка
        # на сеттинг: пистолет ТУ5 стоит $280, ТУ10 при том же весе $800.
        mc = pick(FORM.get("cost"))
        gc = w.get("cost")
        if mc and isinstance(gc, (int, float)) and gc > 0:
            pred = ((mc["base"] + mc["per_lb"] * wt)
                    * mc["tl_factor"] ** (w.get("tl", 10) - 10))
            if gc / pred > 5 or pred / gc > 5:
                bad("S3", wid, f"цена ${gc:g} при весе {wt:g} и ТУ{w.get('tl')} — "
                               f"книжный ориентир ${pred:.0f} ({gc/pred:.1f}x). "
                               f"Поле рыхлое (медиана ошибки самой модели "
                               f"x{mc['median_error']:g}), это замечание к слову")

        # --- LC: правовая категория роли, Basic Set стр. 267
        # Сеттинг объявил более мягкий правовой режим, чем книжный мир:
        # «Законы о самообороне и персональном оружии либерализованы
        # в большинстве стран мира» (правила/01-oruzhie.md). Сдвиг задан
        # в meta.lc_shift и применяется к книжной норме, а не к каждому
        # стволу по отдельности.
        ml = FORM.get("lc", {}).get(ACC_SECTION.get(cls, ""))
        gl = w.get("lc")
        # Сдвиг касается ЛИЧНОГО оружия: либерализованы законы о самообороне,
        # а не оборот пулемётов и автопушек. Военное остаётся военным.
        # Носимое человеком — включая отделенное оружие: в мире корпоративных
        # ЧВК ручной пулемёт «ограничен», а не «только для армии». Станковое
        # и автопушки сдвиг не получают: их не носят и не покупают в лавке.
        personal = cls in ("pistol", "hand_cannon", "smg", "rifle", "shotgun",
                           "lmg", "gatling")
        if ml and gl is not None:
            allowed = set(ml["seen"])
            if personal:
                allowed |= {min(4, x + LC_SHIFT) for x in ml["seen"]}
            if gl not in allowed:
                bad("S2", wid, f"LC{gl} у класса {cls} — книжная норма "
                               f"LC{ml['seen']}, со сдвигом кампании "
                               f"+{LC_SHIFT} ожидается {sorted(allowed)}")

        # --- RoF: выбор схемы, но из узкого набора
        mr = pick(FORM.get("rof", {}).get(ACC_SECTION.get(cls, "")))
        gr = num_of(str(w.get("rof", "")).split("x")[0])
        if mr and gr:
            lo, hi = mr["observed"]
            hlo, hhi = mr.get("hard", [lo, hi])
            if not (hlo <= gr <= hhi):
                bad("S2", wid, f"RoF {gr} у класса {cls} ({fam_key}) — такого "
                               f"темпа книга у этого класса не знает вовсе: "
                               f"там {hlo}..{hhi}, обычно {lo}..{hi}")

        # --- Машинный пистолет — это не пистолет. Basic Set стр. 199:
        #   «Pistol: … including derringers, pepperboxes, revolvers, and
        #   automatics, but not machine pistols»
        #   «Submachine Gun (SMG): All short, fully automatic weapons that
        #   fire pistol-caliber ammunition, including machine pistols»
        # Речь о навыке, которым стреляют, — то есть о листе персонажа,
        # а не о вкусовщине. Автоматический пистолет проходит по Guns (SMG).
        if cls in ("pistol", "hand_cannon") and gr and gr >= 5:
            bad("S1", wid, f"RoF {gr} при классе {cls} — это машинный пистолет, "
                           f"а по Basic Set стр. 199 такой стреляет навыком "
                           f"Guns (SMG), а не Guns (Pistol). Класс должен быть "
                           f"smg — либо RoF не выше 4")

        # --- Shots: ёмкость против веса боекомплекта
        cart0 = w.get("cartridge")
        spec0 = CARTS.get(cart0) if cart0 else None
        wps = (spec0 or {}).get("wps")
        # Множитель на корпус магазина принадлежит ЗАРЯДУ, а не классу:
        # коробка под пистолетный патрон весит вдвое больше самих патронов
        # и у пистолета, и у машинного пистолета. Пока ключом был класс,
        # переезд машинного пистолета в ПП начинал мерить его лентой.
        mf = FORM.get("shots", {}).get("magazine_factor", {})
        kind = (spec0 or {}).get("propellant")
        mn = re.match(r"^\s*([\d,]+)", str(w.get("shots", "")))
        n = int(mn.group(1).replace(",", "")) if mn else None
        awt = (w.get("weight") or [0, 0])[1] if len(w.get("weight") or []) > 1 else None
        if wps and n and awt and mf.get(kind):
            pred = n * wps * mf[kind]
            if pred / awt > 2.0 or awt / pred > 2.0:
                bad("S2", wid, f"боекомплект {awt:g} фунта при {n} патронах "
                               f"{cart0} — по весу патрона выходит {pred:.2f} "
                               f"({awt/pred:.1f}x)")

        # --- отдача и дальность: свойства патрона
        cart = w.get("cartridge")
        spec = CARTS.get(cart) if cart else None
        if spec and fam == "powder":
            if spec.get("rcl") and str(w.get("rcl", "")).isdigit():
                if int(w["rcl"]) != spec["rcl"]:
                    bad("S1", wid, f"Rcl {w['rcl']} при патроне {cart} — у этого "
                                   f"патрона отдача {spec['rcl']}. Отдача принадлежит "
                                   f"патрону: R^2 0.885 против 0.019 по весу ствола")
            r = w.get("range")
            if spec.get("half") and isinstance(r, list) and len(r) == 2:
                ratio = r[0] / spec["half"]
                if not (0.5 <= ratio <= 2.0):
                    bad("S1", wid, f"1/2D {r[0]:g} при патроне {cart} — книжная "
                                   f"{spec['half']:g} ({ratio:.2f}x)")

# ---------- повторы ----------
for wid, names in seen.items():
    if len(names) > 1:
        bad("S0", wid, f"повторяющийся id, {len(names)} раза: {names}")

# ---------- разброс внутри калибра ----------
by_cal = {}
for w in W:
    c = w.get("caliber_mm")
    d = dmg_parse(w.get("dmg"))
    fam, cls = w.get("family"), w.get("class")
    if c and d and cls not in ("shotgun",) and fam == "powder":
        by_cal.setdefault((fam, cls, c), []).append((w["id"], d["avg"]))
for (fam, cls, cal), items in sorted(by_cal.items()):
    if len(items) < 2:
        continue
    lo = min(items, key=lambda x: x[1]); hi = max(items, key=lambda x: x[1])
    if hi[1] / lo[1] > 1.5:
        bad("S1", f"{fam}/{cls} {cal:g}мм",
            f"разброс урона {lo[1]:.1f} ({lo[0]}) … {hi[1]:.1f} ({hi[0]}) — "
            f"в {hi[1]/lo[1]:.1f} раза, нужно обоснование в тексте")

order = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}
problems.sort(key=lambda p: (order.get(p[0], 9), p[1]))
for sev, wid, msg in problems:
    print(f"[{sev}] {wid}: {msg}")

counts = {}
for w in W:
    counts[w.get("family")] = counts.get(w.get("family"), 0) + 1
print(f"\nпроверено стволов: {len(W)} " +
      "(" + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) + ")")
print(f"замечаний: {len(problems)}  "
      f"(S0: {sum(1 for p in problems if p[0]=='S0')}, "
      f"S1: {sum(1 for p in problems if p[0]=='S1')}, "
      f"S2: {sum(1 for p in problems if p[0]=='S2')})")
sys.exit(1 if any(p[0] == "S0" for p in problems) else 0)
