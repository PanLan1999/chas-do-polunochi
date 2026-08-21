# Формат GMentor: как на самом деле устроен лист и библиотека

<!-- Справочник, не правило. Собран разбором ДВУХ живых листов gmentor.ru,
     а не по догадкам. Числа в скобках — сколько раз элемент встретился
     в эталонной библиотеке из 69 книжных имплантов. -->

Читать перед любой правкой `скрипты/render_gmentor_*.py`.

## Откуда взято

| Источник | Что это |
|---|---|
| `obrazcy/biblioteka-cybernetics-69.xml` | лист ГМ, куда залита **вся общинная библиотека** Ultra-Tech Cybernetics: 69 имплантов, 146 черт, 535 модификаторов |
| лист «Харви Оуэн» | боевой лист кампании: 20 мета-черт, часть собрана ГМ вручную |

**Как достать лист.** Страница `gmentor.ru/<код>` отдаёт справку сайта:
персонаж рисуется скриптом уже в браузере. Сам XML лежит по адресу

```
https://gmentor.ru/chars/<код>
```

— это видно в коде страницы, `$.ajax({url: mentorUrl + "/chars/" + charName})`.

## Общий вид

Формат — это GCS (GURPS Character Sheet) с русскими расширениями.
Корень листа `<character version="2">`, библиотеки —
`<template lib="yes">`. Внутри всё то же самое.

```
<character version="2">
  <profile>…</profile>
  <advantage_list>
     <advantage_container open="yes" color="2">     ← раздел («Импланты»)
        <advantage_container type="meta trait">     ← сам имплант
           <advantage version="2">…</advantage>     ← черта, которую он даёт
```

## Имплант: `<advantage_container type="meta trait">`

```xml
<advantage_container open="no" type="meta trait">
	<name>Лапы с пальцами</name>
	<notes>TL9. $10,000. LC3. Заменит недостаток "No fine manipulators"</notes>
	<reference>UT218</reference>
	<description-loc>Пальцы могут быть встроены в бионическую лапу…

Availability: Two major operations (minor at TL11-12)
</description-loc>
	…черты…
</advantage_container>
```

Правила покроя, все три подтверждены на обоих листах:

1. **`<notes>` короткая и точками**: `TL9. $10,000. LC3.` Очки, если есть,
   стоят там же: `TL10. 34 points. $42,000. LC4.`
2. **Доступность НЕ в заметке**, а последней строкой `<description-loc>`,
   через пустую строку: `Availability: Two major operations`.
3. **`<reference>`** — книжная ссылка вида `UT218`, `B47`, `H1`.

Атрибуты контейнера: `open="yes|no"` (развёрнут ли), `color="N"`
(цветная метка; на боевом листе раздел «Импланты» — `color="2"`,
каждый имплант внутри — `color="13"`).

## Черта: `<advantage version="2">`

Порядок элементов эталона — соблюдать его:

```xml
<advantage version="2">
	<name>Damage Resistance</name>            ← книжное английское имя
	<name-loc>Сопротивление вреду</name-loc>  ← русский перевод
	<description-loc>…текст правила…</description-loc>
	<type>Physical, Exotic</type>
	<points_per_level>5</points_per_level>
	<levels>12</levels>
	<reference>B46</reference>
	<categories>
		<category>Advantage</category>
	</categories>
	<dr_bonus>…</dr_bonus>                    ← ЧТО черта делает
	<modifier version="1" enabled="no">…</modifier>
</advantage>
```

### Цена: два взаимоисключающих способа

| Способ | Когда | Пример |
|---|---|---|
| `<base_points>N</base_points>` (63) | плоская черта | `<base_points>5</base_points>` |
| `<points_per_level>` + `<levels>` (66 и 90) | уровневая | `5` и `12` -> DR 12 за 60 очков |

**Ноль в `base_points` — это ноль очков, а не «цену не указали».**

### `<type>` — из чего черта

`Physical, Exotic` (61), `Physical` (50), `Mental` (11), `Exotic` (8),
`Mental, Exotic` (5), `Social` (3), `Mental, Supernatural` (2).

### `<categories>` — чем фильтруют

`Advantage` (103), `Disadvantage` (25), `Perk` (12), `Attribute` (8),
`Talent` (2), `Quirk` (1). Это **служебные** категории Ментора, не наши.

## Действующие бонусы: то, ради чего всё затевается

Без этих блоков черта — просто строчка с ценой. С ними лист сам меняет
броню, характеристики и навыки.

### `<dr_bonus>` (27)

