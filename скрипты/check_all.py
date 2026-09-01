#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Прогоняет все валидаторы и проверку самих проверок.

Запускать перед каждым коммитом.

test_validators.py идёт последним и отвечает на вопрос, на который сами
валидаторы ответить не могут: работают ли они вообще. Зелёный валидатор
одинаково зелен и когда каталог верен, и когда проверка молча отвалилась."""
import os, subprocess, sys
from pathlib import Path

# Консоль Windows по умолчанию cp1251, а отчёты валидаторов полны «×», «⌈»
# и типографских тире. Без этого дочерний процесс падал на печати замечания
# — то есть проверка «краснела» не от данных, а от кодировки терминала.
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

S = Path(__file__).resolve().parent
checks = sorted(p for p in S.glob("validate_*.py"))
checks += sorted(p for p in S.glob("test_*.py"))
fail = 0
for c in checks:
    print(f"\n=== {c.name} " + "=" * (60 - len(c.name)))
    r = subprocess.run([sys.executable, str(c)], env=ENV)
    if r.returncode: fail += 1
print(f"\nпроверок: {len(checks)}, провалено: {fail}")
sys.exit(1 if fail else 0)
