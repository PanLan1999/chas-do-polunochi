// ЧАС ДО ПОЛУНОЧИ — счётчик Хрома 2.0 для листа GMentor.
//
// Куда вставлять: поле Custom JS на листе. Ментор выполняет этот код после
// каждого пересчёта, поэтому панель обновляется сама.
//
// Формулы — правила/03-kiberpsihoz.md §1, редакция решения 0037.
// Нагрузок ДВЕ, и считаются они по-разному:
//
//   Телесная Нагрузка = Σ (Нагрузка импланта × множитель КЛАССА хрома)
//   Разумная Нагрузка = Σ (Нагрузка импланта × вес КАТЕГОРИИ)
//   Телесный порог    = HT × 4 + бонус иммика
//   Разумный порог    = Воля × 4
//   Тир               = ⌈Телесное превышение ÷ 25⌉
//   Дрейф             = ⌈Разумное превышение ÷ 25⌉
//
// Смысл разделения: телу безразлично, зачем в нём деталь, но не безразлично,
// как она сделана. Рассудку наоборот — важно, что лезет в голову, и всё
// равно, ровный ли шов. Деньги покупают тело, но не разум.
//
// ## Откуда берётся стоимость импланта — четыре источника по убыванию доверия
//
// 1. «Нагрузка N» в заметке — так помечает библиотека кампании, цифра
//    посчитана в implants.yaml.
// 2. «N points» в заметке — так помечают библиотеки самого Ментора
//    (Ultra-Tech и переводы): «TL10. 49 points. $50,000. LC2.»
// 3. Сумма <gc-cost> вложенных черт — то, что Ментор насчитал сам.
// 4. Свой расчёт по base_points / points_per_level / levels / modifier,
//    если Ментор ещё не считал или посчитал в ноль.
//
// Четвёртый пункт появился не от хорошей жизни: на живом листе gc-cost
// читался пустым, и Нагрузка вырождалась в «минимум 2 × число имплантов».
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
// ## Чего автоматика не умеет
//
// Переключаемый хром идёт в Нагрузку вполовину, а заменяющая конечность
// стоит минимум 5, а не 2. По разметке листа их не отличить — на глаз.

(function () {
  var LOAD_RE = /Нагрузка\s*(-?\d+)/;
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

  // Вес категории в Разумную Нагрузку. Сумма пяти = 5,0, среднее = 1,0:
  // у персонажа с ровным набором обе Нагрузки совпадут.
  var MIND_WEIGHT = {
    "нейро": 1.5,
    "сенсорный": 1.25,
    "социальный": 1.0,
    "боевой": 0.75,
    "телесный": 0.5
  };

  // Бонус к Телесному порогу по классу препарата — §7.1.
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

  // Вес категории для Разумной Нагрузки. Категорий у импланта несколько
  // («Хром 2.0», «боевой», «Руки») — берём ту, что из пятёрки §2.
  // Категории нет вовсе — вес 1,0: не наказываем за неразмеченный лист.
  function mindWeightOf(categories) {
    for (var i = 0; i < categories.length; i++) {
      var w = MIND_WEIGHT[categories[i]];
      if (w !== undefined) return w;
    }
    return 1.0;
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

    var points = notes.match(POINTS_RE);
    if (points) return [normalize(parseInt(points[1], 10)), "points"];

    return [normalize(sumTraits(unit)), "очки"];
  }

  function categoriesOf(obj) {
    return $(obj).children("categories").children("category").map(function () {
      return $(this).text().trim();
    }).get();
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
        cls: classOf(self)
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
        cls: classOf(self)
      });
    });

    return { units: units, declared: declared };
  }

  function calc(units, ht, will, immik) {
    var raw = 0, body = 0, mind = 0;
    var byCategory = {};
    var bySource = {};
    var byClass = {};

    units.forEach(function (unit) {
      var mult = CLASS_LOAD[unit.cls];
      if (mult === undefined) mult = 1.0;

      raw += unit.value;
      body += unit.value * mult;
      mind += unit.value * mindWeightOf(unit.categories || []);

      bySource[unit.source] = (bySource[unit.source] || 0) + unit.value;
      byClass[unit.cls] = (byClass[unit.cls] || 0) + unit.value;

      // Доминанта считается по СЫРОЙ Нагрузке (§10): дуга — про то, чего
      // в тебе больше, а не про то, что сильнее давит.
      (unit.categories || []).forEach(function (c) {
        if (CATEGORIES.indexOf(c) === -1) return;
        byCategory[c] = (byCategory[c] || 0) + unit.value;
      });
    });

    // Округление вверх один раз, после суммирования, а не на каждом импланте.
    body = Math.ceil(body);
    mind = Math.ceil(mind);

    immik = immik || 0;
    var immikBonus = IMMIK_BONUS[immik] || 0;
    var bodyLimit = ht * 4 + immikBonus;
    var mindLimit = will * 4;
    var bodyOver = Math.max(0, body - bodyLimit);
    var mindOver = Math.max(0, mind - mindLimit);

    var dominant = "", best = 0;
    Object.keys(byCategory).forEach(function (c) {
      if (byCategory[c] > best) { best = byCategory[c]; dominant = c; }
    });

    return {
      load: raw,
      loadBody: body,
      loadMind: mind,
      immik: immik,
      immikBonus: immikBonus,
      bodyLimit: bodyLimit,
      mindLimit: mindLimit,
      bodyOver: bodyOver,
      mindOver: mindOver,
      tier: Math.ceil(bodyOver / 25),
      drift: Math.ceil(mindOver / 25),
      dominant: dominant,
      dominantValue: best,
      bySource: bySource,
      byClass: byClass,
      count: units.length
    };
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
      "<div style='font-weight:700; margin-bottom:4px; color:" + accent + "'>ХРОМ 2.0</div>" +
      row("Сырая Нагрузка", state.load, breakdown) +
      row("Телесная", state.loadBody, "с множителем класса: " + (classes || "—")) +
      row("Разумная", state.loadMind, "с весом категории") +
      row("Телесный порог", state.bodyLimit, "HT × 4 + иммик") +
      row("Разумный порог", state.mindLimit, "Воля × 4") +
      row("Тир", state.tier + (state.bodyOver ? " (превышение " + state.bodyOver + ")" : "")) +
      row("Дрейф", state.drift + (state.mindOver ? " (превышение " + state.mindOver + ")" : "")) +
      (state.dominant ? row("Доминанта", state.dominant + " (" + state.dominantValue + ")", "дуга распада") : "") +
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
  }

  function run() {
    var found = collect();
    var state = calc(found.units,
                     gm("HT_result").int() || 10,
                     gm("will_result").int() || 10,
                     findImmik());
    state.declared = found.declared;
    render(state, found.units);
    return { state: state, units: found.units };
  }

  var result = run();

  // Наружу — чтобы можно было проверить из консоли и прогнать тесты.
  window.hrom = {
    state: result.state,
    units: result.units,
    recount: run,
    api: {
      normalize: normalize,
      ownCost: ownCost,
      costOf: costOf,
      calc: calc,
      isChrome: isChrome,
      isMetaTrait: isMetaTrait,
      classOf: classOf,
      mindWeightOf: mindWeightOf,
      immikClassOf: immikClassOf
    }
  };
})();
