#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Строит таблицу гранат — данные/grenades.yaml.

    python скрипты/derive_grenades.py

## Две разные модели гранаты, и обе книжные

**High-Tech** описывает готовые изделия: Mills Number 36M, M67, RPG-43 —
шестнадцать штук от 1915 года до 1990-х, с вписанным уроном. Это музей
и уличный хлам ТУ5-8, но в мире 2121 года он никуда не делся.

**Ultra-Tech** разбирает гранату на две части: КОРПУС и БОЕВУЮ ЧАСТЬ.
Корпусов четыре — от напёрстка на 25 мм до полноразмерной 64-мм, — и урона
у них нет вовсе, в статблоке стоит «64mm warhead». Урон приходит из
отдельной таблицы боевой части, и таких таблиц двадцать две: фугасная,
кумулятивная, термобарическая, аэрозольная, путанка, рой, ЭМИ, стробоскоп.

Это не усложнение, а экономия. Четыре корпуса на двадцать две начинки дают
восемьдесят восемь гранат, и все они считаются, а не выдумываются.

## Что здесь считается, а что берётся как есть

Ничего не считается вовсе — всё берётся из книг через скрипты/book_guns.py.
Скрипт лишь сводит три источника в один файл и переводит названия:

    корпуса и боевые части   Ultra-Tech Weapon Tables
    ТУ боевых частей         Ultra-Tech стр. 152-157 (заголовки разделов)
    готовые изделия ТУ5-8    High-Tech Weapon Tables

