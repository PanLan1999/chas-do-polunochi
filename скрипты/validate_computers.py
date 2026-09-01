#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка компьютеров из данные/computers.yaml.

    python скрипты/validate_computers.py

Главная проверка здесь необычная: валидатор пересчитывает **книжные
примеры** — девять печатных кибердек Pyramid: Cyberpunk стр. 6 — и
сверяет свой итог с ценой, напечатанной в журнале. Это проверка не
данных, а нашей собственной арифметики: если способ сборки понят
неверно, книжная сумма не сойдётся.

Семь из девяти сходятся до доллара. Два расхождения разобраны
в решении 0091 и объявлены в данных полем `book_cost_note` — валидатор
требует, чтобы у каждого расхождения такое объяснение было, и падает,
если расхождение появилось молча.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import computers as C

COMP = C.data()
MODELS, OPTIONS, SHELLS = COMP["models"], COMP["options"], COMP["shells"]
BUILDS = COMP["builds"]
VR = COMP["vr"]

problems = []


def bad(sev, key, msg):
    problems.append((sev, key, msg))


# ------------------------------------------------- кирпичи подтверждены

for group, items in (("models", MODELS), ("options", OPTIONS),
                     ("shells", SHELLS), ("terminals", COMP["terminals"])):
    for key, it in items.items():
        if not it.get("ref"):
            bad("S0", f"{group}.{key}", "нет источника — запись не подтверждена книгой")
        elif "стр." not in str(it["ref"]):
            bad("S0", f"{group}.{key}", f"источник '{it['ref']}' без страницы")

# Лесенка моделей: каждая следующая ровно на +1 Сложности и дороже
# предыдущей. Ultra-Tech стр. 22 строит их именно так; разрыв в Сложности
# означал бы опечатку в переносе. Шаг цены НЕ ровный — от крохотного
# к малому книга берёт вдвое, дальше вдесятеро, — поэтому проверяем
# только направление, а не множитель.
order = ["tiny", "small", "personal", "microframe", "mainframe",
         "macroframe", "megacomputer"]
for a, b in zip(order, order[1:]):
    ma, mb = MODELS[a], MODELS[b]
    if mb["complexity"] != ma["complexity"] + 1:
        bad("S0", f"models.{b}", f"Сложность {mb['complexity']} — "
                                 f"лесенка книги идёт по +1 от {a}")
    if mb["cost"] <= ma["cost"]:
        bad("S0", f"models.{b}", f"${mb['cost']:g} не дороже, чем {a} "
                                 f"за ${ma['cost']:g}")
    if mb["weight"] <= ma["weight"]:
        bad("S1", f"models.{b}", f"{mb['weight']:g} фн не тяжелее, чем {a}")
    if mb["storage_tb"] <= ma["storage_tb"]:
        bad("S1", f"models.{b}", "хранилище не больше, чем у предыдущей модели")


# --------------------------------------------------------- сами сборки

ids = [b["id"] for b in BUILDS]
for dup in sorted({i for i in ids if ids.count(i) > 1}):
    bad("S0", dup, "повторяющийся id")

for b in BUILDS:
    key = b["id"]

    if b["model"] not in MODELS:
        bad("S0", key, f"модель '{b['model']}' не описана")
        continue
    if b["shell"] not in SHELLS:
        bad("S0", key, f"оболочка '{b['shell']}' не описана")
        continue

    opts = b.get("options") or []
    for o in opts:
        if o not in OPTIONS:
            bad("S0", key, f"опция '{o}' не описана")
    if len(opts) != len(set(opts)):
        bad("S0", key, "опция взята дважды — книга разрешает каждую только раз")
    for o in opts:
        for other in (OPTIONS.get(o, {}).get("excludes") or []):
            if other in opts:
                bad("S0", key, f"опции '{o}' и '{other}' несовместимы "
                               f"(Ultra-Tech стр. 23)")

    if b.get("vr") and b["vr"] not in VR:
        bad("S0", key, f"уровень ВР '{b['vr']}' не описан")

    if not b.get("note") and not b.get("book_example"):
        bad("S2", key, "нет описания")

    st = C.build_stats(b, COMP)

    # ВР должна влезать в машину: «The cyberdeck must still be of
    # sufficient Complexity to run the VR in question».
    if b.get("vr"):
        need = VR[b["vr"]]["complexity"]
        if st["complexity"] < need:
            bad("S0", key, f"ВР «{VR[b['vr']]['name']}» требует Сложности "
                           f"{need}, а машина Сложности {st['complexity']}")

    # Имплант без compact: книга ставит его крохотному компьютеру
    # не для красоты — это вдвое меньший вес в черепе.
    if st["implant"] and "compact" not in opts and not SHELLS[b["shell"]].get("cyberdeck"):
        bad("S1", key, "имплант без опции compact — книга её требует "
                       "(Ultra-Tech стр. 216)")

    # Отступление от книги обязано объясниться.
    if b.get("homerule") and not b.get("why"):
        bad("S1", key, "хоумрул без поля why — не сказано, чем не хватило книги")

    # Книжная цена: пересчитываем и сверяемся.
    if b.get("book_cost") is not None:
        ours = st["gear_cost"]
        book = b["book_cost"]
        if abs(ours - book) > 0.01:
            if b.get("book_cost_note"):
                bad("S3", key, f"книга ${book:,.0f} против нашего "
                               f"${ours:,.2f} — расхождение объявлено"
                    .replace(",", " "))
            else:
                bad("S0", key, f"пересчёт даёт ${ours:,.2f}, книга печатает "
                               f"${book:,.0f} — либо арифметика неверна, "
                               "либо расхождение надо объявить в book_cost_note"
                    .replace(",", " "))


# ------------------------------------------------------------ вывод

order_sev = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}
problems.sort(key=lambda p: (order_sev.get(p[0], 9), str(p[1])))
for sev, key, msg in problems:
    print(f"[{sev}] {key}: {msg}")

book = [b for b in BUILDS if b.get("book_cost") is not None]
soshlos = sum(1 for b in book
              if abs(C.build_stats(b, COMP)["gear_cost"] - b["book_cost"]) <= 0.01)
implants = sum(1 for b in BUILDS if SHELLS[b["shell"]].get("implant"))

print(f"\nпроверено сборок: {len(BUILDS)} (имплантов {implants}), "
      f"моделей {len(MODELS)}, опций {len(OPTIONS)}")
print(f"книжных цен пересчитано: {len(book)}, сошлось до доллара: {soshlos}")
print(f"замечаний: {len(problems)}  "
      f"(S0: {sum(1 for p in problems if p[0]=='S0')}, "
      f"S1: {sum(1 for p in problems if p[0]=='S1')}, "
      f"S2: {sum(1 for p in problems if p[0]=='S2')}, "
      f"S3: {sum(1 for p in problems if p[0]=='S3')})")
sys.exit(1 if any(p[0] == "S0" for p in problems) else 0)
