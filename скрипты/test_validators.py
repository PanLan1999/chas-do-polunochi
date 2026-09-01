#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка проверок: ловит ли валидатор оружия подложенную ошибку.

    python скрипты/test_validators.py
    python скрипты/test_validators.py -v      # показать текст замечаний

## Зачем это нужно

Зелёный валидатор не доказывает ничего. Он одинаково зелен и когда каталог
верен, и когда проверка молча перестала работать — а это уже случалось:
после переименования кривых валидатор перестал проверять порох и не сказал
об этом ни слова, замечаний стало «11 -> 4», и это выглядело улучшением.

Поэтому здесь идёт обратная проверка. Каждому полю статблока подкладывается
заведомая ошибка, и тест требует, чтобы валидатор о ней сказал — про тот
самый ствол и не ниже нужного уровня. Если проверка поля когда-нибудь
отвалится, красным станет этот файл, а не молчание.

Каталог на диске не трогается: порченая копия пишется во временный файл.
"""
import re, sys, copy, subprocess, tempfile
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "данные" / "weapons.yaml"
VALIDATOR = ROOT / "скрипты" / "validate_weapons.py"
VERBOSE = "-v" in sys.argv

RANK = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}


def find(rows, **cond):
    """Первый ствол, подходящий под условия. Тест не должен зависеть от
    порядка записей в каталоге и от того, как называется конкретный ствол."""
    for w in rows:
        if all(w.get(k) == v for k, v in cond.items()):
            return w
    raise SystemExit(f"в каталоге нет ствола с {cond} — тест надо обновить")


# --- подлоги. Каждый: имя, что портим, какого замечания ждём.
#
# Уровень указан как «не мягче»: S1 засчитывает и S0. Это нарочно — тест
# следит за тем, что ошибка ЗАМЕЧЕНА, а не за тем, как её ранжировали;
# ранжирование меняется решениями, и переписывать тест из-за него незачем.
CASES = [
    ("урон против патрона",
     lambda W: (find(W, family="powder", **{"class": "pistol"}),
                "dmg", "9d pi+"), "S1"),
    ("дальность против патрона",
     lambda W: (find(W, family="powder", **{"class": "rifle"}),
                "range", [50, 200]), "S1"),
    ("отдача разошлась с прототипом",
     lambda W: (find(W, family="powder", **{"class": "pistol"}),
                "rcl", "1"), "S1"),
    ("ST против веса и хвата",
     lambda W: (find(W, family="powder", **{"class": "rifle"}),
                "st", "25†"), "S2"),
    ("Bulk против веса",
     lambda W: (find(W, family="powder", **{"class": "pistol"}),
                "bulk", "-9"), "S2"),
    ("Acc вне книжного разброса класса",
     lambda W: (find(W, family="powder", **{"class": "pistol"}),
                "acc", "8"), "S2"),
    ("RoF вне книжного разброса класса",
     lambda W: (find(W, family="powder", **{"class": "rifle"}),
                "rof", "77"), "S2"),
    ("машинный пистолет остался пистолетом (B199)",
     lambda W: (find(W, family="powder", **{"class": "pistol"}),
                "rof", "12"), "S1"),
    ("вес боекомплекта против ёмкости",
     lambda W: (find(W, family="powder", **{"class": "pistol"}),
                "weight", [2.5, 9.0]), "S2"),
    ("LC вне правовой категории роли",
     lambda W: (find(W, family="powder", **{"class": "lmg"}),
                "lc", 4), "S2"),
    ("цена на два порядка мимо",
     lambda W: (find(W, family="powder", **{"class": "pistol"}),
                "cost", 900000), "S3"),
    # Патрон у пороха больше не эталон: каталог собирается из книжных
    # строк с настоящими патронами (9x19mm, 5.56x45mm), и в лесенке
    # безгильзовых их нет по замыслу. Эталон теперь — прототип, и подлоги
    # ниже бьют по нему.
    ("цена мимо множителя ETC",
     lambda W: (find(W, family="powder", **{"class": "pistol"}),
                "cost", 33333), "S1"),
    ("прототип у пороха потерян",
     lambda W: (find(W, family="powder", **{"class": "rifle"}),
                "prototype", None), "S0"),
    ("урон гиргана не книжный",
     lambda W: (find(W, family="gyroc"), "dmg", "3d pi++"), "S1"),
    ("ST гиргана вне книжной полосы",
     lambda W: (find(W, family="gyroc"), "st", "20"), "S2"),
    ("урон дробовика не по принятой модели",
     lambda W: (find(W, **{"class": "shotgun"}), "dmg", "2d pi"), "S1"),
    ("тип боеприпаса не описан",
     lambda W: (find(W, family="powder", **{"class": "rifle"}),
                "ammo_options", ["выдуманный"]), "S1"),
    ("нет обязательного поля",
     lambda W: (find(W, family="powder", **{"class": "pistol"}),
                "cost", None), "S0"),
    ("ТУ выше кампании",
     lambda W: (find(W, family="powder", **{"class": "pistol"}),
                "tl", 14), "S2"),
    ("урон не разбирается",
     lambda W: (find(W, family="powder", **{"class": "pistol"}),
                "dmg", "много"), "S0"),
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


DESIGNER = ROOT / "скрипты" / "design_weapon.py"

# Стволы, которые конструктор должен собирать «начисто»: посчитанный
# статблок обязан проходить проверку. Если конструктор и валидатор
# разойдутся, это должно быть видно на одной команде, а не через полгода
# на чужом стволе.
BUILDS = [
    ["--class", "pistol", "--cartridge", "10mmCLP", "--weight", "2",
     "--rof", "3", "--shots", "20"],
    ["--class", "rifle", "--cartridge", "8mmCL", "--weight", "9",
     "--rof", "10", "--shots", "30"],
    ["--class", "smg", "--cartridge", "9mmCLP", "--weight", "5",
     "--rof", "15", "--shots", "40"],
    ["--class", "lmg", "--cartridge", "10mmCL", "--weight", "18",
     "--rof", "12", "--shots", "200"],
    ["--class", "rifle", "--cartridge", "7mmCL", "--weight", "6",
     "--barrel", "short", "--rof", "3", "--shots", "20", "--tl", "9"],
]


def design(args):
    """Готовая запись каталога от конструктора."""
    r = subprocess.run([sys.executable, "-X", "utf8", str(DESIGNER)] + args
                       + ["--yaml"], capture_output=True, text=True,
                      encoding="utf-8")
    out = r.stdout or ""
    if "ЗАПИСЬ ДЛЯ" not in out:
        return None
    body = out.split("ЗАПИСЬ ДЛЯ")[1].split("---")[1]
    # обрезаем хвостовую прозу после записи
    lines = []
    for ln in body.split("\n"):
        if ln.strip() and not ln.startswith(("  - ", "    ")):
            break
        if ln.strip():
            lines.append(ln)
    return yaml.safe_load("\n".join(lines))


def check_designer(base, tmp, clean):
    """Проходит ли собранное конструктором собственную проверку."""
    print("\nконструктор против проверки:")
    ok = fail = 0
    for args in BUILDS:
        data = copy.deepcopy(base)
        entry = design(args)
        if not entry:
            fail += 1
            print(f"  [МИМО ] конструктор не выдал запись: {' '.join(args)}")
            continue
        entry = entry[0] if isinstance(entry, list) else entry
        data["weapons"].append(entry)
        tmp.write_text(yaml.dump(data, allow_unicode=True, sort_keys=False),
                       encoding="utf-8")
        got = [p for p in run(tmp) if p[1] == entry["id"]]
        label = " ".join(a for a in args if not a.startswith("--"))
        if got:
            fail += 1
            print(f"  [МИМО ] {label:34} проверка ругается на своё же: "
                  f"{got[0][0]} — {got[0][2][:70]}")
        else:
            ok += 1
            print(f"  [чисто] {label:34} {entry['dmg']}, ST {entry['st']}, "
                  f"${entry['cost']:,}".replace(",", " "))
    return ok, fail


def main():
    base = yaml.safe_load(SRC.read_text(encoding="utf-8"))
    clean = run(SRC)
    print(f"чистый каталог: {len(clean)} замечаний"
          + (f" — {clean}" if clean else ""))
    print()

    ok = fail = 0
    tmp = Path(tempfile.gettempdir()) / "weapons_test.yaml"
    for name, mutate, want in CASES:
        data = copy.deepcopy(base)
        target, field, value = mutate(data["weapons"])
        wid = target["id"]
        if value is None:
            target.pop(field, None)
        else:
            target[field] = value
        tmp.write_text(yaml.dump(data, allow_unicode=True, sort_keys=False),
                       encoding="utf-8")

        got = [p for p in run(tmp) if p[1] == wid and p not in clean]
        hit = [p for p in got if RANK[p[0]] <= RANK[want]]
        if hit:
            ok += 1
            print(f"  [ловит] {name:46} {hit[0][0]} у {wid}")
            if VERBOSE:
                print(f"          {hit[0][2]}")
        else:
            fail += 1
            print(f"  [МИМО ] {name:46} ждали {want} у {wid}, "
                  f"получили {[p[0] for p in got] or 'ничего'}")
            if VERBOSE and got:
                for p in got:
                    print(f"          {p[0]}: {p[2]}")
    d_ok, d_fail = check_designer(base, tmp, clean)
    tmp.unlink(missing_ok=True)

    print()
    print(f"подлогов: {len(CASES)}, поймано: {ok}, пропущено: {fail}")
    print(f"сборок конструктором: {d_ok + d_fail}, прошли проверку: {d_ok}")
    if fail:
        print("Пропущенный подлог означает, что поле не проверяется вовсе "
              "или проверка отвалилась молча.")
    if d_fail:
        print("Конструктор и проверка разошлись: одно из двух неверно, "
              "и чинить надо ту сторону, у которой нет книжной опоры.")
    return 1 if (fail or d_fail) else 0


if __name__ == "__main__":
    sys.exit(main())
