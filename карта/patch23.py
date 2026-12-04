# -*- coding: utf-8 -*-
"""v21: застройка по лору и по законам города.

Что меняется (подробно — README, раздел «Застройка»):
- Сетка улиц повёрнута по настоящим дорогам: frames.py делит районы на
  кадры с единым направлением проспектов OSM. Доля проспектов, идущих
  вдоль процедурной сетки (±6°), — с 22 % до 53 %.
- Тип застройки решает программа района из лора (PROG в city_gen.js),
  а не случайная доля на квадрат 1,3 км под углом к улицам: земля
  нарезана участками 2×4 квартала по самим улицам, соседние участки
  собираются в массивы. Подрайоны — по координатам из лора и реального ЛА.
- Тридцать четыре типа ткани со своими размерами: башни на подиумах, особняки
  на извилистых проездах, малоэтажка на узких участках с переулками,
  фавелы, таунхаусы, жилые комплексы, мегаблоки, аркологии, кампусы,
  заводы, распределительные центры, мегафабрики, аэродромы, нефтебазы,
  контейнерные терминалы, теплицы, фермы, свалки, лагеря, базы, понтоны.
- Улицы не идут через парки, заводы и комплексы; по морю — только
  проспекты-дамбы; процедурная улица не дублирует настоящий проспект
  рядом. Дом не стоит на трассе: проверяется весь контур, а не центр.
- У настоящих проспектов в жилых кварталах — торговые полосы (стрип-моллы).
- Перерисовка застройки: было 0,4–4,4 с на кадр (closePath в Chrome
  делает сборку контура квадратичной), стало около 0,1 с.

Кусков сборки в репозитории нет, поэтому патч правит страницу v20.
"""
import io, os, re, sys
import frames

sys.stdout.reconfigure(encoding='utf-8')
SRC = 'la-2121-v20-udobstvo.html'
OUT = 'la-2121-v21-zastroyka-po-loru.html'
s = io.open(SRC, encoding='utf-8-sig').read()


