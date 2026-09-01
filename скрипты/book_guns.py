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
        "st": st, "grip": grip, "st_text": st_t.strip(),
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


# ---------------------------------------------------------------------------
# Гранаты и боевые части
#
# Гранату книга описывает не так, как ствол, и таблицы у неё другие.
#
# High-Tech даёт готовые изделия: «TL Weapon Damage Weight Fuse Bulk Cost LC» —
# тридцать штук от французской Grenade a Main до M67. Урон вписан прямо.
#
# Ultra-Tech разбирает гранату на две части: КОРПУС и БОЕВУЮ ЧАСТЬ. Корпусов
# всего четыре (от напёрстка на 25 мм до полноразмерной на 64 мм), и урона
# у них нет вовсе — в статблоке стоит «64mm warhead». Урон приходит из
# отдельной таблицы боевой части: фугасная, кумулятивная, термобарическая,
# аэрозольная, путанка, рой. Четырнадцать таблиц, в каждой урон по калибрам.
#
# Это не усложнение, а экономия: четыре корпуса на четырнадцать начинок дают
# пятьдесят шесть гранат, и все считаются, а не выдумываются.
#
# Разбор идёт ПО КОЛОНКАМ, а не по строкам. Таблицы боевых частей свёрстаны
# в три колонки, и построчное чтение склеивает фугасную с бронебойной:
# «64mm 4d cr ex [3d] (HEC) Warhead Table» — это две разные таблицы в одной
# строке.

GRENADE_HEAD = re.compile(r"^TL\s+Weapon\s+Damage\s+Weight\s+Fuse")
WARHEAD_TITLE = re.compile(r"^(.{0,70}?)\s*Table\s*\(see\s+pp?\.\s*[\d\-, ]+\)\s*$")
CAL_RE = re.compile(r"^([\d.]+)\s*mm$")
COST_WORDS = {"normal": 1, "double": 2, "triple": 3, "four": 4, "five": 5,
              "six": 6, "ten": 10, "twenty": 20}
# Строка, которая заголовком быть не может: это либо урон, либо подпись под
# таблицей. Без отсева в заголовки попадало «5d burn sur Swarm Warhead»
# и «Add +1 per die at TL10-12. SEFOP…».
NOT_TITLE = re.compile(r"(cr ex|burn|imp\b|spec\.|LC\s*\d|times normal|"
                       r"Add \+1|per die|doses|^\d|^\W)", re.I)


def _columns(book):
    """Текст книги колонками: список (номер страницы, текст колонки)."""
    p = SRC / book
    if not p.exists():
        return []
    try:
        import pymupdf
        from pymupdf4llm.helpers.multi_column import column_boxes
    except ImportError:
        sys.exit("нужны pymupdf и pymupdf4llm")
    out = []
    doc = pymupdf.open(str(p))
    for pno, page in enumerate(doc):
        try:
            boxes = column_boxes(page, footer_margin=30, header_margin=30,
                                 no_image_text=True)
        except Exception:
            continue
        for b in boxes:
            t = page.get_text("text", clip=b)
            if t.strip():
                out.append((pno, norm(t)))
    doc.close()
    return out


