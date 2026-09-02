#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает `каталог/компьютеры.md` из данные/computers.yaml.

    python скрипты/render_computers.py
    python скрипты/render_computers.py --stdout

Таблица сборок плюс книжные кирпичи, из которых они складываются.
Ни одной цифры в файле не написано руками: всё считает
`скрипты/computers.py` по правилам Ultra-Tech стр. 22-23.
"""
import sys, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import computers as C

OUTFILE = ROOT / "каталог" / "компьютеры.md"

RAZDELY = [("implant", "Компьютеры-импланты"),
           ("deck_implant", "Кибердеки-импланты"),
           ("deck", "Кибердеки носимые")]


def razdel_of(st):
    shell = st["shell"]
    if shell.get("cyberdeck"):
        return "deck_implant" if shell.get("implant") else "deck"
    return "implant"


def build():
    comp = C.data()
    meta = comp["meta"]
    tl = meta["campaign_tl"]
    L = []
    add = L.append

    add("<!-- СГЕНЕРИРОВАНО скриптом скрипты/render_computers.py — "
        "руками не править. -->")
    add("")
    add("# Компьютеры и компьютеры-импланты")
    add("")
    add("Кирпичи живут в `данные/computers.yaml`. Сложность, цену, вес и КЛ")
    add("считает скрипт по правилам Ultra-Tech стр. 22-23 — в данных их нет.")
    add("")
    add(f"**Цены и Сложность даны на ТУ{tl}**, кроме книжных примеров: они")
    add("посчитаны на ТУ9, как напечатаны в источнике. На ТУ10 любая модель")
    add("получает **+2 Сложности** (Ultra-Tech стр. 22), а цена железа")
    add("остаётся прежней — с ТУ дешевеет только софт.")
    add("")
    add("**Цен всегда две.** Изделие — здесь. Операция — счёт клиники")
    add("(Ultra-Tech стр. 207): простая $100, малая $1 000, серьёзная $10 000.")
    add("Платится и то, и другое.")
    add("")

    for key, title in RAZDELY:
        group = [b for b in comp["builds"]
                 if razdel_of(C.build_stats(b, comp)) == key]
        if not group:
            continue
        add(f"## {title}")
        add("")
        add("| Сборка | Модель и опции | ТУ | Сл. | Программ разом | Вес | КЛ | Цена | Очки |")
        add("|---|---|---|---|---|---|---|---|---|")
        for b in group:
            st = C.build_stats(b, comp)
            opts = ", ".join(o["name_en"] for o in st["options"]) or "—"
            mark = " ⌘" if b.get("book_example") else (" ✎" if b.get("homerule") else "")
            add(f"| **{b['name']}**{mark} | {st['model']['name_en']} + {opts} | "
                f"{st['tl']} | {st['complexity']} | "
                f"{C.slots_str(st['slots'][:3])} | {st['weight']:g} фн | "
                f"{st['lc']} | {C.money(st['total_cost'])} | "
                f"{st['points'] or '—'} |")
        add("")
        for b in group:
            st = C.build_stats(b, comp)
            if not b.get("note"):
                continue
            add(f"**{b['name']}.** " + " ".join(b["note"].split()))
            if b.get("homerule"):
                add("")
                add("*ХОУМРУЛ:* " + " ".join((b.get("why") or "").split()))
            if b.get("book_cost_note"):
                add("")
                add("*По книге:* " + C.money(b["book_cost"]) + ". "
                    + " ".join(b["book_cost_note"].split()))
            add("")

    add("Значок ⌘ — сборка напечатана в книге дословно. Значок ✎ — наше")
    add("отступление от книжного статблока, объяснение под таблицей.")
    add("")

    # ---------------------------------------------------------- кирпичи
    add("## Модели (Ultra-Tech стр. 22)")
    add("")
    add("| Модель | Сл. на ТУ9 | Сл. на ТУ10 | Хранилище ТУ9 | Вес | Цена | КЛ |")
    add("|---|---|---|---|---|---|---|")
    for key, m in comp["models"].items():
        add(f"| {m['name']} ({m['name_en']}) | {m['complexity']} | "
            f"{m['complexity'] + 2} | {m['storage_tb']:g} ТБ | "
            f"{m['weight']:g} фн | {C.money(m['cost'])} | {m['lc']} |")
    add("")

    add("## Опции железа (Ultra-Tech стр. 23)")
    add("")
    add("Каждую можно взять только один раз. Множители цены и веса")
    add("перемножаются, модификаторы Сложности и КЛ складываются;")
    add("КЛ не опускается ниже нуля.")
    add("")
    add("| Опция | Сложность | Цена | Вес | Прочее |")
    add("|---|---|---|---|---|")
    for key, o in comp["options"].items():
        cm = o.get("cost_mult", 1)
        cost = "×20" if cm == 20 else (f"×{cm:g}" if cm >= 1 else f"÷{1/cm:g}")
        wm = o.get("weight_mult", 1)
        weight = "—" if wm == 1 else (f"×{wm:g}" if wm > 1 else f"÷{1/wm:g}")
        c = o.get("complexity", 0)
        extra = []
        if o.get("slots_mult"):
            extra.append(f"программ ×{o['slots_mult']:g}")
        if o.get("lc"):
            extra.append(f"КЛ {o['lc']:+d}")
        if o.get("storage_div"):
            extra.append(f"хранилище ÷{o['storage_div']:g}")
        if o.get("excludes"):
            extra.append("не с " + ", ".join(o["excludes"]))
        add(f"| {o['name']} ({o['name_en']}) | {c:+d} |".replace("| +0 |", "| — |")
            + f" {cost} | {weight} | {'; '.join(extra) or '—'} |")
    add("")
    for key, o in comp["options"].items():
        if o.get("note"):
            add(f"**{o['name']}.** " + " ".join(o["note"].split()))
            add("")

    add("## Сколько программ помещается")
    add("")
    add(f"{meta['slots_base']} программы своей Сложности, 20 на уровень ниже,")
    add("200 на два ниже и так далее (Basic Set стр. 472). Опция High-Capacity")
    add("умножает всё это на полтора: три программы своей Сложности вместо двух.")
    add("Нагрузку можно мешать — одна программа своей Сложности плюс десять")
    add("на уровень ниже занимают ровно столько же, сколько две своей.")
    add("")
    add("У кибердеки ВР **не занимает слота**: она зашита в железо отдельной")
    add("подсистемой, и за это цена железа ×1.25 (Pyramid: Cyberpunk стр. 6).")
    add("У обычного компьютера ВР — обычная программа и слот ест.")
    add("")
    add("Отдельная оговорка к компьютеру-импланту, Ultra-Tech стр. 215:")
    add("«несколько программ теоретически можно запустить разом, но")
    add("сосредоточиться пользователь может только на одной». Это не то же,")
    add("что правило нетрана (−1 к броскам за каждую программу сверх первой")
    add("в раунде, Pyramid: Cyberpunk стр. 11) — статья писалась под кибердеку.")
    add("Как их свести, решает ГМ; решение 0091 оставляет вопрос открытым.")
    add("")
    add("Библиотека для Ментора — `скрипты/render_gmentor_computers.py`,")
    add("проверка арифметики по книжным ценам — `скрипты/validate_computers.py`.")

    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stdout", action="store_true")
    args = ap.parse_args()
    text = build()
    if args.stdout:
        sys.stdout.write(text)
        return
    OUTFILE.parent.mkdir(parents=True, exist_ok=True)
    OUTFILE.write_text(text, encoding="utf-8", newline="\n")
    print(f"{OUTFILE.relative_to(ROOT)} — {len(text.splitlines())} строк")


if __name__ == "__main__":
    main()
