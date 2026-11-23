#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает ОДНУ библиотеку кампании для GMentor: хром и всё снаряжение разом.

    python скрипты/render_gmentor_all.py
    python скрипты/render_gmentor_all.py --no-art
    python скрипты/render_gmentor_all.py --out каталог/gmentor/moya.xml

Результат — `каталог/gmentor/chas-do-polunochi.xml`.

## Зачем, если библиотеки уже собираются

`render_gmentor_lib.py` и `render_gmentor_gear.py` делают пять отдельных
файлов, и каждый становится отдельным листом-складом на gmentor.ru. Пять
складов — пять кодов в `setCustomLib`, пять заливок при каждом обновлении
и пять кнопок в панели.

Этот скрипт склеивает то же самое в один файл: одна заливка, один код,
одна кнопка. Внутри всё разложено по разделам, поэтому ничего не теряется.

## Что получается внутри

Файл библиотеки — фрагмент, а не документ: Ментор вставляет его внутрь
своего `<lib-xml>` и разбирает как HTML. Поэтому корневого элемента нет,
а объявление xml закомментировано (см. аудит/gmentor-tochki-rasshireniya.md).

    <name>Час до Полуночи</name>
    <notes>...</notes>
    <advantage_list>      импланты, сгруппированные по частям тела
    <equipment_list>      Оружие / Броня / Гранаты / Обвесы

Обе секции в одном файле — это нормально: библиотека грузится тем же
кодом, что и лист персонажа, а у листа есть и то и другое. Панель Ментора
разложит их по своим вкладкам сама.

## Почему расширение .xml, а не .adq

Диалог кнопки «Перезаписать» фильтрует по `.xml .gcs .gct`. Файл с
расширением `.adq` в нём просто не виден, и приходится переключать фильтр
на «Все файлы» — лишний шаг там, где его можно не делать.

## Как этим пользоваться

1. На gmentor.ru создайте новый пустой лист — он станет складом.
2. «Перезаписать» → выберите `каталог/gmentor/chas-do-polunochi.xml`.
   Лист превратится в библиотеку.
3. Скопируйте 32-символьный код листа из адресной строки.
4. На боевом листе в поле Custom JS:

       setCustomLib("<код склада>", "Час до Полуночи");

5. Туда же ниже — содержимое `каталог/gmentor/hrom-2.0.js`, чтобы
   появилась панель счётчика Хрома 2.0.

