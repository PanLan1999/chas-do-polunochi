#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Считает векторы для кусков правил — основа поиска по смыслу.

    python скрипты/build_embeddings.py

Модель многоязычная намеренно: книги английские, а вопросы задаются
по-русски. Обычный поиск по словам этот разрыв не перешагнёт — «удушение
в захвате» никогда не совпадёт с «choke hold» буквально. Многоязычная
модель кладёт русский вопрос и английское правило рядом в одном пространстве.

Модель качается один раз (около 1 ГБ) и дальше работает без интернета.
С видеокартой считает минуты, на процессоре — десятки минут.

Результат: аудит/embeddings.npy и аудит/embeddings.meta.json.
В git не коммитится, как и сам индекс книг.
"""
import argparse, hashlib, json, sys, time
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
CHUNKS = ROOT / "аудит" / "chunks.jsonl"
OUT_VEC = ROOT / "аудит" / "embeddings.npy"
OUT_META = ROOT / "аудит" / "embeddings.meta.json"

from rules_search import MODEL, RERANKER, TRANSLATOR
BATCH = 64

try:
    import numpy as np
except ImportError:
    sys.exit("нужен numpy:  python -m pip install numpy")

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    sys.exit("нужен sentence-transformers:\n"
             "  python -m pip install torch --index-url "
             "https://download.pytorch.org/whl/cu124\n"
             "  python -m pip install sentence-transformers")


def main():
    parser = argparse.ArgumentParser(description="Собрать смысловой индекс GURPS")
    parser.add_argument("--prepare-models", action="store_true",
                        help="также загрузить русский переводчик и модель ранжирования для офлайн-поиска")
    args = parser.parse_args()
    if not CHUNKS.exists():
        sys.exit(f"нет {CHUNKS} — собери: python скрипты/build_chunks.py")

    data = CHUNKS.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    rows = [json.loads(line) for line in data.splitlines()]
    del data
    print(f"кусков: {len(rows)}")

    import torch
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"устройство: {dev}"
          + (f" ({torch.cuda.get_device_name(0)})" if dev == "cuda" else ""))

    model = SentenceTransformer(MODEL, device=dev)

    # e5 требует пометки: у запроса и у отрывка разные роли
    texts = []
    for r in rows:
        head = r["heading"] if r["heading"] and r["heading"] != "таблица" else ""
        body = r["text"]
        # заголовок повторяем: он несёт тему куска и весит в поиске
        texts.append(f"passage: {head}\n{body}" if head else f"passage: {body}")

    t0 = time.time()
    vecs = model.encode(texts, batch_size=BATCH, convert_to_numpy=True,
                        normalize_embeddings=True, show_progress_bar=True)
    dt = time.time() - t0

    with TemporaryDirectory(dir=OUT_VEC.parent) as staging:
        matrix = Path(staging) / OUT_VEC.name
        manifest = Path(staging) / OUT_META.name
        np.save(matrix, vecs.astype("float32", copy=False))
        with matrix.open("rb") as stream:
            matrix_sha = hashlib.file_digest(stream, "sha256").hexdigest()
        manifest.write_text(json.dumps({
            "model": MODEL, "count": len(rows), "dim": int(vecs.shape[1]),
            "chunks_sha256": digest, "vectors_sha256": matrix_sha,
            "ids": [r["id"] for r in rows],
        }, ensure_ascii=False), encoding="utf-8")
        matrix.replace(OUT_VEC)
        manifest.replace(OUT_META)

    mb = OUT_VEC.stat().st_size / 1024 / 1024
    print(f"\nготово за {dt:.0f} с: {vecs.shape[0]} векторов по {vecs.shape[1]} "
          f"измерений ({mb:.0f} МБ)")
    print(f"→ {OUT_VEC}")
    if args.prepare_models:
        from sentence_transformers import CrossEncoder
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
        # Download only formats used by the runtime. Keep the GPU free.
        AutoTokenizer.from_pretrained(TRANSLATOR)
        AutoModelForSeq2SeqLM.from_pretrained(TRANSLATOR)
        CrossEncoder(RERANKER, device="cpu")
        print("Переводчик и модель ранжирования готовы для работы без сети.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
