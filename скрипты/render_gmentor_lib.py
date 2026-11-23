#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает библиотеку имплантов для GMentor (gmentor.ru) из данные/implants.yaml.

    python скрипты/render_gmentor_lib.py                  # каталог/gmentor/hrom-2.0.adq
    python скрипты/render_gmentor_lib.py --no-art         # без картинок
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

## Очки — книжные очки GURPS, и только они (решение 0079)

Библиотека имплантов — обычная библиотека GURPS. В ней нет ни Нагрузки,
ни метки «Хром 2.0», ни категорий распада: очковая стоимость записана
так, как её печатает книга, а Хром 2.0 считает по этим очкам отдельно —
`каталог/gmentor/hrom-2.0.js` на листе персонажа.

Прежде здесь жил ключ `--points load|real`, и в режиме по умолчанию
заметка писала «Нагрузка 20.» вместо «20 очк.». Ключа больше нет:
двух правд об одном числе не бывает, а лишний режим означал две сборки
одного и того же файла.

Импланты по-прежнему не тратят очки персонажа (решение 0001) — но делает
это не библиотека, а лист: контейнер «Импланты» несёт модификатор −100 %,
и Ментор обнуляет всё, что внутри.

## Формат черт: как в «Народный перевод / Ultra-Tech / Cybernetics»

Внутрь мета-черты кладутся настоящие черты: `points_per_level` + `levels`
у уровневых, `base_points` у плоских, и активные `<modifier>` с процентами.
Ментор считает сам — ровно как в его собственной библиотеке кибернетики,
где `Cannot Speak` записан `<base_points>-15</base_points>` плюс включённое
Смягчение −75 %.

Заглушки «[нет разбора на черты]» больше нет. Запись, у которой книга сама
пишет статистику словами («Statistics: Variable»), не получает ни одной
черты вовсе, а условие выбора уходит в описание строкой «Очки: переменные».
Пустая черта с нулём выглядела как поломка библиотеки, а не как честное
«книга здесь числа не даёт» (решение 0079).

## Потолок ограничений −80 % (B101)

Basic Set стр. 101: сумма ограничений на черте не может быть меньше −80 %.
Книга применяет потолок молча — у Роллеров ограничения написаны на −95 %,
а скобка посчитана по −80 %. Ментор потолка не знает и посчитал бы −95 %,
поэтому в выгрузку идёт отдельная включённая строка «Потолок ограничений
(B101)» с недостающими процентами. Это не наша выдумка, а книжное правило,
названное по имени и со страницей.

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

## Единая структура карточки (решение 0079)

Порядок в описании один и тот же у всех 142 записей, пустые куски
выпадают, а не печатаются прочерком:

    <img>                      картинка импланта, если она привязана
    Spider Eyes                английское имя
    авторская проза
    Состав: …                  только там, где разбора на черты нет
    Очки: переменные — …       только у записей с variable
    Цена: …                    только там, где цена формулой
    Ближний бой: …
    Требует: …
    Доступность: серьёзная операция ×2, счёт клиники $20 000, итого $32 000.
    [проверить] …              служебная пометка, всегда последней

Счёт клиники и итог считаются по книжной таблице операций (Ultra-Tech
стр. 207, `meta.surgery_fees`), если в данных их не проставили руками:
строка доступности должна выглядеть одинаково у всех.

## Чего этот скрипт не делает