def load_warheads(books=BOOKS):
    """Таблицы боевых частей: тип -> калибр -> урон, плюс цена и LC.

    Возвращает {ключ: {name, damage: {калибр: урон}, cost_multiplier, lc}}."""
    out = {}
    for book in books:
        cols = _columns(book)
        # Отсечка по разделу. Без неё в боевые части лезут обычные таблицы
        # оружия: заголовок у них такой же — «Grav Gun Table (see pp. …)».
        start = next((k for k, (_, c) in enumerate(cols)
                      if "WARHEAD AND" in c and ". . ." not in c), None)
        if start is None:
            continue
        for pno, col in cols[start:]:
            lines = [l.strip() for l in col.split("\n")]
            i = 0
            while i < len(lines):
                m = WARHEAD_TITLE.match(lines[i])
                if not m:
                    i += 1
                    continue
                # Заголовок бывает разорван на две-три строки: «Armor-Piercing
                # Hardcore / Explosive (APHEX) Warhead / Table (see...)».
                parts = [m.group(1)] if m.group(1) else []
                for back in (1, 2):
                    k = i - back
                    if k < 0:
                        break
                    ln = lines[k]
                    # строчная буква в начале — это хвост подписи под
                    # предыдущей таблицей, а не начало заголовка
                    if (not ln or len(ln) > 60 or ln[0].islower()
                            or NOT_TITLE.search(ln)):
                        break
                    parts.insert(0, ln)
                title = re.sub(r"\s+", " ", " ".join(parts)).strip()
                j = i + 1
                dmg, doses = {}, {}
                while j < len(lines):
                    cm = CAL_RE.match(lines[j])
                    if cm:
                        cal = float(cm.group(1))
                        val = lines[j + 1] if j + 1 < len(lines) else ""
                        # у аэрозоля третья колонка — число доз
                        nxt = lines[j + 2] if j + 2 < len(lines) else ""
                        if val:
                            dmg[cal] = val
                        if re.fullmatch(r"\d+", nxt):
                            doses[cal] = int(nxt)
                            j += 3
                        else:
                            j += 2
                        continue
                    if dmg and lines[j] and not lines[j].startswith(("Warhead",
                                                                    "Damage",
                                                                    "Doses")):
                        break
                    j += 1
                if len(dmg) < 2:      # таблица из одной строки — не таблица
                    i += 1
                    continue
                tail = " ".join(lines[j:j + 6])
                mult = 1
                mc = re.search(r"are\s+(\w+)(?:\s+times)?\s+normal\s+cost", tail)
                if mc:
                    mult = COST_WORDS.get(mc.group(1).lower(), 1)
                lc = None
                lm = re.search(r"LC\s*(\d)", tail)
                if lm:
                    lc = int(lm.group(1))
                key = re.sub(r"[^a-z0-9]+", "_",
                             title.lower().replace("warhead", "")).strip("_")
                if key and key not in out:
                    out[key] = {"name": title, "damage": dmg, "doses": doses,
                                "cost_multiplier": mult, "lc": lc,
                                # прибавку за технологию книга даёт прямо
                                # в подписи: «Add +1 per die at TL10-12»
                                # формулировка плавает: то «Add +1 per die at
                                # TL10-12», то «Add +1 per die to the crushing
                                # explosive damage at TL10-12»
                                "tl10_bonus": bool(re.search(
                                    r"Add \+1 per die.{0,70}TL10", tail)),
                                "book": book, "page": pno}
                i = j
    return out


# Гранату разбираем справа налево — по той же причине, что и ствол: слева
# урон переменной длины («3d [1d] cr ex», «(7 yd.)», «HT-5 aff (10 yd.)»),
# справа поля жёсткие и по одному токену.
DMG_START_G = re.compile(r"^(\d+d|\(|Special|spec\.|HT-\d)")


def _grenade_ht(s):
    """High-Tech: ТУ Имя Урон Вес Запал Габарит Цена LC [сноски]."""
    s = re.sub(r"\s*\[[\d,\s]+\]\s*$", "", s).strip()
    toks = s.split()
    if len(toks) < 7 or not re.fullmatch(r"[0-4]", toks[-1]):
        return None
    lc = int(toks[-1]); toks = toks[:-1]
    if not toks[-1].startswith("$"):
        return None
    cost = float(toks[-1][1:].replace(",", "")); toks = toks[:-1]
    if not re.fullmatch(r"-\d+", toks[-1]):
        return None
    bulk = int(toks[-1]); toks = toks[:-1]
    fuse = toks[-1]; toks = toks[:-1]
    try:
        wt = float(toks[-1])
    except (ValueError, IndexError):
        return None
    toks = toks[:-1]
    if not toks or not re.fullmatch(r"\d{1,2}", toks[0]):
        return None
    tl, rest = int(toks[0]), toks[1:]
    di = next((k for k, x in enumerate(rest) if DMG_START_G.match(x)), None)
    if not di:                      # None или 0 — имени нет, это не граната
        return None
    return {"kind": "item", "tl": tl, "name": " ".join(rest[:di]).strip(),
            "dmg_text": " ".join(rest[di:]).strip(), "wt": wt, "fuse": fuse,
            "bulk": bulk, "cost": cost, "lc": lc, "caliber": None}


