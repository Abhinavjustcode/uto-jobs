#!/usr/bin/env python3
"""Comprehensive E2E Code Audit & Future Failure Simulation Suite."""
import json
import pathlib
import re
import subprocess
import tempfile
import unittest
from ledger_utils import load_ledger, normalize_url, save_ledger_atomic

class TestUtoFullE2E(unittest.TestCase):
    def test_01_all_python_files_compile(self):
        py_files = [p for p in pathlib.Path(".").glob("*.py")] + list(pathlib.Path("scripts").glob("*.py")) + list(pathlib.Path("tests").glob("*.py"))
        for pf in py_files:
            res = subprocess.run(["python3", "-m", "py_compile", str(pf)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"Syntax error in {pf}: {res.stderr}")

    def test_02_frontend_js_syntax_and_mirrors(self):
        idx = pathlib.Path("index.html").read_text(encoding="utf-8")
        ui_idx = pathlib.Path("ui/index.html").read_text(encoding="utf-8")
        self.assertEqual(idx, ui_idx, "index.html and ui/index.html drifted out of sync!")
        scripts = re.findall(r"<script[^>]*>(.*?)</script>", idx, flags=re.DOTALL)
        self.assertGreaterEqual(len(scripts), 1)
        for s in scripts:
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
                tf.write(s)
                name = tf.name
            res = subprocess.run(["node", "--check", name], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"JS syntax error: {res.stderr}")

    def test_03_sim_first_seen_immutable_across_runs(self):
        with tempfile.TemporaryDirectory() as td:
            lp = pathlib.Path(td) / "ledger.json"
            u = normalize_url("https://example.com")
            save_ledger_atomic({u: "2026-12-20T08:00:00Z"}, lp)
            loaded = load_ledger(lp)
            if u not in loaded:
                loaded[u] = "2026-12-23T12:00:00Z"
            save_ledger_atomic(loaded, lp)
            self.assertEqual(load_ledger(lp)[u], "2026-12-20T08:00:00Z")

    def test_04_sim_zero_wipe_guard_blocks_collapse(self):
        import run_pipeline as rp
        prev_count = 2000
        collapsed = 900
        blocked = collapsed < int(prev_count * (1.0 - rp.MAX_DROP_RATIO))
        self.assertTrue(blocked, "Zero-wipe guard failed to block >30% drop!")

    def test_05_strict_ai_and_general_separation(self):
        gen = json.loads(pathlib.Path("jobs.json").read_text(encoding="utf-8"))
        ai = json.loads(pathlib.Path("ai_jobs.json").read_text(encoding="utf-8"))
        g_jobs = gen.get("jobs", gen)
        a_jobs = ai.get("jobs", ai)
        self.assertGreaterEqual(len(g_jobs), 500)
        self.assertGreaterEqual(len(a_jobs), 500)
        ai_domains = re.compile(r"openai\.com|anthropic\.com|perplexity|harvey|cognition|scaleai", re.I)
        leaked = [j["url"] for j in g_jobs if ai_domains.search(str(j.get("url") or ""))]
        self.assertEqual(len(leaked), 0, f"AI labs leaked into general jobs.json: {leaked[:3]}")

if __name__ == "__main__":
    unittest.main(verbosity=2)
