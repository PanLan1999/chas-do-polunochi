#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает пустой лист кампании для GMentor — заготовку нового персонажа.

    python скрипты/render_gmentor_template.py
    python скрипты/render_gmentor_template.py --name "Мосол" --out мосол.xml

Результат — `каталог/gmentor/shablon-personazha.xml`. Его грузят кнопкой
«Перезаписать» на новом пустом листе, и дальше персонаж собирается с нуля:
библиотеки кампании уже подключены, счётчик Хрома 2.0 уже считает.

## Что уже стоит в шаблоне

Лимиты кампании из CLAUDE.md, чтобы их не приходилось выставлять руками
и чтобы лист сам ругался при выходе за них:

    250 очков · недостатки до −50 · причуды до −5 · ТУ10

Контейнер «Импланты» идёт с модификатором −100%. Это не украшение:
так Ментор обнуляет стоимость всего, что лежит внутри, и хром перестаёт
съедать очки персонажа — ровно решение 0001. Приём подсмотрен в живом
листе Харви Оуэна, где он и работает.

Побочный эффект того же модификатора: Ментор считает стоимость вложенных
черт нулевой, поэтому счётчик Нагрузки не может опираться на его расчёт
и считает сам. Это учтено в `hrom-2.0.js`.

## Скрипты

В `<gc-script>` вшит **только** `hrom-2.0.js` — счётчик Нагрузки, порогов,
Тира и Дрейфа. Кодирование то же, что применяет сам Ментор: base64 от UTF-8.
Атрибут `custom-char="extend-mentor"` включает режим, без которого поле
Custom JS недоступно, а код не выполняется.

### Почему подключения библиотек здесь больше нет

Раньше сюда же вшивался `podklyuchenie.js`, тянувший пять библиотек
с гиста. С появлением сводной библиотеки (`render_gmentor_all.py`) она
заливается на gmentor.ru отдельным листом-складом и подключается одной
строкой на боевом листе:

    setCustomLib("<32-символьный код листа-склада>", "Час до Полуночи");

Держать это в шаблоне стало вредно. Адрес гиста и код листа-склада —
величины, которые живут дольше шаблона и меняются независимо от него;
вшитые в base64, они превращались в неправимую строку внутри XML.
Шаблон отвечает за одно: чтобы новый лист сразу считал киберпсихоз.
Откуда брать железо — решает тот, кто садится его собирать.

Нужен прежний вариант с гистом — добавьте `podklyuchenie.js` обратно
в список `SCRIPTS` ниже.
"""
import sys, base64, argparse
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIBDIR = ROOT / "каталог" / "gmentor"
# Только счётчик. Подключение библиотек живёт отдельно — см. шапку файла.
SCRIPTS = ["hrom-2.0.js"]

ap = argparse.ArgumentParser()
ap.add_argument("--name", default="Новый персонаж", help="имя в шаблоне")
ap.add_argument("--points", type=int, default=250, help="стартовые очки")
ap.add_argument("--out", default="", help="куда писать")
ap.add_argument("--stdout", action="store_true", help="напечатать, не записывая")
a = ap.parse_args()

chunks = []
for name in SCRIPTS:
    path = LIBDIR / name
    if not path.exists():
        sys.exit(f"нет скрипта: {path}")
    chunks.append(f"// ===== {name} =====\n" + path.read_text(encoding="utf-8"))

code = "\n\n".join(chunks)
# Проверка нужна, только если подключение библиотек вернули в SCRIPTS.
if "ВСТАВИТЬ_БАЗОВЫЙ_URL" in code:
    sys.exit("в podklyuchenie.js не подставлен адрес библиотек — правь BASE")

encoded = base64.b64encode(code.encode("utf-8")).decode("ascii")
today = date.today().strftime("%d.%m.%Y")

template = f"""<!--?xml version="1.0" encoding="UTF8" ?-->
<character version="2" custom-char="extend-mentor">
\t<created_date>{today}</created_date>
\t<modified_date>{today}</modified_date>
\t<profile>
\t\t<name>{a.name}</name>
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
\t\t\t<notes>Хром кампании. Перетаскивай сюда из библиотеки «Час до Полуночи», раздел имплантов.</notes>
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
<gc-script>{encoded}</gc-script>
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
    print(f"{shown}: шаблон на {a.points} очков, вшито {len(code)} знаков кода")
