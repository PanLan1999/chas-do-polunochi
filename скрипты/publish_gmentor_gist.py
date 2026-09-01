#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Публикует библиотеки GMentor в Gist, откуда их тянет лист персонажа.

    python скрипты/publish_gmentor_gist.py           # собрать и выложить
    python скрипты/publish_gmentor_gist.py --check   # только проверить, что лежит
    python скрипты/publish_gmentor_gist.py --gist <id>

Порядок работы такой: правишь `данные/*.yaml`, пересобираешь библиотеки
рендерами, гонишь этот скрипт — и на всех листах, где прописан
`каталог/gmentor/podklyuchenie.js`, библиотека обновилась. Перезаливать
файлы на сам Ментор не нужно.

Гист секретный: в поиске не появляется, но открывается у любого, кто знает
ссылку. Это не приватность, а неизвестность — учитывай, кому даёшь адрес.

Требует `gh`, авторизованный со скоупом `gist`. Обновление идёт через
`gh api`, а не `gh gist edit`: последний открывает редактор и в скрипте
бесполезен.
"""
import sys, json, argparse, subprocess, tempfile, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIBDIR = ROOT / "каталог" / "gmentor"

GIST_ID = "e7cc895be65001f7518fd6ebfe816ea7"

# Что публикуем. Скрипты подключения намеренно не выкладываем: они
# вставляются в лист руками и в библиотеке им делать нечего.
# `hrom-2.0-ochki.adq` из списка убран (решение 0079): очки у имплантов
# теперь книжные всегда, и файл стал побайтовой копией `hrom-2.0.adq`.
FILES = ["chas-do-polunochi.xml",
         "hrom-2.0.adq",
         "oruzhie.eqp", "bronya.eqp", "granaty.eqp", "obvesy.eqp",
         "programmy.eqp", "kompyutery.eqp"]

ap = argparse.ArgumentParser()
ap.add_argument("--gist", default=GIST_ID, help="id гиста")
ap.add_argument("--check", action="store_true", help="только показать, что сейчас лежит")
a = ap.parse_args()


def gh(*args, payload=None):
    """Вызов gh. Тело запроса уходит файлом: 500 КБ в аргументах не живут."""
    command = ["gh", *args]
    tmp = None
    try:
        if payload is not None:
            handle, tmp = tempfile.mkstemp(suffix=".json")
            with os.fdopen(handle, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False)
            command += ["--input", tmp]
        done = subprocess.run(command, capture_output=True, text=True,
                              encoding="utf-8")
    finally:
        if tmp:
            os.unlink(tmp)

    if done.returncode != 0:
        sys.exit(f"gh не справился:\n{done.stderr.strip()}")
    return done.stdout


if a.check:
    data = json.loads(gh("api", f"/gists/{a.gist}"))
    print(f"гист   : {data['html_url']}")
    print(f"публичный: {'да' if data['public'] else 'нет (secret)'}")
    print()
    for name, meta in data["files"].items():
        print(f"  {name:22} {meta['size']:>8} байт")
    sys.exit(0)


missing = [name for name in FILES if not (LIBDIR / name).exists()]
if missing:
    sys.exit("нет файлов, сначала собери рендерами: " + ", ".join(missing))

payload = {"files": {}}
sent = {}
for name in FILES:
    # read_text приводит переводы строк к \n, и в гист уезжает именно этот
    # текст. Сверять его с размером файла на диске нельзя: на Windows тот
    # лежит с \r\n и всегда будет больше. Меряем то, что отправили.
    content = (LIBDIR / name).read_text(encoding="utf-8")
    payload["files"][name] = {"content": content}
    sent[name] = len(content.encode("utf-8"))

gh("api", "--method", "PATCH", f"/gists/{a.gist}", payload=payload)

# Проверяем не свою же отправку, а то, что реально лежит на той стороне.
data = json.loads(gh("api", f"/gists/{a.gist}"))
print(f"выложено в {data['html_url']}")
ok = True
for name in FILES:
    meta = data["files"].get(name)
    if not meta:
        print(f"  {name:22} ПРОПАЛ")
        ok = False
        continue
    if meta["size"] == sent[name]:
        mark = "ok"
    else:
        mark = f"РАЗОШЛОСЬ (отправлено {sent[name]})"
        ok = False
    print(f"  {name:22} {meta['size']:>8} байт  {mark}")

if not ok:
    sys.exit(1)
