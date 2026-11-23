#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает заявки на механику, оставленные в тексте лора.

Соавтор, который пишет лор, ставит прямо в тексте:
    <!-- МЕХАНИКА: нужен статблок на дробовик банды Сорок -->
    <!-- ВОПРОС: сколько стоит такой имплант? -->
Скрипт собирает их все в аудит/todo.md со ссылками файл:строка.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAT = re.compile(r"<!--\s*(МЕХАНИКА|ВОПРОС|ЧЕРНОВИК)\s*:\s*(.+?)\s*-->", re.I | re.S)

rows = []
for f in sorted(ROOT.rglob("*.md")):
    if any(p in f.parts for p in ("build", "аудит", ".git")):
        continue
    fence = None
    for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        marker = re.match(r"^(`{3,}|~{3,})", stripped)
        if fence:
            if stripped.startswith(fence) and not stripped.strip(fence[0]):
                fence = None
            continue
        if marker:
            fence = marker.group(1)
            continue
        for kind, body in PAT.findall(line):
            rows.append((kind.upper(), f.relative_to(ROOT).as_posix(), i, body))

out = ROOT / "аудит" / "todo.md"
out.parent.mkdir(exist_ok=True)
with out.open("w", encoding="utf-8") as fh:
    fh.write("# Заявки из текста\n\nСобрано скриптом. Не редактировать вручную.\n\n")
    for kind in ("МЕХАНИКА", "ВОПРОС", "ЧЕРНОВИК"):
        items = [r for r in rows if r[0] == kind]
        if not items:
            continue
        fh.write(f"\n## {kind} — {len(items)}\n\n")
        for _, path, line, body in items:
            fh.write(f"- `{path}:{line}` — {body}\n")
print(f"заявок: {len(rows)} → {out}")
