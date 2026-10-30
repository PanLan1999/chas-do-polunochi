#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает библиотеку МЕДИЦИНЫ для GMentor из данные/medicine.yaml
и данные/medicine_opisaniya.yaml.

    python скрипты/render_gmentor_medicine.py
    python скрипты/render_gmentor_medicine.py --stdout

Результат — `каталог/gmentor/medicina.eqp`, фрагмент того же покроя,
что kompyutery.eqp и programmy.eqp. Полный документ библиотеки
(`biblioteka-medicina.xml`) из этого же build() делает
render_gmentor_library.py. Решения 0103 и 0104.

## Карточка самодостаточна

На листе предмет открывают поодиночке, словаря рядом нет. Поэтому
в описание предмета кладётся всё: перевод статьи, строки «Питание»
и «КЛ» и расшифровка каждого термина Basic Set, на который статья
ссылается. Состав карточки решает `скрипты/medicine.py`, здесь — только
разметка.

Абзацы и жирные заголовки — настоящими элементами `<br/>` и `<b>`,
а не экранированным текстом: Ментор выводит описание через `.html()`,
так же как картинки у стволов (render_gmentor_library.py).

## Почему у аптечки нет <skill_bonus>

Ментор прибавляет бонус предмета к навыку, пока предмет носится.
Медику это вредно: аптечка (+1) и реанимационный набор (+2) в одном
рюкзаке дали бы +3, а по Basic Set стр. 345 качество снаряжения — одна
ступень на бросок, и вместе они дают +2. К тому же бонус качества
работает, только когда лечат именно этим набором. Поэтому бонус живёт
в заметке, а бросок игрок модифицирует сам.
"""
import sys, argparse, html
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import medicine as M
# Обёртки предмета — у сборщика программ, как у render_gmentor_computers:
# у render_gmentor_gear argparse и сборка живут на уровне модуля.
from render_gmentor_software import container, equipment, header, footer

ROOT = M.ROOT
OUTDIR = ROOT / "каталог" / "gmentor"
OUTFILE = OUTDIR / "medicina.eqp"

BR = "<br/>"


def esc(text):
    return html.escape(str(text), quote=False)


def one_line(text):
    return " ".join(str(text or "").split())


def reference(item):
    refs = [item["source"]] + list(item.get("also") or [])
    return ", ".join(dict.fromkeys(M.ref_code(s) for s in refs))


def notes_line(item):
    """Единый покрой: ТУ · деньги · вес · КЛ · особое."""
    bits = []
    if item.get("tl") is not None or item.get("superscience"):
        bits.append("ТУ" + M.tl_text(item))
    if item.get("homerule"):
        bits.append("хоумрул")
    if item.get("cost") is not None:
        price = M.money(item["cost"], comma=False)
        if item.get("per"):
            price += f" {item['per']}"
        bits.append(price)
    if item.get("cost_permanent"):
        bits.append(f"навсегда {M.money(item['cost_permanent'], comma=False)}")
    if item.get("weight") is not None:
        bits.append(f"{item['weight']:g} фн")
    if item.get("lc") is not None:
        bits.append(f"КЛ{item['lc']}")
    if item.get("power"):
        bits.append(item["power"])
    if item.get("bonus"):
        bits.append(one_line(item["bonus"]))
    return " · ".join(bits)


def description_html(item, data, opis):
    """Карточка в HTML: абзацы через пустую строку, термины списком."""
    c = M.card(item, data, opis)
    who = c["name_en"] or "Хоумрул сеттинга"
    blocks = [f"<b>{esc(who)}</b> — {esc(c['refs'])}"]
    blocks += [esc(p) for p in c["paras"]]
    for title, part in (("Система ШИЗЫ", c["shiza"]), ("Хром 2.0", c["hrom"])):
        if part:
            status, line, paras = part
            blocks.append(f"<b>{title}.</b> <i>{esc(status)}</i>" + BR + esc(line))
            blocks += [esc(p) for p in paras]
    if c["form"]:
        blocks.append(f"<b>Форма.</b> {esc(c['form'])}.")
    if c["derived"]:
        blocks.append(f"<b>Расчёт.</b> {esc(c['derived'])}")
    if c["alt"]:
        blocks.append(f"<b>Другая книга</b> ({esc(c['alt'][0])}). {esc(c['alt'][1])}")
    if c["gaps"]:
        blocks.append("<b>Чего книга не говорит:</b> "
                      + esc("; ".join(c["gaps"])) + ". [НЕ НАЙДЕНО]")
    if c["power"]:
        blocks.append(f"<b>Питание.</b> {esc(c['power'])}")
    if c["lc"]:
        blocks.append(f"<b>Легальность.</b> {esc(c['lc'])}")
    if c["terms"]:
        lines = [f"<b>{esc(name)}</b> ({esc(ref)}). {esc(text)}"
                 for _, name, ref, text in c["terms"]]
        blocks.append("<b>Термины</b>" + BR + BR.join(lines))
    return (BR + BR).join(blocks)


def render(item, razdel, data, opis):
    value = item.get("cost")
    if value is not None and float(value).is_integer():
        value = int(value)
    xml = equipment(
        description=item["name"],
        value=value,
        weight=item.get("weight"),
        tl=item.get("tl"),
        lc=item.get("lc"),
        notes=notes_line(item),
        cats=["Медицина", razdel],
        reference=reference(item),
    )
    block = f"\t<description-loc>{description_html(item, data, opis)}</description-loc>\n"
    return xml.replace("</equipment>", block + "</equipment>", 1)


def build(svodnaya=False):
    """svodnaya — для chas-do-polunochi.xml: без разделов meta.ne_v_svodnuyu.
    Там лежат импланты, а решение 0079 убрало оттуда Хром 2.0 (решение 0104)."""
    data, opis = M.load()
    try:
        cveta = (M.yaml.safe_load((M.DATA / "gmentor_cveta.yaml").read_text(encoding="utf-8"))
                 .get("medicina") or {}).get("razdely") or {}
    except FileNotFoundError:
        cveta = {}
    skip = set(data["meta"].get("ne_v_svodnuyu") or []) if svodnaya else set()

    blocks, total = [], 0
    for key, title in data["categories"].items():
        if key in skip:
            continue
        group = [i for i in data["items"] if i.get("category") == key]
        if not group:
            continue
        kids = [render(i, title, data, opis) for i in group]
        blocks += container(title, f"{len(kids)} шт.", kids, color=cveta.get(key))
        total += len(kids)

    meta = data["meta"]
    note = (f"Медицина и препараты из данные/medicine.yaml: {total} позиций. "
            f"Снаряжение и препараты медика ТУ10, боевые, допинг, уличные "
            f"и прочие препараты — по книгам со страницей; иммики сеттинга — "
            f"хоумрул, с описанием под систему ШИЗЫ и под Хром 2.0. У каждой "
            f"позиции полное описание и расшифровка терминов (решения "
            f"{meta['reshenie']}, {meta['reshenie_preparaty']}).")
    out = header("Час до Полуночи: медицина и препараты", note)
    out += blocks
    out += footer()
    return "\n".join(out) + "\n", total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stdout", action="store_true")
    ap.add_argument("--svodnaya", action="store_true",
                    help="для сводной библиотеки: без разделов meta.ne_v_svodnuyu")
    args = ap.parse_args()
    text, total = build(svodnaya=args.svodnaya)
    if args.stdout:
        sys.stdout.write(text)
        return
    OUTDIR.mkdir(parents=True, exist_ok=True)
    OUTFILE.write_text(text, encoding="utf-8", newline="\n")
    print(f"{OUTFILE.relative_to(ROOT)} — {total} позиций")


if __name__ == "__main__":
    main()
