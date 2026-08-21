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
import sys, argparse, html, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTDIR = ROOT / "каталог" / "gmentor"


def load(name):
    return yaml.safe_load((ROOT / "данные" / f"{name}.yaml").read_text(encoding="utf-8"))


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
    "body": ["torso"],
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


def esc(text):
    """Ментор разбирает библиотеку как HTML, поэтому экранируем по-HTML."""
    return html.escape(str(text), quote=False)


def money(value):
    try:
        return "{:,}".format(int(value)).replace(",", " ")
    except (TypeError, ValueError):
        return str(value)


def tag(name, value, indent="\t"):
    if value is None or value == "":
        return []
    return [f"{indent}<{name}>{esc(value)}</{name}>"]


def categories(items, indent="\t"):
    good = [c for c in items if c]
    if not good:
        return []
    out = [f"{indent}<categories>"]
    for c in good:
        out.append(f"{indent}\t<category>{esc(c)}</category>")
    out.append(f"{indent}</categories>")
    return out


def equipment(description, value=None, weight=None, tl=None, lc=None,
              notes=None, cats=(), reference=None, description_loc=None,
              blocks=()):
    """Общая обёртка предмета. Порядок полей — как в библиотеках Ментора."""
    out = ['<equipment version="3" state="not carried">']
    out += tag("description", description)
    out += tag("value", value)
    out += tag("weight", weight)
    out.append("\t<quantity>1</quantity>")
    out += tag("notes", notes)
    for block in blocks:
        out.append(block)
    out += tag("tech_level", tl)
    out += tag("legality_class", lc)
    out += categories(cats)
    out += tag("reference", reference)
    out += tag("description-loc", description_loc)
    out.append("</equipment>")
    return "\n".join(out)


def container(name, note, children):
    out = ['<equipment_container open="no">']
    out += tag("description", name)
    out += tag("notes", note)
    out += children
    out.append("</equipment_container>")
    return out


def header(title, note):
    return ['<!--?xml version="1.0" encoding="UTF-8" ?-->',
            f"<name>{esc(title)}</name>",
            f"<notes>{esc(note)}</notes>",
            "<equipment_list>"]


def footer():
    return ["</equipment_list>"]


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
                              [render(w) for w in group])
            total += len(group)
            placed.update(id(w) for w in group)
        rest = sorted([w for w in in_family if id(w) not in placed],
                      key=lambda x: x.get("name", ""))
        if rest:
            kids += container("Прочее", f"{len(rest)} шт.",
                              [render(w) for w in rest])
            total += len(rest)
            placed.update(id(w) for w in rest)
        blocks += container(fam_title, f"{total} шт.", kids)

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


def render_weapon(w):
    rng = w.get("range")
    if isinstance(rng, (list, tuple)):
        rng = "/".join(str(x) for x in rng)

    # Вес в данных — пара «ствол, снаряжение». Ментор считает вес одним
    # числом, поэтому второй уезжает в заметку, а не теряется.
    weight = w.get("weight")
    ammo_weight = None
    if isinstance(weight, (list, tuple)):
        weight, ammo_weight = (list(weight) + [None, None])[:2]

    ranged = ["\t<ranged_weapon>"]
    if w.get("dmg"):
        ranged.append(f"\t\t<damage><v>{esc(w['dmg'])}</v></damage>")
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
    ranged.append("\t</ranged_weapon>")

    notes = []
    if w.get("caliber_mm"):
        notes.append(f"{w['caliber_mm']} мм")
    if w.get("cartridge"):
        notes.append(str(w["cartridge"]))
    if w.get("barrel"):
        notes.append(f"ствол {w['barrel']}")
    if ammo_weight:
        notes.append(f"снаряжение {ammo_weight} фн")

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
        out += container(table or "Прочее", f"{len(group)} шт.", children)

    out += footer()
    return "\n".join(out) + "\n"


def render_armor(a):
    dr = a.get("dr")
    blocks = []
    if dr is not None:
        for loc in (a.get("location") or []):
            for mapped in LOCATIONS.get(loc, [loc]):
                blocks.append("\t<dr_bonus>\n"
                              f"\t\t<location>{esc(mapped)}</location>\n"
                              f"\t\t<amount><v>{esc(dr)}</v></amount>\n"
                              "\t</dr_bonus>")

    notes = []
    if a.get("flexible"):
        notes.append("гибкая")
    if a.get("dr_reduced") is not None:
        # Раздельный DR: против дробящего броня держит хуже — Ментор
        # такую пару не хранит, поэтому вторая цифра идёт в заметку.
        notes.append(f"DR против дробящего {a['dr_reduced']}")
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
            damage = (wh.get("damage") or {})
            # Урон боевой части задан по калибрам. Нет цифры для этого
            # корпуса — значит такой гранаты не бывает, и выдумывать нечего.
            value = damage.get(str(caliber)) or damage.get(caliber)
            if not value:
                skipped += 1
                continue
            children.append(render_grenade(body, wh))
            made += 1
        if children:
            out += container(body.get("name") or body_id,
                             f"{len(children)} шт.", children)

    out += footer()
    return "\n".join(out) + "\n", made, skipped


def render_grenade(body, wh):
    caliber = body.get("caliber_mm")
    damage = (wh.get("damage") or {})
    value = damage.get(str(caliber)) or damage.get(caliber)

    cost = body.get("cost")
    if cost is not None and wh.get("cost_multiplier"):
        cost = cost * wh["cost_multiplier"]

    ranged = ["\t<ranged_weapon>"]
    ranged.append(f"\t\t<damage><v>{esc(value)}</v></damage>")
    ranged += tag("strength", body.get("st"), "\t\t")
    ranged += tag("accuracy", body.get("acc"), "\t\t")
    ranged += tag("range", body.get("range"), "\t\t")
    ranged += tag("bulk", body.get("bulk"), "\t\t")
    ranged.append("\t</ranged_weapon>")

    notes = [f"{caliber} мм"] if caliber else []
    if wh.get("tl10_bonus"):
        notes.append("на ТУ10 усилена")

    return equipment(
        description=f"{body.get('name')} — {wh.get('name')}",
        value=cost,
        weight=body.get("weight"),
        tl=max(body.get("tl") or 0, wh.get("tl") or 0) or None,
        lc=wh.get("lc", body.get("lc")),
        notes=" · ".join(notes),
        cats=["Гранаты", body.get("name")],
        description_loc=wh.get("name_en"),
        blocks=["\n".join(ranged)],
    )


# --------------------------------------------------------------------- обвесы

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
            children.append(equipment(
                description=item.get("name") or item_id,
                value=item.get("cost"),
                weight=item.get("weight"),
                tl=item.get("tl"),
                lc=item.get("lc"),
                notes=" · ".join(notes),
                cats=["Обвесы", cats.get(cat, cat)],
                description_loc=item.get("effect"),
            ))
        label = cats.get(cat, cat) if isinstance(cats.get(cat, cat), str) else cat
        out += container(label or "Прочее", f"{len(group)} шт.", children)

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
                         [render_ammunition(i, box) for i in group])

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


# ----------------------------------------------------------------------- сбор

ap = argparse.ArgumentParser()
ap.add_argument("--only", default="",
                choices=["", "oruzhie", "bronya", "granaty", "obvesy",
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
