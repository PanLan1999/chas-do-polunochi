#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ищет правило по описанию игровой ситуации. Вопрос можно задавать по-русски.

    python скрипты/ask.py "противник схватил меня за руку, что я могу делать"
    python скрипты/ask.py "сколько стоит замена руки на киберруку" --top 8
    python скрипты/ask.py "recoil" --book ultra --lex

Поиск идёт в четыре шага.

1. Перевод вопроса на английский. Книги английские, и это не мелочь: на
   русском запросе многоязычная модель сжимает все сходства в узкую полосу
   0.79-0.81 и почти перестаёт различать куски. Замер на вопросе про урон
   от падения: по-английски нужное правило встаёт на 3-е место, по-русски
   уваливается на 17-е. Вдобавок русский запрос нечем искать словесно —
   совпадать не с чем.
2. Отбор кандидатов. Смысловой поиск идёт обоими вопросами, русским и
   переведённым, словесный — переведённым. Смысловой находит правило,
   описанное другими словами; словесный держит точные обозначения,
   которые смысловой теряет: «12,7мм», «Rcl», «B343».
3. Ранговое слияние: куску засчитывается место в каждом списке, а не
   абсолютная оценка, поэтому шкалы разных методов не надо приводить
   друг к другу.
4. Переранжировка: сравнивает вопрос с каждым кандидатом целиком.
   Отбор широкий и грубый, переранжировка узкая и точная.

