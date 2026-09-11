# -*- coding: utf-8 -*-
"""Файл должен объясняться сам, если его открыли не в браузере.

Предпросмотр iOS (Файлы, почта, мессенджеры) показывает HTML без скриптов:
разметка есть, карты нет, и человек видит вечное «Загрузка карты…».
Добавляем видимое объяснение для случая «скрипты выключены» и громкое
сообщение об ошибке вместо молчаливого зависания."""
import io

# ── 1. разметка и стили ─────────────────────────────────────────
h1 = io.open('h1.txt', encoding='utf-8').read()

CSS = """.nojs{position:absolute;inset:0;z-index:70;display:grid;place-items:center;
  background:var(--void);padding:24px;text-align:center}
.nojs div{max-width:30em;display:grid;gap:10px}
.nojs b{font-family:var(--f-label);font-size:14px;letter-spacing:.12em;
  text-transform:uppercase;color:var(--neon)}
.nojs p{margin:0;font-size:13.5px;line-height:1.6;color:var(--ink-dim)}
.nojs code{font-family:var(--f-mono);color:var(--cyan)}
.boot-err{display:grid;gap:8px;max-width:30em;text-align:center;padding:0 20px}
.boot-err b{font-family:var(--f-label);letter-spacing:.12em;text-transform:uppercase;
  color:var(--alarm)}
.boot-err span{font-size:12.5px;line-height:1.5;color:var(--ink-dim);word-break:break-word}
"""
assert '.lm{fill:#0000;' in h1
h1 = h1.replace('.lm{fill:#0000;', CSS + '.lm{fill:#0000;', 1)

OLD = """      <div class="boot" id="boot">Загрузка карты…</div>"""
NEW = """      <div class="boot" id="boot">Загрузка карты…</div>
      <noscript><div class="nojs"><div>
        <b>Карта не запустилась</b>
        <p>В этом просмотрщике отключены скрипты — так открывает файлы
        предпросмотр iOS: «Файлы», почта, мессенджер. Разметку он показывает,
        а саму карту рисует скрипт.</p>
        <p>Нажми <code>Поделиться → Открыть в Safari</code> (или в Chrome) —
        и карта соберётся. На компьютере достаточно открыть файл двойным
        щелчком в любом браузере.</p>
      </div></div></noscript>"""
assert OLD in h1
h1 = h1.replace(OLD, NEW, 1)

# перехват ошибок ставим в отдельный скрипт: он переживёт даже поломку основного
OLD2 = """try{if(!localStorage.getItem('hbm.seen'))document.getElementById('intro').hidden=false;}"""
NEW2 = """window.addEventListener('error',function(e){
  var b=document.getElementById('boot');
  if(!b||b.classList.contains('gone'))return;
  b.innerHTML='<div class="boot-err"><b>Карта не собралась</b>'+
    '<span>'+String((e&&e.message)||e).replace(/[<>&]/g,' ')+'</span>'+
    '<span>Покажи эту строку автору карты — по ней видно, что сломалось.</span></div>';
});
try{if(!localStorage.getItem('hbm.seen'))document.getElementById('intro').hidden=false;}"""
assert OLD2 in h1
h1 = h1.replace(OLD2, NEW2, 1)
io.open('h1.txt', 'w', encoding='utf-8', newline='').write(h1)
print('h1: объяснение без скриптов, перехват ошибок')

# ── 2. запуск не должен молча зависать ──────────────────────────
h2 = io.open('h2.txt', encoding='utf-8').read()
OLD3 = """buildSVG(); buildLabels(); renderList(); rulerPanel();
new ResizeObserver(resize).observe(stage);
resize(); paint();
document.getElementById('boot').classList.add('gone');"""
NEW3 = """buildSVG(); buildLabels(); renderList(); rulerPanel();
if(window.ResizeObserver)new ResizeObserver(resize).observe(stage);
else window.addEventListener('resize',resize);   // Safari до 13.4
resize(); paint();
document.getElementById('boot').classList.add('gone');"""
assert OLD3 in h2
h2 = h2.replace(OLD3, NEW3, 1)
io.open('h2.txt', 'w', encoding='utf-8', newline='').write(h2)
print('h2: запуск без ResizeObserver тоже работает')
