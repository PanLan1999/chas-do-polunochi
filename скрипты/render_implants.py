#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генерирует таблицы имплантов из данные/implants.yaml.

    python скрипты/render_implants.py            # каталог/хром/00-tablicy.md
    python скрипты/render_implants.py --part arms --stdout

Таблицы собираются в один файл `каталог/хром/00-tablicy.md`, по разделу
на часть тела. Проза шестнадцати авторских файлов при этом не трогается:
в неё таблицы можно будет вставить маркерами позже, когда автор скажет,
куда именно.

## Две цены, и это не украшение

Ultra-Tech стр. 207 разделяет цену изделия и счёт клиники за операцию:
простая $100, малая $1 000, серьёзная $10 000, радикальная $100 000.
В прозе каталога вторая цена не учтена нигде, а она часто больше первой:
«Усиленный скелет» за $50 000 обходится в $150 000. Поэтому в таблице
три денежных столбца — изделие, установка, итого.

## Колонка «Очки»

Это не цена в очках персонажа: импланты покупаются за деньги
(решение 0001). Это вклад в киберпсихоз, и потому она стоит рядом
с ценой, а не вместо неё.
"""
import sys, argparse, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = yaml.safe_load((ROOT / "данные" / "implants.yaml").read_text(encoding="utf-8"))
OUT = ROOT / "каталог" / "хром" / "00-tablicy.md"

IMPLANTS = DATA.get("implants") or []
META = DATA.get("meta") or {}
PARTS = META.get("parts") or {}
FEES = META.get("surgery_fees") or {}

SURGERY_RU = {"simple": "простая", "minor": "малая",
              "major": "серьёзная", "radical": "радикальная"}

ap = argparse.ArgumentParser()
ap.add_argument("--part", default="", help="только одна часть тела")
ap.add_argument("--stdout", action="store_true", help="напечатать, не записывая")
a = ap.parse_args()


def money(v):
    return f"${v:,.0f}".replace(",", " ") if isinstance(v, (int, float)) else "—"


def surgery(im):
    s = im.get("surgery") or {}
    if not s:
        return "—"
    ru = SURGERY_RU.get(s.get("level"), s.get("level") or "—")
    n = s.get("count") or 1
    return f"{ru}{'' if n == 1 else f' x{n}'}"


def install(im):
    """Счёт клиники. Считается из типа операции, если не проставлен."""
    if im.get("install") is not None:
        return im["install"]
    s = im.get("surgery") or {}
    fee = FEES.get(s.get("level"))
    return fee * (s.get("count") or 1) if fee else None


def total(im):
    c, ins = im.get("cost"), install(im)
    if isinstance(c, (int, float)) and isinstance(ins, (int, float)):
        return c + ins
    return c if isinstance(c, (int, float)) else None


def table(rows):
    head = ["ТУ", "Имплант", "Очки", "Изделие", "Установка", "Итого",
            "Операция", "LC"]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for im in rows:
        name = im.get("name_ru") or im.get("name") or im.get("id")
        if im.get("needs_review"):
            name += " ⚠"
        if im.get("drafted"):
            name += " ✎"
        out.append("| " + " | ".join([
            str(im.get("tl") or "—"),
            str(name),
            ("перем." if im.get("variable")
             else "—" if im.get("points") is None else str(im["points"])),
            money(im.get("cost")),
            money(install(im)),
            money(total(im)),
            surgery(im),
            str(im.get("lc") or "—"),
        ]) + " |")
    return "\n".join(out)


def main():
    parts = [a.part] if a.part else list(PARTS) or sorted(
        {im.get("part") for im in IMPLANTS if im.get("part")})

    L = ["<!-- СГЕНЕРИРОВАНО скриптом скрипты/render_implants.py — "
         "руками не править. -->", "",
         "# Хром: сводные таблицы", "",
         "Цифры живут в `данные/implants.yaml`. Проза — в файлах рядом.", "",
         "**Цен две.** «Изделие» — цена самого импланта. «Установка» — счёт",
         "клиники за операцию (Ultra-Tech стр. 207): простая "
         f"{money(FEES.get('simple'))}, малая {money(FEES.get('minor'))}, "
         f"серьёзная {money(FEES.get('major'))},",
         f"радикальная {money(FEES.get('radical'))}. Платится и то, и другое.", "",
         "Значок ⚠ — запись перенесена из прозы машинально и не сверена: "
         "в ней",
         "не хватает поля либо не сходится арифметика. См. `решения/0022`.", "",
         "Значок ✎ — статблок собран нами, а не автором: в прозе его нет "
         "и не было.",
         "Числа проверены по книге, но выбор уровней и цены наш. "
         "См. `решения/0047`.", "",
         "В графе очков «перем.» — статистика переменная, книга сама не даёт "
         "числа:",
         "оно считается на листе персонажа по правилу из `variable_rule`. "
         "См. `решения/0047`.", ""]

    shown = 0
    for p in parts:
        # Рубрики (решение 0047) в таблицу цен не идут: это вводные абзацы
        # семейства, у них нет ни очков, ни ценника, и строка из одних
        # прочерков только мешает читать.
        rows = [im for im in IMPLANTS
                if im.get("part") == p and im.get("kind") != "rubric"]
        if not rows:
            continue
        rows.sort(key=lambda im: (im.get("tl") or 0,
                                  str(im.get("name_ru") or im.get("name"))))
        shown += len(rows)
        L += [f"## {PARTS.get(p, p)}", "", table(rows), ""]

    text = "\n".join(L)
    if a.stdout:
        print(text)
        return
    OUT.write_text(text, encoding="utf-8")
    print(f"частей тела: {len(parts)}, имплантов в таблицах: {shown} "
          f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
