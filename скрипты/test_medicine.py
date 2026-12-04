#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка проверки: ловит ли validate_medicine.py подложенную ошибку.

    python скрипты/test_medicine.py
    python скрипты/test_medicine.py -v      # показать текст замечаний

Тот же приём, что в test_validators.py: зелёный валидатор одинаково зелен,
и когда данные верны, и когда проверка молча отвалилась. Поэтому в копию
данные/medicine.yaml подкладываются заведомые ошибки — по одной на
каждую проверку S0, — и тест требует, чтобы валидатор назвал ту самую
запись и не ниже S0. Каталог на диске не трогается.
"""
import copy, re, subprocess, sys, tempfile
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "данные" / "medicine.yaml"
OPIS = ROOT / "данные" / "medicine_opisaniya.yaml"
VALIDATOR = ROOT / "скрипты" / "validate_medicine.py"
VERBOSE = "-v" in sys.argv

CLEAN = yaml.safe_load(SRC.read_text(encoding="utf-8"))
CLEAN_OPIS = yaml.safe_load(OPIS.read_text(encoding="utf-8"))


def pick(data, **cond):
    """Первая запись под условия — тест не зависит от порядка и имён."""
    for item in data["items"]:
        if all((item.get(k) == v) if not callable(v) else v(item.get(k))
               for k, v in cond.items()):
            return item
    raise SystemExit(f"в данных нет записи под условия {cond} — тест устарел")


def plain(data):
    """Обычная книжная запись: цена числом, не посчитанная, ТУ10 и ниже."""
    return pick(data, cost=lambda c: isinstance(c, (int, float)) and c >= 20,
                derived=None, tl=lambda t: isinstance(t, int) and t <= 10,
                superscience=None, homerule=None)


def immik(data):
    """Иммик сеттинга с обеими системами — хоумрул со ссылкой на файл."""
    return pick(data, homerule=True, hrom=lambda h: bool(h),
                shiza=lambda s: bool(s and s.get("quote")))


def m_name(d):
    it = plain(d); it["name_en"] = "Nonexistent Gadget"; return it["id"]


def m_page(d):
    it = plain(d); it["source"]["page"] += 40; return it["id"]


def m_cost(d):
    it = plain(d); it["cost"] = it["cost"] * 7 + 3; return it["id"]


def m_book(d):
    it = plain(d); it["source"]["book"] = "gurps-cyberpunk-3e"; return it["id"]


def m_nosource(d):
    it = plain(d); del it["source"]; return it["id"]


def m_category(d):
    it = plain(d); it["category"] = "nowhere"; return it["id"]


def m_tl11(d):
    it = pick(d, tl=10, category=lambda c: c not in ("tu11", "sverhnauka"),
              homerule=None)
    it["tl"] = 11
    return it["id"]


# Хоумрулы: пометка, цитата, сверка с таблицей правил.
def m_homerule_flag(d):
    it = immik(d); del it["homerule"]; return it["id"]


def m_shiza_quote(d):
    it = immik(d); it["shiza"]["quote"] = "Снижает ШИЗУ на 99 очков и лечит всё"; return it["id"]


def m_hrom_klass(d):
    it = immik(d); it["hrom"]["klass"] = it["hrom"]["klass"] % 4 + 1; return it["id"]


def m_klassy(d):
    d["meta"]["hrom_klassy"][2]["porog"] += 5
    return "meta/hrom_klassy"


def m_tl_gap(d):
    it = plain(d); it["tl"] = None; it.pop("gaps", None); return it["id"]


# Подлоги в описаниях получают вторую копию — словарь описаний.
def m_no_text(d, o):
    it = plain(d); del o["opisaniya"][it["id"]]; return it["id"]


def m_bad_term(d, o):
    it = plain(d)
    o["opisaniya"][it["id"]]["terms"] = ["nesushchestvuyushchiy"]
    return it["id"]


def m_term_page(d, o):
    key = next(iter(o["terminy"]))
    o["terminy"][key]["source"]["page"] += 40
    return f"terminy/{key}"


CASES = [
    ("имя не с той страницы", m_name),
    ("страница не та", m_page),
    ("цена не книжная", m_cost),
    ("книги нет в индексе", m_book),
    ("ссылки нет вовсе", m_nosource),
    ("раздел не описан", m_category),
    ("ТУ11 вне опытных образцов", m_tl11),
    ("пустой ТУ без [НЕ НАЙДЕНО]", m_tl_gap),
    ("нет описания", m_no_text),
    ("термин не из словаря", m_bad_term),
    ("термин не с той страницы", m_term_page),
    ("хоумрул без пометки", m_homerule_flag),
    ("иммик: цитаты нет в документе", m_shiza_quote),
    ("иммик: класс не как в правилах", m_hrom_klass),
    ("классы иммиков разошлись с правилами", m_klassy),
]


def run(path, opis=OPIS):
    r = subprocess.run([sys.executable, str(VALIDATOR), "--data", str(path),
                        "--opis", str(opis)],
                       capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout


def main():
    # Сначала чистые данные: тест имеет смысл, только если они зелёные.
    code, out = run(SRC)
    if code != 0:
        print(out)
        sys.exit("validate_medicine.py красный на чистых данных — сначала почини данные")

    ok = fail = 0
    with tempfile.TemporaryDirectory() as tmp:
        for title, mutate in CASES:
            data = copy.deepcopy(CLEAN)
            opis = copy.deepcopy(CLEAN_OPIS)
            if mutate.__code__.co_argcount == 2:
                who = mutate(data, opis)
            else:
                who = mutate(data)
            path = Path(tmp) / "medicine.yaml"
            opath = Path(tmp) / "medicine_opisaniya.yaml"
            path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                            encoding="utf-8")
            opath.write_text(yaml.safe_dump(opis, allow_unicode=True, sort_keys=False),
                             encoding="utf-8")
            code, out = run(path, opath)
            hit = re.search(rf"^\[S0\] {re.escape(who)}: ", out, re.M)
            if hit and code != 0:
                ok += 1
                print(f"  поймано: {title} ({who})")
            else:
                fail += 1
                print(f"  ПРОПУЩЕНО: {title} ({who})")
            if VERBOSE:
                print("    " + "\n    ".join(out.strip().splitlines()[:4]))

    print(f"\nподлогов: {len(CASES)}, поймано: {ok}, пропущено: {fail}")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
