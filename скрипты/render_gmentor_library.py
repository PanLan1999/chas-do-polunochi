#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает две БИБЛИОТЕКИ Ментора в формате вкладки «Создать библиотеку».

    python скрипты/render_gmentor_library.py
    python скрипты/render_gmentor_library.py --no-art     # без картинок
    python скрипты/render_gmentor_library.py --width 520  # крупнее картинки
    python скрипты/render_gmentor_library.py --only medicina   # одну

Результат — файлы в `каталог/gmentor/`:

    biblioteka-implanty.xml     142 импланта, обложка и шапка от ГМ
    biblioteka-snaryazhenie.xml 342 предмета: оружие, броня, гранаты, обвесы
    biblioteka-medicina.xml     медицина медика ТУ10 и препараты (решения 0103, 0104)

Ключ `--only` пересобирает одну библиотеку и не трогает остальные:
у каждой в шапке дата сборки, и полный прогон переписывает их все.

## Чем это отличается от render_gmentor_all.py

Тот скрипт делает **фрагмент** — кусок разметки, который лист подтягивает
по сети и вставляет внутрь своего `<lib-xml>`. Здесь другое: полноценный
документ библиотеки, какой отдаёт сам Ментор со вкладки «Создать библиотеку».
Разница видна сразу по корню:

    фрагмент:   <name>…</name><advantage_list>…
    библиотека: <template lib="yes"><profile>…</profile><advantage_list>…

Формат снят с трёх живых библиотек Ментора: пустой заготовки, заполненной
библиотеки оружия и шаблона, который прислал ГМ (`chars/<код листа>`).
Пустая заготовка целиком выглядит так:

    <?xml version="1.0" encoding="UTF8" ?>
    <template lib="yes">
        <spend_points></spend_points>
        <created_date>…</created_date>
        <modified_date>…</modified_date>
        <advantage_list></advantage_list>
        <skill_list></skill_list>
        <spell_list></spell_list>
        <equipment_list></equipment_list>
        <notes></notes>
    </template>

Такой файл заливается кнопкой «Перезаписать» на лист-склад и подключается
к боевому листу строкой `setCustomLib("<код склада>", "<имя>")`.

## Обложка

`<portrait>` — одна на всю библиотеку, base64 от PNG. У отдельного предмета
своей обложки в Менторе нет: движок знает `portrait` только у `profile`
(`gm("profile>*")`, `portrait-img`).

Обложку и шапку библиотеки имплантов берём из шаблона ГМ, чтобы его
оформление не потерялось. Для снаряжения обложка собирается коллажем
из четырёх артов.

## Картинки у предметов — через описание

Раз своего поля под картинку у предмета нет, картинка кладётся прямо
в `<description-loc>` тегом `<img>`. Это работает, потому что описание
выводится через `.html()`:

    $("infopopup content").html(resultText);

Важно: `<img>` кладётся НАСТОЯЩИМ элементом, а не экранированным текстом.
Экранированный `&lt;img&gt;` вернётся из `.html()` строкой и отрисуется
как текст, а не как картинка.

Арты сжимаются: исходники по 500 КБ на 86 стволов дали бы библиотеку
на 60 МБ. При ширине 400 px и качестве 72 выходит около 30 КБ на ствол.

## Единый стиль записи

Все ПРЕДМЕТЫ снаряжения несут заметку одного покроя — порядок полей
не меняется от раздела к разделу:

    ТУ · деньги · вес · КЛ · особое

    ТУ10 · $1 200 · 3 фн · КЛ3 · 10мм CLP · 3d pi+
    ТУ10 · $300 · 2 фн · КЛ3 · DR 12/4

Пустые поля выпадают, а не печатаются прочерком.

