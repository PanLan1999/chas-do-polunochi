// ЧАС ДО ПОЛУНОЧИ — инструмент «Очередь» для листа GMentor.
//
// Куда вставлять: поле Custom JS на листе, порядок установки — решение 0075.
// Отдельным блоком, до или после hrom-2.0.js: друг от друга они не зависят.
// После пересчёта листа в сетке бросков появится кнопка «ОЧЕРЕДЬ».
//
// Зачем. Автомат выпускает двадцать пуль за ход, и всё, что идёт после
// броска атаки, на столе тонет в кубах: куда легла каждая пуля, от скольких
// цель увернулась, куда ушли промахи и кого они задели. Инструмент считает
// три вещи, каждую по книге и со страницей:
//
//   ПО ЦЕЛИ     1 + запас/Rcl попаданий (B373), уворот от очереди (B375),
//               локация, урон, DR и рана на каждую пулю (B378–380,
//               B398–400, B552).
//   ШАЛЬНЫЕ     промахи и увороты проверяются по каждому на линии огня,
//               от ближнего к дальнему: «флэт 9» или прицельный навык,
//               если он хуже (B389–390). Свой под программой «Свой-чужой» —
//               потолок 6 (Pyramid: Military Sci-Fi 15); свой в строю по
//               Battle Drills не задевается вовсе (Tactical Shooting 37).
//   ПОДАВЛЕНИЕ  каждый, кто входит в зону: навык не выше 6 + бонус RoF
//               (8 + бонус со станка), случайная локация, пока пули
//               не кончатся (B409–410).
//
// Где книга молчит, решение 0102 говорит, что выбрано и почему. Главное:
// по умолчанию всё строго по книге — шальные бывают только от проваленной
// атаки и от уворота цели, а шальная очередь останавливается на первом
// задетом. Галочка «Хоумрул» отпускает дальше все промахи.
//
// Родная «Атака дистанционная» тоже доработана: под её броском появляется
// кнопка, которая переносит атаку сюда, — второй раз бросать не нужно.
//
// Проверка: каталог/gmentor/ochered-test.js — в консоли браузера на листе
// или без браузера через скрипты/test_ochered.py.

