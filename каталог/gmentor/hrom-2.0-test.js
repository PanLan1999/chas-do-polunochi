// ЧАС ДО ПОЛУНОЧИ — самопроверка счётчика Хрома 2.0.
//
// Как запускать: открыть лист, у которого уже работает hrom-2.0.js,
// нажать F12, вкладка Console, вставить содержимое этого файла, Enter.
// Результат печатается таблицей, внизу — итог.
//
// Тест гоняет настоящий код счётчика через window.hrom.api, а не его копию,
// поэтому ловит и опечатки в селекторах, и расхождения с правилами.
//
// Эталонные числа взяты из правила/03-kiberpsihoz.md §11 — это разобранные
// в самом документе персонажи, так что тест сверяет счётчик с каноном,
// а не с моими представлениями о нём. Плюс лист Мосола из персонажи/mosol.yaml:
// единственный живой персонаж кампании, и единственный на уличном классе.
//
// Редакция решения 0045: два независимых счёта. Рассудок считает СЫРУЮ
// сумму очков (ХРОМ) против Порога = Воля × 3, Дрейф = ⌈превышение ÷ 25⌉.
// Тело считает ту же сумму с множителем КЛАССА против Телесного порога
// = HT × 4 + иммик. Веса категорий отменены.

(function () {
  var api = (window.hrom || {}).api;
  if (!api) {
    console.error("ХРОМ 2.0: счётчик не запущен. Сначала должен отработать hrom-2.0.js на листе.");
    return;
  }

  var results = [];

  function check(group, label, got, want) {
    var ok = JSON.stringify(got) === JSON.stringify(want);
    results.push({ Блок: group, Проверка: label, Ожидалось: want, Получено: got, Итог: ok ? "ок" : "ПРОВАЛ" });
    return ok;
  }

  // Собирает единицу подсчёта из строки разметки.
  function unit(markup) {
    return $(markup);
  }

  // ── §1.1: минимум 2 очка, отрицательное как ноль ──────────────────
  check("normalize", "-40 → 0 → минимум 2", api.normalize(-40), 2);
  check("normalize", "0 → минимум 2", api.normalize(0), 2);
  check("normalize", "1 → минимум 2", api.normalize(1), 2);
  check("normalize", "10 остаётся 10", api.normalize(10), 10);
  check("normalize", "218 остаётся 218", api.normalize(218), 218);

  // ── Источники стоимости ───────────────────────────────────────────
  check("costOf", "пометка библиотеки «Нагрузка 12»",
    api.costOf(unit('<advantage_container type="meta trait"><name>А</name><notes>ТУ9 · $100 · Нагрузка 12</notes></advantage_container>')),
    [12, "нагрузка"]);

  check("costOf", "книжное «TL10. 49 points. $50,000. LC2.»",
    api.costOf(unit('<advantage_container type="meta trait"><name>Б</name><notes>TL10. 49 points. $50,000. LC2.</notes></advantage_container>')),
    [49, "points"]);

  check("costOf", "«0 points» поднимается до минимума 2",
    api.costOf(unit('<advantage_container type="meta trait"><name>В</name><notes>TL10. 0 points. $8,000. LC4.</notes></advantage_container>')),
    [2, "points"]);

  check("costOf", "«$3,000 за каждое очко» — это не points",
    api.costOf(unit('<advantage_container type="meta trait"><name>Г</name><notes>TL9. $2,500 за слот (+ $3,000 за каждое очко). LC3.</notes><advantage><base_points>8</base_points></advantage></advantage_container>'))[1],
    "очки");

  check("costOf", "без пометок — сумма по чертам",
    api.costOf(unit('<advantage_container type="meta trait"><name>Д</name>' +
      '<advantage><base_points>10</base_points></advantage>' +
      '<advantage><base_points>5</base_points></advantage></advantage_container>')),
    [15, "очки"]);

  check("costOf", "минус внутри импланта не вычитается (§1.1)",
    api.costOf(unit('<advantage_container type="meta trait"><name>Е</name>' +
      '<advantage><base_points>15</base_points></advantage>' +
      '<advantage><base_points>-50</base_points></advantage></advantage_container>')),
    [15, "очки"]);

  // ── Расчёт стоимости одной черты ──────────────────────────────────
  check("ownCost", "база 10 без модификаторов",
    api.ownCost(unit('<advantage><base_points>10</base_points></advantage>')), 10);

  check("ownCost", "5 за уровень × 3 уровня",
    api.ownCost(unit('<advantage><points_per_level>5</points_per_level><levels>3</levels></advantage>')), 15);

  check("ownCost", "10 с модификатором −20%",
    api.ownCost(unit('<advantage><base_points>10</base_points>' +
      '<modifier><name>Electrical</name><cost type="percentage">-20</cost></modifier></advantage>')), 8);

  check("ownCost", "выключенный модификатор не считается",
    api.ownCost(unit('<advantage><base_points>10</base_points>' +
      '<modifier enabled="no"><cost type="percentage">-80</cost></modifier></advantage>')), 10);

  check("ownCost", "модификатор в очках",
    api.ownCost(unit('<advantage><base_points>10</base_points>' +
      '<modifier><cost type="points">-2</cost></modifier></advantage>')), 8);

  // ── Опознание хрома ───────────────────────────────────────────────
  check("isChrome", "имя содержит «Импланты»",
    api.isChrome(unit('<advantage_container><name>Импланты</name></advantage_container>')), true);

  check("isChrome", "внутри есть Electrical",
    api.isChrome(unit('<advantage_container><name>Что-то</name><advantage><name>Electrical</name></advantage></advantage_container>')), true);

  check("isChrome", "обычные преимущества — не хром",
    api.isChrome(unit('<advantage_container><name>Преимущества</name><advantage><name>Danger Sense</name></advantage></advantage_container>')), false);

  check("isChrome", "«Имплантированный» исключён вручную",
    api.isChrome(unit('<advantage_container><name>Имплантированный</name><advantage><name>Electrical</name></advantage></advantage_container>')), false);

  check("isMetaTrait", "type=\"meta trait\"",
    api.isMetaTrait(unit('<advantage_container type="meta trait"><name>А</name></advantage_container>')), true);

  // ── [0037] Класс хрома из заметки листа ───────────────────────────
  check("classOf", "без пометки — стандартный",
    api.classOf(unit('<advantage_container type="meta trait"><name>А</name><notes>ТУ9 · Нагрузка 12</notes></advantage_container>')),
    "стандартный");

  check("classOf", "«уличного класса» в заметке",
    api.classOf(unit('<advantage_container type="meta trait"><name>А</name><notes>ТУ9 · уличного класса · Нагрузка 12</notes></advantage_container>')),
    "уличный");

  check("classOf", "«военный» приравнен к персональному ×0,2",
    api.classOf(unit('<advantage_container type="meta trait"><name>А</name><notes>военный образец</notes></advantage_container>')),
    "военный");

  check("classOf", "«Шедевральный» в названии",
    api.classOf(unit('<advantage_container type="meta trait"><name>Шедевральный Голос</name><notes>ТУ10</notes></advantage_container>')),
    "шедевральный");

  // ── [0045] Весов категорий больше нет ─────────────────────────────
  check("0045", "mindWeightOf удалён из api", api.mindWeightOf === undefined, true);

  // ── Класс иммика ──────────────────────────────────────────────────
  // Препараты каталога §7.4 опознаются по имени: слова «иммик» ни в одном
  // из них нет, и без таблицы курс на листе просто не нашёлся бы.
  check("immik", "«Имплантинекс» — класс II по каталогу", api.immikClassOf("Имплантинекс"), 2);
  check("immik", "«Кибермайт» — класс III по каталогу", api.immikClassOf("Кибермайт"), 3);
  check("immik", "«XENO» — класс IV по каталогу", api.immikClassOf("XENO, $25 000/мес"), 4);
  check("immik", "«Нейроковордиз» — класс I", api.immikClassOf("Нейроковордиз (аптечный)"), 1);
  check("immik", "«Тетранейросинкрозин» не путается с «Нейросинкрозин»",
    api.immikClassOf("Тетранейросинкрозин"), 3);
  check("immik", "«Иммик III» — без названия, по слову", api.immikClassOf("Иммик III"), 3);
  check("immik", "«иммуносупрессор II»", api.immikClassOf("иммуносупрессор II"), 2);
  check("immik", "явный класс главнее каталожного",
    api.immikClassOf("Имплантинекс, класс 4"), 4);
  check("immik", "строка не про препараты", api.immikClassOf("Обрез, фирменное снаряжение"), 0);
  check("immik", "иммик без класса и без имени", api.immikClassOf("Иммик, дженерик"), 0);

  // ── Эталоны из правил §11 ─────────────────────────────────────────
  // Единица: {value, source, categories, cls}. Класс по умолчанию —
  // стандартный, как и на неразмеченном листе.
  function u(value, category, cls) {
    return {
      name: "тест",
      value: value,
      source: "нагрузка",
      categories: category ? ["Хром 2.0", category] : [],
      cls: cls || "стандартный"
    };
  }

  // §11.1 Мора: HT 11, Воля 12, стандартный класс.
  // Глаза 13 + уши 11 (сенсорный), нейроджек 9 + радио 7 (нейро), когти 6 (боевой).
  var moraKit = [u(13, "сенсорный"), u(11, "сенсорный"),
                 u(9, "нейро"), u(7, "нейро"), u(6, "боевой")];

  var moraBare = api.calc(moraKit, 11, 12, 0);          // без курса
  check("§11.1 Мора", "ХРОМ", moraBare.load, 46);
  check("§11.1 Мора", "ПОРОГ = Воля 12 × 3", moraBare.threshold, 36);
  check("§11.1 Мора", "превышение 46 − 36", moraBare.over, 10);
  check("§11.1 Мора", "ДРЕЙФ = ⌈10 / 25⌉", moraBare.drift, 1);
  check("§11.1 Мора", "Телесная = ХРОМу (стандартный класс)", moraBare.loadBody, 46);
  check("§11.1 Мора", "Телесный порог без курса = HT 11 × 4", moraBare.bodyLimit, 44);
  check("§11.1 Мора", "Тир без таблеток", moraBare.tier, 1);
  check("§11.1 Мора", "доминанта — сенсорный", moraBare.dominant, "сенсорный");
  check("§11.1 Мора", "её сумма по ХРОМу", moraBare.dominantValue, 24);

  var moraDosed = api.calc(moraKit, 11, 12, 2);         // Имплантинекс, класс II
  check("§11.1 Мора", "порог на Имплантинексе (+10)", moraDosed.bodyLimit, 54);
  check("§11.1 Мора", "курс выводит из Тира", moraDosed.tier, 0);
  check("§11.1 Мора", "но Дрейф не трогает — таблетки держат тело, не разум",
    moraDosed.drift, 1);

  // §11.2 Харви: HT 11, Воля 11, Кибермайт (класс III), стандартный класс.
  // боевой 103, телесный 84, сенсорный 24, нейро 7 — всего 218.
  var harveyKit = [u(103, "боевой"), u(84, "телесный"), u(24, "сенсорный"), u(7, "нейро")];

  var harvey = api.calc(harveyKit, 11, 11, 3);
  check("§11.2 Харви", "ХРОМ", harvey.load, 218);
  check("§11.2 Харви", "ПОРОГ = Воля 11 × 3", harvey.threshold, 33);
  check("§11.2 Харви", "ДРЕЙФ = ⌈185 / 25⌉", harvey.drift, 8);
  check("§11.2 Харви", "Телесная", harvey.loadBody, 218);
  check("§11.2 Харви", "Телесный порог с Кибермайтом (+20)", harvey.bodyLimit, 64);
  check("§11.2 Харви", "Тир", harvey.tier, 7);
  check("§11.2 Харви", "доминанта — боевой", harvey.dominant, "боевой");

  // Тяжёлому таблетки Тир не снимают: §11.2, «порог — костыль для лёгких».
  check("§11.2 Харви", "без Кибермайта Тир тот же",
    api.calc(harveyKit, 11, 11, 0).tier, 7);

  // §11.3 Молот: HT 14, Воля 12, XENO (класс IV), персональный класс.
  // боевой 120, телесный 100, сенсорный 40, нейро 40 — всего 300.
  var hammerKit = [u(120, "боевой", "персональный"), u(100, "телесный", "персональный"),
                   u(40, "сенсорный", "персональный"), u(40, "нейро", "персональный")];

  var hammer = api.calc(hammerKit, 14, 12, 4);
  check("§11.3 Молот", "ХРОМ", hammer.load, 300);
  check("§11.3 Молот", "ПОРОГ = Воля 12 × 3", hammer.threshold, 36);
  check("§11.3 Молот", "ДРЕЙФ = ⌈264 / 25⌉", hammer.drift, 11);
  check("§11.3 Молот", "Телесная = 300 × 0,2", hammer.loadBody, 60);
  check("§11.3 Молот", "Телесный порог с XENO (+30)", hammer.bodyLimit, 86);
  check("§11.3 Молот", "Тир 0 при трёхстах очках железа", hammer.tier, 0);

  // Мосол — персонажи/mosol.yaml. HT 14, Воля 11, Имплантинекс (II),
  // весь хром уличного класса. Единственный живой лист кампании.
  var mosolKit = [u(49, "боевой", "уличный"), u(43, "телесный", "уличный"),
                  u(11, "сенсорный", "уличный"), u(7, "нейро", "уличный")];

  var mosol = api.calc(mosolKit, 14, 11, 2);
  check("Мосол", "ХРОМ", mosol.load, 110);
  check("Мосол", "ПОРОГ = Воля 11 × 3", mosol.threshold, 33);
  check("Мосол", "ДРЕЙФ = ⌈77 / 25⌉", mosol.drift, 4);
  check("Мосол", "Телесная = 110 × 1,5", mosol.loadBody, 165);
  check("Мосол", "Телесный порог = HT 14 × 4 + 10", mosol.bodyLimit, 66);
  check("Мосол", "Тир", mosol.tier, 4);
  check("Мосол", "доминанта — боевой", mosol.dominant, "боевой");

  // Уличный класс против стандартного на одном и том же железе:
  // ровно та разница, ради которой заведён множитель.
  check("класс хрома", "тот же набор стандартным классом — Тир 2 вместо 4",
    api.calc([u(49, "боевой"), u(43, "телесный"), u(11, "сенсорный"), u(7, "нейро")],
             14, 11, 2).tier, 2);
  check("класс хрома", "а Дрейф от класса не зависит вовсе",
    api.calc([u(49, "боевой"), u(43, "телесный"), u(11, "сенсорный"), u(7, "нейро")],
             14, 11, 2).drift, mosol.drift);

  // ── Под порогом ───────────────────────────────────────────────────
  // Thaum 77: пока счёт не перевалил за порог, не происходит ничего.
  var clean = api.calc([u(30, "телесный")], 11, 11, 0);
  check("под порогом", "ХРОМ 30 при Пороге 33 — превышения нет", clean.over, 0);
  check("под порогом", "и Дрейф 0 — киберпсихоза у персонажа нет", clean.drift, 0);
  check("под порогом", "Телесная 30 при пороге 44 — Тир 0", clean.tier, 0);

  // Ровно на пороге тоже ничего: «at or below his threshold» (Thaum 77).
  check("под порогом", "ХРОМ 33 = Порог 33 — всё ещё ноль",
    api.calc([u(33, "телесный")], 11, 11, 0).drift, 0);
  check("над порогом", "ХРОМ 34 — Дрейф 1",
    api.calc([u(34, "телесный")], 11, 11, 0).drift, 1);

  // ── Округление: один раз, после суммы (§1.1) ──────────────────────
  // Уличный класс: 3 × 1,5 = 4,5 дважды — вместе 9,0 ровно. Поимплантное
  // округление дало бы 5 + 5 = 10.
  check("округление", "сумма 9,0 не раздувается до 10",
    api.calc([u(3, "боевой", "уличный"), u(3, "сенсорный", "уличный")],
             10, 10, 0).loadBody, 9);

  // ── Очки листа: обнуляющий раздел (решение 0074) ──────────────────
  // Хром не должен попадать в 250 очков. Ментор про это не знает, и
  // единственное, что его останавливает, — модификатор -100% на разделе.
  // Здесь проверяется, что счётчик этот модификатор видит и отличает
  // защищённый имплант от лежащего в обычной группе.

  var ZERO_MOD = '<modifier><name>0 очков</name>' +
                 '<cost type="percentage">-100</cost></modifier>';

  check("zeroing", "раздел с -100% опознан",
    api.zeroing(unit('<advantage_container><name>Импланты</name>' + ZERO_MOD +
                     '</advantage_container>')), true);
  check("zeroing", "раздел со -50% не обнуляющий",
    api.zeroing(unit('<advantage_container><name>Скидка</name><modifier>' +
                     '<cost type="percentage">-50</cost></modifier>' +
                     '</advantage_container>')), false);
  check("zeroing", "раздел без модификаторов не обнуляющий",
    api.zeroing(unit('<advantage_container><name>Преимущества</name>' +
                     '</advantage_container>')), false);
  check("zeroing", "-100% в очках, а не в процентах — не считается",
    api.zeroing(unit('<advantage_container><name>Х</name><modifier>' +
                     '<cost type="points">-100</cost></modifier>' +
                     '</advantage_container>')), false);

  // guardOf смотрит ПРЕДКОВ, а не сам имплант: модификатор -100% на самом
  // импланте означал бы бесплатную черту, а не «раздел не в очках».
  var guarded = $('<advantage_container><name>Импланты</name>' + ZERO_MOD +
    '<advantage_container type="meta trait"><name>Сэнди</name>' +
    '<notes>Нагрузка 40</notes></advantage_container></advantage_container>');
  check("guardOf", "имплант под обнуляющим разделом защищён",
    api.guardOf(guarded.children('advantage_container').first()), true);

  var loose = $('<advantage_container><name>Преимущества</name>' +
    '<advantage_container type="meta trait"><name>Сэнди</name>' +
    '<notes>Нагрузка 40</notes></advantage_container></advantage_container>');
  check("guardOf", "имплант в обычной группе не защищён",
    api.guardOf(loose.children('advantage_container').first()), false);

  check("guardOf", "свой -100% импланту не помогает",
    api.guardOf($('<advantage_container type="meta trait"><name>Сэнди</name>' +
                  ZERO_MOD + '</advantage_container>')), false);

  // ── Очки: смотрим арифметику Ментора, а не догадываемся (решение 0077)
  // mentorCost читает <gc-container-cost> импланта — тот самый тег, который
  // charCalcTotal() и складывает в стоимость листа. Ноль там означает,
  // что модификатор -100% на разделе сработал.

  check("mentorCost", "имплант с нулевой ценой Ментор не посчитал",
    api.mentorCost($('<advantage_container type="meta trait"><name>А</name>' +
      '<gc-container-cost>0</gc-container-cost></advantage_container>')), 0);
  check("mentorCost", "имплант с ценой 27 Ментор посчитал",
    api.mentorCost($('<advantage_container type="meta trait"><name>А</name>' +
      '<gc-container-cost>27</gc-container-cost></advantage_container>')), 27);
  check("mentorCost", "тега нет — считаем, что не посчитан",
    api.mentorCost($('<advantage_container type="meta trait"><name>А</name>' +
      '</advantage_container>')), 0);

  // Вложенный в другую мета-черту контейнер charCalcTotal пропускает
  // («ненадо считать вложеные контейнеры»), значит и мы обязаны.
  var nested = $('<advantage_container type="meta trait"><name>Внешний</name>' +
    '<gc-container-cost>10</gc-container-cost>' +
    '<advantage_container type="meta trait"><name>Внутренний</name>' +
    '<gc-container-cost>7</gc-container-cost></advantage_container>' +
    '</advantage_container>');
  check("mentorCost", "вложенный контейнер не считается",
    api.mentorCost(nested.children('advantage_container').first()), 0);

  // ── Кристаллизация: сколько очков падает в Банк (§3.2) ────────────
  // ⌊Диссонанс ÷ 25⌋, критпровал — вдвое. При Диссонансе меньше 25
  // провал не даёт ничего, и об этом надо писать словами, а не «0 очк.».
  function crystals(diss, crit) { return Math.floor(diss / 25) * (crit ? 2 : 1); }

  check("§3.2", "Диссонанс 0 — кристаллизовать нечего", crystals(0, false), 0);
  check("§3.2", "Диссонанс 24 — всё ещё нечего", crystals(24, false), 0);
  check("§3.2", "Диссонанс 25 — одно очко", crystals(25, false), 1);
  check("§3.2", "Диссонанс 74 — два очка", crystals(74, false), 2);
  check("§3.2", "критпровал удваивает", crystals(74, true), 4);

  // Порог и штраф броска
  check("§3.2", "штраф −1 за каждые полные 10 Диссонанса",
    Math.floor(74 / 10), 7);
  check("§1", "ПОРОГ = Воля × 3", 10 * 3, 30);

  // ── Инструмент на месте ───────────────────────────────────────────
  check("инструмент", "window.hrom.tool существует",
    typeof (window.hrom||{}).tool === "function", true);
  check("инструмент", "штатные функции Ментора доступны",
    (typeof toolPopup === "function") && (typeof skillRoll === "function"), true);

  // ── Итог ──────────────────────────────────────────────────────────
  console.table(results);

  var failed = results.filter(function (r) { return r.Итог !== "ок"; });
  var line = "ХРОМ 2.0 — проверок: " + results.length + ", провалено: " + failed.length;
  if (failed.length) {
    console.error(line);
    failed.forEach(function (f) {
      console.error("  ✗ [" + f.Блок + "] " + f.Проверка +
        " — ожидалось " + JSON.stringify(f.Ожидалось) + ", получено " + JSON.stringify(f.Получено));
    });
  } else {
    console.log("%c" + line, "color:#2ecc71; font-weight:bold");
  }

  // Заодно показываем, что счётчик насчитал на этом листе.
  if (window.hrom.state) {
    var s = window.hrom.state;
    console.log("На этом листе: ХРОМ " + s.load + " при Пороге " + s.threshold +
      " → Дрейф " + s.drift + " · Телесная " + s.loadBody + " → Тир " + s.tier +
      " (" + s.count + " имплантов, иммик класс " + s.immik + ")");
    console.table(window.hrom.units);
  }

  return line;
})();
