#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает две БИБЛИОТЕКИ Ментора в формате вкладки «Создать библиотеку».

    python скрипты/render_gmentor_library.py
    python скрипты/render_gmentor_library.py --no-art     # без картинок
    python скрипты/render_gmentor_library.py --width 520  # крупнее картинки

Результат — два файла в `каталог/gmentor/`:

    biblioteka-implanty.xml     155 имплантов, обложка и шапка от ГМ
    biblioteka-snaryazhenie.xml 342 предмета: оружие, броня, гранаты, обвесы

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

Все предметы и импланты несут заметку одного покроя — порядок полей
не меняется от раздела к разделу:

    ТУ · деньги · вес · КЛ · особое

    ТУ10 · $1 200 · 3 фн · КЛ3 · 10мм CLP · 3d pi+
    ТУ10 · $300 · 2 фн · КЛ3 · DR 12/4
    ТУ9 · $22 000 · серьёзная операция · КЛ4 · Нагрузка 5 · телесный

Пустые поля выпадают, а не печатаются прочерком.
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
finally:
    sys.argv = _argv

ap = argparse.ArgumentParser()
ap.add_argument("--no-art", action="store_true", help="не вкладывать картинки")
ap.add_argument("--width", type=int, default=400, help="ширина картинки, px")
ap.add_argument("--quality", type=int, default=72, help="качество JPEG")
args = ap.parse_args()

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
    """Вес в заметку. У оружия он парой «ствол, снаряжённый» — берём первый."""
    if isinstance(value, (list, tuple)):
        value = value[0] if value else None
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
_art_cache = {}


def art_data_uri(path, width, quality):
    """Сжатый арт как data:URI. None — если картинки нет или нет Pillow."""
    key = (path, width, quality)
    if key in _art_cache:
        return _art_cache[key]
    full = ROOT / path
    if not full.exists():
        _art_cache[key] = None
        return None
    try:
        from PIL import Image
    except ImportError:
        _art_cache[key] = None
        return None
    im = Image.open(full).convert("RGB")
    if im.width > width:
        im = im.resize((width, max(1, round(im.height * width / im.width))),
                       Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True)
    uri = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    _art_cache[key] = uri
    return uri


def art_block(path):
    """<img> для вставки в описание. Пустая строка — если арта нет."""
    if args.no_art or not path:
        return ""
    uri = art_data_uri(path, args.width, args.quality)
    if not uri:
        return ""
    # Настоящий элемент, не экранированный текст: описание выводится
    # через .html(), и «&lt;img&gt;» отрисовалось бы как текст.
    return (f'<img src="{uri}" alt="" '
            f'style="max-width:100%; border-radius:6px; margin-bottom:6px;"/>')


def cover_png(paths, cols=2, cell=(420, 300)):
    """Обложка библиотеки: коллаж из артов, base64 PNG."""
    try:
        from PIL import Image
    except ImportError:
        return None
    paths = [p for p in paths if (ROOT / p).exists()]
    if not paths:
        return None
    rows = (len(paths) + cols - 1) // cols
    sheet = Image.new("RGB", (cell[0] * cols, cell[1] * rows), (18, 18, 22))
    for i, p in enumerate(paths):
        im = Image.open(ROOT / p).convert("RGB")
        im.thumbnail(cell, Image.LANCZOS)
        x = (i % cols) * cell[0] + (cell[0] - im.width) // 2
        y = (i // cols) * cell[1] + (cell[1] - im.height) // 2
        sheet.paste(im, (x, y))
    buf = io.BytesIO()
    sheet.save(buf, "PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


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
def build_equipment():
    art_map = (load_yaml("art_map") or {}).get("weapons") or {}

    weapons = load_yaml("weapons")["weapons"]
    armor = load_yaml("armor")["armor"]

    # Тёзки: «Бронеочки» четырёх поколений неразличимы в списке, если
    # не приписать ТУ. Считаем заранее, кому приписывать.
    seen = {}
    for a in armor:
        seen[a.get("name")] = seen.get(a.get("name"), 0) + 1

    blocks, counts = [], {}

    # --- оружие
    order = list(dict.fromkeys([w.get("class") for w in weapons]))
    kids_all = []
    for cls in order:
        group = sorted([w for w in weapons if w.get("class") == cls],
                       key=lambda x: x.get("name", ""))
        kids = []
        for w in group:
            xml = GEAR.render_weapon(w)
            extra = []
            if w.get("cartridge"):
                extra.append(str(w["cartridge"]))
            elif w.get("caliber_mm"):
                extra.append(f"{w['caliber_mm']} мм")
            if w.get("dmg"):
                extra.append(str(w["dmg"]))
            xml = set_notes(xml, notes_line(w.get("tl"), w.get("cost"),
                                            w.get("weight"), w.get("lc"), extra))
            desc = art_block(art_map.get(w["id"])) + esc(" · ".join(
                x for x in (w.get("name"),
                            FAMILY_RU.get(w.get("family"), w.get("family")),
                            GEAR.CLASS_RU.get(w.get("class"), w.get("class")),
                            f"ствол {w['barrel']}" if w.get("barrel") else None)
                if x))
            old = keep_text(xml)
            if old:
                desc += "<br/>" + old
            xml = set_description(xml, desc, "</equipment>")
            kids.append(xml)
        kids_all += GEAR.container(GEAR.CLASS_RU.get(cls, cls or "Прочее"),
                                   f"{len(group)} шт.", kids)
    blocks += GEAR.container("Оружие", f"{len(weapons)} шт.", kids_all)
    counts["оружие"] = len(weapons)

    # --- броня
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
                                           if a.get("dr_reduced") else ""))
            xml = set_notes(xml, notes_line(a.get("tl"), a.get("cost"),
                                            a.get("weight"), a.get("lc"), extra))
            # Тёзке приписываем ТУ прямо в название, иначе в списке будет
            # четыре одинаковых строки подряд.
            if seen.get(a.get("name"), 0) > 1 and a.get("tl"):
                xml = xml.replace(f"<description>{GEAR.esc(a['name'])}</description>",
                                  f"<description>{GEAR.esc(a['name'])} (ТУ{a['tl']})</description>", 1)
            kids.append(xml)
        kids_all += GEAR.container(TABLE_RU.get(t, t or "Прочее"),
                                   f"{len(group)} шт.", kids)
    blocks += GEAR.container("Броня", f"{len(armor)} шт.", kids_all)
    counts["броня"] = len(armor)

    # --- гранаты и обвесы: берём готовые сборки целиком
    for title, builder, key in (("Гранаты", GEAR.build_grenades, "гранаты"),
                                ("Обвесы", GEAR.build_attachments, "обвесы")):
        made = builder()
        # build_grenades отдаёт (текст, собрано, пропущено) — берём текст.
        body = unify_block(section(made[0] if isinstance(made, tuple) else made,
                                   "equipment_list"))
        n = len(re.findall(r"<equipment\b(?![^>]*_container)", body))
        blocks += GEAR.container(title, f"{n} шт.", [body])
        counts[key] = n

    return blocks, counts