# Ultra-Tech: корпус без урона вовсе —
# «9 Hand Grenade 64mm warhead 0 per ST 1 1 T(1) $40 6 -2».
# Дальность у ручной гранаты — «per ST», то есть по силе броска, и это
# два токена: регулярное выражение обязано знать обе формы записи.
UT_GRENADE = re.compile(
    r"^(?P<tl>\d{1,2})\s+(?P<name>[A-Z][A-Za-z ]{2,30}?)\s+"
    r"(?P<cal>[\d.]+)\s*mm\s+warhead\s+(?P<acc>\d+)\s+"
    r"(?P<range>per ST|[x¥][\d.]+/[x¥][\d.]+)\s+"
    r"(?P<wt>[\d.]+)\s+\d+\s+T\(\d+\)\s+\$(?P<cost>[\d,.]+)\s+"
    r"(?P<st>\d+)\s+(?P<bulk>-\d+)")


# Мина — не граната: у неё вместо запала и габарита стоит Holdout, то есть
# насколько трудно её заметить установленной. Заголовок навыка над таблицей
# тоже свой и без «(DX-4)»: «EXPLOSIVES (DEMOLITION)+4, SOLDIER, or TRAPS+2»,
# поэтому опознаётся таблица по шапке столбцов, а не по навыку.
MINE_HEAD = re.compile(r"^TL\s+Weapon\s+Damage\s+Weight\s+Holdout")
# «9 Limpet Mine Dispenser varies C,1 no $200 2/0.6 - See p. 163»
LIMPET = re.compile(
    r"^(?P<tl>\d{1,2})\s+(?P<name>Limpet Mine[A-Za-z ]*)\s+varies\s+\S+\s+\S+\s+"
    r"\$(?P<cost>[\d,]+)\s+(?P<wt>[\d.]+)/(?P<awt>[\d.]+)")


def _mine_ht(s):
    """High-Tech: ТУ Имя Урон Вес Holdout Цена LC [сноски]."""
    s = re.sub(r"\s*\[[\d,\s]+\]\s*$", "", s).strip()
    toks = s.split()
    if len(toks) < 6 or not re.fullmatch(r"[0-4]", toks[-1]):
        return None
    lc = int(toks[-1]); toks = toks[:-1]
    if not toks[-1].startswith("$"):
        return None
    cost = float(toks[-1][1:].replace(",", "")); toks = toks[:-1]
    if not re.fullmatch(r"-\d+", toks[-1]):
        return None
    holdout = int(toks[-1]); toks = toks[:-1]
    try:
        wt = float(toks[-1])
    except (ValueError, IndexError):
        return None
    toks = toks[:-1]
    if not toks or not re.fullmatch(r"\d{1,2}", toks[0]):
        return None
    tl, rest = int(toks[0]), toks[1:]
    di = next((k for k, x in enumerate(rest) if DMG_START_G.match(x)), None)
    if not di:
        return None
    return {"tl": tl, "name": " ".join(rest[:di]).strip(),
            "dmg_text": " ".join(rest[di:]).strip(), "wt": wt,
            "holdout": holdout, "cost": cost, "lc": lc}


def load_mines(books=BOOKS):
    """Мины: наземные из High-Tech и липучка-раздатчик из Ultra-Tech."""
    out = []
    for book in books:
        in_table = False
        for line in _lines(book):
            ln = norm(line).strip()
            if MINE_HEAD.match(ln):
                in_table = True
                continue
            m = LIMPET.match(ln)
            if m:
                g = m.groupdict()
                out.append({"tl": int(g["tl"]), "name": g["name"].strip(),
                            "dmg_text": "по боевой части 25 мм",
                            "wt": float(g["wt"]), "holdout": None,
                            "cost": float(g["cost"].replace(",", "")),
                            "lc": None, "caliber": 25.0, "book": book})
                continue
            if not in_table:
                continue
            r = _mine_ht(ln)
            if r:
                r["caliber"] = None
                r["book"] = book
                out.append(r)
            elif re.match(r"^(Notes|GURPS|[A-Z]{4,})", ln):
                in_table = False
    return out


