#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает `каталог/медицина.md` из данные/medicine.yaml и
данные/medicine_opisaniya.yaml. Решения 0103 и 0104.

    python скрипты/render_medicine.py
    python скрипты/render_medicine.py --stdout

На раздел — таблица, под ней полная карточка каждой позиции: перевод
статьи книги, питание, КЛ и ссылки на термины. Термины Basic Set собраны
один раз, в словаре в начале статьи. В библиотеке Ментора, где карточку
открывают поодиночке, генератор кладёт их прямо в карточку.
"""
import sys, argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import medicine as M

ROOT = M.ROOT
OUTFILE = ROOT / "каталог" / "медицина.md"


def money(value):
    return "—" if value is None else M.money(value)


def weight(value):
    if value is None:
        return "—"
    if value == 0:
        return "пренебр."
    return M.weight_ru(value) + " фн"


def one_line(text):
    return " ".join(str(text or "").split())


INTRO = """\
Снаряжение и препараты медика на ТУ10 — всё взято из книг со страницей:
Ultra-Tech (стр. 187, 196-206), Bio-Tech (стр. 123-167), Basic Set
(стр. 289, 424-425) и Action 2 (стр. 40-41). Ранние ТУ оставлены там, где
им нет замены на ТУ9-10: мешок Амбу, капельница, активированный уголь,
морфин. То, что на ТУ10 вытеснено, вынесено в конец с причиной.

Рядом — препараты не для лечения (решение 0104): боевые, допинг, курсы,
память и допрос, уличные наркотики, образ жизни, долголетие. Это Bio-Tech
стр. 154-162, Ultra-Tech стр. 205, Basic Set стр. 440-441 (стимуляторы,
галлюциногены, депрессанты), Horror стр. 146 и Pyramid: Bio-Tech
стр. 28-30. И отдельный раздел — **иммики сеттинга**. Это хоумрул,
а не книга: у каждого описано, что он делает в старой системе ШИЗЫ
(исходный документ, стр. 85-92; отменена решением 0008) и в Хроме 2.0
(`правила/03-kiberpsihoz.md`, `правила/07-ottorzhenie.md`; на тесте).

Описание каждой позиции — перевод её статьи целиком, а где о ней пишут
обе книги, — сведённый текст обеих. Правила Basic Set, на которые статьи
ссылаются (перевязка, шок, сонливость и прочее), расшифрованы в словаре
ниже, так что за правилом в книгу ходить не нужно.

Навыки названы так, как их печатает лист GMentor: Первая помощь
(First Aid), Диагностика (Diagnosis), Врачебное дело (Physician),
Хирургия (Surgery), Использование электроники (Медицина) — Electronics
Operation (Medical)."""

RULES = """\
## Как этим лечат

**Качество снаряжения — одна ступень на бросок** (Basic Set стр. 345):
аптечка — «хорошее», реанимационный набор — «отличное», поэтому вместе
они дают +2, а не +3. Подробно — в словаре, «Качество снаряжения».

**Врач без снаряжения работает как ТУ6**, если вокруг чисто (Basic Set
стр. 425, Ultra-Tech стр. 199). Поэтому расходники врача — не роскошь,
а условие лечить на своём ТУ.

**Первая помощь на ТУ9+** — 10 минут на пострадавшего, 1d+1 HP, включая
1 HP за перевязку (Basic Set стр. 424). **Медицинский уход на ТУ10** —
три броска Врачебного дела в день, до 50 пациентов на врача
(Basic Set стр. 425, Ultra-Tech стр. 199).

**Хирургия:** базовое снаряжение на ТУ6+ даёт +(ТУ−6), на ТУ10 это +4;
без наркоза −2 (Basic Set стр. 424).

### Экшен-сцена (Action 2 стр. 40-41)

Медик должен держать в руке нужное снаряжение — и ничего больше —
и касаться пациента. «Мгновенное» лечение: Затраченное время
(Basic Set стр. 346) на −10, манёвр Концентрация; Высшая цель
(«Медик!») даёт +1 ко всем медицинским броскам в экшен-сцене.

| Что | Время | Бросок | Снаряжение |
|---|---|---|---|
| Первая помощь | 10 минут | Первая помощь или Врачебное дело | аптечка — без модификатора, реанимационный набор +2 |
| Смертельная рана | час | Хирургия | хирургический набор — без модификатора, только реанимационный набор −5 |
| Реанимация убитого | минута | Первая помощь или Врачебное дело | дефибриллятор +3 — он лежит в реанимационном наборе |
| Отравление | минута на бросок | Диагностика → Яды → Врачебное дело | правильный набор антидота +4 к Врачебному делу |
| Эпидемия | 1d часов на бросок | Диагностика → Эксперт (Эпидемиология) → Фармакология → Врачебное дело | — |

