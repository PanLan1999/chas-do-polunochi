/* ═══ Городская ткань 2121 ═════════════════════════════════════════
   Улицы идут по кадрам (FRAMES, считает frames.py): угол каждого кадра
   снят с настоящих проспектов OSM, поэтому процедурная сетка ложится
   вдоль них, а не поперёк. Земля нарезана участками 2×4 квартала
   (≈520×500 м). Что стоит на участке, решает программа района (PROG):
   её пишет лор. Деловой центр — башни на подиумах и площади, богатые
   холмы — особняки на извилистых проездах, промзона — цеха, склады,
   нефтебаза и порт, бедные кварталы — малоэтажка на узких участках
   и фавелы, спальные — жилые комплексы и мегаблоки. Размеры домов,
   складов, резервуаров и штабелей контейнеров — с настоящих городов
   (README карты, раздел «Застройка»). */
const ANG=0.505, CA=Math.cos(ANG), SA=Math.sin(ANG);   // запасной угол вне кадров
const ART=12;                 // корзины индекса зданий из лора, ед.
const BLX=2.35, BLY=1.12;     // шаг улиц вдоль и поперёк: 260 м и 125 м
const SWL=0.09, SWA=0.20;     // ширина улицы и проспекта (1 ед ≈ 111 м)
const AVX=4, AVY=8;           // каждая четвёртая и каждая восьмая — проспект
const ZW=2, ZH=4;             // участок: 2×4 квартала ≈ 520×500 м

/* Детерминированный шум: одна и та же клетка всегда даёт одно и то же,
   поэтому карта не «дышит» при панораме. */
function mk(bx,by){
  const s=(Math.imul(bx,73856093)^Math.imul(by,19349663))>>>0;
  return i=>{
    let h=(s^Math.imul(i|0,83492791))>>>0;
    h=Math.imul(h^(h>>>15),2246822507);
    h=Math.imul(h^(h>>>13),3266489909);
    return ((h^(h>>>16))>>>0)/4294967296;
  };
}
function h1(i){
  let h=Math.imul((i|0)^0x9e3779b9,2246822507)>>>0;
  h=Math.imul(h^(h>>>13),3266489909);
  return ((h^(h>>>16))>>>0)/4294967296;
}
const shade=(c,f)=>'#'+[1,3,5].map(i=>
  Math.round(Math.min(255,parseInt(c.slice(i,i+2),16)*f)).toString(16).padStart(2,'0')).join('');
const mix=(a,b,t)=>'#'+[1,3,5].map(i=>{const p=parseInt(a.slice(i,i+2),16), q=parseInt(b.slice(i,i+2),16);
  return Math.round(p+(q-p)*t).toString(16).padStart(2,'0');}).join('');
function pick(rec,h){let a=0;for(let i=0;i<rec.length;i++){a+=rec[i][1];if(h<a)return rec[i][0];}return rec[0][0];}

/* Улица номер i лежит в одном и том же месте для всего кадра — кто бы её
   ни рисовал. Поэтому сетка не рвётся на границах участков. */
function gcx(i){ return i*BLX+(h1(i)-0.5)*BLX*0.30; }
function gcy(j){ return j*BLY+(h1(j+9871)-0.5)*BLY*0.30; }

/* ── кадры ────────────────────────────────────────────────────────
   Растр: номер кадра (1–127) + 128, если клетка в море, + 256 — в зелени OSM. */
const FGRID=new Uint16Array(GNX*GNY);
(function(){
  const t=FRAMEGRID.rle; let i=0,p=0;
  const rd=()=>{let sh=0,r=0,b;do{b=t.charCodeAt(i++)-63;r|=(b&0x1f)<<sh;sh+=5;}while(b>=0x20);return r;};
  while(i<t.length){const v=rd(), L=rd(); if(v)FGRID.fill(v,p,p+L); p+=L;}
})();
const FR=[null], FRM={};
FRAMES.forEach((r,n)=>{
  const f={key:'f'+(n+1),n:n+1,did:r[0],ang:r[1],ca:Math.cos(r[1]),sa:Math.sin(r[1]),
           ax:r[2],wx:r[3],px:r[4],ay:r[5],wy:r[6],py:r[7]};
  FR.push(f); FRM[f.key]=f;
});
const FRMDEF={ang:ANG,ca:CA,sa:SA,ax:0,wx:1,px:0,ay:0,wy:1,py:0};
const fcell=(wx,wy)=>{
  const cx=Math.floor(wx/GC), cy=Math.floor(wy/GC);
  return (cx<0||cy<0||cx>=GNX||cy>=GNY)?0:FGRID[cy*GNX+cx];
};
const frameAt=(wx,wy)=>fcell(wx,wy)&127;
const frameOf=(wx,wy)=>FR[frameAt(wx,wy)]||null;

/* Кривизна: улица уходит вбок тем сильнее, чем дальше по ней идёшь. */
const FP=[0,0];
function fw(F,x,y){
  const px=F.ax?x+F.ax*Math.sin(y*F.wx+F.px):x;
  const py=F.ay?y+F.ay*Math.sin(x*F.wy+F.py):y;
  FP[0]=px*F.ca-py*F.sa; FP[1]=px*F.sa+py*F.ca;
}
/* closePath не зовём нигде: в Chrome он делает сборку контура квадратичной —
   58 тысяч домиков собирались 4,4 секунды. Заливка замыкает контур сама. */
function quad(p,cx,cy,w,h,a){
  const c=Math.cos(a),s=Math.sin(a),hw=w/2,hh=h/2;
  const ax=c*hw,ay=s*hw,bx=-s*hh,by=c*hh;
  p.moveTo(cx-ax-bx,cy-ay-by); p.lineTo(cx+ax-bx,cy+ay-by);
  p.lineTo(cx+ax+bx,cy+ay+by); p.lineTo(cx-ax+bx,cy-ay+by); p.lineTo(cx-ax-bx,cy-ay-by);
}
function blockPath(p,F,x0,y0,x1,y1){
  fw(F,x0,y0); p.moveTo(FP[0],FP[1]);
  fw(F,x1,y0); p.lineTo(FP[0],FP[1]);
  fw(F,x1,y1); p.lineTo(FP[0],FP[1]);
  fw(F,x0,y1); p.lineTo(FP[0],FP[1]);
}

/* ── программы районов ─────────────────────────────────────────────
   land — суша, sea — над водой, sub — подрайоны из лора: [широта, долгота,
   радиус в км, состав]. Срабатывает первый подрайон, в который попал
   центр участка. Соседние типы в строке состава соседствуют и на карте:
   шум, по которому выбирается тип, плавный, и кварталы собираются
   в массивы, а не в шахматку. Числа — доли участков. */
const PROG={
 downtown:{land:'cbd:32 tower:46 mid:17 park:5',
  sub:[[34.0505,-118.2545,1.4,'arco:12 cbd:60 tower:28'],          // Банкер-Хилл, деловой центр
       [34.0425,-118.2640,0.9,'cbd:40 tower:46 park:14'],          // Саут-Парк
       [34.0410,-118.2325,1.0,'mid:50 tower:20 ind:30'],           // Арт-дистрикт: лофты и цеха
       [34.0640,-118.2380,0.8,'mid:30 dense:50 park:20']]},        // Чайна-таун и Маленькая Италия
 century:{land:'complex:38 tower:24 mega:12 dense:14 mid:12',
  sub:[[34.0585,-118.4165,0.8,'cbd:55 tower:45']]},                // Сенчури-Тауэр, ENNCOM
 wilshire:{land:'mid:30 tower:16 complex:16 dense:24 burb:10 park:4',
  sub:[[34.0625,-118.3500,0.9,'mid:55 tower:37 park:8'],           // Миля Чудес, музеи
       [34.0640,-118.3720,1.6,'villa:36 complex:22 mid:26 tower:12 park:4'],  // запад: кондо и особняки
       [34.0590,-118.2950,1.8,'tower:14 mid:16 dense:40 burb:20 shanty:10']]},// восток: переулки
 hollywood:{land:'mid:10 dense:28 burb:30 shanty:32',
  sub:[[34.1017,-118.3350,0.9,'tower:15 mid:50 dense:35'],         // бульвар и Аллея славы
       [34.1250,-118.3300,1.6,'burb:30 shanty:70'],                // фавелы на холмах
       [34.0900,-118.3700,1.2,'villa:20 mid:40 dense:40']]},       // Вест-Голливуд
 griffith:{land:'dense:8 mega:34 complex:22 burb:6 shanty:30',green:'mega',
  sub:[[34.1184,-118.3004,0.9,'park:100'],                         // холм обсерватории
       [34.1480,-118.2830,0.6,'park:100'],                         // зоопарк
       [34.1750,-118.3000,1.5,'complex:25 mega:75']]},             // Мега-Блоки ENNCOM
 beverly:{land:'tower:4 mid:14 villa:60 estate:16 park:6',
  sub:[[34.0680,-118.4000,0.8,'tower:20 mid:80'],                  // Родео-драйв и деловой треугольник
       [34.0950,-118.4050,1.4,'estate:85 park:15']]},              // холмы
 belair:{land:'estate:88 park:12',green:'estate'},
 westwood:{land:'tower:20 complex:14 mid:28 dense:10 villa:20 park:8',
  sub:[[34.0705,-118.4440,0.9,'campus:100'],                       // UCLA
       [34.0600,-118.4450,0.6,'tower:30 mid:70'],                  // Вествуд-Виллидж
       [34.0560,-118.4350,0.8,'tower:60 complex:40']]},            // коридор Уилшира
 brentwood:{land:'mid:10 villa:46 estate:34 park:10',sea:'pontoon:100',pv:'built',
  sub:[[34.0800,-118.4950,1.5,'estate:85 park:15'],                // холмы и Гетти
       [34.0500,-118.4800,0.8,'mid:55 villa:45']]},                // Сан-Висенте
 westla:{land:'mid:10 dense:18 town:42 burb:16 ind:8 logi:6',
  sub:[[33.9425,-118.4080,1.9,'hangar:100']]},                     // аэропорт на месте LAX — в лоре его нет
 santamonica:{land:'tower:18 mid:36 dense:22 villa:14 park:10',sea:'pontoon:70 port:30',pv:'built'},
 venice:{land:'pontoon:85 port:15',sea:'pontoon:80 port:20',pv:'slum',flood:1},
 marina:{land:'port:10 logi:20 dense:40 shanty:30',sea:'pontoon:55 port:45',pv:'slum'},
 malibu:{land:'mid:10 dense:24 villa:20 estate:36 park:10',sea:'pontoon:85 port:15',pv:'built',
  sub:[[34.0360,-118.7000,2.5,'tower:20 mid:30 dense:50']]},       // Нью Пацифик на берегу
 wilmington:{land:'refinery:46 ind:30 logi:12 trailer:6 waste:6',sea:'port:75 oilrig:25',pv:'oil',
  sub:[[33.7540,-118.2430,1.6,'tower:25 fab:45 logi:30'],          // Остров TESCLER: заводы-автоматы
       [33.7360,-118.2800,2.0,'port:80 logi:20'],                  // Сан-Педро-Мегапорт
       [33.7580,-118.2150,1.6,'port:85 logi:15']]},                // гавань Лонг-Бич
 sfv:{land:'fab:6 logi:28 ind:22 complex:12 town:10 burb:18 park:4',
  sub:[[34.1550,-118.6550,3.2,'villa:20 estate:72 park:8'],        // Калабасас и Хидден-Хиллз
       [34.2700,-118.4250,3.5,'logi:18 ind:26 burb:34 ruin:22'],   // Пакойма и Сан-Фернандо
       [34.2250,-118.4480,1.8,'dense:20 burb:40 ruin:40'],         // Панорама-Сити, мёртвые кварталы
       [34.2000,-118.3600,2.6,'hangar:40 fab:30 ind:30'],          // Бербанк: авиазаводы
       [34.2450,-118.5600,2.8,'fab:40 ind:30 logi:30'],            // Канога-Парк: бывший Rocketdyne
       [34.2150,-118.4700,2.2,'hangar:20 fab:45 logi:35'],         // Ван-Найс: Мега-Завод Sypher
       [34.1850,-118.3000,1.6,'fab:50 ind:50']]},                  // XIMEI
 nwla:{land:'estate:12 loop:40 complex:14 campus:4 farm:14 park:16',sea:'pontoon:100',pv:'built',
  sub:[[34.1400,-118.6200,1.5,'campus:70 park:30']]},              // лаборатории Sypher в холмах
 simi:{land:'complex:32 loop:30 villa:10 campus:8 ind:12 park:8',
  sub:[[34.2780,-118.7400,1.0,'campus:100'],                       // учебный центр Маккейна
       [34.2600,-118.8200,1.0,'campus:40 park:60']]},              // библиотека Рейгана
 pasadena:{land:'tower:6 mid:14 villa:36 estate:20 campus:12 park:12',
  sub:[[34.1375,-118.1250,0.7,'campus:100'],                       // Калтех
       [34.2010,-118.1710,1.3,'campus:65 fab:35'],                 // JPL
       [34.1470,-118.1430,1.4,'tower:38 mid:42 campus:20'],        // центр: офисы исследовательских корпораций
       [34.1900,-118.1200,2.0,'villa:20 estate:70 park:10']]},     // предгорья
 eastla:{land:'mid:6 dense:18 burb:56 shanty:10 ind:10'},
 nela:{land:'burb:30 ruin:6 agro:24 farm:20 ind:16 park:4'},
 inland:{land:'complex:14 mega:8 burb:12 trailer:6 logi:38 ind:22',
  sub:[[34.0560,-117.6010,3.6,'complex:10 mega:15 logi:35 hangar:40'],   // Онтэрио: авиахаб ARMACHAM
       [34.0580,-117.7520,2.8,'mid:22 complex:34 burb:30 park:14'],      // Помона, город-арена
       [33.8750,-117.5650,3.6,'burb:12 logi:16 agro:72'],                // Корона: теплицы MERCEL
       [34.0920,-117.4350,3.5,'burb:38 ruin:34 site:28'],                // Фонтана: умирающий пригород и стройка
       [33.9000,-117.2600,1.5,'base:100']]},                             // CalGuard
 sela:{land:'burb:14 complex:12 mega:24 ind:26 fab:14 logi:10',sea:'port:60 pontoon:40',pv:'slum',
  sub:[[33.8960,-118.2200,3.0,'shanty:10 burb:60 dense:14 ind:16'],      // Комптон
       [33.9500,-118.2700,3.4,'shanty:12 burb:58 dense:22 ind:8'],       // Уоттс и Южный Централ
       [33.7700,-118.1950,2.2,'port:40 logi:30 ind:30'],                 // Лонг-Бич у воды
       [33.8000,-118.0200,2.5,'mega:60 fab:40']]},                       // эпицентр: замурованная земля
 orange:{land:'mega:12 dense:28 shanty:20 burb:14 ind:26',sea:'pontoon:60 port:40',pv:'slum',
  sub:[[33.7450,-118.0850,2.0,'base:80 port:20'],                         // Сил-Бич: главная база ACADEMI
       [33.6100,-117.9000,2.2,'base:50 port:20 villa:30'],               // Ньюпорт: военно-морская база
       [33.6600,-118.0000,3.2,'tower:24 mid:34 dense:24 shanty:10 park:8'],   // Хантингтон-Бич: казино
       [33.5420,-117.7850,2.6,'villa:24 burb:40 camp:26 park:10']]},     // Лагуна-Бич
 swla:{land:'town:44 burb:20 ruin:10 camp:10 logi:6 ind:4 park:6',sea:'pontoon:60 port:40',pv:'slum',
  sub:[[33.4700,-117.6800,2.6,'port:60 logi:40'],                        // Портовый Хаб
       [33.6800,-117.8000,4.0,'campus:40 complex:24 town:26 park:10']]}, // Ирвайн: корпоративные заповедники
 riverside:{land:'mid:10 complex:12 loop:36 villa:14 campus:14 park:14',
  sub:[[33.9730,-117.3280,1.2,'campus:100'],                             // университет
       [33.9810,-117.3750,1.2,'tower:20 mid:60 park:20']]},              // старый центр
 dump:{land:'garbage:62 shanty:14 ruin:14 camp:5 waste:5',green:'waste',
  sub:[[33.9000,-117.1500,1.2,'base:100']]},                             // MAXXWELL
 sanbern:{land:'fab:14 ind:16 hangar:8 burb:28 trailer:12 shanty:12 ruin:10',
  sub:[[34.1600,-117.3100,2.4,'hangar:45 fab:55'],                       // аэрокосмическое ARMACHAM
       [34.0750,-117.2900,2.4,'fab:70 logi:30'],                         // автомегазавод TECSLER
       [34.0400,-117.2000,1.2,'base:100']]},                             // TST
 oceanside:{land:'tower:10 complex:28 mega:14 dense:12 shanty:30 park:6',sea:'pontoon:65 port:20 aqua:15',pv:'slum',
  sub:[[33.1900,-117.3350,2.2,'arco:10 tower:42 complex:48'],            // Мега Тауэр Восемь
       [33.0800,-117.2900,3.0,'tower:40 complex:40 dense:20']]},         // башни с видом на Оушен-Стейшен
 vista:{land:'fab:10 ind:38 logi:20 ruin:16 burb:10 trailer:6',green:'waste'},
 sandiego:{land:'fab:18 ind:12 base:6 burb:14 ruin:14 shanty:36',sea:'pontoon:70 port:30',pv:'slum',green:'waste',
  sub:[[32.8200,-117.0200,3.0,'fab:70 ind:30'],                          // заводы полупроводников
       [32.7000,-116.9800,1.2,'base:100'],                               // ESCADRON
       [32.7100,-117.1700,2.0,'port:60 shanty:40']]},                    // гавань
 chula:{land:'ruin:58 shanty:16 camp:12 waste:14',sea:'pontoon:100',pv:'slum',green:'waste'},
 oxnard:{land:'mid:10 mega:12 dense:12 villa:10 burb:8 logi:38 ind:10',sea:'pontoon:40 aqua:36 port:24',pv:'mega',
  sub:[[34.1550,-119.2050,2.2,'port:80 logi:20']]},                      // Порт-Уэнеми: XIMEI и ANG-KAN
 ventura:{land:'mid:10 campus:18 agro:40 ind:10 burb:10 shanty:6 park:6',sea:'aqua:70 pontoon:30',pv:'built',
  sub:[[34.3000,-119.2900,1.6,'campus:60 agro:40'],                      // MERCEL Polypharm
       [34.2680,-119.2000,1.4,'mid:30 campus:20 ind:50'],                // база Allmarket
       [34.3200,-119.1800,2.4,'dense:15 burb:45 shanty:40']]},           // северо-восток: рабочие и мигранты
 santabarbara:{land:'mid:12 campus:8 villa:26 estate:44 park:10',sea:'pontoon:100',pv:'yacht',
  sub:[[34.4200,-119.6980,1.4,'mid:70 villa:20 park:10'],                // центр: бутики и клиники
       [34.4450,-119.7600,1.2,'campus:60 estate:40'],                    // закрытые резиденции
       [34.4400,-119.6300,3.0,'estate:90 park:10']]},                    // Монтесито
 santaynez:{land:'complex:10 town:20 burb:16 logi:14 hangar:28 agro:6 park:6',
  sub:[[34.6400,-120.1300,2.4,'hangar:80 logi:20'],                      // авиакластер BAEC
       [34.5850,-120.0100,1.5,'fab:60 ind:40'],                          // реактор EINZIGER
       [34.6600,-119.9850,1.6,'agro:100'],                               // купола CERCORE
       [34.5750,-120.1000,1.5,'logi:30 hangar:30 park:40']]}             // трасса EXXFORMULA
};
/* Варианты внутри типа: какие жилые комплексы, какой кампус, какие купола. */
const PVAR={
 complex:{griffith:'slabs',inland:'slabs',sela:'slabs',sfv:'slabs',swla:'slabs',santaynez:'slabs',
          century:'mega',oceanside:'mega',downtown:'towers'},
 campus:{westwood:'uni',pasadena:'uni',riverside:'uni',simi:'uni',swla:'corp'},
 agro:{ventura:'mix',santaynez:'dome'}
};