def load_grenades(books=BOOKS):
    """Готовые гранаты: High-Tech поимённо, Ultra-Tech корпусами.

    Считаются только строки под заголовком THROWING. Иначе в гранаты
    попадают распылители из таблицы LIQUID PROJECTOR: у них тоже нет
    ни Acc, ни дальности, и снаружи строка выглядит так же."""
    out = []
    for book in books:
        skill = ""
        for line in _lines(book):
            ln = norm(line).strip()
            if SKILL.match(ln):
                skill = ln
                continue
            if GRENADE_HEAD.match(ln):
                continue
            # корпус опознаётся по самой строке — «64mm warhead» ни с чем
            # не спутаешь, и заголовок навыка ему не нужен
            m = UT_GRENADE.match(ln)
            if m:
                g = m.groupdict()
                out.append({"kind": "body", "tl": int(g["tl"]),
                            "name": g["name"].strip(), "caliber": float(g["cal"]),
                            "wt": float(g["wt"]), "acc": int(g["acc"]),
                            "range": g["range"], "st": int(g["st"]),
                            "bulk": int(g["bulk"]), "lc": None,
                            "cost": float(g["cost"].replace(",", "")),
                            "dmg_text": "", "book": book})
                continue
            if not skill.startswith("THROWING"):
                continue
            r = _grenade_ht(ln)
            if r:
                r["book"] = book
                out.append(r)
    return out


# ---------------------------------------------------------------------------
# БРОНЯ. Живёт в основной книге, а не в сводных таблицах: приложений
# «Ultra-Tech Armor Tables» издательство не выпускало. Поэтому здесь
# единственное место, где читается основной PDF, — и читается тем же
# сборщиком строк, что и всё остальное.
ARMOR_BOOK = "GURPS 4E Ultra Tech.pdf"

# Таблицы брони и страница, на которой каждая напечатана. Список закрытый
# нарочно: строка вида «имя, место, число, $число, число, LC» встречается
# и в прозе, и без привязки к таблице её не отличить от статблока.
ARMOR_TABLES = {
    "Concealable Ballistic Armor Table": ("ballistic", 172),
    "Tactical Vest Table":               ("tactical_vest", 173),
    "Assault Boots Table":               ("boots", 173),
    "Laser-Resistant Armor Table":       ("laser_resistant", 174),
    "Bioplas Armor Table":               ("bioplas", 174),
    "Energy Cloth Table":                ("energy_cloth", 174),
    "Rigid Body Armor Table":            ("rigid", 176),
    "Clamshell Armor Table":             ("clamshell", 176),
    "Environmental Gear Table":          ("environmental", 177),
    "Civilian Survival Suits Table":     ("survival", 178),
    "Tacsuit Table":                     ("tacsuit", 178),
    "Counterpressure Vacc Suit Table":   ("vacc", 179),
    "Sealed Combat Armor Table":         ("sealed_combat", 180),
    "Sealed Helmets Table":              ("helmets", 180),
    "Powered Exoskeleton Table":         ("exoskeleton", 182),
    "Battlesuit Table":                  ("battlesuit", 186),
}

# Места попадания — закрытый словарь. Он же граница между именем и местом:
# слева от первого места кончается название, поэтому имя из трёх слов
# («Ablative Nanoplas Jacket») разбирается без угадывания.
ARMOR_LOC = ("all", "body", "limbs", "torso", "groin", "arms", "legs",
             "feet", "hands", "head", "skull", "face", "eyes", "neck",
             "vitals")

ARMOR_DR = re.compile(r"^\+?(\d+)(?:/(\d+))?(\*?)$")
ARMOR_COST = re.compile(r"^\+?\$([\d,]+)$")
ARMOR_WT = re.compile(r"^\+?([\d,.]+)$")
# Питание: «C/12 hr.», «2C/1 wk.», «10 yr.», «–». Стоит между весом и LC
# и есть только у герметичных и силовых доспехов.
ARMOR_POWER = re.compile(
    r"((?:\d*[A-E]/[\d.]+|[\d.]+)\s*(?:yr|wk|hr|min|day)s?\.?|[–-])$")


