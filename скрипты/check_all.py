#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Прогоняет все валидаторы. Запускать перед каждым коммитом."""
import subprocess, sys
from pathlib import Path
S = Path(__file__).resolve().parent
checks = sorted(p for p in S.glob("validate_*.py"))
fail = 0
for c in checks:
    print(f"\n=== {c.name} " + "=" * (60 - len(c.name)))
    r = subprocess.run([sys.executable, str(c)])
    if r.returncode: fail += 1
print(f"\nпроверок: {len(checks)}, провалено: {fail}")
sys.exit(1 if fail else 0)
