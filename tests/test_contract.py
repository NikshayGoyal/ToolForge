import unittest

from toolforge.contract import canonical, complete_object, gate, grade
from toolforge.data import parse_calls, partition
from toolforge.metrics import compare, replay, score, summary
from toolforge.routing import propose
from toolforge.sandbox import call, review, row
from toolforge.validation import equal, issues

r = dict(
    **row("Where is A-17?"),
    ref="one",
    component=1,
    calls=[{"name": "order_status", "arguments": {"order_id": "A-17"}}],
)
valid = call("order_status", "A-17")
bad = call("order_status", "B-22")


def pred(text, grade):
    return {
        "ref": "one",
        "group": "2",
        "reference": canonical(__import__("json").loads(valid)),
        "prediction": text,
        "grade": grade,
        "ms": 20,
        "output_tokens": 12,
        "input_tokens": 90,
    }


class Contracts(unittest.TestCase):
    def test_duplicate(self):
        self.assertEqual(grade('{"a":1,"a":2}', r), "invalid_json")

    def test_nonfinite(self):
        for x in ("NaN", "Infinity", "1e999"):
            self.assertEqual(grade('{"k":' + x + "}", r), "invalid_json")

    def test_nested(self):
        self.assertTrue(complete_object('{"a":{"b":"}"}}'))
        for t in ("[]", "{}{}", '{"x":1', "{} extra"):
            self.assertFalse(complete_object(t))

    def test_no_execution(self):
        for text in ["[X(a=unknown())]", "[X(2)]", "[X(k=2,k=3)]", "[Y()]"]:
            with self.assertRaises((SyntaxError, ValueError)):
                parse_calls(text, ["X"])

    def test_parser(self):
        self.assertEqual(
            parse_calls('[Long name(test="a,b)",n=true)]', ["Long name"])[0][
                "arguments"
            ],
            {"test": "a,b)", "n": True},
        )

    def test_components(self):
        rows = [
            {"names": [n], "qid": q, "ref": str(i)}
            for i, (n, q) in enumerate(
                [("a.b", "1"), ("a.c", "2"), ("z", "2"), ("j", "3")]
            )
        ]
        partition(rows)
        self.assertEqual(len({x["component"] for x in rows[:3]}), 1)
        self.assertNotEqual(rows[2]["component"], rows[3]["component"])

    def test_numeric(self):
        self.assertFalse(equal(True, 1))
        self.assertTrue(equal([1], [1.0]))
        self.assertFalse(equal([1, 2], [2, 1]))
        g = dict(r, calls=[{"name": "order_status", "arguments": {"order_id": 1}}])
        self.assertEqual(grade(call("order_status", 1.0), g), "wrong_arguments")

    def test_typed(self):
        s = {
            "type": "array",
            "items": {
                "type": "dict",
                "properties": {"x": {"type": "int", "minimum": 2, "maximum": 3}},
                "required": ["x"],
            },
        }
        self.assertFalse(issues([{"x": 3}], s))
        for x in (True, 0, 4, "3"):
            self.assertTrue(issues([{"x": x}], s))
        self.assertTrue(issues([{}], s))
        self.assertTrue(issues("z", {"enum": ["x"]}))

    def test_gate(self):
        for text, expected in [
            (bad, "accept"),
            (valid, "accept"),
            (call("other", 1), "unknown_tool"),
            (valid.replace("order_id", "id"), "unknown_key"),
            (valid.replace('"order_id": "A-17"', ""), "missing_required"),
        ]:
            self.assertEqual(gate(text, r), expected)

    def test_misaligned(self):
        with self.assertRaises(ValueError):
            score([], [r])
        with self.assertRaises(ValueError):
            score([pred(bad, "exact")], [r])
        with self.assertRaises(ValueError):
            score([pred(valid, "exact")] * 2, [r, r])

    def test_pair(self):
        a = score([pred(valid, "exact")], [r])
        b = score([pred("[]", "invalid_structure")], [r])
        self.assertEqual(compare(a, a)["p_exact"], 1)
        self.assertEqual(compare(a, b)["losses"], 1)
        self.assertEqual(summary(b)["gate"]["accepted"], 0)
        d = replay(a, b)
        self.assertEqual(
            (d["hit"], d["fallback"], d["tokens"], d["inputs"]), (1, 1, 24, 180)
        )

    def test_lazy(self):
        self.assertEqual(
            propose(r, lambda: valid, lambda: self.fail("unexpected retry"))[0], valid
        )
        self.assertEqual(propose(r, lambda: "[]", lambda: bad)[0], bad)
        self.assertIsNone(propose(r, lambda: "[]", lambda: "[]")[0])

    def test_clarify(self):
        for q in ["Where is B-22?", "A-17 and B-22", "A17", "X-A-17", ""]:
            self.assertIsNone(review(q, valid)["lookup"])
        self.assertEqual(review("Where is A-17?", valid)["lookup"], "in transit")


class Regression(unittest.TestCase):
    def test_toolace_dialect(self):
        from toolforge.data import schema

        tool = {"name": "weather", "parameters": {"type": "dict", "properties": {}}}
        self.assertEqual(schema(tool)["keys"], [])
        self.assertEqual(schema(tool, legacy=True)["keys"], ["properties", "type"])

    def test_cluster_resampling(self):
        a = score([pred(valid, "exact")], [r])
        b = score([pred(bad, "wrong_arguments")], [r])
        self.assertEqual(compare(a, b, 100)["delta_ci_pp"], [-100, -100])

    def test_masked_fallback(self):
        a = score([pred(valid, "exact")], [r])
        b = score([pred(bad, "wrong_arguments")], [r])
        self.assertEqual(replay(a, b)["fallback"], 0)
        self.assertEqual(replay(a, b)["hit"], 0)

    def test_untrusted_artifact(self):
        from toolforge.audit import verify

        with self.assertRaises(ValueError):
            verify({"status": "partial"})

    def test_bad_adapter(self):
        import tempfile
        import zipfile
        from pathlib import Path

        from toolforge.model import prepare

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "weights.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("snapshot-375/adapter_config.json", "{}")
            with self.assertRaises(ValueError):
                prepare(path, d)
