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
# Кривая осталась одна — у ускорителя. Пороху она не нужна: его урон задаёт
# патрон и проверяет данные/cartridges.yaml. Классы гаусса перечислены, чтобы
# новый класс не проскочил непроверенным.
CLASS_MAP = {
    "powder": {},                     # проверяется патроном, а не кривой
    "gauss": {"pistol": "gauss", "smg": "gauss", "rifle": "gauss",
              "lmg": "gauss", "gatling": "gauss", "hand_cannon": "gauss",
              "autocannon": "gauss", "shotgun": None},
    "gyroc": {"pistol": None, "rifle": None, "lmg": None},
}

# Профили того, что кривой не считается, выводятся вместе с ней и лежат
# в том же файле: скрипты/derive_curve.py. Здесь только запасные значения
# на случай, если файл собран старой версией скрипта.
PROFILES = (yaml.safe_load(CURVE_FILE.read_text(encoding="utf-8"))
            or {}).get("fixed_profiles", {}) if CURVE_FILE.exists() else {}

# Игольник — не слабая гауссовка, а отдельный класс: кидает дротик, и низкий
# урон у него замысел, платят за впрыск и бронебойность. Три образца — не
# выборка для регрессии, поэтому полоса.
_ndl = PROFILES.get("needler", {})
NEEDLE_MAX_CAL = 3.0
NEEDLE_BAND = (_ndl.get("lo", 3.5), _ndl.get("hi", 8.0))
NEEDLE_SRC = _ndl.get("source", "Ultra-Tech стр. 142-143")

# У гиргана урон несёт ракета, а не ствол.
_gyr = PROFILES.get("gyroc", {})
GYROC_DMG = _gyr.get("dmg", "6d pi++")
GYROC_SRC = _gyr.get("source", "Ultra-Tech стр. 145")
SHOTGUN_BOOK = {                      # Basic Set стр. 279
    "dmg": "1d+1 pi", "rof_mult": 9, "rcl": 1, "range": (50, 125),
    "src": "Basic Set стр. 279 (Pump Shotgun, 12G)",
}
# Ultra-Tech идёт другой моделью: один снаряд 4d+4 pi++, дальность 100/500.
SHOTGUN_UT = {"dmg": "4d+4 pi++", "dmg_pistol": "4d pi++",
              "range": (100, 500), "src": "Ultra-Tech стр. 138"}

# Какая модель дробовика принята в кампании. Решение 0009 — ultratech.
SHOTGUN_MODEL = DATA.get("meta", {}).get("shotgun_model", "ultratech")

# ETC-стандарт рынка (решение 0040). Каталог хранит ETC-версии пороховых
# стволов, а книжные патроны и книжный профиль дробовика описывают
# конвенционные. Поэтому сверка идёт не с книжным числом, а с книжным
# числом, умноженным на множитель ETC. Гаусс и гирган не затрагиваются:
# applies_to проверяется явно.
# Схема meta сменилась вместе со сборкой каталога: раньше ETC описывался
# блоком etc_standard с полем applies_to, теперь — блоком etc, а к чему он
# применяется, видно по самому статблоку (у пороха есть prototype, у гаусса
# нет). Старая схема читается тоже: тесты валидатора подсовывают копии
# каталога, и ронять их на смене имени поля незачем.
_meta = DATA.get("meta", {})
_etc = _meta.get("etc") or _meta.get("etc_standard") or {}
if _meta.get("etc_standard") and _meta["etc_standard"].get("applies_to") != "powder":
    _etc = {}
ETC_DMG = _etc.get("damage_multiplier", 1.0)
ETC_RANGE = _etc.get("range_multiplier", 1.0)
ETC_COST = _etc.get("cost_multiplier", 1.0)
# Типы урона, к которым множитель ETC применяется. Книга: «1.5 times the
# piercing damage» — у фугаса и гарпуна пробивать нечем.
ETC_PIERCING = tuple(_etc.get("damage_applies_to") or ("pi--", "pi-", "pi", "pi+", "pi++"))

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


