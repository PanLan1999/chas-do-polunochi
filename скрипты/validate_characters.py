#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка листов персонажей: персонажи/*.yaml

Лимиты кампании: 250 очков, недостатки до −50, причуды до 5 штук (−5).
250 — стартовые очки. Очки, выданные ГМ за игру, идут сверх них
и пишутся в лист полем earned_points (решение 0100, B290 и B498).
Лист с другим стартовым бюджетом — флешбэк, молодость — пишет его полем
start_points и называет решение полем start_points_decision (решение 0101).
Стоимости атрибутов и навыков — по Basic Set, GURPS 4e.
Скрипт не заглядывает в книги: он проверяет арифметику, а не существование
трейтов. Существование проверяет отдельная задача через books_index.
"""
import math, sys
from pathlib import Path
try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml\n"
             "(на Ubuntu/Debian добавь --break-system-packages)")

ROOT = Path(__file__).resolve().parent.parent
LIMIT_POINTS, LIMIT_DISAD, LIMIT_QUIRKS = 250, -50, 5

# Хром 2.0, решение 0045. Два независимых счёта.
#
# РАССУДОК (правила/03-kiberpsihoz.md): ХРОМ = сырая сумма очков имплантов,
# без единого множителя; ПОРОГ = Воля × 3 (Thaum 77); ДРЕЙФ = ⌈превышение/25⌉.
# ТЕЛО (правила/07-ottorzhenie.md): Телесная Нагрузка множится на класс хрома,
# Телесный порог = HT × 4 + бонус иммика, Тир = ⌈превышение/25⌉.
#
# Веса категорий (meta.category_mind_weight) отменены решением 0045: это были
# множители на каждый имплант, из-за которых лист нельзя было посчитать.
# Категория осталась — она выбирает дугу распада одним сравнением сумм.
_IMPL = yaml.safe_load((ROOT / "данные" / "implants.yaml").read_text(encoding="utf-8"))
CLASS_LOAD = {k: v["load_mult"] for k, v in _IMPL["meta"]["chrome_classes"].items()}
CATEGORIES = set(_IMPL["meta"]["categories"])
# Бонус иммика к Телесному порогу по классу препарата (07-ottorzhenie.md §5).
IMMIK_THRESHOLD = {0: 0, 1: 5, 2: 10, 3: 20, 4: 30}
MIND_THRESHOLD_MULT = 3   # Воля × 3; Thaum 77 даёт умолчание 30 при Воле 10
DRIFT_STEP = 25           # ⌈превышение ÷ 25⌉; ручка темпа, см. «Настраиваемые числа»

ATTR_COST = {"st": 10, "dx": 20, "iq": 20, "ht": 10}
SEC_COST  = {"hp": 2, "fp": 3, "will": 5, "per": 5, "move": 5}   # speed отдельно
# базовые уровни навыка при 1/2/4 очках, по сложности
DIFF_BASE = {"E": 0, "A": -1, "H": -2, "VH": -3}

def skill_cost(rel, diff):
    """Сколько очков стоит навык на уровне attr+rel при данной сложности."""
    steps = rel - DIFF_BASE[diff]          # 0 → 1 очко, 1 → 2, 2 → 4, дальше +4
    if steps < 0:  return 0
    if steps == 0: return 1
    if steps == 1: return 2
    return 4 * (steps - 1)

def check(path):
    c = yaml.safe_load(path.read_text(encoding="utf-8"))
    name = c.get("name", path.stem)
    out, total = [], 0

    a = c["attributes"]
    for k, base in (("st",10), ("dx",10), ("iq",10), ("ht",10)):
        total += (a[k] - base) * ATTR_COST[k]

    s = c.get("secondary", {})
    total += (s.get("hp",   a["st"]) - a["st"]) * SEC_COST["hp"]
    total += (s.get("fp",   a["ht"]) - a["ht"]) * SEC_COST["fp"]
    total += (s.get("will", a["iq"]) - a["iq"]) * SEC_COST["will"]
    total += (s.get("per",  a["iq"]) - a["iq"]) * SEC_COST["per"]

    base_speed = (a["dx"] + a["ht"]) / 4
    speed = s.get("basic_speed", base_speed)
    total += round((speed - base_speed) / 0.25) * 5
    base_move = int(speed)
    total += (s.get("basic_move", base_move) - base_move) * SEC_COST["move"]

    adv  = sum(x["points"] for x in c.get("advantages", []))
    disad= sum(x["points"] for x in c.get("disadvantages", []))
    quirks = c.get("quirks", [])
    qpts = sum(x["points"] for x in quirks) if quirks and isinstance(quirks[0], dict) else -len(quirks)
    skills = 0
    for sk in c.get("skills", []):
        if "points" in sk:
            skills += sk["points"]
            attr = a[sk["attr"].lower()] if "attr" in sk else None
            if attr is not None and "level" in sk:
                exp = skill_cost(sk["level"] - attr, sk["difficulty"])
                if exp != sk["points"]:
                    out.append(("S1", f"навык «{sk['name']}»: уровень {sk['level']} при "
                                      f"{sk['attr'].upper()} {attr} и сложности {sk['difficulty']} "
                                      f"стоит {exp}, на листе {sk['points']}"))
    tech = sum(x["points"] for x in c.get("techniques", []))
    total += adv + disad + qpts + skills + tech

    claimed = c.get("points_total")
    if claimed is not None and claimed != total:
        out.append(("S0", f"заявлено {claimed} очков, посчитано {total}"))

    # Решение 0100: 250 — стартовый лимит. Очки, выданные ГМ за игру
    # (B290, B498), идут сверх него; earned_points — сколько выдано всего,
    # как <earn_points> в менторе. Копить выданное можно (B290), поэтому
    # недотрата заработанного — справка, а не ошибка.
    earned = c.get("earned_points", 0)
    if isinstance(earned, bool) or not isinstance(earned, int) or earned < 0:
        out.append(("S0", f"earned_points = {earned!r}: нужно целое число от 0"))
        earned = 0
    # Решение 0101: стартовый бюджет — 250, если ГМ не задал листу другой.
    # Другой бюджет живёт в start_points и обязан назвать решение в
    # start_points_decision. Ссылка в никуда не глушит проверку, иначе поле
    # стало бы кнопкой «замолчать»: без решения лист считается по 250.
    # Лимиты недостатков и причуд от бюджета не зависят.
    start = c.get("start_points", LIMIT_POINTS)
    if isinstance(start, bool) or not isinstance(start, int) or start <= 0:
        out.append(("S0", f"start_points = {start!r}: нужно целое число больше 0"))
        start = LIMIT_POINTS
    elif start != LIMIT_POINTS:
        ref = c.get("start_points_decision")
        found = isinstance(ref, str) and ref.strip() and \
            any((ROOT / "решения").glob(f"{ref.strip()}-*.md"))
        if not found:
            out.append(("S0", f"start_points {start} без решения: "
                              f"start_points_decision = {ref!r} не ведёт в решения/ "
                              f"(нужна строка вида \"0101\")"))
            start = LIMIT_POINTS
        else:
            out.append(("S3", f"стартовый бюджет {start} по решению {ref.strip()}"))
    limit = start + earned
    if total > limit:
        out.append(("S0", f"сумма {total} больше лимита: {start} стартовых "
                          f"+ {earned} заработанных = {limit} "
                          f"(разница {total - limit:+d})"))
    elif total < start:
        out.append(("S0", f"сумма {total} ≠ стартовый лимит {start} "
                          f"(разница {total - start:+d})"))
    elif total < limit:
        out.append(("S3", f"не потрачено {limit - total} из {earned} "
                          f"заработанных очков — копить можно (B290)"))
    if disad < LIMIT_DISAD:
        out.append(("S0", f"недостатки {disad} превышают лимит {LIMIT_DISAD}"))
    if len(quirks) > LIMIT_QUIRKS:
        out.append(("S0", f"причуд {len(quirks)}, лимит {LIMIT_QUIRKS}"))
    if qpts < -LIMIT_QUIRKS:
        out.append(("S0", f"причуды дают {qpts}, лимит −{LIMIT_QUIRKS}"))

    # Хром 2.0 (решения 0008, 0045). Два счёта, и они не смешиваются.
    # ХРОМ — сырая сумма очков имплантов, никаких множителей: именно это
    # число печатается на карточке и складывается игроком.
    # Телесная Нагрузка — та же сумма, но с множителем по классу детали.
    ch = c.get("chrome", {})
    if ch:
        implants = ch.get("implants") or []
        will = s.get("will", a["iq"])

        load_raw = sum(i.get("points", 0) for i in implants)
        load_body = 0.0
        for i in implants:
            pts = i.get("points", 0)
            cls = i.get("class", "стандартный")
            cat = i.get("category")
            if cls not in CLASS_LOAD:
                out.append(("S0", f"имплант {i.get('id')}: класс «{cls}» "
                                  f"не из {sorted(CLASS_LOAD)}"))
                continue
            if cat not in CATEGORIES:
                out.append(("S0", f"имплант {i.get('id')}: категория «{cat}» "
                                  f"не из {sorted(CATEGORIES)}"))
                continue
            load_body += pts * CLASS_LOAD[cls]
        load_body = math.ceil(load_body)

        immik = ch.get("immik_class", 0)
        if immik not in IMMIK_THRESHOLD:
            out.append(("S0", f"класс иммика {immik} не из {sorted(IMMIK_THRESHOLD)}"))
            immik = 0

        # --- рассудок
        threshold = will * MIND_THRESHOLD_MULT
        excess = max(0, load_raw - threshold)
        drift = math.ceil(excess / DRIFT_STEP)
        # --- тело
        body_thr = a["ht"] * 4 + IMMIK_THRESHOLD[immik]
        body_exc = max(0, load_body - body_thr)
        tier = math.ceil(body_exc / 25)

        checks = [
            ("ХРОМ",                 ch.get("chrome_load"),     load_raw),
            ("ПОРОГ",                ch.get("threshold"),       threshold),
            ("ДРЕЙФ",                ch.get("drift"),           drift),
            ("Телесная Нагрузка",    ch.get("load_body"),       load_body),
            ("Телесный порог",       ch.get("body_threshold"),  body_thr),
            ("Тир",                  ch.get("tier"),            tier),
        ]
        for label, got, exp in checks:
            if got is not None and got != exp:
                out.append(("S1", f"{label}: на листе {got}, по формуле {exp}"))

        # Поля, отменённые решением 0045. Молчаливо оставленные, они врут:
        # старая Разумная Нагрузка ничего больше не задаёт.
        for dead, why in (
            ("load",             "отменено решением 0037"),
            ("load_mind",        "Разумная Нагрузка отменена решением 0045 — теперь chrome_load"),
            ("mind_threshold",   "отменено решением 0045 — теперь threshold = Воля × 3"),
            ("mind_excess",      "отменено решением 0045"),
            ("body_excess",      "отменено решением 0045 — выводится из load_body и body_threshold"),
            ("dissonance_start", "отменено решением 0045 — стартовый Диссонанс равен 0 (H147)"),
        ):
            if ch.get(dead) is not None:
                out.append(("S0", f"поле chrome.{dead}: {why}"))

        # load_raw переименовано в chrome_load: имя должно совпадать с правилом.
        if ch.get("load_raw") is not None and ch.get("chrome_load") is None:
            out.append(("S0", "поле chrome.load_raw переименовано в chrome_load "
                              "(решение 0045)"))

        # Категория с наибольшей суммой очков задаёт дугу распада
        # (03-kiberpsihoz.md §2). Одно сравнение, без арифметики.
        cats = ch.get("by_category") or {}
        if cats:
            if sum(cats.values()) != load_raw:
                out.append(("S0", f"сумма по категориям {sum(cats.values())} "
                                  f"≠ ХРОМу {load_raw}"))
            unknown = sorted(set(cats) - CATEGORIES)
            if unknown:
                out.append(("S0", f"неизвестные категории в by_category: {unknown}"))
            top = max(cats.values())
            dom = [k for k, v in cats.items() if v == top]
            got = ch.get("dominant")
            if got is not None and got not in dom:
                out.append(("S1", f"доминанта: на листе «{got}», по ХРОМу {dom}"))
            # Вторичная дуга — категория с суммой ≥ половины доминанты.
            sec = ch.get("secondary_arc")
            if sec is not None:
                if sec not in cats:
                    out.append(("S0", f"вторичная дуга «{sec}» отсутствует в by_category"))
                elif cats[sec] * 2 < top:
                    out.append(("S1", f"вторичная дуга «{sec}»: {cats[sec]} очков — "
                                      f"меньше половины доминанты ({top})"))
    return name, total, out

def main():
    files = sorted((ROOT / "персонажи").glob("*.yaml"))
    if not files:
        print("нет листов в персонажи/*.yaml — пока нечего проверять")
        sys.exit(0)

    fail = 0
    for f in files:
        name, total, problems = check(f)
        print(f"\n--- {name} ({f.name}): {total} очков")
        for sev, msg in problems:
            print(f"  [{sev}] {msg}")
            if sev == "S0": fail += 1
        if not problems:
            print("  всё сходится")
    sys.exit(1 if fail else 0)


# Проверка обёрнута в main(), чтобы test_characters.py мог импортировать
# check() и подсунуть ему порченые копии листа, не запуская обход папки.
if __name__ == "__main__":
    main()
