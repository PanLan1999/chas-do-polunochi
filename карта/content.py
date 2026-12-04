# -*- coding: utf-8 -*-
"""Аудит содержимого: пустые карточки, потерянные поля, задвоенные имена,
следы черновика, битая типографика."""
import io, re, json, sys

# по умолчанию — файл из каталога сборки; в репозитории его нет, поэтому
# обычно запускают так: python content.py index.html
src = io.open(sys.argv[1] if len(sys.argv) > 1 else 'la2121.html', encoding='utf-8-sig').read()


def block(name):
    i = src.index('const %s=[' % name)
    return src[i:src.index('\n];', i)]


def records(name):
    """Грубый разбор списка объектов: делим по началу записи в первой колонке."""
    b = block(name)
    parts = re.split(r'\n(?=\{id:)', b[b.index('['):])
    out = []
    for p in parts:
        m = re.match(r"\{id:'([^']+)'", p.strip())
        if m:
            out.append((m.group(1), p))
    return out


issues, notes = [], []
NAMES = {}
for nm in ('DISTRICTS', 'GANGS', 'CORPS', 'POLICE', 'POIS'):
    for rid, body in records(nm):
        n = re.search(r",n:'((?:[^'\\]|\\.)*)'", body)
        name = n.group(1) if n else ''
        NAMES.setdefault(name.lower(), []).append((nm, rid))
        # проза
        xs = re.search(r"\sx:(\[|')", body)
        text = ''
        if xs:
            seg = body[xs.start():]
            text = ' '.join(re.findall(r"'((?:[^'\\]|\\.)*)'", seg[:6000]))
        if len(text) < 45:
            issues.append('%s/%s — карточка почти пустая (%d знаков)' % (nm, rid, len(text)))
        for mark in ('TODO', 'ЧЕРНОВИК', 'lorem', '???'):
            if mark.lower() in body.lower():
                issues.append('%s/%s — след черновика: %s' % (nm, rid, mark))
        if '  ' in text:
            notes.append('%s/%s — двойные пробелы в тексте' % (nm, rid))
        if re.search(r'[а-яё]"[а-яё]', text, re.I):
            notes.append('%s/%s — прямые кавычки вместо ёлочек' % (nm, rid))

for name, who in NAMES.items():
    if len(who) > 1 and name:
        issues.append('одинаковые названия: %s — %s' % (name, ', '.join('%s/%s' % w for w in who)))

# районы: обязательные поля
for rid, body in records('DISTRICTS'):
    d = re.search(r',d:(\d)', body)
    if not d or not (1 <= int(d.group(1)) <= 5):
        issues.append('район %s — уровень угрозы вне 1..5' % rid)
    for f, human in (('en:', 'английское имя'), ('c:[', 'центр'), ('t:[', 'теги')):
        if f not in body:
            issues.append('район %s — нет поля: %s' % (rid, human))

# банды: почерк
for rid, body in records('GANGS'):
    for f, human in (('st:', 'стиль'), ('ch:', 'хром'), ('ca:', 'машины'),
                     ('rel:', 'расклад'), ('col:', 'цвет'), ('grp:', 'группа')):
        if f not in body:
            issues.append('банда %s — нет поля: %s' % (rid, human))

# места и корпорации: координаты и вид
for nm in ('CORPS', 'POLICE', 'POIS'):
    for rid, body in records(nm):
        if 'at:[' not in body:
            issues.append('%s/%s — нет координат' % (nm, rid))
        if not re.search(r",k:'\w+'", body):
            issues.append('%s/%s — нет вида' % (nm, rid))

# ссылки на район у объектов, помеченных как «за краем карты»
for rid, body in records('POIS'):
    if "k:'off'" in body and re.search(r"dist:'", body):
        notes.append('место %s помечено «за краем карты», но привязано к району' % rid)

print('── аудит содержимого ──')
print('  записей:', sum(len(records(n)) for n in ('DISTRICTS', 'GANGS', 'CORPS', 'POLICE', 'POIS')))
print()
if issues:
    print('НАДО ПОПРАВИТЬ:')
    for i in dict.fromkeys(issues): print('  ✗', i)
else:
    print('  обязательные поля на месте, пустых карточек нет')
if notes:
    print('мелочи:')
    for i in list(dict.fromkeys(notes))[:20]: print('  ·', i)
    if len(set(notes)) > 20: print('  … и ещё', len(set(notes)) - 20)
