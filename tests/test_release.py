"""Regression tests for cases that used to pass the release check silently."""

import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from toolforge import check_results
from toolforge.api import create_app
from toolforge.diagnostics import analyze
from toolforge.sandbox import call, review
from toolforge.verify_evidence import argument_errors, nearest_questions, verify_digest

ROOT = Path(__file__).resolve().parents[1] / "results"


def load():
    return json.loads((ROOT / "heldout-pairs.json").read_text(encoding="utf8"))


class ReleaseChecks(unittest.TestCase):
    def test_metadata_corruption(self):
        for key, value in (("component", 5), ("inputs", 1), ("ms", -1),
                           ("tokens", 257), ("ref", False), ("history", 1)):
            data = load()
            data["step375"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_results.check_pairs(data, 497)

    def test_numeric_hit_cannot_disappear(self):
        data = load()
        next(x for x in data["base"] if x["hit"])["numeric"] = False
        with self.assertRaisesRegex(ValueError, "exact hit"):
            check_results.check_pairs(data, 497)

    def test_reversal_type_and_length(self):
        data = load()
        rev = data["base_reversed"]
        expected = json.loads((ROOT / "heldout.json").read_text())["order"]["base"]
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            check_results.check_order(data["base"], rev[:-1], expected)
        rev[0]["hit"] = int(rev[0]["hit"])
        with self.assertRaisesRegex(ValueError, "subset"):
            check_results.check_order(data["base"], rev, expected)

    def test_scope_drift(self):
        original = Path.read_text

        def wrong_scope(path, **kwargs):
            text = original(path, **kwargs)
            if path.name == "heldout.json":
                return json.dumps(dict(json.loads(text), scope="development"))
            return text

        with patch.object(Path, "read_text", wrong_scope), self.assertRaisesRegex(ValueError, "Scope"):
            check_results.main()

    def test_diagnostics(self):
        out = analyze(load())
        self.assertEqual(out["p99_ms"], [10395.71, 12620.69])
        self.assertEqual(out["transitions"]["wrong_arguments -> exact"], 47)
        self.assertEqual(out["transitions"]["exact -> wrong_arguments"], 27)
        self.assertEqual(out["multiple_tools"]["hits"], [167, 172])
        self.assertLess(out["multiple_tools"]["grouped_ci_pp"][0], 0)
        self.assertEqual(out["numeric"]["hits"], [325, 343])

    def test_lexical_overlap(self):
        nearest = nearest_questions([{"q": "ABCDEf"}], [{"q": "abcdef"}, {"q": "abcdeG"}, {"q": "xyz"}])
        self.assertEqual(list(nearest), [1.0, 1 / 3, 0.0])

    def test_digest_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.zip"
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Archive drift"):
                verify_digest(path, "0" * 64)

    def test_argument_breakdown(self):
        rows = [{"grade": "wrong_arguments", "reference": '{"arguments":{"x":1}}',
                 "prediction": json.dumps({"arguments": x})}
                for x in [{"x": 1.0}, {"x": True}, {"x": 1, "y": 2}, {}, {"y": 1}]]
        self.assertEqual(argument_errors(rows), dict(numeric_only=1, values=1, extra_keys=1,
                                                     missing_keys=1, both=1))


class ServiceChecks(unittest.TestCase):
    def test_ambiguous_ids(self):
        text = call("order_status", "A-17")
        for second in ("b-22", "B22", "B–22", "B - 22", "Z-91"):
            with self.subTest(second=second):
                self.assertIsNone(review("A-17 or " + second, text)["lookup"])
        self.assertEqual(review("A-17, repeat A-17", text)["lookup"], "in transit")

    def test_invalid_body(self):
        with TestClient(create_app(object())) as client:
            for q, t in [(" ", "{}"), ("x", " "), ("x", float("nan")),
                         ("\ud800", "{}"), ("x", "\ud800")]:
                body = json.dumps({"query": q, "text": t})
                res = client.post("/validate", content=body, headers={"Content-Type": "application/json"})
                self.assertEqual(res.status_code, 422)
                self.assertNotIn("input", res.text)
            res = client.post("/validate", json={"query": "x", "text": "{}", "private": "secret"})
            self.assertEqual(res.status_code, 422)
            self.assertNotIn("secret", res.text)
            for key in ("query", "text"):
                res = client.post("/validate", json={"query": "x", "text": "{}", key: "  "})
                self.assertEqual(res.status_code, 422)

    def test_busy_and_recovery(self):
        entered = threading.Event()
        release = threading.Event()

        class Waiting:
            def generate(self, row, adapter):
                entered.set()
                if not release.wait(10):
                    raise RuntimeError("Test timed out")
                return call("order_status", "A-17")

        with TestClient(create_app(Waiting())) as client, ThreadPoolExecutor(1) as pool:
            def request():
                return client.post("/predict", json={"query": "Where is A-17?"})

            first = pool.submit(request)
            try:
                self.assertTrue(entered.wait(5))
                self.assertEqual(request().status_code, 429)
                self.assertTrue(client.get("/health").json()["model"])
            finally:
                release.set()
            self.assertEqual(first.result().status_code, 200)
            self.assertEqual(request().status_code, 200)
