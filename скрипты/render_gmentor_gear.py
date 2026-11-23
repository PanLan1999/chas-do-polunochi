#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает библиотеки снаряжения для GMentor из данные/*.yaml.

    python скрипты/render_gmentor_gear.py            # все четыре файла
    python скрипты/render_gmentor_gear.py --only oruzhie
    python скрипты/render_gmentor_gear.py --only bronya --stdout

Делает четыре библиотеки в каталог/gmentor/:

    oruzhie.eqp     оружие из weapons.yaml       (86 стволов)
    bronya.eqp      броня из armor.yaml          (141 предмет)
    granaty.eqp     гранаты из grenades.yaml     (корпус × боевая часть)
    obvesy.eqp      обвесы из attachments.yaml   (32 штуки)
    boepripasy.eqp  боеприпасы из ammunition.yaml (патрон × тип)

Формат тот же, что у имплантов (см. render_gmentor_lib.py), только предмет —
это `<equipment>`, а не `<advantage>`. Название лежит в `<description>`,
а не в `<name>`: так устроен GCS, и так же сделано в собственных
библиотеках Ментора, по которым сверялся формат.

Боевые характеристики уезжают в специальные блоки, которые Ментор понимает
и подставляет в лист сам:

    <ranged_weapon>  damage, accuracy, range, rate_of_fire, shots, bulk,
                     recoil, strength, ammo
    <melee_weapon>   damage, reach, parry, block, strength
    <dr_bonus>       location + amount, по одному блоку на зону

Поэтому ствол, перетащенный на лист, сразу попадает в таблицу оружия
с готовыми цифрами, а броня — в таблицу DR по зонам.

## Чего скрипт не делает