/* ── типы ткани ───────────────────────────────────────────────────
   g:1 — участок застраивается целиком, внутренних улиц нет (завод,
   комплекс, порт); g:0 — по кварталам. m:1 — соседние участки того же
   типа сливаются в одно хозяйство, улица между ними не нужна.
   sea:1 — стоит на воде. gr — земля. */
const FAB={
 cbd:{g:0,gr:'plaza'}, tower:{g:0,gr:'res2'}, mid:{g:0,gr:'res'}, dense:{g:0,gr:'res'},
 town:{g:0,gr:'res'}, villa:{g:0,gr:'rich'}, burb:{g:0,gr:'poor'}, shanty:{g:0,gr:'poor'},
 ruin:{g:0,gr:'waste'},
 estate:{g:1,gr:'rich'}, loop:{g:1,gr:'res'}, complex:{g:1,gr:'res2'}, mega:{g:1,gr:'pave'},
 arco:{g:1,gr:'plaza'}, campus:{g:1,gr:'rich'}, park:{g:1,gr:'park'},
 ind:{g:1,gr:'pave',m:1}, logi:{g:1,gr:'pave',m:1}, fab:{g:1,gr:'pave',m:1},
 hangar:{g:1,gr:'pave',m:1}, refinery:{g:1,gr:'oil',m:1}, port:{g:1,gr:'pave',m:1},
 agro:{g:1,gr:'field',m:1}, farm:{g:1,gr:'field',m:1}, garbage:{g:1,gr:'dump',m:1},
 waste:{g:1,gr:'waste',m:1}, camp:{g:1,gr:'waste'}, trailer:{g:1,gr:'poor'},
 base:{g:1,gr:'pave',m:1}, site:{g:1,gr:'waste'},
 pontoon:{g:1,gr:'deck',sea:1,own:1}, aqua:{g:1,gr:'aquag',sea:1,m:1,own:1}, oilrig:{g:1,gr:'aquag',sea:1,own:1},
 pier:{g:1,gr:'deck',sea:1,m:1}
};
const FABS=Object.keys(FAB), FI={};
FABS.forEach((n,i)=>FI[n]=i);
const FINE=FABS.map(n=>!FAB[n].g), MERGE=FABS.map(n=>!!FAB[n].m), FSEA=FABS.map(n=>!!FAB[n].sea),
  FOWN=FABS.map(n=>!!FAB[n].own);           // сам рисует платформы на воде — общей палубы не нужно

/* ── стили: слой, цвет от палитры района ───────────────────────────
   Слои: 0 земля, 1 детали земли, 2 проезды, 3 деревья и бассейны,
   4 низкие здания, 5 тени, 6 высотные, 7 крыши, 8 краны и трубы. */
const SL=[], STY={};
function sty(name,layer,col,o){
  o=o||{};
  const s={id:SL.length,name,layer,col,a:o.a||1,line:o.line||0,px:o.px||0,dash:o.dash||null};
  SL.push(s); STY[name]=s.id; return s.id;
}
const G_RES=sty('res',0,u=>shade(u[0],0.40)), G_RES2=sty('res2',0,u=>shade(u[0],0.47)),
  G_RICH=sty('rich',0,u=>mix(shade(u[0],0.34),'#14402a',0.58)),
  G_POOR=sty('poor',0,u=>mix(shade(u[0],0.32),'#33271c',0.45)),
  G_PAVE=sty('pave',0,u=>mix(shade(u[0],0.40),'#383741',0.66)),
  G_PLAZA=sty('plaza',0,u=>shade(u[0],0.56)), G_OIL=sty('oil',0,()=>'#18130e'),
  G_PARK=sty('park',0,()=>'#11291b'), G_FIELD=sty('field',0,()=>'#1c2a14'),
  G_DUMP=sty('dump',0,()=>'#171108'), G_WASTE=sty('waste',0,()=>'#221b12'),
  G_DECK=sty('deck',0,u=>mix(shade(u[0],0.5),'#2d5868',0.55)),
  G_AQUA=sty('aquag',0,()=>'#0f2f3b');
const D_GREEN=sty('dgreen',1,()=>'#15351f'), D_PAVE=sty('dpave',1,u=>mix(shade(u[0],0.5),'#46454f',0.62)),
  D_LOT=sty('dlot',1,()=>'#2a2930'), D_DIRT=sty('ddirt',1,()=>'#2c241b'),
  D_TRACK=sty('dtrack',1,()=>'#5e3a3c'), D_CROP=sty('dcrop',1,()=>'#283b16'),
  D_SPORT=sty('dsport',1,()=>'#1d5233'), D_WATER=sty('dwater',1,()=>'#15506c'),
  D_MOUND=sty('dmound',1,()=>'#3d3320'), D_DIKE=sty('ddike',1,()=>'#0d0a08'),
  D_PLAZA=sty('dplaza',1,u=>shade(u[0],0.74)), D_RUNW=sty('drunway',1,()=>'#26252d'),
  D_DECK=sty('ddeck',1,u=>mix(shade(u[0],0.6),'#3a6878',0.55));
const L_LANE=sty('lane',2,()=>'rgba(118,96,168,.42)',{line:0.04}),
  L_PATH=sty('path',2,()=>'rgba(196,204,160,.26)',{line:0.018}),
  L_RAIL=sty('rail',2,()=>'rgba(160,150,135,.55)',{line:0.022}),
  L_MARK=sty('mark',2,()=>'rgba(235,235,245,.42)',{line:0.012}),
  L_WALK=sty('walk',2,()=>'rgba(186,160,120,.55)',{line:0.024}),
  L_FENCE=sty('fence',8,()=>'rgba(255,96,110,.38)',{px:1});
const T_TREE=sty('tree',3,()=>'#1e4a2b'), T_POOL=sty('pool',3,()=>'#36bfe0'),
  T_PEN=sty('pen',3,()=>'#2a7486'), T_SCRUB=sty('scrub',3,()=>'#2c2c19');
const B_H0=sty('h0',4,u=>shade(u[0],1.22)), B_COM=sty('com',4,u=>mix(u[0],'#a395d6',0.38)),
  B_IND=sty('ind',4,u=>mix(u[0],'#7b7782',0.6)), B_LOGI=sty('logi',4,u=>mix(u[0],'#aeabb8',0.7)),
  B_SHACK=sty('shack',4,u=>mix(shade(u[0],1.1),'#7a6050',0.45)), B_TARP=sty('tarp',4,()=>'#35507e'),
  B_RUIN=sty('ruin',4,u=>mix(shade(u[0],0.55),'#3b3537',0.62)), B_TANK=sty('tank',4,()=>'#cbc6d8'),
  B_GLASS=sty('glass',4,()=>'#5cb2c4',{a:0.62}), B_DOME=sty('dome',4,()=>'#8fe3ea',{a:0.55}),
  B_C0=sty('c0',4,()=>'#9a4a3c'), B_C1=sty('c1',4,()=>'#2f7a72'), B_C2=sty('c2',4,()=>'#3d5c9a'),
  B_C3=sty('c3',4,()=>'#a08a4c'), B_C4=sty('c4',4,()=>'#77768a'),
  B_SHIP=sty('ship',4,()=>'#24222e'), B_RAFT=sty('raft',4,()=>'#4d6670');
const BCONT=[B_C0,B_C1,B_C2,B_C3,B_C4];
const B_H1=sty('h1',6,u=>u[0]), B_H2=sty('h2',6,u=>shade(u[0],1.16)),
  B_H3=sty('h3',6,u=>shade(u[0],1.38)), B_VF=sty('vfarm',6,()=>'#3e8d60');
const R_ROOF=sty('roof',7,u=>u[1],{a:0.42}), R_PAD=sty('pad',7,()=>'#e9e4ff',{a:0.5}),
  R_LIGHT=sty('light',7,()=>'#ffcf73'), R_PLANE=sty('plane',7,()=>'#dcd8ec'),
  R_GREEN=sty('rgreen',7,()=>'#2f7a4a',{a:0.8});
const X_CRANE=sty('crane',8,()=>'#ff7a3d',{line:0.035}), X_PIPE=sty('pipe',8,()=>'rgba(205,195,175,.6)',{line:0.016}),
  X_BOOM=sty('boom',8,()=>'rgba(255,140,80,.85)',{line:0.02});
const GSTY={res:G_RES,res2:G_RES2,rich:G_RICH,poor:G_POOR,pave:G_PAVE,plaza:G_PLAZA,oil:G_OIL,
  park:G_PARK,field:G_FIELD,dump:G_DUMP,waste:G_WASTE,deck:G_DECK,aquag:G_AQUA};
const FGR=FABS.map(n=>GSTY[FAB[n].gr]);
const SLAYER=[[],[],[],[],[],[],[],[],[]];
SL.forEach(s=>SLAYER[s.layer].push(s.id));
const COLC=new Map();
function colorOf(did,st){
  const key=did+'|'+st; let c=COLC.get(key);
  if(c===undefined){c=SL[st].col(URB[did]||URBDEF); COLC.set(key,c);}
  return c;
}

/* ── плавный шум: массивы одного типа, а не шахматка ──────────────── */
function hh3(x,y,s){
  let h=Math.imul(x|0,374761393)^Math.imul(y|0,668265263)^Math.imul(s|0,1274126177);
  h=Math.imul(h^(h>>>13),1103515245); h^=h>>>16;
  return (h>>>0)/4294967296;
}
function vnoise(x,y,s){
  const X=Math.floor(x), Y=Math.floor(y), fx=x-X, fy=y-Y;
  const u=fx*fx*(3-2*fx), v=fy*fy*(3-2*fy);
  const a=hh3(X,Y,s), b=hh3(X+1,Y,s), c=hh3(X,Y+1,s), d=hh3(X+1,Y+1,s);
  return a+(b-a)*u+(c-a)*v+(a-b-c+d)*u*v;
}
const nraw=(x,y,s)=>vnoise(x/19,y/19,s)*0.84+vnoise(x/7,y/7,s+101)*0.16;
/* Шум колоколом стоит у середины; по выборке строим обратную функцию
   распределения — доли типов на карте совпадают с долями в программе. */
const NQ=(function(){
  const a=[]; const r=mk(7,11);
  for(let i=0;i<4000;i++)a.push(nraw(r(i*2)*3000,r(i*2+1)*3000,(i%13)*977));
  a.sort((x,y)=>x-y);
  const q=new Float32Array(257);
  for(let i=0;i<=256;i++)q[i]=a[Math.min(a.length-1,Math.floor(i/256*(a.length-1)))];
  return q;
})();
function nuni(x,y,s){
  const v=nraw(x,y,s); let lo=0, hi=256;
  while(hi-lo>1){const m=(lo+hi)>>1; if(NQ[m]<=v)lo=m; else hi=m;}
  const a=NQ[lo], b=NQ[hi];
  return Math.min(0.9999,(lo+(b>a?(v-a)/(b-a):0))/256);
}

/* ── участки ──────────────────────────────────────────────────────── */
const PG={}, DSALT={};
(function(){
  const rec=s=>{const out=[];let tot=0;
    for(const t of s.split(' ')){const p=t.split(':');out.push([p[0],+p[1]]);tot+=+p[1];}
    let acc=0; return out.map(p=>[p[0],acc+=p[1]/tot]);};
  DORDER.forEach((id,n)=>DSALT[id]=Math.floor(h1(n*31+7)*1e6));
  for(const id in PROG){
    const p=PROG[id];
    PG[id]={land:rec(p.land),sea:p.sea?rec(p.sea):null,green:p.green||'park',pv:p.pv||'slum',flood:!!p.flood,
      sub:(p.sub||[]).map(s=>{const w=P(s[0],s[1]);return {x:w[0],y:w[1],r:s[2]/0.11132,rec:rec(s[3])};})};
  }
})();
const PGDEF={land:[['dense',0.4],['burb',0.7],['ind',0.88],['mid',1]],sea:null,green:'park',pv:'slum',flood:false,sub:[]};
const pickC=(rec,u)=>{for(let i=0;i<rec.length;i++)if(u<rec[i][1])return rec[i][0];return rec[rec.length-1][0];};
const ZC=new Map();
const zkey=(f,I,J)=>(f*4096+I+2048)*4096+J+2048;
function zoneUse(f,I,J){
  const key=zkey(f,I,J);
  let z=ZC.get(key); if(z!==undefined)return z;
  const F=FR[f], did=F.did, pg=PG[did]||PGDEF, i0=I*ZW, j0=J*ZH;
  let sea=0, land=0, green=0;
  for(let a=0;a<ZW;a++)for(let b=0;b<ZH;b++){
    fw(F,(gcx(i0+a)+gcx(i0+a+1))/2,(gcy(j0+b)+gcy(j0+b+1))/2);
    const v=fcell(FP[0],FP[1]); if((v&127)!==f)continue;
    if(v&128)sea++; else land++;
    if(v&256)green++;
  }
  fw(F,(gcx(i0)+gcx(i0+ZW))/2,(gcy(j0)+gcy(j0+ZH))/2);
  const X=FP[0], Y=FP[1];
  let name=null, rec=pg.land;
  if(sea>land&&pg.sea)rec=pg.sea;
  else{
    for(const s of pg.sub){
      const dx=X-s.x, dy=Y-s.y, rr=s.r*(0.85+0.3*nuni(X*2.3,Y*2.3,977));
      if(dx*dx+dy*dy<rr*rr){rec=s.rec;break;}
    }
    if(rec===pg.land&&green*2>Math.max(1,land))name=pg.green;   // настоящий парк OSM
  }
  if(!name)name=pickC(rec,nuni(X,Y,DSALT[did]||0));
  if(name==='port'&&sea>land)name='pier';                       // причалы над водой
  else if(name==='port'&&!coastal(F,i0,j0))name=pg.flood?'pontoon':'logi';   // порт — только у воды
  if(FSEA[FI[name]]&&!(sea>land)&&!pg.flood)name=sea?name:'dense';
  if(!FSEA[FI[name]]&&sea>land)name='pontoon';
  z=FI[name]; ZC.set(key,z); return z;
}
function coastal(F,i0,j0){
  const x0=gcx(i0)-0.7, x1=gcx(i0+ZW)+0.7, y0=gcy(j0)-0.7, y1=gcy(j0+ZH)+0.7;
  for(let q=0;q<=4;q++){
    const tx_=x0+(x1-x0)*q/4, ty_=y0+(y1-y0)*q/4;
    for(const [x,y] of [[tx_,y0],[tx_,y1],[x0,ty_],[x1,ty_]]){fw(F,x,y); if(fcell(FP[0],FP[1])&128)return true;}
  }
  return false;
}
/* С какой стороны участка вода: 0 верх, 1 низ, 2 лево, 3 право, −1 нет. */
function seaSide(F,x0,y0,x1,y1){
  let best=-1, bn=0;
  const probe=[[0,(t)=>[x0+(x1-x0)*t,y0-0.8]],[1,(t)=>[x0+(x1-x0)*t,y1+0.8]],
               [2,(t)=>[x0-0.8,y0+(y1-y0)*t]],[3,(t)=>[x1+0.8,y0+(y1-y0)*t]]];
  for(const [sd,fn] of probe){
    let n=0;
    for(let q=0;q<5;q++){const p=fn((q+0.5)/5); fw(F,p[0],p[1]); if(fcell(FP[0],FP[1])&128)n++;}
    if(n>bn){bn=n;best=sd;}
  }
  return best;
}

