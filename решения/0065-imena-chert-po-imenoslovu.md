# 0065. Имена черт приведены к именослову Ментора

- **Дата:** 2026-08-22
- **Кто решил:** ГМ — «Переименуй черты»; исполнение — технический автор
- **Статус:** принято

## Проблема

Отчёт решения 0064 показал: 36 наших имён черт штатная библиотека Ментора
не знает. Наша библиотека грузится в тот же интерфейс, где лежит её
собственная, и разное написание разводит одну и ту же черту на две
строки. Игрок видит «Extra Arms» рядом с «Extra Arm» и не понимает,
какая считается.

Часть разночтений была не косметической:

- `Photographic Memory` в списке имён — это Третья редакция; в Четвёртой
  черта называется Eidetic Memory, а Photographic Memory — её вторая
  ступень (B51);
- `Basic Speed` мы вели уровнями по 20 очков, то есть «уровень 1» значил
  +1,00, тогда как B17 и Ментор считают уровнем четверть за 5 очков;
- `Enhanced Move` и `Acute Senses` были одной чертой на все среды и все
  чувства, хотя книга и Ментор различают Землю/Воду/Воздух/Космос
  и слух/зрение/вкус-обоняние/осязание;
- `Impaling Striker` и `Striker (impaling)` — одна и та же черта в двух
  ключах, причём дубликат был помечен `superseded_by` ещё раньше,
  а имплант на нём всё ещё висел.

## Решение

33 черты в `данные/traits.yaml` переименованы в менторовские имена,
три записи разделены, одна удалена. Полный перечень — в таблице ниже.
Там, где Ментор держит подстановку (`@Body Part@`, `@Sense@`,
`@New Move@`), имя берётся с подстановкой: это точное совпадение,
и именно так выглядит запись в штатной библиотеке.

| Было | Стало |
|---|---|
| ST / DX / IQ / HT | Increased Strength / Dexterity / Intelligence / Health |
| Hit Points | Extra Hit Points |
| Basic Move / Basic Speed | Increased Basic Move / Increased Basic Speed |
| Extra Arms | Extra Arm |
| Burning / Crushing / Cutting / Impaling Attack | Innate Attack (Burn / Crush / Cut / Impaling) |
| Small / Piercing / Large / Huge Piercing Attack | Innate Attack (Small Pierce / Piercing / Large Pierce / Huge Pierce) |
| Blunt Claws / Sharp Claws / Talons / Long Talons | Claws, Blunt / Sharp / Talons / Long Talons |
| Striker (crushing or piercing / cutting / impaling / large piercing) | Striker, Crushing / Cutting / Impaling / Large Piercing (@Body Part@) |
| Legless / Missing Legs | Lame (Legless) / Lame (Missing Legs) |
| Protected Vision / Protected Hearing | Protected Sense (Vision) / Protected Sense (Hearing) |
| 360 Vision | 360° Vision |
| Improved G-Tolerance | Improved G-tolerance |
| Very Fit | Fit, Very |
| Spines | Spines, Short |
| Chip Slots | Modular Abilities (Chip Slots) |

**Разделено на две записи:**

- `enhanced_move` -> `enhanced_move_ground` и `enhanced_move_water`.
  Цена одна, 20 очков за уровень; среда разная. На воде висят ноги
  для подводных работ — в их статблоке прямо написано «Увеличенное
  движение (Вода)».
- `acute_senses` -> `acute_hearing` и `acute_taste_smell`.
  По B35 цена 2 очка за уровень назначается каждому чувству отдельно.

**Ступень Базовой Скорости приведена к книжной.** `per_level` с 20 на 5,
и уровни у двух имплантов с 1 на 4. Очков это не меняет: где стоял один
уровень по 20, теперь четыре по 5. Заодно разбор перестал спорить
с собственным комментарием — у Boosted Reflexes рядом уже было написано
«18 очков даёт только +1,00 (четыре уровня по 5)».

**Дубликат удалён.** Ключ `impaling_striker` убран, Ripsnake переведён
на `striker_impaling`. Цена та же, 8 очков.

## Почему так, а не иначе

**Почему не оставили книжные имена там, где Ментор пишет иначе.**
Проверили каждое: расхождений с книгой ни одного. `Innate Attack (Burn)`
— это ровно структура B61, где черта называется Innate Attack, а Burning
идёт подзаголовком типа урона; «Burning Attack» — сокращение, которым
пользуется Ultra-Tech в статблоках. `Claws, Sharp` и `Fit, Very` — форма
записи книжного списка B300. `Lame (Legless)` — книжная ступень черты
Lame. То есть менторовские имена не спорят с книгой, а разворачивают её
сокращения.

**Почему `Photographic Memory` НЕ переименована.** У Ментора есть только
`Eidetic Memory` за 5 очков, а B51 держит две ступени: Eidetic Memory 5
и Photographic Memory 10. Наша черта стоит 10 — это вторая ступень,
и переименование в `Eidetic Memory` увело бы цену вдвое. Здесь неполна
библиотека Ментора, а не наш словарь.

**Что осталось без пары намеренно.** `Perk`, `Cable Jack`, `Immunity to
Heart Attack`, `Alternate Form`, `3D Spatial Sense`, `Resistant to
Ingested Poison (+8)`, `Foot Manipulators` — книжные или ультратеховские
имена, которых в штатной библиотеке просто нет. Плюс наши хоумрулы
(«Чип-Слот», «СЕРВО-СБРУЯ», «Психо-Имплант» и ещё семь): у них своё
имя и должно быть своим.

## Что это ломает

- `данные/traits.yaml` — 33 переименования, два разделения, одно удаление;
  черт стало 141.
- `данные/implants.yaml` — 14 ссылок на черты переписаны, у двух имплантов
  уровни Базовой Скорости с 1 на 4. **Ни одна скобка и ни один итог
  не изменились**: цены черт этим решением не тронуты (их правит 0066).
- `данные/gmentor_palettes_book.yaml` — ключи палитр под новые имена.
- Все выгрузки пересобраны.

## Источник

Basic Set стр. 15-17 (характеристики и Базовая Скорость), 35 (Acute
Senses), 42-43 (Claws), 51 (Eidetic и Photographic Memory), 52 (Enhanced
Move), 53 (Extra Arm), 55 (Fit), 61-62 (Innate Attack), 71 (Modular
Abilities), 78 (Protected Sense), 88 (Striker, Spines), 141 (Lame),
300 (сводный список имён). Именослов площадки —
`данные/gmentor_slovar.yaml`, решение 0064.
