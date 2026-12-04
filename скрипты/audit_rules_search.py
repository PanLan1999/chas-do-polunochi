"""Сверяет файлы локального справочника с PDF. Не требует видеокарты."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
import pymupdf

from build_chunks import split_pages
from rules_search import ROOT, MODEL


def audit(root):
    audit_dir = root / "аудит"
    pdfs = {p.name: p for p in (root / "books").glob("*.pdf")}
    books, indexed_names = {}, set()
    empty, low_overlap = [], []
    for path in sorted((audit_dir / "books_index").glob("*.txt")):
        data = path.read_text(encoding="utf-8")
        name = data.splitlines()[0].removeprefix("# ").strip()
        if name not in pdfs or name in indexed_names:
            raise ValueError(f"Не совпадает источник {path.name}: {name}")
        indexed_names.add(name)
        pages = split_pages(data)
        books[path.stem] = [n for n, _ in pages]
        with pymupdf.open(pdfs[name]) as doc:
            if len(pages) != len(doc):
                raise ValueError(f"Разное число страниц: {path.name}")
            for i, (_, body) in enumerate(pages):
                raw = set(re.findall("[a-z]{3,}", doc[i].get_text().lower()))
                words = set(re.findall("[a-z]{3,}", body.lower()))
                if not body.strip():
                    empty.append((path.stem, i+1))
                if len(raw) > 15 and len(raw & words) / len(raw) < .55:
                    low_overlap.append((path.stem, i+1))
    if not books or set(pdfs) != indexed_names:
        raise ValueError(f"Проверьте состав текстового индекса. Пропущены {sorted(set(pdfs)-indexed_names)}")
    ids, covered = [], set()
    digest = hashlib.sha256()
    with (audit_dir / "chunks.jsonl").open("rb") as stream:
        for line in stream:
            digest.update(line)
            row = json.loads(line)
            nums = books[row["book"]]
            start, end = row["pdf_page"], row["pdf_end"]
            if not (1 <= start <= end <= len(nums) and row["text"].strip() and
                    nums[start-1] == row["page"] and nums[end-1] == row["page_end"]):
                raise ValueError(f"Повреждена ссылка {row['id']}")
            ids.append(row["id"])
            covered.add(row["book"])
    if len(set(ids)) != len(ids) or covered != set(books):
        raise ValueError("Повторяются идентификаторы или пропущена книга.")
    meta = json.loads((audit_dir / "embeddings.meta.json").read_text(encoding="utf-8"))
    if (meta["ids"] != ids or meta["model"] != MODEL or meta["count"] != len(ids)
            or meta["chunks_sha256"] != digest.hexdigest()):
        raise ValueError("Векторы собраны по другому корпусу.")
    with (audit_dir / "embeddings.npy").open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != meta["vectors_sha256"]:
            raise ValueError("Не совпала контрольная сумма матрицы.")
        stream.seek(0)
        matrix = np.load(stream, allow_pickle=False)
    if matrix.shape != (len(ids), meta["dim"]) or not np.allclose(np.linalg.norm(matrix, axis=1), 1, atol=.002):
        raise ValueError("Размер или нормировка векторов не совпали.")
    print(f"Книг {len(books)}, страниц PDF {sum(map(len, books.values()))}, "
          f"фрагментов {len(ids)}, векторов {len(matrix)} × {meta['dim']}.")
    print(f"Страниц без текста {len(empty)}: {empty}")
    if low_overlap:
        raise ValueError(f"Проверьте страницы с низким совпадением слов PDF и индекса: {low_overlap}")


def audit_queries(port):
    cases = [
        ("Как определить урон от падения персонажа с большой высоты?", "", "basic-set", 431),
        ("Как долго персонаж может задерживать дыхание под водой?", "", "basic-set", 351),
        ("Как складываются штрафы за заклинания, которые маг поддерживает?", "magic", "magic", 10),
        ("Как работают батарейки и какого они размера?", "high-tech", "high-tech", 13),
        ("Что будет, если герой не спал всю ночь и продолжает бодрствовать?", "", "basic-set", 427),
        ("Чувство направления", "", "basic-set", 34),
        ("B431", "", "basic-set", 431),
    ]
    failed = []
    for question, scope, book, page in cases:
        params = urlencode({"q": question, "book": scope})
        with urlopen(f"http://127.0.0.1:{port}/api/search?{params}", timeout=240) as response:
            result = json.load(response)
        matches = [i for i, r in enumerate(result["results"][:3], 1)
                   if r["book"] == book and r["page"] <= page <= r["page_end"]]
        if not matches or result["notes"]:
            failed.append((question, result["notes"]))
        else:
            print(f"{book}, стр. {page}, место {matches[0]} — {question}")
    if failed:
        raise ValueError(f"Контрольные запросы с замечаниями: {failed}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="папка проекта")
    parser.add_argument("--search-port", type=int, help="также проверить выдачу работающего приложения на этом порту")
    args = parser.parse_args()
    try:
        audit(args.root)
        if args.search_port:
            audit_queries(args.search_port)
    except (OSError, ValueError, KeyError) as err:
        parser.exit(1, f"{err}\n")