```xml
<dr_bonus>
	<location>full body except eyes</location>
	<amount level_mod="yes">1</amount>
	<damage-type>cut</damage-type>
	<damage-type>pi</damage-type>
</dr_bonus>
```

`level_mod="yes"` — умножать на число уровней. Локации, встреченные
в эталоне: `full body except eyes` (9), `eyes` (4), `skull` (4), `arms`,
`hands`, `legs`, `feet`, а также с подсказкой: `arm @Какая рука?@`.

`<damage-type>` можно повторять — так записан «Ограничено: колющий
и режущий». Коды те же, что печатает лист: `cr`, `cut`, `imp`, `pi`,
`burn`, `cor`, `spec`.

**Как эталон делает слоёную броню.** Нановолокнистая подкожная броня
стоит на листе ДВУМЯ ячейками Damage Resistance:

| Ячейка | Уровней | damage-type | Включённые модификаторы |
|---|---|---|---|
| первая | 18 | `cut`, `pi` | Tough Skin −40%, Limited (cut & pi) −20% |
| вторая | 6 | `cr`, `imp`, `burn`, `cor`, `spec` | Tough Skin −40% |

То есть вторая ячейка перечисляет **остальные** типы урона явно, вместо
того чтобы работать против всего.

**ВНИМАНИЕ, тут эталон расходится с книгой.** Ultra-Tech стр. 213 пишет
`DR 12 (Limited, Piercing and Cutting, -20%; Tough Skin, -40%) [24];
DR 6 (Tough Skin, -40%) [18]. 42 points.` — то есть **12**, а не 18,
и **42 очка**, а не 54.

Восемнадцать в эталоне — это ЭФФЕКТИВНАЯ броня против режущего:
12 своего слоя плюс 6 общего. Кто заводил запись, вписал итог, чтобы
лист показывал правильное число, и переплатил за это 12 очков.

У нас записано по книге: 12 и 6, сорок два очка. Против режущего лист
должен сложить слои сам, потому что общий слой у нас идёт без
`<damage-type>` и работает против всего.

### `<attribute_bonus>` (15)

```xml
<attribute_bonus>
	<attribute>move</attribute>
	<amount per_level="yes">-1</amount>
</attribute_bonus>
```

Атрибуты эталона: `st`, `dx`, `iq`, `move`, `speed`, `hp`, `dodge`,
`parry`, `block`, `fright check`, `hearing`.

### `<skill_bonus>` (36)

```xml
<skill_bonus>
	<name compare="starts with">piloting</name>
	<specialization compare="is anything"></specialization>
	<amount>1</amount>
</skill_bonus>
```

`compare` принимает `is`, `starts with`, `is anything`.

## Модификаторы: главная ловушка

```xml
<modifier version="1" enabled="no">
	<name>Силовое поле (Force Field)</name>
	<notes>Улучшает @черта@</notes>
	<cost type="percentage">20</cost>
	<affects>total</affects>
	<reference>B47</reference>
</modifier>
```

Четыре факта, каждый из которых мы нарушали:

1. **`version="1"`**, а не `2`. В эталоне все 523 модификатора — первой
   версии.
2. **`enabled` обязателен.** Из 535 модификаторов 160 включены и 375
   выключены. **Без `enabled="yes"` модификатор не применяется.** Это
   и была причина, по которой Ментор считал наши импланты не так, как
   каталог: проценты лежали выключенными.
3. **`<cost type="…">`** — атрибут, а не отдельный тег `<cost_type>`:
   `percentage` (467), `points` (66), `multiplier` (3).
4. **`<affects>`**: `total` (526) или `levels only` (7).

### Как эталон предлагает выбор

Библиотека кладёт в черту **весь книжный набор** модификаторов,
все `enabled="no"`, а нужный включает. У Damage Resistance так лежат
Force Field, Hardened, Absorption в трёх вариантах, Reflection, Bane
по четырём редкостям, Directional, Flexible, Ablative, Semi-Ablative
и четыре ступени Limited — двадцать один модификатор. Игрок щёлкает
нужный в интерфейсе.

**У нас это сделано (решение 0062), и палитры не написаны, а вынуты.**
`скрипты/derive_gmentor_palettes.py` достаёт их из этого же эталона
в `данные/gmentor_palettes.yaml`: 57 черт, 164 модификатора. Переписывать
руками значило бы нажить двадцать одну возможность опечататься на одной
только DR, а в общинной библиотеке эту работу уже сделали и сверили
с книгой.

