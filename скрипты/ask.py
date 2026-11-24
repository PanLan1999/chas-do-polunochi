#!/usr/bin/env python3
"""Поиск по локальным книгам GURPS из командной строки."""
import argparse
import re
import sys

from rules_search import RuleIndex


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="+", help="вопрос, термин или ссылка B431")
    parser.add_argument("--top", type=int, default=5)
    parser.add_argument("--book", default="", help="книга или подстрока её имени")
    parser.add_argument("--lex", action="store_true", help="поиск по словам без моделей")
    parser.add_argument("--full", action="store_true", help="показать полный фрагмент")
    parser.add_argument("--no-rerank", action="store_true")
    parser.add_argument("--no-translate", action="store_true")
    args = parser.parse_args()
    try:
        index = RuleIndex()
        result = index.search(" ".join(args.query), args.book, args.top, args.lex,
                              not args.no_translate, not args.no_rerank)
    except (OSError, ValueError, ImportError) as err:
        parser.exit(1, f"{err}\n")
    print(result["mode"])
    if result["translation"]:
        print("Перевод запроса:", result["translation"])
    for note in result["notes"]:
        print(note, file=sys.stderr)
    for i, row in enumerate(result["results"], 1):
        where = f"стр. {row['page']}" if row['page'] > 0 else "без номера"
        print(f"\n{i}. {row['title']} · {where} · PDF {row['pdf_page']} · {row['heading']}")
        body = row["text"] if args.full else re.sub(r"\s+", " ", row["text"])
        print(body if args.full or len(body) <= 420 else body[:420] + "…")
    if not result["results"]:
        print("[НЕ НАЙДЕНО]")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