Не считает и не выводит формулы. Все цифры берутся из YAML как есть —
он единственный источник истины. Если в данных дырка, предмет попадёт
в библиотеку с пустым полем, а не с придуманным значением.
"""
import sys, argparse, yaml
from functools import lru_cache
from gmentor_equipment import esc, tag, categories, equipment, container, header, footer, damage_text
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTDIR = ROOT / "каталог" / "gmentor"


def load(name):
    return yaml.safe_load((ROOT / "данные" / f"{name}.yaml").read_text(encoding="utf-8"))


# Цветные метки разделов: данные/gmentor_cveta.yaml, решение 0073.
# Ментор красит строку левой полоской по атрибуту color="N"; палитра снята
# с его же CSS. Файла нет — собираемся без цвета, это не ошибка.
_CVETA_FILE = ROOT / "данные" / "gmentor_cveta.yaml"
_CVETA = (yaml.safe_load(_CVETA_FILE.read_text(encoding="utf-8"))
          if _CVETA_FILE.exists() else {}) or {}
CVET_SEMEYSTVA = (_CVETA.get("snaryazhenie") or {}).get("semeystva") or {}
CVET_KLASSY = (_CVETA.get("snaryazhenie") or {}).get("klassy") or {}
CVET_RAZDELY = (_CVETA.get("snaryazhenie") or {}).get("razdely") or {}


# Проза к стволам живёт отдельным файлом: цифры выверены валидатором,
# а текст — черновик под ручную правку (решение 0043).
_PROSE_FILE = ROOT / "данные" / "weapon_prose.yaml"
PROSE = {}
if _PROSE_FILE.exists():
    PROSE = (yaml.safe_load(_PROSE_FILE.read_text(encoding="utf-8")) or {}).get("prose", {})


# Зоны брони: слева наши, справа то, что понимает <dr_bonus><location>.
# "limbs" разворачивается в две зоны, поэтому значение — список.
LOCATIONS = {
    "all": ["full body"],
    "body": ["torso", "groin"],
    "torso": ["torso"],
    "head": ["skull"],
    "skull": ["skull"],
    "face": ["face"],
    "eyes": ["eyes"],
    "neck": ["neck"],
    "groin": ["groin"],
    "arms": ["arms"],
    "legs": ["legs"],
    "hands": ["hands"],
    "feet": ["feet"],
    "limbs": ["arms", "legs"],
}


def money(value):
    try:
        return "{:,}".format(int(value)).replace(",", " ")
    except (TypeError, ValueError):
        return str(value)


# --------------------------------------------------------------------- оружие

CLASS_RU = {"pistol": "Пистолеты", "smg": "Пистолеты-пулемёты",
            "rifle": "Винтовки", "carbine": "Карабины",
            "shotgun": "Дробовики", "mg": "Пулемёты",
            "sniper": "Снайперские", "heavy": "Тяжёлое"}

# Библиотека раскладывается на два уровня: сначала семейство (чем метает),
# потом роль ствола. Так же устроена рабочая библиотека ГМ, по которой
# сверялась структура. Решение 0041.
FAMILY_GROUP = [("gauss", "Гаусс Пушки"),
                ("powder", "Пули и Порох"),
                ("gyroc", "Гирганы")]

# Порядок групп внутри семейства — от лёгкого к тяжёлому.
CLASS_GROUP = [("pistol", "Пистолеты"),
               ("hand_cannon", "Ручные пушки"),
               ("smg", "Пистолеты-пулемёты"),
               ("rifle", "Винтовки автоматические"),
               ("shotgun", "Ружья и дробовики"),
               ("sniper", "Винтовки снайперские"),
               ("lmg", "Пулемёты"),
               ("gatling", "Пулемёты роторные"),
               ("autocannon", "Автопушки")]


def group_of(w):
    """Ключ группы второго уровня. Снайперская винтовка — не подкласс
    в данных, а роль: поле role в данные/weapons.yaml."""
    cls = w.get("class")
    if cls == "rifle" and w.get("role") == "sniper":
        return "sniper"
    return cls


def weapon_tree(weapons, render):
    """Двухуровневое дерево: семейство -> роль -> стволы.

    Пустые группы не выводятся; всё, что не попало в известные семейства
    или классы, собирается в «Прочее» — потеряться ствол не должен."""
    blocks, placed = [], set()

    for fam, fam_title in FAMILY_GROUP:
        in_family = [w for w in weapons if w.get("family") == fam]
        if not in_family:
            continue
        kids, total = [], 0
        for key, title in CLASS_GROUP:
            group = sorted([w for w in in_family if group_of(w) == key],
                           key=lambda x: x.get("name", ""))
            if not group:
                continue
            kids += container(title, f"{len(group)} шт.",
                              [render(w) for w in group],
                              color=CVET_KLASSY.get(key))
            total += len(group)
            placed.update(id(w) for w in group)
        rest = sorted([w for w in in_family if id(w) not in placed],
                      key=lambda x: x.get("name", ""))
        if rest:
            kids += container("Прочее", f"{len(rest)} шт.",
                              [render(w) for w in rest])
            total += len(rest)
            placed.update(id(w) for w in rest)
        blocks += container(fam_title, f"{total} шт.", kids,
                            color=CVET_SEMEYSTVA.get(fam))

    orphans = sorted([w for w in weapons if id(w) not in placed],
                     key=lambda x: x.get("name", ""))
    if orphans:
        blocks += container("Прочее оружие", f"{len(orphans)} шт.",
                            [render(w) for w in orphans])
    return blocks


def build_weapons():
    data = load("weapons")
    weapons = data.get("weapons") or []

    out = header("Час до Полуночи: оружие",
                 f"Стволы кампании из данные/weapons.yaml. {len(weapons)} шт.")
    out += weapon_tree(weapons, render_weapon)
    out += footer()
    return "\n".join(out) + "\n"


# ------------------------------------------------- таблица навыков ствола

# Решение 0085, сверено с боевой библиотекой ГМ (gmentor.ru). У каждого
# ствола там стоит ПОЛНАЯ таблица <default>: DX-4, своя специализация
# Guns на 0, чужие на -2 или -4, и «Gun!» для кинематографичных. По ней
# Ментор сам находит на листе лучший подходящий навык и печатает бросок.
#
# Без этих блоков ствол приезжает без броска на попадание вовсе: строка
# оружия есть, а чем стрелять — лист не знает. Наши выгрузки жили так
# всё время, потому что <default> мы не выкладывали ни разу.
#
# Basic Set стр. 198-199, Guns — DX/Easy, дефолт DX-4. Список
# специализаций и дефолты между ними — стр. 199 дословно: «Most of these
# specialties default to one another at -2, but defaults involving GL,
# Gyroc, or LAW are at -4 in either direction».
#
# «Gun!» — не выдумка библиотеки ГМ, а книжный подстановочный навык:
# Basic Set стр. 175, «Gun! (DX). Replaces all specialties of Beam
# Weapons, Gunner, Guns, and Liquid Projector». Раз он ЗАМЕНЯЕТ
# специализацию, дефолт к нему идёт на 0.

GUNS_SPECS = ["Pistol", "Rifle", "Shotgun", "Light Machine Gun",
              "Submachine Gun", "Musket", "Grenade Launcher", "Gyroc",
              "Light Anti-Armor Weapon"]

# Далёкие специализации: -4 вместо -2 (Basic Set стр. 198, «Guns» —
# «Grenade Launcher, Gyroc и Light Anti-Armor Weapon» стоят особняком).
GUNS_FAR = {"Grenade Launcher", "Gyroc", "Light Anti-Armor Weapon"}

# Наш класс ствола -> специализация Guns, которой он кидается.
CLASS_SPEC = {
    "pistol": "Pistol", "hand_cannon": "Pistol",
    "smg": "Submachine Gun",
    "rifle": "Rifle", "carbine": "Rifle", "sniper": "Rifle",
    "shotgun": "Shotgun",
    "lmg": "Light Machine Gun", "mg": "Light Machine Gun",
    "gatling": "Light Machine Gun", "autocannon": "Light Machine Gun",
}

TABI = chr(9)
NLI = chr(10)


def spec_of(w):
    """Специализация Guns для ствола. Гироджет — своя, по Ultra-Tech."""
    if w.get("family") == "gyroc":
        return "Gyroc"
    return CLASS_SPEC.get(group_of(w)) or CLASS_SPEC.get(w.get("class")) or "Rifle"


def _default(kind, name=None, spec=None, modifier=0, indent=2):
    pad = TABI * indent
    out = [pad + "<default>", pad + TABI + f"<type>{kind}</type>"]
    if name:
        out.append(pad + TABI + f"<name>{esc(name)}</name>")
    if spec:
        out.append(pad + TABI + f"<specialization>{esc(spec)}</specialization>")
    out.append(pad + TABI + f"<modifier>{modifier}</modifier>")
    out.append(pad + "</default>")
    return out


def gun_defaults(w):
    """Полная таблица дефолтов ствола — как в боевой библиотеке ГМ."""
    if "M" in str(w.get("st", "")):
        spec = "Cannon" if group_of(w) == "autocannon" else "Machine Gun"
        rows = _default("Skill", "Gunner", spec)
        rows += _default("Skill", "Gunner", modifier=-4)
        rows += _default("DX", modifier=-4)
        return NLI.join(rows)
    own = spec_of(w)
    rows = _default("DX", modifier=-4)
    rows += _default("Skill", "Guns", own, 0)
    for spec in GUNS_SPECS:
        if spec == own:
            continue
        rows += _default("Skill", "Guns", spec,
                         -4 if spec in GUNS_FAR or own in GUNS_FAR else -2)
    # Подстановочный «Gun!» заменяет специализацию целиком (B175),
    # поэтому дефолт к нему нулевой, а не -2.
    rows += _default("Skill", "Gun!")
    return NLI.join(rows)


def weight_book(weight):
    """Вес по Basic Set стр. 270: «снаряжённый/магазин» через косую черту.

    Одно число отдаём как есть; пара «ствол, магазин» склеивается в строку
    «3/0.5». Нули и пустоты справа не пишутся: у ствола без сменного
    магазина косой черты в книге нет.
    """
    if not isinstance(weight, (list, tuple)):
        return weight
    parts = [x for x in weight if x not in (None, "")]
    if not parts:
        return None
    text = "/".join(f"{x:g}" if isinstance(x, (int, float)) else str(x)
                    for x in parts[:2])
    return text


def render_weapon(w):
    rng = w.get("range")
    if isinstance(rng, (list, tuple)):
        rng = "/".join(str(x) for x in rng)

    # Вес в данных — пара «снаряжённый ствол, один полный магазин».
    # Пишем его, как Basic Set стр. 270: «2/0.5» — вес с магазином, косая
    # черта, вес запасного магазина. Ментор читает из такой строки первое
    # число (в сумме веса группы «2/0.5» считается за 2), а второе остаётся
    # на виду у игрока — там, где его ищет всякий, кто открывал книгу.
    weight = weight_book(w.get("weight"))

    ranged = ["\t<ranged_weapon>"]
    if w.get("dmg"):
        # Решение 0085: урон идёт ПЛАИНОМ. Обёртка <v> — та же ошибка,
        # что решение 0058 нашло на рукопашке: лист её не читает,
        # и строка урона у ствола оставалась пустой.
        ranged.append(f"\t\t<damage>{esc(damage_text(w['dmg']))}</damage>")
    ranged += tag("strength", w.get("st"), "\t\t")
    ranged += tag("accuracy", w.get("acc"), "\t\t")
    ranged += tag("range", rng, "\t\t")
    ranged += tag("rate_of_fire", w.get("rof"), "\t\t")
    ranged += tag("shots", w.get("shots"), "\t\t")
    ranged += tag("bulk", w.get("bulk"), "\t\t")
    ranged += tag("recoil", w.get("rcl"), "\t\t")
    # У пороха боеприпас — патрон, у гаусса патрона нет: там снаряд задаётся
    # калибром, и в листе он должен читаться как «4mm», а не пустой строкой.
    ammo = w.get("cartridge")
    if not ammo and w.get("caliber_mm"):
        ammo = f"{w['caliber_mm']:g}mm"
    ranged += tag("ammo", ammo, "\t\t")
    # Таблица навыков — без неё ствол приезжает без броска на попадание.
    ranged.append(gun_defaults(w))
    ranged.append("\t</ranged_weapon>")

    notes = []
    if w.get("caliber_mm"):
        notes.append(f"{w['caliber_mm']} мм")
    if w.get("cartridge"):
        notes.append(str(w["cartridge"]))
    if w.get("barrel"):
        notes.append(f"ствол {w['barrel']}")
    # В карточку идёт сначала проза, потом техническая пометка: игрок
    # читает описание, ГМ — приписку вроде «ручная пушка, решение 0005».
    about = [PROSE.get(w["id"]), w.get("note")]
    about = "\n\n".join(x.strip() for x in about if x)

    return equipment(
        description=w.get("name") or w["id"],
        value=w.get("cost"),
        weight=weight,
        tl=w.get("tl"),
        lc=w.get("lc"),
        notes=" · ".join(notes),
        cats=["Оружие", "Стрелковое",
              dict(FAMILY_GROUP).get(w.get("family"), w.get("family")),
              dict(CLASS_GROUP).get(group_of(w), w.get("class"))],
        description_loc=about or None,
        blocks=["\n".join(ranged)],
    )


# ---------------------------------------------------------------------- броня

def build_armor():
    data = load("armor")
    armor = data.get("armor") or []

    out = header("Час до Полуночи: броня",
                 f"Броня кампании из данные/armor.yaml. {len(armor)} шт.")

    order = list(dict.fromkeys([a.get("table") for a in armor]))
    for table in order:
        group = [a for a in armor if a.get("table") == table]
        if not group:
            continue
        children = [render_armor(a) for a in sorted(group, key=lambda x: x.get("name", ""))]
        out += container(table or "Прочее", f"{len(group)} шт.", children,
                         color=CVET_RAZDELY.get("Броня"))

    out += footer()
    return "\n".join(out) + "\n"


def armor_effects(a):
    """Пассивные прибавки DR и условия, которые Ментор не различает сам."""
    high, low = a.get('dr'), a.get('dr_reduced')
    table = a['table']
    split = load_armor_split().get(table, {})
    rows = []
    if high is None:
        return rows, ''
    for group in a['location']:
        if group == 'all' and table == 'ballistic':
            locations = ['full body except eyes']
        elif group == 'all' and table in ('sealed_combat', 'battlesuit') and 'walker' not in a['id']:
            # Шлем в этой таблице — отдельная позиция.
            locations = ['neck','torso','groin','arms','hands','legs','feet']
        elif group == 'head':
            locations = ['skull','face','eyes']
        else:
            locations = LOCATIONS.get(group, [group])
        for loc in locations:
            if low is None or low == high:
                rows.append((loc, high, ()))
            elif table in ('ballistic','tactical_vest','tacsuit','bioplas','vacc'):
                if a['id'].startswith('space-biosuit'):
                    rows.append((loc, high, ()))
                    rows.append((loc, low-high, ('cor','cr','tox')))
                else:
                    types = ('burn','pi') if table == 'bioplas' else ('cut','pi')
                    rows.extend([(loc, low, ()), (loc, high-low, types)])
            elif table in ('sealed_combat','battlesuit','helmets'):
                rows.append((loc, high if loc in ('torso','skull') else low, ()))
                if loc == 'full body':
                    for zone in ('torso','skull') if table == 'battlesuit' else ('torso',):
                        rows.append((zone,high-low,()))
            else:
                # Для направления удара и типа источника в листе нет автоматического условия.
                rows.append((loc, low, ()))
    note = ''
    if low is not None and low != high:
        note = f"DR {high} — {split['full_dr_against']}, DR {low} — {split['reduced_dr_against']}"
        if a['id'].startswith('space-biosuit'):
            note = f"DR {low} против cor, cr и tox, DR {high} против остальных типов"
    return rows, note


@lru_cache(maxsize=1)
def load_armor_split():
    return load('armor')['split_dr']


def render_armor(a):
    rows, special = armor_effects(a)
    blocks = []
    for location, amount, types in rows:
        fields = tag('location', location, '\t\t') + tag('amount', amount, '\t\t')
        for kind in types:
            fields += tag('damage-type', kind, '\t\t')
        blocks.append('\n'.join(['\t<dr_bonus>', *fields, '\t</dr_bonus>']))
    notes = ['гибкая'] if a.get('flexible') else []
    if special:
        notes.append(special)
    if a.get("power"):
        notes.append(f"питание {a['power']}")
    if a.get("addon"):
        notes.append(f"надевается на {a.get('addon_to') or ''}".strip())
    if a.get("superscience"):
        notes.append("суперсайенс — в кампании нет")

    return equipment(
        description=a.get("name") or a["id"],
        value=a.get("cost"),
        weight=a.get("weight"),
        tl=a.get("tl"),
        lc=a.get("lc"),
        notes=" · ".join(notes),
        cats=["Броня", a.get("table")],
        reference=f"UT{a['page']}" if a.get("page") else None,
        description_loc=a.get("name_en"),
        blocks=blocks,
    )


# -------------------------------------------------------------------- гранаты

# Потолок ТУ для каталога: мир идёт на ТУ10, на ступень выше держим
# экспериментальное (правила кампании), а на две — уже не товар, а сюжет.
GRENADE_TL_CAP = 11

# «+1 за кубик на ТУ10-12» — прибавка книги, разобранная и покрытая
# тестами в скрипты/grenade_tl10.py.
from grenade_tl10 import bump as tl10_bump

# У кумулятивной и HEMP прибавка идёт только зажигательной части
# (Ultra-Tech стр. 154: «to the crushing incendiary damage»).
FIRST_TERM_ONLY = {"shaped_charge", "high_explosive_multi_purpose_hemp"}


def build_grenades():
    data = load("grenades")
    bodies = data.get("bodies") or {}
    warheads = data.get("warheads") or {}

    out = header("Час до Полуночи: гранаты",
                 "Корпус × боевая часть из данные/grenades.yaml.")

    made = 0
    skipped = 0
    for body_id, body in bodies.items():
        caliber = body.get("caliber_mm")
        children = []
        for wh_id, wh in warheads.items():
            # Книга прямо запрещает эту начинку в ручной гранате.
            if wh.get("no_hand_grenade"):
                skipped += 1
                continue
            # ТУ выше потолка каталога — не товар кампании.
            if (wh.get("tl") or 0) > GRENADE_TL_CAP:
                skipped += 1
                continue
            damage = (wh.get("damage") or {})
            # Урон боевой части задан по калибрам. Нет цифры для этого
            # корпуса — значит такой гранаты не бывает, и выдумывать нечего.
            value = damage.get(str(caliber)) or damage.get(caliber)
            if not value:
                skipped += 1
                continue
            children.append(render_grenade(body, wh, wh_id))
            made += 1
        if children:
            out += container(body.get("name") or body_id,
                             f"{len(children)} шт.", children,
                             color=CVET_RAZDELY.get("Гранаты"))

    out += footer()
    return "\n".join(out) + "\n", made, skipped


def render_grenade(body, wh, wh_id=""):
    caliber = body.get("caliber_mm")
    damage = (wh.get("damage") or {})
    value = damage.get(str(caliber)) or damage.get(caliber)

    # Кампания идёт на ТУ10, а таблицы книги напечатаны для ТУ9.
    # Прибавку применяем ЗДЕСЬ, а не оставляем припиской: иначе игрок
    # кидает ТУ9-ю гранату в ТУ10-м мире (Ultra-Tech стр. 152-156).
    tl10 = bool(wh.get("tl10_bonus"))
    if tl10 and value:
        value = tl10_bump(value, only_first=wh_id in FIRST_TERM_ONLY)

    cost = body.get("cost")
    if cost is not None and wh.get("cost_multiplier"):
        cost = cost * wh["cost_multiplier"]

    ranged = ["\t<ranged_weapon>"]
    ranged.append(f"\t\t<damage>{esc(damage_text(value))}</damage>")
    ranged += tag("strength", body.get("st"), "\t\t")
    ranged += tag("accuracy", body.get("acc"), "\t\t")
    ranged += tag("range", body.get("range"), "\t\t")
    ranged += tag("bulk", body.get("bulk"), "\t\t")
    ranged.extend(_default("Skill", "Throwing"))
    ranged.extend(_default("DX", modifier=-3))
    ranged.append("\t</ranged_weapon>")

    notes = [f"{caliber} мм"] if caliber else []
    if tl10:
        notes.append("урон уже с прибавкой ТУ10")

    return equipment(
        description=f"{body.get('name')} — {wh.get('name')}",
        value=cost,
        weight=body.get("weight"),
        # С применённой прибавкой это уже ТУ10-я граната, а не ТУ9-я.
        tl=(10 if tl10 else max(body.get("tl") or 0, wh.get("tl") or 0)) or None,
        lc=wh.get("lc", body.get("lc")),
        notes=" · ".join(notes),
        cats=["Гранаты", body.get("name")],
        description_loc=wh.get("name_en"),
        blocks=["\n".join(ranged)],
    )


# --------------------------------------------------------------------- обвесы

ATT_T1 = chr(9)
ATT_T2 = chr(9) * 2
ATT_NL = chr(10)


def attachment_effect(item):
    """Модификаторы строк оружия, в которое вложен модуль (characters.js)."""
    rows = []
    if item.get("acc_bonus"):
        rows.append(f'		<accuracy type="add">{item["acc_bonus"]:+d}</accuracy>')
    if item.get("bulk_penalty"):
        rows.append(f'		<bulk type="add">{item["bulk_penalty"]:+g}</bulk>')
    if item.get("st_bonus"):
        rows.append(f'		<strength type="add">{item["st_bonus"]:+d}</strength>')
    if item.get("skill_bonus"):
        rows.append(f'{ATT_T2}<skill_level type="add">{item["skill_bonus"]:+d}</skill_level>')
    if rows:
        return ATT_NL.join([ATT_T1 + "<equipment_modifier>", *rows,
                            ATT_T1 + "</equipment_modifier>"])


def build_attachments():
    data = load("attachments")
    items = data.get("attachments") or {}
    cats = data.get("categories") or {}

    out = header("Час до Полуночи: обвесы",
                 f"Обвесы из данные/attachments.yaml. {len(items)} шт.")

    order = list(dict.fromkeys(v.get("category") for v in items.values()))
    for cat in order:
        group = {k: v for k, v in items.items() if v.get("category") == cat}
        if not group:
            continue
        children = []
        for item_id, item in sorted(group.items(), key=lambda kv: kv[1].get("name", "")):
            notes = []
            if item.get("skill_bonus"):
                notes.append(f"навык {item['skill_bonus']:+d}")
            if item.get("power"):
                notes.append(f"питание {item['power']}")
            if item.get("acc_bonus"):
                notes.append(f"Acc {item['acc_bonus']:+d}")
            if item.get("bulk_penalty"):
                notes.append(f"Bulk {item['bulk_penalty']:+g}")
            if item.get("st_bonus"):
                notes.append(f"ST {item['st_bonus']:+d}")
            children.append(equipment(
                description=item.get("name") or item_id,
                value=item.get("cost"),
                weight=item.get("weight"),
                tl=item.get("tl"),
                lc=item.get("lc"),
                notes=" · ".join(notes),
                cats=["Модули", cats.get(cat, cat)],
                reference=item.get("source"),
                description_loc=item.get("effect"),
                blocks=[b for b in (attachment_effect(item),) if b],
            ))
        label = cats.get(cat, cat) if isinstance(cats.get(cat, cat), str) else cat
        out += container(label or "Прочее", f"{len(group)} шт.", children,
                         color=CVET_RAZDELY.get("Обвесы"))

    out += footer()
    return "\n".join(out) + "\n"


# ------------------------------------------------------------- боеприпасы

def build_ammunition():
    data = load("ammunition")
    items = data.get("ammunition") or []
    box = (data.get("meta") or {}).get("box", 20)

    out = header("Час до Полуночи: боеприпасы",
                 f"Патрон × тип из данные/ammunition.yaml. "
                 f"{len(items)} позиций по {box} выстрелов.")

    # Группа — патрон: игрок знает свой калибр и ищет, чем его зарядить.
    order = list(dict.fromkeys(i.get("cartridge_title") for i in items))
    for title in order:
        group = [i for i in items if i.get("cartridge_title") == title]
        if not group:
            continue
        out += container(title, f"{len(group)} типов",
                         [render_ammunition(i, box) for i in group],
                         color=CVET_RAZDELY.get("Боеприпасы"))

    out += footer()
    return "\n".join(out) + "\n"


def render_ammunition(item, box):
    notes = [f"{item['cps']:g} $/выстрел", f"{item['wps']:g} фн/выстрел"]
    if item.get("damage"):
        notes.append(str(item["damage"]))

    return equipment(
        description=item["name"],
        value=item.get("cost"),
        weight=item.get("weight"),
        tl=item.get("tl"),
        lc=item.get("lc"),
        notes=" · ".join(notes),
        cats=["Боеприпасы", item.get("cartridge_title"), item.get("type_name")],
        description_loc=item.get("note") or None,
    )


# ------------------------------------------------- боеприпасы ТИПАМИ (0085)

# Ultra-Tech стр. 152-156 продаёт боеприпас НЕ по калибрам, а типами:
# у типа множитель цены, делитель брони, прибавка к урону и к дальности,
# а калибр — это ствол, в который ты его зарядил. Наша библиотека до
# решения 0085 выкладывала перекрёстное произведение «патрон × тип» —
# 251 позицию, где «Бронебойный подкалиберный — 10mmCLP» и тот же
# бронебойный под 12mm были двумя разными товарами. Игрок листал
# двенадцать одинаковых списков и искал в них свой калибр.
#
# Здесь выкладываются ТИПЫ из данные/ammo.yaml, двадцать восемь штук.
# Перекрёстное произведение никуда не делось: оно живёт
# в данные/ammunition.yaml и нужно прайсу, а не листу.

AMMO_FAMILY_RU = {"гаусс": "гаусс", "рельсотрон": "рельсотрон",
                  "гранаты": "гранаты", "мины": "мины"}

TAB = chr(9)
NL = chr(10)


def ammo_modifier(t):
    """Цена патрона задаётся в прайсе. Только вариант самого оружия меняет его цену."""
    if t.get("is_standard"):
        return None  # Статблоки пороховых стволов уже рассчитаны для ETC.
    rows = []

    def row(tag, kind, value):
        rows.append(f'{TAB*2}<{tag} type="{kind}">{value:g}</{tag}>')

    if t.get("is_weapon_variant") and t.get("cost_multiplier", 1) != 1:
        row("value", "multiply", t["cost_multiplier"])
    if t.get("to_hit"):
        row("skill_level", "add", t["to_hit"])
    if t.get("armor_divisor"):
        row("damage", "damage dr", t["armor_divisor"])
    if t.get("damage_multiplier") and t["damage_multiplier"] != 1:
        row("damage", "damage multiplier", t["damage_multiplier"])
    # Обычный multiply превращает «100/1000» в текст «100/1000*1.5».
    # Множитель дальности для обеих границ выводится в заметке.
    if not rows:
        return None
    return (TAB + "<equipment_modifier>" + NL + NL.join(rows)
            + NL + TAB + "</equipment_modifier>")


def ammo_notes(t):
    """Короткая шпаргалка покроем эталона: только то, что меняет тип."""
    if t.get("is_standard"):
        return "Характеристики ETC уже учтены в пороховом оружии каталога."
    bits = []
    if t.get("cost_multiplier") and t["cost_multiplier"] != 1:
        subject = "оружия" if t.get("is_weapon_variant") else "выстрела"
        bits.append(f"×{t['cost_multiplier']:g} к цене {subject}")
    if t.get("weight_multiplier") and t["weight_multiplier"] != 1:
        bits.append(f"×{t['weight_multiplier']:g} к весу")
    if t.get("armor_divisor"):
        bits.append(f"делитель ({t['armor_divisor']:g})")
    if t.get("damage_per_die"):
        bits.append(f"{t['damage_per_die']:+g} урона за кубик")
    if t.get("damage_multiplier"):
        bits.append(f"урон ×{t['damage_multiplier']:g}")
    if t.get("range_multiplier"):
        bits.append(f"обе дальности вручную ×{t['range_multiplier']:g}")
    if t.get("damage_type_shift"):
        direction = "выше" if t["damage_type_shift"] > 0 else "ниже"
        bits.append(f"тип раны на ступень {direction}")
    if t.get("to_hit"):
        bits.append(f"{t['to_hit']:+d} к броску оружия")
    if t.get("min_caliber_mm"):
        bits.append(f"от {t['min_caliber_mm']:g} мм")
    if t.get("max_caliber_mm"):
        bits.append(f"до {t['max_caliber_mm']:g} мм")
    if t.get("damage_by_caliber"):
        bits.append("урон и доза по калибру")
    if t.get("modes"):
        bits.append("режимы скорости")
    if not bits:
        # Пустая заметка читается как «предмет недоделан». У этого типа
        # множителей нет — так и пишем, а не оставляем пробел.
        bits.append("множителей нет: цена и урон как у штатного выстрела")
    return " · ".join(bits)


def ammo_description(key, t):
    """Описание единым покроем: английский ключ, проза, чем не заряжают."""
    chunks = [key]
    if t.get("note"):
        chunks.append(str(t["note"]).strip())
    if t.get("damage_type_shift") and t.get("type_shift_below_mm"):
        chunks.append(f"Тип раны опускается на ступень у стволов тоньше "
                      f"{t['type_shift_below_mm']:g} мм.")
    if t.get("armor_divisor"):
        chunks.append("Если в исходном уроне есть множитель кубиков (например, 6dx2), "
                      f"в окне броска поставьте делитель ({t['armor_divisor']:g}) после множителя.")
    if t.get("damage_by_caliber"):
        chunks.append("Эффект по калибру\n" + "\n".join(
            f"{caliber} мм — {effect}" for caliber, effect in t["damage_by_caliber"].items()
        ))
    bad = [AMMO_FAMILY_RU.get(x, x) for x in (t.get("unavailable") or [])]
    if bad:
        chunks.append("Не бывает: " + ", ".join(bad) + ".")
    if not t.get("is_weapon_variant"):
        chunks.append("Цена и вес относятся к штатному выстрелу выбранного калибра.")
    return (NL * 2).join(c for c in chunks if c)


def build_ammo_types():
    """Боеприпасы типами Ultra-Tech, без калибров. Решение 0085."""
    data = load("ammo")
    types = data.get("ammo") or {}
    children = []
    for key, t in sorted(types.items(), key=lambda kv: kv[1].get("name", "")):
        mod = ammo_modifier(t)
        children.append(equipment(
            description=t.get("name") or key,
            value=0, weight=0,
            tl=t.get("tl"), lc=t.get("lc"),
            notes=ammo_notes(t),
            cats=["Боеприпасы", t.get("name") or key],
            reference="GURPS Ultra-Tech, 152-156",
            description_loc=ammo_description(key, t),
            blocks=[mod] if mod else (),
        ))
    return children, len(types)


# ────────────────────────────── рукопашное оружие Ultra-Tech (0086)

# Покупное рукопашное и метательное оружие книги. Вживлённые клинки сюда
# не идут: они хром, считаются от Силы носителя (решение 0030) и живут
# в библиотеке имплантов.
#
# Формат блока сверен с эталоном: <melee_weapon> с damage, reach, parry,
# strength и таблицей <default>, по которой Ментор находит навык на листе.
# Без <default> оружие приезжает без броска на попадание — та же беда,
# что была у стволов до решения 0085.

MEL_T1 = chr(9)
MEL_T2 = chr(9) * 2
MEL_T3 = chr(9) * 3
MEL_NL = chr(10)


def _mel_default(kind, name=None, modifier=0):
    if name and " (" in name and name.endswith(")"):
        name, spec = name[:-1].split(" (", 1)
    else:
        spec = None
    return _default(kind, name, spec, modifier, indent=3)


def melee_defaults(item):
    """Свой навык на 0 плюс книжные дефолты от других."""
    rows = _mel_default("Skill", item.get("skill"), 0)
    for name, mod in (item.get("skill_defaults") or []):
        # «любой мечевой -3» — не имя навыка, а фраза книги: в <default>
        # её класть нельзя, она уходит в описание.
        if name == "DX":
            rows += _mel_default("DX", modifier=mod)
        elif str(name)[:1].isascii() and str(name)[:1].isalpha():
            rows += _mel_default("Skill", name, mod)
    return rows


def _mel_block(tag, damage, reach, parry, st):
    out = [MEL_T1 + f"<{tag}>"]
    out.append(MEL_T2 + f"<damage>{esc(damage)}</damage>")
    if reach:
        out.append(MEL_T2 + f"<reach>{esc(reach)}</reach>")
    if parry is not None:
        out.append(MEL_T2 + f"<parry>{esc(parry)}</parry>")
    if st:
        out.append(MEL_T2 + f"<strength>{esc(st)}</strength>")
    return out


def render_melee_weapon(item):
    """Одна покупная железка ближнего боя."""
    blocks = _mel_block("melee_weapon", item["damage"], item.get("reach"),
                        item.get("parry"), item.get("st"))
    blocks += tag("usage", item.get("usage"), MEL_T2)
    blocks += melee_defaults(item)
    blocks.append(MEL_T1 + "</melee_weapon>")

    # Второй режим — своя строка оружия, а не приписка: у него свой урон,
    # своя досягаемость и часто свой навык (у выкидного — вообще хлыст).
    alt = item.get("alt_mode")
    if alt:
        rows = _mel_block("melee_weapon", alt["damage"], alt.get("reach"),
                          alt.get("parry"), item.get("st"))
        rows += tag("usage", alt.get("name_ru"), MEL_T2)
        rows += melee_defaults({"skill": alt.get("skill") or item.get("skill"),
                                "skill_defaults": alt.get("skill_defaults", item.get("skill_defaults"))})
        rows.append(MEL_T1 + "</melee_weapon>")
        blocks += rows

    notes = []
    if item.get("conjectural"):
        notes.append("технология условная (^)")
    if item.get("two_handed"):
        notes.append("двуручное")
    if alt:
        notes.append(alt.get("name_ru") or "второй режим")

    about = [item.get("name"), (item.get("desc_ru") or "").strip()]
    if item.get("damage_note"):
        about.append((item["damage_note"] or "").strip())
    if any("sw+1d" in mode for mode in (item["damage"], (alt or {}).get("damage", ""))):
        about.append("В окне броска сложите дополнительный кубик с уроном замаха по ST "
                     "и введите полученные кубики с делителем брони.")
    if item.get("skill_defaults"):
        phrase = ", ".join(f"{n} {m:+d}" for n, m in item["skill_defaults"])
        about.append(f"Навык: {item.get('skill')}; дефолты — {phrase}.")
    if alt:
        about.append(f"{alt.get('name_ru')}: {alt['damage']}, "
                     f"досягаемость {alt.get('reach')}, "
                     f"парирование {alt.get('parry')}.")

    src = item.get("source") or {}
    ref = (f"GURPS Ultra-Tech, {src.get('page')}"
           if src.get("book") == "ultra-tech" and src.get("page") else None)

    return equipment(
        description=item.get("name_ru") or item.get("name"),
        value=item.get("cost"),
        weight=item.get("weight"),
        tl=item.get("tl"),
        lc=item.get("lc"),
        notes=" · ".join(notes),
        cats=["Ближнебойное оружие", item.get("skill")],
        reference=ref,
        description_loc=(MEL_NL * 2).join(x for x in about if x),
        blocks=[MEL_NL.join(blocks)],
    )


def render_thrown_weapon(item):
    """Метательное: у него ranged-профиль, а не melee."""
    rows = [MEL_T1 + "<ranged_weapon>",
            MEL_T2 + f"<damage>{esc(item['damage'])}</damage>"]
    for tag, key in (("strength", "st"), ("accuracy", "acc"),
                     ("range", "range"), ("rate_of_fire", "rof"),
                     ("shots", "shots"), ("bulk", "bulk")):
        if item.get(key) is not None:
            rows.append(MEL_T2 + f"<{tag}>{esc(item[key])}</{tag}>")
    rows += melee_defaults(item)
    rows.append(MEL_T1 + "</ranged_weapon>")

    about = [item.get("name"), (item.get("desc_ru") or "").strip()]
    if item.get("skill_defaults"):
        phrase = ", ".join(f"{n} {m:+d}" for n, m in item["skill_defaults"])
        about.append(f"Навык: {item.get('skill')}; дефолты — {phrase}.")
    src = item.get("source") or {}
    ref = (f"GURPS Ultra-Tech, {src.get('page')}"
           if src.get("book") == "ultra-tech" and src.get("page") else None)

    return equipment(
        description=item.get("name_ru") or item.get("name"),
        value=item.get("cost"),
        weight=item.get("weight"),
        tl=item.get("tl"),
        lc=item.get("lc"),
        notes="технология условная (^)" if item.get("conjectural") else "",
        cats=["Ближнебойное оружие", "Метательное"],
        reference=ref,
        description_loc=(MEL_NL * 2).join(x for x in about if x),
        blocks=[MEL_NL.join(rows)],
    )


def build_melee_fragment():
    """Тот же раздел отдельным файлом — для сводной библиотеки."""
    kids, n = build_melee_weapons()
    out = header("Час до Полуночи: ближний бой",
                 f"Покупное рукопашное и метательное оружие Ultra-Tech. {n} шт.")
    out += kids
    out += footer()
    return "\n".join(out) + "\n"


def build_melee_weapons():
    """Раздел «Ближнебойное оружие» для библиотеки оружия."""
    data = load("melee_weapons")
    melee = data.get("melee") or []
    thrown = data.get("thrown") or []
    kids = [render_melee_weapon(i) for i in melee]
    kids += container("Метательное", f"{len(thrown)} шт.",
                      [render_thrown_weapon(i) for i in thrown]) if thrown else []
    return kids, len(melee) + len(thrown)


# ----------------------------------------------------------------------- сбор

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="",
                    choices=["", "oruzhie", "bronya", "granaty", "obvesy", "blizhniy-boy",
                             "boepripasy"],
                    help="собрать только одну библиотеку")
    ap.add_argument("--stdout", action="store_true", help="напечатать, не записывая")
    a = ap.parse_args()

    grenades_text, grenades_made, grenades_skipped = build_grenades()
    BUILDS = {
        "oruzhie": ("oruzhie.eqp", build_weapons, "оружие"),
        "bronya": ("bronya.eqp", build_armor, "броня"),
        "granaty": ("granaty.eqp", lambda: grenades_text, "гранаты"),
        "obvesy": ("obvesy.eqp", build_attachments, "обвесы"),
        "boepripasy": ("boepripasy.eqp", build_ammunition, "боеприпасы"),
        # Решение 0086: покупное ближнебойное оружие Ultra-Tech.
        "blizhniy-boy": ("blizhniy-boy.eqp", build_melee_fragment, "ближний бой"),
    }

    targets = [a.only] if a.only else list(BUILDS)

    for key in targets:
        filename, builder, label = BUILDS[key]
        text = builder()
        if a.stdout:
            sys.stdout.write(text)
            continue
        OUTDIR.mkdir(parents=True, exist_ok=True)
        path = OUTDIR / filename
        path.write_text(text, encoding="utf-8")
        count = text.count("<equipment version=")
        extra = ""
        if key == "granaty":
            extra = f", пропущено сочетаний без урона: {grenades_skipped}"
        print(f"{path.relative_to(ROOT)}: {count} предметов ({label}){extra}")


if __name__ == "__main__":
    main()