Не пересчитывает очки. Цифры берутся из implants.yaml как есть — он
единственный источник истины; скрипт только раскладывает их по тегам.
"""
import sys, argparse, html, yaml, re, collections
from copy import deepcopy
from lxml import etree, html as mentor_html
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
import gmentor_art as ART
DATA = yaml.safe_load((ROOT / "данные" / "implants.yaml").read_text(encoding="utf-8"))
TRAITS_DATA = yaml.safe_load((ROOT / "данные" / "traits.yaml").read_text(encoding="utf-8"))

IMPLANTS = DATA.get("implants") or []

# Цветные метки: данные/gmentor_cveta.yaml, решение 0073. Палитра снята
# с боевого CSS Ментора, поэтому здесь только раскладка «что каким».
# Файла нет — красить нечем, но собраться библиотека обязана.
_CVETA_FILE = ROOT / "данные" / "gmentor_cveta.yaml"
_CVETA = (yaml.safe_load(_CVETA_FILE.read_text(encoding="utf-8"))
          if _CVETA_FILE.exists() else {}) or {}
CVET_CHASTI = (_CVETA.get("implanty") or {}).get("chasti_tela") or {}
# Раздел `kategorii` больше не читается: категория распада — механизм
# Хрома 2.0, и с решения 0079 её в библиотеке нет вовсе. Имплант красится
# цветом своей части тела, тем же, что и группа, в которой он лежит.


def color_attr(value):
    """Атрибут color="N" или пустая строка, если цвета нет."""
    return f' color="{value}"' if value is not None else ""


# Привязка «имплант -> картинка». Один арт — один имплант, догадки
# в карту не кладутся: комментарий в самом файле объясняет, почему
# привязано осознанно мало.
_ART_FILE = ROOT / "данные" / "art_map.yaml"
ART_MAP = ((yaml.safe_load(_ART_FILE.read_text(encoding="utf-8")) or {}).get("implants")
           if _ART_FILE.exists() else {}) or {}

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
ap.add_argument("--no-art", action="store_true", help="не вкладывать картинки")
ap.add_argument("--art-width", type=int, default=ART.WIDTH, help="ширина картинки, px")
ap.add_argument("--art-quality", type=int, default=ART.QUALITY, help="качество JPEG")
ap.add_argument("--part", default="", help="только одна часть тела")
ap.add_argument("--out", default="", help="куда писать")
ap.add_argument("--stdout", action="store_true", help="напечатать, не записывая")
a = ap.parse_args() if __name__ == "__main__" else ap.parse_args([])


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


def implant_notes(imp):
    """Строка под названием импланта: ТУ, деньги, КЛ, операция, очки."""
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

    install = install_fee(imp)
    if install:
        bits.append(f"установка {money(install)}")
    total = cost_total(imp)
    if total:
        bits.append(f"итого {money(total)}")
    if imp.get("lc") is not None:
        bits.append(f"КЛ{imp['lc']}")

    if imp.get("points") is not None:
        bits.append(f"{imp['points']} очк.")
    if imp.get("homebrew"):
        bits.append("хоумрул")
    if imp.get("military"):
        bits.append("военный")

    return " · ".join(bits)


def implant_notes_mentor(imp):
    """Заметка покроем Ментора: «ТУ10. 18 очк. $12 000. КЛ4.»

    Решение 0058: на живом листе заметка короткая и точками —
    «TL10. 34 points. $42,000. LC4.» Доступность там не в заметке,
    а последней строкой описания.

    Решение 0079: очки книжные и подписаны «очк.». Слова «Нагрузка»
    в библиотеке больше нет — Хром 2.0 считает по этим же очкам,
    но на листе, а не здесь.

    Цена формулой («$5 000 за очко») в заметку не идёт: она длиннее
    самой заметки и разваливает единый покрой. Её место — строка
    «Цена:» в описании.
    """
    bits = []
    if imp.get("tl") is not None:
        bits.append(f"ТУ{imp['tl']}.")
    if imp.get("points") is not None:
        bits.append(f"{imp['points']} очк.")
    elif imp.get("variable"):
        bits.append("Очки переменные.")
    if imp.get("cost") is not None:
        bits.append(money(imp["cost"]) + ".")
    if imp.get("lc") is not None:
        bits.append(f"КЛ{imp['lc']}.")
    if imp.get("military"):
        bits.append("Военный.")
    return " ".join(bits)


def install_fee(imp):
    """Счёт клиники. Проставлен в данных — берём его; нет — считаем по книге.

    Ultra-Tech стр. 207 даёт цену за операцию по её тяжести
    (`meta.surgery_fees`), и умножается она на число операций. Считать
    это здесь — не выдумка, а та же таблица, по которой сверяет
    `validate_implants.py`. Без неё строка доступности у половины
    записей обрывалась на «серьёзная операция.», а у половины
    договаривала до «итого $32 000» — единого покроя не выходило.
    """
    if imp.get("install") is not None:
        return imp["install"]
    surgery = imp.get("surgery") or {}
    fee = FEES.get(surgery.get("level"))
    if not fee:
        return None
    return fee * (surgery.get("count") or 1)


def cost_total(imp):
    """Сколько платит персонаж: цена изделия плюс счёт клиники."""
    if imp.get("cost_total") is not None:
        return imp["cost_total"]
    if imp.get("cost") is None:
        return None
    install = install_fee(imp)
    return imp["cost"] + install if install else None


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
    install = install_fee(imp)
    if install:
        line += f", счёт клиники {money(install)}"
    total = cost_total(imp)
    if total:
        line += f", итого {money(total)}"
    return line + "."


def implant_categories(imp):
    """Категории — то, чем фильтруют библиотеку в панели Ментора.

    Решение 0079: остались только те, что описывают сам имплант.
    Метка «Хром 2.0» и категория распада («боевой», «нейро») ушли —
    это механизм авторской подсистемы, а не свойство железа, и в
    библиотеке GURPS им делать нечего.
    """
    cats = [PARTS.get(imp.get("part"), "")]
    if imp.get("homebrew"):
        cats.append("Хоумрул")
    if imp.get("military"):
        cats.append("Военный")
    if imp.get("needs_review"):
        cats.append("Требует проверки")
    return [c for c in cats if c]


def art_tag(imp):
    """<img> импланта. Пустая строка — арт не привязан или Pillow нет."""
    if a.no_art:
        return ""
    return ART.img_tag(ART_MAP.get(imp.get("id")), a.art_width, a.art_quality)


# Слова, по которым видно, что фраза адресована НАМ, а не игроку:
# Хром 2.0 (в библиотеке его нет с решения 0079), ссылка на наш журнал
# решений, имя поля в YAML, разбор того, что стояло в записи раньше.
_SLUZHEBNOE = ("нагрузк", "решени", "points:", "прежде", "прежнее",
               "артефакт", "перенос прочитал")


def player_rule(text):
    """Правило выбора очков — то из него, что нужно за столом.

    Поле `variable_rule` в данных пишется на два адресата разом: сначала
    книжное правило, потом объяснение, что за число стояло в записи
    прежде и каким решением его убрали. Второе — археология самой записи,
    и на карточке импланта ей не место: игрок читал «имплант красоты
    уменьшал Нагрузку на 16 очков. Решение 0047» вместо правила покупки.

    Режем по предложениям и по явным словам-меткам, а не «по смыслу»:
    правило должно быть предсказуемым, иначе однажды оно съест книжную
    фразу и никто не заметит.
    """
    if not text:
        return ""
    kept = []
    for sentence in re.split(r"(?<=[.!?])\s+", " ".join(str(text).split())):
        low = sentence.lower()
        if any(mark in low for mark in _SLUZHEBNOE):
            continue
        kept.append(sentence)
    return " ".join(kept).strip()


def implant_description(imp):
    """Описание единого покроя. Порядок кусков один и тот же у всех записей.

    Сырую строку статистики (`stats_raw`) карточка НЕ показывает, если
    у импланта разобран состав. Эталон Ментора её и не показывает:
    у контейнера там описание, пустая строка и `Availability`, и всё —
    арифметика живёт ниже, во вложенных чертах, где у каждой свои
    модификаторы и своя скобка. Решение 0071.

    Где состава нет — переменная статистика, обрывки авторского
    переноса, — `stats_raw` остаётся единственным содержимым карточки
    и печатается под подписью «Состав»: без подписи он читался как
    продолжение авторской прозы, хотя это сырой перенос из книги.
    """
    chunks = []
    if imp.get("desc_ru"):
        chunks.append(imp["desc_ru"].strip())
    # Сырой перенос показываем только там, где сказать больше нечем.
    # У записи с `variable_rule` он дублирует правило выбора слово в слово,
    # только по-английски и с опечатками автора — карточка выходила
    # с двумя описаниями одного и того же.
    if (imp.get("stats_raw") and not (imp.get("traits") or [])
            and not (imp.get("variable") and imp.get("variable_rule"))):
        chunks.append("Состав: " + imp["stats_raw"].strip())

    # Решение 0079. Заглушка «[нет разбора на черты]» убрана, и вместо
    # неё запись честно говорит, ПОЧЕМУ числа нет: книга пишет статистику
    # словами, а не скобкой. Правило выбора идёт следом, чтобы игрок
    # собрал состав сам.
    if imp.get("variable"):
        rule = player_rule(imp.get("variable_rule"))
        chunks.append("Очки: переменные — состав выбирается при покупке."
                      + (" " + rule if rule else ""))
    if imp.get("cost_formula"):
        chunks.append("Цена: " + str(imp["cost_formula"]).strip() + ".")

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

    avail = availability_line(imp)
    if avail:
        chunks.append(avail)

    # Служебная пометка идёт последней: она про запись, а не про имплант,
    # и в середине описания рвала чтение.
    if imp.get("needs_review") and imp.get("review_reason"):
        chunks.append("[проверить] " + str(imp["review_reason"]).strip())

    return "\n\n".join(c for c in chunks if c)



def per_level_cost(trait, entry):
    """Цена за уровень. У части черт она зависит от варианта (одна рука / обе)."""
    per = trait.get("per_level")
    if isinstance(per, dict):
        return per.get(entry.get("variant")) or next(iter(per.values()))
    return per


def modifier_label(m):
    """Подпись модификатора: русская, если она есть.

    Решение 0069. У модификатора в Менторе ОДНО имя: ни в штатной
    библиотеке (1675 модификаторов), ни в общинной (542) нет ни одного
    `<name-loc>`. Мы клали два тега, и лист печатал их подряд одной
    строкой: «Limited Use, 3-4 раза в день Ограниченное использование,
    3-4 раза в день».

    Остаётся русское — так подписаны все строки эталона: «Смягчение»,
    «Временный недостаток (Электрический)», «Требует обслуживания,
    1 чел, еженедельно». Английское имя никуда не девается: оно лежит
    в `данные/traits.yaml`, а страницу книги несёт `<reference>`.
    """
    russian = (m.get("ru") or [None])[0]
    return russian or m.get("name") or "?"


def render_modifier_dict(m, group=""):
    """Наш модификатор, которому в палитре Ментора пары не нашлось."""
    # Решение 0058, сверено с живым листом gmentor.ru: Ментор пишет
    # version="1" и ОБЯЗАТЕЛЬНЫЙ enabled. Без enabled="yes" модификатор
    # лежит выключенным и в цену не идёт — наши проценты просто не считались.
    out = ['		<modifier version="1" enabled="yes"%s>' % group]
    out.append(f"			<name>{esc(modifier_label(m))}</name>")
    # Решение 0059, справка/gmentor/00-format.md: тип цены — АТРИБУТ тега
    # <cost>, а не отдельный тег <cost_type>. В эталоне 467 процентных,
    # 66 очковых и 3 множителя, и все записаны так.
    out.append(f'			<cost type="percentage">{m.get("percent", 0)}</cost>')
    out.append("			<affects>total</affects>")
    reference = ref(m.get("source"))
    if reference:
        out.append(f"			<reference>{reference}</reference>")
    out.append("		</modifier>")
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

# Палитры модификаторов, слитые из трёх источников скриптом
# скрипты/derive_gmentor_palettes.py: штатная библиотека Ментора,
# общинная библиотека кибернетики и наша выемка из книги. Решение 0067.
# Раньше файлов было два и рендер выбирал между ними сам; теперь
# слияние сделано на сборке, и читать надо один.
_PAL_FILE = ROOT / "данные" / "gmentor_palettes.yaml"
PALETTES, COMMON = {}, {}
if _PAL_FILE.exists():
    _pal_doc = yaml.safe_load(_PAL_FILE.read_text(encoding="utf-8")) or {}
    PALETTES = _pal_doc.get("palettes") or {}
    # Семьи общих ограничений: Доступность, Смягчение, Обслуживание,
    # Стоит усталости. Из них собираются радиогруппы (решение 0068).
    COMMON = _pal_doc.get("common") or {}

# Ключ палитры — менторовское имя черты, а наше имя может нести
# конкретику на месте менторовской подстановки: «Scanning Sense (Ladar)»
# против «Scanning Sense». Ищем по точному имени, потом без скобок.
_PAL_BARE = {}
for _k in PALETTES:
    _PAL_BARE.setdefault(re.sub(r"\s*\(.*\)\s*$", "", _k).strip(), _k)


# Русские подписи черт — менторовские (решение 0065). Свои переводы
# у нас разошлись с площадкой на шести десятках черт: «Кошачье Падение»
# против «Мягкое падение», «DR 16» против «Сопротивление вреду».
# Список `ru` в traits.yaml остаётся: по нему идёт разбор прозы,
# и он же выручает там, где черты у Ментора нет.
_SLOVAR_FILE = ROOT / "данные" / "gmentor_slovar.yaml"
SLOVAR_RU, _SLOVAR_BARE = {}, {}
if _SLOVAR_FILE.exists():
    _doc = yaml.safe_load(_SLOVAR_FILE.read_text(encoding="utf-8")) or {}
    for _en, _it in (_doc.get("traits") or {}).items():
        if _it.get("ru") and not _it.get("palette_only"):
            SLOVAR_RU[_en] = _it["ru"]
            _SLOVAR_BARE.setdefault(_it.get("stem", _en), _en)


def mentor_label(name):
    """Русское имя черты так, как его пишет Ментор. Нет такой — None."""
    if name in SLOVAR_RU:
        return SLOVAR_RU[name]
    bare = re.sub(r"\s*\(.*\)\s*$", "", name or "").strip()
    key = _SLOVAR_BARE.get(name) or _SLOVAR_BARE.get(bare)
    return SLOVAR_RU.get(key)


def palette_for(name):
    if name in PALETTES:
        return PALETTES[name]
    bare = re.sub(r"\s*\(.*\)\s*$", "", name or "").strip()
    key = _PAL_BARE.get(name) or _PAL_BARE.get(bare)
    return PALETTES.get(key) or []


def _en(text):
    """Английская часть подписи: «Прочная кожа (Tough Skin)» -> «tough skin».

    Ментор подписывает модификаторы по-русски со скобкой, мы — по-книжному
    английским. Сводим к общему знаменателю, чтобы узнать один и тот же
    модификатор в двух записях.
    """
    m = re.search(r"\(([^)]*[A-Za-z][^)]*)\)", text or "")
    core = m.group(1) if m else (text or "")
    return re.sub(r"[^a-z ]", " ", core.lower()).strip()


def group_attr(group):
    """«radiogroup:1» -> ' radiogroup="1"'. Пусто — атрибута нет."""
    if not group:
        return ""
    kind, _, num = str(group).partition(":")
    return ' %s="%s"' % (kind, num or "1")


def render_palette_modifier(item, enabled, group=None):
    """Модификатор из палитры Ментора — как он там и записан."""
    if group is None:
        group = item.get("group")
    out = [TAB * 2 + '<modifier version="1" enabled="%s"%s>'
           % ("yes" if enabled else "no", group_attr(group))]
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


class GroupNumbers:
    """Номера групп внутри ОДНОЙ черты.

    Ментор различает группы по номеру, а номера у него сквозные внутри
    черты: radiogroup 1, 2, 3 и checkgroup 11, 12, 13. Мы складываем
    в одну черту модификаторы из разных источников — палитра черты,
    семья Доступности, семья Обслуживания, — и их родные номера
    столкнулись бы. Поэтому каждой встреченной группе выдаём свой
    номер, а вид (радио или чек) сохраняем.
    """

    def __init__(self):
        self.seen, self.next = {}, {"radiogroup": 1, "checkgroup": 11}

    def local(self, group):
        if not group:
            return ""
        if group not in self.seen:
            kind = str(group).partition(":")[0] or "radiogroup"
            if kind not in self.next:
                kind = "radiogroup"
            self.seen[group] = f"{kind}:{self.next[kind]}"
            self.next[kind] += 1
        return self.seen[group]

    def fresh(self, kind="radiogroup"):
        """Новая группа, ни с какой чужой не совпадающая."""
        number = f"{kind}:{self.next[kind]}"
        self.next[kind] += 1
        return number


def render_modifiers(entry, trait):
    """Все модификаторы черты: палитра книги, семьи ступеней и наши сверх.

    Решение 0062. Раньше мы клали только применённые — считалось верно,
    но переключить в интерфейсе было нечего, и рядом с эталоном запись
    выглядела обрезанной. Теперь кладём весь книжный набор выключенным,
    а применённые в нём включаем.

    Решение 0068. Ограничение, которое в книге идёт ЛЕСЕНКОЙ — Доступность,
    Смягчение, Обслуживание, Стоит усталости, — выгружается вместе со всей
    своей лесенкой в радиогруппе: включена наша ступень, остальные лежат
    рядом выключенными, и игрок переключает их на листе, а не правит XML.
    Лесенка берётся по полю `family` модификатора из раздела `common`
    файла данные/gmentor_palettes.yaml.

    Наш модификатор идёт СВОЕЙ строкой, а не подменяет книжную ступень
    с той же ценой: у нашего своя формулировка («только сердце», «только
    магистраль»), и вписать её в книжную строку значило бы приписать
    книге то, чего в ней нет.
    """
    palette = palette_for(trait.get("name"))
    mod_ids = entry.get("mods") or []
    used = [(mid, MODIFIERS.get(mid) or {}) for mid in mod_ids]

    # Две ступени одной семьи на одной черте — не радиогруппа. Радио
    # даёт включить ровно одну, и вторая молча выпала бы из счёта.
    # Так стоят Роллеры: «только магистраль» -50% и «колёсный ход» -20%
    # разом. Такие семьи не группируем вовсе.
    seen = {}
    for _mid, m in used:
        fam = m.get("family")
        if fam:
            seen[fam] = seen.get(fam, 0) + 1
    crowded = {fam for fam, n in seen.items() if n > 1}

    enabled_idx, extra, matched = set(), [], []
    for _mid, m in used:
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
            extra.append((m, None))
        else:
            enabled_idx.add(found)
            matched.append((m, found))

    groups = GroupNumbers()

    # Семьи заводим ДО печати палитры: строки палитры, которые тоже ступени
    # этой семьи, надо увести в ТУ ЖЕ радиогруппу. Иначе рядом с лесенкой
    # висит вторая такая же ступень, переключается независимо и просто
    # складывается с выбранной — то есть ограничение считается дважды.
    #
    # Семья разворачивается и тогда, когда наш модификатор нашёл пару
    # в палитре: пара сама по себе не переключатель, она одна.
    families, by_name, by_index, same_cost = [], {}, {}, {}
    for m, found in matched + extra:
        fam = m.get("family")
        ladder = COMMON.get(fam) if fam and fam not in crowded else None
        if not ladder:
            if found is None:
                families.append((m, None, None))
            continue
        number = groups.fresh()
        families.append((None if found is not None else m, ladder, number))
        # Наша ступень уже стоит своей строкой — книжную ступень той же
        # цены не дублируем: в переключателе было бы две одинаковых.
        same_cost[number] = ("percentage", m.get("percent"))
        if found is not None:
            by_index[found] = number
        for item in ladder:
            by_name.setdefault(_en(item.get("name")) or item.get("name"), number)

    # Сначала собираем строки с номерами групп, потом печатаем: группу
    # из одной строки надо распустить, а узнать об этом можно только
    # пересчитав всё.
    #
    # Строку палитры забираем в группу ТОЛЬКО по имени или по тому, что
    # это ровно наша пара. По цене — нельзя: у Телекоммуникации −10%
    # носят и «Уменьшенная дальность x1/2», и «Телепатическое», и это
    # разные ограничения, которые складываются, а не заменяют друг друга.
    rows, joined = [], set()
    for i, item in enumerate(palette):
        key = _en(item.get("name")) or item.get("name")
        number = by_index.get(i) or by_name.get(key) or groups.local(item.get("group"))
        if number and key in by_name:
            joined.add((number, key))
        rows.append(("palette", item, i in enabled_idx, number))
    for m, ladder, number in families:
        if not ladder:
            rows.append(("ours", m, True, ""))
            continue
        if m is not None:
            rows.append(("ours", m, True, number))
        for item in ladder:
            # Ступени лесенки идут в радиогруппу, а надстройки над самим
            # ограничением — нет. У Смягчения так стоят «+5% особый или
            # дорогой» и «+10% только из особого источника»: они не
            # ступени, а добавки к выбранной ступени, и запирать их
            # в радиогруппу значило бы сделать их взаимоисключающими.
            key = _en(item.get("name")) or item.get("name")
            if (number, key) in joined:
                continue          # эта ступень уже стоит строкой палитры
            if (item.get("group")
                    and (item.get("cost_type"), item.get("cost")) == same_cost[number]):
                continue          # ступень той же цены — это наша строка
            rows.append(("palette", item, False, number if item.get("group") else ""))

    counts = collections.Counter(number for _kind, _item, _on, number in rows if number)
    out = []
    net = 0               # ЧИСТАЯ сумма включённых процентов, для потолка B101
    for kind, item, enabled, number in rows:
        if number and counts[number] < 2:
            number = ""
        if kind == "ours":
            pct = item.get("percent")
            if isinstance(pct, (int, float)):
                net += pct
            out += render_modifier_dict(item, group_attr(number))
        else:
            if enabled and item.get("cost_type", "percentage") == "percentage":
                pct = item.get("cost")
                if isinstance(pct, (int, float)):
                    net += pct
            out += render_palette_modifier(item, enabled, number)

    out += modifier_floor_row(net)
    return out


# Basic Set стр. 101 дословно: «Modifiers can never reduce cost by more than
# 80%. Treat a net modifier of -80% or worse as -80%.» Потолок стоит на
# ЧИСТОЙ сумме — усиления и ограничения вместе, — и книга применяет его
# молча: у Роллеров написано -95 %, а скобка [12] посчитана по -80 %.
# Ровно та же арифметика в скрипты/validate_implants.py, MODIFIER_FLOOR.
MODIFIER_FLOOR = -80


def modifier_floor_row(net):
    """Добор до книжного потолка. Пусто, если чистая сумма его не пробила.

    Ментор потолка не знает: он просто складывает проценты, и черта
    с -95 % уехала бы на лист вчетверо дешевле книжной. Ставим отдельную
    ВКЛЮЧЁННУЮ строку с недостающими процентами и называем её по имени
    правила со страницей — это не подгонка числа, а книжное правило,
    записанное так, чтобы движок его увидел.
    """
    if net >= MODIFIER_FLOOR:
        return []
    return render_modifier_dict({
        "ru": ["Потолок модификаторов −80% (B101)"],
        "percent": MODIFIER_FLOOR - net,
        "source": {"book": "basic-set", "page": 101},
    })


ATTR_OF = {
    "st": "st", "dx": "dx", "iq": "iq", "ht": "ht", "hp": "hp",
    "basic_move": "move", "basic_speed": "speed",
}

# Модификатор охвата -> локация брони словарём Ментора (справка/gmentor).
DR_LOCATION = {
    "dr_arms": "arms", "dr_legs": "legs", "dr_partial_skull": "skull",
    "dr_partial_torso": "torso",
    "dr_one_arm": "arm @Какая рука?@", "dr_one_hand": "hand @Какая рука?@",
    "dr_one_leg": "leg @Какая нога?@",
}


# Из штатных мета-черт Ultra-Tech (UT209). В шаблоне выбор стороны остаётся редактируемым.
from xml.etree import ElementTree as XML


def bionic_dr_locations():
    examples = XML.parse(ROOT / 'справка/gmentor/obrazcy/mentor-transport-konechnosti.xml')
    return {key: [b.findtext('location') for b in item.findall('dr_bonus')]
            for item in examples.findall('implant') for key in item.get('ids').split()}


BIONIC_DR_LOCATIONS = bionic_dr_locations()


def reference_entries(filename, tag):
    source = ROOT / "справка/gmentor/obrazcy" / filename
    root = mentor_html.fragment_fromstring(source.read_text("utf-8"), create_parent=True)
    return {item.findtext("name"): item for item in root.iter(tag)}


MENTOR_TRAITS = reference_entries("mentor-preimushchestva.xml", "advantage")
MENTOR_SKILLS = reference_entries("mentor-umeniya.xml", "skill")
CYBERNETICS = reference_entries("biblioteka-cybernetics-69.xml", "advantage_container")
NATIVE_EYES = {
    "one-bionic-eye": "Глаз (один) бионический",
    "two-bionic-eyes": "Глаза бионические",
    "thermal-imaging-eyes": "Глаза тепловизоры",
    "hyperspectral-eyes": "Глаза, многодиапазонные",
}
PASSIVE_TRAITS = {
    "acute_hearing", "acute_taste_smell", "elastic_skin", "enhanced_time_sense",
    "enhanced_move_ground", "enhanced_move_water", "flexibility", "lifting_st",
    "nictitating_membrane", "perfect_balance", "slippery", "striking_st", "voice",
}


def reference_effects(entry, implant):
    trait_id = entry["trait"]
    mods = set(entry.get("mods", []))
    template = MENTOR_TRAITS.get(TRAITS[trait_id]["name"])
    eye = NATIVE_EYES.get((implant or {}).get("id"))
    if trait_id == "nictitating_membrane" and eye:
        template = next(adv for adv in CYBERNETICS[eye].findall("advantage")
                        if adv.findtext("name") == "Nictitating Membrane")
    nodes = []
    if trait_id in PASSIVE_TRAITS and not any(
        mod.startswith(("access_", "only_")) for mod in mods
    ):
        nodes = [deepcopy(n) for n in template if n.tag in ("attribute_bonus", "skill_bonus", "dr_bonus")]
        if "nictitating_one_eye" in mods and not eye:
            nodes[0].find("location").text = "Eye @Какой глаз?@"
    elif trait_id == "spines":
        nodes = [deepcopy(template.find("melee_weapon"))]
    ranged = (implant or {}).get("ranged", {})
    if ranged.get("trait") == trait_id:
        weapon = deepcopy(template.find("ranged_weapon"))
        for field in ("damage", "accuracy", "range", "shots"):
            if field in ranged:
                node = weapon.find(field)
                if node is None:
                    node = etree.SubElement(weapon, field)
                node.text = str(ranged[field])
        weapon.find("default/specialization").text = ranged["specialization"]
        nodes.append(weapon)
    # Незакрытый или самозакрывающийся пользовательский тег меняет дерево
    # при HTML-импорте. Штатный формат оставляет обе границы даже у пустых полей.
    return [TAB * 2 + etree.tostring(n, encoding="unicode", method="html", with_tail=False)
            for n in nodes]


def render_bonus(entry, trait_id, levels, points, implant=None):
    """Действующий бонус черты: то, что Ментор реально применит к листу."""
    out = []
    attr = ATTR_OF.get(trait_id)
    if attr:
        out.append(TAB * 2 + "<attribute_bonus>")
        out.append(TAB * 3 + f"<attribute>{attr}</attribute>")
        step = '0.25' if trait_id == 'basic_speed' else '1'
        out.append(TAB * 3 + f'<amount per_level="yes">{step}</amount>')
        out.append(TAB * 2 + "</attribute_bonus>")
        return out

    if trait_id != "dr" or not levels:
        return reference_effects(entry, implant)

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
    if (limited and not types) or "dr_directional_back" in mods:
        # Ограничение есть, а тип не назван — молчим. Броня против всего
        # была бы подарком игроку, а угаданный тип — выдумкой.
        return out

    location = "full body except eyes"
    for m in mods:
        if m in DR_LOCATION:
            location = DR_LOCATION[m]
            break
    locations = ["arms", "legs"] if "dr_partial_limbs" in mods else [location]
    for zone in BIONIC_DR_LOCATIONS.get((implant or {}).get('id'), locations):
        out.append(TAB * 2 + "<dr_bonus>")
        out.append(TAB * 3 + f"<location>{esc(zone)}</location>")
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


def render_trait(entry, imp=None):
    """Одна черта импланта -> настоящий <advantage> с ценой и модификаторами."""
    trait_id = entry.get("trait")
    trait = TRAITS.get(trait_id) or {}
    name = trait.get("name") or trait_id
    points = trait_points(entry)

    rounding = ' round_down="yes"' if entry.get("round_down") else ""
    out = [f'\t<advantage version="2"{rounding}>']
    out.append(f"\t\t<name>{esc(name)}</name>")

    per = per_level_cost(trait, entry)
    # Уровень по умолчанию — один, ровно как в validate_implants.py.
    # Было `entry.get("levels")`: черта без явного уровня падала
    # в ветку base_points и уезжала на лист ПОСЧИТАННЫМ числом вместо
    # книжной цены за уровень. Так Дополнительная рука с ограничением
    # -80% печаталась как «база 2» вместо «10 за уровень, уровней 1».
    levels = entry.get("levels") or 1

    # Решение 0057: уровень пишем в подпись ВСЕГДА. В режиме Нагрузки
    # очки на лист не идут, и вместе с ними терялся <levels> — строка
    # читалась как «Damage Resistance · Нагрузка 32», хотя это DR 16.
    # За столом DR боевое число, его надо видеть на строке, а не
    # выкапывать из описания.
    russian = trait.get("ru") or []
    label = mentor_label(name) or (russian[0] if russian else None)
    if levels and levels != 1:
        label = f"{label or name} {levels}"
    if label:
        out.append(f"\t\t<name-loc>{esc(label)}</name-loc>")
    # Решение 0059. Очки пишем НАСТОЯЩИЕ в обоих режимах. Раньше в режиме
    # Нагрузки везде стоял ноль — Ментор считал каждый имплант в 0 очков,
    # и это ломало сам смысл мета-черты. Обнуление под Хром 2.0
    # (решение 0001) делается не враньём в библиотеке, а тем, что импланты
    # лежат отдельным разделом, который на листе зануляют целиком.
    if per is not None:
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

    out += render_bonus(entry, trait_id, levels, points, imp)

    # Решение 0061. Оружейный блок лежит ВНУТРИ черты, которая и есть
    # оружие, — так у эталона: <melee_weapon> стоит внутри <advantage>
    # «Claws, Long Talons». Мы клали его прямо в контейнер импланта,
    # и лист печатал его отдельной строкой посреди категорий:
    # «Категории … thr:+1 cut(10) C,1,2 0 No», а навыки — столбиком.
    if imp is not None and trait_id == "extra_arm" and "weapon_mount" in entry.get("mods", []):
        mounted = imp.get("melee", {}).get("source_weapon")
        if mounted:
            from render_gmentor_gear import load, render_melee_weapon as gear_melee
            item = next(w for w in load("melee_weapons")["melee"] if w["name"] == mounted["name"])
            for mode in XML.fromstring(gear_melee(item)).findall("melee_weapon"):
                out.append(XML.tostring(mode, encoding="unicode", short_empty_elements=False).strip())
    elif imp is not None and trait_id == weapon_trait_id(imp):
        out += render_melee_weapon(imp)

    notes = []
    if levels and levels != 1:
        notes.append(f"уровней {levels}")
    if entry.get("variant"):
        notes.append("вариант: " + VARIANT_RU.get(entry["variant"], entry["variant"]))
    if trait_id == "high_manual_dexterity":
        notes.append(f"+{levels} к точным действиям на основе DX (B59)")
    if trait_id == "striking_st" and "access_only_implant" in entry.get("mods", []):
        notes.append(f"При расчёте урона этого импланта использовать ударную ST носителя +{levels}")
    if trait_id == "dr" and "dr_directional_back" in entry.get("mods", []):
        notes.append("Защита действует со спины. Примените вручную при совпадении зоны и типа урона.")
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
    """Формула урона от силы, которую лист пересчитает при смене ST.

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
    suffix = f"({mode['divisor']})" if mode.get("divisor") else ""
    return f"{out} {dtype}{suffix}"


