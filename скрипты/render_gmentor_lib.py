#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает библиотеку имплантов для GMentor (gmentor.ru) из данные/implants.yaml.

    python скрипты/render_gmentor_lib.py                  # каталог/gmentor/hrom-2.0.adq
    python скрипты/render_gmentor_lib.py --points real    # очки как обычные очки GURPS
    python скрипты/render_gmentor_lib.py --stdout

## Что это за формат

GMentor держит библиотеки в формате GCS (GURPS Character Sheet) с русскими
расширениями. Файл библиотеки — не документ целиком, а фрагмент: подряд
идущие `<name>`, `<notes>`, `<advantage_list>`. Ментор вставляет его внутрь
своего `<lib-xml>` и разбирает как HTML, поэтому корневой элемент не нужен
и объявление xml закомментировано — ровно так сделано в его собственной
`lib/Russian/Ultra-Tech/Cybernetics.php`, с которой сверялся формат.

Имплант ложится на `<advantage_container type="meta trait">`: контейнер —
это сам имплант с ценой и ТУ, а вложенные `<advantage>` — черты, которые он
даёт. Это та же модель, что у Ultra-Tech в самом Менторе.

## Очки: два режима, и по умолчанию не тот, что кажется

В кампании импланты покупаются за деньги и стоят 0 очков персонажа
(решение 0001), а их очковая стоимость — это Нагрузка киберпсихоза
(решение 0008). Ментор про Хром 2.0 не знает и сложит любые `base_points`
в общую стоимость листа, разнеся лимит 250.

Поэтому по умолчанию (`--points load`) в `base_points` пишется 0, а честная
цифра уезжает в `<notes>` как «Нагрузка N» — лист остаётся в лимите, а
счётчик Нагрузки собирает скрипт `каталог/gmentor/hrom-2.0.js`, который
вставляется в лист через штатное поле Custom JS.

`--points real` выставляет настоящие очки. Это нужно, если лист ведётся
по книжным правилам, без Хрома 2.0.

## Формат черт: как в «Народный перевод / Ultra-Tech / Cybernetics»

Прежняя редакция клала внутрь мета-черты одну пустышку с `base_points 0`,
а состав держала прозой в описании. Ментор считал такой имплант в ноль,
компоненты нельзя было ни увидеть, ни настроить, а Нагрузку приходилось
выскребать из текста заметки скриптом.

Теперь внутрь кладутся **настоящие черты**: `points_per_level` + `levels`
у уровневых, `base_points` у плоских, и активные `<modifier>` с процентами.
Ментор считает сам, и его сумма — это ХРОМ персонажа.

## Общие черты импланта — это ОГРАНИЧЕНИЯ, а не отдельные черты

UT207 дословно: «Cybernetic advantages often have the limitation Temporary
Disadvantage (Electrical, -20%)» и «Cybernetic replacement parts ... are
bought as a crippling disadvantage with the Mitigator (-70%) limitation.
This limitation is assumed to include the effects of the Electrical,
Maintenance (1 person, monthly), and Unhealing disadvantages for that
body part».

То есть Electrical и Maintenance вешаются модификаторами на преимущество,
а у заменяющих частей уже включены в Mitigator −70%. Отдельной чертой
в списке они считались бы дважды. Проверяет это
`скрипты/validate_book_priority.py`.

## Чего этот скрипт не делает

