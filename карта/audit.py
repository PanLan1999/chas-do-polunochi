# -*- coding: utf-8 -*-
"""Статическая проверка собранной страницы: браузера в среде нет, поэтому
ищем то, что ломается наверняка — опечатки в id, повторные объявления,
незакрытые теги, ссылки на несуществующие классы и данные."""
import io, re, sys
from html.parser import HTMLParser

src = io.open(sys.argv[1] if len(sys.argv) > 1 else 'la2121.html', encoding='utf-8').read()
bad = []
warn = []

# ── разделяем разметку и скрипт ──────────────────────────────────
mk_a = src.index('</style>') + 8
mk_b = src.index('<script>', mk_a)
markup = src[mk_a:mk_b]
css = src[:mk_a]
js = src[mk_b:]

# ── 1. id, к которым обращается скрипт, должны существовать ──────
ids = set(re.findall(r'\bid="([^"]+)"', markup))
for m in re.finditer(r"getElementById\('([^']+)'\)", js):
    if m.group(1) not in ids:
        bad.append('нет элемента с id=' + m.group(1))

# ── 2. классы из querySelector должны быть в разметке или в CSS ──
cls_markup = set()
for m in re.finditer(r'class="([^"]+)"', markup):
    cls_markup.update(m.group(1).split())
cls_js = set(re.findall(r"class=\\?[\"']([a-z][\w -]*)", js))
cls_js |= set(re.findall(r"className='([a-z][\w ]*)'", js))
cls_js |= set(re.findall(r"classList\.(?:add|toggle|remove)\('([\w-]+)'", js))
for _c in list(cls_js):
    cls_js.update(_c.split())
# элементы, которые скрипт создаёт сам
ids |= set(re.findall(r'id=\\?"([\w-]+)\\?"', js))
for m in re.finditer(r"querySelector(?:All)?\('([^']+)'\)", js):
    sel = m.group(1)
    for c in re.findall(r'\.([\w-]+)', sel):
        if c not in cls_markup and c not in cls_js:
            bad.append('селектор .%s ни в разметке, ни в шаблонах скрипта' % c)

# ── 3. повторные объявления верхнего уровня — гарантированный сбой ──
decl = {}
for m in re.finditer(r'^(?:const|let|var|function)\s+([A-Za-z_$][\w$]*)', js, re.M):
    decl[m.group(1)] = decl.get(m.group(1), 0) + 1
dups = [k for k, v in decl.items() if v > 1]
if dups:
    bad.append('объявлено дважды: ' + ', '.join(sorted(dups)))

# ── 4. вложенность тегов разметки ────────────────────────────────
VOID = {'br', 'img', 'input', 'link', 'meta', 'hr', 'source', 'path', 'rect', 'circle', 'use'}


class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.err = []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append((tag, self.getpos()[0]))

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack:
            self.err.append('лишний </%s> в строке %d' % (tag, self.getpos()[0]))
            return
        if self.stack[-1][0] != tag:
            self.err.append('</%s> в строке %d, а открыт <%s> из строки %d'
                            % (tag, self.getpos()[0], self.stack[-1][0], self.stack[-1][1]))
            return
        self.stack.pop()


p = P(); p.feed(markup)
bad += p.err
if p.stack:
    bad.append('не закрыты: ' + ', '.join('<%s> строка %d' % t for t in p.stack))

# ── 5. data-атрибуты, которые читает скрипт ──────────────────────
ds = set(re.findall(r'dataset\.(\w+)', js))
attrs = set()
for m in re.finditer(r'data-([\w-]+)=', src):
    a = m.group(1)
    attrs.add(re.sub(r'-(\w)', lambda x: x.group(1).upper(), a))
for d in ds:
    if d not in attrs:
        bad.append('читается dataset.%s, но такого data-атрибута нигде нет' % d)

