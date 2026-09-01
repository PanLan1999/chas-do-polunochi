#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генерирует таблицы брони из данные/armor.yaml.

    python скрипты/render_armor.py

Каждая таблица вставляется между своими маркерами:

    <!-- ARMOR:ballistic -->
    <!-- ARMOR:END -->

Ключ — таблица, как в YAML. Проза между таблицами не трогается.
Руками таблицы не править — перезапишутся.

Столбец «Питание» появляется только там, где он есть у книги: у
герметичных доспехов, костюмов и экзоскелетов. Столбец «Место» дан
по-русски, а не тремя буквами: место попадания — это половина смысла
брони, и читать его должно быть можно без словаря.
"""
import sys, re, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = yaml.safe_load((ROOT / "данные" / "armor.yaml").read_text(encoding="utf-8"))
TARGET = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "правила/05-bronya.md")

A = DATA["armor"]
SPLIT = DATA["split_dr"]

RU_LOC = {
    "all": "всё тело", "body": "корпус", "limbs": "конечности",
    "torso": "торс", "groin": "пах", "arms": "руки", "legs": "ноги",
    "feet": "ступни", "hands": "кисти", "head": "голова", "skull": "череп",
    "face": "лицо", "eyes": "глаза", "neck": "шея", "vitals": "жизненно важное",
}


def money(v):
    return f"${v:,.0f}".replace(",", " ")


def dr(a):
    s = str(a["dr"])
    if a.get("dr_reduced") is not None:
        s += f"/{a['dr_reduced']}"
    if a.get("flexible"):
        s += "\\*"
    return ("+" + s) if a.get("addon") else s


def weight(a):
    w = a["weight"]
    return "пренебр." if not w else f"{w:g}"


def table(rows):
    has_power = any(r.get("power") for r in rows)
    head = ["ТУ", "Броня", "Место", "DR", "Вес", "Цена"]
    if has_power:
        head.append("Питание")
    head.append("LC")
    out = ["| " + " | ".join(head) + " |",
           "|" + "---|" * len(head)]
    for a in rows:
        name = a["name"]
        if a.get("addon"):
            # Довеска всегда стоит сразу под своей базой, поэтому «к чему»
            # в имени не нужно — оно только раздувает столбец.
            name = "└ " + name.lower()
        if a.get("superscience"):
            name += " ^"
        cells = [str(a["tl"]), name,
                 ", ".join(RU_LOC.get(x, x) for x in a["location"]),
                 dr(a), weight(a), money(a["cost"])]
        if has_power:
            cells.append(a.get("power") or "—")
        cells.append(str(a["lc"]))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def note(key):
    s = SPLIT.get(key) or {}
    full, red = s.get("full_dr_against"), s.get("reduced_dr_against")
    extra = str(s.get("note") or "").strip()
    flat = full in (None, "—") and red in (None, "—")
    if flat:
        line = f"Раздельного DR нет. Ultra-Tech стр. {s.get('page')}."
        # «жёсткая броня, раздельного DR нет» — то же самое своими словами
        if "раздельного DR нет" in extra:
            extra = ""
    else:
        line = (f"**Полный DR:** {full}. **Пониженный DR:** {red}. "
                f"Ultra-Tech стр. {s.get('page')}.")
    if extra:
        line += " " + extra[0].upper() + extra[1:] + "."
    return line


BLOCK = re.compile(r"<!-- ARMOR:([a-z_]+) -->.*?<!-- ARMOR:END -->", re.S)


def repl(m):
    key = m.group(1)
    rows = [a for a in A if a["table"] == key]
    if not rows:
        return (f"<!-- ARMOR:{key} -->\n"
                f"*(в данные/armor.yaml нет записей таблицы {key})*\n"
                f"<!-- ARMOR:END -->")
    body = note(key) + "\n\n" + table(rows)
    return f"<!-- ARMOR:{key} -->\n{body}\n<!-- ARMOR:END -->"


def main():
    if not TARGET.exists():
        sys.exit(f"нет файла {TARGET}")
    src = TARGET.read_text(encoding="utf-8")
    if not BLOCK.search(src):
        sys.exit(f"в {TARGET} нет ни одного маркера <!-- ARMOR:таблица -->")
    out, n = BLOCK.subn(repl, src)
    TARGET.write_text(out, encoding="utf-8")
    print(f"таблиц собрано: {n}, записей: {len(A)} -> {TARGET.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
