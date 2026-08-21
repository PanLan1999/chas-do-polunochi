#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Разбор авторских имплантов: пересчёт скобок по правилам GURPS.

    python скрипты/audit_implants.py                 # отчёт в аудит/
    python скрипты/audit_implants.py --stdout

## Что здесь считается

Автор пишет статблок так, что его можно проверить целиком:

    (Тупая атака 10к (Удвоенное отбрасывание, +20%; Переключение +10%,
    Делитель Брони 5 +150%; Контактный бой -30%; Только Рука-Молот, -20%;
    Электрический -20%; Требует обслуживания 1ч 1\\нед -5%) [58])

Проценты стоят прямо в тексте, поэтому знать нужно ровно одно — БАЗОВУЮ
цену черты. Она берётся из данные/traits.yaml, где у каждой черты есть
русские синонимы и ссылка на страницу.

    ожидаемая скобка = база × уровень × (1 + сумма процентов)

Basic Set стр. 9 велит округлять вверх; на отрицательных ценах правило
читается двояко, поэтому принимаются оба соседних целых.

## Чего этот разбор НЕ делает

Не судит о замысле. Если черта названа не по-книжному или собрана из
нескольких — скрипт говорит «не разобрал», а не «неверно». Красным
помечается только то, где и черта опознана, и проценты прочитаны,
и всё равно не сходится.
"""
import re, sys, math, argparse, collections
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "аудит" / "otchet-implanty.md"

IMP = yaml.safe_load((ROOT / "данные" / "implants.yaml").read_text(encoding="utf-8"))
TR = yaml.safe_load((ROOT / "данные" / "traits.yaml").read_text(encoding="utf-8"))
BOOK = yaml.safe_load((ROOT / "данные" / "book_implants.yaml").read_text(encoding="utf-8"))

TRAITS = TR.get("traits") or {}
MODS = TR.get("modifiers") or {}

# Синонимы: русское имя -> ключ черты. Длинные первыми, иначе
# «Длинные когти» съест «Очень Длинные когти».
ALIAS = []
for key, spec in TRAITS.items():
    for nm in ([spec.get("name")] + list(spec.get("ru") or [])):
        if nm:
            ALIAS.append((nm.lower(), key))
ALIAS.sort(key=lambda kv: -len(kv[0]))

PCT = re.compile(r"([-+]\d{1,3})\s*%")
LEVEL = re.compile(r"(?:^|\s)(?:[xх×]\s*)?([+-]?\d{1,3})\s*(?:[кkd]\b|[+-]?\s|$)")


def balance(text):
    """Снять лишние ведущие скобки.

    Автор оборачивает черту в «((…))», и скобки нередко не закрыты:
    «((Толкание (Shove) (-5%): Тупая атака 4к+1 (…) [13]))». Из-за
    перекоса глубина никогда не падает до нуля, и двоеточие ярлыка
    перестаёт быть границей — черта не находится вовсе."""
    t = text.strip()
    while t.startswith("(") and t.count("(") > t.count(")"):
        t = t[1:].lstrip()
    return t


def strip_label(text):
    """Убрать ярлык эффекта — всё до двоеточия ВНЕ скобок.

    Ярлык несёт не только имя приёма, но и заранее посчитанный автором
    суммарный модификатор: «Дротик с транквилизатором (-35%/+210%):».
    Если его не отрезать, эти проценты складываются с настоящими и
    статблок объявляется неверным на ровном месте."""
    text = balance(text)
    depth, cut = 0, -1
    for i, ch in enumerate(text):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == ":" and depth <= 0:
            cut = i
    return text[cut + 1:] if cut >= 0 else text


def find_trait(text):
    """Имя черты ищется ТОЛЬКО до первой скобки.

    Иначе оно находится в тексте модификаторов: у ZERO-FIELD в списке
    заглушаемых частот стоит слово «радио», и черта «Глушение» опознавалась
    как «Radio». Имя черты в статблоке всегда стоит слева от её скобок."""
    # Ведущие скобки — часть авторской манеры: «( Подъемная сила +3 (…)».
    # Их надо снять, иначе имя обрежется на нулевой длине.
    # Автор часто ставит перед чертой ЯРЛЫК эффекта, отделяя двоеточием:
    # «Электрическое оглушение (Electric Stun) : Воздействие 4 (…)».
    # Ярлык — это имя приёма в сеттинге, а черта GURPS стоит после
    # двоеточия. Без этого разбор обрывался на ярлыке и черты не видел.
    t = strip_label(text)
    head = re.split(r"[(\[]", t.lstrip(" (*:"), 1)[0].lower()
    # Совпадение только по границе слова: «Оглушение» содержит «глушение»,
    # и без границы Sonic Stun опознавался как Obscure.
    for nm, key in ALIAS:
        m = re.search(r"(?<![а-яёa-z])" + re.escape(nm) + r"(?![а-яёa-z])",
                      head)
        if m:
            return key, m.start(), nm
    return None, None, None


def level_of(text, key, name):
    """Уровень черты: «10к» -> 10, «+25» -> 25, «х2» -> 2.

    В русском порядке слов уровень стоит ПЕРЕД чертой: «2 дополнительные
    руки». Если перед именем есть число, оно и есть уровень — иначе
    разбор хватает число справа, а справа автор часто пишет базовую
    цену («2 дополнительные руки 20»), и уровень выходит в десять раз
    больше настоящего."""
    spec = TRAITS.get(key) or {}
    if "flat" in spec:
        return 1
    low = text.lower()
    head_before = low.split(name, 1)[0]
    # «2к Реж» — уровень 2, буква к это кубик. Без учёта хвостовой буквы
    # уровень берётся справа, а справа стоит делитель брони.
    m = re.search(r"(\d{1,2})\s*[кkd]?\s*$", head_before.strip(" (*:;,"))
    if m:
        return int(m.group(1))
    tail = low.split(name, 1)[-1][:24]
    m = re.search(r"[xх×]\s*(\d{1,3})", tail) or re.search(r"([+-]?\d{1,3})", tail)
    if m:
        return abs(int(m.group(1)))
    return 1


DICE = re.compile(r"(\d{1,2})\s*[кkd]\s*([-+]\s*\d{1,2})?")


def innate_dice(text, name):
    """Кубики врождённой атаки с учётом дробных долей.

    Basic Set стр. 62, Partial Dice: «Each ±1 to damage counts as ±0.3
    dice. Round the final cost up.» То есть 4к+1 это 4.3 кубика, а 1к-2 —
    0.4 кубика, и цена считается от них, а не от целого числа."""
    tail = text.lower().split(name, 1)[-1][:20]
    m = DICE.search(tail) or DICE.search(text.lower())
    if not m:
        return None
    whole = int(m.group(1))
    mod = int(re.sub(r"\s+", "", m.group(2))) if m.group(2) else 0
    return whole + 0.3 * mod


def base_cost(key, level):
    spec = TRAITS.get(key) or {}
    if "flat" in spec:
        return spec["flat"]
    per = spec.get("per_level")
    if isinstance(per, dict):
        return None
    return per * level if per is not None else None


def split_components(stats):
    """Составляющие статблока: «черта (модификаторы) [скобка]».

    Резать по скобке [N] нельзя: в кусок попадает хвост предыдущей черты
    вместе с её модификаторами, и имя черты тонет. Режем по разделителям
    ВЕРХНЕГО уровня — точке с запятой и запятой вне скобок, — а внутри
    куска ищем его собственную скобку."""
    parts, depth, cur = [], 0, ""
    for ch in balance(stats):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch in ";," and depth <= 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)

    out = []
    for p in parts:
        m = re.search(r"\[(-?\d+)\]", p)
        if not m:
            continue
        # текст черты — до её собственных скобок с модификаторами
        head = p[:m.start()]
        out.append((head, int(m.group(1))))
    return out


def check(im):
    """Разбор одного импланта. Возвращает список строк-находок."""
    stats = im.get("stats_raw") or ""
    rows = []
    for chunk, got in split_components(stats):
        key, _, name = find_trait(chunk)
        if not key:
            # печатаем ГОЛОВУ куска — кандидата в имя черты, а не хвост
            # с модификаторами: список должен быть списком работ.
            head = re.split(r"[(\[]", chunk.strip(" (*:;,"), 1)[0].strip()
            rows.append(("?", head[:48] or chunk.strip()[:48], got, None,
                         "черта не опознана"))
            continue
        body_txt = strip_label(chunk)
        lvl = level_of(body_txt, key, name)
        base = base_cost(key, lvl)
        # У врождённой атаки уровень измеряется КУБИКАМИ и бывает дробным.
        if key.startswith("innate_"):
            d = innate_dice(body_txt, name)
            if d is not None:
                base = (TRAITS[key].get("per_level") or 0) * d
                lvl = f"{d:g}к"
        if base is None:
            rows.append((key, name, got, None, "нет базовой цены"))
            continue
        body = strip_label(chunk)
        pcts = [int(x) for x in PCT.findall(body)]
        # Часть модификаторов записана без знака процента: «Чувство Эмоций
        # +50». Такую скобку нельзя объявлять неверной — скрипт мог просто
        # не прочитать модификатор. Она уходит в отдельный список.
        bare = bool(re.search(r"(?<![\dкkd])[-+]\d{1,3}(?!\s*%)(?![\d.к])\s*\(", body))
        raw = base * (1 + sum(pcts) / 100)
        ok = got in {math.ceil(raw), math.floor(raw),
                     int(math.copysign(math.ceil(abs(raw)), raw))}
        why = "" if ok else f"ждали {raw:g} при базе {base} и {sum(pcts):+d}%"
        if why and bare:
            why = "НЕТОЧНО: " + why + " (в скобке есть модификатор без знака %)"
        rows.append((key, f"{TRAITS[key]['name']} {lvl}", got, raw, why))
    return rows


def money(v):
    return f"${v:,.0f}".replace(",", " ") if isinstance(v, (int, float)) else "—"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stdout", action="store_true")
    a = ap.parse_args()

    # «Авторское» — это то, у чего нет книжного статблока. Но часть записей
    # каталога это книжные импланты, переведённые на русский: имя не совпало,
    # и привязка не встала. Такие узнаются по паре «очки и цена»: совпадение
    # обоих чисел с книжной записью случайным не бывает.
    book_pairs = {(r.get("points"), r.get("cost")) for r in BOOK["implants"]
                  if r.get("points") is not None and r.get("cost")}
    own, translated = [], []
    for r in IMP["implants"]:
        if r.get("source"):
            continue
        if (r.get("points"), r.get("cost")) in book_pairs:
            translated.append(r)
        else:
            own.append(r)
    book_rows = [r for r in BOOK["implants"] if r.get("points") is not None
                 and r.get("cost")]

    # книжная опора: сколько денег приходится на очко
    per_point = sorted(r["cost"] / r["points"] for r in book_rows
                       if r["points"] and r["points"] > 0)
    med = per_point[len(per_point) // 2] if per_point else None

    checked, mismatched, unparsed, stale = 0, [], [], []
    for im in own:
        rows = check(im)
        if not rows:
            continue
        bad = [r for r in rows if r[4] and r[4] != "черта не опознана"
               and r[4] != "нет базовой цены"]
        unk = [r for r in rows if r[4] in ("черта не опознана", "нет базовой цены")]
        if rows and not unk:
            checked += 1
        if bad:
            # Решение 0048. У записи с разобранными чертами источник истины —
            # разбор, а не проза: она пересчитана и проверена валидатором.
            # Расхождение с прозой тут значит только одно — авторский текст
            # отстал от принятого решения. Такое место надо видеть, чтобы
            # поправить прозу, но в список «скобки не сходятся» ему нельзя:
            # там висят ЖИВЫЕ вопросы, а этот уже закрыт.
            (stale if im.get("traits") else mismatched).append((im, bad))
        if unk:
            unparsed.append((im, unk))

    L = ["# Отчёт: авторские импланты против правил GURPS", "",
         "<!-- СГЕНЕРИРОВАНО скриптом скрипты/audit_implants.py -->", "",
         f"Авторских записей: **{len(own)}** из {len(IMP['implants'])}.", "",
         f"Ещё **{len(translated)}** записей — книжные импланты, переведённые "
         f"на русский: имя не совпало,",
         "но очки и цена совпадают с книжной записью в точности. Они из "
         "разбора исключены:",
         "их числа не авторские, и спрашивать за них не с автора.", "",
         "Проверка одна и та же для всех: базовая цена черты из "
         "`данные/traits.yaml`,",
         "проценты — те, что автор написал сам, округление вверх "
         "(Basic Set стр. 9).", "",
         f"Разобрано целиком: **{checked}**. "
         f"Со скобкой, которая не сходится: **{len(mismatched)}**. "
         f"С неопознанными чертами: **{len(unparsed)}**.", "",
         f"Ещё у **{len(stale)}** записей проза отстала от принятого разбора — "
         f"отдельной таблицей внизу.", ""]

    L += ["## Скобки, которые не сходятся", "",
          "| Имплант | Черта | В каталоге | Должно быть |", "|---|---|---|---|"]
    unsure = []
    n_hard = 0
    for im, bad in mismatched:
        for key, nm, got, raw, why in bad:
            if why.startswith("НЕТОЧНО"):
                unsure.append((im, nm, got, why))
                continue
            n_hard += 1
            L.append(f"| {im.get('name')} | {nm} | {got} | "
                     f"{why.replace('ждали ', '')} |")
    if not n_hard:
        L.append("| — | — | — | — |")
    L += ["", "## Проза отстала от разбора", "",
          "Здесь спорить не о чем: у записи есть разбор на черты, он "
          "пересчитан",
          "и проверен валидатором, и он — источник истины. Расходится с ним "
          "авторский",
          "текст в `stats_raw`, который остался как исторический документ. "
          "Список нужен,",
          "чтобы поправить прозу каталога, а не чтобы пересчитывать очки.", "",
          "| Имплант | Черта | В прозе | В разборе |", "|---|---|---|---|"]
    n_stale = 0
    for im, bad in stale:
        for key, nm, got, raw, why in bad:
            # НЕТОЧНО — это бессилие текстового разборщика, а не устаревшая
            # проза: в скобке стоит число без знака «%», сложить его нельзя.
            # Такому место в таблице ниже, а не здесь.
            if why.startswith("НЕТОЧНО"):
                unsure.append((im, nm, got, why))
                continue
            pts = next((t.get("points") for t in (im.get("traits") or [])
                        if t.get("trait") == key), "—")
            n_stale += 1
            L.append(f"| {im.get('name')} | {nm} | {got} | {pts} |")
    if not n_stale:
        L.append("| — | — | — | — |")

    L += ["", "### Возможно, я не прочитал модификатор", "",
          "В этих скобках есть число со знаком, но без «%». Сложить его "
          "нельзя,",
          "поэтому расхождение может быть мнимым — смотреть глазами.", "",
          "| Имплант | Черта | В каталоге | Что посчиталось |",
          "|---|---|---|---|"]
    for im, nm, got, why in unsure:
        L.append(f"| {im.get('name')} | {nm} | {got} | "
                 f"{why.replace('НЕТОЧНО: ждали ', '')} |")
    if not unsure:
        L.append("| — | — | — | — |")

    # цена за очко
    # ---- цена за очко
    rows = []
    for im in own:
        p, c = im.get("points"), im.get("cost")
        if not (isinstance(p, int) and p > 0 and isinstance(c, (int, float)) and c):
            continue
        inst = im.get("install") or 0
        rows.append((im, p, c, c / p, (c + inst) / p, (c / p) / med if med else 0))
    ours = sorted(r[3] for r in rows)
    our_med = ours[len(ours) // 2] if ours else 0

    L += ["", "## Цена против очков", "",
          f"Книжная медиана: **{money(med)} за очко** "
          f"(по {len(per_point)} книжным имплантам с положительными очками).",
          f"Медиана каталога: **{money(our_med)} за очко** "
          f"(по {len(rows)} авторским записям с положительными очками "
          f"и ценой).", "",
          "Столбец «с установкой» — цена изделия плюс счёт клиники: "
          "это то, что",
          "платит персонаж. Книжная медиана считается по цене изделия, "
          "поэтому",
          "сравнивать с ней надо третий столбец, а не четвёртый.", "",
          "### Дороже нормы втрое и выше", "",
          "| Имплант | Очки | Цена | $/очко | с установкой | Отклонение |",
          "|---|---|---|---|---|---|"]
    hi = [r for r in rows if r[5] >= 3]
    for im, p, c, pp, tot, ratio in sorted(hi, key=lambda x: -x[5]):
        L.append(f"| {im.get('name')} | {p} | {money(c)} | {money(pp)} | "
                 f"{money(tot)} | {ratio:.1f}x |")
    if not hi:
        L.append("| — | — | — | — | — | — |")

    L += ["", "### Дешевле нормы втрое и ниже", "",
          "| Имплант | Очки | Цена | $/очко | с установкой | Отклонение |",
          "|---|---|---|---|---|---|"]
    lo = [r for r in rows if r[5] and r[5] <= 1 / 3]
    for im, p, c, pp, tot, ratio in sorted(lo, key=lambda x: x[5]):
        L.append(f"| {im.get('name')} | {p} | {money(c)} | {money(pp)} | "
                 f"{money(tot)} | {ratio:.1f}x |")
    if not lo:
        L.append("| — | — | — | — | — | — |")

    L += ["", "## Черты, которых нет в словаре", "",
          "Это список работ по `данные/traits.yaml`, а не ошибки автора.", ""]
    need = collections.Counter()
    for im, unk in unparsed:
        for key, nm, got, raw, why in unk:
            need[str(nm)[:70]] += 1
    for nm, n in need.most_common(40):
        L.append(f"- {n}x `{nm}`")

    text = "\n".join(L) + "\n"
    if a.stdout:
        print(text)
    else:
        OUT.write_text(text, encoding="utf-8")
        print(f"авторских: {len(own)}, разобрано целиком: {checked}, "
              f"расхождений: {len(mismatched)}, "
              f"устаревшей прозы: {len(stale)} -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
