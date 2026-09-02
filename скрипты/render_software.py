#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает `каталог/программы.md` из данные/software.yaml.

    python скрипты/render_software.py
    python скрипты/render_software.py --stdout

Машинная сводка по программам: таблица рядом с `каталог/компьютеры.md`.
Читаемый текст правил живёт в статье `нетран/konsolnye-kovboi.md`
(решение 0093). Прежний `нетран/07-programmy.md` отменён решением 0090: 3e в этом проекте
источником не является (CLAUDE.md, «КНИГА ВАЖНЕЕ ВЫДУМОК»). На его
месте — то же, что в остальном каталоге: таблица, собранная из YAML.
"""
import sys, argparse, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTFILE = ROOT / "каталог" / "программы.md"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_gmentor_software import cost_of, default_line, money, MODE_RU


def load(name):
    return yaml.safe_load((ROOT / "данные" / f"{name}.yaml").read_text(encoding="utf-8"))


def build():
    data = load("software")
    meta = data["meta"]
    table, razdely = meta["cost_table"], meta["razdely"]
    tl = meta["campaign_tl"]
    stupeni = meta.get("netrun_stupeni", 3)
    programs = data["programs"]

    L = []
    add = L.append

    add("<!-- СГЕНЕРИРОВАНО скриптом скрипты/render_software.py — "
        "руками не править. -->")
    add("")
    add("# Программы")
    add("")
    add("Цифры живут в `данные/software.yaml`. Правишь YAML — гоняешь скрипт.")
    add("")
    add("Программа в GURPS 4e — **не черта и не навык, а предмет снаряжения**.")
    add("Очков персонажа она не стоит, покупается за деньги и живёт в блоке")
    add("«Снаряжение» листа. Обязательных характеристик три: **Сложность,")
    add("цена, класс легальности** (Ultra-Tech стр. 24-25).")
    add("")
    add(f"**Цены даны на ТУ{tl}** — ТУ развитых стран нашего мира. Софт дешевеет")
    add("вдесятеро с каждым ТУ, поэтому программа, стоившая на ТУ9 тысячу,")
    add("на ТУ10 стоит сотню. Дорого в нетране не программное, а железо.")
    add("")
    add(f"**Сколько крутится разом:** {meta['slots']} (Basic Set стр. 472).")
    add("")
    add("**Программы Третьей редакции отменены** решением 0090. Bloodhound,")
    add("Confuse, Corrode, Crash, Crumble, Disguise, Erase, Flatline, Fuse")
    add("и прочие из старого текста этого файла — GURPS Cyberpunk 3e, а она")
    add("в этом проекте источником не является.")
    add("")

    # ---------------------------------------------------------- нетран
    netrun = sorted([p for p in programs if p["razdel"] == "netrun"],
                    key=lambda p: p["name"])
    add(f"## {razdely['netrun']}")
    add("")
    add("Двенадцать программ из Pyramid: Cyberpunk (июль 2010), статья")
    add("«Console Cowboys and Cyberspace Kung Fu», W.A. Frick, стр. 7-9.")
    add("Работают как техники: бросок идёт по дефолту от любого из")
    add("перечисленных навыков, и **пользоваться ими может кто угодно, кто")
    add("сидит за машиной, где они установлены**.")
    add("")
    add(f"**Уровень = {meta['uroven_formula']}.** Каждая ступень Сложности")
    add("сверх базовой даёт +1. Ниже — базовая и две ступени сверх неё.")
    add("")
    add("**Класса легальности книга им не даёт ни одному.** Это молчание")
    add("источника, а не пропуск в наших данных: проставить КЛ — значит")
    add("завести хоумрул и записать его в `решения/`.")
    add("")
    add("| Программа | Режим | Дефолт | Сл. | Цена | Источник |")
    add("|---|---|---|---|---|---|")
    for p in netrun:
        base = p["base_complexity"]
        for i in range(stupeni):
            c = base + i
            cost = cost_of(p, table, tl, c)
            name = f"**{p['name']}** ({p['name_en']})" if i == 0 else "⤷"
            mode = MODE_RU.get(p["mode"], "") if i == 0 else ""
            ref = p["ref"] if i == 0 else ""
            add(f"| {name} | {mode} | {default_line(p, c)} | {c} | "
                f"{money(cost)} | {ref} |")
    add("")

    for p in netrun:
        add(f"### {p['name']} — {p['name_en']}")
        add("")
        add(f"*{MODE_RU.get(p['mode'], '')}. Дефолт: {default_line(p)}. "
            f"Базовая Сложность {p['base_complexity']}. {p['ref']}.*")
        add("")
        add(" ".join(p["text"].split()))
        add("")

    # ------------------------------------------------- остальные разделы
    for key, title in razdely.items():
        if key == "netrun":
            continue
        group = sorted([p for p in programs if p["razdel"] == key],
                       key=lambda p: p["name"])
        if not group:
            continue
        add(f"## {title}")
        add("")
        add("| Программа | Сл. | Цена | КЛ | Источник |")
        add("|---|---|---|---|---|")
        for p in group:
            cost = cost_of(p, table, tl)
            c = p.get("base_complexity")
            add(f"| **{p['name']}** ({p['name_en']}) | {c if c else '—'} | "
                f"{money(cost) or '—'} | {p['lc'] if p.get('lc') else '—'} | "
                f"{p['ref']} |")
        add("")
        for p in group:
            add(f"**{p['name']}.** " + " ".join(p["text"].split()))
            if p.get("traits"):
                add("")
                add(f"*Черты (покупаются очками персонажа отдельно):* {p['traits']}")
            add("")

    add("## Как это выглядит в листе персонажа")
    add("")
    add("Отдельным блоком в «Снаряжении», рядом с машиной, на которой всё")
    add("это крутится. Готовый уровень считается один раз при покупке и")
    add("пишется в лист — за столом кидают именно его.")
    add("")
    add("```")
    add("Дека: модель, Сложность 6, полная ВР. Тянет 2 программы Сл. 6")
    add("      или 20 программы Сл. 5.")
    add("")
    add("| Программа | Режим | Дефолт | Сл. | Уровень | Цена | КЛ |")
    add("```")
    add("")
    add("Очков программа не стоит. Очки она задевает ровно дважды:")
    add("**Signature Gear** (Basic Set стр. 85, решение 0036) — и то по")
    add("решению ГМ, статья прямо оставляет это на его усмотрение, — и")
    add("**чипы в слот**, у которых есть своя черта; её заводят на листе")
    add("отдельно и платят за неё очками.")
    add("")
    add("Рабочие пакеты (Ultra-Tech стр. 25) в этот блок не идут: они дают")
    add("бонус к навыку, а не собственный уровень, и их место — рядом с")
    add("навыком, в скобках.")
    add("")
    add("Библиотека для Ментора собирается скриптом")
    add("`скрипты/render_gmentor_software.py` в `каталог/gmentor/programmy.eqp`.")

    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stdout", action="store_true")
    args = ap.parse_args()
    text = build()
    if args.stdout:
        sys.stdout.write(text)
        return
    OUTFILE.write_text(text, encoding="utf-8", newline="\n")
    print(f"{OUTFILE.relative_to(ROOT)} — {len(text.splitlines())} строк")


if __name__ == "__main__":
    main()
