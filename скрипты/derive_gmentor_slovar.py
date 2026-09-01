#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает словарь Ментора: как площадка называет черты и умения.

    python скрипты/derive_gmentor_slovar.py
    python скрипты/derive_gmentor_slovar.py --stdout

## Зачем

У Ментора две штатные библиотеки, из которых состоит почти любой лист:
«Mentor: Advantages & Disadvantages» и «Mentor: Skills». Обе открыты
и лежат по адресам

    https://gmentor.ru/chars/00000000000000000000000000000001
    https://gmentor.ru/chars/00000000000000000000000000000002

(в адресе редактора `editor.phtml?v=…` тот же код записан задом наперёд —
движок разворачивает строку функцией `reverseString`).

Там 732 записи черт (653 настоящих и 79 палитр-модификаторов вроде
Доступности и Смягчения), 627 умений и 70 техник. У КАЖДОЙ записи стоят русское
название, книжная цена и ссылка на страницу Basic Set. Это и есть
именослов площадки: если наша выгрузка называет черту иначе, чем
библиотека, на листе она встанет отдельной строкой рядом с той же
чертой из штатного набора.

## Почему словарь, а не разовая сверка

Имя черты в выгрузке — не украшение. По `<default><name>` лист ищет
умение для броска (решение 0058), по имени черты сходятся наша
библиотека и штатная. Значит именослов нужен машине, а не только глазам,
и жить он должен в `данные/`, а не в голове.

Книжные цены отсюда НЕ подменяют `данные/traits.yaml`: там своя проверка
по `аудит/books_index/`. Словарь — второе независимое мнение, и разбор
расхождений живёт в `скрипты/audit_gmentor_slovar.py`.

## Что на выходе

`данные/gmentor_slovar.yaml`:

    traits      имя английское -> русское, цена, ссылка, тип, сколько
                модификаторов лежит в палитре
    skills      имя английское -> русское, сложность, ссылка, дефолты
    techniques  то же для техник
    skills_ru   русское имя (строчными) -> английское, для обратного
                разбора; неоднозначные русские имена сюда не попадают
                и перечислены в meta.collisions
