"""Post-hoc sensitivity checks on saved pairs. No model selection or new labels."""

import json
from collections import Counter
from pathlib import Path

from .check_results import ARMS, check_pairs
from .metrics import compare, percentile


def analyze(data):
    check_pairs(data, 497)
    a, b = (data[k] for k in ARMS)
    report = {}
    for label, include, success in (
        ("one_tool", lambda r: not r["multi"], lambda r: r["hit"]),
        ("multiple_tools", lambda r: r["multi"], lambda r: r["hit"]),
        ("numeric", lambda r: True, lambda r: r["numeric"]),
        ("structured_right_tool", lambda r: True,
         lambda r: r["grade"] in ("exact", "wrong_arguments")),
    ):
        x, y = [[dict(r, hit=success(r)) for r in arm if include(r)] for arm in (a, b)]
        stats = compare(x, y)
        report[label] = {
            "n": len(x),
            "hits": [sum(r["hit"] for r in arm) for arm in (x, y)],
            "delta_pp": stats["delta_pp"],
            "grouped_ci_pp": stats["delta_ci_pp"],
        }
    report["p99_ms"] = [percentile([r["ms"] for r in arm], 0.99) for arm in (a, b)]
    report["transitions"] = dict(Counter(
        f"{x['grade']} -> {y['grade']}" for x, y in zip(a, b)
    ))
    return report


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "results" / "heldout-pairs.json"
    print(json.dumps(analyze(json.loads(path.read_text(encoding="utf8"))), indent=2))