def dmg_scale(text, factor):
    """Книжная запись урона, умноженная на factor и приведённая обратно к NdM.

    Нужна для сверки с фиксированными книжными профилями, когда каталог
    хранит ETC-версию: 4d+4 pi++ при x1.5 это 8d-1 pi++. Из всех записей
    берётся ближайшая по среднему, при равной точности — с меньшим
    модификатором. Множитель и делитель сохраняются."""
    if factor == 1.0:
        return text
    m = DMG_RE.match((text or "").strip())
    if not m:
        return text
    target = (int(m.group("dice")) * 3.5 + int(m.group("mod") or 0)) * factor
    best = None
    for dice in range(1, 60):
        for mod in range(-2, 5):
            val = dice * 3.5 + mod
            if val <= 0:
                continue
            key = (round(abs(val - target), 4), abs(mod), dice)
            if best is None or key < best[0]:
                best = (key, dice, mod)
    _, dice, mod = best
    out = f"{dice}d" + (f"{mod:+d}" if mod else "")
    if m.group("mult"):
        out += f" x{m.group('mult')}"
    if m.group("div"):
        out += f" ({m.group('div')})"
    return f"{out} {m.group('type')}"


def round_rng(v):
    """То же округление дальности, что и в скрипты/derive_weapons.py:
    до 5 ниже 100, до 10 ниже 1000, до 50 выше (решение 0040)."""
    if v is None:
        return None
    if v < 100:
        return int(round(v / 5.0) * 5)
    if v < 1000:
        return int(round(v / 10.0) * 10)
    return int(round(v / 50.0) * 50)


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

    if cls == "shotgun" and fam == "powder":
        # Модель дробовика — про патрон 18.5mmPC, то есть про химический
        # заряд. Гаусс-дробовик стреляет тем же калибром, но разгоняет его
        # катушкой, и книжный профиль у него свой (8d pi++, без делителя):
        # мерить его пороховой моделью — сравнивать разное.
        # Какая из двух моделей принята — записано в meta, а не выбрано здесь.
        # Решение 0009: кампания идёт по Ultra-Tech, один снаряд вместо картечи.
        if SHOTGUN_MODEL == "ultratech":
            heavy = (w.get("weight") or [0])[0] >= 5
            book = SHOTGUN_UT["dmg"] if heavy else SHOTGUN_UT["dmg_pistol"]
            # каталог хранит ETC-версию, книга — конвенционную
            want = dmg_scale(book, ETC_DMG)
            if (w.get("dmg") or "").strip() != want:
                etc = f" (ETC x{ETC_DMG:g} от {book})" if ETC_DMG != 1.0 else ""
                bad("S1", wid, f"урон '{w.get('dmg')}' — по модели Ultra-Tech "
                               f"({SHOTGUN_UT['src']}) ожидается {want}{etc}")
            if re.search(r"[xх]\s*\d+$", str(w.get("rof", ""))):
                bad("S1", wid, f"RoF '{w.get('rof')}' несёт множитель картечи — "
                               f"в модели Ultra-Tech снаряд один")
            want_r = tuple(round(x * ETC_RANGE) for x in SHOTGUN_UT["range"])
            if isinstance(r, list) and len(r) == 2 and tuple(r) != want_r:
                bad("S2", wid, f"дальность {r[0]:g}/{r[1]:g}, ожидается "
                               f"{want_r[0]}/{want_r[1]}")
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

    # Отклонение, объявленное в данные/weapon_prototypes.yaml, — это приём
    # соавтора, а не ошибка: сдвиг на кубик от книжного образца. Замечание
    # остаётся видимым, но не считается расхождением с книгой.
    dev = w.get("deviation")
    dev_sev = "S2" if dev else "S1"
    dev_tail = f" — объявлено: {dev}" if dev else ""

    # --- игольники: полоса, а не кривая
    if fam == "gauss" and (w.get("caliber_mm") or 99) <= NEEDLE_MAX_CAL:
        if d and not (NEEDLE_BAND[0] <= d["avg"] <= NEEDLE_BAND[1]):
            bad(dev_sev, wid,
                f"игольник {w.get('caliber_mm'):g}мм с уроном {d['avg']:.1f} — "
                f"по книге игольники дают {NEEDLE_BAND[0]:.1f}…{NEEDLE_BAND[1]:.1f} "
                f"({NEEDLE_SRC}){dev_tail}")
        continue

    # --- порох: сверка с прототипом
    #
    # Каталог собирается из книжных строк, поднятых до ETC (решение о смене
    # правил генережки, `скрипты/derive_weapons.py`). Значит и проверять его
    # надо по прототипу: совпадает ли арифметика ×1.5 / ×1.5 / ×2 с тем,
    # что записано. Прежняя сверка шла с безгильзовой лесенкой ТУ9 из
    # cartridges.yaml — она годилась, пока каталог на этой лесенке и стоял,
    # но настоящие прототипы взяты из High-Tech, и патроны у них реальные.
    #
    # Книжные числа лежат в самом статблоке (блок prototype), поэтому
    # проверка не требует папки books/ — в git она не коммитится.
    proto = w.get("prototype")
    if fam == "powder" and not proto and cls != "shotgun":
        # Прототип у пороха обязателен: без него не с чем сверить ETC,
        # и ствол снова начинает жить сам по себе — ровно то состояние,
        # из которого каталог вытаскивали.
        bad("S0", wid, "пороховой ствол без прототипа: не с чем сверить ETC "
                       "(см. данные/weapon_prototypes.yaml)")
    if fam == "powder" and proto:
        want_cost = round((proto.get("cost") or 0) * ETC_COST)
        if w.get("cost") != want_cost:
            bad("S1", wid, f"цена ${w.get('cost')} — прототип «{proto.get('name')}» "
                           f"стоит ${proto.get('cost'):g}, ETC удваивает: ждём ${want_cost}")

        # У дробовика патрон свой: корпус книжный, снаряд — 18.5mmPC ТУ10
        # (решение 0009). Его проверяет ветка выше, сюда он не доходит.
        want_dmg = dmg_scale(proto.get("dmg"), ETC_DMG
                             if (dmg_parse(proto.get("dmg")) or {}).get("type") in ETC_PIERCING
                             else 1.0)
        tweak = proto.get("tweak") or 0
        if tweak:
            m = DMG_RE.match(want_dmg)
            if m:
                dice = max(1, int(m.group("dice")) + tweak)
                want_dmg = re.sub(r"^\d+d", f"{dice}d", want_dmg)
        if (w.get("dmg") or "").strip() != want_dmg:
            note = f", отклонение {tweak:+d}d объявлено" if tweak else ""
            bad("S1", wid, f"урон '{w.get('dmg')}' — прототип «{proto.get('name')}» "
                           f"даёт {proto.get('dmg')}, после ETC ждём {want_dmg}{note}")

        if proto.get("rcl") is not None and str(w.get("rcl", "")).lstrip("-").isdigit():
            if int(w["rcl"]) != int(proto["rcl"]):
                bad("S1", wid, f"Rcl {w['rcl']} — у прототипа «{proto.get('name')}» "
                               f"отдача {proto['rcl']:g}, а ETC её не двигает "
                               f"(Ultra-Tech стр. 139: скорость растёт, отдача нет)")

        pr = proto.get("range") or []
        if isinstance(r, list) and len(r) == 2 and len(pr) == 2 and all(pr):
            want_r = [round_rng(pr[0] * ETC_RANGE), round_rng(pr[1] * ETC_RANGE)]
            if [int(x) for x in r] != want_r:
                bad("S1", wid, f"дальность {r[0]:g}/{r[1]:g} — прототип даёт "
                               f"{pr[0]:g}/{pr[1]:g}, после ETC ждём {want_r[0]}/{want_r[1]}")
        continue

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
            # cartridges.yaml описывает конвенционный патрон, каталог хранит
            # ETC-версию ствола: сверяем с книжным числом, поднятым множителем.
            base = spec["avg"] * ETC_DMG
            bf = BARRELS.get(w.get("barrel"))
            if bf:
                want = base * bf
                # допуск растёт вместе с уроном: округление до легальной
                # записи NdM даёт тем больший люфт, чем крупнее ствол
                tol = 2.0 * ETC_DMG
                if abs(d["avg"] - want) > tol:
                    etc = f" x{ETC_DMG:g} ETC" if ETC_DMG != 1.0 else ""
                    bad("S1", wid,
                        f"урон {d['avg']:.1f} при патроне {cart} ({spec['dmg']}{etc}) "
                        f"и стволе '{w['barrel']}' (x{bf:g}) — ожидается {want:.1f}")
                continue
            ratio = d["avg"] / base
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

    # Урон ускорителя задают ДВА показателя: калибр несёт массу снаряда,
    # вес — длину и энергию разгона. По отдельности они объясняют мало
    # (R^2 0.60 и 0.80), вместе — 0.97.
    cal = w.get("caliber_mm")
    wt_g = (w.get("weight") or [0])[0]
    if not cal or not wt_g:
        bad("S2", wid, "нет калибра или веса — урон ускорителя не с чем сверить")
        continue

    pred = (curve["a"] * cal ** curve["b"] * wt_g ** curve["c"]) * CAMPAIGN_FACTOR
    ratio = d["avg"] / pred
    tol = curve["tolerance"]
    if ratio > tol or ratio < 1 / tol:
        bad(dev_sev, wid,
            f"урон {d['avg']:.1f} при калибре {cal:g} мм и весе {wt_g:g} — "
            f"кривая ускорителя даёт {pred:.1f} ({ratio:.2f}x при допуске "
            f"{tol:.2f}x, R^2 {curve['r2']:.2f} на {curve['sample']} книжных)"
            f"{dev_tail}")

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
            # книжный ориентир описывает конвенционный ствол; пороховой
            # каталог хранит ETC-версию, которая по UT139 вдвое дороже
            if fam == "powder":
                pred *= ETC_COST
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
        #
        # Ствол с объявленным прототипом сюда не заходит: и отдача, и
        # дальность у него взяты из книжной строки целиком, а книжное
        # мы не двигаем. Assault Cannon печатает Rcl 2, и спорить с этим
        # моделью, выведенной по лесенке безгильзовых, — значит править
        # книгу под модель.
        cart = w.get("cartridge")
        spec = CARTS.get(cart) if cart else None
        if spec and fam == "powder" and not w.get("prototype"):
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

