#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка рукопашного хрома. Решение 0030.

    python скрипты/validate_melee.py

validate_implants.py считает ОЧКИ: сходится ли скобка с книжной ценой черты.
Здесь проверяется другое — не врёт ли оружейный профиль. Это разные вопросы:
статблок с верной арифметикой может обещать пронзающий удар с делителем (10),
которого не бывает, и очковый валидатор промолчит.

Что проверяется:

  1. Материал есть в лесенке и не выше ТУ импланта.
  2. Делитель брони в чертах совпадает с материалом. Делитель больше
     не выдумывается под имплант — он следствие того, из чего клинок.
  3. Моноклинок только режет. Ultra-Tech стр. 163: моноструна идёт
     по КРОМКЕ, поэтому пронзающего делителя (10) не существует.
  4. Форма клинка есть в таблице навыков, а навык ей соответствует.
  5. У рукопашного импланта не осталось врождённых атак — ради этого
     всё и затевалось.
  6. Цена изделия не разошлась с книжной медианой $/очко больше чем втрое.

Отдельный блок — доставка контактного слоя (решение 0031). Слой не тратит
атаку, но способов доставки три, и книга их не путает:

  7. Способ доставки объявлен и есть в meta.melee.delivery.
  8. Модификатор доставки стоит в чертах: аура без Aura +80% — не аура,
     а обещание в прозе.
  9. Аура идёт с Контактным боем −30%, а НЕ −35%: Basic Set стр. 102
     запрещает надбавку за невозможность парировать, «an aura cannot parry
     in the first place».
 10. У follow-up есть носитель в том же импланте и НЕТ делителя брони:
     Follow-Up и делитель — оба модификаторы пробития (Basic Set стр. 102).