Цена гранаты складывается из цены корпуса и множителя боевой части:
фугасная идёт по обычной цене, кумулятивная вдвое дороже, термобарическая
впятеро. Множитель — книжный, из подписи под таблицей.
"""
import re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from book_guns import (load_grenades, load_warheads, load_mines, load_ammo,
                       load)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "данные" / "grenades.yaml"
IDX = ROOT / "аудит" / "books_index" / "ultra-tech.txt"

# Перевод названий. Это имена, а не числа: их можно писать руками, но
# оставлять английскими в русском тексте нельзя.
# Боевые части, которых В РУЧНОЙ ГРАНАТЕ не бывает. Это прямые запреты
# книги, а не наша чистка: без них каталог продавал гранаты, которых
# Ultra-Tech не выпускает. Ключ -> цитата, по которой запрет проверяем.
#
# Разбирается это не парсером, а глазами: запрет написан прозой в абзаце
# боевой части, а не колонкой таблицы, и формулировка каждый раз своя.
NO_HAND_GRENADE = {
    "armor_piercing_hardcore_explosive_aphex":
        "Ultra-Tech стр. 153: unavailable for hand grenades or mines",
    "stingray_round":
        "Ultra-Tech стр. 156: not for hand grenades or mines",
    "smart_explosively_forged_projectile_sefop":
        "Ultra-Tech стр. 155: only available for homing projectiles",
}

RU_WARHEAD = {
    "high_explosive_he": "Фугасная (HE)",
    "high_explosive_concussion_hec": "Фугасная ударная (HEC)",
    "high_explosive_multi_purpose_hemp": "Фугасная многоцелевая (HEMP)",
    "armor_piercing_hardcore_explosive_aphex": "Бронебойно-фугасная (APHEX)",
    "shaped_charge": "Кумулятивная",
    "smart_explosively_forged_projectile_sefop": "Ударное ядро (SEFOP)",
    "thermobaric": "Термобарическая",
    "biochemical_aerosol": "Химическая аэрозольная",
    "biochemical_liquid": "Химическая жидкостная",
    "flare": "Осветительная",
    "tangler": "Путанка",
    "stingray_round": "Электрошоковая (Stingray)",
    "swarm": "Рой микророботов",
    "emp": "Электромагнитный импульс",
    "jammer": "Постановщик помех",
    "strobe": "Стробоскопическая",
    "force": "Силовая",
    "plasma": "Плазменная",
    "implosion": "Имплозивная",
    "stasis": "Стазисная",
    "vortex": "Вихревая",
    "psi_bomb": "Пси-бомба",
}
RU_BODY = {
    "Hand Grenade": "Ручная граната",
    "Mini Hand Grenade": "Малая ручная граната",
    "Thimble Grenade": "Граната-напёрсток",
    "Saucer Grenade": "Граната-блюдце",
}


def warhead_tls():
    """ТУ боевых частей — из заголовков разделов Ultra-Tech стр. 152-157."""
    if not IDX.exists():
        return {}
    t = IDX.read_text(encoding="utf-8")
    pages = re.split(r"=== стр\. (-?\d+) ===", t)
    out = {}
    for i in range(1, len(pages), 2):
        # Боевые части описаны на 152-157, но сверхнаучные (стазис, вихрь)
        # вынесены в свою главу — поэтому окно шире раздела.
        if not (140 <= int(pages[i]) <= 200):
            continue
        for line in pages[i + 1].split("\n"):
            m = re.match(r"^##\s*(.+?)\s*\(TL(\d+)\^?\)\s*$", line.strip())
            if m:
                key = re.sub(r"[^a-z0-9]+", "_", m.group(1).lower()).strip("_")
                out[key] = int(m.group(2))
    return out


def match_tl(key, name, tls):
    """Ключ таблицы и заголовок раздела пишутся по-разному: «Stingray Round»
    против «Stingray», «EMP Warhead» против «EMP». Ищем по вхождению."""
    k = key.replace("_warhead", "")
    if k in tls:
        return tls[k]
    # «Jammer» в таблице против «Expendable Jammer» в заголовке раздела:
    # искать надо вхождением в обе стороны, а не только началом строки.
    for tk, tv in tls.items():
        if k in tk or tk in k:
            return tv
    return None


def main():
    G = load_grenades()
    W = load_warheads()
    TLS = warhead_tls()
    bodies = [g for g in G if g["kind"] == "body"]
    items = [g for g in G if g["kind"] == "item"]
    if not bodies or not W:
        sys.exit("гранаты не разобрались — проверь books/ и book_guns.py")

    print(f"корпусов: {len(bodies)}, боевых частей: {len(W)}, "
          f"готовых изделий: {len(items)}")
    print(f"гранатомётов: {len(load(sections=('GRENADE LAUNCHER',)))}, "
          f"мин: {len(load_mines())}")
    print(f"сочетаний корпус x начинка: {len(bodies) * len(W)}\n")

    L = [
        "# Гранаты: корпуса, боевые части и готовые изделия.",
        "# СГЕНЕРИРОВАНО скриптом скрипты/derive_grenades.py — руками не править.",
        "#",
        "# Ultra-Tech разбирает гранату на КОРПУС и БОЕВУЮ ЧАСТЬ. У корпуса нет",
        "# урона вовсе — он есть у начинки, и зависит от калибра корпуса.",
        "# Цена гранаты = цена корпуса x множитель боевой части.",
        "#",
        "# High-Tech вместо этого даёт готовые изделия ТУ5-8 с вписанным уроном:",
        "# в 2121 году это уличный хлам и музей, но он существует.",
        "",
        "meta:",
        "  campaign_tl: 10",
        f"  bodies: {len(bodies)}",
        f"  warheads: {len(W)}",
        f"  historical: {len(items)}",
        f"  launchers: {len(load(sections=('GRENADE LAUNCHER',)))}",
        f"  mines: {len(load_mines())}",
        "  source: \"Ultra-Tech Weapon Tables, High-Tech Weapon Tables, "
        "Ultra-Tech стр. 146-147 и 152-157\"",
        "  note: >",
        "    Дальность броска ручной гранаты считается по силе броска",
        "    (Basic Set стр. 355), а не задаётся статблоком. Исключение —",
        "    граната-блюдце: она планирует, и у неё своя дальность.",
        "",
        "# --- КОРПУСА (Ultra-Tech, ТУ9). Цена без боевой части.",
        "bodies:",
    ]
    for b in sorted(bodies, key=lambda x: -x["caliber"]):
        key = re.sub(r"[^a-z0-9]+", "_", b["name"].lower()).strip("_")
        rng = ("по силе броска" if b["range"] == "per ST"
               else b["range"].replace("x", "x"))
        L += [f"  {key}:",
              f"    name: \"{RU_BODY.get(b['name'], b['name'])}\"",
              f"    name_en: \"{b['name']}\"",
              f"    tl: {b['tl']}",
              f"    caliber_mm: {b['caliber']:g}",
              f"    weight: {b['wt']:g}",
              f"    cost: {b['cost']:g}",
              f"    st: {b['st']}",
              f"    bulk: {b['bulk']}",
              f"    acc: {b['acc']}",
              f"    range: \"{rng}\"",
              "    source: \"Ultra-Tech стр. 146-147\""]

    L += ["",
          "# --- БОЕВЫЕ ЧАСТИ. Урон зависит от калибра корпуса.",
          "# cost_multiplier — во сколько раз дороже обычной цены.",
          "# tl10_bonus — книга добавляет +1 за кубик на ТУ10-12.",
          "warheads:"]
    for key, w in sorted(W.items(), key=lambda kv: (match_tl(kv[0], kv[1]["name"],
                                                             TLS) or 99, kv[0])):
        tl = match_tl(key, w["name"], TLS)
        L += [f"  {key}:",
              f"    name: \"{RU_WARHEAD.get(key, w['name'])}\"",
              f"    name_en: \"{w['name']}\""]
        L.append(f"    tl: {tl}" if tl else "    tl: null   # в книге не указан")
        L += [f"    cost_multiplier: {w['cost_multiplier']}",
              f"    lc: {w['lc'] if w['lc'] is not None else 'null'}",
              f"    tl10_bonus: {'true' if w.get('tl10_bonus') else 'false'}"]
        if key in NO_HAND_GRENADE:
            L += [f"    no_hand_grenade: true   # {NO_HAND_GRENADE[key]}"]
        L += ["    damage:"]
        for cal in sorted(w["damage"]):
            L.append(f"      {cal:g}: \"{w['damage'][cal]}\"")
        if w.get("doses"):
            L.append("    doses:")
            for cal in sorted(w["doses"]):
                L.append(f"      {cal:g}: {w['doses'][cal]}")
        L.append("    source: \"Ultra-Tech стр. 152-157\"")

    # --- ПУСКОВЫЕ. Разбираются обычным загрузчиком: у гранатомёта статблок
    #     ствола, а не гранаты, и все тринадцать полей на месте.
    launchers = load(sections=("GRENADE LAUNCHER",))
    L += ["",
          "# --- ГРАНАТОМЁТЫ. Подствольные считаются обвесом: книга и цену им",
          "# пишет со знаком плюс, как надбавку к стволу-носителю.",
          "launchers:"]
    for g in sorted(launchers, key=lambda x: (x["tl"], x["wt"])):
        key = re.sub(r"[^a-z0-9]+", "_",
                     f"{g['name']} {g['cartridge']}".lower()).strip("_")
        under = "underbarrel" in g["name"].lower()
        L += [f"  {key}:",
              f"    name: \"{g['name']}\"",
              f"    tl: {g['tl']}",
              f"    cartridge: \"{g['cartridge']}\"" if g["cartridge"]
              else "    cartridge: null",
              f"    underbarrel: {'true' if under else 'false'}",
              f"    dmg: \"{g['dmg_text']}\"",
              f"    acc: {g['acc']}",
              f"    range: [{g['half']:g}, {g['max']:g}]" if g["half"]
              else "    range: null",
              f"    weight: {g['wt']:g}",
              f"    rof: {g['rof']}",
              f"    shots: {g['shots']:g}" if g["shots"] else "    shots: null",
              f"    st: \"{g['st']}\"",
              f"    rcl: {g['rcl']}" if g["rcl"] else "    rcl: null",
              f"    cost: {g['cost']:g}",
              f"    lc: {g['lc'] if g['lc'] is not None else 'null'}",
              "    source: \"Ultra-Tech и High-Tech Weapon Tables, "
              "таблицы гранатомётов\""]

    # --- ВЫСТРЕЛЫ. Вес и цена — из книжной таблицы боеприпасов; цена
    #     конкретного выстрела = базовая цена x множитель боевой части.
    AMMO = load_ammo()
    rounds = {}
    for name, a in AMMO.items():
        m = re.match(r"^([\d.]+)mm(PC|PLB|G)$", name)
        if not m:
            continue
        # Выстрел опознаётся по суффиксу, а не по калибру. PC — payload
        # carrier, PLB — пластиковый корпус под начинку, G — электромагнитный
        # гранатный. Именно они несут боевую часть; всё остальное того же
        # калибра (15mmCL, 25mmCL, 40mm гаусс) — обычные патроны, и по
        # калибру от выстрелов не отличается ничем.
        cal = float(m.group(1))
        if not any(cal in w["damage"] for w in W.values()):
            continue
        # ТУ сверяется потому, что обозначения повторяются: у КБП ГП-25
        # (ТУ7) патрон записан как «40mm», и без сверки он цеплялся
        # к электромагнитному 40-мм снаряду ТУ10.
        # ищем по всем стволам, а не только по разделу гранатомётов:
        # 15-мм выстрел кидает Splat Gun из раздела пулемётов, а 64-мм —
        # миномётный ящик из раздела пушек
        used = sorted({g["name"] for g in load(sections=None)
                       if (g["cartridge"] or "").lower() == name.lower()
                       and abs(g["tl"] - a["tl"]) <= 1})
        rounds[name] = {"caliber": cal, "tl": a["tl"], "wps": a["wps"],
                        "cps": a["cps"], "lc": a["lc"], "launchers": used}
    L += ["",
          "# --- ВЫСТРЕЛЫ К ГРАНАТОМЁТАМ. Урон берётся из таблицы боевых",
          "# частей по калибру; здесь вес и БАЗОВАЯ цена выстрела.",
          "# Цена конкретного выстрела = cps x cost_multiplier боевой части:",
          "# фугасный 40-мм стоит $10, кумулятивный вдвое, термобарический впятеро.",
          "launcher_rounds:"]
    for name, r in sorted(rounds.items(), key=lambda kv: kv[1]["caliber"]):
        L += [f"  \"{name}\":",
              f"    caliber_mm: {r['caliber']:g}",
              f"    tl: {r['tl']}",
              f"    wps: {r['wps']:g}",
              f"    cps: {r['cps']:g}",
              f"    lc: {r['lc']}",
              "    launchers: [" + ", ".join(f"\"{x}\"" for x in r["launchers"])
              + "]",
              "    source: \"Ultra-Tech Weapon Tables, таблица боеприпасов\""]

    # --- МИНЫ
    mines = load_mines()
    L += ["",
          "# --- МИНЫ. У мины вместо запала и габарита стоит Holdout:",
          "# насколько трудно заметить её установленной.",
          "mines:"]
    for m_ in sorted(mines, key=lambda x: (x["tl"], x["name"])):
        key = re.sub(r"[^a-z0-9]+", "_", m_["name"].lower()).strip("_")
        L += [f"  {key}:",
              f"    name: \"{m_['name']}\"",
              f"    tl: {m_['tl']}",
              f"    dmg: \"{m_['dmg_text']}\"",
              f"    weight: {m_['wt']:g}",
              f"    holdout: {m_['holdout'] if m_['holdout'] is not None else 'null'}",
              f"    cost: {m_['cost']:g}",
              f"    lc: {m_['lc'] if m_['lc'] is not None else 'null'}"]
        if m_.get("caliber"):
            L.append(f"    caliber_mm: {m_['caliber']:g}")
        L.append("    source: \"High-Tech стр. 189 (наземные), "
                 "Ultra-Tech стр. 163 (липучка)\"")

    # Готовые изделия High-Tech ТУ5-8 больше не выгружаются: решение 0086.
    # В мире 2121 года это музей, а в каталоге кампании — соблазн купить
    # гранату на два ТУ ниже мира.

    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")

    print(f"{'боевая часть':34}{'ТУ':>4}{'цена':>7}{'LC':>4}   урон в 40-мм корпусе")
    for key, w in sorted(W.items()):
        tl = match_tl(key, w["name"], TLS)
        d = w["damage"].get(40) or w["damage"].get(64) or "—"
        print(f"{RU_WARHEAD.get(key, w['name'])[:32]:34}{tl or '—':>4}"
              f"{'x' + str(w['cost_multiplier']):>7}"
              f"{w['lc'] if w['lc'] is not None else '—':>4}   {d[:44]}")
    print(f"\nзаписано: {OUT}")


if __name__ == "__main__":
    main()
