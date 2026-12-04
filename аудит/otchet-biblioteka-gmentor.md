# Аудит библиотеки имплантов для GMentor

<!-- Отчёт, не правило. Собран скриптом, проверен по книгам точечно. -->

## Проверка готовых библиотек 23 ноября 2026 года

В `каталог/gmentor/biblioteka-implanty.xml` вошли 142 карточки, в `biblioteka-oruzhie.xml` — 278. Обе библиотеки загрузились через штатное меню GMentor. На чистый лист персонажа карточки добавлялись двойным щелчком. Названия и изображения всех карточек сверены с файлами до пересборки.

| Что проверено | Результат |
|---|---|
| Цена имплантов | Штатный `calcAdvantage` дал каталожные очки у всех 295 компонентов. Суммы совпали у всех 133 имплантов с заданной ценой в очках. У 9 цену задаёт выбор игрока. В 12 карточках понадобился атрибут `round_down="yes"` у 14 отдельных черт. |
| Контроллер Combine | После добавления на чистый лист осталось 216 из 250 очков. Уклонение выросло с 8 до 9, при выключении вернулось к 8. |
| Сила и защита | Tescler Bob дал +3 к подъёмной ST. Базовая ST осталась 10, бонус к ударной ST остался 0. Пара бионических глаз добавила DR 2 в строку глаз. |
| Встроенные атаки | Метатель нанодротиков на листе с DX 10 дал бросок 6 и делитель 0,2. Профили метателя сюрикенов, подкожных шипов и встроенного монострунного хлыста также перенесены в боевые теги. |
| Оружейные навыки | Проверены три поиска по навыку 12 — ручное оружие по `Gun!`, автопушка по `Gunner (Cannon)` и звуковой сюрикен по `Thrown Weapon (Shuriken)`. Все три строки дали 12. |
| Установленный модуль | У двух единиц оружия бросок был 6. После установки коллиматора на первую значения стали 7 и 6. После выключения коллиматора первая вернулась к 6. |
| Боеприпасы | У Armaham Defender бронебойный патрон изменил запись урона с `3d(3) pi-` на `3d(2) pi-`. Расчётная цена самого оружия осталась $1 700. |

**Что считать за столом.** Если боеприпас меняет дальность, обе границы умножаются вручную по заметке карточки. У клинков, чей урон зависит от ST, делитель брони подписан в строке атаки. Для автоматического броска его нужно поставить в поле урона сразу после рассчитанных кубиков, например `1d+1(3) cut`. Это связано с пробелом, который лист добавляет при подстановке ST. Ограниченная одним имплантом ударная ST указана на соответствующей черте. Поправка High Manual Dexterity применяется к точным действиям на DX.

