#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка программ из данные/software.yaml.

    python скрипты/validate_software.py

Софт — самое лёгкое место для выдумки: у программы нет ни веса, ни урона,
которые бы её выдали, а «сложность 5, цена $750» выглядит правдоподобно
в любом тексте. Поэтому здесь три жёстких проверки уровня S0.

1. **Источник.** У каждой записи — книга и страница, проверяемые по
   `аудит/books_index/`. Без ссылки запись не считается.
2. **Третья редакция.** Программы GURPS Cyberpunk 3e отменены решением
   0090. Если их имена снова всплывут в данных — это ошибка, а не
   добавление: 3e источником не является (см. CLAUDE.md).
3. **Таблица стоимости.** Лесенка цен из Ultra-Tech стр. 25 проверяется
   на себя: каждая клетка ровно втрое или вдесятеро от соседней, а
   колонка следующего ТУ — десятая доля предыдущей. Опечатка в таблице
   тихо перекосила бы цены всей библиотеки.

Четвёртая проверка сверяет с данными **таблицы статьи**
`нетран/konsolnye-kovboi.md`: двенадцать программ нетрана, «Прочий софт»
и арифметику запаса. Статья набрана руками и разошлась бы молча
(решение 0094). Что сторож жив, показывает `скрипты/test_statya.py`.
"""
import re, sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
DATA = yaml.safe_load((ROOT / "данные" / "software.yaml").read_text(encoding="utf-8"))
META = DATA.get("meta", {})
PROGRAMS = DATA.get("programs", [])
TABLE = META.get("cost_table", {})
RAZDELY = META.get("razdely", {})
CAMPAIGN_TL = META.get("campaign_tl", 10)

SRC_RE = re.compile(r"(Ultra-Tech|Basic Set|Pyramid[^\s]*|Pyramid:.*?)\s+стр\.\s*\d+")

# Отменённые программы Третьей редакции — решение 0090.
TRETYA_REDAKCIYA = {
    "bloodhound", "confuse", "corrode", "crash", "crumble", "disguise",
    "erase", "flatline", "fuse", "misdirection", "regenerate", "sever",
    "watchdog", "codewall", "alarm", "trace",
}

# Навыки, к которым дефолтятся программы нетрана. Список закрытый:
# опечатка в имени навыка означает, что Ментор не найдёт его на листе.
NAVYKI = {
    "Computer Hacking", "Computer Programming", "Computer Operation",
    "Expert (Computer Security)", "Electronics Operation", "Cryptography",
}

problems = []


def bad(sev, key, msg):
    problems.append((sev, key, msg))


# ------------------------------------------------------------ записи

ids = [p.get("id") for p in PROGRAMS]
for dup in sorted({i for i in ids if ids.count(i) > 1}):
    bad("S0", dup, "повторяющийся id")

for prog in PROGRAMS:
    key = prog.get("id") or "<без id>"

    if not prog.get("name"):
        bad("S0", key, "нет русского имени")
    if not prog.get("name_en"):
        bad("S1", key, "нет английского имени — по нему ищут в книге")

    if key.lower() in TRETYA_REDAKCIYA or \
            str(prog.get("name_en", "")).lower() in TRETYA_REDAKCIYA:
        bad("S0", key, "программа Третьей редакции — отменена решением 0090")

    razdel = prog.get("razdel")
    if razdel not in RAZDELY:
        bad("S1", key, f"раздел '{razdel}' не описан в meta.razdely")

    src = prog.get("ref")
    if not src:
        bad("S0", key, "нет источника — программа не подтверждена книгой")
    elif not SRC_RE.search(str(src)):
        bad("S0", key, f"источник '{src}' без страницы — ссылку нельзя проверить")

    tl = prog.get("tl")
    if tl is None:
        bad("S1", key, "нет ТУ")

    lc = prog.get("lc")
    if lc is not None and not 0 <= lc <= 4:
        bad("S1", key, f"КЛ={lc} вне диапазона 0-4")

    # Цена
    rule = prog.get("cost_rule")
    if rule not in ("table", "fixed", "none"):
        bad("S0", key, f"cost_rule='{rule}' — бывает только table, fixed или none")
    if rule == "fixed" and prog.get("cost") is None:
        bad("S0", key, "cost_rule=fixed, но цены нет")
    if rule == "table":
        c = prog.get("base_complexity")
        if c is None:
            bad("S0", key, "цена по таблице, но нет base_complexity")
        else:
            tl_use = max(CAMPAIGN_TL, tl or CAMPAIGN_TL)
            if c not in (TABLE.get(tl_use) or {}):
                bad("S0", key, f"Сложности {c} нет в колонке ТУ{tl_use} таблицы цен")
    if rule == "none" and not prog.get("ne_naydeno"):
        bad("S1", key, "цены нет, но не сказано, что её нет в книге "
                       "(поле ne_naydeno)")

    # Нетран: режим, дефолты, базовая Сложность
    if razdel == "netrun":
        if prog.get("mode") not in ("single", "continuous", "both"):
            bad("S0", key, f"режим '{prog.get('mode')}' — бывает single, "
                           "continuous или both")
        defaults = prog.get("defaults") or []
        if not defaults:
            bad("S0", key, "программа нетрана без дефолтов")
        for d in defaults:
            if d.get("skill") not in NAVYKI:
                bad("S0", key, f"навык '{d.get('skill')}' не из известного списка")
            if not isinstance(d.get("mod"), int):
                bad("S0", key, f"модификатор дефолта у {d.get('skill')} не число")
        if prog.get("base_complexity") is None:
            bad("S0", key, "программа нетрана без базовой Сложности")
        if prog.get("lc") is not None:
            bad("S2", key, "у программ нетрана книга КЛ не даёт — "
                           "проставленный КЛ будет хоумрулом")

    # Черты у чипов покупаются очками — без описания состава запись пуста
    if razdel == "chipy" and not prog.get("traits"):
        bad("S1", key, "чип без описания черт — а они стоят очков персонажа")

    if not prog.get("text"):
        bad("S2", key, "нет описания")


# ------------------------------------------------- таблица стоимости

for tl, row in sorted(TABLE.items()):
    levels = sorted(row)
    for a, b in zip(levels, levels[1:]):
        if b != a + 1:
            bad("S1", f"cost_table[{tl}]", f"пропуск Сложности между {a} и {b}")
            continue
        ratio = row[b] / row[a] if row[a] else 0
        if not (2.9 < ratio < 3.4 or 9 < ratio < 11):
            bad("S0", f"cost_table[{tl}]",
                f"Сложность {a}→{b}: цена растёт в {ratio:g} раз, "
                "а лесенка книги идёт втрое-вдесятеро")

tls = sorted(TABLE)
for a, b in zip(tls, tls[1:]):
    if b != a + 1:
        continue
    common = set(TABLE[a]) & set(TABLE[b])
    for c in sorted(common):
        if TABLE[a][c] == 0:
            continue
        ratio = TABLE[a][c] / TABLE[b][c]
        if not 9 < ratio < 11:
            bad("S0", f"cost_table ТУ{a}/ТУ{b}",
                f"Сложность {c}: ${TABLE[a][c]:g} против ${TABLE[b][c]:g} — "
                "а с каждым ТУ софт дешевеет ровно вдесятеро "
                "(Ultra-Tech стр. 25)")


# ------------------------------------------- статья и данные не разошлись

# Статья `нетран/konsolnye-kovboi.md` — читаемый текст правил, и таблица
# двенадцати программ в ней написана руками (решение 0093). Значит она
# может разойтись с YAML на первой же правке Сложности или цены.
# Эта проверка не даёт разойтись молча: имя, базовая Сложность и цена
# на ТУ кампании сверяются построчно.
STATYA = ROOT / "нетран" / "konsolnye-kovboi.md"
# Тест проверки (`test_statya.py`) подсовывает порченую копию статьи:
# зелёный валидатор ничего не доказывает, пока не показано, что он
# краснеет от подложенной ошибки.
if "--statya" in sys.argv:
    STATYA = Path(sys.argv[sys.argv.index("--statya") + 1])
if STATYA.exists():
    text = STATYA.read_text(encoding="utf-8")
    tl = CAMPAIGN_TL
    row = re.compile(
        r"^\|\s*\*\*(?P<ru>[^*]+)\*\*\s*\((?P<en>[^)]+)\)\s*\|"
        r"[^|]*\|[^|]*\|\s*(?P<c>\d+)\s*\|\s*\$(?P<cost>[\d  ]+)\s*\|",
        re.M)
    v_yaml = {p["name_en"]: p for p in PROGRAMS if p.get("razdel") == "netrun"}
    found = set()
    for m in row.finditer(text):
        en = m.group("en").strip()
        prog = v_yaml.get(en)
        if not prog:
            continue
        found.add(en)
        c = int(m.group("c"))
        if c != prog["base_complexity"]:
            bad("S0", f"статья/{en}", f"базовая Сложность {c}, "
                                      f"в данных {prog['base_complexity']}")
        cost = int(m.group("cost").replace(" ", "").replace(" ", ""))
        row_tbl = TABLE.get(max(tl, prog.get("tl", tl))) or {}
        want = row_tbl.get(prog["base_complexity"])
        if want is not None and cost != want:
            bad("S0", f"статья/{en}", f"цена ${cost}, по таблице ${want:g} "
                                      f"на ТУ{tl}")
        if prog["name"] != m.group("ru").strip():
            bad("S1", f"статья/{en}", f"имя «{m.group('ru').strip()}», "
                                      f"в данных «{prog['name']}»")
    missing = sorted(set(v_yaml) - found)
    if missing:
        bad("S0", "статья", "в таблице статьи нет программ: "
                            + ", ".join(missing))

    # --- «Прочий софт»: книжные программы Ultra-Tech, которые деккер
    # покупает наравне с боевым набором. Строка статьи собирает по
    # нескольку записей данных сразу («ломаный / с акцентом / родной»),
    # поэтому сопоставление задано списком, а не выводится из текста.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from render_gmentor_software import cost_of

    PROCHIY = {
        "Дешифратор": ["decryption"],
        "Свой-чужой": ["iff_comm"],
        "Переводчик (ломаный / с акцентом / родной)":
            ["translator_broken", "translator_accented", "translator_native"],
        "Верификатор": ["verifier"],
        "Усиление зрения": ["visual_enhancement"],
        "Подмена лица": ["video_masking"],
        "Базовая / полная / тотальная нейро-ВР":
            ["basic_neural_vr", "full_neural_vr", "total_vr"],
        "Проигрыватель сэнси": ["sensie_player"],
        "Силуэт": ["silhouette"],
        "Наведение": ["targeting_3", "targeting_4"],
        "Тактическая сеть": ["tacnet_5", "tacnet_6"],
        "Рабочий пакет (хороший / отличный)":
            ["software_tool_good", "software_tool_fine"],
    }
    BY_ID = {p.get("id"): p for p in PROGRAMS}

    def _money(s):
        s = s.replace(" ", " ").replace(" ", "").replace("$", "").strip()
        try:
            return float(s)
        except ValueError:
            return None

    seen = set()
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip().strip("*").strip()
                 for c in line.strip().strip("|").split("|")]
        if len(cells) != 6 or cells[0] not in PROCHIY:
            continue
        label = cells[0]
        seen.add(label)
        ids = PROCHIY[label]
        comps = [c.strip() for c in cells[1].split("/")]
        costs = [c.strip() for c in cells[2].split("/")]
        if len(comps) != len(ids) or len(costs) != len(ids):
            bad("S0", f"статья/{label}", f"в строке {len(comps)} Сложностей "
                                         f"и {len(costs)} цен на {len(ids)} "
                                         "записей данных")
            continue
        for pid, sc, sm in zip(ids, comps, costs):
            prog = BY_ID.get(pid)
            if prog is None:
                bad("S0", f"статья/{label}", f"записи '{pid}' нет в данных")
                continue
            try:
                got_c = int(sc)
            except ValueError:
                got_c = None
            if got_c != prog["base_complexity"]:
                bad("S0", f"статья/{pid}", f"Сложность «{sc}», в данных "
                                           f"{prog['base_complexity']}")
            want = cost_of(prog, TABLE, CAMPAIGN_TL)
            got = _money(sm)
            if want is not None and (got is None or abs(got - want) > 0.005):
                bad("S0", f"статья/{pid}", f"цена «{sm}», по данным ${want:g} "
                                           f"на ТУ{CAMPAIGN_TL}")
    for label in PROCHIY:
        if label not in seen:
            bad("S1", "статья", f"строки «{label}» нет в таблице «Прочий софт»")

    # --- арифметика запаса: сколько занимают все двенадцать программ
    # нетрана на базовой Сложности, переведённое в «единицы Сложности 3».
    # Число посчитано в прозе руками, и пересчитывать его при каждой
    # правке Сложности никто не станет — поэтому считает валидатор.
    flat = re.sub(r"\s+", " ", text)
    m = re.search(r"занимают ([\d  ]+) единиц из ([\d  ]+)", flat)
    if not m:
        bad("S1", "статья", "фразы про запас в единицах Сложности 3 нет — "
                            "проверять стало нечего")
    else:
        units = sum(10 ** (p["base_complexity"] - 3)
                    for p in PROGRAMS if p.get("razdel") == "netrun")
        want = round(units)
        got = _money(m.group(1))
        if got != want:
            bad("S0", "статья", f"двенадцать программ занимают «{m.group(1)}» "
                                f"единиц, пересчёт даёт {want}")
else:
    bad("S1", "статья", "нетран/konsolnye-kovboi.md не найдена — "
                        "статья правил пропала")


# ------------------------------------------- собранная библиотека

# Библиотека — файл генерируемый, поэтому её здесь не собирают, а лишь
# осматривают, если она уже лежит. Ровно та же логика, что в test_gmentor.py:
# зелёный валидатор данных ничего не говорит о том, доехали ли данные
# до Ментора в годном виде.
EQP = ROOT / "каталог" / "gmentor" / "programmy.eqp"
if EQP.exists():
    lib = EQP.read_text(encoding="utf-8")
    if "None" in lib:
        bad("S1", "programmy.eqp", "в библиотеке есть слово None — "
                                   "пустое поле вместо прочерка")
    items = lib.count("<equipment version")
    stupeni = META.get("netrun_stupeni", 3)
    ozhidaem = (sum(1 for p in PROGRAMS if p.get("razdel") == "netrun") * stupeni
                + sum(1 for p in PROGRAMS if p.get("razdel") != "netrun"))
    if items != ozhidaem:
        bad("S1", "programmy.eqp",
            f"в библиотеке {items} позиций, а из данных выходит {ozhidaem} — "
            "пересобери: python скрипты/render_gmentor_software.py")
    if lib.count("<reference>") != items:
        bad("S1", "programmy.eqp", "не у каждой позиции проставлен источник")
    if lib.count("<notes>") < items:
        bad("S1", "programmy.eqp", "не у каждой позиции проставлена заметка")


# ------------------------------------------------------------ вывод

order = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}
problems.sort(key=lambda p: (order.get(p[0], 9), str(p[1])))
for sev, key, msg in problems:
    print(f"[{sev}] {key}: {msg}")

by_razdel = {}
for p in PROGRAMS:
    by_razdel[p.get("razdel")] = by_razdel.get(p.get("razdel"), 0) + 1
print(f"\nпроверено программ: {len(PROGRAMS)} ("
      + ", ".join(f"{RAZDELY.get(k, k)}: {v}" for k, v in sorted(by_razdel.items()))
      + ")")
print(f"замечаний: {len(problems)}  "
      f"(S0: {sum(1 for p in problems if p[0]=='S0')}, "
      f"S1: {sum(1 for p in problems if p[0]=='S1')}, "
      f"S2: {sum(1 for p in problems if p[0]=='S2')})")
sys.exit(1 if any(p[0] == "S0" for p in problems) else 0)
