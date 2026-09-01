#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает библиотеку КОМПЬЮТЕРОВ для GMentor из данные/computers.yaml.

    python скрипты/render_gmentor_computers.py
    python скрипты/render_gmentor_computers.py --stdout
    python скрипты/render_gmentor_computers.py --tl 9     # цены и Сложность по ТУ9

Результат — `каталог/gmentor/kompyutery.eqp`, фрагмент того же покроя,
что oruzhie.eqp и programmy.eqp.

## Почему компьютер-имплант лежит в снаряжении, а не в чертах

Потому что это две разные покупки, и в Менторе они живут в разных
списках. Очки (Аксессуар [1] + Фотографическая память [6] = 7) —
это черта, она уже есть в библиотеке имплантов записью
`kompyuternyy-implantat-2`. Деньги — это железо, и вот оно здесь.
В заметке предмета очки продублированы напоминанием, чтобы игрок,
купивший коробку, не забыл про черту.

## Ни одной записанной суммы

Цена, Сложность, вес и КЛ считаются из модели и опций
модулем `скрипты/computers.py`. Именно это и было целью: живая
выгрузка с заметкой «$5 000 (Small+Fast+Hardened+High-Capacity)»
на деле стоила вдвое больше, и никакая вычитка такого не ловит.
"""
import sys, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
OUTDIR = ROOT / "каталог" / "gmentor"
OUTFILE = OUTDIR / "kompyutery.eqp"

sys.path.insert(0, str(SCRIPTS))
import computers as C

# Обёртки предмета берём у сборщика программ, а не у render_gmentor_gear:
# у того argparse и сборка живут на уровне модуля, и один импорт
# пересобрал бы заодно всё оружие с бронёй. Здесь функции те же самые.
from render_gmentor_software import (esc, tag, categories, container,
                                     equipment, header, footer)


RAZDELY = [
    ("implant", "Компьютеры-импланты"),
    ("deck_implant", "Кибердеки-импланты"),
    ("deck", "Кибердеки носимые"),
]


def razdel_of(st):
    shell = st["shell"]
    if shell.get("cyberdeck"):
        return "deck_implant" if shell.get("implant") else "deck"
    return "implant"


def notes_line(st):
    """Единый покрой: ТУ · деньги · вес · КЛ · особое."""
    bits = [f"ТУ{st['tl']}", C.money(st["total_cost"])]
    if st["weight"]:
        bits.append(f"{st['weight']:g} фн")
    bits.append(f"КЛ{st['lc']}")
    bits.append(f"Сл. {st['complexity']}")
    bits.append(C.slots_str(st["slots"][:3]))
    if st["vr"]:
        bits.append(f"ВР {C.data()['vr'][st['vr']]['name']}")
    if st["points"]:
        bits.append(f"{st['points']} очк.")
    if st["implant"]:
        bits.append(f"{C.SURGERY_RU.get(st['surgery'], st['surgery'])} операция")
    return " · ".join(b for b in bits if b)


def description(st, spec):
    parts = []

    opts = ", ".join(o["name_en"] for o in st["options"]) or "без опций"
    parts.append(f"{st['model']['name_en']} + {opts}"
                 + (f" · {st['shell']['name_en']}" if st["shell"].get("name_en") else ""))

    if spec.get("note"):
        parts.append(" ".join(spec["note"].split()))

    # Из чего сложилась цена — чтобы её можно было проверить глазами.
    schet = [f"железо {C.money(st['hardware_cost'])}"]
    if st["terminal"]:
        schet.append(f"{st['terminal']['name'].lower()} {C.money(st['terminal']['cost'])}")
    if st["vr_cost"]:
        schet.append(f"ВР {C.money(st['vr_cost'])}")
    if st["shell_cost"]:
        schet.append(f"{st['shell']['name'].lower()} {C.money(st['shell_cost'])}")
    parts.append("Счёт: " + " + ".join(schet) + " = " + C.money(st["total_cost"]) + ".")

    if st["implant"]:
        cena_op = C.SURGERY_COST.get(st["surgery"])
        parts.append(
            f"Операция оплачивается отдельно: "
            f"{C.SURGERY_RU.get(st['surgery'], st['surgery'])} — "
            f"{C.money(cena_op)} (Ultra-Tech стр. 207). "
            f"Очки персонажа: {st['points']}."
            + (" " + st["shell"]["traits"] if st["shell"].get("traits") else ""))

    parts.append(
        f"Тянет разом: {C.slots_str(st['slots'])}"
        + (" — с опцией High-Capacity это в полтора раза больше обычного"
           if st["slots_mult"] != 1 else "")
        + ". Basic Set стр. 472.")

    if st["shell"].get("note"):
        parts.append(" ".join(st["shell"]["note"].split()))

    if spec.get("homerule"):
        parts.append("ХОУМРУЛ. " + " ".join((spec.get("why") or "").split()))

    if spec.get("book_cost"):
        line = f"Книжная цена: {C.money(spec['book_cost'])}."
        if spec.get("book_cost_note"):
            line += " " + " ".join(spec["book_cost_note"].split())
        parts.append(line)

    parts.append(f"Хранилище {st['storage_tb']:g} ТБ. Источник: "
                 f"{st['model']['ref']}, {st['shell']['ref']}.")
    return "\n\n".join(parts)


def render(spec, comp, tl):
    st = C.build_stats(spec, comp, tl)
    razdel = dict(RAZDELY)[razdel_of(st)]
    cost = st["total_cost"]
    return equipment(
        description=spec["name"],
        value=(int(cost) if cost == int(cost) else round(cost, 2)),
        weight=round(st["weight"], 4),
        tl=st["tl"],
        lc=st["lc"],
        notes=notes_line(st),
        cats=["Компьютеры", razdel],
        reference=st["shell"]["ref"],
        description_loc=description(st, spec),
    )


def build(tl=None):
    comp = C.data()
    try:
        cveta = (C.load("gmentor_cveta").get("programmy") or {}).get("razdely") or {}
    except FileNotFoundError:
        cveta = {}

    blocks, total = [], 0
    for key, title in RAZDELY:
        group = [b for b in comp["builds"]
                 if razdel_of(C.build_stats(b, comp, tl)) == key]
        if not group:
            continue
        kids = [render(b, comp, tl) for b in group]
        blocks += container(title, f"{len(kids)} шт.", kids,
                            color=cveta.get("netrun" if key != "deck" else "vr"))
        total += len(kids)

    note = (f"Компьютеры и компьютеры-импланты из данные/computers.yaml. "
            f"{total} сборок. Цена, Сложность, вес и КЛ считаются из модели "
            f"и опций по Ultra-Tech стр. 22-23, а не вписаны руками "
            f"(решение {comp['meta']['reshenie']}).")
    out = header("Час до Полуночи: компьютеры", note)
    out += blocks
    out += footer()
    return "\n".join(out) + "\n", total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stdout", action="store_true")
    ap.add_argument("--tl", type=int, default=None)
    args = ap.parse_args()
    text, total = build(args.tl)
    if args.stdout:
        sys.stdout.write(text)
        return
    OUTDIR.mkdir(parents=True, exist_ok=True)
    OUTFILE.write_text(text, encoding="utf-8", newline="\n")
    print(f"{OUTFILE.relative_to(ROOT)} — {total} сборок")


if __name__ == "__main__":
    main()