# ── 6. картинки и иконки на месте ───────────────────────────────
for what, pat in (('иконка вкладки', r'<link rel="icon" href="data:image/png;base64,'),
                  ('иконка для домашнего экрана', r'<link rel="apple-touch-icon" href="data:image/png;base64,'),
                  ('обложка на заставке', r'class="intro-cover"[^>]*src="data:image/jpeg;base64,')):
    if not re.search(pat, src, re.S):
        bad.append('нет: ' + what)

# ── 7. мобильная вёрстка ────────────────────────────────────────
for what, pat in (('медиазапрос под телефоны', r'@media \(max-width:900px\)'),
                  ('безопасные зоны выреза', r'env\(safe-area-inset'),
                  ('крупный шрифт поиска против зума iOS', r'\.search input\{font-size:16px\}'),
                  ('лицензия OSM видна на телефоне', r'\.legend \.attr\{margin:0;padding:0;border:0')):
    if not re.search(pat, src):
        bad.append('нет: ' + what)
if re.search(r'@media \(max-width:900px\)\{[^}]*\.legend\{display:none\}', src, re.S):
    bad.append('на телефоне спрятана лицензия OSM')

# ── 8. связность данных ─────────────────────────────────────────
def arr(name):
    i = src.index('const %s=[' % name)
    return src[i:src.index('\n];', i)]

D = set(re.findall(r"\{id:'([^']+)'", arr('DISTRICTS')))
G = set(re.findall(r"\{id:'([^']+)'", arr('GANGS')))
Q = set(re.findall(r"\{id:'([^']+)'", arr('POIS')))
C = set(re.findall(r"\{id:'([^']+)'", arr('CORPS'))) | set(re.findall(r"\{id:'([^']+)'", arr('POLICE')))
for m in re.finditer(r"terr:\[([^\]]*)\]", src):
    for t in re.findall(r"'([^']+)'", m.group(1)):
        if t not in D: bad.append('банда держит несуществующий район ' + t)
for m in re.finditer(r"spots:\[([^\]]*)\]", src):
    for t in re.findall(r"'([^']+)'", m.group(1)):
        if t not in Q: bad.append('банда владеет несуществующим местом ' + t)
for m in re.finditer(r"dist:'([^']+)'", src):
    if m.group(1) not in D: bad.append('объект приписан к несуществующему району ' + m.group(1))

# ── 9. дубли id внутри одного списка ────────────────────────────
for nm, s in (('районов', D), ('банд', G), ('мест', Q), ('корпораций', C)):
    pass
for nm in ('DISTRICTS', 'GANGS', 'POIS', 'CORPS'):
    got = re.findall(r"\{id:'([^']+)'", arr(nm))
    if len(got) != len(set(got)):
        seen, d = set(), set()
        for g in got:
            (d if g in seen else seen).add(g)
        bad.append('повторяющиеся id в %s: %s' % (nm, ', '.join(sorted(d))))

# ── 10. каждый район должен быть нарисован ──────────────────────
shapes = set(re.findall(r'"([a-z]+)":\[', src[src.index('const SHAPES={'):src.index('const ANCHOR')]))
anchors = set(re.findall(r'"([a-z]+)":\[', src[src.index('const ANCHOR'):src.index('const DAREA')]))
for d in sorted(D):
    if d not in anchors: warn.append('у района %s нет якоря подписи' % d)
for d in sorted(D):
    if d not in shapes: warn.append('у района %s нет контура на карте' % d)

print('── проверка страницы ──')
print('  размер          : %.2f МБ' % (len(src.encode('utf-8')) / 1048576))
print('  id в разметке   :', len(ids))
print('  районов/банд    : %d / %d' % (len(D), len(G)))
print('  мест/корпораций : %d / %d' % (len(Q), len(C)))
print()
if bad:
    print('ОШИБКИ:')
    for b in dict.fromkeys(bad): print('  ✗', b)
else:
    print('  ошибок не найдено')
if warn:
    print('замечания:')
    for w in dict.fromkeys(warn): print('  ·', w)