def implant_attack_defaults(profile):
    """Прямые навыки профиля и разрешённые штатные броски без обучения."""
    defaults = {}
    def add(kind, name, modifier):
        key = (kind, name)
        defaults[key] = max(modifier, defaults.get(key, modifier))

    for field in ("skill", "skill_alt"):
        skill, penalty = _skill_default(profile.get(field))
        if not skill:
            continue
        add("Skill", skill, penalty)
        if skill == "Brawling":
            # Необученный удар когтями или Striker использует DX (B42, B88).
            add("DX", None, penalty)
        for rule in MENTOR_SKILLS[skill].findall("default"):
            add(rule.findtext("type"), rule.findtext("name"), penalty + int(rule.findtext("modifier")))
    return defaults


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
    bonus = re.search(r"[+]\d+", parry_raw)
    parry = "No" if parry_raw.startswith("нет") or not parry_raw else (bonus.group() if bonus else "0")

    defaults = implant_attack_defaults(profile)

    out = []
    for mode in modes:
        out.append(TAB * 2 + "<melee_weapon>")
        out.append(TAB * 3 + f"<damage>{esc(_gcs_damage(mode))}</damage>")
        if profile.get("reach"):
            out.append(TAB * 3 + f"<reach>{esc(profile['reach'])}</reach>")
        out.append(TAB * 3 + f"<parry>{parry}</parry>")
        out.append(TAB * 3 + "<block>No</block>")
        for (kind, nm), md in defaults.items():
            out.append(TAB * 3 + "<default>")
            out.append(TAB * 4 + f"<type>{esc(kind)}</type>")
            if nm:
                out.append(TAB * 4 + f"<name>{esc(nm)}</name>")
            out.append(TAB * 4 + f"<modifier>{md}</modifier>")
            out.append(TAB * 3 + "</default>")
        usage = USAGE_RU.get(mode.get("dtype"), "Удар")
        if mode.get("divisor"):
            # characters.js вставляет пробел после рассчитанных кубиков;
            # damageStrToObj перестаёт читать и тип раны, и делитель после него.
            usage += f" · делитель брони ({mode['divisor']}) вручную"
        out.append(TAB * 3 + f"<usage>{esc(usage)}</usage>")
        out.append(TAB * 2 + "</melee_weapon>")
    return out


