import unittest

from fastapi.testclient import TestClient

from toolforge.api import create_app
from toolforge.sandbox import call


class Fake:
    def __init__(self):
        self.trace = []

    def generate(self, row, adapter):
        self.trace.append(adapter)
        if row["q"] == "fail":
            raise RuntimeError("secret")
        return "[]" if adapter else call("order_status", "A-17")


class TestApp(unittest.TestCase):
    def test_offline(self):
        with TestClient(create_app()) as c:
            self.assertFalse(c.get("/health").json()["model"])
            self.assertEqual(c.post("/predict", json={"query": "hi"}).status_code, 503)
            self.assertIn("ToolForge", c.get("/").text)
            cases = c.get("/catalog").json()["cases"]
            out = [
                c.post("/validate", json={"query": q, "text": t}).json()
                for _, q, t in cases
            ]
            self.assertEqual(out[0]["lookup"], "in transit")
            self.assertEqual(out[2]["evidence"], "different_id")
            self.assertIsNone(out[-1]["lookup"])
            self.assertTrue(out[3]["lookup"])  # The wrong intent is not solved.

    def test_request_bounds(self):
        with TestClient(create_app(Fake())) as c:
            for q in [
                {"query": " " * 5},
                {"query": "z" * 501},
                {"query": "x", "tools": []},
                {"query": "x", "retry": "yes"},
            ]:
                self.assertEqual(c.post("/predict", json=q).status_code, 422)

    def test_retry_and_recovery(self):
        backend = Fake()
        with TestClient(create_app(backend)) as c:
            res = c.post("/predict", json={"query": "fail"})
            self.assertEqual(res.status_code, 503)
            self.assertNotIn("secret", res.text)
            got = c.post(
                "/predict", json={"query": "Where is A-17?", "retry": True}
            ).json()
            self.assertEqual(got["lookup"], "in transit")
            self.assertEqual(backend.trace, [True, True, False])


class OutcomeReplay(unittest.TestCase):
    def test_model_outputs_on_synthetic_orders(self):
        import json
        from pathlib import Path

        from toolforge.sandbox import review

        corpus = json.loads(
            (
                Path(__file__).resolve().parents[1] / "results" / "sandbox.json"
            ).read_text(encoding="utf8")
        )
        self.assertEqual(len(corpus["cases"]), 24)
        for x in corpus["cases"]:
            decision = review(x["query"], x["output"])
            self.assertEqual(decision["lookup"], x["expected"])
            self.assertEqual(decision["evidence"], x["decision"])
