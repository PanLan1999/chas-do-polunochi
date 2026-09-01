#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Русские имена имплантов из эталонной библиотеки Ментора.

    python скрипты/derive_gmentor_imena_implantov.py            # показать разбор
    python скрипты/derive_gmentor_imena_implantov.py --yaml      # выгрузить предложения

## Зачем

По решению 0061 у контейнера мета-черты `<name-loc>` быть не должно:
лист печатает эту подпись крупно справа, где она налезает на имя. Значит
русское имя обязано стоять прямо в `<name>`, а английское уходит первой
строкой описания. Рендер это умеет — он берёт `name_ru`. Беда в том, что
`name_ru` заполнен у меньшинства записей, и на листе половина каталога
показывается по-английски, хотя рядом лежит собственная библиотека
Ментора, где те же книжные импланты уже названы по-русски.

Этот скрипт сопоставляет наши импланты с
`справка/gmentor/obrazcy/biblioteka-cybernetics-69.xml` и предлагает
имена оттуда. Сам YAML он НЕ правит: выдаёт предложения со счётом,
править — руками или отдельной операцией. Ошибиться тут легко, а
неверное имя на листе выглядит как чужой имплант.

## Как сопоставляет

Ссылка `<reference>` ключом быть не может: она постраничная, у 69
контейнеров всего 11 разных ссылок — на UT211 висит и «Когти
кибернетические», и половина связи. Поэтому ключ составной:

    цена совпала            +3
    ТУ совпал               +1
    КЛ совпал               +1
    доля общих черт      0..+4   (Жаккар по английским именам черт)

Порог доверия — TRUST. Ниже него предложение помечается «?» и в
выгрузку не идёт: там начинаются пары вроде «Руки гориллы ->
Усиленный скелет», совпавшие по цене и ни по чему больше.
"""
import argparse
import io
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
ETALON = ROOT / "справка" / "gmentor" / "obrazcy" / "biblioteka-cybernetics-69.xml"
IMPL = ROOT / "данные" / "implants.yaml"
TRAITS = ROOT / "данные" / "traits.yaml"
OUT = ROOT / "данные" / "gmentor_imena_implantov.yaml"

TRUST = 6.3


def tag(chunk, name):
    m = re.search(rf"<{name}>(.*?)</{name}>", chunk, re.S)
    return m.group(1).strip() if m else ""


def read_etalon():
    """Контейнеры мета-черт эталона: имя, заметка, ссылка, состав."""
    text = ETALON.read_text(encoding="utf-8")
    chunks = re.split(r'(?=<advantage_container[^>]*type="meta trait")', text)
    out = []
    for chunk in chunks[1:]:
        notes = tag(chunk, "notes")
        tl = re.search(r"TL(\d+)", notes)
        cost = re.search(r"\$([\d,]+)", notes)
        lc = re.search(r"LC(\d)", notes)
        out.append({
            "name": tag(chunk, "name"),
            "notes": notes,
            "reference": tag(chunk, "reference"),
            "traits": [t.strip() for t in re.findall(
                r'<advantage version="2">\s*<name>(.*?)</name>', chunk, re.S)],
            "tl": int(tl.group(1)) if tl else None,
            "cost": int(cost.group(1).replace(",", "")) if cost else None,
            "lc": int(lc.group(1)) if lc else None,
        })
    return out


def norm(s):
    """Имя черты до сравнимого вида: только буквы, без уточнения в скобках."""
    return re.sub(r"[^a-z]", "", s.split("(")[0].lower())


def score(imp, cand, trait_names):
    mine = {norm(trait_names[t["trait"]]) for t in (imp.get("traits") or [])}
    their = {norm(t) for t in cand["traits"]}
    s = 0.0
    if cand["cost"] is not None and cand["cost"] == imp.get("cost"):
        s += 3
    if cand["tl"] is not None and cand["tl"] == imp.get("tl"):
        s += 1
    if cand["lc"] is not None and cand["lc"] == imp.get("lc"):
        s += 1
    if mine and their:
        s += 4 * len(mine & their) / len(mine | their)
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yaml", action="store_true",
                    help=f"записать предложения (score >= {TRUST}) в "
                         f"данные/{OUT.name}")
    a = ap.parse_args()

    etalon = read_etalon()
    trait_names = {k: v["name"] for k, v in
                   yaml.safe_load(TRAITS.read_text(encoding="utf-8"))["traits"].items()}
    implants = yaml.safe_load(IMPL.read_text(encoding="utf-8"))["implants"]

    rows = []
    for imp in implants:
        if imp.get("kind") == "rubric":
            continue
        best, best_s = None, -1.0
        for cand in etalon:
            s = score(imp, cand, trait_names)
            if s > best_s:
                best, best_s = cand, s
        rows.append((round(best_s, 2), imp, best))

    rows.sort(key=lambda r: -r[0])
    trusted = [r for r in rows if r[0] >= TRUST]

    have = sum(1 for _, i, _ in rows if i.get("name_ru"))
    print(f"имплантов в выгрузке: {len(rows)}; уже с русским именем: {have}; "
          f"без имени: {len(rows) - have}")
    print(f"предложений из эталона (score >= {TRUST}): {len(trusted)}\n")

    for s, imp, cand in rows:
        mark = " " if s >= TRUST else "?"
        cur = imp.get("name_ru") or "—"
        print(f"{mark} {s:5.2f}  {(imp.get('name') or imp['id'])[:34]:36s} "
              f"текущее: {cur[:24]:26s} эталон: {cand['name'][:40]}")

    if a.yaml:
        lines = [
            "# Предложенные русские имена имплантов из эталонной библиотеки",
            "# Ментора (справка/gmentor/obrazcy/biblioteka-cybernetics-69.xml).",
            "#",
            "# Собрано скриптом скрипты/derive_gmentor_imena_implantov.py.",
            "# ЭТО ПРЕДЛОЖЕНИЕ, А НЕ ДАННЫЕ: имя переносится в name_ru файла",
            "# данные/implants.yaml только после того, как на пару посмотрели",
            "# глазами. Сопоставление вероятностное, см. шапку скрипта.",
            "",
            "imena:",
        ]
        for s, imp, cand in trusted:
            lines.append(f"  {imp['id']}:")
            lines.append(f"    predlozheno: {yaml_str(cand['name'])}")
            lines.append(f"    tekuschee: {yaml_str(imp.get('name_ru') or '')}")
            lines.append(f"    angliyskoe: {yaml_str(imp.get('name') or '')}")
            lines.append(f"    score: {s}")
        OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\nзаписано: {OUT.relative_to(ROOT)} ({len(trusted)} записей)")


def yaml_str(s):
    return "'" + s.replace("'", "''") + "'"


if __name__ == "__main__":
    main()
