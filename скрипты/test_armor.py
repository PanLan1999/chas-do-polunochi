#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка проверки брони: ловит ли валидатор подложенную ошибку.

    python скрипты/test_armor.py
    python скрипты/test_armor.py -v      # показать текст замечаний

Логика та же, что у скрипты/test_validators.py: зелёный валидатор сам по
себе не доказывает ничего. Каждому полю подкладывается заведомая ошибка,
и тест требует, чтобы проверка о ней сказала.

Для брони это важнее, чем для оружия. Файл сгенерирован, выглядит
доверенным, и правка руками в нём незаметна — единственное, что стоит
между каталогом и тихим расхождением с книгой, это круговая сверка.
Если она отвалится, красным станет этот файл.

Случаи, помеченные «книга», требуют books/GURPS 4E Ultra Tech.pdf:
без книги сверять не с чем, и они пропускаются, а не проваливаются.
"""
import re, sys, copy, subprocess, tempfile
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "данные" / "armor.yaml"
VALIDATOR = ROOT / "скрипты" / "validate_armor.py"
VERBOSE = "-v" in sys.argv

RANK = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}


def find(rows, **cond):
    for a in rows:
        if all(a.get(k) == v for k, v in cond.items()):
            return a
    raise SystemExit(f"в каталоге нет брони с {cond} — тест надо обновить")


def drop(rows, **cond):
    """Выбросить запись целиком: проверка обязана заметить пропажу."""
    a = find(rows, **cond)
    rows.remove(a)
    return None, None, None


def dup(rows, **cond):
    """Задвоить id."""
    a = find(rows, **cond)
    clone = copy.deepcopy(a)
    clone["name"] = a["name"] + " (копия)"
    rows.append(clone)
    return None, None, None


# имя, что портим, уровень «не мягче», нужна ли книга, что ждём в тексте
CASES = [
    ("DR против книги",
     lambda A: (find(A, id="nanoweave-tactical-vest-tl10"), "dr", 99),
     "S0", True, "в книге"),
    ("цена против книги",
     lambda A: (find(A, id="light-clamshell-tl10"), "cost", 7),
     "S0", True, "в книге"),
    ("вес против книги",
     lambda A: (find(A, id="combat-hardsuit-tl10"), "weight", 1),
     "S0", True, "в книге"),
    ("LC против книги",
     lambda A: (find(A, id="nanoweave-vest-tl10"), "lc", 0),
     "S0", True, "в книге"),
    ("место попадания против книги",
     lambda A: (find(A, id="nanoweave-vest-tl10"), "location", ["head"]),
     "S0", True, "в книге"),
    ("гибкость против книги",
     lambda A: (find(A, id="nanoweave-vest-tl10"), "flexible", False),
     "S0", True, "в книге"),
    ("книжная запись потеряна при переносе",
     lambda A: drop(A, id="heavy-clamshell-tl10"),
     "S0", True, "потеряна"),
    ("пониженный DR больше полного",
     lambda A: (find(A, id="nanoweave-tactical-vest-tl10"), "dr_reduced", 500),
     "S0", False, "больше полного"),
    ("место попадания вне словаря",
     lambda A: (find(A, id="nanoweave-vest-tl10"), "location", ["спина"]),
     "S0", False, "вне словаря"),
    ("таблица без объяснения раздельного DR",
     lambda A: (find(A, id="nanoweave-vest-tl10"), "table", "выдуманная"),
     "S0", False, "split_dr"),
    ("нет обязательного поля",
     lambda A: (find(A, id="nanoweave-vest-tl10"), "cost", None),
     "S0", False, "обязательного поля"),
    ("ТУ вне книжного диапазона",
     lambda A: (find(A, id="nanoweave-vest-tl10"), "tl", 42),
     "S0", False, "ТУ вне"),
    ("LC вне 0..4",
     lambda A: (find(A, id="nanoweave-vest-tl10"), "lc", 9),
     "S0", False, "LC вне"),
    ("повторяющийся id",
     lambda A: dup(A, id="nanoweave-vest-tl10"),
     "S0", False, "повторяющийся id"),
    ("DR падает с ростом ТУ",
     lambda A: (find(A, id="monocrys-tactical-vest-tl11"), "dr", 1),
     "S1", False, "падает с ростом ТУ"),
    ("жёсткая броня помечена гибкой",
     lambda A: (find(A, id="light-clamshell-tl10"), "flexible", True),
     "S1", False, "помечена гибкой"),
]


def run(path):
    r = subprocess.run([sys.executable, "-X", "utf8", str(VALIDATOR),
                        "--file", str(path)],
                       capture_output=True, text=True, encoding="utf-8")
    out, no_book = [], False
    for line in (r.stdout or "").split("\n"):
        if "книга недоступна" in line:
            no_book = True
        m = re.match(r"^\[(S\d)\] (.+?): (.*)$", line.strip())
        if m:
            out.append((m.group(1), m.group(2), m.group(3)))
    return out, no_book


def main():
    base = yaml.safe_load(SRC.read_text(encoding="utf-8"))
    tmp = Path(tempfile.mkdtemp(prefix="armor-test-")) / "armor.yaml"

    tmp.write_text(SRC.read_text(encoding="utf-8"), encoding="utf-8")
    clean, no_book = run(tmp)
    if no_book:
        print("книга недоступна — случаи круговой сверки пропускаются\n")
    if clean:
        print("ВНИМАНИЕ: неиспорченный каталог уже даёт замечания:")
        for sev, aid, msg in clean:
            print(f"  [{sev}] {aid}: {msg}")
        print()

    ok = miss = skip = 0
    for name, mangle, want, needs_book, expect in CASES:
        if needs_book and no_book:
            skip += 1
            print(f"[ПРОПУСК] {name} — нет книги")
            continue
        data = copy.deepcopy(base)
        entry, field, value = mangle(data["armor"])
        if entry is not None:
            entry[field] = value
        tmp.write_text(yaml.safe_dump(data, allow_unicode=True,
                                      sort_keys=False), encoding="utf-8")
        found, _ = run(tmp)
        new = [p for p in found if p not in clean]
        hit = [p for p in new
               if expect in p[2] and RANK.get(p[0], 9) <= RANK[want]]
        if hit:
            ok += 1
            print(f"[ЛОВИТ ] {name}")
            if VERBOSE:
                for p in hit:
                    print(f"           [{p[0]}] {p[1]}: {p[2]}")
        else:
            miss += 1
            print(f"[МИМО  ] {name} — ждали «{expect}» не мягче {want}")
            for p in new[:4]:
                print(f"           получили [{p[0]}] {p[1]}: {p[2]}")

    print(f"\nподлогов: {len(CASES)}, поймано: {ok}, "
          f"пропущено без книги: {skip}, не поймано: {miss}")
    sys.exit(1 if miss else 0)


if __name__ == "__main__":
    main()
