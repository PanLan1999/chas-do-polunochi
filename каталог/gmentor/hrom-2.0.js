// ЧАС ДО ПОЛУНОЧИ — счётчик Хрома 2.0 для листа GMentor.
//
// Куда вставлять: поле Custom JS на листе. Ментор выполняет этот код после
// каждого пересчёта, поэтому панель обновляется сама.
//
// Формулы — решение 0045. ДВА независимых счёта, и только один из них
// с множителями:
//
//   РАССУДОК (правила/03-kiberpsihoz.md)
//   ХРОМ   = Σ очковой стоимости имплантов — БЕЗ единого множителя
//   ПОРОГ  = Воля × 3            (Thaum 77: умолчание 30 при Воле 10)
//   ДРЕЙФ  = ⌈(ХРОМ − ПОРОГ) ÷ 25⌉, минимум 0
//
//   ТЕЛО (правила/07-ottorzhenie.md)
//   Телесная Нагрузка = Σ (очки импланта × множитель КЛАССА хрома)
//   Телесный порог    = HT × 4 + бонус иммика
//   Тир               = ⌈Телесное превышение ÷ 25⌉
//
// Решение 0045 убрало веса категорий (MIND_WEIGHT). Это был множитель
// на КАЖДЫЙ имплант, и полученное число нигде не печаталось — из-за него
// лист нельзя было посчитать вручную. Категория осталась: она выбирает
// дугу распада сравнением пяти сумм, без арифметики.
//
// Телу безразлично, зачем в нём деталь, но не безразлично, как она сделана.
// Рассудку безразлично и то, и другое: он считает, сколько всего.
//
// ## Откуда берётся стоимость импланта — четыре источника по убыванию доверия
//
// 1. «N очк.» в заметке — так помечает библиотека кампании: «ТУ10. 18 очк.
//    $12 000. КЛ4.» Цифра книжная, посчитана в implants.yaml. Слово
//    «Нагрузка N» тоже понимается и стоит первым: библиотека его больше
//    не пишет (решение 0079 — Хром 2.0 из неё убран целиком), но игрок
//    вправе проставить число руками, и написанное на листе главнее
//    посчитанного.
// 2. «N points» в заметке — так помечают библиотеки самого Ментора
//    (Ultra-Tech и переводы): «TL10. 49 points. $50,000. LC2.»
// 3. Сумма <gc-cost> вложенных черт — то, что Ментор насчитал сам.
// 4. Свой расчёт по base_points / points_per_level / levels / modifier,
//    если Ментор ещё не считал или посчитал в ноль.
//
// Четвёртый пункт появился не от хорошей жизни: на живом листе gc-cost
// читался пустым, и Нагрузка вырождалась в «минимум 2 × число имплантов».
//
// ## Откуда берётся КАТЕГОРИЯ — из <categories> или из заметки
//
// Категория распада («боевой», «телесный», «сенсорный», «нейро»,
// «социальный») выбирает дугу §2: побеждает та, у которой сумма очков
// больше. До решения 0079 её проставляла библиотека кампании; теперь
// библиотека — обычная библиотека GURPS, и категории в ней нет.
//
// Поэтому читаем два места: штатные <categories> контейнера (там она
// по-прежнему стоит у имплантов из чужих библиотек и у тех, кому её
// проставил ГМ) и заметку импланта — тем же способом, что и класс хрома.
// Не нашли ни там, ни там — дуга не определяется, и панель честно пишет
// «—», а не выбирает наугад.
//
// ## Откуда берётся КЛАСС — его в библиотеке нет и быть не может
//
// Класс выбирается при покупке, а не в каталоге: одну и ту же железку берут
// и у мясника через стенку, и в орбитальной клинике. Поэтому игрок дописывает
// его в заметку импланта на своём листе — любым из слов:
//
//   уличный · стандартный · персональный · военный · шедевральный
//
// Без пометки имплант считается стандартным (×1,0) — самое безобидное
// умолчание: оно не даёт скидки и не наказывает.
//
// ## Откуда берётся ИММИК — из черты с таким словом в имени или заметке
//
// «Иммик III», «Кибермайт, класс 3», «иммуносупрессор класс II» — понимаются
// все три написания, класс римский или арабский. Берётся наибольший
// найденный: два курса разом не пьют, а если на листе осталась старая
// строка — считаем по лучшему из заявленных.
//
// ## Единица подсчёта — один имплант
//
// §1.1 считает не общей суммой: отрицательная стоимость идёт как 0,
// и за каждый имплант капает минимум 2 очка. Поэтому единица — контейнер
// `type="meta trait"`, которым Ментор размечает отдельный имплант.
// Группа вроде «Импланты» сама не считается, её считают дети.
//
// ## Очки персонажа: хром в них не входит, и это доказано кодом Ментора
//
// Импланты стоят 0 очков персонажа (решение 0001). Останавливает Ментор
// модификатор -100% на контейнере «Импланты» из шаблона
// каталог/gmentor/shablon-personazha.xml, и работает он вот почему —
// advantages.js, calcAdvantage() (решение 0077):
//
//   $(obj).parents("advantage_container").each(function () {
//     $(this).find(">modifier>cost").each(function () {
//       multiplier *= ($(this).int()/100 + 1);
//     });
//   });
//   var res = modifiedBasePoints * multiplier;      // при -100% → 0
//
// То есть каждая черта множится на модификаторы ВСЕХ предков-контейнеров.
// А character.js, charCalcTotal(), пропускает всё, что лежит внутри
// advantage_container[type], и берёт у контейнеров верхнего уровня их
// <gc-container-cost>. Значит ноль в этом теге и есть «Ментор меня
// не посчитал» — по нему мы и проверяем, а не по догадке.
//
// Лечит модификатор только тот лист, на котором стоит. Имплант,
// перетащенный в обычную группу «Преимущества», тихо съедает очки.
// Поэтому счётчик вычитает такие импланты из spend_points и left_points
// и пишет об этом в панель. Молча цифру не правим: неверное число хуже
// только одним — тем, что о правке не сказали.
//
// ## Инструмент
//
// Панель — сводка. Клик по её заголовку и кнопка «ХРОМ 2.0» в штатной
// сетке инструментов (рядом с «Броском страха») открывают калькулятор
// недельного броска §3.2: 3d против Воли, −1 за каждые полные
// 10 Диссонанса, +класс иммика. Собран той же схемой, что и родные
// калькуляторы Ментора, — см. блок «ИНСТРУМЕНТ» ниже.
//
// ## Чего автоматика не умеет
//
// Переключаемый хром идёт в Нагрузку вполовину, а заменяющая конечность
// стоит минимум 5, а не 2. По разметке листа их не отличить — на глаз.