/* ── магистрали OSM: под ними не должно быть домов ─────────────── */
const RC=4, RIDX=new Map();
let ridxDone=false;
function buildRoadIndex(){
  const W={motorway:0.50,primary:0.30,secondary:0.19};
  for(const nm in W){
    const L=LAY[nm]; if(!L)continue;
    const w=W[nm];
    for(const a of L.xy){
      for(let i=0;i+3<a.length;i+=2){
        const rec=[a[i],a[i+1],a[i+2],a[i+3],w,0];
        const p=w+0.4;
        const cx0=Math.floor((Math.min(rec[0],rec[2])-p)/RC), cx1=Math.floor((Math.max(rec[0],rec[2])+p)/RC);
        const cy0=Math.floor((Math.min(rec[1],rec[3])-p)/RC), cy1=Math.floor((Math.max(rec[1],rec[3])+p)/RC);
        if((cx1-cx0+1)*(cy1-cy0+1)>40)continue;
        for(let cx=cx0;cx<=cx1;cx++)for(let cy=cy0;cy<=cy1;cy++){
          const key=cx*100000+cy, arr=RIDX.get(key);
          if(arr)arr.push(rec); else RIDX.set(key,[rec]);
        }
      }
    }
  }
  ridxDone=true;
}
const roadsAt=(x,y)=>RIDX.get(Math.floor(x/RC)*100000+Math.floor(y/RC));
function onRoad(list,x,y){
  if(!list)return false;
  for(let i=0;i<list.length;i++){
    const s=list[i], dx=s[2]-s[0], dy=s[3]-s[1], L=dx*dx+dy*dy;
    let t=L?((x-s[0])*dx+(y-s[1])*dy)/L:0;
    t=t<0?0:t>1?1:t;
    const px=s[0]+dx*t-x, py=s[1]+dy*t-y;
    if(px*px+py*py<s[4]*s[4])return true;
  }
  return false;
}
/* Дороги рядом с участком — один раз на участок, без повторов. */
const RL=[]; let RSTAMP=0;
function roadsNear(x0,y0,x1,y1){
  RL.length=0;
  if(!ridxDone)return null;
  RSTAMP++;
  for(let cx=Math.floor((x0-0.6)/RC);cx<=Math.floor((x1+0.6)/RC);cx++)
    for(let cy=Math.floor((y0-0.6)/RC);cy<=Math.floor((y1+0.6)/RC);cy++){
      const a=RIDX.get(cx*100000+cy); if(!a)continue;
      for(const s of a){if(s[5]===RSTAMP)continue; s[5]=RSTAMP; RL.push(s);}
    }
  return RL.length?RL:null;
}
/* Пересекает ли отрезок прямоугольник [-hx,hx]×[-hy,hy] (Лианг — Барски). */
let LT0=0, LT1=1;
function clipT(p,q){
  if(p===0)return q>=0;
  const r=q/p;
  if(p<0){if(r>LT1)return false; if(r>LT0)LT0=r;}
  else{if(r<LT0)return false; if(r<LT1)LT1=r;}
  return true;
}
function segBox(x0,y0,x1,y1,hx,hy){
  LT0=0; LT1=1;
  const dx=x1-x0, dy=y1-y0;
  return clipT(-dx,x0+hx)&&clipT(dx,hx-x0)&&clipT(-dy,y0+hy)&&clipT(dy,hy-y0);
}
/* Здание с полуразмерами hw×hh в точке X,Y, оси c,s — не на дороге ли.
   Отступ от оси дороги: трасса 42 м, проспект 25 м, улица 16 м. */
function hitRoad(X,Y,c,s,hw,hh){
  const R=hw+hh;
  for(let q=0;q<Erl.length;q++){
    const g=Erl[q], cl=g[4]*0.75, m=R+cl;
    if((g[0]<X-m&&g[2]<X-m)||(g[0]>X+m&&g[2]>X+m)||(g[1]<Y-m&&g[3]<Y-m)||(g[1]>Y+m&&g[3]>Y+m))continue;
    const ax=g[0]-X, ay=g[1]-Y, bx=g[2]-X, by=g[3]-Y;
    if(segBox(ax*c+ay*s,-ax*s+ay*c,bx*c+by*s,-bx*s+by*c,hw+cl,hh+cl))return true;
  }
  return false;
}
/* Близко ли к точке настоящий проспект — для торговых фасадов. */
function arterialNear(X,Y,d){
  const a=roadsAt(X,Y); if(!a)return null;
  let best=null, bd=d*d;
  for(const s of a){
    if(s[4]>0.45)continue;                       // вдоль трассы магазинов не строят
    const dx=s[2]-s[0], dy=s[3]-s[1], L=dx*dx+dy*dy;
    let t=L?((X-s[0])*dx+(Y-s[1])*dy)/L:0; t=t<0?0:t>1?1:t;
    const px=s[0]+dx*t-X, py=s[1]+dy*t-Y, dd=px*px+py*py;
    if(dd<bd){bd=dd; best=[px,py];}
  }
  return best;
}

/* ── сборка путей ─────────────────────────────────────────────────
   Генераторы работают в осях кадра; эмиттеры переводят в мир,
   проверяют, что место своё (кадр, суша или вода, не дорога, не здание
   из лора), и кладут фигуру в путь своего стиля. */
const DP={};
let SHD=null, EF=FRMDEF, Ef=0, Eland=true, EP=null, Erl=null, BUD=0, LOD=0, LMIN=0;
let OSX=0, OSY=0, OSR2=0;
/* Отладка и тесты: если CDBG — массив, сюда пишется каждое поставленное
   здание [x0,y0,…,x3,y3, стиль, кадр, суша]. На карте не используется. */
let CDBG=null;
const CX=[0,0,0,0], CY=[0,0,0,0];
const pth=st=>EP[st]||(EP[st]=new Path2D());
function okCell(X,Y){
  const v=fcell(X,Y);
  return (v&127)===Ef&&!(Eland&&(v&128));
}
/* Здание: прямоугольник по осям кадра (rot — доворот), sh — длина тени. */
function put(cx,cy,w,h,st,sh,rot){
  if(BUD<=0||w<0.008||h<0.008)return false;
  fw(EF,cx,cy); const X=FP[0], Y=FP[1];
  if(!okCell(X,Y))return false;
  let c=EF.ca, s=EF.sa;
  if(rot){const a=EF.ang+rot; c=Math.cos(a); s=Math.sin(a);}
  const ax=c*w/2, ay=s*w/2, bx=-s*h/2, by=c*h/2;
  CX[0]=X-ax-bx; CY[0]=Y-ay-by; CX[1]=X+ax-bx; CY[1]=Y+ay-by;
  CX[2]=X+ax+bx; CY[2]=Y+ay+by; CX[3]=X-ax+bx; CY[3]=Y-ay+by;
  if(w>0.6||h>0.6)for(let q=0;q<4;q++)if(!okCell(CX[q],CY[q]))return false;
  const r=(w>h?w:h)*0.5;
  if(lmNear(X,Y,r*0.7))return false;
  if(OSR2&&(X-OSX)*(X-OSX)+(Y-OSY)*(Y-OSY)<OSR2)return false;
  if(Erl&&hitRoad(X,Y,c,s,w/2,h/2))return false;
  const p=pth(st);
  p.moveTo(CX[0],CY[0]); p.lineTo(CX[1],CY[1]); p.lineTo(CX[2],CY[2]); p.lineTo(CX[3],CY[3]);
  BUD--;
  if(CDBG)CDBG.push([CX[0],CY[0],CX[1],CY[1],CX[2],CY[2],CX[3],CY[3],st,Ef,Eland?1:0]);
  if(sh)shadow(sh);
  return true;
}
/* Деталь на уже поставленном здании (крыша, площадка) — без проверок. */
function rf(cx,cy,w,h,st,rot){
  fw(EF,cx,cy); const X=FP[0], Y=FP[1];
  let c=EF.ca, s=EF.sa;
  if(rot){const a=EF.ang+rot; c=Math.cos(a); s=Math.sin(a);}
  const ax=c*w/2, ay=s*w/2, bx=-s*h/2, by=c*h/2, p=pth(st);
  p.moveTo(X-ax-bx,Y-ay-by); p.lineTo(X+ax-bx,Y+ay-by); p.lineTo(X+ax+bx,Y+ay+by); p.lineTo(X-ax+bx,Y-ay+by);
}
/* Земля: прямоугольник в осях кадра. */
function gnd(x0,y0,x1,y1,st){
  const p=pth(st);
  fw(EF,x0,y0); p.moveTo(FP[0],FP[1]); fw(EF,x1,y0); p.lineTo(FP[0],FP[1]);
  fw(EF,x1,y1); p.lineTo(FP[0],FP[1]); fw(EF,x0,y1); p.lineTo(FP[0],FP[1]);
}
/* Деталь земли внутри участка — только если её центр в своём кадре. */
function gnd2(x0,y0,x1,y1,st){
  fw(EF,(x0+x1)/2,(y0+y1)/2);
  if(!okCell(FP[0],FP[1]))return;
  gnd(x0,y0,x1,y1,st);
}
function circ(cx,cy,r,st,chk){
  if(BUD<=0)return false;
  fw(EF,cx,cy); const X=FP[0], Y=FP[1];
  if(chk){
    if(!okCell(X,Y))return false;
    if(lmNear(X,Y,r))return false;
    if(Erl&&hitRoad(X,Y,1,0,r,r))return false;
  }
  const p=pth(st); p.moveTo(X+r,Y); p.arc(X,Y,r,0,6.2832); BUD--;
  if(CDBG&&chk)CDBG.push([X-r,Y-r,X+r,Y-r,X+r,Y+r,X-r,Y+r,st,Ef,Eland?1:0]);
  return true;
}
function ln(x0,y0,x1,y1,st){
  fw(EF,x0,y0); const ax=FP[0], ay=FP[1];
  fw(EF,x1,y1);
  if(!okCell(ax,ay)&&!okCell(FP[0],FP[1]))return;
  const p=pth(st); p.moveTo(ax,ay); p.lineTo(FP[0],FP[1]);
}
/* Ломаная в осях кадра: точки парами в массиве. */
function lnp(a,st){
  const p=pth(st);
  for(let i=0;i<a.length;i+=2){fw(EF,a[i],a[i+1]); i?p.lineTo(FP[0],FP[1]):p.moveTo(FP[0],FP[1]);}
}
/* Тень высотки: выпуклая оболочка подошвы и её сдвига к юго-востоку. */
const HX=new Float64Array(8), HY=new Float64Array(8), HI=[0,1,2,3,4,5,6,7], HU=[];
const hcr=(o,a,b)=>(HX[a]-HX[o])*(HY[b]-HY[o])-(HY[a]-HY[o])*(HX[b]-HX[o]);
function shadow(len){
  const vx=len*0.74, vy=len*0.58;
  for(let q=0;q<4;q++){HX[q]=CX[q]; HY[q]=CY[q]; HX[q+4]=CX[q]+vx; HY[q+4]=CY[q]+vy;}
  HI.sort((a,b)=>HX[a]-HX[b]||HY[a]-HY[b]);
  HU.length=0;
  for(let n=0;n<8;n++){const i=HI[n];
    while(HU.length>=2&&hcr(HU[HU.length-2],HU[HU.length-1],i)<=0)HU.pop(); HU.push(i);}
  const lo=HU.length+1;
  for(let n=6;n>=0;n--){const i=HI[n];
    while(HU.length>=lo&&hcr(HU[HU.length-2],HU[HU.length-1],i)<=0)HU.pop(); HU.push(i);}
  HU.pop();
  SHD.moveTo(HX[HU[0]],HY[HU[0]]);
  for(let n=1;n<HU.length;n++)SHD.lineTo(HX[HU[n]],HY[HU[n]]);
}
/* Нарезка отрезка [a,b] на куски длиной lo…hi: центры и длины в out. */
function cut(a,b,lo,hi,H,s,out){
  out.length=0;
  let p=a, i=0;
  while(p<b-1e-6&&i<160){
    let w=lo+H(s+i)*(hi-lo);
    if(b-p-w<lo*0.7)w=b-p;
    out.push(p+w/2,w); p+=w; i++;
  }
  return out.length>>1;
}
const LA=[], LB=[], LC=[];
const tall=(st,h)=>st===B_H3?0.34:st===B_H2?0.17:st===B_H1?h:0;

/* ═══ кварталы ═════════════════════════════════════════════════════ */

/* Дома вдоль двух длинных сторон квартала. Параметры с настоящих
   участков: в бедных кварталах ЛА участок 12–15 м по фасаду и дом
   9–12 м, в Беверли-Хиллз участок 25–35 м и дом 15–20 м с бассейном. */
const HOUSE={
 poor: {lw:[0.11,0.145],hw:[0.62,0.80],hd:[0.11,0.15],sb:[0.04,0.065],alley:1,pool:0.02,garage:0.45,vac:0.07,junk:0.05,tree:0.35},
 mid:  {lw:[0.15,0.20], hw:[0.60,0.75],hd:[0.13,0.17], sb:[0.055,0.075],alley:0,pool:0.25,garage:0.3,vac:0.03,junk:0.01,tree:0.5},
 rich: {lw:[0.22,0.32], hw:[0.50,0.70],hd:[0.11,0.17], sb:[0.07,0.10],alley:0,pool:0.65,garage:0.2,vac:0.02,junk:0,tree:0.9,wing:1},
 ruin: {lw:[0.11,0.15], hw:[0.55,0.80],hd:[0.10,0.14], sb:[0.04,0.07],alley:1,pool:0,garage:0.25,vac:0.42,junk:0.12,tree:0.6,ruin:1}
};
function genHouses(x0,y0,x1,y1,H,P){
  const D=y1-y0, alley=P.alley&&D>0.7?0.045:0, half=(D-alley)/2;
  for(let s=0;s<2;s++){
    const yS=s?y1:y0, dir=s?-1:1;
    if(LOD===0){                                   // издали — полосы домов
      const n=cut(x0+0.02,x1-0.02,0.24,0.6,H,s*50+7,LA);
      const d=(P.hd[0]+P.hd[1])/2, sb=(P.sb[0]+P.sb[1])/2;
      for(let q=0;q<n;q++){
        if(H(s*50+90+q)<P.vac*0.8)continue;
        put(LA[q*2],yS+dir*(sb+d/2),LA[q*2+1]-0.045,d,P.ruin&&H(s*50+95+q)<0.5?B_RUIN:B_H0,0,0);
      }
      continue;
    }
    const n=cut(x0,x1,P.lw[0],P.lw[1],H,s*211+3,LA);
    for(let q=0;q<n;q++){
      const c=LA[q*2], lw=LA[q*2+1], b=s*211+q*7, r=H(b+100);
      if(r<P.vac){
        if(P.ruin&&LOD>0)for(let m=0;m<3;m++)          // завалы на месте дома
          put(c+(H(b+300+m)-0.5)*lw*0.6,yS+dir*(0.07+H(b+310+m)*0.12),0.02+H(b+320+m)*0.03,0.015+H(b+330+m)*0.03,B_RUIN,0,(H(b+340+m)-0.5)*1.2);
        if(P.tree&&LOD===2&&H(b+350)<0.5)circ(c,yS+dir*0.2,0.03+H(b+360)*0.02,P.ruin?T_SCRUB:T_TREE,true);
        continue;
      }
      if(r<P.vac+P.junk){                          // двор-свалка
        for(let m=0;m<4;m++)
          put(c+(H(b+110+m)-0.5)*lw*0.7,yS+dir*(0.06+H(b+120+m)*(half-0.12)),0.02+H(b+130+m)*0.03,0.02+H(b+140+m)*0.025,B_SHACK,0,(H(b+150+m)-0.5)*0.8);
        continue;
      }
      const hw=lw*(P.hw[0]+H(b+200)*(P.hw[1]-P.hw[0]));
      const hd=Math.min(half*0.62,P.hd[0]+H(b+210)*(P.hd[1]-P.hd[0]));
      const sb=P.sb[0]+H(b+220)*(P.sb[1]-P.sb[0]);
      const ox=(H(b+230)-0.5)*(lw-hw)*0.6, hy=yS+dir*(sb+hd/2);
      const st=P.ruin?(H(b+235)<0.45?B_RUIN:B_H0):B_H0;
      if(!put(c+ox,hy,hw,hd,st,0,0))continue;
      if(P.wing&&H(b+240)<0.45)put(c+ox+(ox>0?-1:1)*hw*0.35,hy+dir*hd*0.6,hw*0.42,hd*0.6,B_H0,0,0);
      if(H(b+250)<P.garage)put(c-ox*0.6,yS+dir*(half-0.035),0.05,0.042,B_H0,0,0);
      if(LOD>0&&H(b+260)<P.pool)
        put(c+ox*0.3+(H(b+265)-0.5)*lw*0.3,yS+dir*(sb+hd+0.045+H(b+270)*0.03),Math.min(lw*0.4,0.05+H(b+275)*0.04),0.026+H(b+280)*0.012,T_POOL,0,0);
      if(LOD===2&&H(b+290)<P.tree){
        circ(c+(H(b+291)-0.5)*lw*0.7,yS+dir*(0.025+H(b+292)*0.02),0.018+H(b+293)*0.014,T_TREE,true);
        if(P.wing)circ(c+(H(b+294)-0.5)*lw*0.8,yS+dir*(half-0.05-H(b+295)*0.06),0.025+H(b+296)*0.02,T_TREE,true);
      }
    }
  }
  if(alley&&LOD>0)ln(x0+0.02,y0+half+alley/2,x1-0.02,y0+half+alley/2,L_LANE);
  if(P.wing&&LOD===2)for(let x=x0+0.05;x<x1-0.03;x+=0.11){     // пальмы вдоль тротуара
    circ(x,y0+0.022,0.016,T_TREE,true); circ(x,y1-0.022,0.016,T_TREE,true);}
}