Ответ всегда с книгой и печатной страницей: правило полагается проверить
в PDF, а не поверить на слово.
"""
import json, sys, re, math, argparse, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHUNKS = ROOT / "аудит" / "chunks.jsonl"
VECS = ROOT / "аудит" / "embeddings.npy"
META = ROOT / "аудит" / "embeddings.meta.json"

MODEL = "intfloat/multilingual-e5-base"
RERANKER = "BAAI/bge-reranker-v2-m3"
TRANSLATOR = "Helsinki-NLP/opus-mt-ru-en"
K_RRF = 60          # сглаживание рангового слияния
POOL = 60           # сколько брать из каждого метода до слияния
RERANK_N = 40       # сколько кандидатов отдавать переранжировщику

ap = argparse.ArgumentParser(add_help=True)
ap.add_argument("query", nargs="+", help="вопрос или ситуация")
ap.add_argument("--top", type=int, default=5, help="сколько ответов показать")
ap.add_argument("--book", default="", help="искать только в книге (подстрока)")
ap.add_argument("--lex", action="store_true", help="только словесный поиск, без модели")
ap.add_argument("--full", action="store_true", help="печатать кусок целиком")
ap.add_argument("--no-rerank", action="store_true", help="без переранжировки, быстрее")
ap.add_argument("--no-translate", action="store_true", help="не переводить вопрос")
a = ap.parse_args()
QUERY = " ".join(a.query)

CYR = re.compile(r"[А-Яа-яЁё]")

# Игровой жаргон, на котором универсальный переводчик ошибается грубо:
# «отдача» он переводит как delivery, «очередь» как line — смысл теряется
# полностью. Термины не заменяют перевод, а дописываются к нему: пусть
# в запросе будут и общие слова, и точные обозначения из книг.
GLOSSARY = {
    "отдач": "recoil Rcl",
    "очеред": "burst automatic fire RoF",
    "прицелив": "Aim aiming bonus",
    "захват": "grapple grappling",
    "уклонен": "dodge active defense",
    "парир": "parry",
    "урон": "damage",
    "броня": "armor DR damage resistance",
    "пробит": "armor divisor penetration",
    "скрытн": "stealth sneaking",
    "маскиров": "camouflage concealment",
    "дальност": "range 1/2D max",
    "гранат": "grenade throwing",
    "патрон": "ammunition rounds shots",
    "имплант": "implant cybernetic bionic",
    "киберрук": "bionic arm cyberlimb",
    "киберног": "bionic leg cyberlimb",
    "хром": "cyberware bionics implant",
    "недостат": "disadvantage",
    "преимущест": "advantage",
    "причуд": "quirk",
    "навык": "skill",
    "бросок кост": "dice roll 3d",
    "ловкост": "DX Dexterity",
    "восприят": "Per Perception",
    "сила ": "ST Strength",
    "здоровь": "HT Health hit points HP",
    "богатств": "Wealth",
    "статус": "Status",
    "усталост": "Fatigue FP",
    "оглушен": "stunned stunning",
    "кровотеч": "bleeding",
    "лечен": "healing recovery First Aid",
    "падени": "falling fall damage",
    "дыхан": "breath breathing suffocation",
}


def glossary_terms(text):
    low = text.lower()
    got = []
    for k, v in GLOSSARY.items():
        if k in low:
            got.append(v)
    return " ".join(dict.fromkeys(" ".join(got).split()))


def translate_ru_en(text):
    """Русский вопрос -> английский. Книги английские, и поиск идёт по ним."""
    import torch
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
    tok = AutoTokenizer.from_pretrained(TRANSLATOR)
    mdl = AutoModelForSeq2SeqLM.from_pretrained(TRANSLATOR)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    mdl = mdl.to(dev).eval()
    with torch.no_grad():
        b = tok([text], return_tensors="pt", padding=True).to(dev)
        out = mdl.generate(**b, max_new_tokens=64, num_beams=4)
    return tok.batch_decode(out, skip_special_tokens=True)[0].strip()


QUERY_EN = ""
if CYR.search(QUERY) and not a.no_translate and not a.lex:
    try:
        QUERY_EN = translate_ru_en(QUERY)
    except Exception as e:
        print(f"[перевод недоступен: {type(e).__name__}] ищу как есть\n", file=sys.stderr)
    terms = glossary_terms(QUERY)
    if terms:
        QUERY_EN = (QUERY_EN + " " + terms).strip()

if not CHUNKS.exists():
    sys.exit(f"нет {CHUNKS} — собери: python скрипты/build_chunks.py")

rows = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
if a.book:
    rows = [r for r in rows if a.book.lower() in r["book"].lower()]
    if not rows:
        sys.exit(f"нет книги по подстроке «{a.book}»")

# ---------- словесный поиск: BM25 ----------
TOKEN = re.compile(r"[A-Za-zА-Яа-яЁё0-9]+")


def toks(s):
    return [t.lower() for t in TOKEN.findall(s)]


docs = [toks(r["heading"] + " " + r["text"]) for r in rows]
df = collections.Counter()
for d in docs:
    df.update(set(d))
N = len(docs)
avgdl = sum(len(d) for d in docs) / max(N, 1)
idf = {w: math.log(1 + (N - n + 0.5) / (n + 0.5)) for w, n in df.items()}

# обратный указатель, чтобы не обходить весь корпус на каждый запрос
inv = collections.defaultdict(list)
for i, d in enumerate(docs):
    tf = collections.Counter(d)
    for w, c in tf.items():
        inv[w].append((i, c))


def bm25(query, k1=1.5, b=0.75):
    scores = collections.defaultdict(float)
    for w in set(toks(query)):
        if w not in inv:
            continue
        iw = idf[w]
        for i, c in inv[w]:
            dl = len(docs[i])
            scores[i] += iw * (c * (k1 + 1)) / (c + k1 * (1 - b + b * dl / avgdl))
    return sorted(scores.items(), key=lambda kv: -kv[1])[:POOL]


lists = []
# словесный поиск ведём по английскому: корпус английский
lists.append(("слова", bm25(QUERY_EN or QUERY)))

# ---------- смысловой поиск ----------
if not a.lex and VECS.exists() and META.exists():
    try:
        import numpy as np
        from sentence_transformers import SentenceTransformer
        meta = json.loads(META.read_text(encoding="utf-8"))
        vecs = np.load(VECS)
        idpos = {cid: i for i, cid in enumerate(meta["ids"])}
        keep = [(j, idpos[r["id"]]) for j, r in enumerate(rows) if r["id"] in idpos]
        if keep:
            model = SentenceTransformer(meta.get("model", MODEL))
            sub = vecs[[p for _, p in keep]]
            for label, qtext in (("смысл-ru", QUERY), ("смысл-en", QUERY_EN)):
                if not qtext:
                    continue
                q = model.encode([f"query: {qtext}"], convert_to_numpy=True,
                                 normalize_embeddings=True)[0]
                sims = sub @ q
                order = sims.argsort()[::-1][:POOL]
                lists.append((label, [(keep[o][0], float(sims[o])) for o in order]))
    except Exception as e:
        print(f"[смысловой поиск недоступен: {type(e).__name__}] "
              f"работаю только по словам\n", file=sys.stderr)
elif not a.lex and not VECS.exists():
    print("[векторов нет: python скрипты/build_embeddings.py] "
          "работаю только по словам\n", file=sys.stderr)

# ---------- ранговое слияние ----------
fused = collections.defaultdict(float)
parts = collections.defaultdict(list)
for name, lst in lists:
    for rank, (i, _s) in enumerate(lst):
        fused[i] += 1.0 / (K_RRF + rank + 1)
        parts[i].append(f"{name} #{rank + 1}")

if not fused:
    print("[НЕ НАЙДЕНО] — переформулируй или проверь, собран ли индекс")
    sys.exit(0)

ranked = sorted(fused.items(), key=lambda kv: -kv[1])

# ---------- переранжировка ----------
reranked = False
if not a.lex and not a.no_rerank and len(ranked) > 1:
    try:
        from sentence_transformers import CrossEncoder
        cand = [i for i, _ in ranked[:RERANK_N]]
        ce = CrossEncoder(RERANKER, max_length=512)
        # переранжируем по английскому вопросу: отрывки английские,
        # одноязычная пара сравнивается точнее разноязычной
        qr = QUERY_EN or QUERY
        pairs = [(qr, (rows[i]["heading"] + "\n" + rows[i]["text"])[:2000])
                 for i in cand]
        scores = ce.predict(pairs, batch_size=16, show_progress_bar=False)
        order = sorted(range(len(cand)), key=lambda k: -float(scores[k]))
        ranked = [(cand[k], float(scores[k])) for k in order]
        reranked = True
    except Exception as e:
        print(f"[переранжировка недоступна: {type(e).__name__}] "
              f"порядок по слиянию\n", file=sys.stderr)

best = ranked[:a.top]

print(f"вопрос: {QUERY}")
if QUERY_EN:
    print(f"поиск по: {QUERY_EN}")
print(f"порядок: {'переранжировка' if reranked else 'ранговое слияние'}\n")
for n, (i, score) in enumerate(best, 1):
    r = rows[i]
    head = r["heading"] or "—"
    print(f"{n}. {r['book']}  стр. {r['page']}   [{head}]")
    src = ", ".join(parts[i]) if parts[i] else "—"
    print(f"   (нашли: {src}" + (f"; вес {score:.2f})" if reranked else ")"))
    body = r["text"]
    if not a.full:
        body = re.sub(r"\s+", " ", body)
        body = body[:420] + ("…" if len(body) > 420 else "")
        print(f"   {body}")
    else:
        for line in body.split("\n"):
            print(f"   {line}")
    print()

print("Страницы печатные. Проверить: python скрипты/find_rule.py \"фраза\" --book <книга>")
