#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка проверки книжной лесенки имплантов.

    python скрипты/test_book_implants.py
    python скрипты/test_book_implants.py -v

Каждому полю подкладывается заведомая ошибка, и проверка обязана о ней
сказать. Смысл тот же, что у скрипты/test_armor.py: файл сгенерирован,
выглядит доверенным, и правка руками в нём незаметна.

Отдельно проверяется механизм book_errata. Он опасен тем, что заглушает
замечание: объявил расхождение — и валидатор молчит. Поэтому тест требует,
чтобы заглушка работала в обе стороны — и скрывала объявленное, и ругалась
на объявленное, которое сошлось.

Случаи «книга» требуют books/GURPS 4E Ultra Tech.pdf.
"""
import re, sys, copy, subprocess, tempfile
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "данные" / "book_implants.yaml"
VALIDATOR = ROOT / "скрипты" / "validate_book_implants.py"
VERBOSE = "-v" in sys.argv
RANK = {"S0": 0, "S1": 1, "S2": 2}

if not SRC.exists():
    print("нет данные/book_implants.yaml — собери:"
          " python скрипты/derive_book_implants.py")
    sys.exit(0)


def find(data, **cond):
    for r in data["implants"]:
        if all(r.get(k) == v for k, v in cond.items()):
            return r
    raise SystemExit(f"в лесенке нет импланта с {cond} — тест надо обновить")


def clean_entry(data):
    """Запись, у которой скобки сходятся с итогом: на ней проверяем арифметику."""
    for r in data["implants"]:
        parts = r.get("parts") or []
        pts = [p.get("points") for p in parts if p.get("points") is not None]
        if r.get("points_stated") and pts and len(pts) == len(parts) \
                and sum(pts) == r.get("points") and r.get("name") not in \
                (data.get("book_errata") or {}):
            return r
    raise SystemExit("не нашлось записи со сходящейся арифметикой")


def c_points(d):
    r = clean_entry(d); r["points"] = r["points"] + 7; return r


def c_cost(d):
    r = find(d, id="bionic-hand-tl9"); r["cost"] = 1; return r


def c_lc(d):
    r = find(d, id="bionic-hand-tl9"); r["lc"] = 9; return r


def c_page(d):
    r = find(d, id="bionic-hand-tl9"); r["page"] = 999; return r


def c_field(d):
    r = find(d, id="bionic-hand-tl9"); r["stats_raw"] = None; return r


def c_tl(d):
    r = find(d, id="bionic-hand-tl9"); r["tl"] = 42; return r


def c_proc(d):
    r = find(d, id="bionic-hand-tl9")
    r["procedures"] = [{"level": "выдуманная", "count": 1}]
    return r


def c_drop(d):
    r = find(d, id="bionic-hand-tl9"); d["implants"].remove(r); return r


def c_dup(d):
    r = find(d, id="bionic-hand-tl9")
    clone = copy.deepcopy(r); clone["name"] = "Другой"
    d["implants"].append(clone); return r


def c_arith(d):
    """Скобки перестают сходиться с итогом — и это НЕ объявлено в errata."""
    r = clean_entry(d)
    r["parts"][0]["points"] = (r["parts"][0]["points"] or 0) + 13
    return r


def c_stale_errata(d):
    """Объявлено расхождение книги там, где всё сходится."""
    r = clean_entry(d)
    d.setdefault("book_errata", {})[r["name"]] = "выдуманное расхождение"
    return r


def c_review_no_reason(d):
    r = find(d, id="bionic-hand-tl9")
    r["needs_review"] = True
    r.pop("review_reason", None)
    return r


CASES = [
    ("очки против книги", c_points, "S0", True, "в книге"),
    ("цена против книги", c_cost, "S0", True, "в книге"),
    ("LC вне 0..4", c_lc, "S0", False, "LC вне"),
    ("страница против книги", c_page, "S0", True, "в книге"),
    ("нет обязательного поля", c_field, "S0", False, "обязательного поля"),
    ("ТУ вне книжного диапазона", c_tl, "S0", False, "ТУ вне"),
    ("тип операции вне книжного набора", c_proc, "S1", False, "вне книжного"),
    ("книжный статблок потерян", c_drop, "S0", True, "потерян"),
    ("повторяющийся id", c_dup, "S0", False, "повторяющийся id"),
    ("сумма скобок не сходится с итогом", c_arith, "S1", False, "не сходится"),
    ("устаревшая запись в book_errata", c_stale_errata, "S1", "errata", "пора убрать"),
    ("needs_review без причины", c_review_no_reason, "S2", False, "без указания"),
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
    tmp = Path(tempfile.mkdtemp(prefix="bookimpl-test-")) / "book_implants.yaml"
    tmp.write_text(SRC.read_text(encoding="utf-8"), encoding="utf-8")
    clean, no_book = run(tmp)
    if no_book:
        print("книга недоступна — случаи круговой сверки пропускаются\n")
    if clean:
        print("ВНИМАНИЕ: неиспорченная лесенка уже даёт замечания:")
        for p in clean:
            print(f"  [{p[0]}] {p[1]}: {p[2]}")
        print()

    ok = miss = skip = 0
    for name, mangle, want, needs_book, expect in CASES:
        if needs_book is True and no_book:
            skip += 1
            print(f"[ПРОПУСК] {name} — нет книги")
            continue
        data = copy.deepcopy(base)
        mangle(data)
        tmp.write_text(yaml.safe_dump(data, allow_unicode=True,
                                      sort_keys=False), encoding="utf-8")
        found, _ = run(tmp)
        new = [p for p in found if p not in clean]
        hit = [p for p in new if expect in p[2] and RANK.get(p[0], 9) <= RANK[want]]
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

    # Обратная сторона заглушки: объявленное расхождение обязано молчать.
    data = copy.deepcopy(base)
    r = clean_entry(data)
    r["parts"][0]["points"] = (r["parts"][0]["points"] or 0) + 13
    data.setdefault("book_errata", {})[r["name"]] = "объявлено тестом"
    tmp.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                   encoding="utf-8")
    found, _ = run(tmp)
    noisy = [p for p in found if p not in clean and "не сходится" in p[2]]
    if noisy:
        miss += 1
        print("[МИМО  ] объявленная errata обязана глушить замечание")
    else:
        ok += 1
        print("[ЛОВИТ ] объявленная errata глушит замечание")

    print(f"\nподлогов: {len(CASES) + 1}, поймано: {ok}, "
          f"пропущено без книги: {skip}, не поймано: {miss}")
    sys.exit(1 if miss else 0)


if __name__ == "__main__":
    main()