"""
import re
import sys
import html
import argparse
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
SRC_ADV = ROOT / "справка" / "gmentor" / "obrazcy" / "mentor-preimushchestva.xml"
SRC_SKL = ROOT / "справка" / "gmentor" / "obrazcy" / "mentor-umeniya.xml"
OUT = ROOT / "данные" / "gmentor_slovar.yaml"

ap = argparse.ArgumentParser(add_help=True)
ap.add_argument("--stdout", action="store_true", help="печатать, а не писать файл")
args = ap.parse_args()


def clean(x):
    # Сущности разворачиваем сразу: в словаре живёт настоящий текст,
    # а экранирует его выгрузка. Иначе «Acute Taste &amp; Smell»
    # проходит экранирование дважды и выходит «&amp;amp;».
    return html.unescape(re.sub(r"\s+", " ", x or "").strip())


def tag(block, name):
    got = re.search(r"<%s>(.*?)</%s>" % (name, name), block, re.S)
    return clean(got.group(1)) if got else ""


def stem(name):
    """«Obscure (@Sense@)» -> «Obscure»; «Striker, Cutting (@Body Part@)»
    -> «Striker, Cutting». Ментор помечает подстановки собаками, и по
    голому имени черту иначе не найти."""
    out = re.sub(r"\s*\(@[^)]*@\)", "", name)
    out = re.sub(r"@[^@]*@!?", "", out)
    return clean(out.strip(" ,"))


def blocks(text, kind):
    """Верхнеуровневые записи вместе с их атрибутами.

    У записи бывают `modifier="yes"`, `limit="3"`, `color="8"` — по одному
    голому `version="2"` треть библиотеки проходит мимо.
    """
    rx = re.compile(r'<%s\b([^>]*)>(.*?)</%s>' % (kind, kind), re.S)
    return [(m.group(1), m.group(2)) for m in rx.finditer(text)]


# Вложенные блоки несут собственные <name> и <reference>: у модификатора
# своя ссылка на страницу, у дефолта — имя чужого умения. Верхний уровень
# читаем только после того, как вложенное вырезано.
NESTED = re.compile(r"<(modifier|default|prereq_list|melee_weapon|ranged_weapon)\b.*?"
                    r"</\1>", re.S)


def top(block):
    return NESTED.sub("", block)


def read_defaults(block):
    """Дефолты в короткую строку: «DX-6», «Mathematics (Statistics)-5»."""
    out = []
    for raw in re.findall(r"<default>(.*?)</default>", block, re.S):
        typ = tag(raw, "type")
        mod = tag(raw, "modifier")
        base = tag(raw, "name") if typ == "Skill" else typ
        spec = tag(raw, "specialization")
        if spec:
            base += f" ({spec})"
        if not base:
            continue
        try:
            n = int(mod)
        except ValueError:
            n = 0
        out.append(f"{base}{n:+d}" if n else base)
    return out


def parse_traits():
    text = SRC_ADV.read_text(encoding="utf-8", errors="replace")
    traits = {}
    for attrs, raw in blocks(text, "advantage"):
        block = top(raw)
        name = tag(block, "name")
        if not name:
            continue
        item = {"ru": tag(block, "name-loc")}
        if 'modifier="yes"' in attrs:
            # не черта, а палитра: запись существует ради своего набора
            # модификаторов, который игрок вешает на другие черты
            item["palette_only"] = True
        base = re.search(r"<base_points>(-?\d+)</base_points>", block)
        per = re.search(r"<points_per_level>(-?\d+)</points_per_level>", block)
        if base:
            item["base_points"] = int(base.group(1))
        if per:
            item["points_per_level"] = int(per.group(1))
        for key in ("reference", "type"):
            if tag(block, key):
                item[key] = tag(block, key)
        cats = re.findall(r"<category>(.*?)</category>", block, re.S)
        if cats:
            item["categories"] = [clean(c) for c in cats]
        # Только настоящие модификаторы черты. Внутри <default> тоже
        # лежит <modifier> — это сдвиг дефолта умения, и от него
        # у Ударника получалось два модификатора вместо нуля.
        item["modifiers"] = len(re.findall(r"<modifier version=", raw))
        if stem(name) != name:
            item["stem"] = stem(name)
        traits[name] = item
    return traits


def parse_skills(kind):
    text = SRC_SKL.read_text(encoding="utf-8", errors="replace")
    out = {}
    for _attrs, raw in blocks(text, kind):
        block = top(raw)
        name = tag(block, "name")
        if not name:
            continue
        # Специализация лежит отдельным тегом, а не в имени: сорок пять
        # записей «Mechanic» различаются только ею.
        spec = tag(block, "specialization")
        defs = read_defaults(raw)
        if not spec and kind == "technique" and defs:
            # Техника различается не специализацией, а умением, от которого
            # считается: «Финт» лежит семь раз — по разу на каждое умение.
            spec = re.sub(r"[-+]\d+$", "", defs[0])
        key = f"{name} ({spec})" if spec else name
        item = {"ru": tag(block, "name-loc"),
                "difficulty": tag(block, "difficulty")}
        if spec:
            item["skill"] = name
            item["specialization"] = spec
        if tag(block, "reference"):
            item["reference"] = tag(block, "reference")
        if re.search(r"<tech_level\b", block):
            item["tl"] = True
        cats = re.findall(r"<category>(.*?)</category>", block, re.S)
        if cats:
            item["categories"] = [clean(c) for c in cats]
        if defs:
            item["defaults"] = defs
        if stem(key) != key:
            item["stem"] = stem(key)
        out[key] = item
    return out


def ru_index(*tables):
    """Русское имя -> английское. Тёзок выбрасываем: «Кнут» носят
    и Whip, и (в начале строки) Monowire Whip, и угадывать нельзя."""
    seen, collisions = {}, {}
    for table in tables:
        for en, item in table.items():
            ru = (item.get("ru") or "").lower()
            if not ru:
                continue
            if ru in seen and seen[ru] != en:
                collisions.setdefault(ru, {seen[ru]}).add(en)
            else:
                seen[ru] = en
    for ru in collisions:
        seen.pop(ru, None)
    return seen, {k: sorted(v) for k, v in collisions.items()}


def main():
    for src in (SRC_ADV, SRC_SKL):
        if not src.exists():
            sys.exit(f"нет источника {src} — скачай библиотеку Ментора рядом")

    traits = parse_traits()
    skills = parse_skills("skill")
    techniques = parse_skills("technique")
    index, collisions = ru_index(skills, techniques)

    doc = {
        "meta": {
            "sources": [
                "справка/gmentor/obrazcy/mentor-preimushchestva.xml"
                "  (gmentor.ru/chars/…0001)",
                "справка/gmentor/obrazcy/mentor-umeniya.xml"
                "  (gmentor.ru/chars/…0002)",
            ],
            "note": (
                "Именослов Ментора: как площадка называет черты и умения.\n"
                "Вынут из двух ШТАТНЫХ библиотек сайта, а не составлен нами.\n\n"
                "СГЕНЕРИРОВАНО скриптом скрипты/derive_gmentor_slovar.py.\n"
                "Руками не править — правится источник и пересобирается.\n\n"
                "Цены здесь — мнение библиотеки. Наш источник истины по\n"
                "ценам остаётся данные/traits.yaml со ссылками на книгу;\n"
                "расхождения разбирает скрипты/audit_gmentor_slovar.py.\n"),
            "traits": len(traits),
            "skills": len(skills),
            "techniques": len(techniques),
            "collisions": collisions,
        },
        "traits": traits,
        "skills": skills,
        "techniques": techniques,
        "skills_ru": index,
    }
    text = yaml.dump(doc, allow_unicode=True, sort_keys=False, width=100)
    if args.stdout:
        sys.stdout.write(text)
        return
    OUT.write_text(text, encoding="utf-8")
    print(f"черт: {len(traits)}, умений: {len(skills)}, "
          f"техник: {len(techniques)}, тёзок: {len(collisions)} "
          f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