/* Таунхаусы: длинные ряды сблокированных секций, во дворе стоянка. */
function genTown(x0,y0,x1,y1,H){
  const D=y1-y0, half=D/2;
  for(let s=0;s<2;s++){
    const yS=s?y1:y0, dir=s?-1:1;
    const n=cut(x0+0.03,x1-0.03,0.36,0.62,H,s*31+5,LA);
    for(let q=0;q<n;q++){
      const c=LA[q*2], w=LA[q*2+1]-0.04;
      if(H(s*31+60+q)<0.06)continue;
      const d=0.09+H(s*31+70+q)*0.03, sb=0.035+H(s*31+80+q)*0.02;
      if(LOD<2){put(c,yS+dir*(sb+d/2),w,d,B_H0,0,0);continue;}
      const m=Math.max(3,Math.round(w/0.072)), uw=w/m;
      for(let e=0;e<m;e++)
        put(c-w/2+uw*(e+0.5),yS+dir*(sb+d/2+(H(s*31+90+q*11+e)-0.5)*0.012),uw-0.006,d,B_H0,0,0);
    }
  }
  if(D>0.6){
    gnd2(x0+0.08,y0+half-0.08,x1-0.08,y0+half+0.08,D_LOT);
    if(LOD>0)ln(x0+0.04,y0+half,x1-0.04,y0+half,L_LANE);
  }
}

/* Фавелы: лоскуты 4–9 м, кривые проулки (медиана постройки в трущобах — 34 м²). */
function genShanty(x0,y0,x1,y1,H){
  const D=y1-y0, fine=LOD===2;
  const rd=fine?0.072:LOD?0.13:0.24, nr=Math.max(1,Math.round(D/(rd+0.016))), rh=D/nr;
  const ax=x0+(x1-x0)*(0.3+H(901)*0.4);           // кривой проулок поперёк квартала
  const pts=[];
  for(let r=0;r<nr;r++){
    const yc=y0+rh*(r+0.5), gx=ax+(H(r*13+905)-0.5)*0.08;
    pts.push(gx,yc);
    let x=x0+0.008, q=0;
    while(x<x1-0.02&&q<90){
      const w=fine?0.035+H(r*97+q)*0.045:LOD?0.1+H(r*97+q)*0.16:0.25+H(r*97+q)*0.35;
      let e=Math.min(x1-0.008,x+w);
      if(x<gx+0.012&&e>gx-0.012){x=gx+0.014;q++;continue;}  // проулок не застраивают
      if(H(r*97+q+500)>0.07){
        const t=H(r*97+q+700);
        const st=fine&&t<0.16?B_TARP:t<0.3?B_H0:B_SHACK;
        put((x+e)/2+(H(r*97+q+800)-0.5)*0.008,yc+(H(r*97+q+600)-0.5)*rh*0.16,e-x-0.006,rh*(0.6+H(r*97+q+650)*0.3),
            st,0,(H(r*97+q+750)-0.5)*(fine?0.5:0.16));
      }
      x=e+0.003+H(r*97+q+900)*0.012; q++;
    }
  }
  if(LOD>0&&pts.length>2){pts.unshift(pts[0],y0); pts.push(pts[pts.length-2],y1); lnp(pts,L_WALK);}
}

/* Периметральный квартал: дома по красной линии, двор внутри. */
function genMid(x0,y0,x1,y1,H){
  const W=x1-x0, D=y1-y0;
  const dep=Math.min(D*0.42,0.18+H(1)*0.08);         // корпус 20–29 м: «5 над 1» ЛА
  const lo=Math.max(0.18,LMIN), hi=Math.max(0.46,LMIN*1.6);
  midRow(x0,y0,x1,y0+dep,1,0,lo,hi,H,11);
  midRow(x0,y1-dep,x1,y1,1,1,lo,hi,H,23);
  if(D-2*dep>0.12){
    midRow(x0,y0+dep,x0+dep,y1-dep,0,0,lo,hi,H,37);
    midRow(x1-dep,y0+dep,x1,y1-dep,0,1,lo,hi,H,41);
    gnd2(x0+dep+0.015,y0+dep+0.015,x1-dep-0.015,y1-dep-0.015,H(5)<0.4?D_GREEN:D_PAVE);
  }
  if(H(7)<0.14){
    const tw=0.2+H(8)*0.12, th=Math.min(D*0.55,tw*(0.8+H(9)*0.4));
    const tx_=x0+W*(0.3+H(10)*0.4), ty_=(y0+y1)/2;
    if(put(tx_,ty_,tw,th,B_H2,0.17,0))rf(tx_,ty_,tw*0.5,th*0.5,R_ROOF,0);
  }
}
function midRow(ax0,ay0,ax1,ay1,horiz,side,lo,hi,H,s){
  const dep=horiz?ay1-ay0:ax1-ax0;
  const n=cut(horiz?ax0:ay0,horiz?ax1:ay1,lo,hi,H,s,LB);
  for(let q=0;q<n;q++){
    const c=LB[q*2], w=LB[q*2+1]-0.012;
    if(H(s+300+q)<0.05)continue;
    const d=dep*(0.8+H(s+400+q)*0.2), t=H(s+500+q);
    const st=t<0.1?B_H2:t<0.24?B_COM:B_H1;
    const sh=st===B_H2?0.15:st===B_H1?0.05:0.02;
    if(horiz)put(c,side?ay1-d/2:ay0+d/2,w,d,st,sh,0);
    else put(side?ax1-d/2:ax0+d/2,c,d,w,st,sh,0);
  }
}
/* Плотная застройка ЛА: дома на 8–20 квартир по 3–5 этажей на участках
   15–25 м по фасаду, во дворе навесы для машин (дингбаты Голливуда
   и Кореатауна); переулок посреди квартала. */
function genApts(x0,y0,x1,y1,H){
  const D=y1-y0, alley=D>0.7?0.04:0, half=(D-alley)/2;
  for(let s=0;s<2;s++){
    const yS=s?y1:y0, dir=s?-1:1;
    const n=cut(x0,x1,Math.max(0.13,LMIN),Math.max(0.24,LMIN*1.6),H,s*97+5,LA);
    for(let q=0;q<n;q++){
      const c=LA[q*2], lw=LA[q*2+1], b=s*97+q*5;
      if(H(b+1)<0.04)continue;
      const t=H(b+2), w=lw-0.02;
      const d=half*(0.5+H(b+3)*0.3);
      const st=t<0.6?B_H1:t<0.88?B_H0:B_COM;
      if(!put(c,yS+dir*(0.03+d/2),w,d,st,st===B_H1?0.045:0,0))continue;
      if(LOD>0&&H(b+4)<0.55)put(c,yS+dir*(half-0.04),w*0.8,0.045,B_H0,0,0);   // навесы для машин у переулка
    }
  }
  if(LOD>0&&alley)ln(x0+0.02,y0+half+alley/2,x1-0.02,y0+half+alley/2,L_LANE);
}

/* Высотная застройка: подиумы во весь участок и башни на них, кое-где
   площадь. Башня 33–70 м в плане — как в Даунтауне ЛА и Шиндзюку.
   core — деловой центр: башни крупнее, сверхвысоток больше. */
let SUPER=0.18;
function genHigh(x0,y0,x1,y1,H,core){
  const D=y1-y0, cy=(y0+y1)/2;
  const n=cut(x0,x1,core?0.5:0.55,core?1.15:1.2,H,3,LB);
  const L=LB.slice(0,n*2);
  for(let q=0;q<n;q++){
    const c=L[q*2], w=L[q*2+1], r=H(20+q);
    const lx0=c-w/2+0.025, lx1=c+w/2-0.025;
    if(r<(core?0.1:0.16)){                            // площадь с деревьями
      gnd2(lx0,y0+0.02,lx1,y1-0.02,D_PLAZA);
      put(c,cy,w*0.24,D*0.2,B_COM,0.03,0);
      if(LOD>0)for(let m=0;m<6;m++)circ(lx0+0.05+H(40+q*7+m)*(lx1-lx0-0.1),y0+0.06+H(50+q*7+m)*(D-0.12),0.025,T_TREE,true);
      continue;
    }
    const pd=core?D-0.05:D*(0.72+H(21+q)*0.22);       // подиум с магазинами и гаражом
    put(c,cy+(core?0:(H(22+q)-0.5)*(D-pd)),lx1-lx0,pd,B_H1,0.05,0);
    if(r>(core?0.92:0.8))continue;                    // просто квартал средней высоты
    const tw=Math.min(w*0.78,D*0.85)*(core?0.62+H(30+q)*0.3:0.42+H(30+q)*0.3);
    const th=Math.min(D*0.85,tw*(0.75+H(31+q)*0.5));
    const tx_=c+(H(32+q)-0.5)*(w-tw)*0.5, ty_=cy+(H(33+q)-0.5)*(D-th)*0.5;
    const sup=H(34+q)<(core?SUPER:SUPER*0.4);
    if(put(tx_,ty_,tw,th,sup?B_H3:B_H2,sup?0.36:0.18,0)){
      rf(tx_,ty_,tw*0.56,th*0.56,R_ROOF,0);
      if(sup){rf(tx_,ty_,tw*0.26,th*0.26,R_ROOF,0);
        if(LOD>0&&H(35+q)<0.6)circ(tx_,ty_,Math.min(tw,th)*0.18,R_PAD,false);}
    }
  }
}
/* Торговая полоса у настоящего проспекта: стрип-молл — магазины в линию
   за стоянкой, глубина участка 25–30 м, как на бульварах ЛА. */
function genStrip(x0,y0,x1,y1,H,side,rest){
  const D=y1-y0, W=x1-x0, dep=Math.min(D*0.45,0.3);
  const yS=side?y1:y0, dir=side?-1:1;
  const n=cut(x0+0.02,x1-0.02,0.5,1.1,H,77,LC);
  for(let q=0;q<n;q++){
    const c=LC[q*2], w=LC[q*2+1]-0.05, t=H(80+q);
    if(t<0.55){                                       // стрип-молл: стоянка у улицы, магазины в глубине
      gnd2(c-w/2,yS+dir*0.02,c+w/2,yS+dir*(dep-0.1),D_LOT);
      put(c,yS+dir*(dep-0.055),w,0.09,B_COM,0,0);
      if(LOD>0&&t<0.25)put(c-w*0.3,yS+dir*0.06,0.08,0.06,B_COM,0,0);
    }else put(c,yS+dir*(0.06+H(90+q)*0.02),w,0.1+H(95+q)*0.04,t<0.8?B_COM:B_H1,t<0.8?0:0.04,0);
  }
  // за торговой полосой — обычная застройка квартала
  const y0r=side?y0:y0+dep+0.02, y1r=side?y1-dep-0.02:y1;
  if(y1r-y0r>0.3)rest(x0,y0r,x1,y1r,H);
}
/* Школа: корпус буквой Г, стадион с беговой дорожкой, стоянка. */
function genSchool(x0,y0,x1,y1,H){
  const W=x1-x0, D=y1-y0, left=H(1)<0.5;
  const bx=left?x0+W*0.22:x1-W*0.22;
  put(bx,y0+0.12,W*0.36,0.13,B_H1,0.04,0);
  put(bx+(left?-1:1)*W*0.12,(y0+y1)/2+0.05,0.13,D*0.5,B_H1,0.04,0);
  const fx=left?x0+W*0.68:x0+W*0.32, fw_=Math.min(W*0.5,0.95), fh=Math.min(D*0.7,0.55);
  gnd2(fx-fw_/2,(y0+y1)/2-fh/2,fx+fw_/2,(y0+y1)/2+fh/2,D_TRACK);
  gnd2(fx-fw_/2+0.04,(y0+y1)/2-fh/2+0.04,fx+fw_/2-0.04,(y0+y1)/2+fh/2-0.04,D_SPORT);
  if(LOD>0)gnd2(bx-0.12,y1-0.16,bx+0.12,y1-0.03,D_LOT);
}
/* Сквер: дорожки, деревья, иногда пруд. */
function genPocketPark(x0,y0,x1,y1,H){
  const W=x1-x0, D=y1-y0;
  gnd(x0,y0,x1,y1,G_PARK);
  if(LOD===0)return;
  lnp([x0,y0+D*0.3,x0+W*0.4,y0+D*(0.4+H(1)*0.3),x1,y1-D*0.25],L_PATH);
  lnp([x0+W*(0.3+H(2)*0.4),y0,x0+W*0.5,y1],L_PATH);
  const n=8+Math.floor(H(3)*10);
  for(let m=0;m<n;m++)circ(x0+0.04+H(10+m)*(W-0.08),y0+0.04+H(30+m)*(D-0.08),0.025+H(50+m)*0.03,T_TREE,true);
  if(H(4)<0.3)circ(x0+W*0.7,y0+D*0.5,Math.min(W,D)*0.15,D_WATER,false);
}

/* ═══ участки целиком ══════════════════════════════════════════════ */

/* Жилой комплекс: ряды башен в зелени, внутренний проезд, торговый
   подиум вдоль проспекта, детсад и школа. Как китайский сяоцюй (15–20
   акров, 30 % зелени) и гонконгский жилмассив: башни на подиумах. */