def parse_armor_row(line, table, page, prev_tl=None, prev_name=None):
    """Один статблок брони. None, если строка не статблок.

    Разбор справа налево по той же причине, что у оружия: справа поля
    жёсткие и по одному токену, слева имя переменной длины."""
    toks = norm(line).strip().split()
    if len(toks) < 5:
        return None

    if not re.fullmatch(r"[0-4]", toks[-1]):
        return None
    lc = int(toks[-1])
    toks = toks[:-1]

    power = ""
    m = ARMOR_POWER.search(" ".join(toks))
    if m:
        power = m.group(1).strip()
        toks = " ".join(toks)[:m.start()].split()

    if len(toks) < 4:
        return None
    wt_t, cost_t, dr_t = toks[-1], toks[-2], toks[-3]
    toks = toks[:-3]
    mw, mc, md = ARMOR_WT.match(wt_t), ARMOR_COST.match(cost_t), ARMOR_DR.match(dr_t)
    if not (mc and md):
        return None
    if not mw and wt_t not in ("neg.", "–", "-"):
        return None

    # Место: наибольший хвост из словаря мест.
    i = len(toks)
    while i > 0 and toks[i - 1].rstrip(",").lower() in ARMOR_LOC:
        i -= 1
    if i == len(toks) or i == 0:
        return None
    loc = [t.rstrip(",").lower() for t in toks[i:]]
    head = toks[:i]

    # ТУ. «11^» — сверхнаука. Ведущий «+» или его отсутствие означает
    # довеску к предыдущей строке: пластины в жилет, визор в шлем.
    tl, superscience, addon = None, False, False
    mt = re.fullmatch(r"(\d{1,2})(\^?)", head[0])
    if mt:
        tl, superscience = int(mt.group(1)), bool(mt.group(2))
        head = head[1:]
    else:
        if head[0] == "+":
            head = head[1:]
        addon, tl = True, prev_tl
    if not head or tl is None:
        return None
    if dr_t.startswith("+") or cost_t.startswith("+"):
        addon = True

    return {
        "table": table, "page": page, "tl": tl, "superscience": superscience,
        "name": " ".join(head), "location": loc,
        # К чему довеска. Без этого два «+ Helmet» на ТУ10 — у штурмового
        # доспеха DR 105 и у тяжёлого DR 150 — неразличимы.
        "addon_to": prev_name if addon else None,
        "dr": int(md.group(1)),
        "dr_reduced": int(md.group(2)) if md.group(2) else None,
        "flexible": bool(md.group(3)),
        "cost": float(mc.group(1).replace(",", "")),
        "weight": (0.0 if wt_t in ("neg.", "–", "-")
                   else float(mw.group(1).replace(",", ""))),
        "weight_negligible": wt_t == "neg.",
        "power": power, "lc": lc, "addon": addon,
    }


def load_armor(book=ARMOR_BOOK):
    """Броня из таблиц Ultra-Tech. Строка принимается только внутри
    таблицы из ARMOR_TABLES — иначе в выборку лезет проза."""
    p = SRC / book
    if not p.exists():
        return []
    try:
        import pymupdf
    except ImportError:
        sys.exit("нужен pymupdf:  python -m pip install pymupdf")
    from index_books import table_rows
    doc = pymupdf.open(str(p))
    out, seen = [], set()
    pages = sorted({pg for _, pg in ARMOR_TABLES.values()})
    for pi in pages:
        table, prev_tl, prev_name = None, None, None
        for line in table_rows(doc[pi]):
            ln = norm(line).strip()
            if ln in ARMOR_TABLES:
                table, prev_tl, prev_name = ARMOR_TABLES[ln][0], None, None
                continue
            if not table:
                continue
            r = parse_armor_row(ln, table, pi, prev_tl, prev_name)
            if not r:
                continue
            prev_tl = r["tl"]
            if not r["addon"]:
                prev_name = r["name"]
            key = (r["table"], r["tl"], r["name"], r["addon_to"],
                   tuple(r["location"]), r["dr"])
            if key in seen:
                continue
            seen.add(key)
            r["book"] = book
            out.append(r)
    doc.close()
    return out


# Правила пошива брони, Ultra-Tech стр. 175. Множители покрытия читаются
# из «Coverage Table»; стиль и крой напечатаны прозой и лежат здесь.
def load_coverage(book=ARMOR_BOOK):
    """Множители покрытия по местам: «Coverage Table», Ultra-Tech стр. 175."""
    p = SRC / book
    if not p.exists():
        return {}
    import pymupdf
    from index_books import table_rows
    doc = pymupdf.open(str(p))
    out = {}
    for line in table_rows(doc[175]):
        m = re.fullmatch(r"(0?\.\d+)\s+((?:both\s+)?[a-z]+(?:\s+and\s+[a-z]+)?)",
                         norm(line).strip())
        if m:
            out[m.group(2)] = float(m.group(1))
    doc.close()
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
