# -*- coding: utf-8 -*-
"""Прибавка ТУ10 к урону боевой части: +1 за кубик. Ultra-Tech стр. 152-156.

Книга пишет её примечанием под каждой таблицей, а не отдельной строкой:
«Add +1 per die to the crushing explosive damage at TL10-12». Кампания
идёт на ТУ10, значит в каталоге должна стоять уже усиленная цифра —
иначе игрок кидает ТУ9-ю гранату в ТУ10-м мире.

Три тонкости, из-за которых это нельзя сделать простым «+N»:

1. **Скобки не трогаем.** «Damage in brackets is cutting fragmentation
   damage», а прибавка — к дробящему. `[3d]` остаётся `[3d]`.
2. **У кумулятивной и HEMP прибавка к ЗАЖИГАТЕЛЬНОЙ части**, а не к
   связанной фугасной: «Add +1 per die to the crushing incendiary
   damage». В `6dx4(10) cr inc + linked 4d cr ex [2d]` растёт первое
   слагаемое, а `linked 4d cr ex` — нет.
3. **Множитель.** `8dx2` — это «кинь 8 кубиков и удвой». Прибавка идёт
   на кубики, то есть до умножения, и записывается скобкой: `(8d+8)x2`.
   Книга такой записи не даёт — она вообще не показывает результат, —
   поэтому скобка наша, зато однозначная. Без неё `8d+8x2` читается
   двумя способами и различие вчетверо.
"""
import re

# «6dx4(10) cr inc», «8d+2 cr ex», «1d-4 cr ex» — кубики, знак, добавка,
# необязательный множитель и необязательный делитель брони.
TERM = re.compile(
    r"(?P<dice>\d+)d"
    r"(?P<add>[+-]\d+)?"
    r"(?:\s*[x×]\s*(?P<mult>\d+))?"
    r"(?P<rest>\s*(?:\(\d+(?:\.\d+)?\))?\s*[a-z][a-z0-9 ()]*)?"
)


def _bump_term(m):
    dice = int(m.group("dice"))
    add = int(m.group("add") or 0) + dice
    mult = m.group("mult")
    rest = m.group("rest") or ""
    core = f"{dice}d{add:+d}" if add else f"{dice}d"
    if mult:
        # Прибавка до умножения — скобка обязательна, иначе двусмысленно.
        return f"({core})x{mult}{rest}"
    return f"{core}{rest}"


def bump(text, only_first=False):
    """+1 за кубик. Скобки [..] не трогаются никогда.

    only_first — прибавка идёт лишь первому слагаемому (кумулятивная
    и HEMP: у них растёт зажигательная часть, а связанная фугасная нет).
    """
    if not text:
        return text
    # Раскладываем на «вне скобок» и «в скобках»: скобки неприкосновенны.
    out, pos, done = [], 0, False
    for br in re.finditer(r"\[[^\]]*\]", text):
        chunk = text[pos:br.start()]
        if not done:
            chunk, done = _bump_chunk(chunk, only_first)
        out.append(chunk)
        out.append(br.group(0))
        pos = br.end()
    tail = text[pos:]
    if not done:
        tail, done = _bump_chunk(tail, only_first)
    out.append(tail)
    return "".join(out)


def _bump_chunk(chunk, only_first):
    if not chunk.strip():
        return chunk, False
    count = 1 if only_first else 0
    new, n = TERM.subn(_bump_term, chunk, count=count)
    return new, bool(n) and only_first


# ─────────────────────────────────────────────────────────────── проверка
CASES = [
    # (вход, только первому, ожидание)
    ("1d cr ex [1d-2]", False, "1d+1 cr ex [1d-2]"),
    ("2d+2 cr ex [1d]", False, "2d+4 cr ex [1d]"),
    ("4d cr ex", False, "4d+4 cr ex"),
    ("8d cr ex inc", False, "8d+8 cr ex inc"),
    ("8dx2 cr ex [3d]", False, "(8d+8)x2 cr ex [3d]"),
    ("6dx5 cr ex inc", False, "(6d+6)x5 cr ex inc"),
    ("1d-4 cr ex [1d-2]", False, "1d-3 cr ex [1d-2]"),
    # кумулятивная: растёт только зажигательная часть
    ("6dx4(10) cr inc + linked 4d cr ex [2d]", True,
     "(6d+6)x4(10) cr inc + linked 4d cr ex [2d]"),
    ("5dx3(10) cr inc + linked 2d cr ex [1d+1]", True,
     "(5d+5)x3(10) cr inc + linked 2d cr ex [1d+1]"),
    ("5dx3 (3) cr inc", False, "(5d+5)x3 (3) cr inc"),
]

if __name__ == "__main__":
    bad = 0
    for src, first, want in CASES:
        got = bump(src, only_first=first)
        ok = got == want
        bad += not ok
        print(("  ok  " if ok else "ПЛОХО ") + f"{src!r} -> {got!r}"
              + ("" if ok else f"   ждали {want!r}"))
    print(("все сходится" if not bad else f"расхождений: {bad}"))