Скрипт не заменяет собой render_gmentor_lib.py и render_gmentor_gear.py:
он их вызывает. Правьте YAML, гоняйте этот скрипт — он пересоберёт всё.
"""
import sys, argparse, subprocess, re, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "скрипты"
OUT_DEFAULT = ROOT / "каталог" / "gmentor" / "chas-do-polunochi.xml"

# Разделы снаряжения: ключ --only у render_gmentor_gear.py и заголовок,
# под которым группа ляжет в общей библиотеке.
# Заголовок None означает «без обёртки»: раздел уже сам разложен по
# контейнерам верхнего уровня и лишний слой только добавит клик. Так
# устроено оружие — оно делится по семейству метания (решение 0041).
SECTION_NAME = {"oruzhie": "оружие"}   # для строки-сводки в заметках
GEAR = [
    ("oruzhie", None),
    ("bronya", "Броня"),
    ("granaty", "Гранаты"),
    ("boepripasy", "Боеприпасы"),
    ("obvesy", "Обвесы"),
    ("blizhniy-boy", "Ближнебойное оружие"),
]

# Цветная метка раздела — данные/gmentor_cveta.yaml, решение 0073.
# Вложенные группы красят сами генераторы; здесь только четыре контейнера
# верхнего уровня, которые склеивает этот скрипт.
_CVETA_FILE = ROOT / "данные" / "gmentor_cveta.yaml"
try:
    import yaml as _yaml
    _CVETA = (_yaml.safe_load(_CVETA_FILE.read_text(encoding="utf-8"))
              if _CVETA_FILE.exists() else {}) or {}
except Exception:
    _CVETA = {}
CVET_RAZDELY = (_CVETA.get("snaryazhenie") or {}).get("razdely") or {}


def color_razdela(title):
    """Атрибут color="N" для контейнера раздела снаряжения."""
    value = CVET_RAZDELY.get(title)
    return f' color="{value}"' if value is not None else ""


ap = argparse.ArgumentParser()
# Ключа --points больше нет: очки у имплантов книжные, других не бывает
# (решение 0079). Хром 2.0 считает по ним лист, а не библиотека.
ap.add_argument("--no-art", action="store_true",
                help="не вкладывать картинки имплантов")
ap.add_argument("--out", default="", help="куда писать")
ap.add_argument("--stdout", action="store_true", help="напечатать, не записывая")
args = ap.parse_args()


def run(script, extra):
    """Запускает генератор и возвращает его вывод.

    Через подпроцесс, а не импортом: у обоих генераторов argparse живёт
    на уровне модуля, и импорт разобрал бы НАШИ аргументы как свои.
    """
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    cmd = [sys.executable, str(SCRIPTS / script), "--stdout"] + extra
    res = subprocess.run(cmd, capture_output=True, env=env)
    if res.returncode != 0:
        err = res.stderr.decode("utf-8", "replace").strip()
        sys.exit(f"{script} упал (код {res.returncode}):\n{err}")
    return res.stdout.decode("utf-8").replace("\r\n", "\n")


def section(text, tag, who):
    """Вырезает содержимое <tag>…</tag> — без самих тегов."""
    m = re.search(rf"<{tag}>\n?(.*)\n?</{tag}>", text, re.S)
    if not m:
        sys.exit(f"в выводе {who} нет секции <{tag}> — формат генератора изменился")
    body = m.group(1).strip("\n")
    if not body.strip():
        sys.exit(f"секция <{tag}> у {who} пуста")
    return body


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def count_equipment(body):
    """Сколько предметов снаряжения — листья, без контейнеров-разделов."""
    return len(re.findall(r"<equipment\b(?![^>]*_container)", body))


def count_implants(body):
    """Сколько имплантов.

    Считаются только `type="meta trait"` — так Ментор размечает отдельный
    имплант. Группы частей тела («Руки», «Ноги») — обычные контейнеры без
    типа, и в счёт не идут: иначе к 155 имплантам прибавились бы 16 групп.
    """
    return len(re.findall(r'<advantage_container[^>]*type="meta trait"', body))


# ── импланты ──────────────────────────────────────────────────────────
lib_args = ["--no-art"] if args.no_art else []
implants_raw = run("render_gmentor_lib.py", lib_args)
implants = section(implants_raw, "advantage_list", "render_gmentor_lib.py")
n_implants = count_implants(implants)

# ── снаряжение: четыре генератора, каждый в свой контейнер ────────────
gear_blocks = []
gear_counts = []
for key, title in GEAR:
    raw = run("render_gmentor_gear.py", ["--only", key])
    body = section(raw, "equipment_list", f"render_gmentor_gear.py --only {key}")
    n = count_equipment(body)
    gear_counts.append((title or SECTION_NAME.get(key, key), n))

    if title is None:
        # раздел уже разложен генератором по контейнерам верхнего уровня
        gear_blocks.append(body)
        continue

    # Свой контейнер верхнего уровня на каждый раздел: без него все
    # «Куртки» и «Прицелы» свалятся в один плоский список
    # и станут неразличимы.
    gear_blocks.append(
        f'<equipment_container open="no"{color_razdela(title)}>\n'
        f'\t<description>{esc(title)}</description>\n'
        f'\t<notes>{n} шт.</notes>\n'
        f'{body}\n'
        f'</equipment_container>'
    )

# ── программы: свой генератор, свой контейнер ─────────────────────────
# Софт живёт отдельным файлом данных и отдельным рендером (решение 0090),
# но в общей библиотеке ему место рядом с остальным снаряжением: программа
# в GURPS 4e — предмет, а не черта.
prog_raw = run("render_gmentor_software.py", [])
prog_body = section(prog_raw, "equipment_list", "render_gmentor_software.py")
n_prog = count_equipment(prog_body)
gear_counts.append(("Программы", n_prog))
gear_blocks.append(
    f'<equipment_container open="no"{color_razdela("Программы")}>\n'
    f'\t<description>Программы</description>\n'
    f'\t<notes>{n_prog} шт.</notes>\n'
    f'{prog_body}\n'
    f'</equipment_container>'
)

# ── компьютеры: тоже свой генератор ───────────────────────────────────
# Железо, на котором программы крутятся (решение 0091). Цена и Сложность
# у каждой сборки считаются из модели и опций, а не лежат числом.
comp_raw = run("render_gmentor_computers.py", [])
comp_body = section(comp_raw, "equipment_list", "render_gmentor_computers.py")
n_comp = count_equipment(comp_body)
gear_counts.append(("Компьютеры", n_comp))
gear_blocks.append(
    f'<equipment_container open="no"{color_razdela("Компьютеры")}>\n'
    f'\t<description>Компьютеры</description>\n'
    f'\t<notes>{n_comp} шт.</notes>\n'
    f'{comp_body}\n'
    f'</equipment_container>'
)

# ── медицина: свой генератор, свой контейнер ──────────────────────────
# Снаряжение и препараты медика ТУ10 из книг со страницей (решение 0103).
# Без иммиков: здесь лежат импланты, а решение 0079 убрало отсюда Хром 2.0;
# иммики с описанием под Хром 2.0 — только в biblioteka-medicina.xml (0104).
med_raw = run("render_gmentor_medicine.py", ["--svodnaya"])
med_body = section(med_raw, "equipment_list", "render_gmentor_medicine.py")
n_med = count_equipment(med_body)
gear_counts.append(("Медицина", n_med))
gear_blocks.append(
    f'<equipment_container open="no"{color_razdela("Медицина")}>\n'
    f'\t<description>Медицина</description>\n'
    f'\t<notes>{n_med} шт.</notes>\n'
    f'{med_body}\n'
    f'</equipment_container>'
)

gear_note = ", ".join(f"{t.lower()} {n}" for t, n in gear_counts)
notes = (f"Библиотека кампании «Час до Полуночи». Собрано из данные/*.yaml. "
         f"Импланты: {n_implants} шт., очки книжные. "
         f"Снаряжение: {gear_note}.")

out = [
    '<!--?xml version="1.0" encoding="UTF-8" ?-->',
    "<name>Час до Полуночи</name>",
    f"<notes>{esc(notes)}</notes>",
    "<advantage_list>",
    implants,
    "</advantage_list>",
    "<equipment_list>",
    "\n".join(gear_blocks),
    "</equipment_list>",
    "",
]
text = "\n".join(out)

if args.stdout:
    sys.stdout.write(text)
else:
    target = Path(args.out) if args.out else OUT_DEFAULT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")
    try:
        shown = target.relative_to(ROOT)
    except ValueError:
        shown = target          # --out мог увести файл за пределы проекта
    total_gear = sum(n for _, n in gear_counts)
    print(f"{shown}: {n_implants} имплантов + {total_gear} предметов "
          f"({gear_note})")
