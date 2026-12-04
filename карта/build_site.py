# -*- coding: utf-8 -*-
"""Сборка файла, который отправляют людям.

Артефакт на claude.ai заворачивают в готовую страницу, поэтому la2121.html
идёт без doctype и head. Отдельный файл так собирать нельзя: без объявления
кодировки iOS читает UTF-8 как латиницу и показывает кракозябры, а без
doctype браузер уходит в режим совместимости и ломает вёрстку.

Здесь голова прикручивается по-настоящему: doctype, charset, закрытый head,
открытый body. Плюс BOM — он старше и HTTP-заголовка, и meta, так что файл
прочитается верно, даже если мессенджер отдаст его с чужой кодировкой."""
import io, os

PARTS = ['site_head.txt', 'h1.txt', 'h0.txt', 'base_data.js', 'city_data.js',
         'd2.txt', 'd3.txt', 'd4.txt', 'd5.txt', 'h2.txt', 'site_tail.txt']

s = ''.join(io.open(p, encoding='utf-8').read() for p in PARTS)

# голова кончается там, где кончаются стили
A = s.index('</style>') + len('</style>')
s = s[:A] + '\n</head>\n<body>' + s[A:]

assert s.count('<!doctype html>') == 1
assert s.count('<meta charset="utf-8">') == 1
assert s.count('</head>') == 1 and s.count('<body>') == 1
assert s.index('<meta charset="utf-8">') < 1024      # кодировка должна быть в начале
assert s.count('</body>') == 1 and s.count('</html>') == 1

io.open('site_index.html', 'w', encoding='utf-8-sig', newline='').write(s)
print('site_index.html', os.path.getsize('site_index.html') // 1024, 'КБ, BOM + doctype + charset')
