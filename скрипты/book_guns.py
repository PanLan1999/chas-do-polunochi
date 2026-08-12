#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Книжные статблоки оружия — разбор сводных таблиц Weapon Tables.

Steve Jackson Games издала две отдельные книжки-приложения, где таблицы
High-Tech и Ultra-Tech собраны без прозы: «High-Tech Weapon Tables» и
«Ultra-Tech Weapon Tables». Для машинного разбора это подарок. В основных
книгах таблица разорвана колонками и врезками, и прежний разбор регулярным
выражением вытаскивал 185 строк из примерно четырёхсот — остальное молча
терялось. Здесь каждый статблок лежит одной строкой, с явной шапкой
столбцов и явным заголовком навыка над каждой таблицей.

## Почему разбор идёт справа налево

Слева поля переменной длины: имя из одного-четырёх слов, за ним патрон
через запятую, за ним урон, который тоже бывает из нескольких кусков
(«5d(0.5) pi+», «6d x10(3) burn», «HT-5 aff (3 yd)»). Слева регулярное
выражение обязано угадывать границы и ошибается.

Справа поля жёсткие и по одному токену: LC, цена, Rcl, Bulk, ST, Shots,
RoF, вес, дальность, Acc. Отсчитав восемь токенов с конца, получаем
границу между «формой» и «именем с уроном» точно, без угадывания.

## Почему PDF, а не аудит/books_index/

Индекс собирается для поиска правила по тексту, и порядок чтения в нём
подчинён прозе: страница делится на колонки, каждая читается целиком.
Для таблицы это губительно — заголовок «GUNS (PISTOL)» и строки его
таблицы оказываются в разных областях и разъезжаются. Замер: при чтении
из индекса пистолетов выходит 68 против 87, а в разделе ПП появляется
ствол весом 20 фунтов. Класс оружия задаётся заголовком, и если заголовок
уехал, ошибаются все модели, которые считаются по классу.

Поэтому таблицы читаются из PDF тем же сборщиком строк, что и в
индексаторе (`index_books.table_rows`): куски с одинаковой высотой,
слева направо. Порядок при этом — порядок страницы, и заголовок всегда
стоит перед своими строками.

## Что здесь НЕ делается

Модуль ничего не решает и ничего не считает — только читает. Модели
(ST, Bulk, Acc, цена) выводит скрипты/derive_form.py, лесенку патронов —
скрипты/derive_cartridges.py. Разделение нужно, чтобы разбор книг
чинился в одном месте, а не в трёх.

    python скрипты/book_guns.py           # сводка по разбору
    python скрипты/book_guns.py --dump PISTOL
