"""Обучение и проверка ранжирования на русских игровых ситуациях."""
import argparse
import csv
import hashlib
import json
import re
import time
import unicodedata
from pathlib import Path

import numpy as np
from rules_search import ROOT, RuleIndex
import rules_ranking as ranking

CASES = ROOT / "данные" / "rules_search_cases.tsv"
WORK = ROOT / "build" / "rules-training"
WEIGHTS = ROOT / "данные" / "rules_ranker.json"


def cases(split):
    with CASES.open(encoding="utf-8", newline="") as stream:
        return [r for r in csv.DictReader(stream, delimiter="\t") if r["split"] == split]


def verify_cases():
    import pymupdf
    from build_chunks import split_pages
    def letters(s):
        return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s).casefold())
    all_cases = [r for split in ("train", "dev", "test") for r in cases(split)]
    if len({r["question"] for r in all_cases}) != len(all_cases):
        raise ValueError("В наборе повторяется вопрос.")
    for book in sorted({c["book"] for c in all_cases}):
        text = (ROOT/"аудит"/"books_index"/f"{book}.txt").read_text(encoding="utf-8")
        pages = split_pages(text)
        with pymupdf.open(ROOT/"books"/text.splitlines()[0].removeprefix("# ")) as pdf:
            for c in (c for c in all_cases if c["book"] == book):
                target = {int(p) for p in c["pages"].split(",")}
                physical = [i for i, (page, _) in enumerate(pages) if page in target]
                if not any(letters(c["anchor"]) in letters(pdf[i].get_text()) for i in physical):
                    raise ValueError(f"Не подтверждена ссылка: {book} {target}, {c['anchor']}")
    print(f"Сверены с PDF все {len(all_cases)} контрольных вопросов.")


def fingerprint(index):
    sha = hashlib.sha256(index.digest.encode())
    sha.update(index.rank_variant.encode())
    for path in [CASES, Path(ranking.__file__), Path(__file__).with_name("rules_search.py")]:
        sha.update(path.read_bytes())
    return sha.hexdigest()


class Recorder(RuleIndex):
    def order_candidates(self, ce, ordered, rankings, query, expanded, allowed, top, core):
        self.items = self.ranking_items(ce, ordered, rankings, query, expanded, allowed, top, core)
        return ordered


def collect(splits, variant):
    WORK.mkdir(parents=True, exist_ok=True)
    index = Recorder()
    index.rank_variant = variant
    version = fingerprint(index)
    for split in splits:
        rows = cases(split)
        path = WORK / f"{split}.jsonl"
        saved = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                data = json.loads(line)
                if data["version"] == version:
                    saved[data["question"]] = data
        with path.open("w", encoding="utf-8") as stream:
            for query_n, row in enumerate(rows, 1):
                query = row["question"]
                data = saved.get(query)
                if data is None:
                    index.items = None
                    start = time.monotonic()
                    response = index.search(query, book="" if row["scope"] == "*" else row["scope"])
                    if response["notes"] or not index.items:
                        raise RuntimeError((query, response["notes"], "Нет обучающих признаков"))
                    data = dict(version=version, question=query, items=index.items,
                                seconds=round(time.monotonic()-start, 2))
                stream.write(json.dumps(data, ensure_ascii=False) + "\n")
                stream.flush()
                print(f"{split} {query_n}/{len(rows)}", flush=True)


