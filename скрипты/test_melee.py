#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка проверок рукопашного хрома: ловит ли validate_melee подлог.

    python скрипты/test_melee.py
    python скрипты/test_melee.py -v      # показать текст замечаний

Зачем это нужно — см. шапку test_validators.py. Коротко: зелёный валидатор
одинаково зелен и когда каталог верен, и когда проверка молча отвалилась.
Поэтому в каждое поле оружейного профиля подкладывается заведомая ошибка,
и тест требует, чтобы валидатор о ней сказал — про тот самый имплант.

Отдельно проверяется рендер: он считает урон из черт, и его формула должна
меняться вслед за чертой. Иначе таблица в правилах разойдётся с YAML,
а разойтись она может тихо.

Каталог на диске не трогается: порченая копия пишется во временный файл.
"""
import os, re, sys, copy, subprocess, tempfile
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "данные" / "implants.yaml"
VALIDATOR = ROOT / "скрипты" / "validate_melee.py"
VERBOSE = "-v" in sys.argv

RANK = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}

DATA = yaml.safe_load(SRC.read_text(encoding="utf-8"))


def find(rows, chassis=None, **cond):
    """Первый имплант с нужным шасси. Тест не должен зависеть от того,
    как в этот момент называется конкретный имплант."""
    for im in rows:
        m = im.get("melee") or {}
        if chassis and m.get("chassis") != chassis:
            continue
        if all(im.get(k) == v for k, v in cond.items()):
            return im
    raise SystemExit(f"в каталоге нет импланта с шасси {chassis} {cond} "
                     f"— тест надо обновить")


def set_melee(im, key, val):
    im.setdefault("melee", {})[key] = val


def set_mods(im, trait_prefix, mods):
    for t in im.get("traits") or []:
        if str(t.get("trait", "")).startswith(trait_prefix):
            t["mods"] = mods
            return
    raise SystemExit(f"у {im['id']} нет черты на '{trait_prefix}'")


# --- подлоги: имя, что портим, какого замечания ждём (не мягче).
CASES = [
    ("материал, которого нет в лесенке",
     lambda IM: set_melee(find(IM, "blade"), "material", "адамантий"), "S0"),

    ("шасси, которого нет",
     lambda IM: set_melee(find(IM, "blade"), "chassis", "лазер"), "S0"),

    ("делитель брони разошёлся с материалом",
     lambda IM: set_mods(find(IM, "blade", id="mantis-blades"),
                         "striker_",
                         ["striker_long_1sm", "armor_divisor_10", "switchable",
                          "temp_disadv_electrical", "maintenance_1p_weekly"]),
     "S0"),

    ("моноклинок колет, а не режет",
     lambda IM: set_melee(find(IM, "blade", id="advanced-mantis-blades"),
                          "damage_type", "imp"), "S0"),

    ("врождённая атака вернулась в рукопашку",
     lambda IM: (find(IM, "fist", id="hammer-hand")["traits"]
                 .append({"trait": "innate_crushing", "levels": 3,
                          "mods": [], "points": 15})), "S0"),

    ("материал выше ТУ импланта",
     lambda IM: set_melee(find(IM, "blade", id="mantis-blades"),
                          "material", "hyperdense"), "S1"),

    ("форма клинка, которой нет в таблице навыков",
     lambda IM: set_melee(find(IM, "blade"), "form", "алебарда"), "S1"),

    ("профиль без очков",
     lambda IM: find(IM, "blade", id="mantis-blades").pop("points"), "S1"),

    ("навык не тот, что просит форма",
     lambda IM: set_melee(find(IM, "blade", id="mantis-blades"),
                          "skill", "Пилотирование"), "S2"),

    ("цена разошлась с медианой на порядок",
     lambda IM: find(IM, "blade", id="mantis-blades")
                .update({"cost": 900000}), "S2"),

    # --- доставка контактного слоя, решение 0031
    ("контактный слой без способа доставки",
     lambda IM: find(IM, "contact", id="zapfist")["melee"].pop("delivery"),
     "S0"),

    ("способа доставки нет в лесенке",
     lambda IM: set_melee(find(IM, "contact", id="zapfist"),
                          "delivery", "телепатия"), "S0"),

    ("аура объявлена, а модификатора Aura в чертах нет",
     lambda IM: set_mods(find(IM, "contact", id="zapskin"), "innate_",
                         ["armor_divisor_2", "melee_attack_c", "no_incendiary",
                          "side_effect_stunning", "surge", "takes_recharge_15s",
                          "temp_disadv_electrical", "maintenance_1p_weekly",
                          "only_zapfist"]), "S0"),

    ("аура с запрещённой надбавкой за «нельзя парировать»",
     lambda IM: set_mods(find(IM, "contact", id="zapskin"), "innate_",
                         ["aura", "melee_attack_c_no_parry", "armor_divisor_2",
                          "no_incendiary", "side_effect_stunning", "surge",
                          "takes_recharge_15s", "temp_disadv_electrical",
                          "maintenance_1p_weekly", "only_zapfist"]), "S0"),

    ("follow-up вместе с делителем брони",
     lambda IM: set_mods(find(IM, "blade", id="escadron-raptor"),
                         "affliction",
                         ["follow_up_natural", "armor_divisor_5",
                          "takes_recharge_5s", "temp_disadv_electrical",
                          "maintenance_1p_weekly"]), "S0"),

    ("follow-up ссылается на несуществующий носитель",
     lambda IM: set_melee(find(IM, "blade", id="escadron-raptor"),
                          "layer_carrier", "claws_long_talons"), "S0"),

    ("побочный эффект склеен с follow-up (запрет B109)",
     lambda IM: set_mods(find(IM, "blade", id="escadron-raptor"),
                         "affliction",
                         ["follow_up_natural", "side_effect_stunning",
                          "takes_recharge_5s", "temp_disadv_electrical",
                          "maintenance_1p_weekly"]), "S0"),
]


def run(path):
    r = subprocess.run([sys.executable, "-X", "utf8", str(VALIDATOR),
                        "--file", str(path)],
                       capture_output=True, text=True, encoding="utf-8")
    out = []
    for line in (r.stdout or "").split("\n"):
        m = re.match(r"^\[(S\d)\] (\S+?): (.*)$", line.strip())
        if m:
            out.append((m.group(1), m.group(2), m.group(3)))
    return out


def write_tmp(data):
    f = tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False,
                                    encoding="utf-8")
    yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)
    f.close()
    return Path(f.name)


base_path = write_tmp(DATA)
BASE = {(s, w, m) for s, w, m in run(base_path)}
base_path.unlink()

fails = 0
for name, spoil, want in CASES:
    data = copy.deepcopy(DATA)
    try:
        spoil(data["implants"])
    except SystemExit as e:
        print(f"[ПРОПУСК] {name}: {e}")
        fails += 1
        continue

    path = write_tmp(data)
    fresh = [x for x in run(path) if x not in BASE]
    path.unlink()

    hit = [x for x in fresh if RANK.get(x[0], 9) <= RANK[want]]
    ok = bool(hit)
    print(f"[{'OK ' if ok else 'ПРОВАЛ'}] {name}  (ждали не мягче {want})")
    if not ok:
        fails += 1
        for x in fresh:
            print(f"        получено: [{x[0]}] {x[1]}: {x[2]}")
        if not fresh:
            print("        валидатор не сказал НИЧЕГО нового")
    elif VERBOSE:
        for x in hit:
            print(f"        [{x[0]}] {x[1]}: {x[2]}")


# ---- рендер: считает ли он урон из черт, а не из текста
RENDER = ROOT / "скрипты" / "render_melee.py"


def render_line(data, iid):
    path = write_tmp(data)
    src = RENDER.read_text(encoding="utf-8")
    # подменяем путь к каталогу, не трогая сам скрипт на диске
    fd, tmp_name = tempfile.mkstemp(suffix=".py")
    os.close(fd)                      # иначе Windows не даст удалить файл
    tmp_script = Path(tmp_name)
    tmp_script.write_text(
        src.replace('ROOT / "данные" / "implants.yaml"',
                    f"Path({str(path)!r})"),
        encoding="utf-8")
    r = subprocess.run([sys.executable, "-X", "utf8", str(tmp_script),
                        "--stdout"], capture_output=True, text=True,
                       encoding="utf-8")
    path.unlink()
    tmp_script.unlink()
    name = None
    for im in data["implants"]:
        if im.get("id") == iid:
            name = im.get("name_ru") or im.get("name")
    for line in (r.stdout or "").split("\n"):
        if name and line.startswith("| ") and f"| {name} |" in line:
            return line
    return ""


print()
before = render_line(DATA, "mantis-blades")
spoiled = copy.deepcopy(DATA)
set_mods(find(spoiled["implants"], "blade", id="mantis-blades"), "striker_",
         ["striker_long_1sm", "armor_divisor_10", "switchable",
          "temp_disadv_electrical", "maintenance_1p_weekly"])
after = render_line(spoiled, "mantis-blades")

ok = before and after and before != after and "(10)" in after
print(f"[{'OK ' if ok else 'ПРОВАЛ'}] рендер считает урон из черт, "
      f"а не из текста")
if not ok:
    fails += 1
    print(f"        было:  {before.strip()}")
    print(f"        стало: {after.strip()}")
elif VERBOSE:
    print(f"        было:  {before.strip()}")
    print(f"        стало: {after.strip()}")

print(f"\nподлогов: {len(CASES) + 1}, не пойманных: {fails}")
sys.exit(1 if fails else 0)
