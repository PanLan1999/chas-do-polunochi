#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка описаний оружия из данные/weapon_prose.yaml.

    python скрипты/validate_weapon_prose.py

Текст проверить на «хорошо написано» машина не может, а на «не разъехалось
с каталогом» — вполне. Именно это здесь и ловится:

- у каждого ствола из weapons.yaml есть описание, и наоборот;
- описание не пустое и не превратилось в заглушку;
- файл по-прежнему помечен черновиком (meta.draft), пока его не вычитали
  руками: снятая пометка — это заявление «текст авторский», и оно должно
  делаться осознанно.

Уровни: S0 роняет сборку, S1 — ошибка, S2 — к сведению.
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "данные"

PROSE_FILE = DATA / "weapon_prose.yaml"
if not PROSE_FILE.exists():
    sys.exit("данные/weapon_prose.yaml нет")

doc = yaml.safe_load(PROSE_FILE.read_text(encoding="utf-8")) or {}
prose = doc.get("prose") or {}
meta = doc.get("meta") or {}
weapons = yaml.safe_load(
    (DATA / "weapons.yaml").read_text(encoding="utf-8"))["weapons"]

problems = []


def bad(sev, wid, msg):
    problems.append((sev, wid, msg))


ids = {w["id"]: w for w in weapons}

for wid in sorted(set(ids) - set(prose)):
    bad("S1", wid, f"нет описания — «{ids[wid].get('name')}» попадёт "
                   f"в библиотеку пустым")

for wid in sorted(set(prose) - set(ids)):
    bad("S1", wid, "описание есть, а ствола с таким id в weapons.yaml нет — "
                   "переименовали или удалили")

MIN_LEN = 60
for wid, text in sorted(prose.items()):
    if wid not in ids:
        continue
    body = (text or "").strip()
    if not body:
        bad("S1", wid, "описание пустое")
        continue
    if len(body) < MIN_LEN:
        bad("S2", wid, f"описание короче {MIN_LEN} знаков ({len(body)}) — "
                       f"похоже на заглушку")
    if "TODO" in body or "(описания нет)" in body:
        bad("S1", wid, "в описании осталась заглушка")

if not meta.get("draft"):
    bad("S2", "meta", "пометка draft снята — значит, текст объявлен "
                      "вычитанным вручную")

order = {"S0": 0, "S1": 1, "S2": 2}
for sev, wid, msg in sorted(problems, key=lambda p: (order[p[0]], p[1])):
    print(f"[{sev}] {wid}: {msg}")

counts = {s: sum(1 for p in problems if p[0] == s) for s in order}
print(f"\nстволов: {len(ids)}, описаний: {len(prose)}")
print(f"замечаний: {len(problems)}  "
      f"(S0: {counts['S0']}, S1: {counts['S1']}, S2: {counts['S2']})")

sys.exit(1 if counts["S0"] else 0)