"""
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
IMPL = ROOT / "данные" / "implants.yaml"

# --file нужен проверке проверок (test_melee.py): она подкладывает порченую
# копию каталога во временный файл и требует, чтобы валидатор о ней сказал.
if "--file" in sys.argv:
    IMPL = Path(sys.argv[sys.argv.index("--file") + 1])

if not IMPL.exists():
    print("нет данные/implants.yaml")
    sys.exit(0)

DATA = yaml.safe_load(IMPL.read_text(encoding="utf-8"))
IMPLANTS = DATA.get("implants") or []
META = DATA.get("meta") or {}
MELEE = META.get("melee") or {}
MATERIALS = MELEE.get("materials") or {}
SKILLS = (MELEE.get("skills") or {}).get("table") or {}
CHASSIS = set(MELEE.get("chassis") or {}) | {"gear"}
PER_POINT = MELEE.get("price_per_point")
DELIVERY = MELEE.get("delivery") or {}

CARRIER_PREFIXES = ("striker_", "claws_", "impaling_striker")

DIVISOR = {"armor_divisor_2": 2, "armor_divisor_3": 3,
           "armor_divisor_5": 5, "armor_divisor_10": 10}
CUTTING_OK = {"cut"}

problems = []
def bad(sev, who, msg):
    problems.append((sev, who, msg))


def divisors_in(im):
    """Все делители брони, объявленные чертами импланта."""
    out = []
    for t in im.get("traits") or []:
        for mod, val in DIVISOR.items():
            if mod in (t.get("mods") or []):
                out.append((t.get("trait"), val))
    return out


checked = 0
for im in IMPLANTS:
    m = im.get("melee")
    if not m:
        continue
    checked += 1
    iid = im.get("id", "<без id>")

    # ---- 1. шасси
    ch = m.get("chassis")
    if ch not in CHASSIS:
        bad("S0", iid, f"шасси '{ch}' нет в meta.melee.chassis "
                       f"(есть: {', '.join(sorted(CHASSIS))})")

    # ---- 2. материал
    mat_name = m.get("material")
    mat = MATERIALS.get(mat_name) if mat_name else None
    if mat_name and mat is None:
        bad("S0", iid, f"материал '{mat_name}' не из meta.melee.materials")
    if mat and im.get("tl") is not None and mat.get("tl", 0) > im["tl"]:
        bad("S1", iid, f"материал '{mat_name}' это ТУ{mat['tl']}, "
                       f"а имплант ТУ{im['tl']}")

    # ---- 3. делитель против материала
    want = (mat or {}).get("divisor")
    got = divisors_in(im)
    if ch in ("fist", "blade"):
        # Несколько ударников — несколько материалов, и общий блок материала
        # тогда описывает только один из них. Сверяем по вхождению.
        vals = {v for _, v in got}
        if want and vals and want not in vals:
            bad("S0", iid, f"материал '{mat_name}' даёт делитель ({want}), "
                           f"а в чертах стоит {sorted(vals) or '—'} — "
                           f"Ultra-Tech стр. 163-164")
        if want and not vals and not m.get("striker"):
            bad("S1", iid, f"материал '{mat_name}' обещает делитель ({want}), "
                           f"а ни у одной черты его нет")
        if vals and not want and mat_name:
            bad("S1", iid, f"черты дают делитель {sorted(vals)}, "
                           f"а материал '{mat_name}' его не даёт")

    # ---- 4. моноклинок только режет
    if (mat or {}).get("cutting_only"):
        dt = m.get("damage_type")
        if dt and dt not in CUTTING_OK:
            bad("S0", iid, f"моноклинок с уроном '{dt}': моноструна идёт "
                           f"по кромке и режет, пронзающего делителя (10) "
                           f"не бывает — Ultra-Tech стр. 163")

    # ---- 5. форма и навык
    form = m.get("form")
    if form and form not in SKILLS:
        bad("S1", iid, f"форма '{form}' не из meta.melee.skills")
    # У контактного слоя своего броска нет — сверять его навык не с чем:
    # он кидается тем, что делает несущая атака.
    elif form and ch != "contact":
        want_skill = SKILLS[form].get("skill")
        got_skill = (m.get("skill") or "").split(" ")[0].rstrip("+-0123456789−")
        if want_skill and got_skill and not (m.get("skill") or "").startswith(want_skill):
            bad("S2", iid, f"форма '{form}' просит навык «{want_skill}», "
                           f"а в статблоке «{m.get('skill')}» — "
                           f"осознанное отклонение или опечатка?")

    # ---- 6. врождённых атак в рукопашке быть не должно
    for t in im.get("traits") or []:
        if str(t.get("trait", "")).startswith("innate_") and ch in ("fist", "blade"):
            bad("S0", iid, f"черта '{t['trait']}' — врождённая атака "
                           f"с фиксированными кубиками; решение 0030 их "
                           f"из рукопашки убрало")

    # ---- 7. цена против очков
    p, c = im.get("points"), im.get("cost")
    if PER_POINT and isinstance(p, int) and p > 0 and isinstance(c, (int, float)) and c:
        ratio = (c / p) / PER_POINT
        if ratio >= 3 or ratio <= 1 / 3:
            bad("S2", iid, f"${c / p:,.0f} за очко при медиане ${PER_POINT} "
                           f"— отклонение x{ratio:.1f}".replace(",", " "))

    # ---- 8. профиль без очков читать нельзя
    if im.get("points") is None:
        bad("S1", iid, "есть оружейный профиль, но нет очков")

    # ---- доставка контактного слоя. Решение 0031.
    all_mods = set()
    for t in im.get("traits") or []:
        all_mods |= set(t.get("mods") or [])
    traits_here = {str(t.get("trait")) for t in im.get("traits") or []}

    for field, where in (("delivery", "слой"), ("layer_delivery", "слой в клинке")):
        dl = m.get(field)
        if dl is None:
            if field == "delivery" and ch == "contact":
                bad("S0", iid, "шасси «Контакт» без способа доставки: "
                               "непонятно, как эффект доходит до цели")
            continue
        spec = DELIVERY.get(dl)
        if spec is None:
            bad("S0", iid, f"{where}: способа доставки '{dl}' нет "
                           f"в meta.melee.delivery")
            continue

        want_mod = spec.get("mod")
        # Черты могут быть ещё не разобраны — тогда сверять нечего.
        if im.get("traits") and want_mod and want_mod not in all_mods:
            bad("S0", iid, f"{where}: доставка '{dl}' требует модификатора "
                           f"'{want_mod}', а его нет ни у одной черты")

        if dl == "aura" and "melee_attack_c_no_parry" in all_mods:
            bad("S0", iid, "аура с надбавкой −5% за невозможность "
                           "парировать: Basic Set стр. 102 запрещает — "
                           "«an aura cannot parry in the first place». "
                           "Нужен melee_attack_c (−30%)")

        if dl == "follow_up":
            carrier = m.get("layer_carrier")
            if carrier and carrier not in traits_here:
                bad("S0", iid, f"{where}: носитель '{carrier}' не найден "
                               f"среди черт импланта")
            if im.get("traits") and not any(
                    t.startswith(CARRIER_PREFIXES) for t in traits_here):
                bad("S0", iid, f"{where}: follow-up без природного оружия-"
                               f"носителя — нечем доставлять")
            for t in im.get("traits") or []:
                mods_t = set(t.get("mods") or [])
                if "follow_up_natural" in mods_t and (mods_t & set(DIVISOR)):
                    bad("S0", iid, "follow-up и делитель брони на одной "
                                   "черте: оба модификаторы пробития, "
                                   "Basic Set стр. 102")

    # ---- побочный эффект против модификаторов пробития. Basic Set стр. 109:
    # «you cannot combine it with penetration modifiers other than Armor
    # Divisor». Делитель брони можно, Follow-Up — нет. Ловится независимо
    # от объявленной доставки: связка незаконна сама по себе.
    for t in im.get("traits") or []:
        mods_t = set(t.get("mods") or [])
        if "side_effect_stunning" in mods_t and "follow_up_natural" in mods_t:
            bad("S0", iid, f"черта '{t.get('trait')}': побочный эффект "
                           f"и Follow-Up несовместимы — Basic Set стр. 109 "
                           f"разрешает вместе с побочным эффектом только "
                           f"делитель брони")

order = {"S0": 0, "S1": 1, "S2": 2}
problems.sort(key=lambda x: order.get(x[0], 9))
for sev, who, msg in problems:
    print(f"[{sev}] {who}: {msg}")

print(f"\nрукопашных имплантов: {checked}, замечаний: {len(problems)}")
sys.exit(1 if any(x[0] == "S0" for x in problems) else 0)
