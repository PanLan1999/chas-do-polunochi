#!/usr/bin/env python3
"""Локальный браузерный справочник по книгам GURPS."""
import argparse
import json
import logging
import re
import socket
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen

from rules_search import RuleIndex

ASSETS = Path(__file__).with_name("rules_web")
FILES = {"/": ("index.html", "text/html; charset=utf-8"),
         "/style.css": ("style.css", "text/css; charset=utf-8"),
         "/app.js": ("app.js", "text/javascript; charset=utf-8")}


class DeskServer(ThreadingHTTPServer):
    # SO_REUSEADDR on Windows permits two listeners on the same address.
    allow_reuse_address = not hasattr(socket, "SO_EXCLUSIVEADDRUSE")

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class DeskHandler(BaseHTTPRequestHandler):
    def reply(self, status, data, mime, head=False):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if not head:
            self.wfile.write(data)

    def json_reply(self, status, obj, head=False):
        self.reply(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8", head)

    def pdf(self, path, head):
        with path.open("rb") as stream:
            size = path.stat().st_size
            start, end = 0, size-1
            requested = self.headers.get("Range")
            if requested:
                match = re.fullmatch(r"bytes=(\d*)-(\d*)", requested)
                valid = match and any(match.groups())
                if valid:
                    lo, hi = match.groups()
                    start = int(lo) if lo else max(0, size-int(hi))
                    end = min(end, int(hi)) if lo and hi else end
                if not valid or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
            self.send_response(206 if requested else 200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end-start+1))
            if requested:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if not head:
                stream.seek(start)
                remaining = end-start+1
                while remaining:
                    chunk = stream.read(min(256 * 1024, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)

    def do_HEAD(self):
        self.route(head=True)

    def do_GET(self):
        self.route(head=False)

    def route(self, head):
        try:
            addr = urlsplit(self.path)
            path = addr.path
            index = self.server.index
            if path in FILES:
                filename, mime = FILES[path]
                self.reply(200, (ASSETS / filename).read_bytes(), mime, head)
                return
            book = re.fullmatch(r"/books/([a-z0-9-]+)\.pdf", path)
            if book:
                pdf = index.books.get(book[1], {}).get("pdf")
                if book[1] not in index.unavailable and pdf and pdf.is_file():
                    self.pdf(pdf, head)
                    return
            args = parse_qs(addr.query, max_num_fields=10)
            def param(name, default=""):
                return args.get(name, [default])[0]
            if path == "/api/catalog":
                data = index.catalog()
            elif path == "/api/search":
                book_id = param("book")
                mode = param("mode", "hybrid")
                if (book_id and book_id not in index.books) or mode not in ("lex", "hybrid"):
                    raise ValueError("Проверьте книгу и режим поиска.")
                data = index.search(param("q"), book=book_id, lex=mode == "lex")
            elif path == "/api/glossary":
                q, offset = param("q"), int(param("offset", "0"))
                if len(q) > 500 or offset < 0:
                    raise ValueError("Некорректный запрос к словарю.")
                data = index.glossary(q, offset)
            else:
                self.json_reply(404, dict(error="Страница не найдена."), head)
                return
            self.json_reply(200, data, head)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except ValueError as err:
            self.json_reply(400, dict(error=str(err)), head)
        except Exception:
            logging.exception("Ошибка при обработке запроса")
            self.json_reply(500, dict(error="Ошибка справочника. Подробности в окне запуска."), head)

    def log_message(self, fmt, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", help="открыть браузер")
    args = parser.parse_args()
    url = f"http://127.0.0.1:{args.port}"
    try:
        server = DeskServer(("127.0.0.1", args.port), DeskHandler)
    except OSError as err:
        try:
            with urlopen(url + "/api/catalog", timeout=5) as response:
                known = json.load(response).get("app") == "gurps-rules-desk"
        except (URLError, ValueError, OSError):
            known = False
        if not known:
            parser.exit(1, f"Порт {args.port} занят. Выберите другой через --port. {err}\n")
        if args.open:
            webbrowser.open(url)
        print(url)
        return
    with server:
        try:
            server.index = RuleIndex()
        except (ValueError, OSError, ImportError) as err:
            parser.exit(1, f"Не удалось открыть справочник. {err}\nСм. START.md\n")
        print(f"Справочник открыт на {url}. Для остановки нажмите Ctrl+C.", flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
