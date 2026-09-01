# Отчёт: наши имена против именослова Ментора

Собран `скрипты/audit_gmentor_slovar.py` по `данные/gmentor_slovar.yaml`.
Словарь вынут из двух штатных библиотек сайта, а не составлен нами.

## Черты, которых Ментор не знает — 16

Такая черта встанет на листе отдельной строкой рядом с одноимённой
штатной. После решения 0065 разночтений здесь не осталось: всё, что
ниже, — либо наши хоумрулы, либо книжные черты, которых у Ментора
нет. Новое имя в этом списке значит новое разночтение.

- `Immunity to Heart Attack` — вхождений 4
- `Cable Jack` — вхождений 3
- `Photographic Memory` — вхождений 2 — похоже на `Eidetic Memory`
- `Alternate Form` — вхождений 2 — похоже на `Alternate Identity`
- `СЕРВО-СБРУЯ` — вхождений 1
- `Resistant to Ingested Poison (+8)` — вхождений 1
- `Имплантированная бомба` — вхождений 1
- `Melatonin controller system` — вхождений 1
- `Radiation absorber` — вхождений 1 — похоже на `Radiation Tolerance`
- `Bio-Sculpting` — вхождений 1
- `Fully art-designed body` — вхождений 1
- `Perk` — вхождений 1
- `Когнитивное улучшение` — вхождений 1
- `Нейротерапевтический имплантат` — вхождений 1
- `Психо-Имплант` — вхождений 1
- `Чип-Слот` — вхождений 1

## Очки разошлись — 4

- `Arm ST`, за уровень: у нас 3, у Ментора 5 (вхождений 3)
- `Draining (@Substance@)`, база: у нас -15, у Ментора 0 (вхождений 1)
- `Modular Abilities (Chip Slots)`, база: у нас 17, у Ментора 5 (вхождений 1)
- `Modular Abilities (Chip Slots)`, мы базой, Ментор уровнями: у нас 17, у Ментора 3 (вхождений 1)

## Русская подпись разошлась — 0


## Умения, которых Ментор не знает — 0

По `<default><name>` лист ищет, чем бросать. Не нашёл — атака
останется без броска.


## `данные/traits.yaml` против словаря — 10

Пометка «обратный счёт» значит, что цена у нас не взята из книги,
а восстановлена из печатного итога чужого статблока (`derived_from`).

- `3D Spatial Sense` (3d_spatial_sense): Ментор такого имени не знает, похоже на `Scanning Sense` — обратный счёт
- `Alternate Form` (alternate_form): Ментор такого имени не знает, похоже на `Alternate Identity` — обратный счёт
- `Cable Jack` (cable_jack): Ментор такого имени не знает — обратный счёт
- `Modular Abilities (Chip Slots)` (chip_slots), цена: у нас 17, у Ментора 5
- `Draining (@Substance@)` (draining), цена: у нас -15, у Ментора 0
- `Foot Manipulators` (foot_manipulators): Ментор такого имени не знает, похоже на `No Manipulators` — обратный счёт
- `Immunity to Heart Attack` (immunity_to_heart_attack): Ментор такого имени не знает — обратный счёт
- `Perk` (perk): Ментор такого имени не знает
- `Photographic Memory` (photographic_memory): Ментор такого имени не знает, похоже на `Eidetic Memory` — обратный счёт
- `Resistant to Ingested Poison (+8)` (resistant_ingested): Ментор такого имени не знает