# ---------- разброс внутри патрона ----------
#
# Группировать порох по калибру больше нельзя. Один диаметр канала носят
# совершенно разные патроны: 7.62x25 Токарева, 7.62x51 NATO и подводный
# 7.62x36 — это 4.5, 24.5 и 4.5 единицы урона при одном «7.62мм».
# Разброс здесь ловится внутри ПАТРОНА, где он и означает ошибку;
# у стволов с прототипом ключом служит книжный патрон прототипа.
by_cart = {}
for w in W:
    d = dmg_parse(w.get("dmg"))
    fam, cls = w.get("family"), w.get("class")
    if not (d and fam == "powder") or cls == "shotgun":
        continue
    proto = w.get("prototype") or {}
    key = proto.get("cartridge") or w.get("cartridge") or w.get("caliber_mm")
    if key:
        by_cart.setdefault((fam, cls, key), []).append((w["id"], d["avg"]))
for (fam, cls, cart), items in sorted(by_cart.items(), key=lambda kv: str(kv[0])):
    if len(items) < 2:
        continue
    lo = min(items, key=lambda x: x[1]); hi = max(items, key=lambda x: x[1])
    if hi[1] / lo[1] > 1.5:
        bad("S1", f"{fam}/{cls} {cart}",
            f"разброс урона {lo[1]:.1f} ({lo[0]}) … {hi[1]:.1f} ({hi[0]}) — "
            f"в {hi[1]/lo[1]:.1f} раза, нужно обоснование в тексте")

# ---------- арты: один арт — один ствол (решение 0044)
# Повторно привязанная картинка выглядит в библиотеке как ошибка данных:
# два разных ствола с одинаковым рендером читаются как дубль записи.
ART_FILE = ROOT / "данные" / "art_map.yaml"
if ART_FILE.exists() and not a.file:
    ART = (yaml.safe_load(ART_FILE.read_text(encoding="utf-8")) or {}).get("weapons", {})
    ids = {w.get("id") for w in W}

    seen_art = {}
    for wid, path in ART.items():
        seen_art.setdefault(path, []).append(wid)
    for path, users in sorted(seen_art.items()):
        if len(users) > 1:
            bad("S1", ", ".join(sorted(users)),
                f"один и тот же арт на {len(users)} стволах: {path}")

    for wid, path in sorted(ART.items()):
        if wid not in ids:
            bad("S2", wid, "арт привязан к id, которого нет в каталоге")
        elif not (ROOT / path).exists():
            bad("S1", wid, f"файла арта нет на диске: {path}")

    without = sorted(ids - set(ART))
    if without:
        bad("S2", "арты", f"без арта остались {len(without)} стволов: "
                          f"{', '.join(without[:5])}"
                          f"{' …' if len(without) > 5 else ''}")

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
