"""Offline GURPS rule retrieval shared by the CLI and the local reading desk."""
import collections
import functools
import hashlib
import json
import logging
import re
import sqlite3
import threading
import unicodedata
from pathlib import Path

from build_chunks import PAGE, split_pages
import rules_ranking

ROOT = Path(__file__).resolve().parent.parent
MODEL = "intfloat/multilingual-e5-base"
RERANKER = "BAAI/bge-reranker-v2-m3"
TRANSLATOR = "Helsinki-NLP/opus-mt-ru-en"
CYR = re.compile(r"[а-яё]", re.I)
TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
LOG = logging.getLogger(__name__)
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
    "сила": "ST Strength",
    "здоровь": "HT Health hit points HP",
    "богатств": "Wealth",
    "статус": "Status",
    "усталост": "Fatigue FP",
    "оглушен": "stunned stunning",
    "кровотеч": "bleeding",
    "лечен": "healing recovery First Aid",
    "падени": "falling fall damage",
    "дыхан": "breath breathing suffocation",
    "карабка": "Climbing climb", "вскараб": "Climbing climb", "скалолаз": "Climbing climb", "лазани": "Climbing climb",
    "видимост": "visibility vision", "темнот": "darkness vision",
    "переговор": "negotiation diplomacy", "реакци": "reaction rolls",
    "заклинан": "spell casting", "ману": "mana", "маны": "mana",
    "поход": "hiking travel", "пешком": "hiking",
    "плаван": "swimming", "энерг": "energy", "падать": "falling",
    "штраф": "skill penalty", "модификатор": "modifier", "проверка": "skill roll",
    "торговц": "merchant", "купец": "merchant", "торговл": "merchant trading",
    "репутац": "reputation", "нагрузк": "encumbrance", "помех": "penalty",
}

GROUPS = {"traits": "Черта", "skills": "Умение", "techniques": "Техника"}
ALIASES = {
    "B": "basic-set", "Б": "basic-set", "M": "magic", "MA": "martial-arts",
    "UT": "ultra-tech", "HT": "high-tech", "P": "powers", "F": "fantasy",
    "T": "thaumatology", "H": "horror", "SE": "social-engineering",
    "BT": "bio-tech", "PSI": "psionic-powers",
}
REF = re.compile(r"(PU\s*\d+\s*:|[A-ZА-Я]+)\s*(\d+)", re.I)
STOP = set("a an the at to in on of for with do does can is it how what from and or i my".split())


def norm(text):
    return " ".join(TOKEN.findall(unicodedata.normalize("NFKC", text).casefold().replace("ё", "е")))


def situational_terms(words):
    """Disambiguate game jargon only when the surrounding words support it."""
    terms = [v for k, v in GLOSSARY.items() if
             (any(w.startswith(k) for w in words.split()) if " " not in k else k in words)]
    contexts = [
        (r"дыха|воздух", r"задерж|хватит|хватает", "holding your breath breath-holding duration"),
        (r"заклинан|чар[ыа]", r"поддерж|удерж", "casting spells while maintaining other spells"),
        (r"отношен|отнес[еу]|реагир", r"торгов|незнаком|персонаж|встреч|нпс", "reaction roll NPC reactions"),
        (r"бросок|броск", r"проверк|умени|навык|какой|модификатор", "skill roll"),
    ]
    terms.extend(value for a, b, value in contexts if re.search(a, words) and re.search(b, words))
    return terms


def ref_book(prefix, books):
    prefix = re.sub(r"\s+", "", prefix.upper())
    if prefix.startswith("PU") and prefix.endswith(":"):
        return next((b for b in books if b.startswith(f"power-ups-{prefix[2:-1]}-")), None)
    return ALIASES.get(prefix)


