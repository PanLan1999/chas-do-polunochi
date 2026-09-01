#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка имплантов из данные/implants.yaml.

    python скрипты/validate_implants.py

Проверок две, и вторая — главная.

L1, сумма скобок. Сумма очков по чертам должна давать заявленный итог.
Ничего знать не нужно, чистая арифметика, ловит опечатки переноса.

L2, сама скобка. Очки черты пересчитываются из базовой цены в
данные/traits.yaml и модификаторов: база × уровни × (1 + сумма процентов).
Это ловит то, что L1 пропускает: статблок, который сходится сам с собой,
но неверен относительно книги.

Зачем так строго. Очковая стоимость импланта не тратится при создании
персонажа (решение 0001), она и есть счётчик киберпсихоза: в «Хроме 3.0»
сумма очков имплантов — это ХРОМ, а превышение над Порогом (Воля × 3)
задаёт Дрейф Диссонанса; та же сумма с множителем класса даёт Тир
отторжения (решения 0008, 0045). Заниженная скобка делает имплант
бесплатным дважды — и по силе, и по рассудку.

Округление: Basic Set стр. 9 велит округлять вверх. На отрицательных
ценах правило читается двояко (−4.5 → −4 или −5), поэтому принимаются
оба варианта — расхождение в единицу не ошибка, а неоднозначность книги.
"""
import sys, math, re
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml\n"
             "(на Ubuntu/Debian добавь --break-system-packages)")

ROOT = Path(__file__).resolve().parent.parent
TRAIT_FILE = ROOT / "данные" / "traits.yaml"

# Файл можно подменить аргументом: так тем же L1/L2 проверяется черновой
# каталог (данные/implants_draft_*.yaml), не попадая при этом в канон.
# Без аргумента поведение прежнее — проверяется данные/implants.yaml.
_arg = [a for a in sys.argv[1:] if not a.startswith("-")]
IMPL_FILE = Path(_arg[0]) if _arg else ROOT / "данные" / "implants.yaml"
if not IMPL_FILE.is_absolute():
    IMPL_FILE = (ROOT / IMPL_FILE) if not IMPL_FILE.exists() else IMPL_FILE

if not IMPL_FILE.exists():
    print(f"нет файла {IMPL_FILE} — импланты ещё не перенесены")
    sys.exit(0)

DATA = yaml.safe_load(IMPL_FILE.read_text(encoding="utf-8"))
IMPLANTS = DATA.get("implants") or []
CAMPAIGN_TL = DATA.get("meta", {}).get("campaign_tl", 10)

TDATA = yaml.safe_load(TRAIT_FILE.read_text(encoding="utf-8")) if TRAIT_FILE.exists() else {}
TRAITS = (TDATA or {}).get("traits", {})
MODS = (TDATA or {}).get("modifiers", {})

problems = []
def bad(sev, who, msg):
    problems.append((sev, who, msg))

REQUIRED = ["id", "name", "part", "category", "tl", "points"]
SURGERY = set(DATA.get("meta", {}).get("surgery_levels", []))
CATEGORIES = set(DATA.get("meta", {}).get("categories", {}))


def base_cost(t):
    """Базовая цена черты с учётом уровней и варианта. None — не пересчитать."""
    spec = TRAITS.get(t["trait"])
    if spec is None:
        return None, f"черты '{t['trait']}' нет в данные/traits.yaml"

    levels = t.get("levels", 1)

    if "flat" in spec:
        if t.get("levels", 1) != 1:
            return None, f"у черты '{t['trait']}' цена без уровней, а указано levels={levels}"
        return spec["flat"], None

    per = spec.get("per_level")
    if per is None:
        return None, f"у черты '{t['trait']}' нет ни flat, ни per_level"

    if isinstance(per, dict):
        var = t.get("variant")
        if var is None:
            return None, (f"черта '{t['trait']}' требует variant "
                          f"(есть: {', '.join(sorted(per))})")
        if var not in per:
            return None, f"у черты '{t['trait']}' нет варианта '{var}'"
        per = per[var]

    top = spec.get("max_levels")
    if top and levels > top:
        return None, f"уровней {levels} больше предела {top} у '{t['trait']}'"

    return per * levels, None


def mod_percent(t):
    """Сумма процентов модификаторов. Возвращает (сумма, список неизвестных)."""
    total, unknown = 0, []
    for m in t.get("mods") or []:
        spec = MODS.get(m)
        if spec is None:
            unknown.append(m)
            continue
        total += spec.get("percent", 0)
    return total, unknown


def allowed_roundings(raw):
    """Что считать допустимым округлением сырого значения."""
    # Сначала сбиваем мусор двоичной дроби. 1 + (-80/100) даёт
    # 0.19999999999999996, и 10 x 0.2 превращается в 1.9999999999999996:
    # floor от такого числа возвращает 1 вместо 2, и неверная скобка [1]
    # проходит проверку. Ровно так проскакивал Встроенный монострунный хлыст
    # (решение 0051).
    raw = round(raw, 9)
    return {math.ceil(raw), math.floor(raw),
            math.trunc(raw), -math.floor(-raw),
            int(math.copysign(math.ceil(abs(raw)), raw))}


MODIFIER_FLOOR = -80   # Basic Set стр. 101, потолок суммы ограничений

# --- решение 0056: оговорка Ultra-Tech про ТУ.
# Книга сплошь пишет уровень операции с оговоркой: «Major procedure
# (minor at TL10-12)». Кампания идёт на ТУ10, значит оговорка в ней уже
# действует, и держать базовый уровень значит платить ТУ8-9-шную цену
# в ТУ10-шном мире. Проверка перечитывает оговорку из прозы и сверяет
# с тем, что стоит в surgery: если поднять campaign_tl, все затронутые
# записи вспыхнут сами, а не будут молча врать.
_LVL_RU = {
    "простая": "simple", "простой": "simple", "прсотая": "simple",
    "simple": "simple",
    "малая": "minor", "небольшая": "minor", "незначительная": "minor",
    "второстепенная": "minor", "minor": "minor", "mainor": "minor",
    "основная": "major", "крупная": "major", "серьезная": "major",
    "серьёзная": "major", "major": "major",
    "радикальная": "radical", "radical": "radical",
}
_TL_CLAUSE = re.compile(
    "\\(\\s*([А-Яа-яA-Za-z]+)[\\s,\\-–—]*(?:на|при|в|at)?\\s*(?:ТУ|ТЛ|TL)\\s*(\\d+)", re.I)


def tl_clause_level(raw):
    """Уровень, до которого книга опускает операцию на ТУ кампании."""
    best = None
    for m in _TL_CLAUSE.finditer(raw or ""):
        lv = _LVL_RU.get(m.group(1).lower())
        if lv and int(m.group(2)) <= CAMPAIGN_TL:
            best = lv
    return best



# --- решение 0051: сторож против повторяющихся ключей в словаре.
# YAML на дубликат не ругается, он молча берёт последний. В traits.yaml
# так накопилось девять пар: правишь верхнюю запись — и ничего не меняется,
# потому что читается нижняя. Числа тогда совпали и расчёты не пострадали,
# но это была случайность, а не свойство.
def _dup_keys(path):
    import re
    sect, seen, dups = None, {}, []
    for i, ln in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        if re.match(r"^(traits|modifiers|attack_rules|meta):", ln):
            sect = ln.split(":")[0]
        m = re.match(r"^  ([a-z0-9_]+):\s*$", ln)
        if m and sect in ("traits", "modifiers"):
            key = (sect, m.group(1))
            if key in seen:
                dups.append((sect, m.group(1), seen[key], i))
            else:
                seen[key] = i
    return dups


for _sect, _key, _first, _second in _dup_keys(TRAIT_FILE):
    bad("S0", f"traits.yaml / {_sect}/{_key}",
        f"ключ объявлен дважды, строки {_first} и {_second}. YAML молча "
        f"возьмёт вторую, первая мертва — сверить и удалить лишнюю")

seen = set()
unconfirmed_used = set()
capped = []
not_decomposed = []

# Плата хирургу — из книжной лесенки, чтобы копия таблицы была одна.
BOOK_FILE = ROOT / "данные" / "book_implants.yaml"
FEES = {}
BOOK_BY_NAME = {}
BOOK_PRICE_PER_POINT = {}
if BOOK_FILE.exists():
    _b = yaml.safe_load(BOOK_FILE.read_text(encoding="utf-8")) or {}
    FEES = {k: v.get("fee") for k, v in
            (((_b.get("rules") or {}).get("procedures") or {}).get("table")
             or {}).items()}

    # --- решение 0038: книга — эталон, авторское калибруется относительно неё.
    # Книжные записи, сгруппированные по странице. Сопоставление идёт
    # сначала по имени, и только потом по числу очков — на одной странице
    # UT сплошь и рядом лежат разные вещи с одинаковой ценой в очках
    # (UT209: Biomonitor Implant и Bionic Hand — обе на 1 очко).
    for _x in (_b.get("implants") or []):
        if _x.get("page") is not None:
            BOOK_BY_NAME.setdefault(_x["page"], []).append(_x)

    # Книжная медиана цены изделия за очко Нагрузки, по типу операции.
    # Книга сама нелинейна (внутри major разброс $429–$8 000), поэтому
    # эталон — медиана, а допуск широкий: втрое в обе стороны.
    _by_lvl = {}
    for _x in (_b.get("implants") or []):
        _p, _c = _x.get("points"), _x.get("cost")
        if not (isinstance(_p, (int, float)) and _p > 0
                and isinstance(_c, (int, float)) and _c > 0):
            continue
        _lv = (_x.get("procedures") or [{}])[0].get("level")
        if _lv:
            _by_lvl.setdefault(_lv, []).append(_c / _p)
    for _lv, _v in _by_lvl.items():
        _v.sort()
        _n = len(_v)
        BOOK_PRICE_PER_POINT[_lv] = (_v[_n // 2] if _n % 2
                                     else (_v[_n // 2 - 1] + _v[_n // 2]) / 2)

CALIBRATION_TOLERANCE = 3.0   # во сколько раз авторской записи можно
                              # отклоняться от книжной медианы своей категории

RUBRICS = []
VARIABLES = []
DRAFTED = []
SIGNED = []
TRUNCATED = []
DESC_DRAFTED = []
by_family = []

for im in IMPLANTS:
    iid = im.get("id", "<без id>")

    if iid in seen:
        bad("S0", iid, "повторяющийся id")
    seen.add(iid)

    # --- решение 0047. Две записи каталога, которые НЕ являются имплантами
    # с числами, и требовать от них числа значит требовать выдумки.
    #
    # kind: rubric — вводный абзац семейства («Ears», «Cyberhair»). Своей
    # статистики у него нет, она у наследников из rubric_of. Проверяем
    # только то, что наследники существуют.
    if im.get("kind") == "rubric":
        RUBRICS.append(iid)
        kids = im.get("rubric_of") or []
        if not kids:
            bad("S1", iid, "рубрика без rubric_of — непонятно, что она вводит")
        for k in kids:
            if k not in {x.get("id") for x in IMPLANTS}:
                bad("S1", iid, f"рубрика ссылается на '{k}', которого нет в файле")
        if im.get("points") is not None or im.get("traits"):
            bad("S1", iid, "у рубрики появились очки — значит это уже имплант, "
                           "а не заголовок семейства")
        continue

    # variable: true — книга сама печатает «Statistics: Variable» (чип-слот,
    # нейротерапия, психо-имплант, вживлённая бомба). Очки зависят от того,
    # что куплено на листе; в каталоге их нет и быть не может.
    if im.get("variable"):
        VARIABLES.append(iid)
        if not im.get("variable_rule"):
            bad("S1", iid, "variable без variable_rule — по чему считать очки?")
        if im.get("points") is not None:
            bad("S1", iid, f"variable, но проставлены points={im['points']} — "
                           "либо статистика не переменная, либо число лишнее")

    # drafted: true — статблок собран НАМИ, а не перенесён из прозы автора
    # (решение 0047). Такие записи обязаны нести причину и обязаны быть
    # видны в каждом прогоне: это единственное место в каталоге, где числа
    # не авторские и не книжные.
    # prose_truncated: проза автора обрывается на полуслове. Это не дефект
    # каталога и чинить тут нечего — но и молчать нельзя: запись обязана
    # нести сам обрывок дословно, чтобы было с чем сверить, если автор
    # вспомнит окончание. Решение 0053.
    # desc_drafted: описание сочинено нами, а не автором (решение 0057).
    # Проза черновая и ждёт ручной правки голоса — как велит CLAUDE.md.
    if im.get("desc_drafted"):
        DESC_DRAFTED.append(iid)

    if im.get("prose_truncated"):
        TRUNCATED.append(iid)
        if not im.get("prose_fragment"):
            bad("S1", iid, "prose_truncated без prose_fragment — обрывок "
                           "не сохранён, сверять будет не с чем")

    # Имплант с очками, но без цены купить нельзя: он есть в счётчике
    # киберпсихоза и отсутствует в прайсе.
    if (isinstance(im.get("points"), int) and im["points"] > 0
            and im.get("cost") is None and not im.get("cost_formula")):
        bad("S2", iid, f"{im['points']} очков Нагрузки, но цены нет — "
                       f"имплант нельзя купить")

    if im.get("drafted"):
        DRAFTED.append(iid)
        if not im.get("draft_reason"):
            bad("S1", iid, "drafted без draft_reason — не видно, что именно "
                           "выдумано и от чего оттолкнулись")
        # Подпись ГМ снимает вопрос, но НЕ снимает пометку: происхождение
        # числа важно навсегда. Ссылка на несуществующее решение — ошибка
        # сама по себе, иначе поле стало бы способом заткнуть проверку.
        dec = im.get("decision")
        if dec and not list((ROOT / "решения").glob(f"{dec}-*.md")):
            bad("S0", iid, f"ссылается на решение {dec}, которого нет "
                           f"в решения/")
        elif dec:
            SIGNED.append(iid)

    for f in REQUIRED:
        if im.get("variable") and f == "points":
            continue
        if f in im:
            continue
        # У машинного переноса (решение 0022) пробел в очках — это пробел
        # В ПРОЗЕ, а не в переносе: автор их там не написал. Перенос честен,
        # и красным должен гореть каталог, а не проверка. Поэтому S0 —
        # только для разобранных записей.
        if f == "points" and im.get("needs_review"):
            bad("S2", iid, "в прозе каталога не указаны очки")
        else:
            bad("S0", iid, f"нет обязательного поля {f}")

    # Категория задаёт дугу распада (решение 0033). Чужое значение молча
    # выкинет имплант из подсчёта доминанты — считать будет нечего.
    cat = im.get("category")
    if cat is not None and CATEGORIES and cat not in CATEGORIES:
        bad("S0", iid, f"категория '{cat}' не из списка {sorted(CATEGORIES)}")

    # --- решение 0038. Книжное не двигаем; авторское калибруем относительно
    # книжного. Две проверки, по одной на каждую половину принципа.
    src = im.get("source") or {}
    if src.get("book") == "ultra-tech" and src.get("page") is not None:
        # 1. Запись с book-source обязана совпадать с книгой. Сдвинутое
        #    книжное число — S0: источник перестал быть источником.
        page = BOOK_BY_NAME.get(src["page"], [])
        nm = str(im.get("name", "")).strip().lower()
        ref = next((x for x in page
                    if str(x.get("name", "")).strip().lower() == nm), None)
        if ref is None:
            # Имя не совпало (у переносов оно русское) — сопоставляем по очкам,
            # но только если на странице такая запись ровно одна. Иначе
            # однозначного соответствия нет и проверять нечего.
            same = [x for x in page if x.get("points") == im.get("points")]
            ref = same[0] if len(same) == 1 else None
            if not same and page and im.get("points") is not None:
                bad("S1", iid, f"source UT{src['page']}, но на этой странице "
                               f"нет книжной записи на {im['points']} очк — "
                               f"есть {sorted(x['points'] for x in page if x.get('points') is not None)}")
        if ref is not None:
            # Намеренное отклонение объявляется явно и с причиной:
            #   book_deviation: {lc: "в сеттинге броня вне закона, решение NNNN"}
            # Тогда это S2 — видно в отчёте, но сборку не роняет. Без такого
            # поля расхождение считается ошибкой переноса.
            dev = im.get("book_deviation") or {}
            for fld in ("cost", "lc", "tl"):
                got, exp = im.get(fld), ref.get(fld)
                if got is None or exp is None or got == exp:
                    continue
                if fld in dev:
                    bad("S2", iid, f"{fld}={got} против книжного {exp} "
                                   f"({ref.get('name')}, UT{src['page']}) — "
                                   f"объявлено: {dev[fld]}")
                else:
                    bad("S0", iid, f"{fld}={got} расходится с книжным {exp} "
                                   f"({ref.get('name')}, UT{src['page']}); "
                                   f"книжное не двигаем — либо чинить, либо "
                                   f"объявить в book_deviation с причиной")
    else:
        # 2. Авторская запись: держится в пределах ×3 от книжной медианы
        #    цены за очко для своей категории операции. Дальше — S2:
        #    не обязательно ошибка (ТУ11 и культовые вещи дороже намеренно),
        #    но требует объяснения в решении.
        lvl = (im.get("surgery") or {}).get("level")
        pts, cost = im.get("points"), im.get("cost")
        ratio_ref = BOOK_PRICE_PER_POINT.get(lvl)
        if (ratio_ref and isinstance(pts, (int, float)) and pts > 0
                and isinstance(cost, (int, float)) and cost > 0):
            k = (cost / pts) / ratio_ref
            if k > CALIBRATION_TOLERANCE or k < 1 / CALIBRATION_TOLERANCE:
                msg = (f"${cost / pts:,.0f} за очко — {k:.2f}× книжной "
                       f"медианы для операции «{lvl}» "
                       f"(${ratio_ref:,.0f}/очко)")
                # Медиана по ТИПУ ОПЕРАЦИИ — грубая линейка: книжные импланты
                # связи стоят $14-22 за очко при медиане простой операции
                # $257, то есть в десять раз дешевле, и это не ошибка,
                # а свойство семьи. Запись, у которой цена объявлена
                # по семье (price_basis), из предупреждений уходит
                # в справку. Решение 0054.
                if im.get("price_basis"):
                    by_family.append((iid, msg, im["price_basis"]))
                else:
                    bad("S2", iid, msg)

    # Оговорка про ТУ, обе стороны сразу.
    want_tl = tl_clause_level(im.get("stats_raw"))
    have = (im.get("surgery") or {}).get("level")
    base = im.get("surgery_book_base")
    if want_tl and have and want_tl != have and not im.get("surgery_tl_basis"):
        # оговорка действует, а скидка не применена
        bad("S1", iid, f"операция «{have}», а книжная оговорка на ТУ{CAMPAIGN_TL} "
                       f"даёт «{want_tl}» — либо чинить, либо объявить причину "
                       f"в surgery_tl_basis (решение 0056)")
    elif (base and not want_tl and have and have != base
          and not im.get("surgery_tl_basis")):
        # оговорка НЕ действует на этом ТУ, а скидка почему-то применена:
        # так будет, если поднять или опустить campaign_tl и забыть пересчитать
        bad("S1", iid, f"операция «{have}», но на ТУ{CAMPAIGN_TL} книжная "
                       f"оговорка уже не действует — базовый уровень «{base}» "
                       f"(решение 0056)")

    lc = im.get("lc")
    if lc is not None and not 0 <= lc <= 4:
        bad("S1", iid, f"LC={lc} вне диапазона 0-4")

    if im.get("tl", 0) > CAMPAIGN_TL + 1:
        bad("S2", iid, f"ТУ{im['tl']} выше ТУ кампании+1")

    if "cost" not in im and "cost_formula" not in im and not im.get("needs_review"):
        bad("S1", iid, "нет ни cost, ни cost_formula")
    if isinstance(im.get("cost"), (int, float)) and im["cost"] < 0:
        bad("S1", iid, f"отрицательная цена {im['cost']}")

    surg = im.get("surgery") or {}
    if surg and surg.get("level") not in SURGERY:
        bad("S1", iid, f"операция '{surg.get('level')}' не из списка {sorted(SURGERY)}")

    # ---- цена установки: изделие, счёт клиники и сумма
    # Ultra-Tech стр. 207. Ошибка здесь тихо удешевляет хром вдвое.
    if surg and FEES:
        want = FEES.get(surg.get("level"))
        if want is not None:
            cnt = surg.get("count") or 1
            if im.get("install") is not None and im["install"] != want * cnt:
                bad("S1", iid, f"install {im['install']} не равен плате за "
                               f"{cnt}x{surg.get('level')} = {want * cnt} "
                               f"(Ultra-Tech стр. 207)")
    if im.get("cost_total") is not None:
        c, ins = im.get("cost"), im.get("install")
        if isinstance(c, (int, float)) and isinstance(ins, (int, float)) \
                and im["cost_total"] != c + ins:
            bad("S1", iid, f"cost_total {im['cost_total']} не равен "
                           f"{c} + {ins}")

    for req in im.get("requires") or []:
        if req not in {x.get("id") for x in IMPLANTS}:
            bad("S1", iid, f"требует имплант '{req}', которого нет в файле")

    traits = im.get("traits")
    if traits is None:
        # Машинный перенос из прозы (решение 0022) даёт скобки, но не
        # разобранные черты. Тогда доступна только арифметика: сходится
        # ли сумма скобок с напечатанным итогом. Это ловит опечатку
        # автора, но НЕ ловит неверно посчитанную скобку — для этого
        # нужна ручная разборка и словарь черт.
        br, declared = im.get("brackets"), im.get("points")
        if br and declared is not None and sum(br) != declared:
            bad("S1", iid, f"сумма скобок {sum(br)} не сходится с итогом "
                           f"{declared} ({' + '.join(str(x) for x in br)})")
        elif br is None and declared:
            bad("S2", iid, f"итог {declared} очков без разбора на скобки")
        not_decomposed.append(iid)
        continue

    # ---- L1: сумма скобок против заявленного итога
    declared = im.get("points")
    parts = [t.get("points") for t in traits]
    if any(p is None for p in parts):
        bad("S0", iid, "у черты не проставлены points")
    elif traits:
        total = sum(parts)
        if total != declared:
            bad("S0", iid,
                f"сумма черт {total} не сходится с заявленным итогом {declared} "
                f"({' + '.join(str(p) for p in parts)})")
    elif declared not in (0, None):
        bad("S1", iid, f"черт нет, а итог {declared} — очки взялись ниоткуда")

    # ---- L2: скобка против базовой цены и модификаторов
    for t in traits:
        tname = t.get("trait", "<без черты>")
        who = f"{iid} / {tname}"

        base, err = base_cost(t)
        if err:
            bad("S1", who, err)
            continue

        pct, unknown = mod_percent(t)
        if unknown:
            bad("S1", who, f"модификаторы не найдены в traits.yaml: {', '.join(unknown)}")
            continue

        for m in t.get("mods") or []:
            if MODS.get(m, {}).get("confirmed") is False:
                unconfirmed_used.add(m)

        # Книжный потолок ограничений. Basic Set стр. 101 дословно:
        # «Modifiers can never reduce cost by more than 80%. Treat a net
        # modifier of -80% or worse as -80%. Thus, no matter how many
        # limitations you take, you cannot lower the cost of a trait to less
        # than 1/5 its base cost.»
        #
        # Правило книжное и жёсткое, а мы его не проверяли: набрать -95%
        # ограничений и заплатить 1/20 цены было можно. Решение 0051.
        if pct < MODIFIER_FLOOR:
            capped.append((who, pct))
            pct = MODIFIER_FLOOR

        raw = base * (1 + pct / 100)
        got = t.get("points")
        if got is None:
            continue
        if got not in allowed_roundings(raw):
            near = math.ceil(raw) if raw >= 0 else math.floor(raw)
            msg = (f"скобка [{got}], а книга даёт {base} * {(1 + pct / 100):.2f} = "
                   f"{raw:.2f} -> [{near}]  (расхождение {got - near:+d})")
            # Расхождение, по которому уже заведена запись в решения/, не
            # валит сборку, но и не замолкает: висит замечанием, пока запись
            # не примут. Ссылка на несуществующее решение — ошибка сама по
            # себе, иначе поле стало бы способом заткнуть валидатор.
            pend = t.get("pending")
            if pend and not list((ROOT / "решения").glob(f"{pend}-*.md")):
                bad("S0", who, f"ссылается на решение {pend}, которого нет в решения/")
            elif pend:
                bad("S1", who, msg + f" — ждёт решения {pend}")
            else:
                bad("S0", who, msg)

# суммарный вклад в киберпсихоз — чтобы видеть цену полного обвеса
positive = sum(im.get("points", 0) for im in IMPLANTS
               if isinstance(im.get("points"), int) and im["points"] > 0)

order = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}
problems.sort(key=lambda p: order.get(p[0], 9))
for sev, who, msg in problems:
    print(f"[{sev}] {who}: {msg}")

unsigned = [x for x in DRAFTED if x not in SIGNED]
if unsigned:
    print("\n[S2] статблок собран нами, а не автором — ждёт подписи ГМ "
          f"({len(unsigned)}): " + ", ".join(unsigned))
if SIGNED:
    print("\n[инфо] статблок собран нами и подписан решением "
          f"({len(SIGNED)}): " + ", ".join(SIGNED))

if capped:
    print("\n[инфо] сумма ограничений упёрлась в книжный потолок -80% "
          f"(B101), у {len(capped)} черт:")
    for who, pct in capped:
        print(f"    {who}: написано {pct}%, считается как -80%")

if by_family:
    print("\n[инфо] цена объявлена по семье, а не по медиане операции "
          f"({len(by_family)}):")
    for iid, msg, basis in by_family:
        print(f"    {iid}: {msg}")
        print(f"        основание: {basis}")

if DESC_DRAFTED:
    print("\n[инфо] описание сочинено нами, ждёт правки голоса "
          f"({len(DESC_DRAFTED)}): " + ", ".join(DESC_DRAFTED))

if TRUNCATED:
    print("\n[инфо] проза автора оборвана на полуслове "
          f"({len(TRUNCATED)}): " + ", ".join(TRUNCATED))

if unconfirmed_used:
    print(f"\n[S2] используются модификаторы, не подтверждённые книгой: "
          f"{', '.join(sorted(unconfirmed_used))} — см. примечания в traits.yaml")

print(f"\nпроверено имплантов: {len(IMPLANTS)}, замечаний: {len(problems)}")
print(f"из них рубрик: {len(RUBRICS)}, с переменной статистикой: "
      f"{len(VARIABLES)}, собранных нами: {len(DRAFTED)} "
      f"(из них подписано: {len(SIGNED)}), с оборванной прозой: {len(TRUNCATED)}")
print(f"сумма положительных очков по всем: {positive} "
      f"(это ХРОМ персонажа с полным набором, до вычета Порога)")

sys.exit(1 if any(p[0] == "S0" for p in problems) else 0)
