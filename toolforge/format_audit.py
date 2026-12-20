"""Descriptive post-hoc analysis of output length. Excludes invalid JSON pairs."""

import json
import sys
import zipfile
from pathlib import Path

from .contract import canonical, unique
from .token_audit import TokenView


def analyze(tokenizer, archive):
    with zipfile.ZipFile(archive) as z:
        a, b = [json.loads(z.read(n + ".json")) for n in ("base", "step375")]
    totals = {}
    if len(a) != len(b) or len(a) != 402:
        raise ValueError("Expected 402 rows")
    for x, y in zip(a, b):
        if x["ref"] != y["ref"] or x["reference"] != y["reference"]:
            raise ValueError("Unpaired records")
        try:
            values = [
                canonical(json.loads(z["prediction"], object_pairs_hook=unique))
                for z in (x, y)
            ]
        except ValueError:
            continue
        for tag, include in [
            ("both_parse", True),
            ("same_canonical_json", values[0] == values[1]),
            ("both_exact", x["grade"] == y["grade"] == "exact"),
        ]:
            if not include:
                continue
            d = totals.setdefault(tag, {"n": 0, "logged": [0, 0], "canonical": [0, 0]})
            d["n"] += 1
            for i, z in enumerate((x, y)):
                d["logged"][i] += z["output_tokens"]
                d["canonical"][i] += len(tokenizer.ids(values[i]))
    return totals


if __name__ == "__main__":
    print(json.dumps(analyze(TokenView(Path(sys.argv[1])), sys.argv[2]), indent=2))
