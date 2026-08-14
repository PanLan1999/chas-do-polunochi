#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Строит книжную лесенку имплантов — данные/book_implants.yaml.

    python скрипты/derive_book_implants.py

## Зачем нужна лесенка

Соавтор потребовал считать весь имплантный каталог «Часа до полуночи»
нелегитимным, пока он не проверен по правилам GURPS. Проверять можно
только об что-то. Для оружия таким «что-то» стал `cartridges.yaml`,
выведенный из книжных таблиц: после него стало видно, что пистолеты
сеттинга горячее книжных в полтора раза, и спор пошёл о числах, а не
о вкусах.

Здесь то же самое для хрома: 69 книжных статблокoв Ultra-Tech со стр.
209-219, каждый со своими чертами, скобками, итогом очков, типом
операции, ценой и LC.

## Правила постройки лежат тут же

«Книга, в которой рассказано, как делать импланты» — Ultra-Tech,
глава «Cybernetics and Uploading», стр. 207-208, поверх Basic Set
стр. B294 (Body Modification). Ключевое оттуда:

- имплант это ЧЕРТА с модификаторами, а не предмет с ценником;
- усиливающие импланты обычно несут Temporary Disadvantage
  (Electrical, -20%);
- ЗАМЕНА части тела покупается как калечащий недостаток с Mitigator
  (-70%), и этот минус уже включает в себя Electrical, Maintenance
  (1 человек, ежемесячно) и Unhealing;
- импланты НЕ складываются с природными чертами того же рода: платят
  за разницу;
- у каждой операции своя сложность, время, урон при провале, срок
  восстановления и **отдельная плата хирургу**.

Последнее в сеттинге не учтено вовсе, а цифры там больше цены самого
импланта: радикальная операция стоит $100 000 при стартовом капитале
кампании $50 000.

Правила записаны блоком `rules` со ссылкой на страницу у каждого пункта:
это то, обо что будет проверяться свой каталог.

## Чего этот файл НЕ делает