Цифры первой помощи у Action 2 даны для ТУ8: успех — 1d HP, критический
успех — 6 HP, критический провал — −2 HP. Кровотечение в экшен-игре
не считают; если сцене оно нужно — минута и бросок Первой помощи."""


def glossary(opis):
    out = ["## Словарь", "",
           "Правила, на которые ссылаются описания. У каждого — страница книги.", ""]
    for key, t in (opis.get("terminy") or {}).items():
        where = M.ref_ru(t["source"]) + (f", {t['name_en']}" if t.get("name_en") else "")
        out += [f"### {t['name']}", "", f"{one_line(t['text'])} *({where})*", ""]
    return out


def system_block(title, part):
    """«Система ШИЗЫ» или «Хром 2.0» у иммика: статус, что делает, подробности."""
    status, line, paras = part
    out = [f"**{title}.** *{status}* {line}", ""]
    for p in paras:
        out += [p, ""]
    return out


def item_block(item, data, opis):
    c = M.card(item, data, opis)
    who = c["name_en"] or "Хоумрул сеттинга"
    out = [f"#### {item['name']}", "", f"*{who} — {c['refs']}*", ""]
    for p in c["paras"]:
        out += [p, ""]
    if c["shiza"]:
        out += system_block("Система ШИЗЫ", c["shiza"])
    if c["hrom"]:
        out += system_block("Хром 2.0", c["hrom"])
    if c["form"]:
        out += [f"**Форма.** {c['form']}.", ""]
    if c["derived"]:
        out += [f"**Расчёт.** {c['derived']}", ""]
    if c["alt"]:
        out += [f"**Другая книга** ({c['alt'][0]}). {c['alt'][1]}", ""]
    if c["gaps"]:
        out += ["**Чего книга не говорит:** " + "; ".join(c["gaps"]) + ". `[НЕ НАЙДЕНО]`", ""]
    if c["power"]:
        out += [f"**Питание.** {c['power']}", ""]
    if c["lc"]:
        out += [f"**Легальность.** {c['lc']}", ""]
    if c["terms"]:
        out += ["**Термины:** " + ", ".join(f"[{name}](#{M.slug(name)})"
                                           for _, name, _, _ in c["terms"]) + ".", ""]
    return out


def build():
    data, opis = M.load()
    cats = data["categories"]
    items = data["items"]
    meta = data["meta"]

    out = ["<!-- СГЕНЕРИРОВАНО скриптом скрипты/render_medicine.py — руками не править. -->",
           "", "# Медицина и препараты", "",
           f"Цифры живут в `данные/medicine.yaml`, текст — в "
           f"`данные/medicine_opisaniya.yaml`. Правишь YAML — гоняешь скрипт. "
           f"Решения {meta['reshenie']} и {meta['reshenie_preparaty']}.", "",
           INTRO, "",
           f"**Какая книга старше.** {one_line(meta['source_priority'])}", "",
           f"**Цены.** {one_line(meta['price_note'])}", "",
           f"**КЛ.** {one_line(meta['lc_rule'])}", "",
           f"Всего {len(items)} позиций в {len(cats)} разделах.", "",
           RULES, ""]
    out += glossary(opis)

    for key, title in cats.items():
        group = [i for i in items if i.get("category") == key]
        if not group:
            continue
        out += [f"## {title}", "",
                "| Название | ТУ | Цена | Вес | КЛ | Коротко | Книга |",
                "|---|---|---|---|---|---|---|"]
        for it in group:
            price = money(it.get("cost"))
            if it.get("per") and it.get("cost") is not None:
                price += f" {it['per']}"
            if it.get("cost_permanent"):
                price += f"; навсегда {money(it['cost_permanent'])}"
            tl = M.tl_text(it)
            lc = f"{it['lc']}" if it.get("lc") is not None else "—"
            out.append(f"| {it['name']} | {tl} | {price} | {weight(it.get('weight'))} "
                       f"| {lc} | {one_line(it.get('bonus')) or '—'} | {M.ref_ru(it['source'])} |")
        out.append("")
        for it in group:
            out += item_block(it, data, opis)

    alts = [i for i in items if i.get("alt")]
    if alts:
        out += ["## Где книги расходятся", "",
                "Основная версия стоит в карточке выше, вторая — здесь. Правило выбора — "
                "в начале статьи и в решении " + meta["reshenie"] + ".", "",
                "| Позиция | Основная | Другая книга |", "|---|---|---|"]
        for it in alts:
            out.append(f"| {it['name']} | {M.ref_ru(it['source'])} | "
                       f"{M.ref_ru(it['alt']['source'])}: {one_line(it['alt']['note'])} |")
        out.append("")

    gaps = [(i, g) for i in items for g in (i.get("gaps") or [])]
    if gaps:
        out += ["## Чего книга не говорит", "",
                "Поля оставлены пустыми, а не додуманы. Решает ГМ. У иммиков "
                "вместо книги — исходный документ сеттинга.", ""]
        for it, g in gaps:
            out.append(f"- **{it['name']}** — {g.replace('[НЕ НАЙДЕНО] ', '')}. `[НЕ НАЙДЕНО]`")
        out.append("")

    excluded = data.get("excluded") or []
    if excluded:
        out += ["## Чего здесь нет и почему", "",
                "Есть в книгах, но в библиотеку не взято: на ТУ10 вытеснено, "
                "стационарно, не для этого мира или ТУ12.", "",
                "| Что | Книга | Почему нет |", "|---|---|---|"]
        for it in excluded:
            out.append(f"| {it['name_en']} | {M.ref_ru(it['source'])} | {one_line(it['why'])} |")
        out.append("")

    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stdout", action="store_true")
    args = ap.parse_args()
    text = build()
    if args.stdout:
        sys.stdout.write(text)
        return
    OUTFILE.write_text(text, encoding="utf-8", newline="\n")
    print(f"{OUTFILE.relative_to(ROOT)}: {text.count(chr(10))} строк")


if __name__ == "__main__":
    main()
