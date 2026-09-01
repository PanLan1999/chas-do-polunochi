#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Разовый перенос каталога хрома из прозы в данные/implants.yaml.

    python скрипты/transfer_implants.py --stats        # что получится
    python скрипты/transfer_implants.py --out ФАЙЛ     # записать

## Почему скриптом

Так же, как с оружием: «86 строк вручную это свои ошибки поверх авторских»
(данные/weapons.yaml). В каталоге хрома 16 файлов и под сотню статблоков,
написанных за годы в трёх разных манерах — русской, английской и смешанной.
Руками это не переносится без потерь.

Скрипт **не чинит ничего**. Значения переносятся как есть, включая заведомо
неверные: расхождения ловит валидатор, а правка идёт через запись
в решения/. Где значение не удалось прочитать — стоит пропуск и пометка
needs_review, а не догадка.

## Что здесь трудного

Каталог не единообразен:

    цена        $9,000   |   5.000$   |   Цена: 7.000$   |   $ 15.000 за ед.
    очки        18 points.  |  Итого: 120 Очков  |  Total: 94 points  |  11 Очков
    класс       LC3  |  КЛ 4  |  КЛ3
    операция    Radical procedure  |  Радикальная операция  |  небольшая операция
    ТУ          (TL10)  |  (ТУ10)

Разделитель тысяч — и запятая, и точка. Поэтому «5.000$» это пять тысяч,
а не пять долларов, и цена читается как «цифры без разделителей».

## Один запуск, не конвейер