def render_implant(imp, *, with_art=True):
    """Имплант -> <advantage_container type="meta trait">."""
    name = imp.get("name_ru") or imp.get("name") or imp["id"]

    # Метка импланта — цвет его ЧАСТИ ТЕЛА, тот же, что у группы
    # (решения 0073 и 0079). Раньше красили по категории распада,
    # но категория — механизм Хрома 2.0, и вместе с ней из библиотеки
    # ушла бы и метка. Цвет части оставляет полоску на месте и говорит
    # то же, что говорит раздел: куда это ставится.
    cvet = CVET_CHASTI.get(imp.get("part"))

    # open="no" — карточка приезжает СЛОЖЕННОЙ. Так лежат все 69 записей
    # в штатной библиотеке кибернетики Ментора, и так библиотеку можно
    # пролистать: развёрнутый имплант занимает экран, а их полторы сотни.
    out = [f'<advantage_container open="no"{color_attr(cvet)} type="meta trait">']
    out.append(f"\t<name>{esc(name)}</name>")

    # Решение 0061. У мета-черты эталона <name-loc> НЕТ вовсе, и не зря:
    # лист печатает её огромной подписью справа, где она налезает на имя
    # и переносится. Английское имя не теряем — оно уходит первой строкой
    # описания, по нему по-прежнему ищут в книгах.

    out.append(f"\t<notes>{esc(implant_notes_mentor(imp))}</notes>")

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
    # Картинка идёт НАСТОЯЩИМ элементом поверх экранированного текста:
    # описание Ментор выводит через .html(), и «&lt;img&gt;» отрисовался
    # бы строкой, а не картинкой.
    picture = art_tag(imp) if with_art else ""
    if description or picture:
        out.append(f"\t<description-loc>{picture}{esc(description)}</description-loc>")

    # Решение 0079. Разбора нет — не кладём ничего. Заглушка
    # «[нет разбора на черты — состав в описании]» с нулём в скобке
    # выглядела как поломка библиотеки: игрок видел мета-черту [0]
    # и вложенную пустышку [0]. Почему числа нет, теперь сказано
    # в описании строкой «Очки: переменные».
    for entry in (imp.get("traits") or []):
        out.append(render_trait(entry, imp))

    out.append("</advantage_container>")
    return "\n".join(out)


def build():
    out = ['<!--?xml version="1.0" encoding="UTF-8" ?-->']
    out.append("<name>Час до Полуночи: импланты</name>")
    out.append("<notes>Импланты кампании, очки книжные (GURPS). "
               "Сгенерировано из данные/implants.yaml.</notes>")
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
        out.append('<advantage_container open="no"'
                   + color_attr(CVET_CHASTI.get(part)) + '>')
        out.append(f"\t<name>{esc(PARTS.get(part, part))}</name>")
        out.append(f"\t<notes>{len(group)} шт.</notes>")
        for imp in sorted(group, key=lambda i: (i.get("name_ru") or i.get("name") or "")):
            out.append(render_implant(imp))
        out.append("</advantage_container>")

    out.append("</advantage_list>")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    text = build()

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
        with_art = len([i for i in IMPLANTS if ART_MAP.get(i.get("id"))])
        print(f"{shown}: {count} имплантов, очки книжные, картинок {0 if a.no_art else with_art}")
