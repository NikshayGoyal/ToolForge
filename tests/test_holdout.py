"""Protocol tests use only synthetic orders and deliberately fabricated IDs."""

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from toolforge.audit import heldout
from toolforge.config import EXPECTED, MODEL, PIN, SPLIT_HASH, SYSTEM, WEIGHTS
from toolforge.contract import gold_text
from toolforge.data import sha
from toolforge.sandbox import row


class HoldoutTests(unittest.TestCase):
    def test_fixture_and_tamper(self):
        rs = [
            dict(
                **row("Locate A-17"),
                ref=f"fixture-{i}",
                component=i // 2,
                calls=[{"name": "order_status", "arguments": {"order_id": "A-17"}}],
            )
            for i in range(497)
        ]
        rs.sort(key=lambda r: sha("tf13:" + r["ref"]))
        ids = [r["ref"] for r in rs]
        keys = ["base", "step375"]
        run = {
            "status": "complete",
            "model": MODEL,
            "revision": PIN,
            "source_sha": EXPECTED,
            "adapter": WEIGHTS,
            "max_new_tokens": 256,
            "prompt": SYSTEM,
            "split_hash": SPLIT_HASH,
            "scope": "heldout",
            "ids": ids,
            "order_ids": ids[:64],
            "order": {
                k: {
                    "n": 64,
                    "original_exact": 64,
                    "reversed_exact": 64,
                    "wins": 0,
                    "losses": 0,
                }
                for k in keys
            },
            "paired": dict(
                wins=0,
                losses=0,
                delta_pp=0,
                **{k: {"errors": {"exact": 497}} for k in keys},
            ),
            "gate": {k: {"counts": {"accept": 497}} for k in keys},
        }
        records = [
            {
                "ref": r["ref"],
                "input_tokens": 1,
                "output_tokens": 1,
                "ms": 1,
                "group": "2",
                "grade": "exact",
                "reference": gold_text(r),
                "prediction": gold_text(r),
            }
            for r in rs
        ]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "fixture.zip"

            def write():
                with zipfile.ZipFile(path, "w") as z:
                    z.writestr("run.json", json.dumps(run))
                    for key in keys:
                        z.writestr(key + ".json", json.dumps(records))
                        z.writestr(key + "_reversed.json", json.dumps(records[:64]))

            write()
            self.assertEqual(heldout({"test": rs}, path)["paired"]["wins"], 0)
            records[3]["reference"] = "{}"
            write()
            with self.assertRaisesRegex(ValueError, "Target drift"):
                heldout({"test": rs}, path)
