#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Вшивает скрипты кампании в скачанный лист GMentor.

    python скрипты/gmentor_patch_sheet.py лист.xml
    python скрипты/gmentor_patch_sheet.py лист.xml --out готовый.xml

Зачем это нужно. Поле Custom JS на обычном листе GURPS недоступно:
кнопка скрыта классом `show-in-custom-char-mode-only`, а сам код
выполняется только внутри

    if (customCharMode){ eval(base64_to_utf8(gm("gc-script").html())); }

Режим `customCharMode` включается атрибутом `custom-char` у `<character>`.
Значение `extend-mentor` — это «расширение стандартных листов»: лист
остаётся обычным листом GURPS, но получает свой JavaScript и свои стили.

## Когда этот скрипт НЕ нужен

Если лист уже существует и его жалко перезаписывать — атрибут ставится
кнопкой: настройки листа → раздел «Кастомный код» → «Включить для
стандартного листа». После неё справа появляется иконка `</>` с редактором
JS, куда достаточно вставить `каталог/gmentor/hrom-2.0.js`. Решение 0075.

Этот скрипт остаётся для другого случая: когда лист надо выдать **готовым**,
чтобы игрок ничего не включал и никуда не вставлял. Так собирается шаблон
нового персонажа (`render_gmentor_template.py`) и так же чинится лист,
на котором счётчик отстал от исходников.

Скрипт делает три вещи: ставит атрибут, склеивает
`podklyuchenie.js` и `hrom-2.0.js` и кладёт их в `<gc-script>` тем же
кодированием, что и сам Ментор — base64 от UTF-8
(`btoa(unescape(encodeURIComponent(str)))` в functions.js).

Порядок работы:

    1. На листе: Скачать → Файл ментора  (получится .xml)
    2. python скрипты/gmentor_patch_sheet.py скачанный.xml
    3. На листе: Перезаписать → выбрать полученный файл

После этого на листе появятся кнопки библиотек и панель Хрома 2.0.
"""
import sys, re, base64, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIBDIR = ROOT / "каталог" / "gmentor"

# Порядок важен: сначала подключение библиотек, потом счётчик.
SCRIPTS = ["podklyuchenie.js", "hrom-2.0.js"]

ap = argparse.ArgumentParser()
ap.add_argument("sheet", help="скачанный с Ментора файл листа (.xml)")
ap.add_argument("--out", default="", help="куда писать (по умолчанию рядом, с суффиксом)")
ap.add_argument("--scripts", nargs="*", default=SCRIPTS, help="какие скрипты вшить")
a = ap.parse_args()

source = Path(a.sheet)
if not source.exists():
    sys.exit(f"нет файла: {source}")

text = source.read_text(encoding="utf-8")

# ------------------------------------------------------------ атрибут режима

match = re.search(r"<character\b([^>]*)>", text)
if not match:
    sys.exit("в файле нет тега <character> — это точно лист, скачанный как «Файл ментора»?")

attrs = match.group(1)
if "custom-char" in attrs:
    print("атрибут custom-char уже стоял, не трогаю")
else:
    text = (text[:match.start()] +
            f'<character{attrs} custom-char="extend-mentor">' +
            text[match.end():])
    print('добавлен custom-char="extend-mentor"')

# ------------------------------------------------------------------- скрипты

chunks = []
for name in a.scripts:
    path = LIBDIR / name
    if not path.exists():
        sys.exit(f"нет скрипта: {path}")
    chunks.append(f"// ===== {name} =====\n" + path.read_text(encoding="utf-8"))

code = "\n\n".join(chunks)
if "ВСТАВИТЬ_БАЗОВЫЙ_URL" in code:
    sys.exit("в podklyuchenie.js не подставлен адрес библиотек — правь BASE")

encoded = base64.b64encode(code.encode("utf-8")).decode("ascii")

# Старый блок убираем целиком, иначе Ментор выполнит оба.
text, removed = re.subn(r"<gc-script>.*?</gc-script>", "", text, flags=re.DOTALL)
if removed:
    print(f"убран прежний gc-script ({removed} шт.)")

closing = text.rfind("</character>")
if closing == -1:
    sys.exit("не нашёл закрывающий </character>")
text = text[:closing] + f"<gc-script>{encoded}</gc-script>" + text[closing:]

# --------------------------------------------------------------------- вывод

target = Path(a.out) if a.out else source.with_name(source.stem + "-с-хромом.xml")
target.write_text(text, encoding="utf-8")

print(f"вшито {len(code)} знаков кода из {len(a.scripts)} файлов")
print(f"готово: {target}")
print()
print("теперь на листе: Перезаписать → выбрать этот файл")