"""
import re, sys, unicodedata, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "books"

# Сводные таблицы. Основные книги намеренно НЕ читаются: те же статблоки
# лежат здесь целиком и в разобранном виде, а разбор двух источников сразу
# даёт задвоение с расхождениями в одну-две единицы (разная вёрстка ломает
# по-разному) и спор о том, какая строка правильная.
BOOKS = ("GURPS 4E High-Tech Weapon Tables.pdf",
         "GURPS 4E Ultra-Tech Weapon Tables.pdf")

# Заголовок навыка стоит над каждой таблицей и задаёт класс оружия. Опознаётся
# он не по списку навыков, а по хвосту «(DX-4…)» или «(IQ-5…)»: список пришлось
# бы держать полным, а он не полон никогда. Один раз это уже стоило разбора:
# заголовок «ARTILLERY (CANNON) (IQ-5) for indirect fire» в списке не значился,
# и пушки калибра 125 мм досчитались в ручные пулемёты — с весом 4180 фунтов.
#
# Заголовок без специализации («THROWING (DX-3)») тоже опознаётся: важно не
# столько знать его класс, сколько понимать, что таблица сменилась.
SKILL = re.compile(
    r"^([A-Z][A-Z /&.'-]{2,}?)(?:\s*\(([A-Z][A-Z /&.'-]+?)\))?"
    r"\s*\((?:DX|IQ)-\d")
HEADER = re.compile(r"^TL\s+Weapon\s+Damage\s+Acc\s+Range")

# Класс задаётся ПАРОЙ «навык + специализация», а не одной специализацией.
# BEAM WEAPONS (PISTOL) — лазерный пистолет, GUNS (PISTOL) — обычный, и
# мерить их одной моделью нельзя: у лазера вместо магазина ячейка питания,
# а вес и цена живут по другим законам. На этом разбор один раз уже
# ошибся: лучевое втекло в пистолеты и утащило вес вниз до 0.02 фунта.
CLASS_OF = {
    ("GUNS", "PISTOL"): "PISTOL", ("GUNS", "SMG"): "SMG",
    ("GUNS", "RIFLE"): "RIFLE", ("GUNS", "SHOTGUN"): "SHOTGUN",
    # GUNS (LIGHT MACHINE GUN) в Ultra-Tech и GUNS (LMG) в High-Tech — одно
    ("GUNS", "LMG"): "LMG", ("GUNS", "LIGHT MACHINE GUN"): "LMG",
    ("GUNNER", "MACHINE GUN"): "MACHINE GUN",
    ("GUNNER", "CANNON"): "CANNON", ("GUNS", "CANNON"): "CANNON",
    ("ARTILLERY", "CANNON"): "CANNON",
    ("GUNS", "MUSKET"): "MUSKET", ("GUNS SPORT", "MUSKET"): "MUSKET",
    ("GUNS SPORT", "PISTOL"): "PISTOL", ("GUNS", "GYROC"): "GYROC",
    ("GUNS", "GRENADE LAUNCHER"): "GRENADE LAUNCHER",
    ("GUNNER", "GRENADE LAUNCHER"): "GRENADE LAUNCHER",
    ("GUNS", "LAW"): "LAW", ("GUNNER", "ROCKETS"): "ROCKETS",
    ("BEAM WEAPONS", "PISTOL"): "BEAM PISTOL",
    ("BEAM WEAPONS", "RIFLE"): "BEAM RIFLE",
    ("BEAM WEAPONS", "PROJECTOR"): "BEAM PROJECTOR",
    ("GUNNER", "BEAMS"): "BEAM HEAVY",
    ("LIQUID PROJECTOR", "SPRAYER"): "SPRAYER",
    ("LIQUID PROJECTOR", "SQUIRT GUN"): "SPRAYER",
}
# Огнестрел, который меряется одной моделью формы. Гранатомёты, ракеты и
# лучевое сюда не входят: у них другая физика и другие правила.
FIREARM = ("PISTOL", "SMG", "RIFLE", "SHOTGUN", "LMG", "MACHINE GUN", "CANNON")

DMG_START = re.compile(r"^(\d+d|HT-\d|spec)")
DMG_RE = re.compile(
    r"^(?P<dice>\d+)d(?P<mod>[+-]\d+)?"
    r"(?:\s*x\s*(?P<mult>[\d.]+))?"
    r"(?:\s*\((?P<div>[\d.]+)\))?\s*"
    r"(?P<type>pi--|pi-|pi\+\+|pi\+|pi|cr|imp|cut|burn|tox|aff|fat|corr|"
    r"cr ex|burn ex)?")
# 7.62x51mm, .45 ACP, 12G, 10mmCLP, .50 BMG
CART_RE = re.compile(r"^(?:[\d.]+\s*x\s*\d+\s*mm|[\d.]+\s*mm[A-Za-z]{0,6}|"
                     r"\.\d+[A-Za-z0-9 .&/-]{0,14}|\d+G|[\d.]+\s*in\.?)$")


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    for a, b in (("¥", "x"), ("×", "x"), ("–", "-"),
                 ("—", "-"), ("’", "'"), ("½", "0.5")):
        s = s.replace(a, b)
    return s


def _num(tok):
    """Число из токена: «1,500» -> 1500, «-» и «var.» -> None."""
    t = str(tok).replace(",", "").strip()
    m = re.match(r"^-?[\d.]+", t)
    if not m or m.group(0) in ("-", "."):
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def _range(tok):
    """«750/2,900» -> (750, 2900). Мили разворачиваются в ярды."""
    t = tok.replace(",", "")
    mi = "mi" in t
    t = re.sub(r"\s*(mi\.?|yd s?|yds?)\s*$", "", t)
    if "/" not in t:
        return (None, None)
    a, b = t.split("/", 1)
    ra, rb = _num(a), _num(b)
    k = 1760 if mi else 1
    return (ra * k if ra else None, rb * k if rb else None)


def _weight(tok):
    """«7.3/1» -> (7.3, 1.0) вес пустого и вес боекомплекта.

    У лучевого второе поле — не вес, а тип ячейки питания: «5/C», «8/Dp».
    Такую строку отдаём как вес без боекомплекта, но с пометкой ячейки."""
    t = tok.replace(",", "")
    if "/" not in t:
        return (_num(t), None, None)
    a, b = t.split("/", 1)
    if re.fullmatch(r"\d*[A-F]p?", b.strip()):
        return (_num(a), None, b.strip())
    return (_num(a), _num(b), None)


def _shots(tok):
    """«30+1(3)» -> (30, 1). Первое — магазин, второе — патрон в стволе."""
    t = tok.replace(",", "")
    m = re.match(r"^([\d.]+)(?:\+(\d+))?", t)
    if not m:
        return (None, 0)
    return (_num(m.group(1)), int(m.group(2) or 0))


def _cost(tok):
    """«$950/$34» -> (950, 34). Второе число — цена снаряжённого магазина."""
    nums = re.findall(r"\$([\d,]+(?:\.\d+)?)", tok)
    if not nums:
        return (None, None)
    a = float(nums[0].replace(",", ""))
    b = float(nums[1].replace(",", "")) if len(nums) > 1 else None
    return (a, b)


def _st(tok):
    """«9†» -> (9, 'two_handed'). B — сошки, M — станок, † — двуручный.

    Сошки и упор в плечо снимают нагрузку с рук одинаково, поэтому в модели
    это один хват. На этом уже спотыкались: пометку B забыли, и пулемёты
    поехали проверяться как пистолеты."""
    n = _num(tok)
    grip = ("mounted" if "M" in tok else
            "two_handed" if ("†" in tok or "B" in tok) else "one_handed")
    return (int(n) if n else None, grip)


def _dmg(s):
    """Средний урон, делитель брони и класс поражения."""
    m = DMG_RE.match(s.strip())
    if not m or not m.group("dice"):
        return None
    avg = (int(m.group("dice")) * 3.5 + int(m.group("mod") or 0))
    if m.group("mult"):
        avg *= float(m.group("mult"))
    return {"avg": avg, "div": float(m.group("div") or 1),
            "type": m.group("type") or ""}


def parse_row(line, skill=""):
    """Один статблок. Возвращает None, если строка не статблок."""
    s = norm(line).strip()
    notes = ""
    m = re.search(r"\s(\[[\d,\s\]\[]+\])\s*$", s)
    if m:
        notes = m.group(1)
        s = s[:m.start()].strip()

    # В паре строк вёрстка съела пробел между патроном и уроном:
    # «Gauss Shotgun Pistol, 18.5mm8d pi++». Разнимаем — иначе статблок
    # молча выпадает из выборки.
    s = re.sub(r"(?<=[a-zA-Z])(?=\d+d[-+\d]*\s)", " ", s, count=1)

    toks = s.split()
    if len(toks) < 12:
        return None
    # «17/50 mi.» — единица измерения отдельным токеном; приклеиваем назад
    merged = []
    for t in toks:
        if t.rstrip(".") in ("mi", "yd", "yds", "km", "ft") and merged:
            merged[-1] += " " + t
        else:
            merged.append(t)
    toks = merged

    lc = None
    if re.fullmatch(r"[0-4]", toks[-1]):
        lc = int(toks[-1])
        toks = toks[:-1]
    cost_tok = toks[-1]
    toks = toks[:-1]
    if len(toks) < 10 or "$" not in cost_tok:
        return None

    acc_t, rng_t, wt_t, rof_t, shots_t, st_t, bulk_t, rcl_t = toks[-8:]
    head = toks[:-8]
    if not head or not re.fullmatch(r"\d{1,2}", head[0]):
        return None
    tl = int(head[0])
    head = head[1:]

    di = next((i for i, t in enumerate(head) if DMG_START.match(t)), None)
    if not di:                      # None или 0 — имени нет, это не статблок
        return None
    name = " ".join(head[:di]).strip()
    dmg_s = " ".join(head[di:]).strip()

    cart = ""
    if "," in name:
        head_name, tail = name.rsplit(",", 1)
        if CART_RE.match(tail.strip()):
            cart, name = tail.strip().replace(" ", ""), head_name.strip()

    wt, awt, cell = _weight(wt_t)
    if not wt:
        return None
    st, grip = _st(st_t)
    shots, chamber = _shots(shots_t)
    cost, ammo_cost = _cost(cost_tok)
    half, mx = _range(rng_t)
    acc = _num(acc_t)
    rof = _num(rof_t)
    bulk = _num(bulk_t)
    rcl = _num(rcl_t)
    d = _dmg(dmg_s)

    sec = ""
    ms = SKILL.match(skill)
    if ms:
        fam, sub = ms.group(1).strip(), (ms.group(2) or "").strip()
        sec = CLASS_OF.get((fam, sub), f"{fam} ({sub})" if sub else fam)

    return {
        "tl": tl, "name": name, "cartridge": cart, "skill": skill, "section": sec,
        "dmg_text": dmg_s, "dmg": d["avg"] if d else None,
        "div": d["div"] if d else None, "dmg_type": d["type"] if d else "",
        "acc": int(acc) if acc is not None else None,
        "acc_scope": int(acc_t.split("+")[1]) if "+" in acc_t else 0,
        "half": half, "max": mx,
        "wt": wt, "awt": awt, "cell": cell,
        "rof": int(rof) if rof else None,
        "rof_burst": "!" in rof_t,
        "shots": shots, "chamber": chamber,
        "st": st, "grip": grip,
        "bulk": int(bulk) if bulk is not None else None,
        "rcl": int(rcl) if rcl is not None else None,
        "cost": cost, "ammo_cost": ammo_cost,
        "lc": lc, "notes": notes,
    }


def _lines(book):
    """Строки таблиц книги в порядке страницы."""
    p = SRC / book
    if not p.exists():
        return []
    try:
        import pymupdf
    except ImportError:
        sys.exit("нужен pymupdf:  python -m pip install pymupdf")
    from index_books import table_rows
    doc = pymupdf.open(str(p))
    out = []
    for page in doc:
        out += table_rows(page)
    doc.close()
    return out


def load(sections=FIREARM, books=BOOKS):
    """Книжные статблоки. sections=None — все, включая лучевое и ракеты."""
    ammo = load_ammo(books)
    rows, seen = [], set()
    for book in books:
        skill = ""
        for line in _lines(book):
            ln = norm(line)
            if SKILL.match(ln):
                skill = ln
                continue
            if HEADER.match(ln):
                continue
            r = parse_row(ln, skill)
            if not r:
                continue
            if sections and r["section"] not in sections:
                continue
            key = (r["name"], r["cartridge"], r["wt"], r["cost"])
            if key in seen:
                continue
            seen.add(key)
            r["book"] = book
            r["family"] = weapon_family(r, ammo)
            rows.append(r)
    return rows


# Таблица боеприпасов Ultra-Tech: ТУ, патрон, вес патрона (WPS), цена
# выстрела (CPS), LC. Свёрстана в две колонки, поэтому в одной строке
# оказываются записи из разных подтаблиц:
#     9 7.5mmCLP 0.006 $0.12 3 9 25mmCL 1 $20 2
# Разбираем повторяющимся образцом, а не делением строки пополам.
AMMO_ROW = re.compile(
    r"(?P<tl>\d{1,2})\s+(?P<name>[\d.]+\s*mm[A-Za-z]{0,6}|\.\d+[A-Za-z ]{0,10}|\d+G)"
    r"\s+(?P<wps>[\d.]+)\s+\$(?P<cps>[\d,.]+)\s+(?P<lc>\d)")


def ammo_family(name, tl):
    """Чем разгоняется снаряд: химическим зарядом, электромагнитом или газом.

    По имени патрона одного признака не хватает: «15mm» — это пневматическая
    краска ТУ9, а «10mm» — электромагнитный снаряд ТУ10. Различает пара
    «суффикс и ТУ»: безымянный калибр на ТУ10 — электромагнитный."""
    n = name.upper()
    if n.endswith(("CLP", "CLR", "CL", "PC", "PLB")):
        return "chemical"
    if n.endswith(("N", "T")) or (n.endswith("MM") and tl < 10):
        return "air"
    return "gauss"


# Чем ствол разгоняет снаряд. Это не украшение: у электромагнитного оружия
# нет ни отдачи, ни газоотвода, и книга платит ему за это точностью и темпом.
# Gauss Rifle — Acc 7 при пороховых 1..6, Gauss LSW — Acc 7 и RoF 20 при
# пулемётных 5 и 7..20. Мерить их одной полосой — то же самое, что мерить
# ТУ10 ценой ТУ5.
EM_NAME = re.compile(r"gauss|railgun|rail gun|electromag", re.I)


def weapon_family(rec, ammo=None):
    """powder — химический заряд, em — электромагнит, air — газ и пневматика."""
    a = (ammo or {}).get(rec.get("cartridge") or "")
    if a:
        return {"chemical": "powder", "gauss": "em", "air": "air"}[a["family"]]
    if EM_NAME.search(rec.get("name", "")):
        return "em"
    return "powder"


def load_ammo(books=BOOKS):
    """Патроны из книжных таблиц боеприпасов: вес и цена выстрела.

    Прежде WPS жил десятком чисел, вписанных в derive_form.py руками.
    Цены выстрела не было нигде — а по ней считается, сколько стоит
    магазин и во что обходится очередь."""
    out = {}
    for book in books:
        for line in _lines(book):
            ln = norm(line)
            for m in AMMO_ROW.finditer(ln):
                name = m.group("name").replace(" ", "")
                cps = float(m.group("cps").replace(",", ""))
                wps = float(m.group("wps"))
                # у книги нет патронов дешевле цента и легче грамма:
                # такое совпадение — это разъехавшаяся вёрстка
                if wps <= 0 or cps <= 0:
                    continue
                tl = int(m.group("tl"))
                out.setdefault(name, {"tl": tl, "wps": wps, "cps": cps,
                                      "lc": int(m.group("lc")),
                                      "family": ammo_family(name, tl),
                                      "book": book})
    return out


def main():
    dump = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--dump" else ""
    rows = load(sections=None)
    if not rows:
        sys.exit("статблоков не найдено — собери индекс: python скрипты/index_books.py")
    print(f"разобрано статблоков: {len(rows)}")
    print(f"  по книгам: {dict(collections.Counter(r['book'] for r in rows))}")
    print()
    print(f"{'раздел':22}{'штук':>6}{'ТУ':>10}{'вес':>16}{'цена':>18}")
    by = collections.defaultdict(list)
    for r in rows:
        by[r["section"]].append(r)
    for s, sub in sorted(by.items(), key=lambda kv: -len(kv[1])):
        tls = sorted({r["tl"] for r in sub})
        ws = sorted(r["wt"] for r in sub)
        cs = sorted(r["cost"] for r in sub if r["cost"])
        mark = " *" if s in FIREARM else ""
        print(f"{s[:20]:22}{len(sub):>6}{f'{tls[0]}-{tls[-1]}':>10}"
              f"{f'{ws[0]:g}..{ws[-1]:g}':>16}"
              f"{f'${cs[0]:,.0f}..${cs[-1]:,.0f}' if cs else '—':>18}{mark}")
    print("\n* — огнестрел, на котором строится модель формы")
    fire = [r for r in rows if r["section"] in FIREARM]
    print(f"огнестрела: {len(fire)}   с ценой боекомплекта: "
          f"{sum(1 for r in fire if r['ammo_cost'])}")

    ammo = load_ammo()
    print(f"\nпатронов в таблицах боеприпасов: {len(ammo)}")
    print(f"{'патрон':14}{'ТУ':>4}{'вес, фнт':>11}{'цена выстрела':>15}{'LC':>4}")
    for k, v in sorted(ammo.items(), key=lambda kv: kv[1]["wps"]):
        print(f"{k:14}{v['tl']:>4}{v['wps']:>11g}{'$' + f'{v['cps']:g}':>15}"
              f"{v['lc']:>4}")

    if dump:
        print(f"\n--- {dump} ---")
        for r in by.get(dump, []):
            print(f"  ТУ{r['tl']:<3}{r['name'][:30]:32}{str(r['cartridge'])[:12]:14}"
                  f"{r['dmg_text'][:14]:16}Acc{str(r['acc']):>3} "
                  f"{r['wt']:>6g}фнт ST{str(r['st']):>3}{r['grip'][:3]} "
                  f"Bulk{str(r['bulk']):>3} Rcl{str(r['rcl']):>2} "
                  f"${r['cost'] or 0:,.0f} LC{r['lc']}")


if __name__ == "__main__":
    main()
