#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка компьютеров из данные/computers.yaml.

    python скрипты/validate_computers.py

Главная проверка здесь необычная: валидатор пересчитывает **книжные
примеры** — двенадцать печатных кибердек Pyramid: Cyberpunk стр. 6 — и
сверяет свой итог с ценой, напечатанной в журнале. Это проверка не
данных, а нашей собственной арифметики: если способ сборки понят
неверно, книжная сумма не сойдётся.

Девять из двенадцати сходятся до доллара. Три расхождения — округление
книги вверх до пятёрки и одна вероятная опечатка журнала — разобраны
в решении 0091 и объявлены в данных полем `book_cost_note`: валидатор
требует, чтобы у каждого расхождения такое объяснение было, и падает,
если расхождение появилось молча.

Вторая половина файла сверяет с данными **таблицы статьи**
`нетран/konsolnye-kovboi.md`: они набраны руками и разошлись бы молча
(решение 0094). Что сторож жив, показывает `скрипты/test_statya.py`.
"""
import re, sys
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


# ------------------------------------------- статья и данные не разошлись

# `нетран/konsolnye-kovboi.md` — читаемый текст правил, и таблицы железа
# в нём написаны РУКАМИ: статью читают подряд, генерировать её незачем
# (решение 0093). Значит она разойдётся с YAML на первой же правке цены
# или Сложности — и разойдётся молча, потому что таблица в тексте
# выглядит одинаково правдоподобно с любыми числами.
#
# Здесь она сверяется с данными построчно: модели, опции, книжные деки,
# счёт клиники и семь одиночных чисел, живущих в прозе. Тот же сторож
# у программ — в `validate_software.py`.

STATYA = C.ROOT / "нетран" / "konsolnye-kovboi.md"
STATYA_ROWS = 0
# Тест проверки (`test_statya.py`) подсовывает порченую копию статьи:
# зелёный валидатор ничего не доказывает, пока не показано, что он
# краснеет от подложенной ошибки.
if "--statya" in sys.argv:
    STATYA = Path(sys.argv[sys.argv.index("--statya") + 1])

# Ячейки книжной таблицы дек: строка статьи -> сборки по колонкам
# «Сл. 4 / Сл. 5 / Сл. 6». None — цена, которой у нас нет сборкой.
DEKI = {
    "Стандартная": ["deck-standard-c4", "deck-standard-c5", "deck-standard-c6"],
    "Сверхлёгкая": ["deck-ultralight-c4", "deck-ultralight-c5", "deck-ultralight-c6"],
    "Носимая или имплант": ["deck-implant-basic", "deck-implant-full", None],
    "Ковбоя (Hardened + High-Cap)": ["deck-cherried-c4", "deck-cherried-c5",
                                     "deck-cherried-c6"],
}


def _cells(line):
    return [c.strip().strip("*").strip() for c in line.strip().strip("|").split("|")]


def _num(s):
    """«$10 000 000», «0.05 фн», «2 300» -> float. «—» -> None."""
    s = (s.replace(" ", " ").replace("$", "").replace("фн", "")
          .replace(" ", "").replace(",", ".").strip())
    if not s or s in "—–-":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _mult(s):
    """«×1.5» -> 1.5, «÷20» -> 0.05, «—» -> 1.0 (множителя нет)."""
    s = s.strip()
    if s in ("—", "–", "-", ""):
        return 1.0
    if s[0] in "×x*":
        return _num(s[1:])
    if s[0] in "÷/":
        v = _num(s[1:])
        return 1.0 / v if v else None
    return None


def _cmod(s):
    """«+1» -> 1, «−1» -> −1, «—» -> 0 (Сложность не двигается)."""
    s = s.strip().replace("−", "-").replace("–", "-")
    if s in ("—", ""):
        return 0
    try:
        return int(s)
    except ValueError:
        return None


def _same(a, b, eps=0.005):
    return a is not None and b is not None and abs(a - b) <= eps


if not STATYA.exists():
    bad("S1", "статья", "нетран/konsolnye-kovboi.md не найдена — "
                        "статья правил пропала")
else:
    TEXT = STATYA.read_text(encoding="utf-8")
    LINES = [l for l in TEXT.splitlines() if l.lstrip().startswith("|")]

    # --- таблица моделей: Сложность на двух ТУ, вес, цена
    by_name = {m["name"]: (k, m) for k, m in MODELS.items()}
    seen = set()
    for line in LINES:
        c = _cells(line)
        if len(c) != 5 or c[0] not in by_name:
            continue
        key, m = by_name[c[0]]
        seen.add(key)
        STATYA_ROWS += 1
        tag = f"статья/{c[0]}"
        want10 = m["complexity"] + C.tl_bonus(10, COMP)
        if _cmod(c[1]) != m["complexity"]:
            bad("S0", tag, f"Сложность на ТУ9 «{c[1]}», в данных {m['complexity']}")
        if _cmod(c[2]) != want10:
            bad("S0", tag, f"Сложность на ТУ10 «{c[2]}», в данных {want10}")
        if not _same(_num(c[3]), m["weight"]):
            bad("S0", tag, f"вес «{c[3]}», в данных {m['weight']:g} фн")
        if not _same(_num(c[4]), m["cost"]):
            bad("S0", tag, f"цена «{c[4]}», в данных {C.money(m['cost'])}")
    for key, m in MODELS.items():
        if key not in seen:
            bad("S1", "статья", f"модели «{m['name']}» нет в таблице статьи")

    # --- таблица опций: модификатор Сложности и два множителя
    by_en = {o["name_en"].lower(): (k, o) for k, o in OPTIONS.items()}
    seen = set()
    for line in LINES:
        c = _cells(line)
        if len(c) != 5 or c[0].lower() not in by_en:
            continue
        key, o = by_en[c[0].lower()]
        seen.add(key)
        STATYA_ROWS += 1
        tag = f"статья/{c[0]}"
        if _cmod(c[1]) != o.get("complexity", 0):
            bad("S0", tag, f"модификатор Сложности «{c[1]}», "
                           f"в данных {o.get('complexity', 0):+d}")
        if not _same(_mult(c[2]), o.get("cost_mult", 1)):
            bad("S0", tag, f"множитель цены «{c[2]}», "
                           f"в данных ×{o.get('cost_mult', 1):g}")
        if not _same(_mult(c[3]), o.get("weight_mult", 1)):
            bad("S0", tag, f"множитель веса «{c[3]}», "
                           f"в данных ×{o.get('weight_mult', 1):g}")
    for key, o in OPTIONS.items():
        if key not in seen:
            bad("S1", "статья", f"опции «{o['name_en']}» нет в таблице статьи")

    # --- книжные деки: цена из журнала стоит рядом с нашим пересчётом
    BUILD_BY_ID = {b["id"]: b for b in BUILDS}
    seen = set()
    for line in LINES:
        c = _cells(line)
        if len(c) != 5 or c[0] not in DEKI:
            continue
        seen.add(c[0])
        STATYA_ROWS += 1
        for col, bid in enumerate(DEKI[c[0]]):
            got = _num(c[col + 1])
            tag = f"статья/дека {c[0]}, колонка {col + 1}"
            if bid is None:
                if got is not None:
                    bad("S2", tag, f"цена {C.money(got)} без сборки в данных — "
                                   "сверить не с чем")
                continue
            b = BUILD_BY_ID.get(bid)
            if b is None:
                bad("S0", tag, f"сборки '{bid}' нет в данных")
            elif got is None:
                bad("S0", tag, f"цены нет, а сборка '{bid}' её даёт: "
                               f"{C.money(b.get('book_cost'))}")
            elif not _same(got, b.get("book_cost")):
                bad("S0", tag, f"цена {C.money(got)}, в данных "
                               f"{C.money(b.get('book_cost'))} у '{bid}'")
    for row in DEKI:
        if row not in seen:
            bad("S1", "статья", f"строки «{row}» нет в таблице дек")

    # --- счёт клиники за операцию (Ultra-Tech стр. 207)
    surg_ru = {v: k for k, v in C.SURGERY_RU.items()}
    seen = set()
    for line in LINES:
        c = _cells(line)
        if len(c) != 6 or c[0].lower() not in surg_ru:
            continue
        key = surg_ru[c[0].lower()]
        seen.add(key)
        STATYA_ROWS += 1
        want = C.SURGERY_COST[key]
        if not _same(_num(c[5]), want):
            bad("S0", f"статья/операция {c[0]}", f"счёт «{c[5]}», "
                                                 f"в данных {C.money(want)}")
    for key, ru in C.SURGERY_RU.items():
        if key not in seen:
            bad("S1", "статья", f"операции «{ru}» нет в таблице счёта клиники")

    # --- одиночные числа, живущие в прозе
    # Абзацы статьи перенесены по строкам, и число легко оказывается
    # на переносе. Ищем по тексту со схлопнутыми пробелами, иначе
    # проверка отвалится молча от одной только переверстки абзаца.
    FLAT = re.sub(r"\s+", " ", TEXT)

    def scalar(pattern, want, what, conv=_num, sev="S0"):
        global STATYA_ROWS
        STATYA_ROWS += 1
        m = re.search(pattern, FLAT)
        if not m:
            bad("S1", "статья", f"{what}: строки нет в статье — "
                                "проверять стало нечего")
            return
        got = [conv(g) for g in m.groups()]
        want = want if isinstance(want, (list, tuple)) else [want]
        for g, w in zip(got, want):
            if not _same(g, w):
                bad(sev, "статья", f"{what}: в статье {g:g}, в данных {w:g}")

    scalar(r"цена железа \*\*×([\d.,]+)\*\*",
           COMP["meta"]["cyberdeck_cost_mult"], "надбавка кибердеки")
    scalar(r"\*\*(\d) на базовую, (\d) на полную, (\d) на тотальную\*\*",
           [VR["basic"]["complexity"], VR["full"]["complexity"],
            VR["total"]["complexity"]], "Сложность под уровни ВР")
    scalar(r"=\s*\*\*(\d+) очков\*\*",
           SHELLS["computer_implant"]["points"], "очки компьютера-импланта")
    scalar(r"цена \*\*\$([\d  ]+) плюс крохотный",
           SHELLS["computer_implant"]["cost"], "цена компьютера-импланта")

    # Запас программ: Basic Set стр. 472 в «нижних» единицах. Машина
    # Сложности 5 держит 2 своей Сложности, то есть 200 единиц Сл.3;
    # 300 бывает только с High-Capacity, и это разные числа.
    rows = dict(C.slots(5, 1.0))
    scalar(r"\*\*Две программы своей Сложности, (\d+) на уровень ниже, "
           r"([\d  ]+) на два ниже, ([\d  ]+) на три\*\*",
           [rows.get(4), rows.get(3), rows.get(2)], "лесенка слотов")
    scalar(r"На машине Сложности 5 запас — ([\d  ]+) единиц",
           rows.get(3), "запас машины Сложности 5")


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
print(f"сверено с таблицами статьи: {STATYA_ROWS} строк и одиночных чисел")
print(f"замечаний: {len(problems)}  "
      f"(S0: {sum(1 for p in problems if p[0]=='S0')}, "
      f"S1: {sum(1 for p in problems if p[0]=='S1')}, "
      f"S2: {sum(1 for p in problems if p[0]=='S2')}, "
      f"S3: {sum(1 for p in problems if p[0]=='S3')})")
sys.exit(1 if any(p[0] == "S0" for p in problems) else 0)