Рендер кладёт палитру выключенной, включает в ней те, что применены
у нас, а свои, которым пары не нашлось (локации Partial, Смягчение,
Временные недостатки), дописывает следом включёнными. Сопоставление —
по проценту И по английской части подписи: «Прочная кожа (Tough Skin)»
у Ментора и «Tough Skin» у нас — один модификатор.

Черт с палитрой 30 из 110, но по применениям это 89 модификаторов
из 157: покрыто самое ходовое.

`radiogroup="N"` объединяет взаимоисключающие ступени (Обслуживание:
1 человек / 2 / 3-5 / … / 1601-3200), чтобы включался ровно один.

## Подсказки `@…@` — это и есть «язык» Ментора

Текст между собаками Ментор показывает как **поле для заполнения**:

```xml
<location>arm @Какая рука?@</location>
<notes>Улучшает @черта@</notes>
<notes>@Very Common@</notes>
```

Встречается 13 раз для `@черта@`, столько же для ступеней редкости
(`@Rare@`, `@Occasional@`, `@Common@`, `@Very Common@`), по три —
для `@Duty@` и `@Служба@`.

Так записывают то, что книга оставляет на выбор: какая рука, какой глаз,
какая именно черта улучшается.

## Оружие: `<melee_weapon>` и `<ranged_weapon>`

```xml
<melee_weapon>
	<damage>thr-1 cut</damage>
	<reach>C</reach>
	<parry>0</parry>
	<block>No</block>
	<default><type>DX</type><modifier>0</modifier></default>
	<default><type>Skill</type><name>Brawling</name><modifier>0</modifier></default>
	<default><type>Skill</type><name>Karate</name><modifier>0</modifier></default>
	<usage>Slash</usage>
</melee_weapon>
```

- **`<damage>` — формулой, не кубиками**: `thr-1 cut`, `thr-1:+1 cut`.
  Двоеточие означает прибавку **за кубик**. Делитель брони — в скобках
  после типа: `cut(2)`.
- **`<parry>` — число или `No`.** Русская фраза сюда не годится: лист
  её не разберёт и оружие не покажет.
- **`<default>` — то, чем лист выбирает навык для броска.** Имена
  навыков **английские**: `Brawling`, `Boxing`, `Karate`.
- **`<usage>` — режим удара** (`Slash`, `Stab`), а не навык.
- Несколько режимов — несколько блоков `<melee_weapon>` подряд.
- **Блок лежит ВНУТРИ `<advantage>`**, у той черты, которая и есть оружие
  (`Claws, Long Talons`, `Striker`), а не в контейнере мета-черты.
  Положишь в контейнер — лист напечатает его отдельной строкой посреди
  категорий: «Категории … thr:+1 cut(10) C,1,2 0 No», а навыки выстроит
  столбиком. Решение 0061.

## Чего у мета-черты быть НЕ должно

**`<name-loc>`.** У всех 69 контейнеров эталона его нет. Лист печатает
эту подпись крупно справа, где она налезает на имя и переносится.
Английское имя кладём первой строкой `<description-loc>` — искать по нему
по-прежнему можно.

## Как это ложится на нашу систему

Договорённость ГМ от 22.08.2026:

> Базовый уровень делаем точь-в-точь как в Менторе, наше накручиваем
> поверх.

Отсюда два следствия:

1. **Очки пишем настоящие** — `base_points` / `points_per_level`+`levels`,
   как у всех. Обнуление под Хром 2.0 (решение 0001) делается **не
   правкой библиотеки**, а тем, что импланты кладутся в отдельный
   контейнер-раздел, который на листе можно занулить целиком.
2. **Наше добавляется, а не заменяет.** Категории кампании («Хром 3.0»,
   «боевой», «Ноги») идут ВМЕСТЕ со служебными `Advantage`/`Disadvantage`,
   а не вместо них. Нагрузка — дополнительной фразой в заметке, а не
   вместо очков.

## Чек-лист перед выгрузкой

- [ ] `<modifier version="1" enabled="yes">` у каждого включённого
- [ ] `<cost type="percentage">` атрибутом, не тегом `<cost_type>`
- [ ] цена черты: `base_points` ИЛИ `points_per_level`+`levels`
- [ ] `<type>` и `<categories>` у каждой черты
- [ ] `dr_bonus` / `attribute_bonus` там, где черта что-то меняет
- [ ] `<notes>` короткая, точками; доступность — в описании
- [ ] `<damage>` формулой, `<parry>` числом или `No`, навыки английские
