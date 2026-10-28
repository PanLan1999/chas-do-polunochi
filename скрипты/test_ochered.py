#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверяет инструмент «Очередь» для листа GMentor (решение 0102).

    python скрипты/test_ochered.py

1. Синтаксис. `каталог/gmentor/ochered.js` и `ochered-test.js` разбираются
   парсером JS (esprima). Ментор выполняет Custom JS через eval, и ошибка
   синтаксиса там молча гасит весь блок вместе с кнопкой: до стола она
   доезжать не должна.
2. Логика. `ochered-test.js` гоняется без браузера в QuickJS — тот же
   файл, что вставляют в консоль на листе, против того же движка. Нужен
   модуль `quickjs` (pip install quickjs). Без него логика НЕ проверяется,
   и об этом печатается прямо: зелёный итог тогда значит «синтаксис цел»,
   а не «считает по книге».

Интерфейс окна этим не проверяется: toolPopup и skillRoll живут только
на gmentor.ru. Его проверяют руками на копии листа.
"""
import sys, json
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
LIBDIR = ROOT / "каталог" / "gmentor"
FILES = ("ochered.js", "ochered-test.js")

problems = []
checked = 0


def fail(message):
    problems.append(message)


sources = {}
for name in FILES:
    path = LIBDIR / name
    checked += 1
    if not path.exists():
        fail(f"{name}: нет файла")
        continue
    sources[name] = path.read_text(encoding="utf-8")

# ------------------------------------------------------------- синтаксис

try:
    import esprima
except ImportError:
    esprima = None

if esprima is None:
    print("[внимание] esprima не установлен — синтаксис НЕ проверен")
else:
    for name, text in sources.items():
        checked += 1
        try:
            esprima.parseScript(text)
        except Exception as e:  # esprima бросает свой Error с позицией
            fail(f"{name}: не разбирается — {e}")

# ---------------------------------------------------------------- логика

try:
    import quickjs
except ImportError:
    quickjs = None

if quickjs is None:
    print("[внимание] нет модуля quickjs — логика НЕ проверена "
          "(pip install quickjs, затем перезапустить)")
elif len(sources) == len(FILES):
    ctx = quickjs.Context()
    try:
        ctx.eval(sources["ochered.js"])
        ctx.eval(sources["ochered-test.js"])
        raw = ctx.eval("JSON.stringify(globalThis.ocheredTestResult || null)")
    except Exception as e:
        fail(f"ochered-test.js упал целиком: {e}")
        raw = "null"
    result = json.loads(raw)
    if not result:
        fail("ochered-test.js не оставил результата")
    else:
        checked += result["total"]
        for row in result["rows"]:
            if row.get("Итог") != "ок":
                fail(f"{row.get('Блок')}: {row.get('Проверка')} — "
                     f"ожидалось {row.get('Ожидалось')!r}, "
                     f"получено {row.get('Получено')!r}")
        print(f"[инфо] логика: {result['total']} проверок в QuickJS, "
              f"провалено {result['failed']}")

# ------------------------------------------------------------------ итог

if problems:
    print(f"НАЙДЕНО ПРОБЛЕМ: {len(problems)}")
    for p in problems:
        print("  -", p)
    sys.exit(1)

print(f"ochered: проверок {checked}, проблем нет")
