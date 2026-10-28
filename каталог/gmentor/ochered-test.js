// ЧАС ДО ПОЛУНОЧИ — самопроверка инструмента «Очередь».
//
// Как запускать: открыть лист, на котором уже работает ochered.js, нажать
// F12, вкладка Console, вставить содержимое этого файла, Enter. Результат
// печатается таблицей, внизу — итог. Без браузера тот же файл гоняет
// скрипты/test_ochered.py.
//
// Тест гоняет настоящий движок через window.ochered.api, а не его копию.
// Кубы подаются сценарием, поэтому каждое число предсказуемо. Эталоны —
// книжные примеры, где они есть: зомби под пистолетом-пулемётом (B380),
// бронежилет и бронебойная пуля (B408), дробовик вплотную (B409),
// мотоцикл и ракета (B550).

(function () {
  var root = typeof window !== "undefined" ? window : globalThis;
  var api = (root.ochered || {}).api;
  if (!api) {
    var msg = "Очередь: движок не запущен. Сначала должен отработать ochered.js.";
    if (typeof console !== "undefined") console.error(msg);
    root.ocheredTestResult = { total: 0, failed: 1, rows: [{ Блок: "запуск", Проверка: msg, Итог: "ПРОВАЛ" }] };
    return;
  }

  var rows = [];
  var realRng = api.rng;

  function check(group, label, got, want) {
    var ok = JSON.stringify(got) === JSON.stringify(want);
    rows.push({ Блок: group, Проверка: label, Ожидалось: want, Получено: got, Итог: ok ? "ок" : "ПРОВАЛ" });
    return ok;
  }

  // Подаёт кубы по списку. Кончились раньше времени — тест падает с внятной
  // причиной: значит, движок бросил больше, чем велит правило.
  function dice(seq) {
    var i = 0;
    api.rng = function () {
      if (i >= seq.length) throw new Error("кубы кончились на " + (i + 1) + "-м броске");
      return (seq[i++] - 1) / 6 + 0.001;
    };
    return function () { return i; };
  }

  function scenario(group, fn) {
    try { fn(); } catch (e) { check(group, "без исключений", String(e && e.message || e), "—"); }
    api.rng = realRng;
  }

  function base(extra) {
    var s = {
      damage: "4d+2 pi", rof: "20", rcl: 2, range: "150/1500", shots: 20, base: 12,
      locMode: "bullet", strayLoc: "random", homerule: false, roll: null, attack: null,
      target: { dist: 10, mod: 0, aim: 0, dodge: 0, dr: 0, hp: 10, body: "living", loc: "torso" },
      line: []
    };
    for (var k in extra) s[k] = extra[k];
    return s;
  }

  // ── B373: бонус за скорострельность ───────────────────────────────
  [[1, 0], [4, 0], [5, 1], [8, 1], [9, 2], [12, 2], [13, 3], [16, 3], [17, 4], [24, 4],
   [25, 5], [49, 5], [50, 6], [99, 6], [100, 7], [199, 7], [200, 8], [400, 9]].forEach(function (x) {
    check("B373 RoF", x[0] + " выстрелов", api.rofBonus(x[0]), x[1]);
  });

  // ── B550: дальность, между значениями — большее ───────────────────
  [[0, 0], [2, 0], [3, -1], [4, -2], [5, -2], [8, -4], [10, -4], [11, -5], [70, -9],
   [100, -10], [1005, -17]].forEach(function (x) {
    check("B550 дальность", x[0] + " м", api.rangeMod(x[0]), x[1]);
  });

  // ── Разбор строк с листа ──────────────────────────────────────────
  function dmg(s) {
    var d = api.parseDamage(s);
    return d && [d.dice, d.adds, d.mult, d.div, d.type];
  }
  check("урон", "6d+2(3) pi-", dmg("6d+2(3) pi-"), [6, 2, 1, 3, "pi-"]);
  check("урон", "3d (3) pi- — пробел, на котором спотыкается Ментор", dmg("3d (3) pi-"), [3, 0, 1, 3, "pi-"]);
  check("урон", "10d+2 x2 pi+", dmg("10d+2 x2 pi+"), [10, 2, 2, 1, "pi+"]);
  check("урон", "6dx2(3) pi", dmg("6dx2(3) pi"), [6, 0, 2, 3, "pi"]);
  check("урон", "8d-1 pi++", dmg("8d-1 pi++"), [8, -1, 1, 1, "pi++"]);
  check("урон", "2d — без типа", dmg("2d"), [2, 0, 1, 1, ""]);
  check("урон", "HT-3 aff — не кубы", api.parseDamage("HT-3 aff"), null);

  function rof(s) { var r = api.parseRof(s); return [r.rof, r.pellets, r.fullAuto]; }
  check("RoF", "20", rof("20"), [20, 1, false]);
  check("RoF", "12! — только очередями", rof("12!"), [12, 1, true]);
  check("RoF", "3x9 — дробь", rof("3x9"), [3, 9, false]);
  check("RoF", "3×9 — знак умножения", rof("3×9"), [3, 9, false]);

  function rng(s) { var r = api.parseRange(s); return [r.half, r.max]; }
  check("дальность", "150/750", rng("150/750"), [150, 750]);
  check("дальность", "1900 — только Max", rng("1900"), [0, 1900]);
  check("дальность", "1,500/6,000", rng("1,500/6,000"), [1500, 6000]);

  // ── B348, B345: бросок против навыка ──────────────────────────────
  function j(t, s) { var r = api.judge({ total: t }, s); return [r.success, !!r.crit, !!r.fumble]; }
  check("B348", "4 при навыке 3 — крит", j(4, 3), [true, true, false]);
  check("B348", "5 при навыке 14 — простой успех", j(5, 14), [true, false, false]);
  check("B348", "5 при навыке 15 — крит", j(5, 15), [true, true, false]);
  check("B348", "6 при навыке 16 — крит", j(6, 16), [true, true, false]);
  check("B348", "17 при навыке 16 — провал, не критический", j(17, 16), [false, false, false]);
  check("B348", "17 при навыке 15 — критический провал", j(17, 15), [false, false, true]);
  check("B348", "18 при навыке 20 — критический провал", j(18, 20), [false, false, true]);
  check("B348", "16 при навыке 6 — провал на 10, критический", j(16, 6), [false, false, true]);
  check("B345", "навык 2 — атаку не бросают", !!api.attempt(2, false).noRoll, true);
  check("B345", "навык 2 — защиту бросают, 4 спасает", api.attempt(2, true, 4).success, true);

  // ── B373, B375: попадания очереди и уворот ────────────────────────
  check("B373", "успех ровно — 1", api.burstHits(0, 2, 20), 1);
  check("B373", "запас 5 при Rcl 2 — 3", api.burstHits(5, 2, 20), 3);
  check("B373", "не больше выпущенных", api.burstHits(8, 2, 3), 3);
  check("B373", "крит при запасе −1 — 1", api.burstHits(-1, 2, 20), 1);
  check("B375", "уворот на 3 снимает 4 из 5", api.dodged({ success: true, margin: 3 }, 5), 4);
  check("B375", "крит снимает все", api.dodged({ success: true, crit: true, margin: 0 }, 7), 7);
  check("B375", "провал не снимает", api.dodged({ success: false, margin: -2 }, 3), 0);

  // ── B552: случайная локация ───────────────────────────────────────
  scenario("B552", function () {
    function loc(seq) { dice(seq); var l = api.randomLocation(); return l.loc + (l.side ? "/" + l.side : ""); }
    check("B552", "4 — череп", loc([1, 1, 2]), "skull");
    check("B552", "6 — правая нога", loc([2, 2, 2]), "leg/R");
    check("B552", "9 — торс", loc([3, 3, 3]), "torso");
    check("B552", "12 — левая рука", loc([4, 4, 4]), "arm/L");
    check("B552", "15 и 1d=2 — правая кисть", loc([6, 5, 4, 2]), "hand/R");
    check("B552", "16 и 1d=5 — левая стопа", loc([6, 5, 5, 5]), "foot/L");
    check("B552", "17 — шея", loc([6, 6, 5]), "neck");
  });

  // ── B379, B398–400: множитель раны ────────────────────────────────
  var W = api.woundMult;
  check("B379", "pi в торс — ×1", W("pi", "torso", "living"), 1);
  check("B379", "pi+ в торс — ×1,5", W("pi+", "torso", "living"), 1.5);
  check("B552 [5]", "pi+ в руку — ×1", W("pi+", "arm", "living"), 1);
  check("B552 [5]", "pi- в руку — ×0,5 остаётся", W("pi-", "arm", "living"), 0.5);
  check("B552 [3]", "imp в череп — ×4", W("imp", "skull", "living"), 4);
  check("B552 [3]", "tox в череп — ×1", W("tox", "skull", "living"), 1);
  check("B552 [10]", "cut в шею — ×2", W("cut", "neck", "living"), 2);
  check("B552 [10]", "cr в шею — ×1,5", W("cr", "neck", "living"), 1.5);
  check("B552 [4]", "cor в лицо — ×1,5", W("cor", "face", "living"), 1.5);
  check("B552 [4]", "pi в лицо — ×1", W("pi", "face", "living"), 1);
  check("B552 [11]", "pi- в органы — ×3", W("pi-", "vitals", "living"), 3);
  check("B399", "burn в органы — ×2", W("burn", "vitals", "living"), 2);
  check("B380", "неживой, pi в торс — ×1/3", W("pi", "torso", "unliving"), 1 / 3);
  check("B552", "неживой, pi в череп — ×4", W("pi", "skull", "unliving"), 4);
  check("B380", "неживой, pi- в руку — ×1/5", W("pi-", "arm", "unliving"), 1 / 5);
  check("B380", "однородный, pi+ в череп — ×1/3", W("pi+", "skull", "homogenous"), 1 / 3);
  check("B380", "однородный, cut — ×1,5", W("cut", "torso", "homogenous"), 1.5);

  // ── Рана одной пули: книжные примеры ──────────────────────────────
  function inj(o) {
    var w = api.wound(o);
    return [w.dr, w.pen, w.injury];
  }
  // B380: пистолет-пулемёт 2d+2 pi по зомби (DR 1, Unliving): пробило 8, 7
  // и 10, рана 2, 2 и 3.
  check("B380 зомби", "9 урона → 8 пробило → 2 HP", inj({ basic: 9, type: "pi", div: 1, loc: "torso", body: "unliving", dr: 1, hp: 24 }), [1, 8, 2]);
  check("B380 зомби", "8 урона → 7 → 2 HP", inj({ basic: 8, type: "pi", div: 1, loc: "torso", body: "unliving", dr: 1, hp: 24 }), [1, 7, 2]);
  check("B380 зомби", "11 урона → 10 → 3 HP", inj({ basic: 11, type: "pi", div: 1, loc: "torso", body: "unliving", dr: 1, hp: 24 }), [1, 10, 3]);
  // B408: 7d(2) pi-, 20 урона в бронежилет DR 8 — пробило 16, рана 8.
  check("B408 жилет", "20 урона, DR 8, делитель 2 → 8 HP", inj({ basic: 20, type: "pi-", div: 2, loc: "torso", body: "living", dr: 8, hp: 12 }), [4, 16, 8]);
  // B409: дробь вплотную ×4 — DR 3 демона становится 12.
  check("B409 дробь", "DR 3 ×4 = 12", inj({ basic: 15, type: "pi", div: 1, loc: "torso", body: "living", dr: 3, hp: 10, drScale: 4 }), [12, 3, 3]);
  check("B378", "DR 7 при делителе 2 — вниз, 3", inj({ basic: 10, type: "pi", div: 2, loc: "torso", body: "living", dr: 7, hp: 10 }), [3, 7, 7]);
  check("B378", "дробный делитель (0,5): DR 0 считается 1, ×2", inj({ basic: 5, type: "cr", div: 0.5, loc: "torso", body: "living", dr: 0, hp: 10 }), [2, 3, 3]);
  check("B379", "пробило 1 при pi- — рана 1, не 0", inj({ basic: 1, type: "pi-", div: 1, loc: "torso", body: "living", dr: 0, hp: 10 }), [0, 1, 1]);
  check("B552 [3]", "череп: DR +2, ×4", inj({ basic: 10, type: "pi", div: 1, loc: "skull", body: "living", dr: 0, hp: 10 }), [2, 8, 32]);
  check("B552 [5]", "рука HP 10: 10 урона → калечит, 6 HP", inj({ basic: 10, type: "pi", div: 1, loc: "arm", body: "living", dr: 0, hp: 10 }), [0, 10, 6]);
  check("B552 [8]", "кисть HP 12: 7 урона → калечит, 5 HP", inj({ basic: 7, type: "pi", div: 1, loc: "hand", body: "living", dr: 0, hp: 12 }), [0, 7, 5]);
  check("броня", "жилет только на торсе — рука голая", inj({ basic: 4, type: "pi", div: 1, loc: "arm", body: "living", dr: 12, drTorso: true, hp: 10 }), [0, 4, 4]);
  check("B380", "рассеянный: pi не больше 1", inj({ basic: 20, type: "pi", div: 1, loc: "torso", body: "diffuse", dr: 0, hp: 10 }), [0, 20, 1]);
  check("B380", "рассеянный: cut не больше 2", inj({ basic: 20, type: "cut", div: 1, loc: "torso", body: "diffuse", dr: 0, hp: 10 }), [0, 20, 2]);
  check("B379 травма", "12 pi в DR 20 — 1 HP заброневой", api.wound({ basic: 12, type: "pi", div: 1, loc: "torso", body: "living", dr: 20, hp: 10 }).blunt, 1);
  check("B379 травма", "12 cr в DR 20 — 2 HP", api.wound({ basic: 12, type: "cr", div: 1, loc: "torso", body: "living", dr: 20, hp: 10 }).blunt, 2);
  check("B379 травма", "9 pi в DR 20 — нет", api.wound({ basic: 9, type: "pi", div: 1, loc: "torso", body: "living", dr: 20, hp: 10 }).blunt, undefined);
  check("B327", "рана больше HP/2 — тяжёлая", !!api.wound({ basic: 6, type: "pi", div: 1, loc: "torso", body: "living", dr: 0, hp: 10 }).major, true);

  // ── B378: бросок урона ────────────────────────────────────────────
  scenario("B378 урон", function () {
    var used = dice([3, 4, 5]);
    check("B378 урон", "3d+2: 3+4+5+2 = 14", api.rollDamage(api.parseDamage("3d+2 pi"), 1).basic, 14);
    check("B378 урон", "кубов брошено 3", used(), 3);
    dice([1]);
    check("B378 урон", "1d-3 cr при 1 — 0", api.rollDamage(api.parseDamage("1d-3 cr"), 1).basic, 0);
    dice([1]);
    check("B378 урон", "1d-3 pi при 1 — 1", api.rollDamage(api.parseDamage("1d-3 pi"), 1).basic, 1);
    dice([3, 3]);
    check("B378 урон", "2d×2: (3+3)×2 = 12", api.rollDamage(api.parseDamage("2d x2 pi+"), 1).basic, 12);
    used = dice([1, 1, 1, 1]);
    check("B409 дробь", "1d+1 ×4 = 4d+4", api.rollDamage(api.parseDamage("1d+1 pi"), 4).basic, 8);
    check("B409 дробь", "кубов брошено 4", used(), 4);
  });

  // ── B409: дробь ───────────────────────────────────────────────────
  function proj(shots, r, dist, half) {
    var u = api.projectiles(shots, api.parseRof(r), dist, half);
    return [u.count, u.scale, u.close];
  }
  check("B409 дробь", "3×9 на 4 м при 1/2D 50 — вплотную: 3 снопа ×4", proj(3, "3x9", 4, 50), [3, 4, true]);
  check("B409 дробь", "3×9 на 10 м — 27 дробин", proj(3, "3x9", 10, 50), [27, 1, false]);
  check("B409 дробь", "обычный ствол — 20 пуль", proj(20, "20", 5, 150), [20, 1, false]);

  // ── B389: линия огня ──────────────────────────────────────────────
  var order = api.lineOrder([
    { name: "Б", where: "after", dist: 20 }, { name: "А", where: "before", dist: 8 },
    { name: "В", where: "after", dist: 12 }, { name: "Г", where: "before", dist: 3 }
  ]).map(function (p) { return p.name; });
  check("B389", "сначала перед целью, потом за, от ближнего", order, ["Г", "А", "В", "Б"]);

  // ── Очередь целиком ───────────────────────────────────────────────

  // Атака провалена: все 20 пуль ищут цель на линии. Первый — Бармен в 5 м:
  // флэт 9 (прицельно было бы 12 −2 +4 = 14). Выпало 8 — одно попадание.
  // По книге очередь на нём и кончается, остальные 19 не отслеживаются.
  scenario("B389 провал", function () {
    var used = dice([3, 3, 2, 3, 3, 3, 1, 2, 3, 4]);
    var r = api.fire(base({ roll: 15, line: [
      { name: "Бармен", where: "before", dist: 5 }, { name: "Гость", where: "after", dist: 20 }] }));
    var L = r.line, s0 = L.steps[0];
    check("B389 провал", "навык атаки 12 −4 +4 −4 (Бармен на пути) = 8", r.skill, 8);
    check("B389 провал", "по цели — мимо", r.hits, 0);
    check("B389 провал", "мимо ушли все 20", L.missed, 20);
    check("B389 провал", "Бармену: прицельно 14, флэт 9", [s0.purpose, s0.skill], [14, 9]);
    check("B389 провал", "выпало 8 — одно попадание", s0.hits, 1);
    check("B389 провал", "торс, 1+2+3+4+2 = 12 HP", [s0.land.hits[0].place.loc, s0.land.injury], ["torso", 12]);
    check("B390", "очередь остановилась на Бармене", L.stoppedAt && L.stoppedAt.name, "Бармен");
    check("B390", "19 пуль книга не отслеживает", L.lost, 19);
    check("B390", "Гость — очередь уже остановилась", L.steps[1].skip, "stopped");
    check("B389 провал", "кубов ровно 10", used(), 10);
  });

  // Тот же ход с хоумрулом: остаток летит к Гостю за целью. Его прицельно:
  // 12 −6 (20 м) +4 (19 пуль) −8 (Бармен и сама цель на пути) = 2 —
  // ниже 3, бросать нельзя (B345).
  scenario("хоумрул 0102", function () {
    dice([3, 3, 2, 3, 3, 3, 1, 2, 3, 4]);
    var r = api.fire(base({ roll: 15, homerule: true, line: [
      { name: "Бармен", where: "before", dist: 5 }, { name: "Гость", where: "after", dist: 20 }] }));
    var s1 = r.line.steps[1];
    check("хоумрул 0102", "к Гостю летят 19", s1.pool, 19);
    check("хоумрул 0102", "прицельно 2 — бросать нельзя", [s1.purpose, !!s1.attack.noRoll], [2, true]);
    check("хоумрул 0102", "за линию ушли 19", r.line.left, 19);
  });

  // Удачная очередь, цель увернулась от обоих попаданий: две пули уходят
  // за неё (B390). Стоящий перед целью не при делах. Остальные 18 книга
  // не отслеживает (B389).
  scenario("B390 уворот", function () {
    var used = dice([2, 2, 2, 1, 1, 1, 3, 3, 3, 6, 6, 6, 6]);
    var t = { dist: 10, mod: 0, aim: 0, dodge: 9, dr: 0, hp: 10, body: "living", loc: "torso" };
    var r = api.fire(base({ base: 16, roll: 10, target: t, line: [
      { name: "Охранник", where: "before", dist: 5 }, { name: "Зевака", where: "after", dist: 12 }] }));
    var L = r.line, s1 = L.steps[1];
    check("B390 уворот", "навык 16 −4 +4 −4 = 12, выпало 10 — 2 попадания", [r.skill, r.hits], [12, 2]);
    check("B390 уворот", "уворот 9, выпало 6 — снял оба", r.avoided, 2);
    check("B390 уворот", "по цели ничего", r.onTarget.hits.length, 0);
    check("B389", "промахи удачной очереди — 18, не отслеживаются", [L.missed, r.untracked], [0, 18]);
    check("B390 уворот", "Охраннику пуль не досталось", L.steps[0].skip, "none");
    check("B390 уворот", "Зеваке 2 пули, навык 16 −5 −8 = 3", [s1.pool, s1.skill], [2, 3]);
    check("B390 уворот", "выпало 3 — крит, без защиты, 26 HP", [!!s1.attack.crit, s1.land.injury], [true, 26]);
    check("B390 уворот", "кубов ровно 13", used(), 13);
  });

  // Свои: с программой «Свой-чужой» потолок 6 (Pyramid MSF 15), в строю
  // не задевается вовсе (TS37), а на пути даёт −2 вместо −4.
  scenario("свои", function () {
    var used = dice([4, 4, 4]);
    var r = api.fire(base({ roll: 17, line: [
      { name: "Кобра", where: "before", dist: 3, friend: "iff" },
      { name: "Шрам", where: "before", dist: 4, friend: "drill" },
      { name: "Прохожий", where: "after", dist: 15 }] }));
    var st = r.line.steps;
    check("свои", "навык атаки 12 −4 +4 −4 −2 = 6", r.skill, 6);
    check("свои", "17 при навыке 6 — критический провал", !!r.attack.fumble, true);
    check("Pyramid MSF 15", "Кобре: прицельно 15, потолок 6", [st[0].purpose, st[0].cap, st[0].skill], [15, 6, 6]);
    check("TS37", "Шрам в строю — пропущен", st[1].skip, "drill");
    check("TS37", "Прохожему: −4 Кобра, −2 Шрам, −4 цель", st[2].parts[4][1], -10);
    check("B345", "Прохожему прицельно 1 — бросать нельзя", !!st[2].attack.noRoll, true);
    check("свои", "кубов ровно 3", used(), 3);
  });

  // B552 [1]: промах на 1 по черепу — пуля в торс.
  scenario("B552 [1]", function () {
    dice([1, 1, 1, 1]);
    var t = { dist: 10, mod: 0, aim: 0, dodge: 0, dr: 0, hp: 10, body: "living", loc: "skull" };
    var r = api.fire(base({ roll: 6, target: t }));
    check("B552 [1]", "навык 12 −4 +4 −7 = 5, выпало 6", [r.skill, r.attack.margin], [5, -1]);
    check("B552 [1]", "одна пуля в торс, 6 HP", [r.missByOne, r.hits, r.onTarget.hits[0].place.loc, r.onTarget.injury], [true, 1, "torso", 6]);
    check("B389", "атака не провалена — 19 не отслеживаются", r.untracked, 19);
  });

  // Атака из родного инструмента: бросок не повторяется.
  scenario("перенос", function () {
    var used = dice([2, 3, 4]);
    var r = api.fire(base({ damage: "1d pi", attack: { total: 9, skill: 13, dice: [3, 3, 3] } }));
    check("перенос", "9 против 13 — 3 попадания", [!!r.attack.native, r.hits], [true, 3]);
    check("перенос", "раны 2 + 3 + 4", r.onTarget.injury, 9);
    check("перенос", "кубов ровно 3 — только урон", used(), 3);
  });

  // B409: дробовик вплотную — 3 снопа по 4d+4, DR 3 становится 12.
  scenario("B409 дробь", function () {
    dice([1, 1, 1, 1, 6, 6, 6, 6, 3, 3, 3, 3]);
    var t = { dist: 4, mod: 0, aim: 0, dodge: 0, dr: 3, hp: 30, body: "living", loc: "torso" };
    var r = api.fire(base({ damage: "1d+1 pi", rof: "3x9", shots: 3, rcl: 1, range: "50/1000", roll: 3, target: t }));
    var h = r.onTarget.hits;
    check("B409 дробь", "3 снопа, урон и DR ×4", [r.units.count, r.units.scale], [3, 4]);
    check("B409 дробь", "все три в цель", r.hits, 3);
    check("B409 дробь", "8 в DR 12 — не пробило", [h[0].basic, h[0].wound.dr, h[0].wound.injury], [8, 12, 0]);
    check("B409 дробь", "итого 16 + 4", r.onTarget.injury, 20);
  });

  // B378: за 1/2D урон вдвое, вниз. Нечётный нарочно: 25 → 12, не 13.
  scenario("B378 1/2D", function () {
    dice([6, 6, 6, 5]);
    var t = { dist: 200, mod: 0, aim: 0, dodge: 0, dr: 0, hp: 30, body: "living", loc: "torso" };
    var r = api.fire(base({ roll: 4, target: t }));
    var h = r.onTarget.hits[0];
    check("B378 1/2D", "200 м при 1/2D 150: 25 → 12", [h.halved, h.roll.basic, h.basic], [true, 25, 12]);
  });

  // Одна случайная локация на всю атаку: кубы локации — один раз.
  scenario("локация на атаку", function () {
    var used = dice([3, 3, 3, 1, 2, 3, 4, 5]);
    var t = { dist: 10, mod: 0, aim: 0, dodge: 0, dr: 0, hp: 30, body: "living", loc: "random" };
    var r = api.fire(base({ damage: "1d pi", locMode: "attack", target: t, attack: { total: 5, skill: 13 } }));
    var locs = r.onTarget.hits.map(function (h) { return h.place.loc; });
    check("локация на атаку", "5 попаданий, все в торс", locs, ["torso", "torso", "torso", "torso", "torso"]);
    check("локация на атаку", "кубов 3 на локацию и 5 на урон", used(), 8);
  });

  // B409–410: подавление. Потолок 6 + 4 за 20 пуль = 10. Первому в 30 м:
  // 12 −7 +4 = 9, выпало 5 — три попадания. Второй увернулся от одного.
  scenario("B410 подавление", function () {
    var used = dice([1, 2, 2, 3, 3, 3, 1, 3, 3, 3, 2, 3, 3, 3, 3, 3, 3, 3, 2, 2, 2]);
    var sc = base({ damage: "1d pi", mounted: false, aim: 0 });
    var r = api.suppress(sc, [{ name: "Первый", dist: 30 }, { name: "Второй", dist: 30, dodge: 8 }]);
    var s0 = r.steps[0], s1 = r.steps[1];
    check("B410 подавление", "потолок 6 + 4 = 10", r.setup.cap, 10);
    check("B410 подавление", "первому навык 9, три попадания, 1+2+3", [s0.skill, s0.hits, s0.land.injury], [9, 3, 6]);
    check("B410 подавление", "второму одно, уворот снял", [s1.hits, s1.avoided, s1.spent], [1, 1, 0]);
    check("B410 подавление", "осталось 17", r.left, 17);
    check("B410 подавление", "кубов ровно 21", used(), 21);
    check("B410 подавление", "со станка потолок 8 + 4", api.suppressionSetup(base({ mounted: true })).cap, 12);
  });

  scenario("B410 подавление", function () {
    dice([1, 1, 2, 3, 3, 3, 1, 3, 3, 3, 2]);
    var r = api.suppress(base({ damage: "1d pi", base: 20 }), [{ name: "Третий", dist: 2 }], 2);
    check("B410 подавление", "пуль осталось 2 — больше двух не попасть", [r.steps[0].hits, r.left], [2, 0]);
  });

  // ── Текст результата строится без ошибок ──────────────────────────
  scenario("текст", function () {
    dice([3, 3, 2, 3, 3, 3, 1, 2, 3, 4]);
    var html = api.renderFire(api.fire(base({ roll: 15, line: [
      { name: "Бармен", where: "before", dist: 5 }, { name: "Гость", where: "after", dist: 20 }] })), "Тест");
    check("текст", "шальные и остановка по B390", [html.indexOf("Шальные") > 0, html.indexOf("B390") > 0], [true, true]);
    dice([1, 2, 2, 3, 3, 3, 1, 3, 3, 3, 2, 3, 3, 3, 3, 3, 3, 3, 2, 2, 2]);
    var sup = api.renderSuppress(api.suppress(base({ damage: "1d pi" }),
      [{ name: "Первый", dist: 30 }, { name: "Второй", dist: 30, dodge: 8 }]), "Тест");
    check("текст", "подавление: потолок и остаток", [sup.indexOf("потолок навыка 10") > 0, sup.indexOf("осталось: 17") > 0], [true, true]);
    check("текст", "в подавлении нет «перед целью»", sup.indexOf("перед целью"), -1);
  });

  api.rng = realRng;

  var failed = rows.filter(function (r) { return r.Итог !== "ок"; }).length;
  root.ocheredTestResult = { total: rows.length, failed: failed, rows: rows };
  if (typeof console !== "undefined") {
    if (console.table) console.table(rows);
    console.log("Очередь: проверок " + rows.length + ", провалено " + failed);
  }
})();
