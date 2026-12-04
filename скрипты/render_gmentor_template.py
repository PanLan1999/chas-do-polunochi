#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает стандартный лист персонажа GMentor с лимитами кампании."""
import sys, argparse
from xml.sax.saxutils import escape
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIBDIR = ROOT / "каталог" / "gmentor"
ap = argparse.ArgumentParser()
ap.add_argument("--name", default="Новый персонаж", help="имя в шаблоне")
ap.add_argument("--points", type=int, default=250, help="стартовые очки")
ap.add_argument("--out", default="", help="куда писать")
ap.add_argument("--stdout", action="store_true", help="напечатать, не записывая")
a = ap.parse_args()

today = date.today().strftime("%d.%m.%Y")

template = f"""<!--?xml version="1.0" encoding="UTF8" ?-->
<character version="2">
\t<created_date>{today}</created_date>
\t<modified_date>{today}</modified_date>
\t<profile>
\t\t<name>{escape(a.name)}</name>
\t\t<player_name></player_name>
\t\t<campaign>Час до Полуночи</campaign>
\t\t<tech_level>10</tech_level>
\t\t<title></title>
\t\t<age></age>
\t\t<birthday></birthday>
\t\t<eyes></eyes>
\t\t<hair></hair>
\t\t<skin></skin>
\t\t<handedness></handedness>
\t\t<height></height>
\t\t<weight></weight>
\t\t<gender></gender>
\t\t<race>Человек</race>
\t\t<religion></religion>
\t\t<sm>0</sm>
\t\t<notes>Калифорния, 2121. Расходы на жизнь в месяц = $600 при Статусе 0.</notes>
\t</profile>
\t<hp>0</hp>
\t<fp>0</fp>
\t<total_points>{a.points}</total_points>
\t<earn_points>0</earn_points>
\t<disadvantages_threshold>-50</disadvantages_threshold>
\t<quirks_threshold>-5</quirks_threshold>
\t<st>10</st>
\t<dx>10</dx>
\t<iq>10</iq>
\t<ht>10</ht>
\t<will>0</will>
\t<perception>0</perception>
\t<speed>0</speed>
\t<move>0</move>
\t<hp_lost total=""></hp_lost>
\t<fp_lost total=""></fp_lost>
\t<condition_list></condition_list>
\t<advantage_list>
\t\t<advantage_container open="yes" color="2">
\t\t\t<name>Импланты</name>
\t\t\t<notes>Перетаскивай сюда из библиотеки «Час до Полуночи», раздел имплантов.</notes>
\t\t\t<modifier>
\t\t\t\t<name>Импланты покупаются за деньги и стоят 0 очков (решение 0001)</name>
\t\t\t\t<cost type="percentage">-100</cost>
\t\t\t</modifier>
\t\t</advantage_container>
\t\t<advantage_container open="yes">
\t\t\t<name>Преимущества</name>
\t\t</advantage_container>
\t\t<advantage_container open="yes">
\t\t\t<name>Недостатки</name>
\t\t\t<notes>До −50 очков. Больше — ошибка, а не особенность персонажа.</notes>
\t\t</advantage_container>
\t\t<advantage_container open="yes">
\t\t\t<name>Причуды</name>
\t\t\t<notes>До 5 штук, −5 суммарно.</notes>
\t\t</advantage_container>
\t</advantage_list>
\t<skill_list></skill_list>
\t<spell_list></spell_list>
\t<equipment_list></equipment_list>
\t<notes>Стартовое богатство $50 000 при Статусе 0.</notes>
</character>
"""

if a.stdout:
    sys.stdout.write(template)
else:
    target = Path(a.out) if a.out else LIBDIR / "shablon-personazha.xml"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(template, encoding="utf-8")
    try:
        shown = target.relative_to(ROOT)
    except ValueError:
        shown = target
    print(f"{shown}: шаблон на {a.points} очков")