У ИМПЛАНТОВ покрой свой, менторовский, и ставит его render_gmentor_lib:
«ТУ10. 18 очк. $12 000. КЛ4.» Второй раз мы его здесь не переписываем
(решение 0079).
"""
import sys, argparse, io, os, re, base64, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
OUTDIR = ROOT / "каталог" / "gmentor"
sys.path.insert(0, str(SCRIPTS))

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

# Оба генератора разбирают аргументы на уровне модуля — импортируем
# под подменённым argv, иначе они увидят НАШИ ключи и упадут.
_argv = sys.argv
sys.argv = sys.argv[:1]
try:
    import render_gmentor_gear as GEAR
    import render_gmentor_lib as LIB
    import render_gmentor_software as SOFT
    import render_gmentor_computers as COMPU
    import render_gmentor_medicine as MED
finally:
    sys.argv = _argv
import gmentor_art as ART

LIBS = ["implanty", "oruzhie", "snaryazhenie", "programmy", "kompyutery", "medicina"]

ap = argparse.ArgumentParser()
ap.add_argument("--no-art", action="store_true", help="не вкладывать картинки")
ap.add_argument("--width", type=int, default=ART.WIDTH, help="ширина картинки, px")
ap.add_argument("--quality", type=int, default=ART.QUALITY, help="качество JPEG")
ap.add_argument("--only", default="", choices=[""] + LIBS,
                help="собрать одну библиотеку, остальные не трогать")
args = ap.parse_args()


def want(key):
    return not args.only or args.only == key

TEMPLATE_FROM_GM = ROOT / "каталог" / "gmentor" / "_shablon-gm.xml"

# Разделы брони. В данных они английскими ключами, а в библиотеке рядом
# с русскими «Пистолетами» и «Дробовиками» смотрелись бы заплаткой.
FAMILY_RU = {"powder": "пороховое", "gauss": "гаусс", "gyroc": "гироджет"}

TABLE_RU = {
    "ballistic": "Баллистическая",
    "helmets": "Шлемы",
    "battlesuit": "Боевые доспехи",
    "laser_resistant": "Противолазерная",
    "rigid": "Жёсткая",
    "sealed_combat": "Герметичная боевая",
    "vacc": "Вакуумные костюмы",
    "tactical_vest": "Тактические жилеты",
    "energy_cloth": "Энерготкань",
    "clamshell": "Кирасы",
    "exoskeleton": "Экзоскелеты",
    "survival": "Спасательная",
    "environmental": "Защита от среды",
    "boots": "Обувь",
    "tacsuit": "Тактические костюмы",
    "bioplas": "Биопласт",
}


def load_yaml(name):
    return yaml.safe_load((ROOT / "данные" / f"{name}.yaml").read_text(encoding="utf-8"))


def esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def money(value):
    if not isinstance(value, (int, float)):
        return None
    return f"${value:,.0f}".replace(",", " ")


def weight_str(value):
    """Вес в заметку. У оружия он парой «снаряжённый, магазин» — пишем
    через косую черту, как Basic Set стр. 270: «10/2 фн»."""
    if isinstance(value, (list, tuple)):
        value = GEAR.weight_book(value)
        return f"{value} фн" if value else None
    if not isinstance(value, (int, float)):
        return None
    return f"{value:g} фн"


def notes_line(tl=None, cost=None, weight=None, lc=None, extra=()):
    """Единая заметка: ТУ · деньги · вес · КЛ · особое."""
    bits = []
    if tl:
        bits.append(f"ТУ{tl}")
    m = money(cost)
    if m:
        bits.append(m)
    w = weight_str(weight)
    if w:
        bits.append(w)
    if lc is not None:
        bits.append(f"КЛ{lc}")
    bits += [str(x) for x in extra if x]
    return " · ".join(bits)


# ──────────────────────────────────────────────────────────── картинки
# Сжатие и обёртка живут в gmentor_art.py: тем же кодом кладёт картинки
# в импланты render_gmentor_lib.py, и вторая копия разошлась бы с первой
# на первой же правке ширины.


def art_block(path):
    """<img> для вставки в описание. Пустая строка — если арта нет."""
    if args.no_art:
        return ""
    return ART.img_tag(path, args.width, args.quality)



# ──────────────────────────────────────────────── правка готовых блоков
NOTES_RE = re.compile(r"<notes>.*?</notes>", re.S)
DESC_RE = re.compile(r"<description-loc>.*?</description-loc>", re.S)


def set_notes(xml, text):
    """Меняет первую заметку предмета на единую."""
    new = f"<notes>{esc(text)}</notes>" if text else ""
    if NOTES_RE.search(xml):
        return NOTES_RE.sub(lambda m: new, xml, count=1)
    # Заметки не было — ставим сразу после количества либо перед закрытием.
    if "<quantity>1</quantity>" in xml:
        return xml.replace("<quantity>1</quantity>",
                           "<quantity>1</quantity>\n\t" + new, 1)
    return xml.replace("</equipment>", "\t" + new + "\n</equipment>", 1)


def set_description(xml, html, closing):
    """Заменяет или добавляет описание предмета (уже готовый HTML)."""
    if not html:
        return xml
    block = f"<description-loc>{html}</description-loc>"
    if DESC_RE.search(xml):
        return DESC_RE.sub(lambda m: block, xml, count=1)
    return xml.replace(closing, "\t" + block + "\n" + closing, 1)


def keep_text(xml):
    """Старое описание предмета — чтобы не потерять при подмене."""
    m = DESC_RE.search(xml)
    return re.sub(r"</?description-loc>", "", m.group(0)) if m else ""


ITEM_RE = re.compile(r"<equipment\b(?![^>]*_container).*?</equipment>", re.S)


def field(xml, tag):
    m = re.search(rf"<{tag}>(.*?)</{tag}>", xml, re.S)
    if not m:
        return None
    val = m.group(1).strip()
    return val or None


def unify_item(xml):
    """Приводит заметку предмета к общему покрою.

    Читает ТУ, цену, вес и КЛ из самого блока — они там уже лежат
    отдельными тегами, — а прежнюю заметку оставляет хвостом «особого».
    Так единый вид получают и те разделы, которые генерируются чужими
    сборщиками целиком (гранаты, обвесы), без разбора их внутренней кухни.
    """
    old = field(xml, "notes")
    # У части обвесов заметки не было вовсе, и в неё печаталась строка
    # «None» — пустое поле должно выпадать, а не показываться словом.
    if old in ("None", "none"):
        old = None

    def num(tag):
        raw = field(xml, tag)
        if raw is None:
            return None
        try:
            return float(raw)
        except ValueError:
            return None

    line = notes_line(field(xml, "tech_level"), num("value"), num("weight"),
                      field(xml, "legality_class"), [old] if old else [])
    return set_notes(xml, line)


def unify_block(block):
    """Единый покрой для всех предметов внутри готового куска разметки."""
    return ITEM_RE.sub(lambda m: unify_item(m.group(0)), block)


# ─────────────────────────────────────────────────────────── снаряжение
# build_equipment() удалён решением 0087: снаряжение собирается двумя
# сборщиками — build_weapons_library() и build_gear_library(), — и вторая
# копия того же кода расходилась бы с ними на первой же правке.

def section(text, tag):
    m = re.search(rf"<{tag}>\n?(.*)\n?</{tag}>", text, re.S)
    if not m:
        sys.exit(f"в выводе генератора нет секции <{tag}>")
    return m.group(1).strip("\n")


# ────────────────────────────────────── две библиотеки вместо одной (0085)

# Решение 0085. Раньше всё снаряжение кампании лежало одним файлом на
# 342 позиции: стволы, броня, гранаты, обвесы и 251 боеприпас вперемешку.
# Библиотека ГМ (gmentor.ru) устроена иначе — оружие отдельно, и это
# правильно: за столом их открывают в разные моменты и разные люди.
#
# Теперь их две:
#   biblioteka-oruzhie.xml      оружие, гранаты, боеприпасы, модули
#   biblioteka-snaryazhenie.xml броня и носимое снаряжение


def rich_weapon(w, art_map):
    """Карточка ствола: арт, единая заметка, описание одного покроя."""
    xml = GEAR.render_weapon(w)
    extra = []
    if w.get("cartridge"):
        extra.append(str(w["cartridge"]))
    elif w.get("caliber_mm"):
        extra.append(f"{w['caliber_mm']:g} мм")
    if w.get("dmg"):
        extra.append(str(w["dmg"]))
    xml = set_notes(xml, notes_line(w.get("tl"), w.get("cost"),
                                    w.get("weight"), w.get("lc"), extra))
    # Описание единым покроем, как у имплантов (решение 0079):
    # картинка, потом строка «что это», потом авторская проза.
    line = " · ".join(x for x in (
        FAMILY_RU.get(w.get("family"), w.get("family")),
        dict(GEAR.CLASS_GROUP).get(GEAR.group_of(w), w.get("class")),
        f"ствол {w['barrel']}" if w.get("barrel") else None,
        f"{w['caliber_mm']:g} мм" if w.get("caliber_mm") else None,
    ) if x)
    desc = art_block(art_map.get(w["id"])) + esc(line)
    old = keep_text(xml)
    if old:
        desc += "<br/>" + old
    return set_description(xml, desc, "</equipment>")


def build_weapons_library():
    """Оружие + гранаты + боеприпасы + модули. Решение 0085."""
    art_map = (load_yaml("art_map") or {}).get("weapons") or {}
    weapons = load_yaml("weapons")["weapons"]

    blocks, counts = [], {}

    # --- стволы: семейство -> роль (решение 0041, как в библиотеке ГМ)
    blocks += GEAR.weapon_tree(weapons, lambda w: rich_weapon(w, art_map))
    counts["оружие"] = len(weapons)

    # --- гранаты и взрывчатка
    made = GEAR.build_grenades()
    body = unify_block(section(made[0] if isinstance(made, tuple) else made,
                               "equipment_list"))
    n = len(re.findall(r"<equipment\b(?![^>]*_container)", body))
    blocks += GEAR.container("Гранаты и взрывчатка", f"{n} шт.", [body],
                             color=GEAR.CVET_RAZDELY.get("Гранаты"))
    counts["гранаты"] = n

    # --- покупное ближнебойное оружие Ultra-Tech (решение 0086)
    mel_kids, n_mel = GEAR.build_melee_weapons()
    blocks += GEAR.container("Ближнебойное оружие", f"{n_mel} шт.", mel_kids,
                             color=GEAR.CVET_RAZDELY.get("Ближнебойное оружие"))
    counts["ближний бой"] = n_mel

    # --- боеприпасы ТИПАМИ, без калибров (Ultra-Tech стр. 152-156)
    ammo_kids, n_ammo = GEAR.build_ammo_types()
    blocks += GEAR.container(
        "Боеприпасы", f"{n_ammo} типов",
        ["\n".join(ammo_kids)],
        color=GEAR.CVET_RAZDELY.get("Боеприпасы"))
    counts["боеприпасы"] = n_ammo

    # --- модули: обвесы по категориям, каждый со своим действием на листе
    body = unify_block(section(GEAR.build_attachments(), "equipment_list"))
    n = len(re.findall(r"<equipment\b(?![^>]*_container)", body))
    blocks += GEAR.container("Модули", f"{n} шт.", [body],
                             color=GEAR.CVET_RAZDELY.get("Модули"))
    counts["модули"] = n

    return blocks, counts


def build_gear_library():
    """Броня и носимое снаряжение. Решение 0085."""
    armor = load_yaml("armor")["armor"]

    # Тёзки: «Бронеочки» четырёх поколений неразличимы в списке, если
    # не приписать ТУ.
    seen = {}
    for a in armor:
        seen[a.get("name")] = seen.get(a.get("name"), 0) + 1

    kids_all = []
    tables = list(dict.fromkeys([a.get("table") for a in armor]))
    for t in tables:
        group = [a for a in armor if a.get("table") == t]
        kids = []
        for a in sorted(group, key=lambda x: (x.get("name", ""), x.get("tl") or 0)):
            xml = GEAR.render_armor(a)
            dr = a.get("dr")
            extra = []
            if dr is not None:
                extra.append(f"DR {dr}" + (f"/{a['dr_reduced']}"
                                           if a.get("dr_reduced") is not None else ""))
            condition = GEAR.armor_effects(a)[1]
            if condition:
                extra.append(condition)
            xml = set_notes(xml, notes_line(a.get("tl"), a.get("cost"),
                                            a.get("weight"), a.get("lc"), extra))
            if seen.get(a.get("name"), 0) > 1 and a.get("tl"):
                xml = xml.replace(
                    f"<description>{GEAR.esc(a['name'])}</description>",
                    f"<description>{GEAR.esc(a['name'])} (ТУ{a['tl']})</description>", 1)
            kids.append(xml)
        kids_all += GEAR.container(TABLE_RU.get(t, t or "Прочее"),
                                   f"{len(group)} шт.", kids,
                                   color=GEAR.CVET_RAZDELY.get("Броня"))
    return kids_all, {"броня и снаряжение": len(armor)}


# ──────────────────────────────────────────────────────────── импланты
def build_implants():
    """Импланты берём у render_gmentor_lib целиком, как он их собрал.

    Раньше здесь заметка каждого импланта переписывалась заново — своим
    покроем «ТУ · деньги · КЛ · операция · Нагрузка · категория». Правка
    искала контейнер по строке `open="no" type="meta trait"`, а сборщик
    с решения 0073 пишет между ними ещё и `color="N"`, так что не
    срабатывала уже давно и молча: в файл ехала заметка сборщика.

    С решения 0079 переписывать нечего. Заметка у импланта одна и та же
    во всех выгрузках — «ТУ10. 18 очк. $12 000. КЛ4.», покроем живого
    листа Ментора, — и второй покрой ей не нужен. Заодно ушла Нагрузка,
    которой в библиотеке GURPS не место.
    """
    body = section(LIB.build(), "advantage_list")
    n = len(re.findall(r'<advantage_container[^>]*type="meta trait"', body))
    return body, n


# ─────────────────────────────────────────────────────────────── сборка
def library(name, notes, portrait, advantages="", equipment=""):
    now = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
    out = ['<?xml version="1.0" encoding="UTF8" ?>', '<template lib="yes">',
           "<profile>", f"<name>{esc(name)}</name>",
           f"<notes>{esc(notes)}</notes>"]
    if portrait:
        out.append(f"<portrait>{portrait}</portrait>")
    out += ["</profile>", "",
            "\t<spend_points>0</spend_points>",
            f"\t<created_date>{now}</created_date>",
            f"\t<modified_date>{now}</modified_date>",
            f"\t<advantage_list>{advantages}</advantage_list>",
            "\t<skill_list></skill_list>",
            "\t<spell_list></spell_list>",
            f"\t<equipment_list>{equipment}</equipment_list>",
            "\t<notes></notes>",
            "</template>", ""]
    return "\n".join(out)


def gm_profile():
    """Название, подпись и обложка из шаблона ГМ, если он сохранён рядом."""
    if not TEMPLATE_FROM_GM.exists():
        return None, None, None
    raw = TEMPLATE_FROM_GM.read_text(encoding="utf-8", errors="replace")
    def grab(tag):
        m = re.search(rf"<{tag}>(.*?)</{tag}>", raw, re.S)
        return m.group(1).strip() if m else None
    return grab("name"), grab("notes"), grab("portrait")



# ─────────────────────────────── имя, авторы и обложка библиотеки (0087)

# Все три библиотеки называются одинаково устроенно: что внутри, потом
# сеттинг. Раньше библиотека имплантов брала имя из шаблона ГМ и звалась
# «Хоумбрю и родные импланты для GURPS ULTRA-TECH» — по такому имени
# в списке библиотек Ментора не видно ни сеттинга, ни того, что это наше.
AUTHORS = 'Лев «SQR_SHTR» Корнев и Никита «PanLan» Лапан'

# Подпись покроем журналов GURPS: сначала что это, потом кем сделано.
SIGNATURE = (f"Авторский сеттинг «Час до Полуночи» — киберпанк, "
             f"Калифорния 2121 года, GURPS 4e. {AUTHORS}.")


def profile_notes(what):
    """Подпись библиотеки: что внутри, потом сеттинг и авторы."""
    return f"{what} {SIGNATURE}"


# Обложка библиотеки. Если рядом лежит готовый файл — берём его; нет —
# собираем коллаж из артов оружия, как было. Путь один и тот же для
# любого формата, который умеет читать Pillow.
COVERS = ROOT / "арты и картинки" / "обложки"


def cover_file(stem):
    """Готовая обложка `арты и картинки/обложки/<stem>.*` или None."""
    if args.no_art or not COVERS.exists():
        return None
    for path in sorted(COVERS.glob(stem + ".*")):
        data = ART.data_uri(path.relative_to(ROOT).as_posix(), 900, 82)
        if not data:
            continue
        # <portrait> хочет голый base64, без префикса data:.
        return data.split(",", 1)[1] if "," in data else None
    return None


OUTDIR.mkdir(parents=True, exist_ok=True)

# --- библиотека 1: импланты
if want("implanty"):
    adv, n_imp = build_implants()
    # Обложку берём у ГМ, если его шаблон лежит рядом; имя и подпись — свои.
    portrait = cover_file("implanty") or gm_profile()[2]
    target = OUTDIR / "biblioteka-implanty.xml"
    target.write_text(
        library("Импланты «Час до Полуночи»",
                profile_notes(f"Хром кампании ТУ9-11, {n_imp} записей. "
                              f"Очки книжные, Хром 2.0 считает лист."),
                portrait, advantages="\n" + adv + "\n"),
        encoding="utf-8")
    print(f"{target.relative_to(ROOT)}: {n_imp} имплантов, "
          f"{target.stat().st_size/1048576:.1f} МБ")

# --- библиотека 2: оружие, боеприпасы и модули
if want("oruzhie"):
    art_map = (load_yaml("art_map") or {}).get("weapons") or {}
    cover = None if args.no_art else ART.cover_png(
        [art_map.get("armaham-exxtreme-15mm"), art_map.get("armaham-ultrasaw-8mm"),
         art_map.get("aesir-brazilla-12mm"), art_map.get("ak-2047-flatline-8mm")])
    blocks, counts = build_weapons_library()
    note = ", ".join(f"{k} {v}" for k, v in counts.items())
    target = OUTDIR / "biblioteka-oruzhie.xml"
    target.write_text(
        library("Оружие «Час до Полуночи»",
                profile_notes(f"Стволы, ближний бой, гранаты, боеприпасы "
                              f"и модули кампании ТУ9-11: {note}. "
                              f"Боеприпас выложен типами Ultra-Tech, "
                              f"а не по калибрам."),
                cover_file("oruzhie") or cover, equipment="\n" + "\n".join(blocks) + "\n"),
        encoding="utf-8")
    print(f"{target.relative_to(ROOT)}: {note}, "
          f"{target.stat().st_size/1048576:.1f} МБ")

# --- библиотека 3: броня и снаряжение
if want("snaryazhenie"):
    blocks, counts = build_gear_library()
    note = ", ".join(f"{k} {v}" for k, v in counts.items())
    target = OUTDIR / "biblioteka-snaryazhenie.xml"
    target.write_text(
        library("Снаряжение и броня «Час до Полуночи»",
                profile_notes(f"Броня и носимое снаряжение кампании ТУ9-11: "
                              f"{note}."),
                cover_file("snaryazhenie"), equipment="\n" + "\n".join(blocks) + "\n"),
        encoding="utf-8")
    print(f"{target.relative_to(ROOT)}: {note}, "
          f"{target.stat().st_size/1048576:.1f} МБ")


# --- библиотека 4: программы
# Софт — предмет, а не черта (решение 0090). Отдельным файлом, потому что
# кнопкой «Перезаписать» заливается ровно один документ на лист-склад,
# а держать программы внутри оружия или брони не по смыслу.
if want("programmy"):
    prog_body, n_prog = SOFT.build()
    target = OUTDIR / "biblioteka-programmy.xml"
    target.write_text(
        library("Программы «Час до Полуночи»",
                profile_notes(f"Софт кампании, {n_prog} позиций: взлом и защита, "
                              f"связь, тактика, дополненная реальность, "
                              f"виртуальность, обучение, чипы. Цены по ТУ10. "
                              f"Третья редакция отменена решением 0090."),
                cover_file("programmy"),
                equipment="\n" + section(prog_body, "equipment_list") + "\n"),
        encoding="utf-8")
    print(f"{target.relative_to(ROOT)}: {n_prog} позиций, "
          f"{target.stat().st_size/1024:.0f} КБ")


# --- библиотека 5: компьютеры
# Железо, на котором крутятся программы (решение 0091). Отдельным файлом
# по той же причине, что и программы: одна кнопка «Перезаписать» —
# один документ на лист-склад.
if want("kompyutery"):
    comp_body, n_comp = COMPU.build()
    target = OUTDIR / "biblioteka-kompyutery.xml"
    target.write_text(
        library("Компьютеры «Час до Полуночи»",
                profile_notes(f"Компьютеры и компьютеры-импланты кампании, "
                              f"{n_comp} сборок: черепные машины, кибердеки-"
                              f"импланты и носимые деки. Цена и Сложность "
                              f"считаются из модели и опций Ultra-Tech стр. 22-23, "
                              f"а не вписаны руками."),
                cover_file("kompyutery"),
                equipment="\n" + section(comp_body, "equipment_list") + "\n"),
        encoding="utf-8")
    print(f"{target.relative_to(ROOT)}: {n_comp} сборок, "
          f"{target.stat().st_size/1024:.0f} КБ")


# --- библиотека 6: медицина
# Снаряжение и препараты медика ТУ10, всё из книг со страницей (решение
# 0103). Отдельным файлом: её открывает медик, а не стрелок, — тот же
# довод, по которому оружие отделено от брони решением 0085.
if want("medicina"):
    med_body, n_med = MED.build()
    target = OUTDIR / "biblioteka-medicina.xml"
    target.write_text(
        library("Медицина «Час до Полуночи»",
                profile_notes(f"Медицина и препараты, {n_med} позиций: "
                              f"аптечки, перевязка, диагностика, автомедики, "
                              f"жизнеобеспечение, клиника, обезболивание, "
                              f"антидоты, наносимбионты; боевые препараты, "
                              f"допинг, уличные наркотики, долголетие. Всё по "
                              f"книгам со страницей; ТУ11 и сверхнаука — "
                              f"отдельными разделами. Иммики сеттинга — "
                              f"хоумрул, с описанием под ШИЗУ и под Хром 2.0."),
                cover_file("medicina"),
                equipment="\n" + section(med_body, "equipment_list") + "\n"),
        encoding="utf-8")
    print(f"{target.relative_to(ROOT)}: {n_med} позиций, "
          f"{target.stat().st_size/1024:.0f} КБ")