function genComplex(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0, v=Z.v;
  if(Z.avT)strip3(x0,y0+0.075,x1,0.12,H,5);
  if(Z.avB)strip3(x0,y1-0.075,x1,0.12,H,9);
  const m=0.3, ix0=x0+m, ix1=x1-m, iy0=y0+m+(Z.avT?0.12:0), iy1=y1-m-(Z.avB?0.12:0);
  const poor=((D[EF.did]||{}).d||3)>=4;
  gnd2(ix0-0.06,iy0-0.06,ix1+0.06,iy1+0.06,poor?D_PAVE:D_GREEN);
  if(poor&&LOD>0)gnd2(ix0+0.3,iy0+0.3,ix0+0.9,iy0+0.7,D_GREEN);
  if(LOD>0)lnp([ix0-0.14,iy0-0.14,ix1+0.14,iy0-0.14,ix1+0.14,iy1+0.14,ix0-0.14,iy1+0.14,ix0-0.14,iy0-0.14],L_LANE);
  const fac=Math.floor(H(3)*4);                    // ячейка под детсад или школу
  let cell=0;
  const slot=(cx,cy)=>{
    if(cell++===fac){
      if(H(4)<0.45){put(cx,cy-0.06,0.42,0.14,B_H1,0.04,0); gnd2(cx-0.26,cy+0.04,cx+0.26,cy+0.3,D_SPORT);}
      else{put(cx,cy,0.2,0.13,B_H0,0,0); gnd2(cx-0.12,cy+0.09,cx+0.12,cy+0.2,D_SPORT);}
      return true;
    }
    return false;
  };
  if(v==='slabs'){                                  // плиты 9–16 этажей, 80–120 м
    const rows=Math.max(2,Math.floor((iy1-iy0)/0.66));
    for(let r=0;r<rows;r++){
      const cy=iy0+(iy1-iy0)*(r+0.5)/rows;
      const n=cut(ix0,ix1,0.85,1.15,H,40+r*9,LA);
      for(let q=0;q<n;q++){
        const c=LA[q*2], w=LA[q*2+1]-0.2;
        if(slot(c,cy))continue;
        if(put(c,cy,w,0.15,H(60+r*9+q)<0.25?B_H2:B_H1,H(60+r*9+q)<0.25?0.15:0.09,0))rf(c,cy,w*0.86,0.05,R_ROOF,0);
      }
    }
  }else{
    const big=v==='mega';                           // мегабашни 45–60 м в плане
    const step=big?1.2:0.66, rowS=big?1.15:0.74, s0=big?0.46:0.3;
    const rows=Math.max(1,Math.floor((iy1-iy0)/rowS)), cols=Math.max(1,Math.floor((ix1-ix0)/step));
    for(let r=0;r<rows;r++)for(let q=0;q<cols;q++){
      const cx=ix0+(ix1-ix0)*(q+0.5)/cols+(r&1?step*0.18:-step*0.18);
      const cy=iy0+(iy1-iy0)*(r+0.5)/rows;
      if(slot(cx,cy))continue;
      if(H(80+r*13+q)<0.08)continue;
      const sw=s0*(0.9+H(90+r*13+q)*0.25), sh_=sw*(H(95+r*13+q)<0.3?1.6:1);
      const sup=big?H(97+r*13+q)<0.7:H(97+r*13+q)<0.16;
      if(put(cx,cy,sw,Math.min(sh_,rowS*0.6),sup?B_H3:B_H2,sup?0.36:0.19,0)){
        rf(cx,cy,sw*0.5,Math.min(sh_,rowS*0.6)*0.5,R_ROOF,0);
        if(sup&&LOD>0&&H(99+r*13+q)<0.35)circ(cx,cy,sw*0.16,R_PAD,false);
      }
    }
  }
  if(LOD>0){                                        // стоянки и аллея вдоль проезда
    gnd2(ix0,iy0-0.13,ix1,iy0-0.07,D_LOT);
    const nt=poor?4+Math.floor(H(7)*5):10+Math.floor(H(7)*14);
    for(let t=0;t<nt;t++)circ(ix0+(ix1-ix0)*H(100+t),iy0+(iy1-iy0)*H(130+t),0.03+H(160+t)*0.02,T_TREE,true);
  }
}
/* Торговый подиум полосами: 3 корпуса с проходами. */
function strip3(x0,yc,x1,d,H,s){
  const n=cut(x0+0.05,x1-0.05,0.9,1.7,H,s,LC);
  for(let q=0;q<n;q++)put(LC[q*2],yc,LC[q*2+1]-0.08,d,B_COM,0.03,0);
}
/* Мегаблок: кольцо жилого корпуса 30–40 м толщиной вокруг двора с рынком
   и башнями; два кольца связаны воздушными мостами. Образцы — «лежачий
   небоскрёб» Фаловец в Гданьске (860 м) и гонконгские мегакомплексы. */
function genMega(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0, t=0.26+H(2)*0.1;
  const two=H(1)<0.6;
  const boxes=two?[[x0+0.18,y0+0.2,(x0+x1)/2-0.17,y1-0.2],[(x0+x1)/2+0.17,y0+0.2,x1-0.18,y1-0.2]]
                 :[[x0+0.22,y0+0.22,x1-0.22,y1-0.22]];
  for(const [a0,b0,a1,b1] of boxes){
    const cx=(a0+a1)/2, cy=(b0+b1)/2, bw=a1-a0, bh=b1-b0;
    const st=H(5+a0)<0.6?B_H3:B_H2, sh=st===B_H3?0.32:0.2;
    put(cx,b0+t/2,bw,t,st,sh,0); put(cx,b1-t/2,bw,t,st,sh,0);
    put(a0+t/2,cy,t,bh-2*t,st,sh,0); put(a1-t/2,cy,t,bh-2*t,st,sh,0);
    if(LOD>0){rf(cx,b0+t/2,bw*0.9,t*0.35,R_GREEN,0); rf(cx,b1-t/2,bw*0.9,t*0.35,R_GREEN,0);}
    gnd2(a0+t+0.04,b0+t+0.04,a1-t-0.04,b1-t-0.04,H(7+a0)<0.5?D_GREEN:D_PAVE);
    const n=1+Math.floor(H(9+a0)*3);
    for(let q=0;q<n;q++){
      const tx_=a0+t+0.25+(bw-2*t-0.5)*(q+0.5)/n, ty_=cy+(H(11+q)-0.5)*(bh-2*t-0.6);
      if(H(13+q)<0.5){if(put(tx_,ty_,0.3,0.3,B_H2,0.18,0))rf(tx_,ty_,0.14,0.14,R_ROOF,0);}
      else put(tx_,ty_,0.5,0.22,B_COM,0.02,0);         // рынок под крышей
    }
  }
  if(two&&LOD>0)for(let q=0;q<3;q++){                // воздушные мосты
    const yb=y0+0.2+(D-0.4)*(q+0.5)/3;
    rf((x0+x1)/2,yb,0.34+t,0.04,B_H2,0);
  }
}
/* Аркология: ступенчатая пирамида на целый участок, сады на террасах. */
function genArco(x0,y0,x1,y1,H){
  const cx=(x0+x1)/2, cy=(y0+y1)/2, W=x1-x0-0.3, D=y1-y0-0.3;
  const lv=[[1,B_H1,0.06],[0.74,B_H2,0.16],[0.5,B_H3,0.3],[0.28,B_H3,0.44]];
  for(let q=0;q<lv.length;q++){
    const [f,st,sh]=lv[q];
    if(!put(cx,cy,W*f,D*f,st,sh,0))return;
    if(q<3&&LOD>0){                               // террасы с садами
      const g=(lv[q][0]-lv[q+1][0])*0.5;
      rf(cx,cy-D*(f-g)/2,W*f*0.92,D*g*0.6,R_GREEN,0);
      rf(cx,cy+D*(f-g)/2,W*f*0.92,D*g*0.6,R_GREEN,0);
    }
  }
  rf(cx,cy,W*0.12,D*0.12,R_ROOF,0);
  if(LOD>0)for(let q=0;q<4;q++)circ(cx+(q&1?1:-1)*W*0.08,cy+(q&2?1:-1)*D*0.08,0.045,R_PAD,false);
}
/* Кампус: двор-квадрат, корпуса вокруг, стадион, гаражи-этажерки. */
function genCampus(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0, v=Z.v;
  const cx=(x0+x1)/2+(H(1)-0.5)*W*0.2, cy=(y0+y1)/2+(H(2)-0.5)*D*0.2;
  const qa=W*(0.13+H(3)*0.07), qb=D*(0.12+H(4)*0.06);
  gnd2(cx-qa,cy-qb,cx+qa,cy+qb,D_GREEN);
  if(LOD>0){lnp([cx-qa,cy-qb,cx+qa,cy+qb],L_PATH); lnp([cx-qa,cy+qb,cx+qa,cy-qb],L_PATH);}
  const lab=v!=='uni';
  const n=lab?5:8;
  for(let q=0;q<n;q++){                              // корпуса кольцом вокруг двора
    const a=q/n*6.2832+H(5)*0.5, rx=qa+0.32+H(10+q)*0.25, ry=qb+0.28+H(20+q)*0.2;
    const bx=cx+Math.cos(a)*rx, by=cy+Math.sin(a)*ry;
    const bw=lab?0.5+H(30+q)*0.5:0.32+H(30+q)*0.3, bh=lab?0.3+H(40+q)*0.2:0.16+H(40+q)*0.12;
    const st=lab&&H(50+q)<0.4?B_IND:B_H1;
    if(put(bx,by,bw,bh,st,st===B_H1?0.06:0.02,0)&&st===B_H1)rf(bx,by,bw*0.6,bh*0.45,R_ROOF,0);
  }
  if(!lab){                                          // стадион и поля
    const sx=x0+0.75, sy=y1-0.62;
    gnd2(sx-0.55,sy-0.36,sx+0.55,sy+0.36,D_TRACK); gnd2(sx-0.45,sy-0.26,sx+0.45,sy+0.26,D_SPORT);
    gnd2(x1-1.3,y0+0.25,x1-0.3,y0+0.75,D_SPORT);
  }else if(H(6)<0.4){                               // купола опытных установок
    circ(x1-0.7,y1-0.7,0.3+H(7)*0.15,B_DOME,true);
  }
  put(x0+0.45,y0+0.4,0.5,0.3,B_IND,0.05,0);          // гараж-этажерка
  if(LOD>0){
    gnd2(x1-1.1,y1-0.45,x1-0.2,y1-0.15,D_LOT);
    for(let t=0;t<26;t++)circ(x0+0.2+H(100+t)*(W-0.4),y0+0.2+H(140+t)*(D-0.4),0.03+H(180+t)*0.025,T_TREE,true);
  }
  if(lab&&LOD>0)lnp([x0+0.08,y0+0.08,x1-0.08,y0+0.08,x1-0.08,y1-0.08,x0+0.08,y1-0.08,x0+0.08,y0+0.08],L_FENCE);
}
/* Заводы: площадки за сервисным проездом, цеха 60–180 м, резервуары,
   трубы, рельсовая ветка. */
function genInd(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0;
  const n=2+Math.floor(H(2)*2.4);
  const alongX=W>=D;
  for(let q=0;q<n;q++){
    let a0,a1,b0,b1;
    if(alongX){a0=x0+W*q/n+0.035; a1=x0+W*(q+1)/n-0.035; b0=y0; b1=y1;}
    else{a0=x0; a1=x1; b0=y0+D*q/n+0.035; b1=y0+D*(q+1)/n-0.035;}
    if(q&&LOD>0){if(alongX)ln(a0-0.035,y0,a0-0.035,y1,L_LANE); else ln(x0,b0-0.035,x1,b0-0.035,L_LANE);}
    const pw=a1-a0, ph=b1-b0, s=q*37;
    gnd2(a0+0.02,b0+0.02,a1-0.02,b1-0.02,D_PAVE);
    const mw=pw*(0.55+H(s+1)*0.3), mh=ph*(0.38+H(s+2)*0.3);
    const mx=a0+pw/2+(H(s+3)-0.5)*(pw-mw)*0.8, my=b0+ph*(0.3+H(s+4)*0.4);
    if(put(mx,my,mw,mh,B_IND,0.03,0)&&LOD>0)
      for(let r=1;r<4;r++)rf(mx,my-mh/2+mh*r/4,mw*0.96,0.008,R_ROOF,0);   // световые фонари
    const m2=1+Math.floor(H(s+5)*3);
    for(let r=0;r<m2;r++){
      const ww=0.18+H(s+10+r)*0.35, hh_=0.12+H(s+20+r)*0.22;
      put(a0+0.1+ww/2+H(s+30+r)*(pw-ww-0.2),my+(my<(b0+b1)/2?1:-1)*(mh/2+0.12+hh_/2+H(s+40+r)*0.1),ww,hh_,B_IND,0.02,0);
    }
    put(a0+0.12,b0+0.1,0.16,0.1,B_H1,0.04,0);           // контора
    const nt=Math.floor(H(s+50)*5);
    for(let r=0;r<nt;r++)circ(a1-0.12-r*0.17,b1-0.15,0.05+H(s+60+r)*0.03,B_TANK,true);
    if(H(s+70)<0.3){circ(a0+pw*0.8,b0+0.2,0.028,B_RUIN,true); if(LOD>0)circ(a0+pw*0.8,b0+0.2,0.012,R_LIGHT,false);}
    if(LOD>0&&H(s+80)<0.6)for(let r=0;r<6;r++)
      put(a0+0.2+r*0.05,b1-0.1,0.026,0.11,BCONT[Math.floor(H(s+90+r)*5)],0,0);  // фуры у ворот
  }
  if(LOD>0&&H(9)<0.35)ln(x0+0.02,y1-0.03,x1-0.02,y1-0.03,L_RAIL);
}
/* Распределительный центр: коробка 140×300–440 м, по обе длинные стороны
   дворы для фур глубиной 37–73 м (склады Инланд-Эмпайр), стоянки прицепов. */
function genLogi(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0, two=H(1)<0.35;
  const parts=two?[[y0,(y0+y1)/2-0.04],[(y0+y1)/2+0.04,y1]]:[[y0,y1]];
  for(const [b0,b1] of parts){
    const ph=b1-b0, bh=ph*(two?0.48:0.38), bw=W*(0.66+H(2+b0)*0.16);
    const cx=x0+W/2+(H(3+b0)-0.5)*(W-bw)*0.6, cy=(b0+b1)/2;
    gnd2(cx-bw/2-0.05,cy-bh/2-0.42,cx+bw/2+0.05,cy+bh/2+0.42,D_PAVE);
    if(!put(cx,cy,bw,bh,B_LOGI,0.04,0))continue;
    if(LOD>0){
      for(let r=1;r<6;r++)rf(cx-bw/2+bw*r/6,cy,0.01,bh*0.9,R_ROOF,0);       // световые полосы
      if(H(4+b0)<0.3)for(let r=0;r<4;r++)circ(cx-bw*0.3+r*bw*0.2,cy,0.045,R_PAD,false);  // площадки дронов
      for(const sd of [-1,1]){                     // прицепы вдоль края двора
        const yy=cy+sd*(bh/2+0.33), m=Math.floor(bw/0.05);
        for(let r=0;r<m;r+=1)if(H(20+r+sd*7)<0.7)put(cx-bw/2+0.03+r*0.05,yy,0.028,0.12,BCONT[Math.floor(H(60+r)*5)],0,0);
      }
    }
  }
  if(LOD>0)gnd2(x0+0.05,y0+0.05,x0+0.45,y1-0.05,D_LOT);
}
/* Мегафабрика: корпус чистых комнат 200×400 м (фабы TSMC — 100–160 тыс. м²),
   энергоблок с градирнями, газовый двор, гаражи. */
function genFab(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0;
  const bw=W*(0.58+H(1)*0.14), bh=D*(0.36+H(2)*0.1), cx=x0+0.25+bw/2, cy=y0+0.25+bh/2;
  if(put(cx,cy,bw,bh,B_LOGI,0.07,0)&&LOD>0){
    for(let r=0;r<4;r++)rf(cx,cy-bh*0.3+r*bh*0.2,bw*0.85,0.03,R_ROOF,0);   // оборудование на крыше
  }
  const ux=x1-0.55, uy=y0+0.5;
  put(ux,uy,0.6,0.36,B_IND,0.05,0);                 // энергоблок
  for(let r=0;r<5;r++)circ(ux-0.2+r*0.1,uy+0.36,0.045,B_TANK,true);
  for(let r=0;r<6;r++)circ(x0+0.3+r*0.09,y1-0.3,0.03,B_TANK,true);   // газовый двор
  put(cx+bw*0.2,y1-0.45,0.55,0.3,B_H1,0.05,0); put(cx-bw*0.25,y1-0.45,0.4,0.2,B_H1,0.04,0);
  if(LOD>0){gnd2(x1-1.0,y1-0.7,x1-0.2,y1-0.2,D_LOT);
    lnp([x0+0.06,y0+0.06,x1-0.06,y0+0.06,x1-0.06,y1-0.06,x0+0.06,y1-0.06,x0+0.06,y0+0.06],L_FENCE);}
}
/* Аэродром и авиазавод: полоса 45 м (через все участки ряда), рулёжка,
   перрон, ангары, самолёты, площадки дронов. */
