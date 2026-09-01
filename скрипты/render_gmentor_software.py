#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает библиотеку ПРОГРАММ для GMentor из данные/software.yaml.

    python скрипты/render_gmentor_software.py
    python скрипты/render_gmentor_software.py --stdout
    python скрипты/render_gmentor_software.py --tl 9     # цены по ТУ9

Результат — `каталог/gmentor/programmy.eqp`: фрагмент библиотеки того же
покроя, что oruzhie.eqp и bronya.eqp (см. render_gmentor_gear.py). Ментор
вставляет фрагмент внутрь своего `<lib-xml>` и разбирает как HTML,
поэтому корневого элемента нет, а объявление xml закомментировано.

## Почему программа — это `<equipment>`, а не черта

Программа в GURPS 4e не стоит очков персонажа: она покупается за деньги
и лежит в снаряжении (Basic Set стр. 472, Ultra-Tech стр. 24-25). Черты
и очки она задевает ровно в двух местах, и оба обрабатываются руками:
Signature Gear (Basic Set стр. 85, наше решение 0036) и чипы в слот
из Pyramid: Cyberpunk — у них есть своя черта, её заводят отдельно.

## Ступени Сложности у программ нетрана

Pyramid: Cyberpunk стр. 7: каждая программа взлома имеет базовую
Сложность, а версия на уровень выше даёт +1 к дефолту. Значит «Пролом» —
это не один предмет, а лесенка, и выбор ступени и есть покупка. Поэтому
на каждую из двенадцати выкладывается meta.netrun_stupeni штук:
базовая, +1 и +2, каждая со своей ценой и своим готовым уровнем.

Уровень печатается прямо в заметке, чтобы за столом не считать:

    Computer Hacking−2 · Сл. 3   (базовая)
    Computer Hacking−1 · Сл. 4
    Computer Hacking+0 · Сл. 5

## Цена

Считается по Таблице стоимости софта (meta.cost_table) на ТУ кампании,
а не вписывается руками. Программа выше ТУ кампании считается по своему
ТУ — на ТУ10 её просто нет в продаже. Множители книги (Силуэт вдвое,
Наведение впятеро, ТакСеть вдесятеро, Сноигры и голосовой редактор
в десятую долю) лежат в данных полем cost_mult.