def section(text, tag):
    m = re.search(rf"<{tag}>\n?(.*)\n?</{tag}>", text, re.S)
    if not m:
        sys.exit(f"в выводе генератора нет секции <{tag}>")
    return m.group(1).strip("\n")


# ──────────────────────────────────────────────────────────── импланты
def build_implants():
    body = section(LIB.build(load=True), "advantage_list")
    data = load_yaml("implants")
    by_id = {x["id"]: x for x in data["implants"]}

    # Единая заметка вместо той, что ставит render_gmentor_lib.
    def fix(m):
        block = m.group(0)
        name = re.search(r"<name>(.*?)</name>", block, re.S)
        if not name:
            return block
        imp = next((x for x in by_id.values()
                    if (x.get("name_ru") or x.get("name") or x["id"]) == name.group(1)), None)
        if not imp:
            return block
        extra = []
        surg = (imp.get("surgery") or {}).get("level")
        if surg:
            extra.append(f"{LIB.SURGERY_RU.get(surg, surg)} операция")
        if isinstance(imp.get("points"), (int, float)):
            extra.append(f"Нагрузка {imp['points']}")
        if imp.get("category"):
            extra.append(str(imp["category"]))
        if imp.get("biomod"):
            extra.append("биотех")
        line = notes_line(imp.get("tl"), imp.get("cost_total") or imp.get("cost"),
                          None, imp.get("lc"), extra)
        return NOTES_RE.sub(lambda _: f"<notes>{esc(line)}</notes>", block, count=1)

    body = re.sub(r'<advantage_container open="no" type="meta trait">.*?</advantage_container>',
                  fix, body, flags=re.S)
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


OUTDIR.mkdir(parents=True, exist_ok=True)

# --- библиотека 1: импланты
adv, n_imp = build_implants()
name, notes, portrait = gm_profile()
if not name:
    name = "Хоумбрю и родные импланты для GURPS ULTRA-TECH"
    notes = 'Коллекция имплантов написанных для киберпанк мира ТУ 9-10 "Час до Полуночи".'
    portrait = None
target = OUTDIR / "biblioteka-implanty.xml"
target.write_text(library(name, notes, portrait, advantages="\n" + adv + "\n"),
                  encoding="utf-8")
print(f"{target.relative_to(ROOT)}: {n_imp} имплантов, "
      f"{target.stat().st_size/1048576:.1f} МБ")

# --- библиотека 2: снаряжение
blocks, counts = build_equipment()
art_map = (load_yaml("art_map") or {}).get("weapons") or {}
cover = None if args.no_art else cover_png(
    [art_map.get("armaham-exxtreme-15mm"), art_map.get("armaham-ultrasaw-8mm"),
     art_map.get("aesir-brazilla-12mm"), art_map.get("ak-2047-flatline-8mm")])
gear_note = ", ".join(f"{k} {v}" for k, v in counts.items())
target = OUTDIR / "biblioteka-snaryazhenie.xml"
target.write_text(
    library("Снаряжение «Час до Полуночи»",
            f"Оружие, броня, гранаты и обвесы кампании ТУ9-11. {gear_note}. "
            f"Собрано из данные/*.yaml.",
            cover, equipment="\n" + "\n".join(blocks) + "\n"),
    encoding="utf-8")
print(f"{target.relative_to(ROOT)}: {gear_note}, "
      f"{target.stat().st_size/1048576:.1f} МБ")