function genHangar(x0,y0,x1,y1,H,Z){
  const D=y1-y0, ry=y0+D*0.27;
  for(let a=0;a<ZW;a++){                             // полоса во всю ширину участка, по кварталам
    const a0=gcx(Z.I*ZW+a), a1=gcx(Z.I*ZW+a+1);
    fw(EF,(a0+a1)/2,ry); if(okCell(FP[0],FP[1]))gnd(a0,ry-0.2,a1,ry+0.2,D_RUNW);
  }
  if(LOD>0){
    for(let x=Z.zx0+0.1;x<Z.zx1-0.15;x+=0.3)ln(x,ry,x+0.15,ry,L_MARK);   // осевая разметка
    ln(x0,ry+0.42,x1,ry+0.42,L_LANE);
  }
  gnd2(x0+0.05,ry+0.55,x1-0.05,y1-0.55,D_PAVE);
  const n=2+Math.floor(H(1)*3);
  for(let q=0;q<n;q++){
    const w=0.5+H(10+q)*0.45, h=0.42+H(20+q)*0.3;
    const hx=x0+0.3+w/2+(x1-x0-0.6-w)*(q+0.5)/n, hy=y1-0.3-h/2;
    if(put(hx,hy,w,h,B_IND,0.04,0)&&LOD>0)rf(hx,hy,w*0.94,0.012,R_ROOF,0);
  }
  if(LOD>0){
    const np=2+Math.floor(H(2)*4);
    for(let q=0;q<np;q++){                         // самолёты на перроне
      const px=x0+0.4+(x1-x0-0.8)*H(30+q), py=ry+0.85+H(40+q)*0.5;
      fw(EF,px,py); if(!okCell(FP[0],FP[1]))continue;
      rf(px,py,0.34,0.045,R_PLANE,0); rf(px+0.02,py,0.06,0.3,R_PLANE,0); rf(px-0.14,py,0.04,0.11,R_PLANE,0);
    }
    if(H(3)<0.5)for(let q=0;q<6;q++)circ(x1-0.3-q*0.14,ry+0.75,0.045,R_PAD,true);
  }
}
/* Нефтебаза: резервуары 35–70 м в обваловании (между ними не меньше
   диаметра), установки с колоннами, эстакады труб, факел. */
function genRefinery(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0, r=H(1);
  if(r<0.55)tankFarm(x0,y0,x1,y1,H,0);
  else if(r<0.85){tankFarm(x0,y0,x0+W*0.5,y1,H,0); process_(x0+W*0.5+0.05,y0,x1,y1,H);}
  else process_(x0,y0,x1,y1,H);
  if(LOD>0)for(let q=0;q<3;q++)ln(x0+0.05,y0+0.08+q*0.03,x1-0.05,y0+0.08+q*0.03,X_PIPE);
}
function tankFarm(x0,y0,x1,y1,H,s){
  const W=x1-x0, D=y1-y0, nx=W>2.5?2:1, ny=D>2.5?2:1;
  for(let a=0;a<nx;a++)for(let b=0;b<ny;b++){
    const a0=x0+W*a/nx+0.08, a1=x0+W*(a+1)/nx-0.08, b0=y0+D*b/ny+0.12, b1=y0+D*(b+1)/ny-0.08;
    gnd2(a0,b0,a1,b1,D_DIKE);
    const d=0.3+H(s+a*7+b*3)*0.3, sp=d*1.45;
    const cols=Math.max(1,Math.floor((a1-a0)/sp)), rows=Math.max(1,Math.min(2,Math.floor((b1-b0)/sp)));
    for(let i=0;i<cols;i++)for(let j=0;j<rows;j++){
      const tx_=a0+(a1-a0)*(i+0.5)/cols, ty_=b0+(b1-b0)*(j+0.5)/rows;
      if(circ(tx_,ty_,d/2,B_TANK,true)&&LOD>0)circ(tx_,ty_,d*0.36,R_ROOF,false);
    }
  }
}
function process_(x0,y0,x1,y1,H){
  const W=x1-x0, D=y1-y0;
  gnd2(x0+0.05,y0+0.1,x1-0.05,y1-0.05,D_PAVE);
  const nx=Math.max(2,Math.floor(W/0.22)), ny=Math.max(2,Math.floor(D/0.22));
  for(let i=0;i<nx;i++)for(let j=0;j<ny;j++){
    const q=i*31+j, cx=x0+W*(i+0.5)/nx, cy=y0+0.1+(D-0.15)*(j+0.5)/ny;
    const t=H(q+5);
    if(t<0.15)continue;
    if(t<0.45)circ(cx,cy,0.02+H(q+6)*0.03,B_TANK,true);
    else put(cx,cy,0.06+H(q+7)*0.1,0.05+H(q+8)*0.08,B_IND,0.015,0);
  }
  if(LOD>0)for(let j=1;j<ny;j++)ln(x0+0.05,y0+0.1+(D-0.15)*j/ny,x1-0.05,y0+0.1+(D-0.15)*j/ny,X_PIPE);
  circ(x1-0.15,y0+0.2,0.025,B_RUIN,true); circ(x1-0.15,y0+0.2,0.016,R_LIGHT,false);   // факел
}
/* Контейнерный терминал: причальная стенка с кранами у воды, кордон
   ≈100 м, штабели по 6 рядов контейнеров в ширину и ≈250 м в длину,
   проезды, рельсовый двор в тылу. На воде у причала — суда. */
function genPort(x0,y0,x1,y1,H,Z){
  const sd=Z.sea;
  let L0,L1,D0,D1;                                  // q — вдоль причала, d — от воды вглубь
  if(sd<0||sd>1){L0=y0;L1=y1;D0=sd===3?x1:x0;D1=sd===3?x0:x1;}else{L0=x0;L1=x1;D0=sd===1?y1:y0;D1=sd===1?y0:y1;}
  const alongX=!(sd<0||sd>1), dsgn=D1>D0?1:-1, depth=Math.abs(D1-D0);
  const P_=(q,d)=>alongX?[q,D0+dsgn*d]:[D0+dsgn*d,q];
  const R_=(q,d,lq,ld,st,sh)=>{const p=P_(q,d); return alongX?put(p[0],p[1],lq,ld,st,sh,0):put(p[0],p[1],ld,lq,st,sh,0);};
  const quay=sd>=0;
  if(quay){
    const a=P_(L0,0.02), b=P_(L1,0.95);
    gnd2(Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[0],b[0]),Math.max(a[1],b[1]),D_PAVE);
    for(let q=L0+0.35;q<L1-0.2;q+=0.5+H(Math.floor(q*7))*0.2){   // краны
      R_(q,0.3,0.07,0.32,B_IND,0.05);
      if(LOD>0){const p0=P_(q,0.3), p1=P_(q,-0.45); ln(p0[0],p0[1],p1[0],p1[1],X_BOOM);}
    }
    if(LOD>0&&H(1)<0.75){                           // судно у причала
      const sl=Math.min(L1-L0-0.4,2.4+H(2)*1.2), sq=L0+0.2+H(3)*(L1-L0-0.4-sl)+sl/2;
      const p=P_(sq,-0.25); const saved=Eland; Eland=false;
      if(alongX?put(p[0],p[1],sl,0.36,B_SHIP,0.04,0):put(p[0],p[1],0.36,sl,B_SHIP,0.04,0)){
        const m=Math.floor(sl/0.12);
        for(let r=1;r<m-1;r++){const pc=P_(sq-sl/2+r*0.12,-0.25);
          alongX?rf(pc[0],pc[1],0.1,0.26,BCONT[Math.floor(H(70+r)*5)],0):rf(pc[0],pc[1],0.26,0.1,BCONT[Math.floor(H(70+r)*5)],0);}
      }
      Eland=saved;
    }
  }
  const dStart=quay?1.1:0.15, dEnd=depth-(quay?0.55:0.15);
  for(let d=dStart;d<dEnd-0.2;d+=0.3){              // штабели
    const n=cut(L0+0.15,L1-0.15,1.6,2.4,H,Math.floor(d*31),LA);
    for(let q=0;q<n;q++){
      const c=LA[q*2], w=LA[q*2+1]-0.12;
      if(LOD===0){R_(c,d+0.11,w,0.22,BCONT[Math.floor(H(Math.floor(d*31)+q*5)*5)],0); continue;}
      const nb=3+Math.floor(H(Math.floor(d*17)+q)*4), bw=w/nb;
      for(let e=0;e<nb;e++)R_(c-w/2+bw*(e+0.5),d+0.11,bw-0.01,0.22,BCONT[Math.floor(H(Math.floor(d*13)+q*7+e)*5)],0);
    }
  }
  if(LOD>0)for(let r=0;r<5;r++){const a=P_(L0+0.1,depth-0.45+r*0.07), b=P_(L1-0.1,depth-0.45+r*0.07); ln(a[0],a[1],b[0],b[1],L_RAIL);}
}
/* Теплицы: стеклянные корпуса по 2–5 га, как в Вестланде; водоёмы,
   упаковочные цеха, вертикальные фермы. Вариант «купола» — биолаборатории. */
function genAgro(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0;
  if(Z.v==='dome'&&H(1)<0.6||Z.v==='mix'&&H(1)<0.22){
    const n=1+Math.floor(H(2)*2.5);
    for(let q=0;q<n;q++){
      const r=0.28+H(10+q)*0.2, cx=x0+r+0.1+(W-2*r-0.2)*H(20+q), cy=y0+r+0.1+(D-2*r-0.2)*H(30+q);
      if(circ(cx,cy,r,B_DOME,true)&&LOD>0)for(let e=0;e<6;e++){
        const a=e/6*3.1416; ln(cx-Math.cos(a)*r,cy-Math.sin(a)*r,cx+Math.cos(a)*r,cy+Math.sin(a)*r,L_MARK);}
    }
    put(x0+0.5,y1-0.35,0.6,0.25,B_H1,0.05,0);
    return;
  }
  const nx=W>3?3:2, ny=D>3?2:1;
  for(let a=0;a<nx;a++)for(let b=0;b<ny;b++){
    const a0=x0+W*a/nx+0.05, a1=x0+W*(a+1)/nx-0.05, b0=y0+D*b/ny+0.06, b1=y0+D*(b+1)/ny-0.06;
    const t=H(a*7+b*3+40);
    if(t<0.12){circ((a0+a1)/2,(b0+b1)/2,Math.min(a1-a0,b1-b0)*0.3,D_WATER,true); continue;}
    if(t<0.3){                                      // вертикальная ферма
      if(put((a0+a1)/2,(b0+b1)/2,0.3,0.3,B_VF,0.2,0))rf((a0+a1)/2,(b0+b1)/2,0.14,0.14,R_ROOF,0);
      put((a0+a1)/2,b1-0.2,a1-a0-0.2,0.18,B_IND,0.02,0);
      continue;
    }
    if(put((a0+a1)/2,(b0+b1)/2,a1-a0,b1-b0,B_GLASS,0,0)&&LOD>0){
      const m=Math.floor((a1-a0)/0.05);
      for(let e=1;e<m;e++)ln(a0+e*0.05,b0+0.02,a0+e*0.05,b1-0.02,L_MARK);
    }
  }
}
/* Фермы: поля с рядами посадок, усадьба, амбары, загоны откорма. */
function genFarm(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0, n=2+Math.floor(H(1)*3);
  for(let q=0;q<n;q++){
    const a0=x0+W*q/n+0.03, a1=x0+W*(q+1)/n-0.03, t=H(10+q);
    if(t<0.25){                                     // загоны и коровники
      gnd2(a0,y0+0.05,a1,y1-0.05,D_DIRT);
      for(let r=0;r<4;r++)put((a0+a1)/2,y0+0.4+r*(D-0.8)/3,a1-a0-0.2,0.16,B_IND,0.02,0);
      continue;
    }
    gnd2(a0,y0+0.05,a1,y1-0.05,t<0.6?D_CROP:G_FIELD);
    if(LOD>0)for(let x=a0+0.06;x<a1-0.03;x+=0.07)ln(x,y0+0.08,x,y1-0.08,L_PATH);
    if(LOD>0&&q<n-1)ln(a1+0.03,y0,a1+0.03,y1,L_PATH);
  }
  const fx=x0+0.35, fy=y0+0.35;
  put(fx,fy,0.13,0.1,B_H0,0,0); put(fx+0.25,fy,0.28,0.16,B_IND,0.02,0);
  circ(fx+0.2,fy+0.2,0.04,B_TANK,true); circ(fx+0.3,fy+0.2,0.04,B_TANK,true);
}
/* Свалка: отвалы, сортировка, лачуги мусорщиков. */
function genGarbage(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0, n=3+Math.floor(H(1)*4);
  for(let q=0;q<n;q++){
    const mx=x0+0.4+H(10+q)*(W-0.8), my=y0+0.4+H(20+q)*(D-0.8), rr=0.35+H(30+q)*0.55;
    const pts=[];
    for(let a=0;a<10;a++){const th=a/10*6.2832, rq=rr*(0.6+H(40+q*11+a)*0.6); pts.push(mx+Math.cos(th)*rq,my+Math.sin(th)*rq*0.8);}
    fw(EF,mx,my); if(okCell(FP[0],FP[1]))lnp(pts,D_MOUND);
  }
  if(H(2)<0.5)put(x0+0.5,y1-0.4,0.6,0.3,B_IND,0.02,0);
  if(LOD>0){
    lnp([x0,y0+D*0.5,x0+W*0.4,y0+D*(0.3+H(3)*0.4),x1,y0+D*0.6],L_LANE);
    if(H(4)<0.4)shacks(x0+W*0.6,y0+D*0.2,x0+W*0.9,y0+D*0.45,H,50);
  }
}
function shacks(x0,y0,x1,y1,H,s){
  const n=10+Math.floor(H(s)*20);
  for(let q=0;q<n;q++)put(x0+H(s+1+q)*(x1-x0),y0+H(s+40+q)*(y1-y0),0.03+H(s+80+q)*0.04,0.03+H(s+120+q)*0.03,
    H(s+160+q)<0.2?B_TARP:B_SHACK,0,(H(s+200+q)-0.5)*1.2);
}
/* Пустошь: пыль, кустарник, редкие лачуги и колеи. */
function genWaste(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0;
  gnd2(x0+W*0.1,y0+D*0.2,x0+W*0.55,y0+D*0.6,D_DIRT);
  if(LOD>0){
    lnp([x0,y0+D*(0.2+H(1)*0.6),x0+W*0.5,y0+D*H(2),x1,y0+D*(0.2+H(3)*0.6)],L_PATH);
    for(let q=0;q<30;q++)circ(x0+H(10+q)*W,y0+H(50+q)*D,0.02+H(90+q)*0.03,T_SCRUB,true);
  }
  if(H(4)<0.5)shacks(x0+W*0.3,y0+D*0.3,x0+W*0.5,y0+D*0.5,H,200);
}
/* Лагерь беженцев и палаточные улицы: ряды палаток кварталами по 30 м. */
function genCamp(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0;
  for(let y=y0+0.12;y<y1-0.12;y+=0.32){
    if(LOD>0)ln(x0+0.05,y-0.04,x1-0.05,y-0.04,L_WALK);
    if(LOD<2){const n=cut(x0+0.08,x1-0.08,0.3,0.7,H,Math.floor(y*13),LA);
      for(let q=0;q<n;q++)put(LA[q*2],y+0.1,LA[q*2+1]-0.06,0.18,H(Math.floor(y*7)+q)<0.6?B_TARP:B_SHACK,0,0); continue;}
    for(let x=x0+0.08;x<x1-0.08;x+=0.045)for(let r=0;r<4;r++){
      const s=Math.floor(x*97+y*13+r);
      if(H(s)<0.12)continue;
      put(x,y+0.03+r*0.045,0.032,0.032,H(s+1)<0.6?B_TARP:B_SHACK,0,(H(s+2)-0.5)*0.3);
    }
  }
  circ(x0+0.2,y0+0.2,0.06,B_TANK,true);
}
/* Трейлеры и контейнерные модули: ряды по обе стороны проездов. */
function genTrailer(x0,y0,x1,y1,H,Z){
  for(let y=y0+0.2;y<y1-0.15;y+=0.38){
    if(LOD>0)ln(x0+0.05,y,x1-0.05,y,L_LANE);
    if(LOD<2){const n=cut(x0+0.1,x1-0.1,0.4,0.9,H,Math.floor(y*11),LA);
      for(let q=0;q<n;q++){put(LA[q*2],y-0.09,LA[q*2+1]-0.05,0.12,B_H0,0,0); put(LA[q*2],y+0.09,LA[q*2+1]-0.05,0.12,B_H0,0,0);}
      continue;}
    for(let x=x0+0.1;x<x1-0.1;x+=0.075)for(const sd of [-1,1]){
      const s=Math.floor(x*131+y*17+sd);
      if(H(s)<0.1)continue;
      put(x,y+sd*0.1,0.045,0.13,H(s+1)<0.25?BCONT[Math.floor(H(s+2)*5)]:B_H0,0,0);
    }
  }
}
/* Военная база: казармы рядами, плац, автопарк, вертолётные площадки, периметр. */
function genBase(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0;
  gnd2(x0+W*0.35,y0+D*0.35,x0+W*0.65,y0+D*0.6,D_PAVE);
  for(let r=0;r<4;r++)for(let q=0;q<2;q++)
    put(x0+0.55+q*(W*0.5),y0+0.3+r*0.22,0.62,0.1,B_IND,0.02,0);
  for(let r=0;r<3;r++)for(let q=0;q<10;q++)
    if(LOD>0)put(x1-1.2+q*0.09,y1-0.6+r*0.16,0.05,0.12,B_C4,0,0);
  for(let q=0;q<4;q++){circ(x0+0.4+q*0.35,y1-0.35,0.08,D_PAVE,true); if(LOD>0)circ(x0+0.4+q*0.35,y1-0.35,0.05,R_PAD,false);}
  put(x1-0.6,y0+0.45,0.7,0.45,B_IND,0.04,0);
  if(LOD>0)lnp([x0+0.05,y0+0.05,x1-0.05,y0+0.05,x1-0.05,y1-0.05,x0+0.05,y1-0.05,x0+0.05,y0+0.05],L_FENCE);
}
/* Стройка: котлованы, каркасы, башенные краны. */
function genSite(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0;
  for(let q=0;q<3;q++){
    const a0=x0+0.2+q*W/3, b0=y0+0.3+H(q)*D*0.3;
    gnd2(a0,b0,a0+W/3-0.4,b0+D*0.35,D_DIRT);
    if(H(q+5)<0.6)put(a0+(W/3-0.4)/2,b0+D*0.17,W/3-0.6,D*0.2,B_RUIN,0.06,0);
    if(LOD>0){const cx=a0+0.1, cy=b0+0.1; ln(cx-0.35,cy,cx+0.35,cy,X_CRANE); ln(cx,cy-0.06,cx,cy+0.06,X_CRANE);}
  }
  shacks(x0+0.2,y1-0.5,x1-0.2,y1-0.2,H,90);
}
/* Парк: дорожки, рощи, пруд, спортивные поля, павильон. */
function genPark(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0;
  if(LOD>0){
    for(let q=0;q<3;q++){                             // плавные дорожки через парк
      const ya=y0+D*(0.15+H(q)*0.7), yb=y0+D*(0.15+H(q+3)*0.7), A=D*(0.06+H(q+6)*0.1), ph=H(q+9)*6.28, pts=[];
      for(let x=x0;x<=x1+0.001;x+=0.15){const t=(x-x0)/W; pts.push(x,ya+(yb-ya)*t+A*Math.sin(t*7+ph));}
      lnp(pts,L_PATH);
    }
    const nc=6+Math.floor(H(20)*8);
    for(let c=0;c<nc;c++){
      const cx=x0+0.2+H(30+c)*(W-0.4), cy=y0+0.2+H(50+c)*(D-0.4), m=5+Math.floor(H(70+c)*9);
      for(let t=0;t<m;t++)circ(cx+(H(90+c*13+t)-0.5)*0.45,cy+(H(200+c*13+t)-0.5)*0.4,0.03+H(300+c*13+t)*0.035,T_TREE,true);
    }
  }else for(let c=0;c<5;c++)circ(x0+0.3+H(30+c)*(W-0.6),y0+0.3+H(50+c)*(D-0.6),0.25,T_TREE,true);
  if(H(1)<0.22){
    const px=x0+W*(0.3+H(2)*0.4), py=y0+D*(0.3+H(3)*0.4), rr=0.25+H(4)*0.3, pts=[];
    for(let a=0;a<12;a++){const th=a/12*6.2832, q=rr*(0.7+H(10+a)*0.5); pts.push(px+Math.cos(th)*q,py+Math.sin(th)*q*0.7);}
    fw(EF,px,py); if(okCell(FP[0],FP[1]))lnp(pts,D_WATER);
  }
  if(H(5)<0.4)gnd2(x1-1.0,y1-0.7,x1-0.3,y1-0.25,D_SPORT);
  put(x0+W*0.5,y0+D*0.5,0.12,0.08,B_H0,0,0);
}
/* Особняки на холмах: извилистые проезды, участки по 0,3–1,6 га
   (Холмби-Хиллз — 2–4 акра), дом 30–50 м с крылом, бассейн, корт,
   своя посадочная площадка, деревья вокруг. */