class RuleIndex:
    def __init__(self, root=ROOT):
        self.root = root
        self.audit = root / "аудит"
        self.books = {}
        pdfs = {p.name: p for p in (root / "books").glob("*.pdf")}
        for source in sorted((self.audit / "books_index").glob("*.txt")):
            data = source.read_text(encoding="utf-8")
            filename = data.splitlines()[0].removeprefix("# ").strip()
            pages = [int(m[1]) for m in PAGE.finditer(data)]
            title = Path(filename).stem.removeprefix("GURPS 4E ")
            self.books[source.stem] = dict(title=title, pdf=pdfs.get(filename),
                                           source=source, pages=pages)
        path = self.audit / "chunks.jsonl"
        if not path.is_file():
            raise ValueError("Сначала соберите индекс книг и фрагменты по инструкции в START.md.")
        self.rows = []
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for line in stream:
                digest.update(line)
                row = json.loads(line)
                if "pdf_page" not in row or row["book"] not in self.books:
                    raise ValueError("Обновите фрагменты командой python скрипты/build_chunks.py")
                self.rows.append(row)
        self.digest = digest.hexdigest()
        self.unavailable = {}
        talents = self.books.get("power-ups-3-talents", {}).get("pdf")
        if talents:
            # This copy has the wrong cover title in its filename. A replacement
            # with the genuine volume becomes eligible after normal reindexing.
            with talents.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() == "143f6d27b76b1fcae9be0263861b1719da3199271a3d038eaaaca6670ea8b516":
                    self.unavailable["power-ups-3-talents"] = "Под именем Talents находится копия Enhancements."
        self.available = tuple(b for b in self.books if b not in self.unavailable)
        self.rank_weights = None
        self.rank_variant = "classic"
        model_path = root / "данные" / "rules_ranker.json"
        if model_path.exists():
            model = json.loads(model_path.read_text(encoding="utf-8"))
            if model.get("features") == list(rules_ranking.FEATURES) and len(model["weights"]) == len(rules_ranking.FEATURES):
                self.rank_weights = model["weights"]
                self.rank_variant = model.get("variant", "classic")
        self.counts = collections.Counter(r["book"] for r in self.rows)
        if not self.rows or set(self.counts) != set(self.books):
            raise ValueError("Состав книг изменился. Выполните python скрипты/build_chunks.py")
        self.mutex = threading.RLock()
        self.sql_lock = threading.Lock()
        self.sql = sqlite3.connect(":memory:", check_same_thread=False)
        self.sql.execute("CREATE VIRTUAL TABLE docs USING fts5(heading, body, book UNINDEXED, tokenize='porter unicode61')")
        self.sql.executemany("INSERT INTO docs(rowid,heading,body,book) VALUES (?,?,?,?)",
                             ((i, r["heading"], r["text"], r["book"]) for i, r in enumerate(self.rows, 1)
                              if r["book"] not in self.unavailable))
        self.terms = []
        self.by_name = collections.defaultdict(list)
        self.by_page = collections.defaultdict(list)
        for row in self.rows:
            self.by_page[row["book"], row["page"]].append(row)
        self.load_terms()
        self.resources = {}
        self.failed = {}

    def load_terms(self):
        import yaml
        path = self.root / "данные" / "gmentor_slovar.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        for group, label in GROUPS.items():
            for en, info in data[group].items():
                ru = info.get("ru") or en
                item = dict(en=en, ru=ru, category=label, ref=info.get("reference") or "")
                self.terms.append(item)
                for name in {norm(ru), norm(en)}:
                    self.by_name[name].append(item)
        self.terms.sort(key=lambda t: (norm(t["ru"]), t["en"]))

    def glossary(self, query, offset=0, limit=30):
        words = norm(query)
        exact = self.by_name.get(words, [])
        matches = exact + [t for t in self.terms if t not in exact and
                           (words in norm(t["ru"]) or words in norm(t["en"]))]
        entries = []
        for term in matches[offset:offset + limit]:
            refs = []
            for m in REF.finditer(term["ref"]):
                book = ref_book(m[1], self.books)
                if book in self.available and int(m[2]) in self.books[book]["pages"]:
                    refs.append(m[0])
            entries.append(dict(term, links=refs))
        return dict(total=len(matches), entries=entries)

    def catalog(self):
        return dict(app="gurps-rules-desk", chunks=sum(self.counts[k] for k in self.available), terms=len(self.terms),
                    unavailable=self.unavailable, pages=sum(len(self.books[k]["pages"]) for k in self.available),
                    books=[dict(id=k, title=b["title"], count=self.counts[k],
                                pdf=bool(b["pdf"])) for k, b in self.books.items() if k in self.available])

    @functools.lru_cache(maxsize=4)
    def book_pages(self, book):
        return split_pages(self.books[book]["source"].read_text(encoding="utf-8"))

    def decorate(self, row):
        b = self.books[row["book"]]
        return dict(row, title=b["title"],
                    url=f"/books/{row['book']}.pdf#page={row['pdf_page']}" if b["pdf"] else None)

    def page_hits(self, book, number):
        hits = []
        for i, page in enumerate(self.books[book]["pages"], 1):
            if page == number:
                body = self.book_pages(book)[i-1][1].strip()
                heads = re.findall(r"^## (.+)$", body, re.M)
                hits.append(self.decorate(dict(book=book, page=page, page_end=page,
                    pdf_page=i, pdf_end=i, heading=" · ".join(heads[:3]) or "Страница книги",
                    text=body.replace("## ", "") or "На этой странице нет текстового слоя.")))
        return hits

    def lexical(self, query, allowed):
        tokens = list(dict.fromkeys(w for w in norm(query).split() if w not in STOP))
        if not tokens:
            return []
        expr = " OR ".join(f'"{word}"' for word in tokens)
        where = ",".join("?" for _ in allowed)
        sql = f"SELECT rowid FROM docs WHERE docs MATCH ? AND book IN ({where}) ORDER BY bm25(docs,4,1,0),rowid LIMIT 80"
        with self.sql_lock:
            return [i-1 for i, in self.sql.execute(sql, [expr, *allowed])]

    def dictionary_hit(self, term, book, page):
        name = norm(term["en"])
        for r in self.by_page[book, page]:
            if name and (" " + name + " ") in (" " + norm(r["heading"]) + " "):
                return self.decorate(r)
        return next(iter(self.page_hits(book, page)), None)

    def resource(self, key, loader):
        if key not in self.resources and key not in self.failed:
            try:
                self.resources[key] = loader()
            except Exception as err:
                LOG.warning("%s: %s", key, err)
                self.failed[key] = str(err)
        return self.resources.get(key)

    def vectors(self):
        import numpy as np
        try:
            meta = json.loads((self.audit / "embeddings.meta.json").read_text(encoding="utf-8"))
            if (meta.get("chunks_sha256") != self.digest or meta.get("model") != MODEL or
                    meta.get("ids") != [r["id"] for r in self.rows]):
                raise ValueError("Индекс изменился. Пересоберите векторы.")
            with (self.audit / "embeddings.npy").open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != meta["vectors_sha256"]:
                    raise ValueError("Контрольная сумма векторов не совпала.")
                stream.seek(0)
                matrix = np.load(stream, allow_pickle=False)
            if matrix.shape != (len(self.rows), meta["dim"]):
                raise ValueError("Размер матрицы не совпал с индексом.")
            return matrix
        except FileNotFoundError as err:
            raise ValueError("Векторы ещё не собраны.") from err

    @staticmethod
    def model_path(name):
        from huggingface_hub import snapshot_download
        return snapshot_download(name, local_files_only=True)

    def translator(self):
        import torch
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
        path = self.model_path(TRANSLATOR)
        tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
        mdl = AutoModelForSeq2SeqLM.from_pretrained(path, local_files_only=True).to("cuda" if torch.cuda.is_available() else "cpu").eval()
        def translate(text):
            with torch.inference_mode():
                inp = tok([text], return_tensors="pt", truncation=True, max_length=256).to(mdl.device)
                out = mdl.generate(**inp, max_new_tokens=96, num_beams=4)
            return tok.batch_decode(out, skip_special_tokens=True)[0].strip()
        return translate

    def encoder(self):
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(self.model_path(MODEL), local_files_only=True)

    def ranker(self):
        from sentence_transformers import CrossEncoder
        return CrossEncoder(self.model_path(RERANKER), max_length=512, local_files_only=True)

    def search(self, query, book="", top=5, lex=False, translate=True, rerank=True):
        query = query.strip()
        if not norm(query) or len(query) > 500 or not 1 <= top <= 50:
            raise ValueError("Введите вопрос до 500 знаков и выберите от 1 до 50 ответов.")
        book = book.lower()
        if book in self.unavailable:
            raise ValueError(self.unavailable[book])
        allowed = (book,) if book in self.available else tuple(k for k in self.available if book in k)
        if not allowed:
            raise ValueError("Книга с таким названием не найдена.")
        ref = REF.fullmatch(query.strip())
        if (ref and ref_book(ref[1], self.books)) or (query.isdecimal() and len(allowed) == 1):
            target = ref_book(ref[1], self.books) if ref else allowed[0]
            number = int(ref[2] if ref else query)
            hits = self.page_hits(target, number)[:top] if target in allowed else []
            return dict(results=hits, mode="По странице", translation="", notes=[])
        if lex or norm(query) in self.by_name:
            return self._search(query, allowed, top, True, translate, rerank)
        with self.mutex:
            return self._search(query, allowed, top, False, translate, rerank)

    @functools.lru_cache(maxsize=96)
    def _search(self, query, allowed, top, lex, translate, rerank):
        output = dict(results=[], mode="По словам", translation="", notes=[])
        normalized = norm(query)
        extra = situational_terms(normalized)
        exact = self.by_name.get(normalized, [])
        extra.extend(t["en"] for t in exact)
        if exact:
            lex = True
            output["mode"] = "По словарю Ментора и словам"
        english = ""
        if not lex and translate and CYR.search(query):
            fn = self.resource("Переводчик", self.translator)
            if fn:
                try:
                    english = fn(query)
                except Exception as err:
                    LOG.warning("Ошибка перевода: %s", err)
            if not english:
                output["notes"].append("Переводчик недоступен. Использованы вопрос и словарь.")
        if "skill roll" in extra:
            english = re.sub(r"\bthrow\b", "roll", english, flags=re.I)
        if "skill penalty" in extra:
            english = re.sub(r"\bfines?\b", "penalties", english, flags=re.I)
        if "casting spells while maintaining other spells" in extra:
            english = re.sub(r"\bsupports?\b", "maintains", english, flags=re.I)
        output["translation"] = english
        expanded = " ".join(dict.fromkeys([english, *extra])).strip()
        lexical_query = " ".join([query, expanded])
        rankings = [self.lexical(lexical_query, allowed)]
        core_rankings = []
        if not lex:
            matrix = self.resource("Векторы", self.vectors)
            encoder = self.resource("Модель поиска", self.encoder) if matrix is not None else None
            if encoder is not None:
                try:
                    import numpy as np
                    prompts = list(dict.fromkeys(s for s in [query, expanded] if s))
                    qvec = encoder.encode(["query: " + s for s in prompts],
                                          normalize_embeddings=True, show_progress_bar=False)
                    sims = matrix @ qvec.T
                    if len(allowed) == len(self.books):
                        keep = np.arange(len(self.rows))
                    else:
                        keep = np.array([i for i, r in enumerate(self.rows) if r["book"] in allowed])
                    for column in sims.T:
                        rankings.append(keep[np.argsort(-column[keep], kind="stable")[:80]].tolist())
                    if self.rank_variant == "context" and len(allowed) > 1 and "basic-set" in allowed:
                        core = np.array([i for i,r in enumerate(self.rows) if r["book"] == "basic-set"])
                        core_rankings = [self.lexical(lexical_query, ("basic-set",))]
                        for column in sims.T:
                            core_rankings.append(core[np.argsort(-column[core], kind="stable")[:30]].tolist())
                    output["mode"] = "По смыслу и словам"
                except Exception as err:
                    LOG.warning("Ошибка смыслового поиска: %s", err)
            if len(rankings) == 1:
                output["notes"].append("Смысловой поиск недоступен. Показаны совпадения по словам.")
        fused = collections.Counter()
        for ranking in rankings:
            for pos, idx in enumerate(ranking, 1):
                fused[idx] += 1 / (60 + pos)
        ordered = [idx for idx, _ in fused.most_common()]
        if not lex and rerank and len(ordered) > 1:
            ce = self.resource("Модель ранжирования", self.ranker)
            if ce is not None:
                try:
                    core_fused = collections.Counter()
                    for lst in core_rankings:
                        for pos, idx in enumerate(lst, 1):
                            core_fused[idx] += 1 / (60 + pos)
                    ordered = self.order_candidates(ce, ordered, rankings, query, expanded, allowed, top,
                                                    [i for i, _ in core_fused.most_common()])
                except Exception as err:
                    LOG.warning("Ошибка ранжирования: %s", err)
                    ce = None
            if ce is None:
                output["notes"].append("Уточняющее ранжирование недоступно.")
        # For an exact Mentor name let the dictionary's printed citation lead.
        pinned = []
        for term in exact:
            for m in REF.finditer(term["ref"]):
                k = ref_book(m[1], self.books)
                if k in allowed:
                    hit = self.dictionary_hit(term, k, int(m[2]))
                    if hit and not any(p["book"] == k and p["pdf_page"] == hit["pdf_page"] for p in pinned):
                        pinned.append(dict(hit, heading=f"{term['ru']} · {term['en']}"))
        seen = {(p["book"], p["pdf_page"]) for p in pinned}
        hits = pinned[:top]
        for i in ordered:
            if len(hits) >= top:
                break
            row = self.rows[i]
            identity = (row["book"], row["pdf_page"])
            if identity not in seen:
                hits.append(self.decorate(row))
                seen.add(identity)
        output["results"] = hits
        return output

    @functools.lru_cache(maxsize=8192)
    def page_context(self, book, page):
        headers = dict.fromkeys(r["heading"] for r in self.by_page[book,page]
                                if r["heading"] and r["heading"] != "таблица")
        return (self.books[book]["title"] + " · " + " / ".join(headers))[:210]

    def ranking_items(self, ce, ordered, rankings, query, expanded, allowed, top, core):
        context = None
        if self.rank_variant == "context":
            context = lambda r: self.page_context(r["book"], r["page"])
        return rules_ranking.extract(ce, self.rows, ordered, rankings, query, expanded,
                                     len(allowed) == len(self.available), top, context=context, core=core)

    def order_candidates(self, ce, ordered, rankings, query, expanded, allowed, top, core):
        if self.rank_weights is not None:
            items = self.ranking_items(ce, ordered, rankings, query, expanded, allowed, top, core)
            scored_ids = {r["idx"] for r in items}
            return [r["idx"] for r in rules_ranking.order(items, self.rank_weights)] + [i for i in ordered if i not in scored_ids]
        cand = ordered[:max(40, top)]
        pairs = [(expanded or query, self.rows[i]["heading"] + "\n" + self.rows[i]["text"]) for i in cand]
        scores = ce.predict(pairs, batch_size=12, show_progress_bar=False)
        return [i for _, i in sorted(zip(scores, cand), key=lambda pair: -float(pair[0]))] + ordered[len(cand):]