Файл данные/implants.yaml после переноса ведётся руками: в него уже
вложена ручная разборка рук на черты (решение 0006), и перегенерация
её затрёт. Скрипт нужен для повторяемости и для того, чтобы перенос
можно было проверить, а не для еженедельного прогона.
"""
import re, sys, argparse, unicodedata
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "каталог" / "хром"
CUR = ROOT / "данные" / "implants.yaml"

# Файл каталога -> часть тела. Это и есть категории: их задал автор,
# разложив хром по частям тела, и выдумывать поверх свои незачем.
PART = {
    "01-ruki": ("arms", "Руки"),
    "02-nogi": ("legs", "Ноги"),
    "03-organy-chuvstv": ("senses", "Органы чувств"),
    "04-vnutrennie-organy": ("organs", "Внутренние органы"),
    "05-rot-golos": ("mouth", "Рот и голос"),
    "06-svyaz": ("comms", "Связь"),
    "07-myshcy": ("muscles", "Мышечная масса"),
    "08-sustavy": ("joints", "Суставы"),
    "09-bronya-kozha": ("skin", "Броня и кожа"),
    "10-oruzhie": ("weapons", "Встроенное оружие"),
    "11-cns": ("cns", "Центральная нервная система"),
    "12-endokrin": ("endocrine", "Эндокринная система"),
    "13-volosy": ("hair", "Волосы"),
    "14-skelet": ("skeleton", "Скелет"),
    "15-vneshnost": ("appearance", "Внешность"),
    "16-mozg": ("brain", "Мозг"),
}

# Маркер ТУ. Хвост внутри скобки бывает каким угодно: «(TL9**)»,
# «(TL10 -)», «(ТУ10^)». Если его не допустить, граница записи не находится
# и статблок соседа затекает в предыдущий — так теряли счёт четыре записи.
TL = re.compile(r"\((?:TL|ТУ)\s*(\d{1,2})\s*[^)\d]{0,4}\)", re.I)
STATS = re.compile(r"(?:Statistics|Статистика|Статистикa)\s*:?\s*", re.I)
BRACKET = re.compile(r"\[(-?\d+)\]")
POINTS = re.compile(
    r"(?:Итого|Total)\s*:?\s*(-?\d+)\s*(?:points?|очк\w*|Очк\w*)"
    r"|(-?\d+)\s*(?:points?\.|[Оо]чк\w*)", re.I)
COST = re.compile(r"\$\s*([\d][\d .,]*)|([\d][\d .,]*)\s*\$")
LC = re.compile(r"(?:LC|КЛ)\s*:?\s*(\d)", re.I)
PROC_EN = re.compile(r"(one|two|three|\d+)?\s*(simple|minor|major|radical)\s*"
                     r"procedures?", re.I)
PROC_RU = re.compile(r"(радикальн\w+|серьёзн\w+|серьезн\w+|больш\w+|"
                     r"небольш\w+|мал\w+|прост\w+)\s+операц\w+", re.I)
RU_PROC = {"радикальн": "radical", "серьёзн": "major", "серьезн": "major",
           "больш": "major", "небольш": "minor", "мал": "minor",
           "прост": "simple"}
NUMWORD = {"one": 1, "two": 2, "three": 3}


def clean(s):
    s = unicodedata.normalize("NFC", s)
    return re.sub(r"\s+", " ", s.replace(" ", " ")).strip()


def money(tok):
    """«5.000», «9,000», «15.000 за ед.» -> 5000, 9000, 15000."""
    digits = re.sub(r"[^\d]", "", tok.split("за")[0])
    return int(digits) if digits else None


def strip_md(s):
    return clean(re.sub(r"[*_`]+", " ", s))


def entry_name(par):
    """Имя изделия — то, что стоит до маркера ТУ."""
    m = TL.search(par)
    head = strip_md(par[:m.start()]) if m else strip_md(par)
    head = re.split(r"(?<=[a-zа-я])\s*[-–—]\s+", head)[0]
    return head.strip(" -–—:*")


def split_multi(par):
    """Разрезать абзац, если в нём подряд идут ДВА статблока.

    Часть записей автор не отбил пустой строкой, и тогда скобки соседа
    затекали в предыдущую запись: у «Bionic Ear» так набегали скобки
    следующих «Bionic Ears», и сумма переставала сходиться. Резать по
    звёздочкам нельзя — имена вида «**Tescler**** Bob (TL9)» рвутся
    посередине. Поэтому режем по маркеру ТУ, отступая назад к началу
    имени: до точки, до закрывающей скобки или до начала жирного куска.
    """
    marks = [m.start() for m in TL.finditer(par)]
    # Часть записей представляется вообще без маркера ТУ: «**Two Bionic
    # Legs** Statistics: …». Жирное имя, за которым сразу идёт слово
    # Statistics, — такая же граница.
    marks += [m.start() for m in
              re.finditer(r"\*\*[^*\n]{3,50}\*\*\s*(?:Statistics|Статистика)",
                          par)]
    marks = sorted(set(marks))
    if len(marks) < 2:
        return [par]
    cuts = []
    for pos in marks[1:]:
        back = par[max(0, pos - 70):pos]
        # начало имени — после конца предыдущего предложения
        b = max(back.rfind(". "), back.rfind(".*"), back.rfind(") "),
                back.rfind("! "), back.rfind("? "))
        start = pos - len(back) + (b + 1 if b >= 0 else 0)
        if start > (cuts[-1] if cuts else 0):
            cuts.append(start)
    out, prev = [], 0
    for c in cuts + [len(par)]:
        chunk = par[prev:c].strip()
        if chunk:
            out.append(chunk)
        prev = c
    return out


def parse_file(path):
    part, part_ru = PART[path.stem]
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"^####.*$", "", text, flags=re.M)      # заголовок раздела
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    paras = [x for p in paras for x in split_multi(p)]

    out = []
    for p in paras:
        par = clean(p)
        if not par:
            continue
        # Запись начинается либо маркером ТУ, либо жирным именем, за которым
        # сразу идёт слово Statistics: «**Two Bionic Legs** Statistics: …».
        # Второй вид ТУ не несёт — он наследует его у предыдущей записи.
        starts_entry = bool(TL.search(par[:200])) or bool(
            re.match(r"\s*\*\*[^*\n]{3,60}\*\*\s*(?:Statistics|Статистика)", par))
        if not starts_entry and out:
            # продолжение предыдущей записи: у части статблоков «Statistics»
            # вынесено в отдельный абзац (TETRACORTEX, MERCEL)
            out[-1]["_raw"] += " " + par
            continue
        if not starts_entry:
            continue
        out.append({"_raw": par, "part": part, "part_ru": part_ru})

    rows, last_tl = [], None
    for e in out:
        raw = e["_raw"]
        mtl = TL.search(raw)
        tl = int(mtl.group(1)) if mtl else last_tl
        if mtl:
            last_tl = tl
        name = entry_name(raw)
        if not name or len(name) > 70:
            continue

        ms = STATS.search(raw)
        stats = clean(raw[ms.end():]) if ms else ""
        brackets = [int(x) for x in BRACKET.findall(stats)]

        pts = None
        for m in POINTS.finditer(stats):
            pts = int(m.group(1) or m.group(2))
            break

        cost = None
        mc = COST.search(stats or raw)
        if mc:
            cost = money(mc.group(1) or mc.group(2))
        lcm = LC.search(stats or raw)
        lc = int(lcm.group(1)) if lcm else None

        procs = []
        for m in PROC_EN.finditer(raw):
            n = m.group(1)
            procs.append((m.group(2).lower(),
                          NUMWORD.get((n or "").lower(),
                                      int(n) if n and n.isdigit() else 1)))
        if not procs:
            for m in PROC_RU.finditer(raw):
                w = m.group(1).lower()
                for k, v in RU_PROC.items():
                    if w.startswith(k):
                        procs.append((v, 1))
                        break

        rows.append({
            "name": name, "tl": tl, "part": e["part"], "part_ru": e["part_ru"],
            "stats_raw": stats[:600], "brackets": brackets, "points": pts,
            "cost": cost, "lc": lc, "procedures": procs,
            "has_stats": bool(ms),
        })
    return rows


def slugify(name, part):
    s = name.lower()
    tr = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
          "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
          "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
          "ф": "f", "х": "h", "ц": "c", "ч": "ch", "ш": "sh", "щ": "sch",
          "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya"}
    s = "".join(tr.get(ch, ch) for ch in s)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return (s or part)[:52]


BOOK_FILE = ROOT / "данные" / "book_implants.yaml"
# Плата хирургу, Ultra-Tech стр. 207. Лежит в book_implants.yaml, читается
# оттуда: держать две копии одной таблицы — способ однажды разойтись.
def surgery_fees():
    if not BOOK_FILE.exists():
        return {}
    d = yaml.safe_load(BOOK_FILE.read_text(encoding="utf-8")) or {}
    tbl = ((d.get("rules") or {}).get("procedures") or {}).get("table") or {}
    return {k: v.get("fee") for k, v in tbl.items()}


def book_index():
    """Книжные статблоки по нормализованному имени."""
    if not BOOK_FILE.exists():
        return {}
    d = yaml.safe_load(BOOK_FILE.read_text(encoding="utf-8")) or {}
    out = {}
    for r in d.get("implants") or []:
        out[re.sub(r"[^a-z0-9]", "", r["name"].lower())] = r
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    ap.add_argument("--stats", action="store_true")
    a = ap.parse_args()

    files = sorted(SRC.glob("*.md"))
    all_rows, per_file = [], []
    for f in files:
        if f.stem not in PART:
            print(f"  ПРОПУЩЕН неизвестный файл: {f.name}")
            continue
        rows = parse_file(f)
        per_file.append((f.name, rows))
        all_rows += rows

    # уникальные id
    used = {}
    for r in all_rows:
        base = slugify(r["name"], r["part"])
        n = used.get(base, 0) + 1
        used[base] = n
        r["id"] = base if n == 1 else f"{base}-{n}"

    print(f"{'файл':<28}{'записей':>8}{'со статблоком':>15}{'сумма≠итог':>12}")
    bad_sum = 0
    for fn, rows in per_file:
        s = sum(1 for r in rows if r["brackets"])
        b = sum(1 for r in rows if r["brackets"] and r["points"] is not None
                and sum(r["brackets"]) != r["points"])
        bad_sum += b
        print(f"{fn:<28}{len(rows):>8}{s:>15}{b:>12}")
    print(f"{'ИТОГО':<28}{len(all_rows):>8}"
          f"{sum(1 for r in all_rows if r['brackets']):>15}{bad_sum:>12}")

    miss = [r for r in all_rows if r["points"] is None]
    print(f"\nбез очков: {len(miss)}, без цены: "
          f"{sum(1 for r in all_rows if r['cost'] is None)}, без LC: "
          f"{sum(1 for r in all_rows if r['lc'] is None)}, без операции: "
          f"{sum(1 for r in all_rows if not r['procedures'])}, без ТУ: "
          f"{sum(1 for r in all_rows if r['tl'] is None)}")

    if a.stats:
        print("\n--- записи без очков ---")
        for r in miss[:40]:
            print(f"  {r['part']:<10}{r['name'][:56]}")

    if a.out:
        emit(all_rows, Path(a.out))
        print(f"\nзаписано: {a.out}")


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def emit(rows, out):
    """Итоговый каталог: категории, привязка к книге, цена с установкой.

    Ручную разборку на черты (решение 0006) переносим как есть: она
    дороже машинной и затирать её нельзя."""
    fees = surgery_fees()
    book = book_index()
    keep = yaml.safe_load(CUR.read_text(encoding="utf-8")) if CUR.exists() else {}
    hand_rows = [r for r in (keep.get("implants") or []) if r.get("traits")]

    # Сопоставление идёт по ИМЕНИ, а не по id: машинный slug считается от
    # русского имени в прозе, ручной — от английского, и они не совпадают.
    # Потерять ручную разборку нельзя, поэтому неопознанные ручные записи
    # всё равно попадают в файл.
    def norm(s):
        return re.sub(r"[^a-zа-я0-9]", "", str(s or "").lower())

    hand = {}
    for r in hand_rows:
        for key in (r.get("name"), r.get("name_ru"), r.get("id")):
            if key:
                hand[norm(key)] = r
    emitted = set()

    L = ["# Импланты — единственный источник истины по цифрам.",
         "# Таблицы в каталог/хром/*.md генерирует скрипты/render_implants.py",
         "#",
         "# Очковая стоимость несёт двойную нагрузку: она не тратится при",
         "# создании персонажа (решение 0001), но копится в счётчике",
         "# киберпсихоза. Ошибка в скобке бьёт дважды.",
         "#",
         "# ПЕРЕНОС из прозы каталога сделан скриптом transfer_implants.py",
         "# (решение 0022), как и у оружия. Значения перенесены КАК ЕСТЬ,",
         "# включая заведомо неверные. Правки — только через решения/.",
         "#",
         "# ДВЕ ЦЕНЫ, и это книжное различие (Ultra-Tech стр. 207):",
         "#   cost        — цена самого изделия",
         "#   install     — счёт клиники за операцию, по её типу и числу",
         "#   cost_total  — сколько на самом деле платит персонаж",
         "",
         "meta:",
         "  campaign_tl: 10",
         "  points_are_madness: true",
         "  surgery_levels: [simple, minor, major, radical]",
         "  # Ultra-Tech стр. 207. Источник — данные/book_implants.yaml,",
         "  # rules.procedures; здесь копия, чтобы файл читался целиком.",
         "  surgery_fees:"]
    for k in ("simple", "minor", "major", "radical"):
        if fees.get(k) is not None:
            L.append(f"    {k}: {fees[k]}")

    parts = []
    for r in rows:
        if (r["part"], r["part_ru"]) not in parts:
            parts.append((r["part"], r["part_ru"]))
    L.append("  parts:")
    for k, ru in parts:
        L.append(f"    {k}: {q(ru)}")
    L += ["", "implants:"]

    for r in sorted(rows, key=lambda x: (x["part"], x["tl"] or 0, x["name"])):
        L.append("")
        h = hand.get(norm(r["name"])) or hand.get(norm(r["id"]))
        if h is not None and id(h) not in emitted:
            emitted.add(id(h))
            L.append("  # разобран на черты вручную — решение 0006")
            dump = yaml.safe_dump([h], allow_unicode=True,
                                  sort_keys=False).rstrip()
            for ln in dump.split("\n"):
                L.append("  " + ln)
            continue
        if h is not None:
            continue
        b = book.get(re.sub(r"[^a-z0-9]", "", r["name"].lower()))
        L.append(f"  - id: {r['id']}")
        L.append(f"    name: {q(r['name'])}")
        L.append(f"    part: {r['part']}")
        if r["tl"] is not None:
            L.append(f"    tl: {r['tl']}")
        if b:
            L.append(f"    source: {{book: ultra-tech, page: {b['page']}}}"
                     f"   # книжный статблок {b['name']}")
        if r["points"] is not None:
            L.append(f"    points: {r['points']}")
        if r["brackets"]:
            note = ("" if r["points"] is None or sum(r["brackets"]) == r["points"]
                    else f"   # сумма {sum(r['brackets'])} != итог {r['points']}")
            L.append("    brackets: ["
                     + ", ".join(str(x) for x in r["brackets"]) + "]" + note)
        if r["cost"] is not None:
            L.append(f"    cost: {r['cost']}")
        if r["lc"] is not None:
            L.append(f"    lc: {r['lc']}")
        if r["procedures"]:
            lvl, cnt = r["procedures"][0]
            L.append(f"    surgery: {{level: {lvl}, count: {cnt}}}")
            fee = fees.get(lvl)
            if fee:
                L.append(f"    install: {fee * cnt}")
                if r["cost"] is not None:
                    L.append(f"    cost_total: {r['cost'] + fee * cnt}")
        why = []
        if not r["has_stats"]:
            why.append("нет строки Statistics")
        if r["points"] is None:
            why.append("не прочитаны очки")
        if r["cost"] is None:
            why.append("не прочитана цена")
        if not r["procedures"]:
            why.append("не прочитан тип операции")
        if (r["brackets"] and r["points"] is not None
                and sum(r["brackets"]) != r["points"]):
            why.append("сумма скобок не сходится с итогом")
        if why:
            L.append("    needs_review: true")
            L.append(f"    review_reason: {q('; '.join(why))}")
        if r["stats_raw"]:
            L.append(f"    stats_raw: {q(r['stats_raw'])}")

    # Ручные записи, которым не нашлось пары в прозе, — всё равно в файл.
    lost = [h for h in hand_rows if id(h) not in emitted]
    if lost:
        L += ["", "  # --- разобраны вручную, пары в прозе каталога не нашлось"]
        for h in lost:
            L.append("")
            for ln in yaml.safe_dump([h], allow_unicode=True,
                                     sort_keys=False).rstrip().split("\n"):
                L.append("  " + ln)
        print(f"ручных записей без пары в прозе: {len(lost)} — "
              + ", ".join(h["id"] for h in lost))

    out.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