(function () {
  var root = typeof window !== "undefined" ? window : globalThis;

  // Ментор гоняет Custom JS после каждого пересчёта листа. Люди, которых
  // ГМ уже вписал в линию огня, при этом теряться не должны.
  var prev = root.ochered || {};

  // ═══════════════════════════════════════════════════════════════════
  // ДВИЖОК — арифметика без листа и без jQuery. Его же гоняют тесты.

  var E = { rng: Math.random };

  function d6() { return 1 + Math.floor(E.rng() * 6); }

  function roll3d() {
    var a = d6(), b = d6(), c = d6();
    return { dice: [a, b, c], total: a + b + c };
  }

  // B347–348: 3–4 — критический успех всегда, 5 — при навыке 15+, 6 — при 16+;
  // 18 — критический провал всегда, 17 — при навыке 15 и ниже, и любой
  // провал на 10 и больше. B369: 17 и 18 по атаке — всегда промах.
  function judge(r, skill) {
    var t = r.total;
    var res = { dice: r.dice || null, total: t, skill: skill, margin: skill - t };
    res.crit = t <= 4 || (t === 5 && skill >= 15) || (t === 6 && skill >= 16);
    res.fumble = t === 18 || (t === 17 && skill <= 15) || t - skill >= 10;
    res.success = res.crit || (t <= skill && t <= 16);
    return res;
  }

  // B345: при навыке ниже 3 бросать нельзя вовсе — кроме защиты.
  // total — свой бросок игрока, если он кинул кубы руками.
  function attempt(skill, isDefense, total) {
    if (skill < 3 && !isDefense) return { noRoll: true, success: false, skill: skill };
    return judge(total ? { total: total } : roll3d(), skill);
  }

  // B373: бонус за число выстрелов. После 50–99 — +1 за каждое удвоение:
  // 100–199 дают +7, 200–399 — +8. Родной getRofBonus Ментора на самих
  // границах ошибается на единицу (200 у него ещё +7), поэтому свой.
  function rofBonus(n) {
    if (n <= 4) return 0;
    if (n <= 8) return 1;
    if (n <= 12) return 2;
    if (n <= 16) return 3;
    if (n <= 24) return 4;
    if (n <= 49) return 5;
    return 6 + Math.floor(Math.log(n / 50) / Math.LN2 + 1e-9);
  }

  // B550: штраф за дальность. Ряд 2, 3, 5, 7, 10, 15, 20, 30, 50, 70,
  // 100… ярдов; между двумя значениями берётся большее, до 2 ярдов штрафа
  // нет. Метр здесь равен ярду — как в родном инструменте Ментора.
  var RANGE_ROW = [1, 1.5, 2, 3, 5, 7];
  function rangeMod(yd) {
    if (!(yd > 2)) return 0;
    for (var i = 3; i < 80; i++) {
      if (yd <= RANGE_ROW[i % 6] * Math.pow(10, Math.floor(i / 6))) return 2 - i;
    }
    return -78;
  }

  // Урон вида «6d+2(3) pi-», «10d+2 x2 pi+», «3d (3) pi-». Пробелы внутри
  // допускаются нарочно: у пятнадцати стволов нашей библиотеки они есть,
  // а регулярка самого Ментора (damageStrToObj) на них теряет делитель
  // брони и тип урона.
  var DAMAGE_RE = new RegExp(
    "(\\d+)\\s*d(\\d*)\\s*([+-]\\s*\\d+)?\\s*(?:[x*]\\s*(\\d+(?:\\.\\d+)?))?" +
    "\\s*(?:\\(\\s*(\\d+(?:\\.\\d+)?)\\s*\\))?\\s*" +
    "(pi\\+\\+|pi\\+|pi-|pi|imp|cut|cr|burn|cor|tox|fat)?", "i");
  function parseDamage(text) {
    var s = String(text || "").replace(/×/g, "x").replace(/−/g, "-");
    var m = DAMAGE_RE.exec(s);
    if (!m) return null;
    return {
      text: s.replace(/\s+/g, " ").trim(),
      dice: parseInt(m[1], 10),
      sides: m[2] ? parseInt(m[2], 10) : 6,
      adds: m[3] ? parseInt(m[3].replace(/\s+/g, ""), 10) : 0,
      mult: m[4] ? parseFloat(m[4]) : 1,
      div: m[5] ? parseFloat(m[5]) : 1,
      type: m[6] ? m[6].toLowerCase() : ""
    };
  }

  // RoF вида «20», «12!», «3x9». Второе число — дробины в выстреле (B409),
  // «!» — ствол бьёт только очередями (B408).
  function parseRof(text) {
    var s = String(text || "").replace(/×/g, "x");
    var m = /(\d+)\s*(?:[x*]\s*(\d+))?/.exec(s);
    return {
      rof: m ? parseInt(m[1], 10) : 1,
      pellets: m && m[2] ? parseInt(m[2], 10) : 1,
      fullAuto: s.indexOf("!") !== -1
    };
  }

  // «150/750» — 1/2D и Max. Одно число — только Max, без полуурона:
  // так в нашей библиотеке записаны гирганы.
  function parseRange(text) {
    var parts = String(text || "").replace(/[\s,]/g, "").split("/");
    var a = parseFloat(parts[0]) || 0, b = parseFloat(parts[1]) || 0;
    return parts.length > 1 ? { half: a, max: b } : { half: 0, max: a };
  }

  // B373: одно попадание плюс по одному за каждый полный Rcl запаса — но
  // не больше, чем пуль летит. Крит при запасе ниже нуля (навык 3,
  // выпало 4) — одно попадание.
  function burstHits(margin, rcl, pool) {
    var extra = margin > 0 ? Math.floor(margin / Math.max(1, rcl)) : 0;
    return Math.max(0, Math.min(pool, 1 + extra));
  }

  // B375: удачный уворот снимает одно попадание очереди и ещё по одному
  // за каждое очко запаса; критический — все попадания этой атаки.
  function dodged(defense, hits) {
    if (!defense || !defense.success) return 0;
    if (defense.crit) return hits;
    return Math.min(hits, 1 + Math.max(0, defense.margin));
  }

  // B552, человек: 3d по таблице. Глаз и жизненно важные органы случайным
  // броском не выпадают вовсе. Кисть и стопа — сторона по 1d: 1–3 правая.
  var LOC_BY_ROLL = [null, null, null, "skull", "skull", "face", "leg", "leg", "arm",
    "torso", "torso", "groin", "arm", "leg", "leg", "hand", "foot", "neck", "neck"];
  var SIDE_BY_ROLL = { 6: "R", 7: "R", 8: "R", 12: "L", 13: "L", 14: "L" };
  function randomLocation() {
    var r = roll3d(), loc = LOC_BY_ROLL[r.total], side = SIDE_BY_ROLL[r.total] || "";
    if (loc === "hand" || loc === "foot") side = d6() <= 3 ? "R" : "L";
    return { loc: loc, side: side, roll: r };
  }

  // B379: модификатор раны по типу урона.
  var WOUND = { "pi-": 0.5, "pi": 1, "pi+": 1.5, "pi++": 2, "imp": 2, "cut": 1.5,
    "cr": 1, "burn": 1, "cor": 1, "tox": 1, "fat": 1 };
  // B380: неживые и однородные хуже ранятся колющим и пробивающим.
  var WOUND_UNLIVING = { "imp": 1, "pi++": 1, "pi+": 1 / 2, "pi": 1 / 3, "pi-": 1 / 5 };
  var WOUND_HOMOGENOUS = { "imp": 1 / 2, "pi++": 1 / 2, "pi+": 1 / 3, "pi": 1 / 5, "pi-": 1 / 10 };
  var PIERCING = { "pi-": 1, "pi": 1, "pi+": 1, "pi++": 1, "imp": 1 };
  var LIMB = { arm: 1, leg: 1 }, EXTREMITY = { hand: 1, foot: 1 };

  // Множитель раны с поправкой на локацию: B398–399 и сноски к таблице B552.
  function woundMult(type, loc, body) {
    var base = WOUND.hasOwnProperty(type) ? WOUND[type] : 1;
    // B400: однородным и рассеянным локация на рану не влияет.
    if (body === "homogenous") return WOUND_HOMOGENOUS.hasOwnProperty(type) ? WOUND_HOMOGENOUS[type] : base;
    if (body === "diffuse") return base;
    // B400, B552: у неживых колющее и пробивающее режется везде, кроме глаза,
    // черепа и жизненно важных органов.
    if (body === "unliving" && PIERCING[type] && loc !== "eye" && loc !== "skull" && loc !== "vitals") {
      return WOUND_UNLIVING[type];
    }
    if (type === "tox") return base;                        // [3]: токсичному череп не страшен
    if (loc === "skull" || loc === "eye") return 4;         // [2], [3]
    if (loc === "face") return type === "cor" ? 1.5 : base; // [4]
    if (loc === "neck") return type === "cut" ? 2 : (type === "cr" || type === "cor") ? 1.5 : base; // [10]
    if (loc === "vitals") return PIERCING[type] ? 3 : type === "burn" ? 2 : base;                   // [11], B399
    // [5], [8]: по живой конечности крупное и огромное пробивающее и колющее — ×1.
    if ((LIMB[loc] || EXTREMITY[loc]) && (type === "pi+" || type === "pi++" || type === "imp")) return 1;
    return base;
  }

  // Одна пуля по одному человеку.
  // B378: делитель брони делит DR, вниз, не ниже нуля; дробный делитель DR
  //       умножает, а нулевой DR считает за 1.
  // B379: рана вниз, но не меньше 1, если хоть что-то пробило.
  // B552 [5], [8]: рана больше HP/2 калечит руку или ногу, больше HP/3 —
  //       кисть или стопу, и всё сверх порога теряется.
  function wound(o) {
    var covered = !o.drTorso || o.loc === "torso" || o.loc === "groin" || o.loc === "vitals";
    var dr = covered ? (o.dr || 0) : 0;
    if (o.loc === "skull" && o.type !== "tox" && o.body !== "homogenous" && o.body !== "diffuse") dr += 2; // [3]
    dr *= o.drScale || 1;                                   // дробь вплотную, B409
    if (o.div > 1) dr = Math.floor(dr / o.div);
    else if (o.div > 0 && o.div < 1) dr = Math.max(dr, 1) * Math.round(1 / o.div);
    var pen = Math.max(0, o.basic - dr);
    var mult = woundMult(o.type, o.loc, o.body);
    var res = { dr: dr, pen: pen, mult: mult, injury: pen > 0 ? Math.max(1, Math.floor(pen * mult + 1e-9)) : 0 };
    var hp = o.hp > 0 ? o.hp : 10;
    // B380: по рассеянному колющее и пробивающее — не больше 1 HP, прочее — 2.
    var diffuseCap = PIERCING[o.type] ? 1 : 2;
    if (o.body === "diffuse" && res.injury > diffuseCap) res.injury = diffuseCap;
    var limit = LIMB[o.loc] ? hp / 2 : EXTREMITY[o.loc] ? hp / 3 : 0;
    if (limit && res.injury > limit) {
      res.crippled = true;
      res.injury = Math.min(res.injury, Math.floor(limit) + 1);
    }
    if (o.loc === "eye" && res.injury > hp / 10) res.blinded = true;
    if (!limit && res.injury > hp / 2) res.major = true;   // B327: тяжёлая рана
    // B379: гибкая броня, которую не пробили, всё равно бьёт — 1 HP за каждые
    // полные 10 остановленного режущего, колющего, пробивающего или 5 дробящего.
    if (!pen && dr > 0) {
      var per = o.type === "cr" ? 5 : (PIERCING[o.type] || o.type === "cut") ? 10 : 0;
      var stopped = Math.min(o.basic, dr);
      if (per && stopped >= per) res.blunt = Math.floor(stopped / per);
    }
    return res;
  }

  // B378: «6d×3» — бросить 6d и умножить; отрицательная прибавка не
  // опускает урон ниже 0 у дробящего и ниже 1 у остальных. scale — дробь
  // вплотную (B409): кубы и прибавка множатся на половину множителя дроби.
  function rollDamage(d, scale) {
    scale = scale || 1;
    var dice = [], sum = 0;
    for (var i = 0; i < d.dice * scale; i++) {
      var v = 1 + Math.floor(E.rng() * d.sides);
      dice.push(v);
      sum += v;
    }
    var adds = d.adds * scale;
    var basic = Math.max(d.type === "cr" ? 0 : 1, sum + adds);
    return { dice: dice, adds: adds, mult: d.mult, basic: Math.floor(basic * d.mult) };
  }

  // Сколько пуль в атаке. B409: дробь множит выстрелы на число дробин, но
  // ближе 10 % от 1/2D сноп не успевает разойтись — тогда считают выстрелы,
  // а кубы урона и DR цели множат на половину числа дробин, вниз.
  function projectiles(shots, rof, dist, half) {
    var close = rof.pellets > 1 && half > 0 && dist < half * 0.1;
    if (close) return { count: shots, scale: Math.floor(rof.pellets / 2), close: true };
    return { count: shots * rof.pellets, scale: 1, close: false };
  }

  // Раскладывает n пуль по одному человеку. Локация — заданная, либо
  // случайная на каждую пулю, либо одна случайная на всю атаку.
  function landHits(n, who, ctx, fixedLoc) {
    var out = { hits: [], injury: 0 };
    var once = null;
    for (var i = 0; i < n; i++) {
      var place, repeat = false;
      if (fixedLoc) place = { loc: fixedLoc, side: "" };
      else if (ctx.locMode === "attack") { repeat = !!once; place = once || (once = randomLocation()); }
      else place = randomLocation();
      var hit = { place: place, repeat: repeat };
      if (ctx.dmg) {
        hit.roll = rollDamage(ctx.dmg, ctx.scale);
        hit.halved = ctx.half > 0 && who.dist >= ctx.half;  // B378: дальше 1/2D — половина, вниз
        hit.basic = hit.halved ? Math.floor(hit.roll.basic / 2) : hit.roll.basic;
        hit.wound = wound({ basic: hit.basic, type: ctx.dmg.type, div: ctx.dmg.div, loc: place.loc,
          body: who.body, dr: who.dr, drTorso: who.drTorso, hp: who.hp, drScale: ctx.scale });
        out.injury += hit.wound.injury;
      }
      out.hits.push(hit);
    }
    return out;
  }

  var BODY = { living: "живой", unliving: "неживой", homogenous: "однородный", diffuse: "рассеянный" };
  var LOC_PENALTY = { random: 0, torso: 0, vitals: -3, groin: -3, skull: -7, face: -5, neck: -5,
    eye: -9, arm: -2, leg: -2, hand: -4, foot: -4 };
  var MISS_BY_ONE = { skull: 1, face: 1, neck: 1, groin: 1, vitals: 1, eye: 1 };   // B552 [1]

  function person(p) {
    p = p || {};
    function n(v, d) { v = parseFloat(v); return isNaN(v) ? d : v; }
    return {
      name: String(p.name || ""),
      where: p.where === "after" ? "after" : p.where === "target" ? "target" : "before",
      dist: Math.max(0, n(p.dist, 0)), mod: n(p.mod, 0), aim: n(p.aim, 0),
      dodge: Math.max(0, n(p.dodge, 0)), dr: Math.max(0, n(p.dr, 0)),
      drTorso: !!p.drTorso && p.drTorso !== "0", hp: Math.max(1, n(p.hp, 10)),
      body: BODY.hasOwnProperty(p.body) ? p.body : "living",
      friend: p.friend === "iff" || p.friend === "drill" ? p.friend : "",
      loc: LOC_PENALTY.hasOwnProperty(p.loc) ? p.loc : "torso"
    };
  }

  // B389: линия огня — сначала стоящие перед целью, потом за ней, каждые
  // от ближнего к дальнему.
  function lineOrder(list) {
    var before = [], after = [];
    list.forEach(function (p, i) { (p.where === "after" ? after : before).push({ p: p, i: i }); });
    function byDist(a, b) { return a.p.dist - b.p.dist || a.i - b.i; }
    return before.sort(byDist).concat(after.sort(byDist)).map(function (x) { return x.p; });
  }

  function sumParts(parts) {
    var s = 0;
    parts.forEach(function (x) { s += x[1] || 0; });
    return s;
  }

  // Навык атаки по цели: всё, кроме того, что игрок вписал в «Навык».
  // B389: каждый стоящий на пути — −4; TS37: свой в строю — только −2.
  function attackPlan(scene) {
    var rof = parseRof(scene.rof), range = parseRange(scene.range);
    var t = person(scene.target);
    var line = lineOrder((scene.line || []).map(person));
    var units = projectiles(Math.max(1, scene.shots || 1), rof, t.dist, range.half);
    var inWay = 0, count = 0;
    line.forEach(function (p) {
      if (p.where === "after") return;
      inWay -= p.friend === "drill" ? 2 : 4;
      count++;
    });
    var parts = [["навык", scene.base || 0], ["дальность " + t.dist + " м", rangeMod(t.dist)],
      ["модиф.", t.mod], ["прицел", t.aim], ["RoF " + units.count, rofBonus(units.count)],
      [count + " на линии", inWay], [LOC_NAME[t.loc] || "локация", LOC_PENALTY[t.loc]]];
    return { rof: rof, range: range, target: t, line: line, units: units, parts: parts, skill: sumParts(parts) };
  }

  // Очередь по цели и её шальные пули.
  function fire(scene) {
    var plan = attackPlan(scene), t = plan.target, u = plan.units;
    var rcl = Math.max(1, parseInt(scene.rcl, 10) || 1);
    var dmg = parseDamage(scene.damage);
    var res = { mode: "burst", units: u, dmg: dmg, rcl: rcl, range: plan.range, target: t,
      parts: plan.parts, skill: plan.skill, homerule: !!scene.homerule };

    if (scene.attack) {
      res.attack = judge(scene.attack, scene.attack.skill);
      res.attack.native = true;
    } else {
      res.attack = attempt(plan.skill, false, scene.roll);
    }
    var att = res.attack, fixed = t.loc === "random" ? null : t.loc, hits = 0;
    if (att.success) hits = burstHits(att.margin, rcl, u.count);
    else if (!att.noRoll && att.margin === -1 && att.total <= 16 && MISS_BY_ONE[t.loc]) {
      hits = 1;                       // B552 [1]: промах на 1 — пуля в торс
      fixed = "torso";
      res.missByOne = true;
    }

    var avoided = 0;
    if (hits && t.dodge > 0 && !att.crit) {
      res.dodge = attempt(t.dodge, true);
      avoided = dodged(res.dodge, hits);
    }
    res.hits = hits;
    res.avoided = avoided;
    var ctx = { dmg: dmg, scale: u.scale, half: plan.range.half, locMode: scene.locMode };
    res.onTarget = landHits(hits - avoided, t, ctx, fixed);

    // B389: атака провалена — все пули ищут цель на линии. Удачная —
    // промахи книга не отслеживает; хоумрул 0102 отпускает их дальше.
    // B390: от уворота пули проходят мимо цели к тем, кто за ней.
    var struck = att.success || res.missByOne;
    var missed = !struck ? u.count : scene.homerule ? u.count - hits : 0;
    res.untracked = struck && !scene.homerule ? u.count - hits : 0;
    var strayCtx = { dmg: dmg, scale: u.scale, half: plan.range.half, max: plan.range.max,
      locMode: scene.strayLoc === "torso" ? "torso" : scene.locMode };
    res.line = runLine(plan.line, missed, avoided, scene, rcl, strayCtx);
    return res;
  }

  // Шальные по линии огня (B389–390). Каждому — одна атака всеми пулями,
  // что ещё летят: навык — флэт 9 или прицельный, если он хуже, попаданий —
  // по B373. Книга: атака идёт до первого задетого. Хоумрул: попавшие
  // застревают, остальные летят дальше.
  function runLine(line, missed, dodgedN, scene, rcl, ctx) {
    var out = { missed: missed, dodged: dodgedN, steps: [], left: 0, lost: 0 };
    var pool = missed, passed = false, stopped = false, inWay = 0;
    for (var i = 0; i < line.length; i++) {
      var p = line[i], step = { who: p };
      out.steps.push(step);
      if (p.where === "after" && !passed) {
        passed = true;
        pool += dodgedN;
        inWay -= 4;                   // сама цель тоже стоит на пути
      }
      // Штраф на пути — за всех, кто ближе, задело их или нет; дальше
      // и он сам стоит на пути у следующих. Свой в строю — −2 (TS37).
      var penalty = inWay;
      inWay -= p.friend === "drill" ? 2 : 4;
      step.pool = pool;
      if (stopped) { step.skip = "stopped"; continue; }
      if (pool <= 0) { step.skip = "none"; continue; }
      if (p.friend === "drill") { step.skip = "drill"; continue; }
      if (ctx.max > 0 && p.dist > ctx.max) { step.skip = "max"; continue; }
      step.parts = [["навык", scene.base || 0], ["дальность " + p.dist + " м", rangeMod(p.dist)],
        ["модиф.", p.mod], ["RoF " + pool, rofBonus(pool)], ["на пути", penalty]];
      step.purpose = sumParts(step.parts);
      step.cap = p.friend === "iff" ? 6 : 9;
      step.skill = Math.min(step.cap, step.purpose);
      step.attack = attempt(step.skill, false);
      if (!step.attack.success) continue;       // мимо — пули летят дальше
      step.hits = burstHits(step.attack.margin, rcl, pool);
      step.avoided = 0;
      if (p.dodge > 0 && !step.attack.crit) {
        step.dodge = attempt(p.dodge, true);
        step.avoided = dodged(step.dodge, step.hits);
      }
      var landed = step.hits - step.avoided;
      step.land = landHits(landed, p, ctx, ctx.locMode === "torso" ? "torso" : null);
      if (!landed) continue;                    // увернулся — летят дальше (B389)
      if (scene.homerule) pool -= landed;
      else {
        stopped = true;
        out.stoppedAt = p;
        out.lost = pool - landed;
        pool = 0;
      }
    }
    out.left = pool;
    return out;
  }

  // B409–410: подавление. Навык не выше 6 + бонус RoF (8 + бонус со станка
  // и транспорта); штрафы видимости не действуют, прицел до подавления —
  // действует. Локация всегда случайная. Попаданий за ход — не больше
  // выпущенных пуль. Дробь вплотную здесь не считается: зона — не упор.
  function suppressionSetup(scene) {
    var rof = parseRof(scene.rof), range = parseRange(scene.range);
    var units = projectiles(Math.max(1, scene.shots || 1), rof, Infinity, range.half);
    var bonus = rofBonus(units.count);
    return { rof: rof, range: range, units: units, bonus: bonus,
      cap: (scene.mounted ? 8 : 6) + bonus, dmg: parseDamage(scene.damage),
      rcl: Math.max(1, parseInt(scene.rcl, 10) || 1) };
  }

  function suppressOne(scene, setup, who, remaining) {
    var p = person(who), step = { who: p, pool: remaining, spent: 0 };
    p.where = "zone";                 // «перед целью» и «за» здесь не бывает
    if (remaining <= 0) { step.skip = "none"; return step; }
    step.parts = [["навык", scene.base || 0], ["дальность " + p.dist + " м", rangeMod(p.dist)],
      ["модиф.", p.mod], ["прицел", scene.aim || 0], ["RoF " + setup.units.count, setup.bonus]];
    step.purpose = sumParts(step.parts);
    step.cap = setup.cap;
    step.skill = Math.min(step.cap, step.purpose);
    step.attack = attempt(step.skill, false);
    if (!step.attack.success) return step;
    step.hits = burstHits(step.attack.margin, setup.rcl, remaining);
    step.avoided = 0;
    if (p.dodge > 0 && !step.attack.crit) {
      step.dodge = attempt(p.dodge, true);
      step.avoided = dodged(step.dodge, step.hits);
    }
    step.spent = step.hits - step.avoided;
    step.land = landHits(step.spent, p, { dmg: setup.dmg, scale: 1, half: setup.range.half,
      locMode: scene.locMode === "attack" ? "attack" : "bullet" }, null);
    return step;
  }

  function suppress(scene, list, remaining) {
    var setup = suppressionSetup(scene);
    if (remaining === undefined || remaining === null) remaining = setup.units.count;
    var res = { mode: "suppress", setup: setup, steps: [], start: remaining };
    (list || []).forEach(function (w) {
      var step = suppressOne(scene, setup, w, remaining);
      remaining -= step.spent;
      res.steps.push(step);
    });
    res.left = remaining;
    return res;
  }

  // ── Текст результата ─────────────────────────────────────────────────

  var LOC_NAME = { skull: "череп", face: "лицо", neck: "шея", torso: "торс", groin: "пах",
    vitals: "органы", eye: "глаз", arm: "рука", leg: "нога", hand: "кисть", foot: "стопа",
    random: "" };
  var SIDE_NAME = { R: "правая", L: "левая" };
  var SKIP = { none: "пуль до него не долетело", stopped: "шальная очередь уже остановилась (B390)",
    drill: "свой в строю, не задевается (TS37)", max: "дальше Max ствола" };

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function plural(n, one, few, many) {
    var a = Math.abs(n) % 100, b = a % 10;
    return n + " " + (a > 10 && a < 20 ? many : b === 1 ? one : b > 1 && b < 5 ? few : many);
  }
  function bullets(n) { return plural(n, "пуля", "пули", "пуль"); }
  function hitsWord(n) { return n ? plural(n, "попадание", "попадания", "попаданий") : "мимо"; }
  function signed(n) { return n > 0 ? "+" + n : "−" + (-n); }
  function numText(n) { return n < 0 ? "−" + (-n) : String(n); }
  function glyphs(dice) {
    return (dice || []).map(function (v) { return "<gc-dice>&#" + (9855 + v) + ";</gc-dice>"; }).join("");
  }
  function multText(m) {
    if (Math.abs(m - 1 / 3) < 1e-9) return "⅓";
    if (Math.abs(m - 0.2) < 1e-9) return "⅕";
    if (Math.abs(m - 0.1) < 1e-9) return "1/10";
    if (m === 0.5) return "½";
    return String(m).replace(".", ",");
  }
  function placeName(pl) {
    var s = (pl.side ? SIDE_NAME[pl.side] + " " : "") + LOC_NAME[pl.loc];
    return s.charAt(0).toUpperCase() + s.slice(1);
  }

  // «14 −4 (дальность 10 м) +4 (RoF 20)»: первым — навык, дальше ненулевые.
  function partsText(parts) {
    var s = numText(parts[0][1]);
    for (var i = 1; i < parts.length; i++) {
      if (parts[i][1]) s += " " + signed(parts[i][1]) + " (" + parts[i][0] + ")";
    }
    return s;
  }

  // B389 словами самой книги: флэт 9 или прицельный навык, если он хуже.
  // Для подавления вместо девятки — потолок B410.
  function skillText(st) {
    var cap = st.who.where === "zone" ? "потолок " + st.cap
      : st.cap === 6 ? "потолок 6 по IFF" : "флэт 9";
    var aimed = "прицельно " + partsText(st.parts) + " = " + numText(st.purpose);
    if (st.purpose >= st.cap) return cap + " <span class='oc-dim'>(" + aimed + ")</span>";
    return aimed + ", ниже, чем " + cap;
  }

  function rollText(a) {
    if (a.noRoll) return "навык ниже 3 — бросать нельзя (B345), мимо";
    var s = (a.dice ? glyphs(a.dice) + " = " : "свой бросок ") + a.total + " против " + numText(a.skill) + ": ";
    if (a.crit) return s + "<b>крит</b>";
    if (a.fumble) return s + "<b>критический провал</b>";
    return s + (a.success ? "успех на " + a.margin : "провал на " + (-a.margin));
  }

  function hitText(h) {
    var s = "<div class='oc-hit'>• " + placeName(h.place);
    if (h.place.roll && !h.repeat) s += " <span class='oc-dim'>(" + h.place.roll.total + ")</span>";
    if (!h.roll) return s + " — урон не разобран</div>";
    var w = h.wound, r = h.roll;
    s += ": " + glyphs(r.dice) + (r.adds ? (r.adds > 0 ? "+" : "") + r.adds : "") +
      (r.mult !== 1 ? " ×" + multText(r.mult) : "") + " = " + r.basic;
    if (h.halved) s += ", за 1/2D вдвое = " + h.basic;
    if (w.dr) s += " − DR " + w.dr;
    if (!w.pen) {
      s += " → <b>не пробило</b>";
      if (w.blunt) s += " <span class='oc-dim'>(гибкая броня — заброневая травма " + w.blunt + " HP, B379)</span>";
      return s + "</div>";
    }
    if (w.dr) s += " = " + w.pen;
    if (w.mult !== 1) s += " ×" + multText(w.mult);
    s += " → <b>" + w.injury + " HP</b>";
    var notes = [];
    if (w.crippled) notes.push("покалечена, сверх порога потеряно");
    if (w.blinded) notes.push("глаз ослеп");
    if (w.major) notes.push("тяжёлая рана");
    if (notes.length) s += " <span class='oc-dim'>— " + notes.join(", ") + "</span>";
    return s + "</div>";
  }

  function landText(land) {
    if (!land || !land.hits.length) return "";
    var s = "";
    land.hits.forEach(function (h) { s += hitText(h); });
    if (land.hits.length > 1 && land.hits[0].roll) {
      s += "<div class='oc-hit'>Итого: <b>" + land.injury + " HP</b></div>";
    }
    return s;
  }

  function stepText(st, n) {
    var p = st.who;
    var where = p.where === "after" ? "за целью, " : p.where === "before" ? "перед целью, " : "";
    var s = "<div class='oc-step'>" + n + ". <b>" + esc(p.name || "без имени") + "</b> " +
      "<span class='oc-dim'>(" + where + p.dist + " м)</span>";
    if (st.skip) return s + " — " + SKIP[st.skip] + "</div>";
    s += ": " + skillText(st) + " · " + rollText(st.attack);
    if (st.attack.success) {
      s += " → " + hitsWord(st.hits);
      if (st.dodge) s += "; уворот " + rollText(st.dodge) + " → " + (st.avoided ? "снял " + st.avoided : "не ушёл");
      else if (st.attack.crit) s += "; крит — без защиты (B326)";
    }
    return s + "</div>" + landText(st.land);
  }

  function lineText(L, res) {
    var s = "", hasLine = L.steps.length > 0;
    if (L.missed || L.dodged) {
      var src = [];
      if (L.missed) {
        src.push(bullets(L.missed) + " мимо цели" +
          (res.attack.success || res.missByOne ? " (хоумрул 0102)" : " — атака провалена (B389)"));
      }
      if (L.dodged) src.push(L.dodged + " от уворота — к тем, кто за целью (B390)");
      s += "<div class='oc-step'><b>Шальные</b>: " + src.join("; ") + "</div>";
      if (!hasLine) s += "<div class='oc-hit oc-dim'>На линии огня никого не вписано.</div>";
    }
    if (L.missed || L.dodged) L.steps.forEach(function (st, i) { s += stepText(st, i + 1); });
    if (L.stoppedAt) {
      s += "<div class='oc-dim'>Книга (B390): шальная атака кончается на первом задетом" +
        (L.lost ? "; ещё " + bullets(L.lost) + " книга не отслеживает" : "") + ".</div>";
    } else if ((L.missed || L.dodged) && hasLine && L.left > 0) {
      s += "<div class='oc-dim'>Дальше линии ушли " + bullets(L.left) + ".</div>";
    }
    if (res.untracked && hasLine) {
      s += "<div class='oc-dim'>Мимо удачной очереди ушли " + bullets(res.untracked) +
        ": книга их не отслеживает, шальные — только от проваленной атаки и от уворота (B389–390).</div>";
    }
    return s;
  }

  function renderFire(res, label) {
    var a = res.attack, landed = res.hits - res.avoided;
    var cls = landed > 0 ? "success" : "fail";
    if (a.crit) cls += " crit-success";
    if (a.fumble) cls += " crit-fail";
    var s = "<gc-rolled class='oc-res " + cls + "'><b>" + esc(label) + "</b>: " + bullets(res.units.count) +
      (res.units.close ? " (дробь вплотную, урон и DR ×" + res.units.scale + ", B409)" : "") +
      ", Rcl " + res.rcl + (res.dmg ? ", " + esc(res.dmg.text) : "");
    s += "<div>Атака" + (a.native ? " из «Атаки дистанционной»" : ": навык " + partsText(res.parts) + " = " + numText(res.skill)) +
      " · " + rollText(a) + " → <b>" + hitsWord(res.hits) + "</b>" +
      (res.missByOne ? " — промах на 1, пуля в торс (B552)" : "") + "</div>";
    if (res.dodge) {
      s += "<div>Уворот цели " + rollText(res.dodge) + " → " +
        (res.avoided ? "снял " + res.avoided + " из " + res.hits : "не ушёл") + "</div>";
    } else if (res.hits && a.crit) {
      s += "<div class='oc-dim'>Крит — цель не защищается (B326).</div>";
    }
    if (landed) s += "<div><b>По цели</b>:</div>" + landText(res.onTarget);
    return s + lineText(res.line, res) + "</gc-rolled>";
  }

  function renderSuppress(res, label) {
    var landed = 0;
    res.steps.forEach(function (st) { landed += st.spent; });
    var s = "<gc-rolled class='oc-res " + (landed ? "success" : "fail") + "'><b>" + esc(label) +
      "</b>: подавление, " + bullets(res.setup.units.count) + " в зону, потолок навыка " +
      res.setup.cap + " (B410)";
    if (!res.steps.length) s += "<div class='oc-dim'>В зону никто не вошёл.</div>";
    res.steps.forEach(function (st, i) { s += stepText(st, i + 1); });
    return s + "<div class='oc-dim'>Пуль на этот ход осталось: " + res.left + " из " +
      res.setup.units.count + ".</div></gc-rolled>";
  }

  E.judge = judge;
  E.attempt = attempt;
  E.rofBonus = rofBonus;
  E.rangeMod = rangeMod;
  E.parseDamage = parseDamage;
  E.parseRof = parseRof;
  E.parseRange = parseRange;
  E.burstHits = burstHits;
  E.dodged = dodged;
  E.randomLocation = randomLocation;
  E.woundMult = woundMult;
  E.wound = wound;
  E.rollDamage = rollDamage;
  E.projectiles = projectiles;
  E.landHits = landHits;
  E.lineOrder = lineOrder;
  E.attackPlan = attackPlan;
  E.fire = fire;
  E.runLine = runLine;
  E.suppressionSetup = suppressionSetup;
  E.suppress = suppress;
  E.renderFire = renderFire;
  E.renderSuppress = renderSuppress;

  // Без листа (тесты, консоль без Ментора) — только движок.
  if (typeof $ !== "function" || typeof gm !== "function") {
    root.ochered = { api: E };
    return;
  }

  // ═══════════════════════════════════════════════════════════════════
  // ЛИСТ — окно в стиле родных инструментов Ментора (решение 0077):
  //   toolPopup(html, "Закрыть", null, null, null, onShow);
  //   <var class='editable spinner'> — синие числа, <skill-roll> — кость,
  //   <skill-results> — куда падают броски.
  // Строки людей — обычные <input>: спиннеры Ментора оживляет bindEvents(),
  // а перевызывать его на каждую добавленную строку — чужие побочные
  // эффекты. Поэтому спиннеры только у полей, которые есть с самого начала.

  var STORE = "chdp-ochered";
  var DEFAULT_FORM = { weapon: -1, damage: "4d+2 pi", rof: "20", rcl: 2, range: "150/1500",
    shots: 20, base: 12, t_dist: 10, t_mod: 0, t_aim: 0, t_dodge: 0, t_dr: 0, t_torso: false,
    t_hp: 10, t_loc: "torso", t_body: "living", s_aim: 0, mounted: false, locMode: "bullet",
    strayRandom: true, homerule: false };

  function load() {
    var saved = null;
    try { saved = JSON.parse(localStorage.getItem(STORE) || "null"); } catch (e) { saved = null; }
    var st = { mode: "burst", form: {}, people: [], supp: null, native: null };
    if (saved) {
      st.mode = saved.mode === "suppress" ? "suppress" : "burst";
      st.people = Array.isArray(saved.people) ? saved.people : [];
      st.supp = saved.supp || null;
      st.form = saved.form || {};
    }
    Object.keys(DEFAULT_FORM).forEach(function (k) {
      if (st.form[k] === undefined) st.form[k] = DEFAULT_FORM[k];
    });
    return st;
  }

  function save() {
    try {
      localStorage.setItem(STORE, JSON.stringify({ mode: state.mode, form: state.form,
        people: state.people, supp: state.supp }));
    } catch (e) { /* приватное окно — живём без памяти */ }
  }

  var state = prev.state || load();
  var weapons = [];

  function has(fn) { return typeof root[fn] === "function"; }

  // Стволы с листа: всё, у чего есть <ranged_weapon>, — снаряжение, импланты,
  // врождённые атаки. Значения берём так же, как родной инструмент: сначала
  // посчитанные Ментором (*-result), потом исходные.
  function sheetWeapons() {
    var list = [], seen = {};
    gm("ranged_weapon").each(function () {
      var w = $(this), owner = w.parent();
      function val(tag) { return $.trim(w.children(tag).not(".gc-source-value").first().text()); }
      var name = $.trim(owner.children("name").first().text() || owner.children("description").first().text());
      var usage = val("usage");
      var item = {
        name: (name || "ствол") + (usage ? " — " + usage : ""),
        damage: val("damage-result") || val("damage"),
        rof: val("rate_of_fire") || "1",
        rcl: parseInt(val("recoil"), 10) || 1,
        range: val("range-result") || val("range"),
        skill: parseInt(val("gc-level"), 10) || 10
      };
      var key = item.name + "|" + item.damage + "|" + item.rof;
      if (!seen[key]) { seen[key] = 1; list.push(item); }
    });
    return list;
  }

  function applyWeapon(i) {
    var w = weapons[i], f = state.form;
    f.weapon = w ? i : -1;
    if (!w) return;
    f.damage = w.damage;
    f.rof = w.rof;
    f.rcl = w.rcl;
    f.range = w.range;
    f.base = w.skill;
    f.shots = parseRof(w.rof).rof;
  }

  function int(sel, def) {
    var v = parseInt($(sel).text(), 10);
    return isNaN(v) ? def : v;
  }

  function syncForm() {
    var f = state.form;
    f.damage = $.trim($("#oc_dmg").text());
    f.rof = $.trim($("#oc_rof").text());
    f.rcl = int("#oc_rcl", 1);
    f.range = $.trim($("#oc_range").text());
    f.shots = int("#oc_shots", 1);
    f.base = int("#oc_base", 10);
    f.t_dist = int("#oc_t_dist", 0);
    f.t_mod = int("#oc_t_mod", 0);
    f.t_aim = int("#oc_t_aim", 0);
    f.t_dodge = int("#oc_t_dodge", 0);
    f.t_dr = int("#oc_t_dr", 0);
    f.t_torso = $("#oc_t_torso").val() === "1";
    f.t_hp = int("#oc_t_hp", 10);
    f.t_loc = $("#oc_t_loc").val();
    f.t_body = $("#oc_t_body").val();
    f.s_aim = int("#oc_s_aim", 0);
    f.mounted = $("#oc_mounted").is(":checked");
    f.locMode = $("#oc_locmode").val();
    f.strayRandom = $("#oc_stray_rand").is(":checked");
    f.homerule = $("#oc_homerule").is(":checked");
    save();
  }

  function readScene() {
    var f = state.form, roll = parseInt($("#oc_t_roll").val(), 10);
    return {
      mode: state.mode, damage: f.damage, rof: f.rof, rcl: f.rcl, range: f.range,
      shots: f.shots, base: f.base, locMode: f.locMode, homerule: f.homerule,
      strayLoc: f.strayRandom ? "random" : "torso", mounted: f.mounted, aim: f.s_aim,
      target: { name: "Цель", where: "target", dist: f.t_dist, mod: f.t_mod, aim: f.t_aim,
        dodge: f.t_dodge, dr: f.t_dr, drTorso: f.t_torso, hp: f.t_hp, body: f.t_body, loc: f.t_loc },
      roll: roll >= 3 && roll <= 18 ? roll : null,
      attack: state.native ? state.native.attack : null,
      line: state.people
    };
  }

  function weaponLabel() {
    var w = weapons[state.form.weapon];
    return w ? w.name : "Очередь";
  }

  var CSS =
    "tool.ochered .oc-ref{position:absolute;right:20px;opacity:.6}" +
    "tool.ochered h3{margin:12px 0 4px;font-size:105%}" +
    "tool.ochered .oc-small{font-size:90%}" +
    "tool.ochered .oc-dim{opacity:.65;font-weight:normal}" +
    "tool.ochered .oc-scroll{overflow-x:auto;max-width:100%}" +
    "tool.ochered table.oc-people{border-collapse:collapse;font-size:90%}" +
    "tool.ochered .oc-people th{font-weight:normal;opacity:.7;text-align:left;padding:0 3px;white-space:nowrap}" +
    "tool.ochered .oc-people td{padding:1px 3px;white-space:nowrap}" +
    "tool.ochered .oc-people input[type=number]{width:3.4em}" +
    "tool.ochered .oc-people input.oc-name{width:8em}" +
    "tool.ochered .oc-hit{margin-left:1.4em}" +
    "tool.ochered .oc-step{margin-top:4px}" +
    "tool.ochered .oc-warn{color:#c0392b}" +
    "tool.ochered #oc_native_drop{cursor:pointer;text-decoration:underline}" +
    "tool.ochered[data-mode=burst] .oc-supp,tool.ochered[data-mode=suppress] .oc-burst{display:none}";

  var LOC_OPTIONS = [["random", "случайная (B400)"], ["torso", "торс"], ["vitals", "органы −3"],
    ["groin", "пах −3"], ["skull", "череп −7"], ["face", "лицо −5"], ["neck", "шея −5"],
    ["eye", "глаз −9"], ["arm", "рука −2"], ["leg", "нога −2"], ["hand", "кисть −4"], ["foot", "стопа −4"]];
  var BODY_OPTIONS = [["living", "живой"], ["unliving", "неживой"], ["homogenous", "однородный"],
    ["diffuse", "рассеянный"]];
  var COVER_OPTIONS = [["", "везде"], ["1", "торс"]];

  function options(cur, pairs) {
    return pairs.map(function (p) {
      return "<option value='" + p[0] + "'" + (String(p[0]) === String(cur) ? " selected" : "") + ">" +
        p[1] + "</option>";
    }).join("");
  }
  function select(id, cur, pairs) { return "<select id='" + id + "'>" + options(cur, pairs) + "</select>"; }
  function cell(key, cur, pairs) { return "<select data-k='" + key + "'>" + options(cur, pairs) + "</select>"; }
  function spin(id, v, extra) {
    return "<var id='" + id + "' class='editable spinner" + (extra || "") + "'>" + v + "</var>";
  }
  function edit(id, v) { return "<var id='" + id + "' class='editable'>" + esc(v) + "</var>"; }
  function check(id, on, label, title) {
    return "<label" + (title ? " title='" + esc(title) + "'" : "") + "><input type='checkbox' id='" + id + "'" +
      (on ? " checked" : "") + "> " + label + "</label>";
  }

  function newPerson() {
    return { name: "Посторонний " + (state.people.length + 1), where: "before", dist: 5, mod: 0,
      dodge: 0, dr: 0, drTorso: false, hp: 10, body: "living", friend: "" };
  }

  function rowHtml(p, i, burst) {
    function num(key, min) {
      return "<td><input type='number'" + (min !== undefined ? " min='" + min + "'" : "") +
        " data-k='" + key + "' value='" + (+p[key] || 0) + "'></td>";
    }
    var h = "<tr class='oc-row' data-i='" + i + "'><td><input class='oc-name' data-k='name' value='" +
      esc(p.name || "") + "' placeholder='кто'></td>";
    if (burst) h += "<td>" + cell("where", p.where, [["before", "перед"], ["after", "за"]]) + "</td>";
    h += num("dist", 0) + num("mod") + num("dodge", 0) +
      "<td><input type='number' min='0' data-k='dr' value='" + (+p.dr || 0) + "'> " +
      cell("drTorso", p.drTorso ? "1" : "", COVER_OPTIONS) + "</td>" +
      num("hp", 1) + "<td>" + cell("body", p.body, BODY_OPTIONS) + "</td>";
    if (burst) h += "<td>" + cell("friend", p.friend, [["", "—"], ["iff", "IFF"], ["drill", "строй"]]) + "</td>";
    else h += "<td><button class='button-thin oc-one' title='Вошёл в зону — бросить по нему'>🎲</button></td>";
    return h + "<td><button class='button-thin secondary oc-del' title='Убрать'>✕</button></td></tr>";
  }

  function drawPeople() {
    var burst = state.mode !== "suppress";
    var head = "<tr><th>кто</th>" +
      (burst ? "<th title='Перед целью или за ней (B389)'>где</th>" : "") +
      "<th title='Метры от стрелка'>дист.</th>" +
      "<th title='SM, укрытие, поза: прибавка к прицельному навыку по нему'>модиф.</th>" +
      "<th title='0 — не уворачивается: не видит стрелка или не может'>уворот</th>" +
      "<th title='Броня: везде или только торс и пах'>DR</th><th>HP</th><th>тело</th>" +
      (burst ? "<th title='IFF: программа «Свой-чужой», потолок 6 (Pyramid MSF 15). Строй: Battle Drills, не задевается (TS37)'>свой</th>" : "<th></th>") +
      "<th></th></tr>";
    var rows = state.people.map(function (p, i) { return rowHtml(p, i, burst); }).join("");
    if (!state.people.length) {
      rows = "<tr><td colspan='10' class='oc-dim'>" + (burst
        ? "Никого: шальные уйдут в стену. Лежащих и сидящих не вписывайте, если стрелок не на их уровне (B389)."
        : "Пока никого: впишите, кто входит в зону, по порядку.") + "</td></tr>";
    }
    $("modalpopup table.oc-people").html(head + rows);
  }

  function readCell(el) {
    var row = $(el).closest(".oc-row"), p = state.people[row.data("i")];
    if (!p) return;
    var k = $(el).data("k"), v = el.value;
    if (k === "drTorso") v = v === "1";
    else if (el.type === "number") v = parseFloat(v) || 0;
    p[k] = v;
    save();
  }

  function refresh() {
    syncForm();
    var sc = readScene(), info = [];
    var rof = parseRof(sc.rof), dmg = parseDamage(sc.damage);
    if (!dmg) info.push("<span class='oc-warn'>Урон «" + esc(sc.damage) + "» не разобран: попадания посчитаю, раны — нет.</span>");
    if (sc.shots > rof.rof * 1) info.push("<span class='oc-warn'>Выстрелов больше, чем RoF " + rof.rof + ".</span>");
    if (rof.fullAuto && sc.shots < Math.ceil(rof.rof / 4)) {
      info.push("<span class='oc-warn'>Ствол бьёт только очередями: не меньше " + Math.ceil(rof.rof / 4) + " (B408).</span>");
    }
    if (sc.mode === "suppress") {
      var setup = suppressionSetup(sc);
      var left = state.supp && state.supp.total === setup.units.count ? state.supp.left : setup.units.count;
      if (rof.rof < 5) info.push("<span class='oc-warn'>Подавлять можно при RoF 5 и выше (B409).</span>");
      info.push("Потолок навыка: " + (sc.mounted ? 8 : 6) + " + " + setup.bonus + " за " + bullets(setup.units.count) +
        " = <b>" + setup.cap + "</b> (B410). Штрафы видимости не действуют. Пуль на этот ход: <b>" + left + "</b>.");
    } else if (state.native) {
      var a = state.native.attack;
      info.push("Атака перенесена из «Атаки дистанционной»: " + glyphs(a.dice) + " = " + a.total +
        " против " + a.skill + ". <a id='oc_native_drop'>Бросать здесь</a>" +
        (state.native.note ? "<br><span class='oc-warn'>Локация «" + esc(state.native.note) +
          "» из Martial Arts здесь считается как торс — её особый урон смотрите в родном инструменте.</span>" : ""));
    } else {
      var plan = attackPlan(sc);
      info.push("Навык атаки: " + partsText(plan.parts) + " = <b>" + numText(plan.skill) + "</b>");
      if (plan.units.close) {
        info.push("Дробь вплотную, ближе 10 % от 1/2D: " + bullets(plan.units.count) + ", урон и DR ×" +
          plan.units.scale + " (B409).");
      }
    }
    $("#oc_info").html(info.join("<br>"));
    var label = state.native ? "→" : numText(attackPlan(sc).skill);
    $("#oc_roll").html("<gc-skill-roll class='discord-color' title='Огонь: атака, уворот, раны, шальные'>" +
      label + "</gc-skill-roll>");
    $("#oc_roll gc-skill-roll").off("click").on("click", fireNow);
  }

  function show(block, title) {
    if (has("addTimeAsTitle")) addTimeAsTitle(block);
    $("#oc_out").prepend(block);
    if (has("textualizeAndSendToDiscord")) textualizeAndSendToDiscord(block, title);
  }

  function fireNow() {
    syncForm();
    var sc = readScene();
    var res = fire(sc);
    var block = $(renderFire(res, weaponLabel()));
    // Таблица критов B556 — так же, как в родном инструменте. К одной пуле
    // или ко всем она относится, книга не говорит: решает ГМ.
    if (!res.attack.native && has("toolRollCrit") && (res.attack.crit || res.attack.fumble)) {
      var head = sc.target.loc === "skull" || sc.target.loc === "face";
      block.append("<crit>" + toolRollCrit(res.attack.fumble ? "fail" : head ? "success-head" : "success") +
        (res.attack.crit && res.hits > 1 ? " <span class='oc-dim'>(к одной пуле или ко всем — книга молчит, решает ГМ)</span>" : "") +
        "</crit>");
    }
    show(block, "Очередь — " + weaponLabel());
    state.native = null;           // перенесённая атака разыгрывается один раз
    $("#oc_t_roll").val("");
    refresh();
  }

  function suppressSome(list) {
    syncForm();
    var sc = readScene(), setup = suppressionSetup(sc);
    if (!state.supp || state.supp.total !== setup.units.count) {
      state.supp = { total: setup.units.count, left: setup.units.count };
    }
    var res = suppress(sc, list, state.supp.left);
    state.supp.left = res.left;
    save();
    show($(renderSuppress(res, weaponLabel())), "Подавление — " + weaponLabel());
    refresh();
  }

  function openTool(pre) {
    if (!has("toolPopup")) {
      alert("Инструменты Ментора не найдены: tools.js не загружен.");
      return;
    }
    weapons = sheetWeapons();
    var f = state.form;
    if (pre) {
      f.weapon = -1;
      f.damage = pre.damage;
      f.rof = pre.rof;
      f.rcl = pre.rcl;
      f.range = pre.range;
      f.shots = pre.shots;
      f.base = pre.base;
      f.t_dist = pre.target.dist;
      f.t_dr = pre.target.dr;
      f.t_loc = pre.target.loc;
      f.t_body = pre.target.body;
      state.mode = "burst";
      state.native = { attack: pre.attack, note: pre.locNote };
      // Имя ствола родной инструмент не показывает — узнаём по урону и RoF.
      for (var k = 0; k < weapons.length; k++) {
        if (weapons[k].damage === pre.damage && weapons[k].rof === pre.rof) { f.weapon = k; break; }
      }
    } else {
      state.native = null;
      if (!weapons[f.weapon] && weapons.length) {
        var auto = 0;
        for (var i = 0; i < weapons.length; i++) {
          if (parseRof(weapons[i].rof).rof > 3) { auto = i; break; }
        }
        applyWeapon(auto);
      }
    }

    var weaponOptions = [[-1, "— вручную —"]].concat(weapons.map(function (w, i) { return [i, esc(w.name)]; }));
    var discordBtn = typeof toolsDiscordButtonHtml !== "undefined" ? toolsDiscordButtonHtml : "";
    var hidden = typeof toolsDiscordHiddenHtml !== "undefined" ? toolsDiscordHiddenHtml : "";

    var html =
      "<tool class='ochered' data-mode='" + state.mode + "'><style>" + CSS + "</style>" + discordBtn +
      "<span class='oc-ref'>B373 · B389 · B409</span>" +
      "<h2><i class='i icon-target'></i> Очередь</h2>" +
      "<line><label><input type='radio' name='oc_mode' value='burst'" + (state.mode !== "suppress" ? " checked" : "") +
        "> по цели и шальные</label> &nbsp; <label><input type='radio' name='oc_mode' value='suppress'" +
        (state.mode === "suppress" ? " checked" : "") + "> подавляющий огонь</label></line>" +
      "<line>Ствол " + select("oc_weapon", f.weapon, weaponOptions) + "</line>" +
      "<line class='oc-small'>урон " + edit("oc_dmg", f.damage) + " · RoF " + edit("oc_rof", f.rof) +
        " · Rcl " + spin("oc_rcl", f.rcl, " spinner-positive") + " · дальность " + edit("oc_range", f.range) + "</line>" +
      "<line>Выстрелов " + spin("oc_shots", f.shots, " spinner-positive") + " &nbsp; Навык " + spin("oc_base", f.base) +
        "<note-block>Навык стрелка с общими модификаторами: шок, поза, видимость. Дальность, прицел, RoF " +
        "и люди на линии считаются сами.</note-block></line>" +

      "<div class='oc-burst'><h3>Цель</h3>" +
        "<line>дистанция " + spin("oc_t_dist", f.t_dist, " spinner-not-negative") + " м · модиф. " + spin("oc_t_mod", f.t_mod) +
          " · прицел " + spin("oc_t_aim", f.t_aim, " spinner-not-negative") + "</line>" +
        "<line>локация " + select("oc_t_loc", f.t_loc, LOC_OPTIONS) + " · тело " + select("oc_t_body", f.t_body, BODY_OPTIONS) + "</line>" +
        "<line>уворот " + spin("oc_t_dodge", f.t_dodge, " spinner-not-negative") + " · DR " +
          spin("oc_t_dr", f.t_dr, " spinner-not-negative") + " " + select("oc_t_torso", f.t_torso ? "1" : "", COVER_OPTIONS) +
          " · HP " + spin("oc_t_hp", f.t_hp, " spinner-positive") + "</line>" +
        "<line class='oc-small'>свой бросок атаки <input id='oc_t_roll' type='number' min='3' max='18' " +
          "style='width:3.4em' placeholder='3d'> — пусто: кинет сам</line>" +
      "</div>" +

      "<div class='oc-supp'><line>" + check("oc_mounted", f.mounted, "со станка или с транспорта",
        "Потолок 8 + бонус RoF вместо 6 + бонус (B410)") + " · прицел до подавления " +
        spin("oc_s_aim", f.s_aim, " spinner-not-negative") + "</line></div>" +

      "<h3 class='oc-burst'>Линия огня <span class='oc-dim'>— кто на пути пули и за целью</span></h3>" +
      "<h3 class='oc-supp'>Кто входит в зону <span class='oc-dim'>— по порядку</span></h3>" +
      "<div class='oc-scroll'><table class='oc-people'></table></div>" +
      "<line><button id='oc_add' class='button-thin secondary'>+ человек</button> " +
        "<button id='oc_clear' class='button-thin secondary'>очистить</button></line>" +

      "<line class='oc-small'>случайная локация " + select("oc_locmode", f.locMode,
        [["bullet", "на каждую пулю"], ["attack", "одна на атаку"]]) +
        "<span class='oc-burst'> · " + check("oc_stray_rand", f.strayRandom, "шальным — случайная (B400)",
        "Без галочки шальные бьют в торс") + "</span></line>" +
      "<line class='oc-burst'>" + check("oc_homerule", f.homerule, "<b>Хоумрул</b> (решение 0102): все промахи летят дальше") +
        "<note-block>Книга: шальные — только от проваленной атаки и от уворота цели, а шальная очередь " +
        "останавливается на первом задетом (B389–390). С галочкой летят и промахи удачной очереди, " +
        "и остаток после каждого задетого.</note-block></line>" +

      "<note-block id='oc_info'></note-block>" +
      "<line><span class='oc-burst'><skill-roll id='oc_roll'></skill-roll></span>" +
        "<span class='oc-supp'><button id='oc_all' class='button-thin'>🎲 все по порядку</button> " +
        "<button id='oc_reset' class='button-thin secondary'>↺ новый ход</button></span>" + hidden +
        "<skill-results id='oc_out'></skill-results></line>" +
      "</tool>";

    toolPopup(html, "Закрыть", null, null, null, function () {
      var box = $("modalpopup tool.ochered");
      $("modalpopup").addClass("max-height wide");
      if (has("bindEvents")) bindEvents();
      drawPeople();

      box.on("change keyup", ".editable", refresh);
      box.on("change", "#oc_t_loc, #oc_t_body, #oc_t_torso, #oc_locmode, #oc_stray_rand, #oc_homerule, #oc_mounted", refresh);
      box.on("change", "#oc_weapon", function () {
        applyWeapon(parseInt(this.value, 10));
        var w = state.form;
        $("#oc_dmg").text(w.damage);
        $("#oc_rof").text(w.rof);
        $("#oc_rcl").text(w.rcl);
        $("#oc_range").text(w.range);
        $("#oc_base").text(w.base);
        $("#oc_shots").text(w.shots);
        refresh();
      });
      box.on("change", "input[name=oc_mode]", function () {
        state.mode = this.value === "suppress" ? "suppress" : "burst";
        box.attr("data-mode", state.mode);
        drawPeople();
        refresh();
      });
      box.on("input change", ".oc-row [data-k]", function () { readCell(this); refresh(); });
      box.on("click", "#oc_add", function () { state.people.push(newPerson()); drawPeople(); save(); refresh(); });
      box.on("click", "#oc_clear", function () { state.people = []; drawPeople(); save(); refresh(); });
      box.on("click", ".oc-del", function () {
        state.people.splice($(this).closest(".oc-row").data("i"), 1);
        drawPeople();
        save();
        refresh();
      });
      box.on("click", ".oc-one", function () {
        var p = state.people[$(this).closest(".oc-row").data("i")];
        if (p) suppressSome([p]);
      });
      box.on("click", "#oc_all", function () { state.supp = null; suppressSome(state.people); });
      box.on("click", "#oc_reset", function () { state.supp = null; save(); refresh(); });
      box.on("click", "#oc_native_drop", function () { state.native = null; refresh(); });
      refresh();
    });
  }

  // ═══════════════════════════════════════════════════════════════════
  // РОДНАЯ «АТАКА ДИСТАНЦИОННАЯ». makeToolRoll() зовёт toolRangedAttack
  // по имени из глобальной области, поэтому подмена на window работает.
  // Сам инструмент не трогаем: ждём, пока его бросок ляжет в skill-results,
  // и кладём под ним кнопку. Ничего не нашли — молчим, родное не ломаем.

  var NATIVE_LOC = { random: "random", torso: "torso", skull: "skull", face: "face", neck: "neck",
    groin: "groin", vitals: "vitals", eyes: "eye", arms: "arm", legs: "leg", hands: "hand", feet: "foot" };
  var NATIVE_BODY = { unliving: "unliving", homogenous: "homogenous", diffuse: "diffuse" };
  var GLYPH = { "⚀": 1, "⚁": 2, "⚂": 3, "⚃": 4, "⚄": 5, "⚅": 6 };

  function readNative(rolled, success) {
    var total = parseInt(rolled.children("val").first().text(), 10), dice = [];
    rolled.children("gc-dice").each(function () {
      var v = GLYPH[$.trim($(this).text())];
      if (v) dice.push(v);
    });
    var nloc = $("#c_location option:selected").attr("location") || "torso";
    function n(sel) { return parseInt($(sel).text(), 10) || 0; }
    return {
      damage: $.trim($("modalpopup damage").first().text()),
      rof: $.trim($("modalpopup rate_of_fire").first().text()),
      rcl: parseInt($("modalpopup recoil").first().text(), 10) || 1,
      range: $.trim($("modalpopup range").first().text()),
      shots: n("#c_shots") || 1,
      base: n("#c_skill_level") + n("#c_mod") + (parseInt($("#c_visibility").val(), 10) || 0),
      target: { dist: n("#c_dist"), dr: n("#c_dr"), loc: NATIVE_LOC[nloc] || "torso",
        body: NATIVE_BODY[$("#c_special_target").val()] || "living" },
      locNote: NATIVE_LOC[nloc] ? "" : $.trim($("#c_location option:selected").text()),
      // skillRoll() пишет в success разницу «бросок − навык»: плюс — провал.
      attack: { total: total, skill: total - success, dice: dice.length === 3 ? dice : null }
    };
  }

  function offerFromNative(rolled) {
    var success = parseInt(rolled.attr("success"), 10);
    if (isNaN(success) || !rolled.children("val").length) return;     // «в тёмную» и прочее
    if (/Отказ/.test(rolled.find("ammo-warning").text())) return;     // ствол отказал — разбирать нечего
    var btn = $("<button class='button-thin secondary' style='margin-top:6px'>" +
      "<i class='i icon-target'></i> Очередь: уворот, локации, шальные →</button>");
    btn.on("click", function (e) {
      e.stopPropagation();
      var pre = readNative(rolled, success);
      $("modalpopup .ok").first().click();   // родное «Закрыть»: так сохранятся списанные патроны
      openTool(pre);
    });
    rolled.append($("<div class='oc-native'></div>").append(btn));
  }

  function watchNative() {
    var box = $("modalpopup skill-results").get(0);
    if (!box || typeof MutationObserver !== "function") return;
    new MutationObserver(function (records) {
      records.forEach(function (rec) {
        for (var i = 0; i < rec.addedNodes.length; i++) {
          var node = rec.addedNodes[i];
          if (node.nodeName && node.nodeName.toLowerCase() === "gc-rolled") offerFromNative($(node));
        }
      });
    }).observe(box, { childList: true });
  }

  function hookNative() {
    var orig = root.toolRangedAttack;
    if (typeof orig !== "function" || orig.ochered) return;
    var wrapped = function () {
      var out = orig.apply(this, arguments);
      try { watchNative(); } catch (e) { if (root.console) console.warn("Очередь:", e); }
      return out;
    };
    wrapped.ochered = true;
    root.toolRangedAttack = wrapped;
  }

  // Кнопка в штатной сетке инструментов — тем же классом, что у ХРОМа
  // (решение 0077): <div class="hide-when-custom-lib gurps-tools">.
  function installToolButton() {
    if ($("#ochered-tool-btn").length) return;
    var place = $(".gurps-tools").first();
    if (!place.length) place = $("span.tools").first();
    if (!place.length) return;
    var btn = $("<button id='ochered-tool-btn' class='button-thin secondary not-roll' " +
      "title='Очередь: попадания по цели, шальные пули, подавляющий огонь'>" +
      "<i class='i icon-target'></i> <label><b>ОЧЕРЕДЬ</b></label></button>");
    btn.on("click", function () { openTool(); });
    place.append(btn);
  }

  hookNative();
  installToolButton();

  root.ochered = { api: E, state: state, tool: openTool };
})();