function genEstate(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0, nl=1+Math.floor(H(9)*2.6);
  for(let l=0;l<nl;l++){
    const yc=y0+D*(l+0.5)/nl+(H(11+l)-0.5)*D*0.12;
    const A=0.12+H(1+l)*0.34, wl=1.8+H(3+l)*2.6, ph=H(5+l)*6.28;
    const yf=x=>yc+A*Math.sin((x-x0)/wl*6.2832+ph);
    const dead=H(13+l)<0.4, xe=dead?x0+W*(0.55+H(15+l)*0.3):x1;   // частный проезд-тупик
    const fromL=H(17+l)<0.5;
    const xa=dead&&!fromL?x0+W-(xe-x0):x0, xb=dead&&!fromL?x1:xe;
    const pts=[]; for(let x=xa;x<=xb+0.001;x+=0.18)pts.push(x,yf(x));
    lnp(pts,L_LANE);
    if(dead)circ(fromL?xb:xa,yf(fromL?xb:xa),0.09,D_PAVE,true);
    if(LOD>0)for(let x=xa+0.1;x<xb-0.05;x+=0.17){                 // аллея вдоль проезда
      const y=yf(x), sd=(Math.floor((x-x0)/0.17)&1)?1:-1;
      circ(x,y+sd*(0.07+H(Math.floor(x*53))*0.03),0.022+H(Math.floor(x*71))*0.016,T_TREE,true);
    }
    let s_=xa+0.45+H(7+l)*0.3, q=0;
    while(s_<xb-0.35&&q<12){
      const side=(q&1)?1:-1, y=yf(s_), dy=(yf(s_+0.05)-yf(s_-0.05))/0.1, ang=Math.atan(dy);
      const nx=-Math.sin(ang)*side, ny=Math.cos(ang)*side, off=0.34+H(20+l*31+q)*0.14;
      const hx=s_+nx*off, hy=y+ny*off, b=l*131+q*7;
      const hw=0.26+H(b+40)*0.16, hd=0.17+H(b+41)*0.1;
      const big=H(b+42)<0.35;
      if(put(hx,hy,hw,hd,big?B_H1:B_H0,big?0.03:0,ang)){
        if(H(b+43)<0.6)put(hx+Math.cos(ang)*hw*0.42+nx*hd*0.4,hy+Math.sin(ang)*hw*0.42+ny*hd*0.4,hw*0.4,hd*0.7,B_H0,0,ang);
        if(LOD>0){
          ln(s_,y,s_+nx*(off-hd/2),y+ny*(off-hd/2),L_PATH);              // подъездная дорожка
          put(hx+nx*(hd/2+0.08),hy+ny*(hd/2+0.08),0.09+H(b+44)*0.05,0.045,T_POOL,0,ang);
          if(H(b+45)<0.18)put(hx-Math.cos(ang)*hw*0.7+nx*0.1,hy-Math.sin(ang)*hw*0.7+ny*0.1,0.18,0.1,D_SPORT,0,ang);
          if(H(b+46)<0.22)circ(hx+Math.cos(ang)*hw*0.9,hy+Math.sin(ang)*hw*0.9,0.05,R_PAD,true);
          const nt=12+Math.floor(H(b+47)*12);
          for(let t=0;t<nt;t++){const a_=H(b+50+t)*6.28, rr=0.22+H(b+70+t)*0.22;
            circ(hx+Math.cos(a_)*rr,hy+Math.sin(a_)*rr*0.9,0.025+H(b+90+t)*0.03,T_TREE,true);}
        }
      }
      s_+=0.7+H(30+l*31+q)*0.35; q++;
    }
  }
}
/* Пригород средней руки: хребет-проезд и тупики с круглым разворотом,
   дома по 15–20 м по фасаду; вдоль внешних улиц — шумозащитная полоса зелени. */
function genLoop(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0, ym=(y0+y1)/2+(H(1)-0.5)*0.3;
  const yf=x=>ym+0.1*Math.sin((x-x0)/W*6.2832*(0.6+H(2)*0.6)+H(3)*6);
  const sp=[]; for(let x=x0;x<=x1+0.001;x+=0.25)sp.push(x,yf(x));
  lnp(sp,L_LANE);
  gnd2(x0,y0,x1,y0+0.1,D_GREEN); gnd2(x0,y1-0.1,x1,y1,D_GREEN);
  const lw=0.16+H(4)*0.04;
  for(let s=x0+0.55;s<x1-0.45;s+=0.9+H(Math.floor(s*10))*0.2){
    for(const dir of [-1,1]){
      const y0s=yf(s), yE=dir<0?y0+0.42:y1-0.42, len=Math.abs(yE-y0s);
      if(len<0.4)continue;
      ln(s,y0s,s,yE,L_LANE);
      circ(s,yE,0.1,D_PAVE,true);
      if(LOD===0){
        for(let t=0.15;t<len-0.2;t+=0.42){const e=Math.min(len-0.15,t+0.34);
          put(s-0.16,y0s+dir*(t+e)/2,0.12,e-t,B_H0,0,0); put(s+0.16,y0s+dir*(t+e)/2,0.12,e-t,B_H0,0,0);}
        continue;}
      for(let t=0.15;t<len-0.15;t+=lw)for(const sd of [-1,1]){
        const k_=Math.floor(s*53+t*91+sd*7+dir*3);
        if(H(k_)<0.05)continue;
        const y=y0s+dir*t, hw=0.11+H(k_+1)*0.03, hd=0.1+H(k_+2)*0.03;
        if(!put(s+sd*(0.075+0.05+hw/2),y,hw,hd,B_H0,0,0))continue;
        if(H(k_+3)<0.25)put(s+sd*(0.24+hw/2),y,0.06,0.035,T_POOL,0,0);
        if(LOD===2&&H(k_+4)<0.5)circ(s+sd*(0.3+hw/2),y+0.04,0.025,T_TREE,true);
      }
      for(let e=0;e<4;e++){                        // дома вокруг разворота
        const a=(e-1.5)*0.7+(dir<0?-1.5708:1.5708);
        put(s+Math.cos(a)*0.24,yE+Math.sin(a)*0.24,0.12,0.11,B_H0,0,a);
      }
    }
  }
}
/* Понтоны: платформы рядами, протоки между ними, мостки.
   slum — лачуги на сваях, built — кварталы и башни (Нью Пацифик),
   mega — мегаблоки почти в море (Окснард), yacht — яхтенная марина,
   oil — нефтяные острова (как THUMS в гавани Лонг-Бич). */
function genPontoon(x0,y0,x1,y1,H,Z){
  const v=Z.v, W=x1-x0, D=y1-y0;
  if(v==='yacht'){
    for(let x=x0+0.3;x<x1-0.2;x+=0.42){
      ln(x,y0+0.1,x,y1-0.1,L_WALK);
      if(LOD>0)for(let y=y0+0.2;y<y1-0.2;y+=0.07)for(const sd of [-1,1])
        if(H(Math.floor(x*31+y*97+sd))<0.6)put(x+sd*0.07,y,0.1,0.035,B_TANK,0,0);
    }
    return;
  }
  if(v==='oil'){
    const n=1+Math.floor(H(1)*2);
    for(let q=0;q<n;q++){
      const cx=x0+W*(q+0.5)/n, cy=y0+D*(0.3+H(2+q)*0.4);
      put(cx,cy,0.7,0.5,G_DECK,0,0);
      for(let r=0;r<4;r++)put(cx-0.22+r*0.15,cy-0.1,0.07,0.07,B_IND,0.06,0);
      circ(cx+0.2,cy+0.12,0.06,B_TANK,false); circ(cx+0.25,cy-0.18,0.015,R_LIGHT,false);
    }
    return;
  }
  const pd=v==='mega'?0.95:v==='built'?0.52:0.34, gap=v==='slum'?0.1:0.14;
  const pl=v==='mega'?[1.6,2.4]:v==='built'?[1.0,1.8]:[0.6,1.4];
  for(let y=y0+0.05;y<y1-pd*0.6;y+=pd+gap){
    const n=cut(x0+0.05,x1-0.05,pl[0],pl[1],H,Math.floor(y*37),LB);
    const L=LB.slice(0,n*2);
    for(let q=0;q<n;q++){
      const c=L[q*2], w=L[q*2+1]-0.1, cy=y+pd/2;
      if(!put(c,cy,w,pd,D_DECK,0,0))continue;
      const a0=c-w/2+0.03, a1=c+w/2-0.03, b0=y+0.03, b1=y+pd-0.03;
      if(LOD===0&&v!=='mega'){
        const m=cut(a0,a1,0.25,0.5,H,Math.floor(c*13+y*7),LC);
        for(let e=0;e<m;e++)put(LC[e*2],cy,LC[e*2+1]-0.04,pd*0.62,v==='slum'?B_SHACK:B_H1,v==='slum'?0:0.04,0);
        continue;
      }
      if(v==='slum')genShanty(a0,b0,a1,b1,mk(Math.floor(c*31),Math.floor(y*17)));
      else if(v==='built')genApts(a0,b0,a1,b1,mk(Math.floor(c*31),Math.floor(y*17)));
      else{const t=0.24; put(c,b0+t/2,a1-a0,t,B_H3,0.3,0); put(c,b1-t/2,a1-a0,t,B_H3,0.3,0);
        put(a0+t/2,cy,t,b1-b0-2*t,B_H3,0.3,0); put(a1-t/2,cy,t,b1-b0-2*t,B_H3,0.3,0);}
      if(LOD>0&&q<n-1)ln(c+w/2,cy,c+w/2+0.1,cy,L_WALK);
    }
    if(LOD>0)ln((x0+x1)/2,y+pd,(x0+x1)/2,y+pd+gap,L_WALK);
  }
}
/* Аквафермы: садки рядами, плоты-ярусы водорослей, служебная платформа. */
function genAqua(x0,y0,x1,y1,H,Z){
  const W=x1-x0, D=y1-y0;
  if(H(1)<0.5){
    for(let x=x0+0.2;x<x1-0.1;x+=0.3)for(let y=y0+0.2;y<y1-0.1;y+=0.3)
      if(H(Math.floor(x*31+y*7))<0.85)circ(x,y,0.1,T_PEN,true);
  }else{
    for(let y=y0+0.1;y<y1-0.05;y+=0.12)put((x0+x1)/2,y,W-0.3,0.025,B_RAFT,0,0);
  }
  put(x0+0.4,y0+0.35,0.5,0.3,G_DECK,0,0); put(x0+0.4,y0+0.35,0.3,0.15,B_IND,0.03,0);
}

const GEN={cbd:(a,b,c,d,H)=>genHigh(a,b,c,d,H,1),tower:(a,b,c,d,H)=>genHigh(a,b,c,d,H,0),mid:genMid,dense:genApts,
  town:genTown,villa:(a,b,c,d,H)=>genHouses(a,b,c,d,H,HOUSE.rich),burb:(a,b,c,d,H)=>genHouses(a,b,c,d,H,HOUSE.poor),
  shanty:genShanty,ruin:(a,b,c,d,H)=>genHouses(a,b,c,d,H,HOUSE.ruin),
  estate:genEstate,loop:genLoop,complex:genComplex,mega:genMega,arco:genArco,campus:genCampus,park:genPark,
  ind:genInd,logi:genLogi,fab:genFab,hangar:genHangar,refinery:genRefinery,port:genPort,agro:genAgro,farm:genFarm,
  garbage:genGarbage,waste:genWaste,camp:genCamp,trailer:genTrailer,base:genBase,site:genSite,
  pontoon:genPontoon,aqua:genAqua,oilrig:genPontoon,pier:genPort};
const GENI=FABS.map(n=>GEN[n]);
/* Жилые типы, у которых вдоль настоящего проспекта встаёт торговая полоса. */
const STRIPI=FABS.map(n=>n==='burb'||n==='villa'||n==='town'||n==='dense');
const PARKP={villa:0.16,town:0.1,burb:0.05,dense:0.08,mid:0.06};
const SCHOOLP={villa:0.12,town:0.2,burb:0.22,dense:0.18,mid:0.08};

/* ── один участок ─────────────────────────────────────────────────
   Два прохода: сначала земля всех участков в кадре, потом здания —
   от центра экрана к краям. Если фигур слишком много, без домов
   останутся дальние участки за краем, а не нижняя половина экрана. */