Не сводит имя черты к ключу `данные/traits.yaml`. Словарь черт покрывает
пока только то, что понадобилось рукам, а в главе 69 разных черт. Сколько
именно не покрыто — печатает этот скрипт в конце сводки; это список работ,
а не ошибка.
"""
import sys, re, collections
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from book_cyber import load_implants, LOST, FIRST_PAGE, LAST_PAGE

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "данные" / "book_implants.yaml"
TRAITS_FILE = ROOT / "данные" / "traits.yaml"

# Известные расхождения самой книги. Не чинятся молча: числа остаются
# книжными, а несходимость объявлена здесь, иначе валидатор либо врёт,
# либо вечно красный.
ERRATA = {
    "Reinforced Skeleton": (
        "итог напечатан 60, скобки дают 50: HP+5 [10] + DR 20 (Skull only, "
        "-70%) [30] + DR 10 (Limited, Crushing, -40%; Tough Skin, -40%) [10]. "
        "Каждая скобка считается верно по Basic Set: DR 20 x 5 x 0.30 = 30, "
        "DR 10 x 5 x 0.20 = 10, HP+5 x 2 = 10. Ошибка в итоге, а не в чертах. "
        "Соседний Superdense Skeleton ТУ11 при той же схеме сходится точно. "
        "ВАЖНО: каталог сеттинга (каталог/хром/14-skelet.md) скопировал 60."),
}


def slug(name, tl):
    s = name.lower().replace("’", "").replace("(", "").replace(")", "")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", "-", s.strip()) + f"-tl{tl}"


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


RULES = """
# Как книга строит имплант. Ultra-Tech стр. 207-208 поверх Basic Set B294.
# Это то, обо что проверяется каталог кампании.
rules:
  basis:
    page: 207
    text: >
      Имплант описывается как ЧЕРТА (преимущество или смягчённый
      недостаток) с модификаторами, а не как предмет с ценником.
      Действуют правила Body Modification, Basic Set стр. B294, кроме
      Surgical Modifications (B295) — их заменяет таблица операций ниже.
  electrical:
    page: 207
    modifier: "Temporary Disadvantage (Electrical, -20%)"
    source_of_modifier: {book: basic-set, page: 134}
    text: >
      Усиливающие импланты обычно уязвимы к электрическому удару и
      обесточиванию. Это самый частый модификатор главы.
  replacement_parts:
    page: 207
    modifier: "Mitigator, -70%"
    text: >
      ЗАМЕНА части тела покупается как калечащий недостаток (One Arm,
      Blindness, Legless) с Mitigator (-70%). Этот минус УЖЕ включает
      Electrical, Maintenance (1 человек, ежемесячно, B143) и Unhealing
      (B160) для этой части тела — навешивать их сверху нельзя.
  no_stacking:
    page: 207
    text: >
      Имплант не складывается с природной чертой того же рода: бионический
      глаз с Night Vision 2 поверх собственного Night Vision 1 даёт 2,
      а не 3. Платится разница, если она положительна.
  procedures:
    page: 207
    note: >
      Проза на стр. 207 перечисляет «simple, minor, complex, radical»,
      но сама таблица и все статблоки главы пользуются словом MAJOR,
      а не complex. Принято по таблице.
    columns: [modifier, modifier_brain_eye, time, injury, recovery, fee]
    table:
      simple:  {modifier: +4, modifier_brain_eye: +2, time: "15 мин",
                injury: "1 HP", recovery: "1 час", fee: 100}
      minor:   {modifier: +2, modifier_brain_eye: 0, time: "1 час",
                injury: "1d/2 HP", recovery: "1 день", fee: 1000}
      major:   {modifier: 0, modifier_brain_eye: -2, time: "2 часа",
                injury: "1d HP", recovery: "1 неделя", fee: 10000}
      radical: {modifier: -3, modifier_brain_eye: -5, time: "4 часа",
                injury: "3d HP", recovery: "4 недели", fee: 100000}
    skill: "Surgery; на ТУ9 частая специализация Surgery (Cybernetics)"
    text: >
      Плата — это счёт клиники, ОТДЕЛЬНО от цены самого импланта. В клинике
      бросок навыка обычно не нужен; на подпольного хирурга или на себя —
      нужен. Имплант не работает до конца срока восстановления, и до этого
      смягчаемый недостаток действует в полную силу.
  without_robotic_instruments:
    page: 208
    text: >
      Без роботизированных инструментов удвоить срок восстановления и урон;
      урон при провале простой операции поднимается до 1d/2 HP.
  critical:
    page: 208
    text: >
      Критический успех вдвое сокращает восстановление. Критический провал —
      двойной урон либо тихо установленный бракованный имплант: он откажет
      в подходящий момент или наградит недостатком (Chronic Pain,
      Neurological Disorder, Unfit, Terminal Illness, Wounded).
  tl10_recovery:
      page: 208
      text: "На ТУ10+ сроки восстановления большинства операций падают."
  biofabrication:
    page: 208
    tl: 10
    text: >
      Поверхностные импланты — покрытия кожи и подкожная броня — выращиваются
      в ванне с микромашинами, как на 3D-принтере. Бросок Physician, пациент
      без сознания. Критический провал: 1d коррозийного урона за каждые
      два часа процесса.
  detection_and_removal:
    page: 208
    text: >
      Скрытый имплант находится диагностической кроватью, медсканером или
      рентгеном по броску Electronics Operation (Medical) либо Diagnosis.
      Снимается так же, как ставится, но легче: +1 к Surgery, а если детали
      не нужны целыми — +2 и вдвое быстрее.
  second_hand:
    page: 208
    text: >
      Бывшие в употреблении части идут за 20-70% цены (1d+1 x10%), снятые
      с трупа — за 10-35% (1d+1 x5%). Снять с мёртвого втрое быстрее и
      вдесятеро дешевле, чем поставить живому; вместо Surgery можно бросать
      Mechanic (Robotics). Провал — детали требуют серьёзного ремонта,
      критический провал уничтожает их.
    note: >
      Это книжная опора для «уличного класса» имплантов кампании
      (-50% цены, случайный дефект): книга даёт ту же вилку скидки
      и тот же риск скрытого повреждения.
  powering:
    page: 208
    text: >
      Импланты питаются теплом и движением тела. Исключения оговорены
      отдельно. Бионические конечности требуют замены или подзарядки
      ячейки раз в месяц — это часть обслуживания, уже включённого
      в Mitigator.