Для сравнения использованы файлы Льва и Никиты из папки проекта и опубликованные библиотеки [Ultra-Tech Cybernetics](https://gmentor.ru/lib/Russian/Ultra-Tech/Cybernetics.php), [Ultra-Tech Equipment](https://gmentor.ru/lib/Russian/Ultra-Tech/Equipment.php), [High-Tech Equipment](https://gmentor.ru/lib/Equipment/High%20Tech.eqp) и [Tactical Shooting Equipment](https://gmentor.ru/lib/Russian/Tactical%20Shooting/Equipment.php).

## Первоначальный аудит

Повод: формат библиотеки не совпадает с эталоном — встроенной библиотекой
Ментора «Народный перевод → Ultra-Tech → Cybernetics». Плюс запрос ГМ
перепроверить содержимое.

## Итог одной строкой

Записей в `данные/implants.yaml`: **154**. Из них годятся для
правильного формата прямо сейчас **59** (29 со своим разбором на черты, 30 доберутся из `book_implants.yaml`). Остальным **95** черты придётся заводить руками.

## 1. Дефект формата

Эталон кладёт внутрь мета-черты **настоящие черты** — каждая со своей
ценой, типом и переводом:

```
Кисть (одна) бионическая  (Мета черта)      TL9. $8,000. LC4.
   Arm ST             Увеличенная Сила рук   Цена: 5/ур.      Advantage
   Damage Resistance  Сопротивление вреду    Цена: 5/ур.      Advantage
                                             Arm @Какая рука?@
   One Hand           Одна кисть             Цена: -15        Disadvantage
```

Мы кладём одну пустышку, а состав держим прозой в описании:

```
Advanced Bionic Ears  (Мета черта)
   ТУ9 · $7 000 · КЛ4 · малая операция · Нагрузка 11 · сенсорный
   Advanced Bionic Ears      Нагрузка 11        ← пустышка, base_points 0
```

Следствия, все три плохие:

1. Ментор считает такой имплант в **0 очков** — отсюда `[0]` на всех значках.
2. Компоненты нельзя ни увидеть, ни настроить, ни снять по отдельности.
3. ХРОМ приходится выскребать из текста заметки скриптом `hrom-2.0.js`,
   вместо того чтобы прочитать сумму, которую Ментор посчитал сам.

Это не случайность: так задумано в шапке `скрипты/render_gmentor_lib.py` —
«чтобы Ментор не пересчитал стоимость по-своему». Решение было неверным.

## 2. Что нашлось по существу

### 2.1. Исправлено в этом заходе

- `biological-operating-system-bos-implant` — скобки `[1,1,1,1]` давали 4
  при заявленных 8 очках. По **UT217** дословно: «Alcohol Tolerance [1],
  Deep Sleeper [1], **Metabolism Control 1 [5]**, No Hangover [1]. 8 points.
  Availability: Major procedure». У нас Metabolism Control стоял `[1]`.
  Исправлены скобки, русский текст статблока и проставлена операция.
- `advansed-smell-sensors` — «Advansed» → «Advanced» в названии.
- `wide-angle-advansed-optical-system` — то же самое.

Идентификаторы с опечаткой оставлены как есть: на них ссылаются собранные
XML и `каталог/хром/`. Переименование — отдельная задача со сквозной правкой.

### 2.2. Пустые записи — в библиотеке они выглядят как сломанные

Ни очков, ни цены, ни статблока — только имя, часть тела и ТУ:

- `bionic-arm-or-hand` — Bionic Arm or Hand
- `braintap` — Braintap
- `neyrointerfeysnyy-implantat` — Нейроинтерфейсный имплантат
- `si-universal-translator` — SI Universal Translator
- `sensi-transiver` — Сэнси Трансивер
- `tactical-network-controller` — Tactical Network Controller
- `radiation-absorber` — Radiation absorber
- `melatonin-controller-system` — Melatonin controller system
- `cyberhair` — Cyberhair
- `bionic-voicebox` — Bionic Voicebox
- `kidney-blood-cleaner` — Kidney Blood Cleaner
- `gastrointestinal-isolation-package` — Gastrointestinal Isolation Package
- `bionic-eyes` — Bionic Eyes
- `ears` — Ears
- `sound-controller` — Sound Controller
- `implantiruemyy-ekzoskelet` — Имплантируемый Экзоскелет
- `poliskin` — Полискин
- `vstroennoe-oruzhie` — Встроенное оружие
- `voice-of-doom` — Voice of Doom

### 2.3. Без очковой стоимости — молча дают 0 в ХРОМ

**37 записей.** Это прямая дыра в счётчике: игрок ставит имплант,
а Нагрузка не растёт.

- `reproduction-cycle-controller` — Reproduction cycle controller
- `bionic-arm-or-hand` — Bionic Arm or Hand
- `servo-sbruya` — СЕРВО-СБРУЯ
- `braintap` — Braintap
- `braintap-jack` — Braintap Jack
- `wireless-braintap` — Wireless Braintap
- `besprovodnoy-sensi-dzhek` — Беспроводной Сэнси-Джек
- `neyrointerfeysnyy-implantat` — Нейроинтерфейсный имплантат
- `skip-slot` — СКИП-СЛОТ
- `sensi-dzhek` — Сэнси-Джек
- `chip-slot` — Чип-Слот
- `si-universal-translator` — SI Universal Translator
- `kognitivnoe-uluchshenie` — Когнитивное улучшение
- `sensi-transiver` — Сэнси Трансивер
- `tactical-network-controller` — Tactical Network Controller
- `radiation-absorber` — Radiation absorber
- `melatonin-controller-system` — Melatonin controller system
- `cyberhair` — Cyberhair
- `nogi-dlya-podvodnyh-rabot` — Ноги для подводных работ
- `koshachi-lapki` — Кошачьи Лапки
- `bionic-voicebox` — Bionic Voicebox
- `tsonda-vocaloid` — TSONDA VOCALOID
- `filter-implant` — Filter Implant
- `kidney-blood-cleaner` — Kidney Blood Cleaner
- `gastrointestinal-isolation-package` — Gastrointestinal Isolation Package
- `stomach-digestive-convector` — Stomach digestive convector
- `bionic-eyes` — Bionic Eyes
- `ears` — Ears
- `lars` — LARS
- `sound-controller` — Sound Controller
- `implantiruemyy-ekzoskelet` — Имплантируемый Экзоскелет
- `zapominayuschaya-plot` — Запоминающая Плоть
- `poliskin` — Полискин
- `bionicheskoe-vzhivlennoe-oruzhie` — Бионическое вживленное оружие
- `vstroennoe-oruzhie` — Встроенное оружие
- `implantirovannaya-bomba` — Имплантированная бомба
- `voice-of-doom` — Voice of Doom

### 2.4. Прочие пробелы

- без цены: **26**
- без класса законности: **28**
- без типа операции: **55** — а от него зависит и цена установки,
  и модификатор к Surgery по UT207

### 2.5. Ложная тревога

Автопроверка нашла пять «расхождений цены» между текстом статблока и полем
`cost`. Все пять проверены вручную и оказались артефактом разбора: в русских
статблоках цена записана как «$20 000» и «10.000$», регулярка выхватывала
часть числа. Данные верны, чинить нечего.

## 3. Готовность к правильному формату

| Группа | Записей | Что с ними делать |
|---|---|---|
| Есть `traits:` — полный разбор на черты с id и модификаторами | **29** | Ничего, готовы |
| Есть парная запись в `book_implants.yaml` с `parts:` | **30** | Автоматический перенос |
| Нет ничего, кроме прозы | **95** | Заводить руками |

### 3.1. Готовы сразу

- `bionic-hand` — Bionic Hand
- `heavy-weapon-arm` — Heavy Weapon Arm
- `two-bionic-arms` — Two Bionic Arms
- `hypersense-hands` — Hypersense Hands / Finger Pads
- `mankey-hands` — Monkey Hands
- `multimicroimotoric-hands` — Multimicromotoric Hands
- `tsonda-ika-arms` — Tsonda IKA Arms
- `tsonda-bifurca` — TSONDA BIFURCA
- `nogi-kuznechika` — Ноги Кузнечика
- `atlas-ibmmg` — ATLAS
- `chainsaw-handblade` — Chainsaw handblade
- `cyber-claws` — Cyber Claws
- `hammer-hand` — Hammer Hand
- `mantis-blades` — Mantis Blades
- `zapfist` — Zapfist
- `armaham-windowmaker` — ARMAHAM WINDOWMAKER
- `advanced-mantis-blades` — Advanced Mantis Blades
- `advanced-hammer-hand` — Advanced hammer Hand
- `armaham-doomfist` — Armaham Doomfist
- `escadron-raptor` — ESCADRON RAPTOR
- `flail-fist` — Flail Fist
- `implanted-monowire-whip` — Implanted Monowire Whip
- `neurotuch-hands` — Neurotuch Hands
- `raptor-claws` — Raptor Claws
- `retractable-tentacles` — Retractable Tentacles
- `untouchable-skin` — Untouchable Skin
- `zapskin` — Zapskin
- `bionic-arm` — Bionic Arm
- `gorilla-arms` — Gorilla Arms

### 3.2. Доберутся из книжного файла

- `sexmorph` — Sexmorph
- `one-bionic-arm` — One Bionic Arm
- `braintap-jack` — Braintap Jack
- `wireless-braintap` — Wireless Braintap
- `biological-operating-system-bos-implant` — Biological Operating System (BOS) Implant
- `gyrobalance` — Gyrobalance
- `accelerated-reflexes` — Accelerated Reflexes
- `implant-radio` — Implant Radio
- `implant-video-comm` — Implant Video Comm
- `memory-flesh` — Memory Flesh
- `boosted-reflexes` — Boosted Reflexes
- `knee-length-cyberhair` — Knee-Length Cyberhair
- `shoulder-length-cyberhair` — Shoulder-Length Cyberhair
- `waist-length-cyberhair` — Waist-Length Cyberhair
- `bionic-leg` — Bionic Leg
- `cybervoder` — Cybervoder
- `silvertongue-implant` — Silvertongue Implant
- `filter-implant` — Filter Implant
- `boosted-heart` — Boosted Heart
- `gill-implant` — Gill Implant
- `intestinal-recycler` — Intestinal Recycler
- `advanced-bionic-ears` — Advanced Bionic Ears
- `bionic-ear` — Bionic Ear
- `bionic-ears` — Bionic Ears
- `one-bionic-eye` — One Bionic Eye
- `two-bionic-eyes` — Two Bionic Eyes
- `thermal-imaging-eyes` — Thermal Imaging Eyes
- `hyperspectral-eyes` — Hyperspectral Eyes
- `stinger` — Stinger
- `ripsnake` — Ripsnake

### 3.3. Требуют ручной работы

Больша́я часть — хоумрул: книжного статблока для них не существует,
состав черт надо не искать, а **решать**.

- `bio-sculpting` — Bio-Sculpting
- `bioplast-module-mr-studd-ms-studd` — Bioplast module “MR STUDD” & “MS STUDD”
- `fully-art-designed-body` — Fully art-designed body
- `pheromone-sprayer` — Pheromone sprayer
- `reproduction-cycle-controller` — Reproduction cycle controller
- `bionic-arm-or-hand` — Bionic Arm or Hand
- `servo-sbruya` — СЕРВО-СБРУЯ
- `braintap` — Braintap
- `besprovodnoy-neyrodzhek` — Беспроводной Нейроджек
- `besprovodnoy-sensi-dzhek` — Беспроводной Сэнси-Джек
- `kompyuternyy-implantat-2` — Компьютерный имплантат
- `neyrodzhek` — Нейроджек
- `neyrointerfeysnyy-implantat` — Нейроинтерфейсный имплантат
- `neyroterapevticheskiy-implantat` — Нейротерапевтический имплантат
- `psiho-implant` — Психо-Имплант
- `skip-slot` — СКИП-СЛОТ
- `sensi-dzhek` — Сэнси-Джек
- `chip-slot` — Чип-Слот
- `si-universal-translator` — SI Universal Translator
- `kognitivnoe-uluchshenie` — Когнитивное улучшение
- `sensi-transiver` — Сэнси Трансивер
- `combine-battlefield-controller` — Combine Battlefield Controller
- `painwall` — Painwall
- `arm-controller` — Arm Controller
- `sandy` — Sandy
- `tactical-network-controller` — Tactical Network Controller
- `radiation-absorber` — Radiation absorber
- `melatonin-controller-system` — Melatonin controller system
- `cyberhair` — Cyberhair
- `gorgona-crown` — Gorgona Crown
- `vysokopodvizhnye-sustavy-i-svyazki-iz-nanovolokna-ne` — Высокоподвижные суставы и связки из нановолокна + Нейропроцессоры
- `nogi-dlya-podvodnyh-rabot` — Ноги для подводных работ
- `rollery` — Роллеры
- `tsonda-ika-legs` — Tsonda IKA Legs
- `begovye-pruzhiny` — Беговые Пружины
- `koshachi-lapki` — Кошачьи Лапки
- `nogi-obezyany` — Ноги обезьяны
- `bionic-voicebox` — Bionic Voicebox
- `scramble` — Scramble
- `advanced-scramble` — Advanced Scramble
- `tsonda-vocaloid` — TSONDA VOCALOID
- `taste-boost` — Taste Boost
- `sintmyshcy` — Синтмышцы
- `kidney-blood-cleaner` — Kidney Blood Cleaner
- `decentralized-heart` — Decentralized heart
- `endure-lungs` — Endure lungs
- `gastrointestinal-isolation-package` — Gastrointestinal Isolation Package
- `liver-toxin-controller` — Liver toxin controller
- `oxygen-recycler` — Oxygen Recycler
- `stomach-digestive-convector` — Stomach digestive convector
- `tetravalle-oxys` — Tetravalle Oxys
- `turbo-lungs` — Turbo lungs
- `s-ur-du-marathonien` — Сœur du marathonien
- `einziger-doppelherz` — EINZIGER Doppelherz
- `bionic-eyes` — Bionic Eyes
- `ears` — Ears
- `lars` — LARS
- `sound-controller` — Sound Controller
- `wide-angle-advansed-optical-system` — Wide-angle advanced optical system
- `advansed-smell-sensors` — Advanced smell sensors
- `dog-nose` — Dog Nose
- `hawon-ultrasenses-module` — HAWON ULTRASENSES Module
- `spider-eyes` — Spider Eyes
- `vibrosense-transducer` — Vibrosense transducer
- `armaham-combatant` — Armaham Combatant
- `tescler-bob` — Tescler Bob
- `implantiruemyy-ekzoskelet` — Имплантируемый Экзоскелет
- `mercel-sceletal-frame` — MERCEL SCELETAL FRAME
- `tetracortex` — TETRACORTEX
- `tescler-terminator` — Tescler TERMINATOR
- `ximei-w-d` — XIMEI Wúdí
- `usilennyy-skelet` — Усиленный Скелет
- `tsonda-genesys` — TSONDA GENESYS
- `sverhplotnyy-skelet` — Сверхплотный скелет
- `zapominayuschaya-plot` — Запоминающая Плоть
- `podkozhnaya-bronya` — Подкожная броня
- `defense-skin-liquid-spines` — Defense Skin Liquid Spines
- `bioplastovaya-kozha` — Биопластовая кожа
- `variskin` — Варискин
- `nanovoloknistaya-podkozhnaya-bronya` — Нановолокнистая Подкожная Броня
- `poliskin` — Полискин
- `poliskinovoe-lico` — Полискиновое лицо
- `poliskinovoe-telo` — Полискиновое тело
- `slikskin` — Сликскин
- `monokrizovaya-podkozhnaya-bronya` — Монокризовая Подкожная Броня
- `smoke-launching-system` — Smoke Launching System
- `bionicheskoe-vzhivlennoe-oruzhie` — Бионическое вживленное оружие
- `vstroennoe-oruzhie` — Встроенное оружие
- `implantirovannaya-bomba` — Имплантированная бомба
- `nanodart-launcher` — Nanodart launcher
- `perturbator` — Perturbator
- `sonic-shuriken-launch-system` — Sonic Shuriken launch system
- `thunderclap-inductor` — Thunderclap Inductor
- `voice-of-doom` — Voice of Doom
- `zero-field` — ZERO-FIELD

## 4. Что предлагается

1. Переписать `скрипты/render_gmentor_lib.py` на эталонный формат:
   настоящие `<advantage>` с `points_per_level`/`levels`, настоящие
   `<modifier>`, английское имя плюс `name-loc`.
2. Перенести 30 записей из `book_implants.yaml` автоматически.
3. Завести валидатор покрытия: он показывает, сколько записей ещё без
   черт, и не даёт числу расти.
4. Остальные 95 разбирать порциями по частям тела.
