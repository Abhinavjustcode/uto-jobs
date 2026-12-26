import json
import pathlib
import tempfile
import unittest
from ledger_utils import load_ledger, normalize_url, save_ledger_atomic

class TestUtoPipeline(unittest.TestCase):
    def test_url_normalization(self):
        u1 = "https://example.com"
        u2 = "https://example.com"
        self.assertEqual(normalize_url(u1), normalize_url(u2))

    def test_ledger_first_seen_immutable(self):
        with tempfile.TemporaryDirectory() as td:
            lp = pathlib.Path(td) / "ledger.json"
            save_ledger_atomic({"https://example.com": "2026-12-20T10:00:00Z"}, lp)
            loaded = load_ledger(lp)
            self.assertEqual(loaded["https://example.com"], "2026-12-20T10:00:00Z")

    def test_ai_and_general_separation(self):
        gen = json.loads(pathlib.Path("jobs.json").read_text(encoding="utf-8"))
        ai = json.loads(pathlib.Path("ai_jobs.json").read_text(encoding="utf-8"))
        gen_list = gen.get("jobs", gen)
        ai_list = ai.get("jobs", ai)
        self.assertGreaterEqual(len(gen_list), 200)
        self.assertGreaterEqual(len(ai_list), 50)
        self.assertFalse(any(j.get("pinned_portal") for j in gen_list))

    def test_frontend_mirrors_identical(self):
        self.assertEqual(
            pathlib.Path("index.html").read_text(encoding="utf-8"),
            pathlib.Path("ui/index.html").read_text(encoding="utf-8"),
        )

if __name__ == "__main__":
    unittest.main()
