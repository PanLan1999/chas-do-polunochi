"""Learned ordering of rule passages. Only the feature extractor needs the GPU."""
import collections
import math
import re

FEATURES = ("english_score", "original_score", "english_rank", "original_rank",
            "lexical", "semantic_original", "semantic_translation", "page_support",
            "basic_set", "prose", "heading_overlap", "substantial")
POOL = 72


def rank_value(pos):
    return 1 / math.sqrt(pos + 1)


def contextual_pool(rows, ordered, core, size):
    # Keep the head of the global ranking intact. Use the remaining slots for
    # distinct pages instead of repeatedly rescoring near-identical passages.
    selected = ordered[:size-16]
    seen = {(rows[i]["book"], rows[i]["pdf_page"]) for i in selected}
    for source, target in [(core, size-8), (ordered[len(selected):], size)]:
        for i in source:
            if len(selected) >= target:
                break
            key = rows[i]["book"], rows[i]["pdf_page"]
            if key not in seen:
                seen.add(key)
                selected.append(i)
    selected_ids = set(selected)
    return (selected + [i for i in ordered if i not in selected_ids])[:size]


def extract(ce, rows, ordered, rankings, query, expanded, unfiltered, top, *, context=None, core=()):
    import torch
    size = max(POOL, top)
    cand = ordered[:size] if context is None else contextual_pool(rows, ordered, core, size)
    passages = []
    for i in cand:
        r = rows[i]
        text = r["heading"] + "\n" + r["text"]
        if context is not None:
            text = context(r) + "\n" + text
        passages.append(text)
    questions = list(dict.fromkeys([expanded or query, query]))
    pairs = [(q, p) for q in questions for p in passages]
    logits = ce.predict(pairs, batch_size=12, show_progress_bar=False,
                        activation_fn=torch.nn.Identity())
    scores = [[float(x) for x in logits[i:i+len(cand)]] for i in range(0, len(logits), len(cand))]
    en, raw = scores[0], scores[-1]

    def positions(scores):
        return {i: rank_value(pos) for pos, i in enumerate(sorted(range(len(scores)), key=scores.__getitem__, reverse=True))}
    en_pos, raw_pos = positions(en), positions(raw)
    retrieval = [{i: rank_value(pos) for pos, i in enumerate(lst)} for lst in rankings]
    page_evidence = collections.defaultdict(list)
    for j, idx in enumerate(cand):
        r = rows[idx]
        page_evidence[r["book"], r["pdf_page"]].append((max(en_pos[j], raw_pos[j]), j))
    words = set(re.findall(r"[a-z0-9]{3,}", (expanded or query).lower())) - {
        "what", "how", "the", "and", "for", "that", "with", "character", "does", "can", "are", "from"}
    result = []
    for j, idx in enumerate(cand):
        r = rows[idx]
        heading = set(re.findall(r"[a-z0-9]{3,}", r["heading"].lower()))
        signals = [rank.get(idx, 0.) for rank in retrieval]
        signals += [0.] * (3 - len(signals))
        neighbors = page_evidence[r["book"], r["pdf_page"]]
        support = max((val for val, k in neighbors if k != j), default=0.)
        features = [en[j]/5, raw[j]/5, en_pos[j], raw_pos[j], *signals[:3], support,
                    float(unfiltered and r["book"] == "basic-set"),
                    float(bool(r["heading"] and r["heading"] != "таблица")),
                    len(words & heading)/max(1, math.sqrt(len(words)*len(heading))),
                    min(1., len(r["text"])/500)]
        result.append(dict(idx=idx, book=r["book"], page=r["page"], physical=r["pdf_page"], x=features))
    return result


def order(items, weights):
    return sorted(items, key=lambda item: -sum(a*b for a,b in zip(weights, item["x"])))


def ranked_pages(items):
    seen = set()
    for item in items:
        key = item["book"], item["physical"]
        if key not in seen:
            seen.add(key)
            yield item["book"], item["page"]