Где книга даёт цену в долларах прямо — она и стоит, к ТУ не пересчитывается.
"""
import sys, argparse, html, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTDIR = ROOT / "каталог" / "gmentor"
OUTFILE = OUTDIR / "programmy.eqp"


def load(name):
    path = ROOT / "данные" / f"{name}.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def esc(text):
    """Ментор разбирает библиотеку как HTML, поэтому экранируем по-HTML."""
    return html.escape(str(text), quote=False)


def money(value):
    """$1 000 — узкий пробел между разрядами, как в остальных выгрузках."""
    if value is None:
        return None
    if value == int(value):
        return f"${int(value):,}".replace(",", " ")
    return f"${value:g}"


def tag(name, value, indent="\t"):
    if value is None or value == "":
        return []
    return [f"{indent}<{name}>{esc(value)}</{name}>"]


def categories(items, indent="\t"):
    good = [c for c in items if c]
    if not good:
        return []
    out = [f"{indent}<categories>"]
    for c in good:
        out.append(f"{indent}\t<category>{esc(c)}</category>")
    out.append(f"{indent}</categories>")
    return out


def equipment(description, value=None, weight=None, tl=None, lc=None,
              notes=None, cats=(), reference=None, description_loc=None,
              blocks=()):
    """Общая обёртка предмета. Порядок полей — как в библиотеках Ментора."""
    out = ['<equipment version="3" state="not carried">']
    out += tag("description", description)
    out += tag("value", value)
    out += tag("weight", weight)
    out.append("\t<quantity>1</quantity>")
    out += tag("notes", notes)
    for block in blocks:
        out.append(block)
    out += tag("tech_level", tl)
    out += tag("legality_class", lc)
    out += categories(cats)
    out += tag("reference", reference)
    out += tag("description-loc", description_loc)
    out.append("</equipment>")
    return "\n".join(out)


def container(name, note, children, color=None):
    out = ['<equipment_container open="no"'
           + (f' color="{color}"' if color is not None else "") + ">"]
    out += tag("description", name)
    out += tag("notes", note)
    out += children
    out.append("</equipment_container>")
    return out


def header(title, note):
    return ['<!--?xml version="1.0" encoding="UTF-8" ?-->',
            f"<name>{esc(title)}</name>",
            f"<notes>{esc(note)}</notes>",
            "<equipment_list>"]


def footer():
    return ["</equipment_list>"]


def skill_bonus_block(bonus):
    """Ментор сам добавит бонус к навыку на листе, если предмет носится."""
    if not bonus:
        return None
    amount = bonus["amount"]
    sign = "+" if amount >= 0 else ""
    return ("\t<skill_bonus>\n"
            f"\t\t<name compare=\"is\">{esc(bonus['skill'])}</name>\n"
            f"\t\t<amount>{sign}{amount}</amount>\n"
            "\t</skill_bonus>")


# ------------------------------------------------------------------ цифры

def cost_of(prog, table, campaign_tl, complexity=None):
    """Цена программы. Возвращает None, если книга цены не даёт."""
    rule = prog.get("cost_rule", "table")
    if rule == "none":
        return None
    if rule == "fixed":
        return prog.get("cost")
    if complexity is None:
        complexity = prog.get("base_complexity")
    if complexity is None:
        return None
    # Программа выше ТУ кампании считается по своему ТУ: на ТУ кампании
    # её ещё нет в продаже, и дешеветь ей не с чего.
    tl = max(campaign_tl, prog.get("tl", campaign_tl))
    row = table.get(tl) or {}
    base = row.get(complexity)
    if base is None:
        return None
    return base * prog.get("cost_mult", 1)


def default_line(prog, complexity=None):
    """«Computer Hacking−1 или Expert (Computer Security)+0» — готовый
    уровень с учётом ступени Сложности сверх базовой."""
    defaults = prog.get("defaults")
    if not defaults:
        return None
    step = 0
    if complexity is not None and prog.get("base_complexity") is not None:
        step = complexity - prog["base_complexity"]
    parts = []
    for d in defaults:
        mod = d["mod"] + step
        sign = "+" if mod >= 0 else "−"
        parts.append(f"{d['skill']}{sign}{abs(mod)}")
    return " или ".join(parts)


MODE_RU = {"single": "разово", "continuous": "непрерывно",
           "both": "разово или непрерывно"}


def notes_line(prog, complexity, cost):
    """Единый покрой заметки: ТУ · деньги · КЛ · Сложность · особое.
    Пустые поля выпадают, а не печатаются прочерком."""
    bits = [f"ТУ{prog['tl']}"]
    if cost is not None:
        bits.append(money(cost))
    if prog.get("lc") is not None:
        bits.append(f"КЛ{prog['lc']}")
    if complexity is not None:
        bits.append(f"Сл. {complexity}")
    line = default_line(prog, complexity)
    if line:
        bits.append(line)
    if prog.get("mode"):
        bits.append(MODE_RU.get(prog["mode"], prog["mode"]))
    if prog.get("ne_naydeno"):
        bits.append("[НЕ НАЙДЕНО]")
    return " · ".join(bits)


def description_loc(prog, complexity, razdel_ru):
    """Английское имя, текст и — для нетрана — как считается бросок."""
    parts = [prog["name_en"]]
    if prog.get("text"):
        parts.append(prog["text"].strip())
    if prog.get("razdel") == "netrun" and complexity is not None:
        base = prog["base_complexity"]
        step = complexity - base
        parts.append(
            f"Базовая Сложность {base}; куплена версия Сложности {complexity}"
            + (f", это +{step} к дефолту." if step else ", то есть базовая.")
            + " Бросок: уровень навыка плюс модификатор дефолта плюс"
            " ступень Сложности сверх базовой.")
    if prog.get("traits"):
        parts.append("Черты (покупаются очками персонажа отдельно): "
                     + prog["traits"])
    if prog.get("lc_note"):
        parts.append(prog["lc_note"])
    if prog.get("ne_naydeno"):
        parts.append("[НЕ НАЙДЕНО]: " + prog["ne_naydeno"])
    parts.append("Раздел: " + razdel_ru + ". Источник: " + prog["ref"] + ".")
    return "\n\n".join(parts)


# ------------------------------------------------------------------ сборка

def render_item(prog, table, campaign_tl, razdel_ru, complexity=None,
                name_override=None):
    cost = cost_of(prog, table, campaign_tl, complexity)
    if complexity is None:
        complexity = prog.get("base_complexity")
    blocks = []
    sb = skill_bonus_block(prog.get("skill_bonus"))
    if sb:
        blocks.append(sb)
    return equipment(
        description=name_override or prog["name"],
        value=("" if cost is None else (int(cost) if cost == int(cost) else cost)),
        weight=prog.get("weight", 0),
        tl=prog["tl"],
        lc=prog.get("lc"),
        notes=notes_line(prog, complexity, cost),
        cats=["Программы", razdel_ru],
        reference=prog["ref"],
        description_loc=description_loc(prog, complexity, razdel_ru),
        blocks=blocks,
    )


def build(campaign_tl=None):
    data = load("software")
    meta = data["meta"]
    table = meta["cost_table"]
    razdely = meta["razdely"]
    stupeni = meta.get("netrun_stupeni", 3)
    tl = campaign_tl or meta["campaign_tl"]

    try:
        cveta = (load("gmentor_cveta").get("programmy") or {}).get("razdely") or {}
    except FileNotFoundError:
        cveta = {}

    programs = data["programs"]
    blocks, total = [], 0

    for key, razdel_ru in razdely.items():
        group = [p for p in programs if p.get("razdel") == key]
        if not group:
            continue
        kids, count = [], 0

        if key == "netrun":
            # Второй уровень: программа -> её ступени Сложности.
            for prog in sorted(group, key=lambda p: p["name"]):
                base = prog["base_complexity"]
                items = []
                for i in range(stupeni):
                    c = base + i
                    items.append(render_item(
                        prog, table, tl, razdel_ru, complexity=c,
                        name_override=f"{prog['name']} · Сл. {c}"))
                kids += container(f"{prog['name']} ({prog['name_en']})",
                                  f"{MODE_RU.get(prog['mode'], '')}, "
                                  f"базовая Сложность {base}", items)
                count += len(items)
        else:
            for prog in sorted(group, key=lambda p: p["name"]):
                kids.append(render_item(prog, table, tl, razdel_ru))
                count += 1

        blocks += container(razdel_ru, f"{count} шт.", kids,
                            color=cveta.get(key))
        total += count

    note = (f"Программы GURPS 4e из данные/software.yaml. {total} позиций, "
            f"цены по ТУ{tl}. Ultra-Tech и Pyramid: Cyberpunk; "
            f"Третья редакция отменена решением {meta['reshenie']}.")
    out = header("Час до Полуночи: программы", note)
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
    print(f"{OUTFILE.relative_to(ROOT)} — {total} позиций")


if __name__ == "__main__":
    main()