const ZI={I:0,J:0,v:'',sea:-1,avT:false,avB:false,avL:false,avR:false,zx0:0,zx1:0};
const ZQ=[];
function zoneGround(F,f,I,J,detail,box,cx0,cy0){
  const i0=I*ZW, j0=J*ZH;
  const zx0=gcx(i0), zx1=gcx(i0+ZW), zy0=gcy(j0), zy1=gcy(j0+ZH);
  fw(F,(zx0+zx1)/2,(zy0+zy1)/2);
  const zcx=FP[0], zcy=FP[1];
  if(zcx<box[0]-4||zcx>box[2]+4||zcy<box[1]-4||zcy>box[3]+4)return;
  let mask=0;
  for(let a=0;a<ZW;a++)for(let b=0;b<ZH;b++){
    fw(F,(gcx(i0+a)+gcx(i0+a+1))/2,(gcy(j0+b)+gcy(j0+b+1))/2);
    if(frameAt(FP[0],FP[1])===f&&!(OSR2&&(FP[0]-OSX)**2+(FP[1]-OSY)**2<OSR2))mask|=1<<(a*ZH+b);
  }
  if(!mask)return;
  const z=zoneUse(f,I,J), name=FABS[z], fine=FINE[z], gst=FGR[z];
  const zH=mk(I*7919+f*104729,J*6271+f*31);
  let pk=-1, sp=-1;                                  // сквер и школа среди кварталов
  if(fine){
    if(zH(1)<(PARKP[name]||0))pk=Math.floor(zH(2)*ZW*ZH);
    if(zH(3)<(SCHOOLP[name]||0))sp=Math.floor(zH(4)*ZW*ZH);
  }
  /* земля: по кварталам; у цельного участка внутренних улиц нет */
  for(let a=0;a<ZW;a++)for(let b=0;b<ZH;b++){
    if(!(mask&(1<<(a*ZH+b))))continue;
    const i=i0+a, j=j0+b;
    const x0=gcx(i), x1=gcx(i+1), y0=gcy(j), y1=gcy(j+1);
    const il=(fine||a===0)?(i%AVX===0?SWA:SWL)/2:0, ir=(fine||a===ZW-1)?((i+1)%AVX===0?SWA:SWL)/2:0;
    const it=(fine||b===0)?(j%AVY===0?SWA:SWL)/2:0, ib=(fine||b===ZH-1)?((j+1)%AVY===0?SWA:SWL)/2:0;
    if(gst!==undefined&&!(FOWN[z]&&detail))gnd(x0+il,y0+it,x1-ir,y1-ib,a*ZH+b===pk?G_PARK:gst);
  }
  if(detail)ZQ.push({F,f,I,J,mask,z,pk,sp,d:(zcx-cx0)*(zcx-cx0)+(zcy-cy0)*(zcy-cy0)});
}
function zoneDetail(q){
  const {F,f,I,J,mask,z,pk,sp}=q, name=FABS[z], i0=I*ZW, j0=J*ZH;
  EF=F; Ef=f; EP=DP[F.did]; Eland=!FSEA[z];
  const zH=mk(I*7919+f*104729,J*6271+f*31);
  if(FINE[z]){
    for(let a=0;a<ZW&&BUD>0;a++)for(let b=0;b<ZH&&BUD>0;b++){
      if(!(mask&(1<<(a*ZH+b))))continue;
      const i=i0+a, j=j0+b, n=a*ZH+b;
      const bx0=gcx(i)+(i%AVX===0?SWA:SWL)/2, bx1=gcx(i+1)-((i+1)%AVX===0?SWA:SWL)/2;
      const by0=gcy(j)+(j%AVY===0?SWA:SWL)/2, by1=gcy(j+1)-((j+1)%AVY===0?SWA:SWL)/2;
      if(bx1-bx0<0.1||by1-by0<0.1)continue;
      const H=mk(i*7+f*131,j*13+f*17);
      fw(F,(bx0+bx1)/2,(by0+by1)/2);
      const wx=FP[0], wy=FP[1];
      Erl=roadsNear(wx-1.4,wy-1.4,wx+1.4,wy+1.4);
      if(n===pk){genPocketPark(bx0,by0,bx1,by1,H); continue;}
      if(n===sp){genSchool(bx0,by0,bx1,by1,H); continue;}
      if(STRIPI[z]){                                 // торговая полоса у настоящего проспекта
        const a_=arterialNear(wx,wy,0.75);
        if(a_){
          const lv=-a_[0]*F.sa+a_[1]*F.ca;           // проспект выше или ниже квартала (в осях кадра)
          genStrip(bx0,by0,bx1,by1,H,lv>0?1:0,GENI[z]);
          continue;
        }
      }
      SUPER=name==='cbd'?(zH(9)<0.5?0.4:0.18):0.12;
      GENI[z](bx0,by0,bx1,by1,H);
    }
    return;
  }
  /* цельный участок: генератор на весь прямоугольник */
  const zx0=gcx(i0), zx1=gcx(i0+ZW), zy0=gcy(j0), zy1=gcy(j0+ZH);
  const avL=i0%AVX===0, avR=(i0+ZW)%AVX===0, avT=j0%AVY===0, avB=(j0+ZH)%AVY===0;
  const x0=zx0+(avL?SWA:SWL)/2, x1=zx1-(avR?SWA:SWL)/2, y0=zy0+(avT?SWA:SWL)/2, y1=zy1-(avB?SWA:SWL)/2;
  fw(F,(zx0+zx1)/2,(zy0+zy1)/2);
  Erl=roadsNear(FP[0]-3.6,FP[1]-3.6,FP[0]+3.6,FP[1]+3.6);
  ZI.I=I; ZI.J=J; ZI.avT=avT; ZI.avB=avB; ZI.avL=avL; ZI.avR=avR; ZI.zx0=zx0; ZI.zx1=zx1;
  const vv=PVAR[name];
  ZI.v=name==='pontoon'||name==='oilrig'?(name==='oilrig'?'oil':(PG[F.did]||PGDEF).pv)
      :vv?(vv[F.did]||(name==='complex'?(zH(5)<0.25?'mega':zH(5)<0.45?'slabs':'towers'):'')):'';
  if(name==='campus'&&!ZI.v)ZI.v=zH(6)<0.5?'lab':'corp';
  ZI.sea=name==='port'||name==='pier'?seaSide(F,zx0,zy0,zx1,zy1):-1;
  GENI[z](x0,y0,x1,y1,zH,ZI);
}

/* ── улицы ──────────────────────────────────────────────────────────
   Линия рисуется целиком от края кадра до края, но только там, где она
   нужна: внутри завода, комплекса или парка улиц нет, между двумя
   соседними цехами одного хозяйства — тоже. Улица не идёт по морю
   (кроме проспектов — это дамбы) и не дублирует настоящий проспект,
   который лежит рядом и параллельно. */
const SPX=[], SPY=[], SPT=[], SOK=[], IV=[];
function keepIv(f,idx,vert,av,t0,t1,mz){
  IV.length=0;
  const Z=vert?ZW:ZH, P2=vert?ZH:ZW, g=vert?gcy:gcx, per=(vert?BLY:BLX)*P2;
  const I=Math.floor(idx/Z), isB=idx%Z===0;
  let open=null;
  for(let K=Math.floor(t0/per)-1;K<=Math.ceil(t1/per)+1;K++){
    let keep;
    if(av)keep=true;
    else if(isB){
      const zA=vert?zoneUse(f,I-1,K):zoneUse(f,K,I-1), zB=vert?zoneUse(f,I,K):zoneUse(f,K,I);
      keep=!(zA===zB&&MERGE[zA])&&!(FSEA[zA]&&FSEA[zB]);
    }else{
      const zz=vert?zoneUse(f,I,K):zoneUse(f,K,I);
      keep=FINE[zz]&&!FSEA[zz];
    }
    const a=g(K*P2), b=g(K*P2+P2);
    if(keep){if(open===null)open=a;}
    else if(open!==null){IV.push(open,a); open=null;}
    if(K===Math.ceil(t1/per)+1&&open!==null)IV.push(open,b);
  }
  return IV;
}
function dupArterial(X,Y,dx,dy){
  const a=roadsAt(X,Y); if(!a)return false;
  for(const s of a){
    const ex=s[2]-s[0], ey=s[3]-s[1], L=Math.sqrt(ex*ex+ey*ey); if(L<1e-6)continue;
    if(Math.abs(ex*dy-ey*dx)/L>0.2)continue;          // не параллельна
    let t=((X-s[0])*ex+(Y-s[1])*ey)/(L*L); t=t<0?0:t>1?1:t;
    const px=s[0]+ex*t-X, py=s[1]+ey*t-Y;
    if(px*px+py*py<0.13)return true;                  // ближе 40 м
  }
  return false;
}
function lineRun(p,F,f,fixed,vert,a0,a1,st,minLen,av,chkDup){
  SPX.length=0; SPY.length=0; SPT.length=0; SOK.length=0;
  const at=t=>{ if(vert)fw(F,fixed,t); else fw(F,t,fixed); };
  const good=t=>{ at(t); const v=fcell(FP[0],FP[1]); return (v&127)===f&&(av||!(v&128)); };
  const dx=vert?-F.sa:F.ca, dy=vert?F.ca:F.sa;
  for(let t=a0;t<=a1+1e-6;t+=st){
    at(t);
    SPX.push(FP[0]); SPY.push(FP[1]); SPT.push(t);
    const v=fcell(FP[0],FP[1]);
    let ok=(v&127)===f?1:0;
    if(ok&&!av&&(v&128))ok=-1;                        // по морю — только дамбы-проспекты
    if(ok&&(FP[0]-OSX)*(FP[0]-OSX)+(FP[1]-OSY)*(FP[1]-OSY)<OSR2)ok=-1;   // палуба космодрома
    if(ok===1&&chkDup&&dupArterial(FP[0],FP[1],dx,dy))ok=-1;
    SOK.push(ok);
  }
  const n=SOK.length;
  for(let i=1;i<n-1;i++){                            // перешагиваем провалы растра в шаг-два
    if(SOK[i]!==0||SOK[i-1]!==1)continue;
    for(let g=1;g<=2&&i+g<n;g++)if(SOK[i+g]===1){for(let q=0;q<g;q++)SOK[i+q]=1; break;}
  }
  let i=0;
  while(i<n){
    if(SOK[i]!==1){i++;continue;}
    let j=i; while(j+1<n&&SOK[j+1]===1)j++;
    let t0=SPT[i], t1=SPT[j];
    if(i>0){let a=SPT[i], b=SPT[i-1];
      for(let it=0;it<3;it++){const m=(a+b)/2; if(good(m))a=m; else b=m;} t0=a;}
    if(j<n-1){let a=SPT[j], b=SPT[j+1];
      for(let it=0;it<3;it++){const m=(a+b)/2; if(good(m))a=m; else b=m;} t1=a;}
    if(t1-t0>=minLen){
      at(t0); p.moveTo(FP[0],FP[1]);
      for(let q=i;q<=j;q++)p.lineTo(SPX[q],SPY[q]);
      at(t1); p.lineTo(FP[0],FP[1]);
    }
    i=j+1;
  }
}
function localBox(F,box,pad){
  let u0=1e9,v0=1e9,u1=-1e9,v1=-1e9;
  for(let q=0;q<4;q++){
    const x=q&1?box[2]:box[0], y=q&2?box[3]:box[1];
    const u=x*F.ca+y*F.sa, v=-x*F.sa+y*F.ca;
    if(u<u0)u0=u; if(u>u1)u1=u; if(v<v0)v0=v; if(v>v1)v1=v;
  }
  const p=Math.max(F.ax,F.ay)+pad;
  return [u0-p,v0-p,u1+p,v1+p];
}
function streetPass(fs,str,avn,mz,box){
  const chk=k>=4&&ridxDone;
  for(const f of fs){
    const F=FR[f];
    const [fx0,fy0,fx1,fy1]=localBox(F,box,BLX);
    const sx=BLX*mz, sy=BLY*mz;
    const stX=(F.ax||F.ay)?sy*0.5:sy, stY=(F.ax||F.ay)?sx*0.5:sx;
    const minL=Math.max(1.0,sy*1.2);
    let i0=Math.floor(fx0/BLX); i0-=((i0%mz)+mz)%mz;
    let j0=Math.floor(fy0/BLY); j0-=((j0%mz)+mz)%mz;
    for(let i=i0;gcx(i)<=fx1;i+=mz){
      const av=i%(AVX*mz)===0, iv=keepIv(f,i,true,av,fy0,fy1,mz);
      for(let q=0;q<iv.length;q+=2){
        const a=Math.max(fy0,iv[q]), b=Math.min(fy1,iv[q+1]);
        if(b-a>0.2)lineRun(av?avn:str,F,f,gcx(i),true,a,b,stX,minL,av,chk&&!av);
      }
    }
    for(let j=j0;gcy(j)<=fy1;j+=mz){
      const av=j%(AVY*mz)===0, iv=keepIv(f,j,false,av,fx0,fx1,mz);
      for(let q=0;q<iv.length;q+=2){
        const a=Math.max(fx0,iv[q]), b=Math.min(fx1,iv[q+1]);
        if(b-a>0.2)lineRun(av?avn:str,F,f,gcy(j),false,a,b,stY,minL,av,chk&&!av);
      }
    }
  }
}

/* ── рисование ────────────────────────────────────────────────────── */
let OSW=null;
function drawCity(){
  const sp=ART*k;                             // суперквартал на экране, px
  if(sp<22)return;
  const detail=sp>=104&&!dragging;            // отдельные здания
  if(k>=4&&!ridxDone)buildRoadIndex();
  LOD=k<14?0:k<22?1:2;
  LMIN=3/k;
  const mz=Math.max(1,Math.round(30/(BLX*k)));  // квартал не мельче 30 px
  for(const id in DP)delete DP[id];
  SHD=new Path2D();
  const str=new Path2D(), avn=new Path2D();
  BUD=detail?110000:45000;
  if(!OSW)OSW=P(OCEANSTATION.at[0],OCEANSTATION.at[1]);
  OSX=OSW[0]; OSY=OSW[1]; OSR2=Math.pow(OCEANSTATION.r*1.2,2);
  const m=Math.max(3,40/k);
  const box=[(-tx)/k-m,(-ty)/k-m,(cw-tx)/k+m,(ch-ty)/k+m];
  const ccx=(cw/2-tx)/k, ccy=(ch/2-ty)/k;
  // кадры в поле зрения
  const seen=new Set();
  const c0=Math.max(0,Math.floor(box[0]/GC)), c1=Math.min(GNX-1,Math.floor(box[2]/GC));
  const r0=Math.max(0,Math.floor(box[1]/GC)), r1=Math.min(GNY-1,Math.floor(box[3]/GC));
  for(let r=r0;r<=r1;r++){const o=r*GNX; for(let c=c0;c<=c1;c++){const v=FGRID[o+c]&127; if(v)seen.add(v);}}
  const fs=[...seen];
  for(const f of fs){
    const F=FR[f];
    EF=F; Ef=f; EP=DP[F.did]||(DP[F.did]=[]); Erl=null;
    if(mz>1){                                  // издали: кварталы слиты, цвет — по назначению участка
      const [fx0,fy0,fx1,fy1]=localBox(F,box,1);
      let i0=Math.floor(fx0/BLX)-1; i0-=((i0%mz)+mz)%mz;
      let j0=Math.floor(fy0/BLY)-1; j0-=((j0%mz)+mz)%mz;
      for(let j=j0;gcy(j)<=fy1&&BUD>0;j+=mz)for(let i=i0;gcx(i)<=fx1&&BUD>0;i+=mz){
        const x0=gcx(i), x1=gcx(i+mz), y0=gcy(j), y1=gcy(j+mz);
        fw(F,(x0+x1)/2,(y0+y1)/2);
        const wx=FP[0], wy=FP[1];
        if(wx<box[0]-2||wx>box[2]+2||wy<box[1]-2||wy>box[3]+2)continue;
        if(frameAt(wx,wy)!==f)continue;
        if((wx-OSX)**2+(wy-OSY)**2<OSR2)continue;
        const z=zoneUse(f,Math.floor((i+(mz>>1))/ZW),Math.floor((j+(mz>>1))/ZH));
        gnd(x0+SWL/2,y0+SWL/2,x1-SWL/2,y1-SWL/2,FGR[z]);
        BUD--;
      }
      continue;
    }
    const [fx0,fy0,fx1,fy1]=localBox(F,box,1);
    const I0=Math.floor(fx0/(BLX*ZW))-1, I1=Math.ceil(fx1/(BLX*ZW))+1;
    const J0=Math.floor(fy0/(BLY*ZH))-1, J1=Math.ceil(fy1/(BLY*ZH))+1;
    for(let J=J0;J<=J1;J++)for(let I=I0;I<=I1;I++)zoneGround(F,f,I,J,detail,box,ccx,ccy);
  }
  if(detail){                                  // здания — от центра экрана к краям
    ZQ.sort((a,b)=>a.d-b.d);
    for(let q=0;q<ZQ.length&&BUD>0;q++)zoneDetail(ZQ[q]);
  }
  ZQ.length=0;
  if(S.streets)streetPass(fs,str,avn,mz,box);

  ctx.save();
  ctx.translate(tx,ty); ctx.scale(k,k);
  ctx.lineCap='butt'; ctx.lineJoin='round';
  for(let L=0;L<9;L++){
    if(L===2&&S.streets){
      ctx.lineCap='round';
      ctx.strokeStyle='rgba(120,94,170,.34)'; ctx.lineWidth=SWL; ctx.stroke(str);
      ctx.strokeStyle='rgba(178,126,236,.40)'; ctx.lineWidth=SWA; ctx.stroke(avn);
      ctx.lineCap='butt';
    }
    if(L===5){ctx.fillStyle='rgba(5,2,14,.44)'; ctx.fill(SHD); continue;}
    for(const did in DP){
      const arr=DP[did];
      for(const st of SLAYER[L]){
        const p=arr[st]; if(!p)continue;
        const s=SL[st];
        ctx.globalAlpha=s.a;
        if(s.line||s.px){
          ctx.strokeStyle=colorOf(did,st);
          ctx.lineWidth=s.px?s.px/k:Math.max(s.line,0.6/k);
          ctx.stroke(p);
        }else{ctx.fillStyle=colorOf(did,st); ctx.fill(p);}
      }
    }
    ctx.globalAlpha=1;
  }
  ctx.restore();
}