(function () {
  var LOAD_RE = /Нагрузка\s*(-?\d+)/;
  // «18 очк.» — покрой библиотеки кампании с решения 0079.
  var OCHKI_RE = /(-?\d+)\s*очк/i;
  var POINTS_RE = /(-?\d+)\s*points?\b/i;
  var NAME_HINT = /имплант|киберн|хром/i;
  var CHROME_TRAIT = /^(electrical|maintenance)\b/i;
  var CATEGORIES = ["боевой", "телесный", "сенсорный", "нейро", "социальный"];

  // Решение 0037. Множитель Телесной Нагрузки по классу хрома —
  // зеркально цене: уличный дешевле вдвое и грузит в полтора раза,
  // персональный дороже впятеро и грузит впятеро меньше.
  var CLASS_LOAD = {
    "уличный": 1.5,
    "стандартный": 1.0,
    "персональный": 0.2,
    "военный": 0.2,
    "шедевральный": 0.1
  };
  var CLASS_RE = /(уличн|стандартн|персональн|военн|шедевральн)\w*/i;
  var CLASS_CANON = {
    "уличн": "уличный", "стандартн": "стандартный", "персональн": "персональный",
    "военн": "военный", "шедевральн": "шедевральный"
  };

  // Множитель Порога от Воли. Thaum 77 даёт умолчание 30; Воля 10 × 3 = 30.
  var THRESHOLD_MULT = 3;
  // Шаг Дрейфа. Главная ручка темпа — см. «Настраиваемые числа» в правилах.
  var DRIFT_STEP = 25;

  // Бонус к Телесному порогу по классу препарата — 07-ottorzhenie.md §5.
  var IMMIK_BONUS = { 0: 0, 1: 5, 2: 10, 3: 20, 4: 30 };
  var IMMIK_HINT = /иммик|иммуносупресс/i;
  var ROMAN = { i: 1, ii: 2, iii: 3, iv: 4 };

  // Каталог препаратов §7.4: имя само говорит класс, и это удобнее,
  // чем требовать от игрока дописывать цифру. Слово «иммик» в названии
  // не встречается ни у одного из них — «Кибермайт» его не содержит,
  // и без этой таблицы курс просто не нашёлся бы.
  var DRUGS = [
    [/нейроковордиз/i, 1],
    [/ауготекс/i, 2],
    [/имплантинекс/i, 2],
    [/тетранейросинкрозин/i, 3],
    [/нейросинкрозин/i, 3],
    [/кибермайт|uscms|m-1\b/i, 3],
    [/валькири|cv-15/i, 4],
    [/xeno|ксено/i, 4]
  ];

  // ─────────────────────────────────────────────────────────────────
  // Контейнеры, которые НЕ считать хромом, даже если они похожи.
  // «Имплантированный» — сборник последствий имплантации (Chronic Pain,
  // Bloodlust, Dependency на иммики) плюс «Устойчивость к Имплантам» на +30.
  // Это черта, которая хром компенсирует; считать её Нагрузкой — ошибка.
  var EXCLUDE = ["Имплантированный"];
  // ─────────────────────────────────────────────────────────────────

  // .children() вместо .find(">x"): второй вариант в разных сборках jQuery
  // ведёт себя по-разному, и именно на нём счётчик молча возвращал ноль.
  function childText(obj, tag) {
    return $(obj).children(tag).first().text() || "";
  }

  function notesOf(obj) { return childText(obj, "notes"); }
  function nameOf(obj) { return childText(obj, "name"); }

  function num(text) {
    var value = parseInt(String(text).replace(/\s+/g, ""), 10);
    return isNaN(value) ? 0 : value;
  }

  function isExcluded(obj) {
    var name = nameOf(obj).toLowerCase();
    return EXCLUDE.some(function (bad) {
      return name.indexOf(bad.toLowerCase()) !== -1;
    });
  }

  function isMetaTrait(obj) {
    return ($(obj).attr("type") || "").toLowerCase() === "meta trait";
  }

  function isChrome(obj) {
    var self = $(obj);
    if (isExcluded(self)) return false;
    if (LOAD_RE.test(notesOf(self))) return true;
    if (NAME_HINT.test(nameOf(self))) return true;

    var hit = false;
    self.find("advantage").children("name").each(function () {
      if (CHROME_TRAIT.test($(this).text().trim())) { hit = true; return false; }
    });
    return hit;
  }

  // Класс хрома из заметки или названия. Без пометки — стандартный.
  function classOf(obj) {
    var text = notesOf(obj) + " " + nameOf(obj);
    var hit = text.match(CLASS_RE);
    if (!hit) return "стандартный";
    var stem = hit[1].toLowerCase();
    for (var key in CLASS_CANON) {
      if (stem.indexOf(key) === 0) return CLASS_CANON[key];
    }
    return "стандартный";
  }

  // Стоимость одной черты по обычной формуле GURPS:
  // (база + очковые моды) × (1 + проценты) × множители.
  function ownCost(adv) {
    var self = $(adv);
    var base = num(childText(self, "base_points"));
    var per = num(childText(self, "points_per_level"));
    var levels = num(childText(self, "levels"));
    if (per && !levels) levels = 1;
    var total = base + per * levels;

    var percent = 0, points = 0, multiplier = 1;
    // Только прямые дети: внутри melee_weapon у <default> тоже есть
    // <modifier>, но это модификатор броска, а не стоимости.
    self.children("modifier").each(function () {
      var mod = $(this);
      if ((mod.attr("enabled") || "yes") === "no") return;
      var cost = mod.children("cost").first();
      if (!cost.length) return;
      var value = parseFloat(cost.text());
      if (isNaN(value)) return;
      var kind = cost.attr("type") || "percentage";
      if (kind === "percentage") percent += value;
      else if (kind === "points") points += value;
      else if (kind === "multiplier") multiplier *= value;
    });

    return Math.ceil((total + points) * (1 + percent / 100) * multiplier);
  }

  // Минусы не вычитаются: §1.1 велит считать отрицательную стоимость нулём.
  // Иначе Blindness −50 внутри кибер-глаза уменьшал бы киберпсихоз.
  function sumTraits(unit) {
    var byMentor = 0, byOwn = 0;
    $(unit).find("advantage").each(function () {
      var cost = num(childText(this, "gc-cost"));
      if (cost > 0) byMentor += cost;
      var own = ownCost(this);
      if (own > 0) byOwn += own;
    });
    return byMentor > 0 ? byMentor : byOwn;
  }

  // Минимум 2 очка за любой имплант — §1.1.
  function normalize(value) {
    if (isNaN(value) || value < 0) value = 0;
    return Math.max(2, value);
  }

  // Возвращает [значение, каким источником взято].
  function costOf(unit) {
    var notes = notesOf(unit);

    var mark = notes.match(LOAD_RE);
    if (mark) return [normalize(parseInt(mark[1], 10)), "нагрузка"];

    var ochki = notes.match(OCHKI_RE);
    if (ochki) return [normalize(parseInt(ochki[1], 10)), "очк."];

    var points = notes.match(POINTS_RE);
    if (points) return [normalize(parseInt(points[1], 10)), "points"];

    return [normalize(sumTraits(unit)), "очки"];
  }

  function categoriesOf(obj) {
    var found = $(obj).children("categories").children("category").map(function () {
      return $(this).text().trim();
    }).get();
    // Библиотека кампании категорию распада больше не несёт (решение 0079).
    // Добираем её из заметки — тем же способом, что и класс хрома: игрок
    // дописывает слово, и написанное на листе побеждает молчание каталога.
    var known = found.filter(function (c) { return CATEGORIES.indexOf(c) !== -1; });
    if (!known.length) {
      var text = (notesOf(obj) + " " + nameOf(obj)).toLowerCase();
      CATEGORIES.forEach(function (c) {
        if (text.indexOf(c) !== -1) found.push(c);
      });
    }
    return found;
  }

  // Класс препарата из строки. Понимает три способа записи:
  //   1. имя препарата из каталога §7.4 — «Кибермайт», «XENO»;
  //   2. слово «иммик»/«иммуносупрессор» с классом — «Иммик III»;
  //   3. явное «класс N» рядом с любым из первых двух.
  // Явно указанный класс главнее каталожного: ГМ вправе выдать нестандартную
  // партию, и написанное на листе должно побеждать таблицу.
  // Возвращает 0, если строка не про препараты или класс неизвестен.
  function immikClassOf(text) {
    var known = 0;
    for (var i = 0; i < DRUGS.length; i++) {
      if (DRUGS[i][0].test(text)) { known = DRUGS[i][1]; break; }
    }
    if (!known && !IMMIK_HINT.test(text)) return 0;

    var arabic = text.match(/класс\D{0,3}([1-4])\b/i);
    if (arabic) return parseInt(arabic[1], 10);

    var roman = text.match(/\b(iv|iii|ii|i)\b/i);
    if (roman) {
      var key = roman[1].toLowerCase();
      if (ROMAN[key]) return ROMAN[key];
    }
    return known;
  }

  // Ищет иммик по всему листу и берёт наибольший заявленный класс.
  function findImmik() {
    var best = 0;
    gm("advantage, advantage_container, skill, equipment").each(function () {
      var self = $(this);
      var cls = immikClassOf(nameOf(self) + " " + notesOf(self));
      if (cls > best) best = cls;
    });
    return best;
  }

  function collect() {
    var units = [];
    var declared = 0;

    gm("advantage_container").each(function () {
      var self = $(this);

      var chrome = isChrome(self);
      var insideChrome = self.parents("advantage_container").filter(function () {
        return isChrome(this);
      }).length > 0;
      if (!chrome && !insideChrome) return;

      // Группа с мета-трейтами внутри сама не считается — считают дети.
      var hasMetaKids = self.find("advantage_container").filter(function () {
        return isMetaTrait(this);
      }).length > 0;
      if (hasMetaKids) {
        // Но если на группе проставлена своя цифра, запомним её: расхождение
        // с посчитанным по имплантам — повод перепроверить лист руками.
        var notes = notesOf(self);
        var own = notes.match(LOAD_RE) || notes.match(POINTS_RE);
        if (own) declared += parseInt(own[1], 10) || 0;
        return;
      }

      if (!isMetaTrait(self) && !chrome) return;

      var insideMeta = self.parents("advantage_container").filter(function () {
        return isMetaTrait(this);
      }).length > 0;
      if (insideMeta) return;

      var pair = costOf(self);
      units.push({
        name: nameOf(self) || "без имени",
        value: pair[0],
        source: pair[1],
        categories: categoriesOf(self),
        cls: classOf(self),
        // Сам узел нужен, чтобы потом спросить, лежит ли имплант
        // под обнуляющим разделом. Решение 0074.
        node: self
      });
    });

    // Отдельные черты с пометкой Нагрузки вне хром-контейнеров.
    gm("advantage").each(function () {
      var self = $(this);
      var mark = notesOf(self).match(LOAD_RE);
      if (!mark) return;
      var insideChrome = self.parents("advantage_container").filter(function () {
        return isChrome(this);
      }).length > 0;
      if (insideChrome) return;

      units.push({
        name: nameOf(self) || "без имени",
        value: normalize(parseInt(mark[1], 10)),
        source: "нагрузка",
        categories: categoriesOf(self),
        cls: classOf(self),
        node: self
      });
    });

    return { units: units, declared: declared };
  }

  function calc(units, ht, will, immik) {
    var raw = 0, body = 0;
    var byCategory = {};
    var bySource = {};
    var byClass = {};

    units.forEach(function (unit) {
      var mult = CLASS_LOAD[unit.cls];
      if (mult === undefined) mult = 1.0;

      raw += unit.value;
      body += unit.value * mult;

      bySource[unit.source] = (bySource[unit.source] || 0) + unit.value;
      byClass[unit.cls] = (byClass[unit.cls] || 0) + unit.value;

      // Доминанта считается по ХРОМу: дуга — про то, чего в тебе больше.
      (unit.categories || []).forEach(function (c) {
        if (CATEGORIES.indexOf(c) === -1) return;
        byCategory[c] = (byCategory[c] || 0) + unit.value;
      });
    });

    // Округление вверх один раз, после суммирования, а не на каждом импланте.
    body = Math.ceil(body);

    immik = immik || 0;
    var immikBonus = IMMIK_BONUS[immik] || 0;
    var bodyLimit = ht * 4 + immikBonus;
    var threshold = will * THRESHOLD_MULT;
    var bodyOver = Math.max(0, body - bodyLimit);
    var over = Math.max(0, raw - threshold);

    var dominant = "", best = 0;
    Object.keys(byCategory).forEach(function (c) {
      if (byCategory[c] > best) { best = byCategory[c]; dominant = c; }
    });

    return {
      load: raw,
      loadBody: body,
      immik: immik,
      immikBonus: immikBonus,
      bodyLimit: bodyLimit,
      threshold: threshold,
      bodyOver: bodyOver,
      over: over,
      tier: Math.ceil(bodyOver / 25),
      drift: Math.ceil(over / DRIFT_STEP),
      dominant: dominant,
      dominantValue: best,
      bySource: bySource,
      byClass: byClass,
      count: units.length
    };
  }

  // ═══════════════════════════════════════════════════════════════════
  // ОЧКИ ЛИСТА: почему хром в них не должен попадать и что делать, если попал
  //
  // Импланты покупаются за деньги и стоят 0 очков персонажа (решение 0001),
  // а Ментор про это не знает и складывает любые base_points в «Итого».
  // Штатное лекарство — контейнер «Импланты» с модификатором -100%
  // (см. каталог/gmentor/shablon-personazha.xml): Ментор обнуляет стоимость
  // всего, что внутри. Приём взят с живого листа, где он работает.
  //
  // Но лечит он только тот лист, на котором стоит. Игрок, перетащивший
  // имплант в обычную группу «Преимущества», получает тихо завышенное
  // «Итого» и узнаёт об этом на сверке перед игрой. Поэтому здесь два шага:
  //
  //   1. посмотреть, лежит ли имплант под обнуляющим контейнером;
  //   2. если нет — вычесть его из показанного «Итого» и СКАЗАТЬ об этом,
  //      а не молча подправить цифру.
  //
  // Вычитаем только незащищённые: обнулённые Ментор уже не посчитал,
  // и вычесть их второй раз значило бы занизить лист.

  // Контейнер считается обнуляющим, если несёт модификатор со стоимостью
  // -100% и больше. Ищем именно у предков, а не у самого импланта:
  // на импланте такой модификатор означал бы бесплатную черту, а не
  // «этот раздел не в очках».
  function zeroing(obj) {
    var found = false;
    $(obj).children("modifier").each(function () {
      var cost = $(this).children("cost");
      var type = (cost.attr("type") || "").toLowerCase();
      if (type === "percentage" && num(cost.text()) <= -100) { found = true; }
    });
    return found;
  }

  function guardOf(unit) {
    return $(unit).parents("advantage_container").filter(function () {
      return zeroing(this);
    }).length > 0;
  }

  // Имена полей взяты не на глаз, а из character.js самого Ментора,
  // функция charCalcTotal() (решение 0077):
  //
  //   gm("spend_points").text(totalCost)              ← ПОТРАЧЕНО, «Итого»
  //   gm("left_points").text(totalPoints - totalCost) ← ОСТАЛОСЬ
  //   var totalPoints = gm("total_points").int() + gm("earn_points").int()
  //
  // total_points и earn_points — ВВОД: это бюджет, который игрок вписал
  // руками, и он сохраняется в лист. Писать в них нельзя ни при каких
  // обстоятельствах; прежняя редакция этого файла подбирала селектор
  // списком, где total_points стоял раньше spend_points, — и на листе
  // с незащищённым имплантом затёрла бы игроку бюджет.
  // ВАЖНО: <spend_points> на листе персонажа может не быть вовсе.
  // character.js, charAddMisingTags(): для персонажа заводятся только
  // total_points и earn_points —
  //
  //   addTagIfNotExists("total_points", ">character>", …, "100");
  //   addTagIfNotExists("earn_points",  ">character>", …, "0");
  //
  // а spend_points добавляется ТОЛЬКО в ветке шаблона:
  //
  //   addTagIfNotExists("spend_points", ">template-fix>", …);
  //
  // На персонаже он есть, лишь если лежал в сохранённом XML. Зато
  // <left_points> charRenderTotal() создаёт всегда (class='nosave').
  // Поэтому потраченное берём из spend_points, если он есть, а иначе
  // считаем как бюджет минус остаток. Решение 0078.
  function field(name) {
    var node = gm(name);
    return (node && node.length) ? node.first() : null;
  }

  function budget() {
    return num(gm("total_points").text()) + num(gm("earn_points").text());
  }

  // Посчитал ли Ментор этот имплант в стоимость листа. Не гадаем по
  // модификаторам, а СМОТРИМ его же арифметику: charCalcTotal() пропускает
  // всё, что лежит внутри advantage_container[type], а для контейнеров
  // верхнего уровня берёт их <gc-container-cost>. Значит ноль в этом
  // теге и есть «Ментор меня не посчитал».
  //
  // Ноль там появляется от модификатора -100% на разделе: calcAdvantage()
  // в advantages.js множит стоимость каждой черты на произведение
  // (cost/100 + 1) по ВСЕМ вышестоящим контейнерам.
  function mentorCost(unit) {
    var self = $(unit);
    if (self.parents("advantage_container[type]").length) return 0;
    return num(self.children("gc-container-cost").text());
  }

  // Итог по очкам. Ничего не трогает, только собирает картину.
  function pointsState(units) {
    var loose = [], looseSum = 0, guarded = 0, unguardedButZero = 0;
    units.forEach(function (u) {
      var counted = mentorCost(u.node);
      if (!counted) {
        guarded += u.value;
        if (!guardOf(u.node)) unguardedButZero += u.value;
        return;
      }
      loose.push(u.name);
      looseSum += counted;
    });

    var spentNode = field("spend_points");
    var leftNode = field("left_points");
    var left = leftNode ? num(leftNode.text()) : null;
    var spent = spentNode ? num(spentNode.text())
              : (left === null ? null : budget() - left);

    return {
      guarded: guarded,
      unguardedButZero: unguardedButZero,
      loose: loose,
      looseSum: looseSum,
      spentNode: spentNode,
      leftNode: leftNode,
      derived: !spentNode,          // потраченное посчитано, а не прочитано
      spent: spent,
      left: left,
      fixed: spent === null ? null : spent - looseSum
    };
  }

  // Правит «Итого» и «Осталось» — только их, и только когда есть что
  // править. Цифра, изменённая молча, хуже неверной, поэтому на обоих
  // полях остаётся title с объяснением.
  function applyTotal(pts) {
    if (!pts.looseSum) return false;
    var note = "Хром 2.0: вычтено " + pts.looseSum +
      " очков имплантов вне обнуляющего раздела (решение 0001)";
    var touched = false;
    if (pts.spentNode) {
      pts.spentNode.text(String(pts.fixed)).attr("title", note);
      touched = true;
    }
    if (pts.leftNode && pts.left !== null) {
      pts.leftNode.text(String(pts.left + pts.looseSum)).attr("title", note);
      touched = true;
    }
    return touched;
  }

  // Строка «Очки» в панели. Три исхода, и каждый надо назвать словами:
  // всё в порядке · мы поправили · поправить не смогли.
  function pointsRow(pts) {
    if (!pts) return "";

    if (pts.spent === null) {
      return "<div style='margin-top:4px; color:#c0392b; font-size:85%;'>" +
        "Ни <b>spend_points</b>, ни <b>left_points</b> на листе нет — " +
        "очки не проверены. Лист ещё ни разу не пересчитывался?" +
        "</div>";
    }

    if (!pts.looseSum) {
      return "<div style='margin-top:4px; opacity:.55; font-size:85%;'>" +
        "Потрачено очков: " + pts.spent +
        (pts.derived ? " (бюджет минус остаток)" : "") +
        " · хром в них не входит" +
        (pts.guarded ? " (" + pts.guarded + " обнулено разделом)" : "") +
        "</div>";
    }

    var names = pts.loose.slice(0, 4).join(", ") +
      (pts.loose.length > 4 ? " и ещё " + (pts.loose.length - 4) : "");
    return "<div style='margin-top:4px; color:#c0392b; font-size:85%;'>" +
      "Потрачено: " + pts.fixed + " (лист насчитал " + pts.spent + ", вычтено " +
      pts.looseSum + ")<br>" +
      pts.loose.length + " имплантов лежат вне обнуляющего раздела и съедают " +
      "очки персонажа: " + names + ".<br>" +
      "Перенеси их в группу «Импланты» с модификатором −100 % — " +
      "она есть в шаблоне каталог/gmentor/shablon-personazha.xml." +
      "</div>";
  }

  function render(state, units) {
    var alarm = state.tier > 0 || state.drift > 0;
    var accent = alarm ? "#c0392b" : "var(--color-main)";

    function row(label, value, hint) {
      return "<div style='display:flex; justify-content:space-between; gap:12px;'>" +
        "<span style='opacity:.75'>" + label + "</span>" +
        "<b title='" + (hint || "") + "'>" + value + "</b></div>";
    }

    var source = state.count
      ? state.count + " имплантов · " + Object.keys(state.bySource).map(function (k) {
          return k + " " + state.bySource[k];
        }).join(", ")
      : "хром не найден";

    var classes = Object.keys(state.byClass).map(function (k) {
      return k + " " + state.byClass[k];
    }).join(", ");

    var breakdown = units.map(function (u) {
      return u.name + ": " + u.value + " (" + u.cls + ")";
    }).join("\n");

    var immikLine = state.immik
      ? "иммик класс " + state.immik + " → порог +" + state.immikBonus
      : "без курса — порог голый";

    var html =
      "<hrom-panel class='nosave' style=\"" +
      "display:block; margin:8px 0; padding:8px 10px; font-size:90%;" +
      "border:1px solid var(--color-border); border-left:4px solid " + accent + ";" +
      "background:var(--color-bg); color:var(--color-text);\">" +
      "<div class='hrom-open' style='font-weight:700; margin-bottom:4px; color:" +
      accent + "'>ХРОМ 2.0 <span style='font-weight:400; opacity:.6'>— открыть</span></div>" +
      row("ХРОМ", state.load, breakdown) +
      row("ПОРОГ", state.threshold, "Воля × " + THRESHOLD_MULT) +
      row("ДРЕЙФ", state.drift + (state.over ? " (превышение " + state.over + ")" : ""),
          "⌈превышение ÷ " + DRIFT_STEP + "⌉ — прирост Диссонанса за месяц, Дрейф×1d") +
      row("Телесная Нагрузка", state.loadBody, "с множителем класса: " + (classes || "—")) +
      row("Телесный порог", state.bodyLimit, "HT × 4 + иммик") +
      row("Тир", state.tier + (state.bodyOver ? " (превышение " + state.bodyOver + ")" : ""),
          "отторжение, правила/07-ottorzhenie.md") +
      (state.dominant ? row("Доминанта", state.dominant + " (" + state.dominantValue + ")", "дуга распада") : "") +
      pointsRow(state.points) +
      (state.declared && state.declared !== state.load
        ? "<div style='margin-top:4px; color:#c0392b; font-size:85%;'>на группе заявлено " +
          state.declared + ", посчитано " + state.load + " — цифры расходятся</div>"
        : "") +
      "<div style='margin-top:4px; opacity:.55; font-size:85%;'>" + source + "</div>" +
      "<div style='opacity:.55; font-size:85%;'>" + immikLine + "</div>" +
      "</hrom-panel>";

    // Панель помечена nosave, поэтому в сохранённый XML листа не попадёт.
    gm("hrom-panel").remove();
    gm("character>profile").after(html);

    // Клик по заголовку панели открывает инструмент. Класс gc-tool-click
    // тут НЕ годится: его обработчик (character.js, конец calcCharacter)
    // уводит в makeToolRoll, а тот разбирает предка и для нашего тега
    // свалится в toolSkillRoll. Вешаем своё.
    gm("hrom-panel .hrom-open")
      .css("cursor", "pointer")
      .attr("title", "Открыть инструмент «Хром 2.0»")
      .off("click.hrom").on("click.hrom", function () { hromTool(); });
    installToolButton();
  }

  // ═══════════════════════════════════════════════════════════════════
  // ИНСТРУМЕНТ «ХРОМ 2.0» — как штатные инструменты Ментора
  //
  // Ментор строит свои калькуляторы («Бросок страха», «Прыжки», «Расчёт
  // повреждений») одной и той же схемой, и она нам доступна целиком:
  //
  //   toolPopup(html, "Закрыть", null, null, null, onShow)
  //       обёртка над modalPopup(message, okText, cancelText, okCb,
  //       cancelCb, initializationCb) + класс tool-popup;
  //   <var class='editable spinner spinner-positive'>  — синие числа;
  //   <line> · <note-block>                           — строка и серая врезка;
  //   <skill-roll></skill-roll>                       — место под синюю кость;
  //   <skill-results></skill-results>                 — куда падают броски;
  //   skillRoll(level, место, cb)                     — 3d с книжными критами.
  //
  // В onShow вешается пересчёт на любое изменение:
  //   $("modalpopup .editable,modalpopup input,modalpopup select")
  //     .on("change keyup", calcIt);
  //
  // Считаем недельный бросок §3.2 правила/03-kiberpsihoz.md:
  // 3d против Воли, −1 за каждые полные 10 Диссонанса, +класс иммика.
  // Бросок нужен, только если Диссонанс больше Порога; при 125+
  // кристаллизация идёт без броска вовсе.

  function has(fn) { return typeof window[fn] === "function"; }

  function hromTool() {
    if (!has("toolPopup") || !has("skillRoll")) {
      alert("Инструменты Ментора не найдены: tools.js не загружен.");
      return;
    }
    var st = (window.hrom && window.hrom.state) || {};
    var will = gm("will_result").int() || 10;
    var immik = st.immik || 0;
    var discordBtn = (typeof toolsDiscordButtonHtml !== "undefined")
      ? toolsDiscordButtonHtml : "";

    function opt(v, cur, label) {
      return "<option value='" + v + "'" + (v === cur ? " selected" : "") +
        ">" + label + "</option>";
    }

    var immikOptions = "";
    [0, 1, 2, 3, 4].forEach(function (k) {
      immikOptions += opt(k, immik, k === 0 ? "без курса"
        : "класс " + k + " (+" + k + " к броску, +" + IMMIK_BONUS[k] + " к Телесному порогу)");
    });

    var html =
      "<tool>" + discordBtn +
      "<span style='position:absolute; right:20px; opacity:.6;'>Хром 2.0 · §3.2</span>" +
      "<h2><i class='i icon-gurps'></i> ХРОМ 2.0</h2>" +

      "<line>ХРОМ: <var id='h_chrome' class='editable spinner spinner-positive'>" +
        (st.load || 0) + "</var>" +
      " &nbsp; Телесная Нагрузка: <var id='h_body' class='editable spinner spinner-positive'>" +
        (st.loadBody || 0) + "</var>" +
      "<note-block>Это две РАЗНЫЕ суммы: рассудок считает очки как есть, " +
      "тело — с множителем класса хрома. Поэтому и правятся порознь: " +
      "прикинул «а если поставлю ещё 30 очков уличного» — подвинь обе.</note-block></line>" +
      "<line>Воля: <var id='h_will' class='editable spinner spinner-positive'>" +
        will + "</var>" +
      " &nbsp; HT: <var id='h_ht' class='editable spinner spinner-positive'>" +
        (gm("HT_result").int() || 10) + "</var></line>" +

      "<line><b>ДИССОНАНС</b>: <var id='h_diss' class='editable spinner spinner-positive'>0</var>" +
      "<note-block>Единственное число, которое бегает за столом. Копится " +
      "Дрейфом каждый месяц и рывками — от операций, боёв и взлома мозга.</note-block></line>" +

      "<line>Иммик: <select id='h_immik'>" + immikOptions + "</select></line>" +
      "<line>Прочие модификаторы <var id='h_mod' class='editable spinner'>0</var></line>" +

      "<note-block id='h_out'></note-block>" +
      "<line><skill-roll></skill-roll>" +
      ((typeof toolsDiscordHiddenHtml !== "undefined") ? toolsDiscordHiddenHtml : "") +
      "<skill-results></skill-results></line>" +
      "</tool>";

    function calcIt() {
      var chrome = $("#h_chrome").int();
      var w = $("#h_will").int();
      var ht = $("#h_ht").int();
      var diss = $("#h_diss").int();
      var cls = parseInt($("#h_immik").val(), 10) || 0;
      var mod = $("#h_mod").int();

      var body = $("#h_body").int();
      var dominant = (window.hrom || {}).state || {};
      var bodyLimit = ht * 4 + (IMMIK_BONUS[cls] || 0);
      var tier = Math.max(0, Math.ceil((body - bodyLimit) / DRIFT_STEP));
      var threshold = w * THRESHOLD_MULT;
      var drift = Math.max(0, Math.ceil((chrome - threshold) / DRIFT_STEP));
      var penalty = Math.floor(diss / 10);
      var res = w - penalty + cls + mod;
      var needRoll = diss > threshold && diss < 125;
      var crystals = Math.floor(diss / 25);

      var lines =
        "ПОРОГ = Воля × " + THRESHOLD_MULT + " = <b>" + threshold + "</b>" +
        " &nbsp;·&nbsp; ДРЕЙФ = ⌈(" + chrome + " − " + threshold + ") ÷ " +
        DRIFT_STEP + "⌉ = <b>" + drift + "</b> в месяц<br>" +
        "Телесный порог = HT × 4 + иммик = <b>" + bodyLimit + "</b>" +
        " &nbsp;·&nbsp; Телесная Нагрузка <b>" + body + "</b>" +
        " → Тир <b>" + tier + "</b><br>" +
        "Бросок: Воля " + w + " − " + penalty + " за Диссонанс" +
        (cls ? " + " + cls + " иммик" : "") +
        (mod ? (mod > 0 ? " + " : " − ") + Math.abs(mod) + " прочее" : "") +
        " = <b>" + res + "</b><br>";

      if (diss >= 125) {
        lines += "<b style='color:#c0392b'>Диссонанс 125+: кристаллизация " +
          "без броска (H148).</b> В Банк дуги падает " + crystals +
          " очк., Диссонанс станет " + (diss - 25 * crystals) + ".";
      } else if (diss <= threshold) {
        lines += "Диссонанс " + diss + " не выше Порога " + threshold +
          " — <b>бросать не нужно</b>. Кость ниже бросит внеочередную " +
          "проверку, если ГМ её потребовал (§3.2).";
      } else {
        lines += "Провал: в Банк дуги <b>" + crystals +
          " очк.</b>, Диссонанс упадёт до <b>" + (diss - 25 * crystals) +
          "</b> (критпровал — вдвое).";
      }
      if (dominant.dominant) {
        lines += "<br>Дуга распада — <b>" + dominant.dominant + "</b> (" +
          dominant.dominantValue + ").";
      }
      $("#h_out").html(lines);

      $("modalpopup skill-roll")
        .html("<gc-skill-roll class='discord-color' title='" +
          (needRoll ? "Недельный бросок §3.2"
                    : "Бросок не требуется — внеочередная проверка") +
          "'>" + res + "</gc-skill-roll>");
      $("modalpopup skill-roll gc-skill-roll").click(function () {
        skillRoll(res, $("modalpopup skill-results"), function (obj) {
          var margin = parseInt($(obj).attr("success"), 10);
          if (!(margin > 0)) return;                       // успех — держится
          var crit = $(obj).hasClass("crit-fail") ? 2 : 1;
          var got = crystals * crit;

          // Провал сам по себе ничего не даёт: кристаллизуется ⌊Диссонанс÷25⌋,
          // и при Диссонансе меньше 25 это ноль. Печатать «0 очк., 0 → 0» —
          // мусор, из-за которого не видно настоящих строк.
          if (!got) {
            $(obj).append("<p>Провал, но кристаллизовать нечего: " +
              "Диссонанс " + diss + " меньше 25 (§3.2).</p>");
            return;
          }
          $(obj).append("<p>Кристаллизация: <b>" + got +
            " очк.</b> в Банк дуги" +
            (dominant.dominant ? " («" + dominant.dominant + "»)" : "") +
            ", Диссонанс " + diss + " → <b>" + Math.max(0, diss - 25 * got) +
            "</b>.</p>");
        });
        if (typeof textualizeAndSendToDiscord === "function") {
          textualizeAndSendToDiscord($("modalpopup skill-results"),
            "Хром 2.0 — недельный бросок против " + res);
        }
      });
    }

    toolPopup(html, "Закрыть", null, null, null, function () {
      $("modalpopup").addClass("max-height");
      $("modalpopup .editable,modalpopup input,modalpopup select")
        .on("change keyup", calcIt);
      if (typeof bindEvents === "function") bindEvents();
      calcIt();
    });
  }

  // Кнопка в штатной сетке инструментов. Разметка на листе своя:
  //   <span class="tools"> … <div class="hide-when-custom-lib gurps-tools">
  //   <button onClick="toolFearCheck()" class="button-thin secondary">…
  // Кладём рядом, тем же классом, чтобы выглядело как родное.
  function installToolButton() {
    if ($("#hrom-tool-btn").length) return;
    var place = $(".gurps-tools");
    if (!place.length) place = $("span.tools");
    if (!place.length) return;
    var btn = $("<button id='hrom-tool-btn' class='button-thin secondary not-roll' " +
      "title='Хром 2.0: пороги, Дрейф, Тир и недельный бросок'>" +
      "<i class='i icon-gurps'></i> <label><b>ХРОМ</b> 2.0</label></button>");
    btn.on("click", function () { hromTool(); });
    place.append(btn);
  }

  function run() {
    var found = collect();
    var state = calc(found.units,
                     gm("HT_result").int() || 10,
                     gm("will_result").int() || 10,
                     findImmik());
    state.declared = found.declared;

    // Очки считаем ПОСЛЕ Ментора: наш код выполняется в самом конце
    // его пересчёта, за charCalcTotal(), — так написано в справке к полю
    // Custom JS. Значит «Итого» уже посчитано и его можно поправить.
    state.points = pointsState(found.units);
    state.points.applied = applyTotal(state.points);

    render(state, found.units);
    return { state: state, units: found.units };
  }

  var result = run();

  // Наружу — чтобы можно было проверить из консоли и прогнать тесты.
  window.hrom = {
    state: result.state,
    units: result.units,
    recount: run,
    tool: hromTool,
    api: {
      normalize: normalize,
      ownCost: ownCost,
      costOf: costOf,
      calc: calc,
      isChrome: isChrome,
      isMetaTrait: isMetaTrait,
      classOf: classOf,
      immikClassOf: immikClassOf,
      zeroing: zeroing,
      guardOf: guardOf,
      mentorCost: mentorCost,
      pointsState: pointsState
    }
  };
})();
