#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Вынимает палитры модификаторов из общинной библиотеки Ментора.

    python скрипты/derive_gmentor_palettes.py
    python скрипты/derive_gmentor_palettes.py --stdout

## Зачем

Живая библиотека Ментора кладёт в каждую черту ВЕСЬ книжный набор её
улучшений и ограничений — выключенными, — и игрок включает нужное
щелчком в интерфейсе. У Damage Resistance так лежит двадцать один
модификатор: Force Field, Hardened, три варианта Absorption, Reflection,
четыре ступени Bane, Directional, Flexible, Ablative, Semi-Ablative,
четыре ступени Limited и остальные.

Мы клали только те, что применены. Считалось верно, но переключить
в интерфейсе было нечего, и рядом с эталоном наша запись выглядела
обрезанной.

## Почему извлекаем, а не пишем сами

Набор модификаторов у черты — это книга, а не выдумка, и переписывать
его руками значит наживать себе двадцать одну возможность опечататься
на одной только DR. В общинной библиотеке эту работу уже сделали
и сверили с книгой; там же стоят русские подписи и ссылки на страницы.

Берём готовое. Источник лежит рядом с файлом-результатом, так что
проверить любую строку можно глазами.

## Что на выходе

`данные/gmentor_palettes.yaml` — черта (английским книжным именем)
-> список модификаторов. У каждого: имя, тип цены, цена, а где есть —
примечание, `affects`, ссылка и число уровней.

Файл читает `скрипты/render_gmentor_lib.py`. Руками его не правят:
правится источник и пересобирается.
"""
import re
import sys
import argparse
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "справка" / "gmentor" / "obrazcy" / "biblioteka-cybernetics-69.xml"
OUT = ROOT / "данные" / "gmentor_palettes.yaml"

ap = argparse.ArgumentParser(add_help=True)
ap.add_argument("--stdout", action="store_true", help="печатать, а не писать файл")
a = ap.parse_args()

if not SRC.exists():
    sys.exit(f"нет источника {SRC} — положи выгрузку листа Ментора рядом")


def clean(x):
    return re.sub(r"\s+", " ", x or "").strip()


def parse():
    text = SRC.read_text(encoding="utf-8", errors="replace")
    palettes = {}
    for block in re.findall(r'<advantage version="2">(.*?)</advantage>', text, re.S):
        name_tag = re.search(r"<name>(.*?)</name>", block, re.S)
        if not name_tag:
            continue
        trait = clean(name_tag.group(1))
        mods = []
        for raw in re.findall(r"<modifier\b(.*?)</modifier>", block, re.S):
            cost = re.search(r'<cost type="(\w+)">(-?\d+)</cost>', raw)
            name = re.search(r"<name>(.*?)</name>", raw, re.S)
            if not cost or not name:
                continue
            item = {"name": clean(name.group(1)),
                    "cost_type": cost.group(1),
                    "cost": int(cost.group(2))}
            for tag in ("notes", "affects", "reference", "levels"):
                got = re.search(r"<%s>(.*?)</%s>" % (tag, tag), raw, re.S)
                if got and clean(got.group(1)):
                    item[tag] = clean(got.group(1))
            mods.append(item)
        # одна и та же черта встречается у разных имплантов с разной
        # полнотой набора — берём самый полный
        if mods and len(mods) > len(palettes.get(trait, [])):
            palettes[trait] = mods
    return palettes


def main():
    palettes = parse()
    doc = {
        "meta": {
            "source": str(SRC.relative_to(ROOT)).replace("\\", "/"),
            "note": (
                "Палитры модификаторов, ВЫНУТЫЕ из общинной библиотеки Ментора,\n"
                "а не составленные нами: там их уже переписали с книги.\n"
                "У каждой черты лежит весь набор её книжных улучшений\n"
                "и ограничений, выключенными; включается нужное.\n\n"
                "СГЕНЕРИРОВАНО скриптом скрипты/derive_gmentor_palettes.py.\n"
                "Руками не править — правится источник и пересобирается.\n"),
            "traits": len(palettes),
            "modifiers": sum(len(v) for v in palettes.values()),
        },
        "palettes": palettes,
    }
    text = yaml.dump(doc, allow_unicode=True, sort_keys=False, width=100)
    if a.stdout:
        sys.stdout.write(text)
        return
    OUT.write_text(text, encoding="utf-8")
    print(f"черт с палитрой: {len(palettes)}, "
          f"модификаторов: {doc['meta']['modifiers']} -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