"""


def main():
    rows = load_implants()
    if not rows:
        sys.exit("статблоков не найдено — проверь books/GURPS 4E Ultra Tech.pdf")

    tdata = yaml.safe_load(TRAITS_FILE.read_text(encoding="utf-8")) or {}
    known_traits = {v.get("name", "").lower()
                    for v in (tdata.get("traits") or {}).values()}
    # Книга и словарь зовут одно и то же по-разному: «DR» против
    # «Damage Resistance». Без этого список работ врёт в свою пользу.
    known_traits |= {"dr", "extra arm", "flexibility (double-jointed)"}

    clean = [r for r in rows if r["clean"]]
    review = [r for r in rows if not r["clean"]]

    L = ["# Книжная лесенка имплантов — Ultra-Tech стр. 209-219.",
         "# СГЕНЕРИРОВАНО скриптом скрипты/derive_book_implants.py — руками не править.",
         "#",
         "# Это опора для проверки своего каталога, а не каталог для игроков:",
         "# имена оставлены английскими, как в книге, чтобы статблок можно было",
         "# найти на странице. Своё, переведённое и с характером, живёт",
         "# в данные/implants.yaml и каталог/хром/.",
         "#",
         "# Разбор: скрипты/book_cyber.py, читает PDF (индекс для этой главы",
         "# врёт — соседняя колонка затекает в статблок).",
         "",
         "meta:",
         '  source: "Ultra-Tech, глава Cybernetics and Uploading"',
         f"  pages: [{FIRST_PAGE}, {LAST_PAGE}]",
         f"  count: {len(rows)}",
         f"  clean: {len(clean)}",
         f"  needs_review: {len(review)}",
         "  note: >",
         "    needs_review — это НЕ ошибка разбора. Книга сама пишет часть",
         "    статблоков словами («Statistics: Variable», «может считаться",
         "    Involuntary Duty», «возьмите цену умной гранаты»), и такие",
         "    записи считать нельзя — их можно только прочитать.",
         "",
         "# Расхождения самой книги. Числа оставлены книжными.",
         "book_errata:"]
    for name, why in ERRATA.items():
        L.append(f"  {q(name)}: >")
        for line in re.findall(r".{1,66}(?:\s|$)", why):
            if line.strip():
                L.append(f"    {line.strip()}")
    L.append(RULES.rstrip())
    L.append("")
    L.append("implants:")

    # Имя не всегда уникально: под одним заголовком книга держит вариант
    # «на одну ногу» и «на обе», а иногда имя вообще унаследовано с
    # предыдущей страницы. Страница в id делает его однозначным.
    dupes = collections.Counter(slug(r["name"], r["tl"]) for r in rows)
    for r in sorted(rows, key=lambda r: (r["page"], r["name"])):
        rid = slug(r["name"], r["tl"])
        if dupes[rid] > 1:
            rid += f"-p{r['page']}"
        L.append(f"  - id: {rid}")
        L.append(f"    name: {q(r['name'])}")
        L.append(f"    tl: {r['tl']}")
        if r["superscience"]:
            L.append("    superscience: true")
        L.append(f"    page: {r['page']}")
        if r["points"] is not None:
            L.append(f"    points: {r['points']}"
                     + ("" if r["points_stated"] else "   # итог не напечатан, сложен по скобкам"))
        L.append(f"    points_stated: {'true' if r['points_stated'] else 'false'}")
        if r["cost"] is not None:
            L.append(f"    cost: {r['cost']:g}")
        if r["cost_raw"] and "/" in r["cost_raw"]:
            L.append(f"    cost_raw: {q('$' + r['cost_raw'])}")
        if r["lc"] is not None:
            L.append(f"    lc: {r['lc']}")
        if r["procedures"]:
            L.append("    procedures: ["
                     + ", ".join(f"{{level: {lvl}, count: {n}}}"
                                 for lvl, n in r["procedures"]) + "]")
        if r["procedure_raw"]:
            L.append(f"    procedure_raw: {q(r['procedure_raw'])}")
        if r.get("name_inherited"):
            L.append("    name_inherited: true   # имя взято с предыдущей "
                     "страницы по соседству — сверить глазами")
        if not r["clean"] or r.get("name_inherited"):
            why = ("имя унаследовано через разрыв страницы, статблок мог "
                   "прилипнуть к чужому заголовку"
                   if r.get("name_inherited") else
                   "нечисловой статблок: книга описывает его словами"
                   if not any(p["points"] is not None for p in r["parts"])
                   else "сумма скобок не сходится с напечатанным итогом")
            L.append("    needs_review: true")
            L.append(f"    review_reason: {q(why)}")
        L.append(f"    stats_raw: {q(r['stats_raw'])}")
        if r["parts"]:
            L.append("    parts:")
            for p in r["parts"]:
                L.append(f"      - text: {q(p['text'])}")
                if p["mods"]:
                    L.append(f"        mods: {q(p['mods'])}")
                if p["points"] is not None:
                    L.append(f"        points: {p['points']}")

    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")

    print(f"имплантов: {len(rows)} -> {OUT.relative_to(ROOT)}")
    print(f"  разобрано начисто: {len(clean)}, требует чтения глазами: {len(review)}")
    if LOST:
        print(f"  ВНИМАНИЕ: статблоков без имени: {len(LOST)}")

    # Список работ по словарю черт: чего в traits.yaml ещё нет.
    need = collections.Counter()
    for r in clean:
        for p in r["parts"]:
            base = re.sub(r"\s*[-+]?\d+(\s*\(\d+\))?$", "", p["text"]).strip()
            if base.lower() not in known_traits:
                need[base] += 1
    print(f"\nчерт в главе, которых НЕТ в данные/traits.yaml: {len(need)}"
          f" (в traits.yaml сейчас {len(known_traits)})")
    for t, n in need.most_common(30):
        print(f"  {n:>3}  {t}")


if __name__ == "__main__":
    main()