def rep(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, 'якорь найден %d раз, ждали %d: %r' % (c, n, old[:80])
    s = s.replace(old, new)


def rep_between(a, b, new):
    """Заменить кусок от начала a до конца b (оба якоря уникальны)."""
    global s
    assert s.count(a) == 1 and s.count(b) >= 1, (a[:60], b[:60])
    i = s.index(a)
    j = s.index(b, i) + len(b)
    s = s[:i] + new + s[j:]


# ── 1. кадры сетки: растр и таблица — сразу после порядка районов ─────
js, st = frames.compute(s)
assert st['_frames'] < 128, 'кадров больше 127 — не влезут в 7 бит растра'
m = re.search(r'const DORDER=\[.*?\];\n', s, re.S)
s = s[:m.end()] + js + s[m.end():]
print('кадров %d, дорог вдоль сетки: было %.0f %%, стало %.0f %%'
      % (st['_frames'], 100 * st['_old'], 100 * st['_new']))

# ── 2. старые доли типов ткани — их заменили программы районов ─────────
rep_between('/* Из чего состоит городская ткань района: доли типов кварталов.',
            "const RECDEF=[['dense',.40],['open',.30],['ind',.18],['mid',.12]];\n", '')

# ── 3. генератор застройки ────────────────────────────────────────────
gen = io.open('city_gen.js', encoding='utf-8').read()
a = s.index('/* Кварталы и здания. Решётка повёрнута на 29°')
b = s.index('/* ═══ здания из лора')
s = s[:a] + gen.rstrip('\n') + '\n\n' + s[b:]

# ── 4. здания из лора разворачиваются по кадру, а не по району ────────
rep("""    const v=cellAt(w[0],w[1]);
    const fr=v?FRM[DORDER[v-1]]:null;""", """    const fr=frameOf(w[0],w[1]);""")

# ── 5. граф маршрутов: узлы и рёбра по кадрам ─────────────────────────
rep("""  return bb;
}
function buildRouteGraph(){""", """  return bb;
}
/* То же по кадрам сетки: у кадра свой угол, узлы ставятся в его осях. */
function frameBoxes(){
  const bb={};
  for(let cy=0;cy<GNY;cy++)for(let cx=0;cx<GNX;cx++){
    const v=FGRID[cy*GNX+cx]&127; if(!v)continue;
    const id='f'+v, x=cx*GC, y=cy*GC, b=bb[id];
    if(!b)bb[id]=[x,y,x+GC,y+GC];
    else{ if(x<b[0])b[0]=x; if(y<b[1])b[1]=y;
          if(x+GC>b[2])b[2]=x+GC; if(y+GC>b[3])b[3]=y+GC; }
  }
  return bb;
}
function buildRouteGraph(){""")
rep("""  const bb=districtBoxes();""", """  const bb=frameBoxes();""")
rep("""        const v=cellAt(wx,wy);
        if(!v||DORDER[v-1]!==id)continue;
        key.set(id+'|'+i+'|'+j, X.length);""", """        if(FR[frameAt(wx,wy)]!==F)continue;
        key.set(id+'|'+i+'|'+j, X.length);""")
rep("""      fw(F,(gcx(i)+gcx(i2))/2,(gcy(j)+gcy(j2))/2);
      const v=cellAt(FP[0],FP[1]);
      if(!v||DORDER[v-1]!==id)continue;""", """      fw(F,(gcx(i)+gcx(i2))/2,(gcy(j)+gcy(j2))/2);
      if(FR[frameAt(FP[0],FP[1])]!==F)continue;""")
rep("""  /* стыки районов: сетки под разными углами, сшиваем по близости */""",
    """  /* стыки кадров: сетки под разными углами, сшиваем по близости */""")

# ── 6. настоящие дороги вблизи — своей ширины, а не в пару пикселей ───
rep("""    strokeLayer(LAY.secondary,'#4b3272',Math.min(2.2,k*0.60-0.25));
    strokeLayer(LAY.primary,'#9243c9',Math.min(3.2,k*0.95-0.10));""",
    """    strokeLayer(LAY.secondary,'#4b3272',Math.max(Math.min(2.2,k*0.60-0.25),k*0.13));
    strokeLayer(LAY.primary,'#9243c9',Math.max(Math.min(3.2,k*0.95-0.10),k*0.19));""")
rep("""  const mw=Math.min(6.5,Math.max(1.1,k*1.7));
  strokeLayer(LAY.motorway,'rgba(255,47,160,.15)',mw*3.4);""",
    """  const mw=Math.max(Math.min(6.5,Math.max(1.1,k*1.7)),k*0.3);
  strokeLayer(LAY.motorway,'rgba(255,47,160,.15)',Math.min(mw*3.4,mw+16));""")

# ── 7. легенда: как читать застройку вблизи ────────────────────────────
rep("""            <li><b class="sym hollow"></b>Указатель за край карты</li>
          </ul>
        </div>""", """            <li><b class="sym hollow"></b>Указатель за край карты</li>
          </ul>
          <h4>Застройка вблизи</h4>
          <ul>
            <li><b class="sym sq" style="--c:#8a76e0"></b>Башни, жильё, офисы — в цвете района</li>
            <li><b class="sym sq" style="--c:#77737f"></b>Заводы, склады, порт, нефтебазы</li>
            <li><b class="sym sq" style="--c:#7a6050"></b>Фавелы, трущобы, свалки</li>
            <li><b class="sym sq" style="--c:#2a6a42"></b>Парки, сады, кампусы</li>
            <li><b class="sym sq" style="--c:#4f8c9a"></b>Понтоны, причалы, теплицы</li>
          </ul>
        </div>""")

# ── проверки: старого генератора в странице не осталось ────────────────
for gone in ('const REC={', 'const CH={', 'function latticeBox', 'p.closePath();}',
             'FRM[DORDER[v-1]]', 'DORDER[v-1]!==id'):
    assert gone not in s, 'осталось: ' + gone
for need in ('const FRAMEGRID={', 'const FRAMES=[', 'function zoneUse(', 'function frameBoxes(',
             'const PROG={'):
    assert s.count(need) == 1, 'нет или дважды: ' + need

for fn in (OUT, 'index.html', 'Hour before Midnight.html'):
    io.open(fn, 'w', encoding='utf-8-sig', newline='').write(s)
print('готово:', OUT, os.path.getsize(OUT) // 1024, 'КБ')
