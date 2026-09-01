#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает таблицы рукопашного хрома в правила/06-rukopashnyy-hrom.md.

    python скрипты/render_melee.py
    python скрипты/render_melee.py --stdout

Почему это отдельный рендер, а не колонка в 00-tablicy.md. У рукопашного
импланта нет «урона» как числа: урон — это формула от силы владельца
(решение 0030). Печатать её надо вместе с досягаемостью, парированием
и навыком, иначе строка не читается. Это оружейный профиль, и он просится
в отдельную таблицу.

Главная колонка — «Урон». Она СЧИТАЕТСЯ из черт импланта, а не берётся
из текста: тип урона — из имени черты (striker_cutting -> реж.), прибавка
за кубик — из правила черты, делитель брони — из модификатора. Разойтись
с YAML она не может по построению.

Вторая таблица — тот же имплант при разной силе. Она нужна затем, что
спор «сильный имплант или слабый» без неё идёт вслепую: 2к+6 при силе 22
и 1к при силе 10 — это один и тот же статблок.
"""
import sys, argparse, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = yaml.safe_load((ROOT / "данные" / "implants.yaml").read_text(encoding="utf-8"))
OUT = ROOT / "правила" / "06-rukopashnyy-hrom.md"

IMPLANTS = DATA.get("implants") or []
MELEE = (DATA.get("meta") or {}).get("melee") or {}
MATERIALS = MELEE.get("materials") or {}
SKILLS = (MELEE.get("skills") or {}).get("table") or {}
CHASSIS = MELEE.get("chassis") or {}
DELIVERY = MELEE.get("delivery") or {}
STACKING = MELEE.get("layer_stacking") or {}

ap = argparse.ArgumentParser()
ap.add_argument("--stdout", action="store_true")
a = ap.parse_args()

# ---------------------------------------------------------------- урон

# Basic Set стр. 16, таблица урона. Держится здесь, а не в YAML, потому что
# это не данные кампании, а константа системы: править её нельзя.
THRUST = {
    1: (1, -6), 2: (1, -6), 3: (1, -5), 4: (1, -5), 5: (1, -4), 6: (1, -4),
    7: (1, -3), 8: (1, -3), 9: (1, -2), 10: (1, -2), 11: (1, -1), 12: (1, -1),
    13: (1, 0), 14: (1, 0), 15: (1, 1), 16: (1, 1), 17: (1, 2), 18: (1, 2),
    19: (2, -1), 20: (2, -1), 21: (2, 0), 22: (2, 0), 23: (2, 1), 24: (2, 1),
    25: (2, 2), 26: (2, 2), 27: (3, -1), 28: (3, -1), 29: (3, 0), 30: (3, 0),
    31: (3, 1), 32: (3, 1), 33: (3, 2), 34: (3, 2), 35: (4, -1), 36: (4, -1),
    37: (4, 0), 38: (4, 0), 39: (4, 1), 40: (4, 1),
}

TYPE_RU = {"cr": "дроб.", "cut": "реж.", "imp": "пронз.",
           "pi++": "бол. прон.", "pi": "прон.", "tox": "яд"}

STRIKER_TYPE = {
    "striker_crushing": "cr",
    "striker_pi_large": "pi++",
    "striker_cutting": "cut",
    "striker_impaling": "imp",
    "impaling_striker": "imp",
}
CLAW_RULE = {                       # (тип урона, прибавка за кубик)
    "claws_blunt": ("cr", 1),
    "claws_sharp": ("cut", 0),
    "claws_talons": ("imp", 0),
    "claws_long_talons": ("imp", 1),
}
DIVISOR = {"armor_divisor_2": 2, "armor_divisor_3": 3,
           "armor_divisor_5": 5, "armor_divisor_10": 10}

CARRIER_RU = {"striker_crushing": "дробящий ударник",
              "striker_pi_large": "большой проникающий ударник",
              "striker_cutting": "режущий клинок",
              "striker_impaling": "пронзающий шип",
              "claws_sharp": "острые когти",
              "claws_talons": "длинные когти",
              "claws_long_talons": "очень длинные когти"}


def im_melee(p):
    return p["im"].get("melee") or {}


def dice_str(d, add):
    if add > 0:
        return f"{d}к+{add}"
    if add < 0:
        return f"{d}к{add}"
    return f"{d}к"


def mode_from_striker(name, mods, default_div=None):
    """Один режим атаки из черты-ударника."""
    return {
        "dtype": STRIKER_TYPE[name],
        # Basic Set стр. 88: ударник бьёт thrust с +1 за кубик.
        # Ограничение Weak снимает прибавку.
        "per_die": 0 if "striker_weak" in mods else 1,
        # Martial Arts стр. 47, Limb: ударник — это сама конечность, значит
        # урон считается как за обычный удар (кулак — thr-1), а прибавка
        # идёт СВЕРХУ. Голень бьёт от полного thrust: пинок сильнее кулака.
        "base": "thr-1" if "striker_limb_arm" in mods else "thr",
        "divisor": next((v for m, v in DIVISOR.items() if m in mods),
                        default_div),
    }


def profile(im):
    """Разбирает имплант в оружейный профиль. None — не рукопашный."""
    m = im.get("melee")
    if not m:
        return None

    mat_div = (MATERIALS.get(m.get("material")) or {}).get("divisor")

    p = {"id": im["id"], "im": im, "chassis": m.get("chassis"),
         "reach": m.get("reach", "C"), "parry": m.get("parry", "—"),
         "skill": m.get("skill", "—"), "skill_alt": m.get("skill_alt"),
         "material": m.get("material"), "to_hit": m.get("to_hit"),
         "note": m.get("note"), "fixed": m.get("damage"),
         "arm_st": 0, "striking_st": 0, "modes": []}

    for t in im.get("traits") or []:
        name, mods = t.get("trait"), set(t.get("mods") or [])
        if name in STRIKER_TYPE:
            p["modes"].append(mode_from_striker(name, mods))
        elif name in CLAW_RULE:
            dtype, per_die = CLAW_RULE[name]
            # Коготь бьёт как кулак и НЕ получает +1 за кубик,
            # если он не тупой и не очень длинный. Basic Set стр. 42.
            p["modes"].append({"dtype": dtype, "per_die": per_die,
                               "base": "thr-1",
                               "divisor": next((v for k, v in DIVISOR.items()
                                                if k in mods), None)})
        elif name == "arm_st":
            p["arm_st"] += t.get("levels", 1)
        elif name == "striking_st":
            p["striking_st"] += t.get("levels", 1)

    # Запись, у которой черты ещё не разобраны (осталась на скобках),
    # объявляет ударник полем melee.striker. Иначе профиль был бы врущим:
    # без черты скрипт не увидел бы ни типа урона, ни прибавки за кубик.
    if not p["modes"] and m.get("striker"):
        p["modes"].append(mode_from_striker(m["striker"], set(), mat_div))

    # Материал имплата подставляется в делитель ТОЛЬКО когда режим один.
    # У «Кулака судьбы» два режима: кулак — голый сплав, штырь — вибро.
    # Общий материал на оба означал бы, что кулаком тоже режут броню впятеро.
    if len(p["modes"]) == 1 and p["modes"][0]["divisor"] is None:
        p["modes"][0]["divisor"] = mat_div

    return p


def one_damage(mode, eff):
    d, add = THRUST.get(max(1, min(40, eff)), (1, -2))
    if mode["base"] == "thr-1":
        add -= 1
    add += mode["per_die"] * d
    s = dice_str(d, add)
    if mode["divisor"]:
        s += f" ({mode['divisor']})"
    return f"{s} {TYPE_RU.get(mode['dtype'], mode['dtype'] or '')}".strip()


def damage(p, st):
    """Урон импланта при силе владельца st. Несколько режимов — через «/»."""
    if p["chassis"] == "contact":
        return "—"
    if p["fixed"]:
        return p["fixed"]
    if not p["modes"]:
        return "—"
    eff = st + p["arm_st"] + p["striking_st"]
    return " / ".join(one_damage(md, eff) for md in p["modes"])


def one_formula(mode):
    s = mode["base"]
    if mode["per_die"]:
        s += f", +{mode['per_die']}/кубик"
    if mode["divisor"]:
        s += f" ({mode['divisor']})"
    return f"{s} {TYPE_RU.get(mode['dtype'], mode['dtype'] or '')}".strip()


def own_st(p):
    """Своя Сила импланта — то, что он прибавляет к силе владельца.

    Решение 0082. Без этой приписки две записи каталога печатались
    одинаковой строкой «thr, +1/кубик (10) реж.», хотя у улучшенной
    внутри стоит Ударная сила +4, и урон у неё на два кубика больше.
    Разницу было видно только в таблице «Тот же хром при разной силе»,
    то есть через экран прокрутки от самой записи.
    """
    bits = []
    if p["arm_st"]:
        bits.append(f"+{p['arm_st']} Силы рук")
    if p["striking_st"]:
        bits.append(f"+{p['striking_st']} Ударной силы")
    return ", ".join(bits)


def formula(p):
    """Формула урона без подстановки силы — для колонки таблицы."""
    if p["chassis"] == "contact":
        return "не наносит, идёт с ударом"
    if p["fixed"]:
        return p["fixed"]
    if not p["modes"]:
        return "—"
    base = " / ".join(one_formula(md) for md in p["modes"])
    extra = own_st(p)
    return f"{base}; {extra}" if extra else base


def money(v):
    return f"${v:,.0f}".replace(",", " ") if isinstance(v, (int, float)) else "—"


# ---------------------------------------------------------------- вывод

def main():
    rows = [x for x in (profile(im) for im in IMPLANTS) if x]
    rows.sort(key=lambda p: (p["chassis"] or "", p["im"].get("tl") or 0,
                             p["im"].get("name") or ""))

    L = ["<!-- СГЕНЕРИРОВАНО скриптом скрипты/render_melee.py — "
         "руками не править. -->",
         "<!-- Проза этого файла живёт выше маркера MELEE:START. -->", ""]

    L += ["## Оружейные профили", "",
          "Урон считается от **силы владельца**, а не печатается числом. "
          "«thr» —",
          "колющий урон по силе (Basic Set стр. 16), «thr-1» — обычный удар "
          "кулаком.",
          "«+1/кубик» — прибавка ударника (Basic Set стр. 88). В скобках — "
          "делитель брони.", ""]

    by_chassis = {}
    for p in rows:
        by_chassis.setdefault(p["chassis"], []).append(p)

    order = ["fist", "blade", "gear", "contact"]
    for ch in order + [c for c in by_chassis if c not in order]:
        group = by_chassis.get(ch)
        if not group:
            continue
        spec = CHASSIS.get(ch) or {}
        title = spec.get("ru") or {"gear": "Встроенный предмет"}.get(ch, ch)
        L += [f"### Шасси «{title}»", ""]
        if spec.get("damage"):
            L += [f"*{spec['damage']}. Навык: {spec.get('skill', '—')}. "
                  f"Парирование: {spec.get('parry', '—')}.*", ""]

        # У контактного шасси нет урона, зато есть способ доставки —
        # и это единственное, что о нём нужно знать за столом.
        if ch == "contact":
            head = ["ТУ", "Имплант", "Эффект", "Доставка", "Где",
                    "Сквозь броню", "Перезар.", "Очки", "Изделие"]
            L += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
            for p in group:
                im, m = p["im"], im_melee(p)
                dv = DELIVERY.get(m.get("delivery")) or {}
                L.append("| " + " | ".join([
                    str(im.get("tl") or "—"),
                    str(im.get("name_ru") or im.get("name")),
                    m.get("effect", "—"),
                    dv.get("ru", m.get("delivery") or "—"),
                    {"hand": "кисть", "skin": "кожа"}.get(m.get("limb"),
                                                          m.get("limb") or "—"),
                    m.get("vs_armor", "—"),
                    m.get("recharge", "—"),
                    "—" if im.get("points") is None else str(im["points"]),
                    money(im.get("cost")),
                ]) + " |")
            L.append("")
            L += ["*«Сквозь броню» — главное различие двух шасси. Оглушение "
                  "побочным эффектом",
                  "срабатывает, только если урон пробил DR (Basic Set "
                  "стр. 109). Воздействие",
                  "работает всегда: броня лишь помогает сопротивляться.*", ""]
            continue

        head = ["ТУ", "Имплант", "Урон", "Досяг.", "Парир.", "Навык",
                "Очки", "Изделие"]
        L += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        for p in group:
            im = p["im"]
            skill = p["skill"]
            if p["to_hit"]:
                skill += f" {p['to_hit']:+d}"
            L.append("| " + " | ".join([
                str(im.get("tl") or "—"),
                str(im.get("name_ru") or im.get("name")),
                formula(p),
                p["reach"],
                p["parry"],
                skill,
                "—" if im.get("points") is None else str(im["points"]),
                money(im.get("cost")),
            ]) + " |")
        L.append("")

    # ---- слой, встроенный в клинок: он не отдельный имплант, и в таблице
    # контактного шасси его нет — а знать о нём надо.
    carried = [p for p in rows if im_melee(p).get("layer_delivery")]
    if carried:
        L += ["### Слой, встроенный в клинок", "",
              "| Имплант | Эффект | Доставка | Носитель |",
              "|---|---|---|---|"]
        for p in carried:
            m = im_melee(p)
            dv = DELIVERY.get(m["layer_delivery"]) or {}
            L.append(f"| {p['im'].get('name_ru') or p['im'].get('name')} | "
                     f"{m.get('layer_effect', '—')} | "
                     f"{dv.get('ru', m['layer_delivery'])} | "
                     f"{CARRIER_RU.get(m.get('layer_carrier'), m.get('layer_carrier') or '—')} |")
        L.append("")

    # ---- как доходит слой
    if DELIVERY:
        L += ["## Как контактный слой доходит до цели", "",
              "Контактный имплант **не тратит атаку**: он срабатывает "
              "на том касании,",
              "которое уже произошло. Броска на попадание у него своего "
              "нет — работает",
              "бросок несущей атаки, а у ауры броска нет вовсе.", ""]
        for k, v in DELIVERY.items():
            src = v.get("source") or {}
            book = {"basic-set": "Basic Set", "ultra-tech": "Ultra-Tech",
                    "martial-arts": "Martial Arts"}.get(src.get("book"),
                                                        src.get("book", ""))
            L += [f"**{v.get('ru', k)}** ({book} стр. {src.get('page', '?')}). "
                  f"{' '.join((v.get('rule') or '').split())}", ""]
        if STACKING.get("rule"):
            L += ["**Сколько слоёв за атаку.** "
                  + " ".join(STACKING["rule"].split()), ""]

    # ---- что это в кубиках
    shown = [p for p in rows if p["chassis"] in ("fist", "blade")]
    ST_COLS = [10, 12, 14, 18, 22]
    L += ["## Тот же хром при разной силе", "",
          "Колонка — сила ВЛАДЕЛЬЦА до импланта. Прибавки самого импланта "
          "(Сила рук,",
          "Ударная сила) уже учтены. Бонусы Драки и Карате — сверху и здесь "
          "не показаны:",
          "Драка на DX+2 даёт +1 за кубик, Карате на DX+1 и выше — +2 за "
          "кубик.", "",
          "| Имплант | " + " | ".join(f"ST {s}" for s in ST_COLS) + " |",
          "|---|" + "---|" * len(ST_COLS)]
    for p in shown:
        L.append("| " + str(p["im"].get("name_ru") or p["im"].get("name"))
                 + " | " + " | ".join(damage(p, s) for s in ST_COLS) + " |")
    L.append("")

    # ---- материалы
    L += ["## Материал клинка", "",
          "Делитель брони берётся только отсюда (Ultra-Tech стр. 163-164). "
          "Книжные",
          "прибавки к урону на ударник не переносятся: он уже даёт +1 за "
          "кубик, и это",
          "тот же слот — см. решение 0030.", "",
          "| Материал | ТУ | Делитель | Цена клинка | LC |",
          "|---|---|---|---|---|"]
    for k, v in MATERIALS.items():
        L.append(f"| {v.get('ru', k)} | {v.get('tl', '—')} | "
                 f"{('(' + str(v['divisor']) + ')') if v.get('divisor') else '—'} | "
                 f"x{v.get('cost_mult', 1)} | {v.get('lc', '—')} |")
    L.append("")

    # ---- навыки
    L += ["## Форма клинка и навык", "",
          "Martial Arts стр. 47 разрешает кидать такую способность против "
          "обычного",
          "боевого навыка вместо навыка «Врождённая атака»: «This is a "
          "\"special",
          "effect\"... It doesn't affect point cost.» Значит клинок в "
          "предплечье честно",
          "бьётся мечом.", "",
          "| Форма | Навык | Запасной |", "|---|---|---|"]
    for k, v in SKILLS.items():
        L.append(f"| {v.get('ru', k)} | {v.get('skill', '—')} | "
                 f"{v.get('alt', '—')} |")
    L.append("")

    text = "\n".join(L)

    if a.stdout:
        print(text)
        return

    marker_s, marker_e = "<!-- MELEE:START -->", "<!-- MELEE:END -->"
    old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
    if marker_s in old and marker_e in old:
        head = old.split(marker_s)[0]
        tail = old.split(marker_e)[1]
        OUT.write_text(head + marker_s + "\n" + text + "\n" + marker_e + tail,
                       encoding="utf-8")
    else:
        sys.exit(f"в {OUT.relative_to(ROOT)} нет маркеров "
                 f"{marker_s} / {marker_e} — вставить их вручную")
    print(f"рукопашных имплантов: {len(rows)} -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
