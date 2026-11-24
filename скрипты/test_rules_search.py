"""Регрессии справочника. Маленькая библиотека без настоящих книг и моделей."""
import hashlib
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from build_chunks import book_chunks, split_pages
from rules_search import RuleIndex
from rules_web import DeskHandler, DeskServer

SAMPLE = """# GURPS 4E Basic Set.pdf
=== стр. 4 ===  (номер восстановлен)
## Orienteering
Recognizing landmarks.
=== стр. 6 ===
## Absolute Direction
You can find north.
=== стр. 7 ===
Even in darkness.
--- строки таблиц ---
North | Landmarks | A reference point
"""


class RulesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        root = Path(cls.temp.name)
        audit = root / "аудит"
        idx = audit / "books_index"
        idx.mkdir(parents=True)
        (root / "данные").mkdir()
        (root / "books").mkdir()
        (root / "books" / "GURPS 4E Basic Set.pdf").write_bytes(b"%PDF-test-bytes")
        (root / "данные" / "gmentor_slovar.yaml").write_text(
            'traits: {"Absolute Direction": {ru: Чувство направления, reference: B6}}\nskills: {}\ntechniques: {}\n', encoding="utf-8")
        rows = []
        for slug, sample in [("basic-set", SAMPLE), ("magic", SAMPLE.replace("Basic Set", "Magic"))]:
            (idx / f"{slug}.txt").write_text(sample, encoding="utf-8")
            rows.extend(book_chunks(slug, split_pages(sample)))
        (audit / "chunks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        cls.index = RuleIndex(root)
        cls.server = DeskServer(("127.0.0.1", 0), DeskHandler)
        cls.server.index = cls.index
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()
        cls.url = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.worker.join()
        cls.server.server_close()
        cls.index.sql.close()
        cls.temp.cleanup()

    def test_page_reference_uses_physical_page(self):
        row, = self.index.search("B6")["results"]
        self.assertEqual((row["page"], row["pdf_page"], row["url"]),
                         (6, 2, "/books/basic-set.pdf#page=2"))
        self.assertEqual(self.index.search("B999")["results"], [])
        self.assertEqual(self.index.search("B6", book="magic")["results"], [])
        self.assertIsNone(self.index.search("6", book="magic")["results"][0]["url"])

    def test_chunks_keep_short_rules_and_cross_page_sources(self):
        r = next(r for r in self.index.rows if r["heading"] == "Absolute Direction")
        self.assertEqual((r["pdf_page"], r["pdf_end"], r["page_end"]), (2, 3, 7))
        self.assertIn("darkness", r["text"])
        table = next(r for r in self.index.rows if r["heading"] == "таблица")
        self.assertEqual(table["pdf_page"], 3)
        self.assertTrue(all("восстановлен" not in r["text"] for r in self.index.rows))

    def test_dictionary_and_filtered_lexical_search(self):
        self.assertEqual(self.index.glossary("направл")["entries"][0]["links"], ["B6"])
        self.assertEqual(self.index.glossary("absolute")["total"], 1)
        hit = self.index.search("Чувство направления")["results"][0]
        self.assertIn("find north", hit["text"])
        self.assertEqual(hit["page"], 6)
        results = self.index.search("landmark", book="mag", lex=True)["results"]
        self.assertTrue(results and all(r["book"] == "magic" for r in results))
        self.assertFalse(self.index.search("qzxzxy", lex=True)["results"])

    def test_plain_table_title_replaces_heading_from_previous_page(self):
        pages = [(5, "## Previous Table\nFirst table."),
                 (6, "REACTION TABLE\nRoll and consult the modifiers.")]
        last = list(book_chunks("sample", pages))[-1]
        self.assertEqual((last["heading"], last["pdf_page"]), ("REACTION TABLE", 2))

    def test_unavailable_vectors_fall_back_without_loading_encoder(self):
        result = self.index.search("landmarks", translate=False, rerank=False)
        self.assertTrue(result["notes"] and result["results"])
        self.assertNotIn("Модель поиска", self.index.resources)

    def test_stale_or_mixed_vector_files_are_rejected(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("numpy отсутствует")
        rows = self.index.rows
        path = self.index.audit / "embeddings.npy"
        meta = self.index.audit / "embeddings.meta.json"
        np.save(path, np.ones((len(rows), 2), dtype="float32"))
        manifest = dict(ids=[r["id"] for r in rows], dim=2, model="intfloat/multilingual-e5-base",
                        chunks_sha256=self.index.digest, vectors_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        try:
            meta.write_text(json.dumps(manifest), encoding="utf-8")
            self.assertEqual(self.index.vectors().shape, (len(rows), 2))
            for field in ("chunks_sha256", "vectors_sha256"):
                meta.write_text(json.dumps(dict(manifest, **{field: "old"})), encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.index.vectors()
        finally:
            path.unlink()
            meta.unlink()

    def test_http_catalog_pdf_range_and_bad_input(self):
        with urlopen(self.url + "/api/catalog") as response:
            self.assertEqual(len(json.load(response)["books"]), 2)
        req = Request(self.url + "/books/basic-set.pdf", headers={"Range": "bytes=0-3"})
        with urlopen(req) as response:
            self.assertEqual((response.status, response.read()), (206, b"%PDF"))
        for endpoint, status in [("/api/search?q=", 400), ("/api/search?q=x&book=no", 400),
                                 ("/api/glossary?offset=-1", 400), ("/books/other.pdf", 404)]:
            with self.assertRaises(HTTPError) as caught:
                urlopen(self.url + endpoint)
            self.assertEqual(caught.exception.code, status)
            caught.exception.close()

    def test_one_listener_and_quick_lookup_while_gpu_busy(self):
        with self.assertRaises(OSError):
            with DeskServer(self.server.server_address, DeskHandler):
                pass
        with self.index.mutex:
            with urlopen(self.url + "/api/search?q=B6", timeout=2) as response:
                self.assertEqual(json.load(response)["results"][0]["pdf_page"], 2)
            with urlopen(self.url + "/api/search?q=landmarks&mode=lex", timeout=2) as response:
                self.assertTrue(json.load(response)["results"])


if __name__ == "__main__":
    unittest.main()