Не пересчитывает очки. Цифры берутся из implants.yaml как есть — он
единственный источник истины; скрипт только раскладывает их по тегам.
"""
import sys, argparse, html, yaml, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

# Рукопашный хром (решение 0030) считается не здесь: профиль и формулу урона
# уже строит render_melee.py, и он покрыт test_melee.py. Вторая реализация
# той же механики разошлась бы с первой на первой же правке.
#
# Импорт под подменённым sys.argv: render_melee разбирает аргументы на уровне
# модуля (`ap.parse_args()` в строке 40), и на импорте он увидел бы НАШИ
# ключи — падал бы на «unrecognized arguments: --points».
_argv = sys.argv
sys.argv = sys.argv[:1]
try:
    import render_melee as MELEE
finally:
    sys.argv = _argv
DATA = yaml.safe_load((ROOT / "данные" / "implants.yaml").read_text(encoding="utf-8"))
TRAITS_DATA = yaml.safe_load((ROOT / "данные" / "traits.yaml").read_text(encoding="utf-8"))

IMPLANTS = DATA.get("implants") or []
META = DATA.get("meta") or {}
PARTS = META.get("parts") or {}
FEES = META.get("surgery_fees") or {}
TRAITS = TRAITS_DATA.get("traits") or {}
MODIFIERS = TRAITS_DATA.get("modifiers") or {}

SURGERY_RU = {"simple": "простая", "minor": "малая",
              "major": "серьёзная", "radical": "радикальная"}

# Сокращения книг те же, что Ментор пишет в <reference>: B100, UT209.
BOOKS = {"basic-set": "B", "ultra-tech": "UT",
         "martial-arts": "MA", "bio-tech": "BT"}

ap = argparse.ArgumentParser()
ap.add_argument("--points", choices=["load", "real"], default="load",
                help="load — 0 очков и Нагрузка в заметке (по умолчанию); real — очки GURPS")
ap.add_argument("--part", default="", help="только одна часть тела")
ap.add_argument("--out", default="", help="куда писать")
ap.add_argument("--stdout", action="store_true", help="напечатать, не записывая")
a = ap.parse_args()


def esc(text):
    """Ментор разбирает библиотеку как HTML, поэтому экранируем по-HTML."""
    return html.escape(str(text), quote=False)


def money(value):
    return "${:,}".format(int(value)).replace(",", " ")


def ref(source):
    """{book: ultra-tech, page: 209} -> UT209. Нет книги — нет ссылки."""
    if not isinstance(source, dict):
        return ""
    book = BOOKS.get(source.get("book"))
    page = source.get("page")
    return f"{book}{page}" if book and page else ""


def trait_points(entry):
    """Очки черты берём из данных. Считать самим — значит спорить с YAML."""
    return entry.get("points")


def modifier_note(mod_ids):
    """Модификаторы — текстом: «Partial: одна кисть (−80%)»."""
    parts = []
    for mod_id in mod_ids or []:
        mod = MODIFIERS.get(mod_id)
        if not mod:
            parts.append(mod_id)
            continue
        name = mod.get("name", mod_id)
        if "%" in name:
            # Имя вроде «Mitigator, −70%» уже несёт процент — не дублируем.
            parts.append(name)
        elif mod.get("percent") is not None:
            parts.append(f"{name} ({mod['percent']:+d}%)")
        elif mod.get("points") is not None:
            parts.append(f"{name} ({mod['points']:+d} очк.)")
        else:
            parts.append(name)
    return "; ".join(parts)


def implant_notes(imp, load):
    """Строка под названием импланта: ТУ, деньги, КЛ, операция, Нагрузка."""
    bits = [f"ТУ{imp['tl']}"]

    if imp.get("cost") is not None:
        bits.append(money(imp["cost"]))
    elif imp.get("cost_formula"):
        bits.append(imp["cost_formula"])

    surgery = imp.get("surgery") or {}
    if surgery.get("level"):
        count = surgery.get("count") or 1
        label = SURGERY_RU.get(surgery["level"], surgery["level"])
        bits.append(f"операция {label}" + (f" ×{count}" if count > 1 else ""))

    if imp.get("install"):
        bits.append(f"установка {money(imp['install'])}")
    if imp.get("cost_total"):
        bits.append(f"итого {money(imp['cost_total'])}")
    if imp.get("lc") is not None:
        bits.append(f"КЛ{imp['lc']}")

    # Нагрузка идёт в заметку всегда: в режиме load её больше взять неоткуда,
    # а в режиме real она дублирует очки — пусть будет видно обе.
    if imp.get("points") is not None:
        bits.append(f"Нагрузка {imp['points']}")

    if imp.get("homebrew"):
        bits.append("хоумрул")
    if imp.get("military"):
        bits.append("военный")

    return " · ".join(bits)


def implant_notes_mentor(imp, load):
    """Заметка покроем Ментора: «ТУ10. Нагрузка 28. $18 000. КЛ4.»

    Решение 0058. Раньше мы писали свой длинный ряд через точку с запятой,
    куда сваливали и операцию, и установку, и итог. На живом листе заметка
    короткая и точками: «TL10. 34 points. $42,000. LC4.» Доступность там
    не в заметке, а последней строкой описания — туда её и уводим.
    """
    bits = []
    if imp.get("tl") is not None:
        bits.append(f"ТУ{imp['tl']}.")
    if imp.get("points") is not None:
        bits.append(f"Нагрузка {imp['points']}." if load
                    else f"{imp['points']} очк.")
    elif imp.get("variable"):
        bits.append("Нагрузка переменная.")
    if imp.get("cost") is not None:
        bits.append(money(imp["cost"]) + ".")
    elif imp.get("cost_formula"):
        bits.append(imp["cost_formula"] + ".")
    if imp.get("lc") is not None:
        bits.append(f"КЛ{imp['lc']}.")
    if imp.get("military"):
        bits.append("Военный.")
    return " ".join(bits)


def availability_line(imp):
    """Доступность отдельной строкой — как на листе Ментора."""
    surgery = imp.get("surgery") or {}
    if not surgery.get("level"):
        return "Доступность: операции не существует." if imp.get("no_surgery") else ""
    count = surgery.get("count") or 1
    label = SURGERY_RU.get(surgery["level"], surgery["level"])
    line = f"Доступность: {label} операция"
    if count > 1:
        line += f" ×{count}"
    if imp.get("install"):
        line += f", счёт клиники {money(imp['install'])}"
    if imp.get("cost_total"):
        line += f", итого {money(imp['cost_total'])}"
    return line + "."


def implant_categories(imp):
    """Категории — то, чем фильтруют библиотеку в панели Ментора."""
    cats = ["Хром 3.0", imp.get("category", ""), PARTS.get(imp.get("part"), "")]
    if imp.get("homebrew"):
        cats.append("Хоумрул")
    if imp.get("military"):
        cats.append("Военный")
    if imp.get("needs_review"):
        cats.append("Требует проверки")
    return [c for c in cats if c]


def implant_description(imp):
    """Описание: авторская проза, потом сырые статы, потом рукопашка."""
    chunks = []
    if imp.get("desc_ru"):
        chunks.append(imp["desc_ru"].strip())
    if imp.get("stats_raw"):
        chunks.append(imp["stats_raw"].strip())

    melee = imp.get("melee")
    if melee:
        line = []
        if melee.get("damage_type"):
            line.append(f"тип урона {melee['damage_type']}")
        if melee.get("reach"):
            line.append(f"досягаемость {melee['reach']}")
        if melee.get("skill"):
            line.append(f"навык: {melee['skill']}")
        if melee.get("parry"):
            line.append(f"парирование: {melee['parry']}")
        if line:
            chunks.append("Ближний бой — " + ", ".join(line) + ".")
        if melee.get("note"):
            chunks.append(melee["note"].strip())

    if imp.get("requires"):
        chunks.append("Требует: " + ", ".join(imp["requires"]) + ".")
    if imp.get("needs_review") and imp.get("review_reason"):
        chunks.append("[проверить] " + str(imp["review_reason"]).strip())

    return "\n\n".join(c for c in chunks if c)


def per_level_cost(trait, entry):
    """Цена за уровень. У части черт она зависит от варианта (одна рука / обе)."""
    per = trait.get("per_level")
    if isinstance(per, dict):
        return per.get(entry.get("variant")) or next(iter(per.values()))
    return per


def render_modifier_dict(m):
    """Наш модификатор, которому в палитре Ментора пары не нашлось."""
    # Решение 0058, сверено с живым листом gmentor.ru: Ментор пишет
    # version="1" и ОБЯЗАТЕЛЬНЫЙ enabled. Без enabled="yes" модификатор
    # лежит выключенным и в цену не идёт — наши проценты просто не считались.
    out = ['\t\t<modifier version="1" enabled="yes">']
    out.append(f"\t\t\t<name>{esc(m.get('name') or '?')}</name>")
    russian = m.get("ru") or []
    if russian:
        out.append(f"\t\t\t<name-loc>{esc(russian[0])}</name-loc>")
    # Решение 0059, справка/gmentor/00-format.md: тип цены — АТРИБУТ тега
    # <cost>, а не отдельный тег <cost_type>. В эталоне 467 процентных,
    # 66 очковых и 3 множителя, и все записаны так.
    out.append(f'\t\t\t<cost type="percentage">{m.get("percent", 0)}</cost>')
    out.append("\t\t\t<affects>total</affects>")
    reference = ref(m.get("source"))
    if reference:
        out.append(f"\t\t\t<reference>{reference}</reference>")
    out.append("\t\t</modifier>")
    return out


def trait_type(trait, points):
    """Служебный тип черты. Эталон: Physical, Exotic / Physical / Mental.

    Импланты почти все физические и экзотические — так помечены 61 черта
    из 146 в общинной библиотеке. Ментальные узнаём по книжной странице:
    в Basic Set умственные преимущества идут своим блоком.
    """
    explicit = trait.get("gmentor_type")
    if explicit:
        return explicit
    return "Mental" if trait.get("mental") else "Physical, Exotic"


def trait_category(trait, points):
    """Advantage / Disadvantage / Perk — служебная категория Ментора."""
    if trait.get("perk") or (trait.get("flat") == 1 and not trait.get("per_level")):
        return "Perk"
    base = trait.get("flat")
    if base is None:
        base = trait.get("per_level")
    # per_level бывает СЛОВАРЁМ: у Arm ST цена зависит от числа рук
    # (3 за одну, 5 за обе, 8 за три). Тогда знак берём по любому варианту —
    # они всегда одного знака.
    if isinstance(base, dict):
        base = next(iter(base.values()), None)
    if (isinstance(base, (int, float)) and base < 0) or        (isinstance(points, (int, float)) and points < 0):
        return "Disadvantage"
    return "Advantage"


# Черта -> характеристика листа, которую она двигает. Решение 0059.
# Без этого блока Ментор показывает строку с ценой, но Движение и Силу
# не меняет: черта висит украшением.
TAB = chr(9)   # табуляция отступа, как во всех файлах Ментора

# Палитры модификаторов, вынутые из общинной библиотеки Ментора
# (скрипты/derive_gmentor_palettes.py). Решение 0062.
# Два источника, и порядок между ними важен. Палитра Ментора идёт первой:
# она уже с русскими подписями и сверена общиной. Книжная (решение 0063)
# добирает черты, которых у книжных 69 имплантов нет вовсе — ударники,
# Глушение, Дополнительные руки, Воздействие.
PALETTES = {}
for _name in ("gmentor_palettes_book.yaml", "gmentor_palettes.yaml"):
    _f = ROOT / "данные" / _name
    if _f.exists():
        PALETTES.update((yaml.safe_load(_f.read_text(encoding="utf-8"))
                         or {}).get("palettes") or {})


def _en(text):
    """Английская часть подписи: «Прочная кожа (Tough Skin)» -> «tough skin».

    Ментор подписывает модификаторы по-русски со скобкой, мы — по-книжному
    английским. Сводим к общему знаменателю, чтобы узнать один и тот же
    модификатор в двух записях.
    """
    m = re.search(r"\(([^)]*[A-Za-z][^)]*)\)", text or "")
    core = m.group(1) if m else (text or "")
    return re.sub(r"[^a-z ]", " ", core.lower()).strip()


def render_palette_modifier(item, enabled):
    """Модификатор из палитры Ментора — как он там и записан."""
    out = [TAB * 2 + '<modifier version="1" enabled="%s">' % ("yes" if enabled else "no")]
    out.append(TAB * 3 + f"<name>{esc(item.get('name', ''))}</name>")
    if item.get("notes"):
        out.append(TAB * 3 + f"<notes>{esc(item['notes'])}</notes>")
    out.append(TAB * 3 + f"<cost type=\"{item.get('cost_type', 'percentage')}\">"
                          f"{item.get('cost', 0)}</cost>")
    out.append(TAB * 3 + f"<affects>{esc(item.get('affects', 'total'))}</affects>")
    if item.get("levels"):
        out.append(TAB * 3 + f"<levels>{esc(str(item['levels']))}</levels>")
    if item.get("reference"):
        out.append(TAB * 3 + f"<reference>{esc(item['reference'])}</reference>")
    out.append(TAB * 2 + "</modifier>")
    return out


def render_modifiers(entry, trait):
    """Все модификаторы черты: палитра книги плюс наши сверх неё.

    Решение 0062. Раньше мы клали только применённые — считалось верно,
    но переключить в интерфейсе было нечего, и рядом с эталоном запись
    выглядела обрезанной. Теперь кладём весь книжный набор выключенным,
    а применённые в нём включаем.

    Наш модификатор, которому в палитре пары нет (локации Partial,
    Смягчение, Временные недостатки), дописывается следом включённым —
    иначе он бы просто пропал.
    """
    palette = PALETTES.get(trait.get("name")) or []
    used = [MODIFIERS.get(mid) or {} for mid in (entry.get("mods") or [])]

    enabled_idx, extra = set(), []
    for m in used:
        ours, pct = _en(m.get("name")), m.get("percent")
        found = None
        for i, item in enumerate(palette):
            if i in enabled_idx or item.get("cost_type") != "percentage":
                continue
            if item.get("cost") != pct:
                continue
            theirs = _en(item.get("name"))
            if theirs and ours and (theirs == ours or ours in theirs or theirs in ours):
                found = i
                break
        if found is None:
            extra.append(m)
        else:
            enabled_idx.add(found)

    out = []
    for i, item in enumerate(palette):
        out += render_palette_modifier(item, i in enabled_idx)
    for m in extra:
        out += render_modifier_dict(m)
    return out

ATTR_OF = {
    "st": "st", "dx": "dx", "iq": "iq", "ht": "ht", "hp": "hp",
    "basic_move": "move", "basic_speed": "speed",
}

# Модификатор охвата -> локация брони словарём Ментора (справка/gmentor).
DR_LOCATION = {
    "dr_arms": "arms", "dr_legs": "legs", "dr_partial_skull": "skull",
    "dr_partial_torso": "torso", "dr_partial_limbs": "arms",
    "dr_one_arm": "arm @Какая рука?@", "dr_one_hand": "hand @Какая рука?@",
    "dr_one_leg": "leg @Какая нога?@",
}


def render_bonus(entry, trait_id, levels, points):
    """Действующий бонус черты: то, что Ментор реально применит к листу."""
    out = []
    attr = ATTR_OF.get(trait_id)
    if attr:
        out.append(TAB * 2 + "<attribute_bonus>")
        out.append(TAB * 3 + f"<attribute>{attr}</attribute>")
        out.append(TAB * 3 + '<amount per_level="yes">1</amount>')
        out.append(TAB * 2 + "</attribute_bonus>")
        return out

    if trait_id != "dr" or not levels:
        return out

    mods = entry.get("mods") or []
    limited = [m for m in mods if m.startswith("dr_limited")]

    # Решение 0060. Ограниченная по типу урона броня выгружается вместе
    # с <damage-type> — так это сделано в общинной библиотеке Ментора,
    # где подкожная броня стоит двумя ячейками: одна против cut и pi,
    # вторая против остального.
    #
    # Типы НЕ угадываются рендером: они прочитаны из авторской прозы
    # глазами и записаны в данные полем dr_types. Один и тот же
    # модификатор в каталоге означает то «колющий и режущий», то
    # «горящий и колющий» — вывести их из ключа нельзя.
    types = entry.get("dr_types") or []
    if limited and not types:
        # Ограничение есть, а тип не назван — молчим. Броня против всего
        # была бы подарком игроку, а угаданный тип — выдумкой.
        return out

    location = "full body except eyes"
    for m in mods:
        if m in DR_LOCATION:
            location = DR_LOCATION[m]
            break
    out.append(TAB * 2 + "<dr_bonus>")
    out.append(TAB * 3 + f"<location>{esc(location)}</location>")
    out.append(TAB * 3 + '<amount level_mod="yes">1</amount>')
    for t in types:
        out.append(TAB * 3 + f"<damage-type>{esc(t)}</damage-type>")
    out.append(TAB * 2 + "</dr_bonus>")
    return out


# Черты, которые САМИ являются оружием: на них вешается <melee_weapon>.
# Порядок важен — берём первую совпавшую, чтобы блок не задвоился.
VARIANT_RU = {"one_arm": "одна рука", "both_arms": "обе руки",
              "three_arms": "три руки", "one_leg": "одна нога",
              "both_legs": "обе ноги"}

WEAPON_TRAITS = ("striker_", "claws_", "impaling_striker", "innate_")


def weapon_trait_id(imp):
    """Какая из черт импланта несёт оружейный блок. Нет такой — None."""
    for entry in (imp.get("traits") or []):
        tid = entry.get("trait") or ""
        if tid.startswith(WEAPON_TRAITS):
            return tid
    return None


def render_trait(entry, load, imp=None):
    """Одна черта импланта -> настоящий <advantage> с ценой и модификаторами."""
    trait_id = entry.get("trait")
    trait = TRAITS.get(trait_id) or {}
    name = trait.get("name") or trait_id
    points = trait_points(entry)

    out = ['\t<advantage version="2">']
    out.append(f"\t\t<name>{esc(name)}</name>")

    per = per_level_cost(trait, entry)
    levels = entry.get("levels")

    # Решение 0057: уровень пишем в подпись ВСЕГДА. В режиме Нагрузки
    # очки на лист не идут, и вместе с ними терялся <levels> — строка
    # читалась как «Damage Resistance · Нагрузка 32», хотя это DR 16.
    # За столом DR боевое число, его надо видеть на строке, а не
    # выкапывать из описания.
    russian = trait.get("ru") or []
    label = russian[0] if russian else None
    if levels and levels != 1:
        label = f"{label or name} {levels}"
    if label:
        out.append(f"\t\t<name-loc>{esc(label)}</name-loc>")
    # Решение 0059. Очки пишем НАСТОЯЩИЕ в обоих режимах. Раньше в режиме
    # Нагрузки везде стоял ноль — Ментор считал каждый имплант в 0 очков,
    # и это ломало сам смысл мета-черты. Обнуление под Хром 2.0
    # (решение 0001) делается не враньём в библиотеке, а тем, что импланты
    # лежат отдельным разделом, который на листе зануляют целиком.
    if per is not None and levels:
        out.append(f"\t\t<points_per_level>{per}</points_per_level>")
        out.append(f"\t\t<levels>{levels}</levels>")
    else:
        out.append(f"\t\t<base_points>{trait.get('flat', points or 0)}</base_points>")

    reference = ref(trait.get("source"))
    if reference:
        out.append(f"\t\t<reference>{reference}</reference>")

    # Служебные тип и категория — тем же словарём, что у эталона.
    # Это НЕ наши категории кампании: те висят на самом импланте.
    out.append(f"\t\t<type>{esc(trait_type(trait, points))}</type>")
    out.append("\t\t<categories>")
    out.append(f"\t\t\t<category>{trait_category(trait, points)}</category>")
    out.append("\t\t</categories>")

    out += render_bonus(entry, trait_id, levels, points)

    # Решение 0061. Оружейный блок лежит ВНУТРИ черты, которая и есть
    # оружие, — так у эталона: <melee_weapon> стоит внутри <advantage>
    # «Claws, Long Talons». Мы клали его прямо в контейнер импланта,
    # и лист печатал его отдельной строкой посреди категорий:
    # «Категории … thr:+1 cut(10) C,1,2 0 No», а навыки — столбиком.
    if imp is not None and trait_id == weapon_trait_id(imp):
        out += render_melee_weapon(imp)

    notes = []
    if levels and levels != 1:
        notes.append(f"уровней {levels}")
    if entry.get("variant"):
        notes.append("вариант: " + VARIANT_RU.get(entry["variant"], entry["variant"]))
    if load and points is not None:
        notes.append(f"Нагрузка {points}")
    if notes:
        out.append(f"\t\t<notes>{esc(' · '.join(notes))}</notes>")

    # Модификаторы: книжная палитра плюс наши сверх неё (решение 0062).
    out += render_modifiers(entry, trait)

    out.append("\t</advantage>")
    return "\n".join(out)


# Русские названия навыков -> английские, которыми Ментор ищет умение
# на листе. Сверено с живым листом: там <default><name>Brawling</name>.
SKILL_EN = {
    "драка": "Brawling", "бокс": "Boxing", "карате": "Karate",
    "нож": "Knife", "короткий меч": "Shortsword", "меч": "Broadsword",
    "кистень": "Flail", "топор/булава": "Axe/Mace", "хлыст": "Whip",
    "монострунный хлыст": "Monowire Whip", "кусари": "Kusari",
    "силовой меч": "Force Sword", "рукопашный бой": "Judo",
}
USAGE_RU = {"cut": "Рубящий", "imp": "Колющий", "cr": "Дробящий",
            "pi": "Пронзающий", "pi+": "Пронзающий", "pi-": "Пронзающий"}


def _skill_default(text):
    """«Драка −2» -> (Brawling, -2). Неизвестный навык -> (None, 0)."""
    if not text or text == "—":
        return None, 0
    raw = str(text).replace(chr(8722), "-").strip()
    mod = 0
    for i, ch in enumerate(raw):
        if ch in "+-" and i > 0:
            try:
                mod = int(raw[i:].split()[0].split(",")[0])
                raw = raw[:i].strip()
            except ValueError:
                pass
            break
    return SKILL_EN.get(raw.lower().strip(" ,.")), mod


def _gcs_damage(mode):
    """Режим урона -> строка GCS: «thr:+1 cut», «thr-1 cut(2)».

    Формат подсмотрен на живом листе: <damage>thr-1:+1 cut</damage>.
    До решения 0058 мы клали сюда русскую фразу в обёртке <v>, которую
    Ментор прочитать не мог — атака на листе не появлялась вовсе.
    """
    base = mode.get("base") or "thr"
    out = base
    per = mode.get("per_die")
    if per:
        out += f":{per:+d}"
    dtype = mode.get("dtype") or "cr"
    out += f" {dtype}"
    div = mode.get("divisor")
    if div:
        out += f"({div})"
    return out


def render_melee_weapon(imp):
    """Рукопашный имплант -> <melee_weapon> покроем Ментора.

    Решение 0058. Урон идёт ФОРМУЛОЙ («thr:+1 cut»), а не кубиками: он
    считается от силы носителя, а библиотека носителя не знает. Ментор
    такую запись понимает — ровно так у него написан ARMAHAM WINDOWMAKER
    на живом листе ГМ.

    Шасси «contact» пропускается: по правила/06-rukopashnyy-hrom.md оно
    своего броска не имеет и урона не наносит — идёт вместе с касанием.
    Строка оружия для него была бы враньём.
    """
    profile = MELEE.profile(imp)
    if not profile or profile.get("chassis") == "contact":
        return []
    modes = profile.get("modes") or []
    if not modes:
        return []

    # Парирование в данных — фраза («да, +1 от массы», «нет — ногой
    # не парируют»). Ментор ждёт число или No; фраза целиком остаётся
    # в описании импланта, тут только годное к разбору.
    parry_raw = str(profile.get("parry") or "").lower()
    parry = "No" if parry_raw.startswith("нет") or not parry_raw else "0"

    skill, skill_mod = _skill_default(profile.get("skill"))
    alt, alt_mod = _skill_default(profile.get("skill_alt"))

    out = []
    for mode in modes:
        out.append(TAB * 2 + "<melee_weapon>")
        out.append(TAB * 3 + f"<damage>{esc(_gcs_damage(mode))}</damage>")
        if profile.get("reach"):
            out.append(TAB * 3 + f"<reach>{esc(profile['reach'])}</reach>")
        out.append(TAB * 3 + f"<parry>{parry}</parry>")
        out.append(TAB * 3 + "<block>No</block>")
        for nm, md in ((skill, skill_mod), (alt, alt_mod)):
            if not nm:
                continue
            out.append(TAB * 3 + "<default>")
            out.append(TAB * 4 + "<type>Skill</type>")
            out.append(TAB * 4 + f"<name>{esc(nm)}</name>")
            out.append(TAB * 4 + f"<modifier>{md}</modifier>")
            out.append(TAB * 3 + "</default>")
        out.append(TAB * 3 + f"<usage>{esc(USAGE_RU.get(mode.get('dtype'), 'Удар'))}</usage>")
        out.append(TAB * 2 + "</melee_weapon>")
    return out


def render_implant(imp, load):
    """Имплант -> <advantage_container type="meta trait">."""
    name = imp.get("name_ru") or imp.get("name") or imp["id"]

    # color="13" — тот же, которым помечены импланты на живом листе ГМ.
    out = ['<advantage_container open="yes" color="13" type="meta trait">']
    out.append(f"\t<name>{esc(name)}</name>")

    # Решение 0061. У мета-черты эталона <name-loc> НЕТ вовсе, и не зря:
    # лист печатает её огромной подписью справа, где она налезает на имя
    # и переносится. Английское имя не теряем — оно уходит первой строкой
    # описания, по нему по-прежнему ищут в книгах.

    out.append(f"\t<notes>{esc(implant_notes_mentor(imp, load))}</notes>")

    reference = ref(imp.get("source"))
    if reference:
        out.append(f"\t<reference>{reference}</reference>")

    cats = implant_categories(imp)
    if cats:
        out.append("\t<categories>")
        for c in cats:
            out.append(f"\t\t<category>{esc(c)}</category>")
        out.append("\t</categories>")

    description = implant_description(imp)
    if imp.get("name_ru") and imp.get("name"):
        description = f"{imp['name']}\n\n{description}" if description else imp["name"]
    avail = availability_line(imp)
    if avail:
        description = (description + "\n\n" + avail) if description else avail
    if description:
        out.append(f"\t<description-loc>{esc(description)}</description-loc>")

    entries = imp.get("traits") or []
    if entries:
        for entry in entries:
            out.append(render_trait(entry, load, imp))
    else:
        # Разбора на черты у записи ещё нет — см. аудит/otchet-biblioteka-gmentor.md.
        # Кладём одну черту-заглушку, чтобы имплант можно было перетащить на лист,
        # и честно называем её заглушкой: иначе её примут за разбор.
        points = imp.get("points")
        out.append('\t<advantage version="2">')
        out.append(f"\t\t<name>{esc(name)}</name>")
        out.append(f"\t\t<base_points>{0 if load else (points or 0)}</base_points>")
        stub = "[нет разбора на черты — состав в описании]"
        out.append(f"\t\t<notes>{esc(stub + (f' · Нагрузка {points}' if load and points is not None else ''))}</notes>")
        if reference:
            out.append(f"\t\t<reference>{reference}</reference>")
        out.append("\t</advantage>")

    out.append("</advantage_container>")
    return "\n".join(out)


def build(load):
    mode = "Нагрузка вместо очков" if load else "очки GURPS"
    out = ['<!--?xml version="1.0" encoding="UTF-8" ?-->']
    out.append("<name>Час до Полуночи: Хром 3.0</name>")
    out.append(f"<notes>Импланты кампании. Сгенерировано из данные/implants.yaml. Режим: {mode}.</notes>")
    out.append("<advantage_list>")

    # Решение 0057: рубрики в библиотеку не идут. «Ears», «Cyberhair»,
    # «Braintap» — это вводные абзацы семейства (решение 0047), у них нет
    # ни очков, ни цены, и покупать там нечего. В таблице цен их убрали
    # сразу, а в библиотеке они до сих пор стояли покупаемыми мета-чертами
    # с заметкой из одного «ТУ9»: игрок ткнёт в заголовок раздела и «купит»
    # его. Их проза живёт в каталоге, а не на листе.
    shown = [i for i in IMPLANTS
             if (not a.part or i.get("part") == a.part)
             and i.get("kind") != "rubric"]

    # По частям тела — тем же порядком, что в meta.parts, чтобы библиотека
    # совпадала с оглавлением каталога.
    order = [p for p in PARTS if any(i.get("part") == p for i in shown)]
    order += sorted({i.get("part") for i in shown if i.get("part") not in PARTS})

    for part in order:
        group = [i for i in shown if i.get("part") == part]
        if not group:
            continue
        out.append('<advantage_container open="no">')
        out.append(f"\t<name>{esc(PARTS.get(part, part))}</name>")
        out.append(f"\t<notes>{len(group)} шт.</notes>")
        for imp in sorted(group, key=lambda i: (i.get("name_ru") or i.get("name") or "")):
            out.append(render_implant(imp, load))
        out.append("</advantage_container>")

    out.append("</advantage_list>")
    return "\n".join(out) + "\n"


text = build(a.points == "load")

if a.stdout:
    sys.stdout.write(text)
else:
    target = Path(a.out) if a.out else ROOT / "каталог" / "gmentor" / "hrom-2.0.adq"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    count = len([i for i in IMPLANTS
                 if (not a.part or i.get("part") == a.part)
                 and i.get("kind") != "rubric"])
    try:
        shown = target.relative_to(ROOT)
    except ValueError:
        shown = target  # --out мог увести файл за пределы проекта
    print(f"{shown}: {count} имплантов, режим {a.points}")