def labelled(split):
    records = [json.loads(line) for line in (WORK / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()]
    examples = []
    for case, record in zip(cases(split), records, strict=True):
        if record["question"] != case["question"]:
            raise ValueError("Изменились вопросы. Повторите collect.")
        gold = {(case["book"], int(p)) for p in case["pages"].split(",")}
        examples.append((gold, record["items"]))
    if len({r["version"] for r in records}) != 1:
        raise ValueError("Смешаны версии индекса. Повторите collect.")
    return records[0]["version"], examples


def metrics(ranks):
    return dict(n=len(ranks), top1=ranks.count(1),
                top3=sum(0 < r <= 3 for r in ranks),
                top5=sum(0 < r <= 5 for r in ranks),
                mrr5=round(sum(1/r for r in ranks if 0 < r <= 5)/len(ranks), 4))


def score(examples, weights, limit=ranking.POOL):
    ranks = []
    for gold, items in examples:
        pages = ranking.ranked_pages(ranking.order(items[:limit], weights))
        ranks.append(next((i for i, page in enumerate(pages, 1) if page in gold), 0))
    return metrics(ranks), ranks


def fit(examples, initial, penalty, hard_count):
    """Query-balanced pairwise logistic loss on the highest scoring passage per page."""
    from scipy.optimize import minimize
    from scipy.special import expit
    differences, masses = [], []
    for gold, items in examples:
        best = {}
        for item in ranking.order(items, initial):
            best.setdefault((item["book"], item["page"]), item["x"])
        pos = [x for page, x in best.items() if page in gold]
        neg = [x for page, x in best.items() if page not in gold][:hard_count]
        if pos and neg:
            diffs = (np.array(pos)[:, None] - np.array(neg)).reshape(-1, len(initial))
            differences.extend(diffs)
            masses.extend([1/len(diffs)]*len(diffs))
    if not differences:
        raise ValueError("В пуле нет размеченных положительных и отрицательных примеров.")
    x = np.array(differences)
    mass = np.array(masses)/sum(masses)
    def objective(w):
        margins = x @ w
        delta = w - initial
        loss = mass @ np.logaddexp(0, -margins) + penalty * (delta @ delta)/2
        grad = -(x.T @ (mass * expit(-margins))) + penalty*delta
        return loss, grad
    opt = minimize(objective, initial, method="L-BFGS-B", jac=True)
    if not opt.success:
        raise RuntimeError(opt.message)
    return opt.x


def tune():
    version, train = labelled("train")
    version_dev, dev = labelled("dev")
    if version != version_dev:
        raise ValueError("Разные версии обучающих и проверочных признаков.")
    english = np.zeros(len(ranking.FEATURES))
    english[0] = 1
    both = english.copy()
    both[:2] = .5
    models = [("en-40", english, 40), ("en-72", english, ranking.POOL),
              ("ru-en", both, ranking.POOL)]
    for penalty in (.02, .1, .4):
        first = fit(train, both, penalty, 32)
        models.append((f"fit-{penalty}", first, ranking.POOL))
        second = fit(train, first, penalty, 6)
        models.append((f"hard-{penalty}", second, ranking.POOL))
    trials = []
    for name, w, limit in models:
        trials.append(dict(name=name, train=score(train,w,limit)[0], dev=score(dev,w,limit)[0],
                           weights=w.tolist(), limit=limit))
    def key(t):
        d = t["dev"]
        return d["top1"], d["mrr5"], d["top3"], d["top5"]
    winner = max(trials, key=key)
    selection = dict(version=version, variant=WORK.name, features=ranking.FEATURES, selected=winner["name"],
                     weights=winner["weights"], limit=winner["limit"], trials=trials)
    (WORK/"selection.json").write_text(json.dumps(selection, indent=2), encoding="utf-8")
    for t in trials:
        print(t["name"], t["train"], t["dev"])
    print("Выбран", winner["name"])


def evaluate(split):
    selection = json.loads((WORK/"selection.json").read_text(encoding="utf-8"))
    version, data = labelled(split)
    if version != selection["version"]:
        raise ValueError("Несовместимая версия признаков.")
    result, ranks = score(data, selection["weights"], selection["limit"])
    print(split, result, "пул", sum(r > 0 for r in ranks), "/", len(ranks))
    return result, ranks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["verify", "collect", "tune", "evaluate"])
    parser.add_argument("splits", nargs="*", metavar="SPLIT")
    parser.add_argument("--variant", choices=["classic", "context"], default="classic")
    args = parser.parse_args()
    WORK = WORK / args.variant
    if set(args.splits) - {"train", "dev", "test"}:
        parser.error("Выберите train, dev или test.")
    if args.action == "verify":
        verify_cases()
    elif args.action == "collect":
        collect(args.splits or ["train", "dev"], args.variant)
    elif args.action == "tune":
        tune()
    else:
        for split in args.splits or ["test"]:
            evaluate(split)
