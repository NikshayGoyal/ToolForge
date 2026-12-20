"""Public replay. Validate recorded measurements before trusting aggregates."""

import json
import math
from pathlib import Path

from .config import MAX_NEW
from .contract import unique
from .metrics import paired_report, require

ARMS = ("base", "step375")
GRADES = {"exact", "wrong_tool", "wrong_arguments", "invalid_json", "invalid_structure"}
GATES = {"accept", "structure", "unknown_tool", "unknown_key", "missing_required", "invalid_json"}


def check_record(r, index):
    require(type(r["ref"]) is int and r["ref"] == index, "Unexpected row index")
    require(type(r["component"]) is int and r["component"] >= 0, "Invalid component")
    require(all(type(r[k]) is bool for k in ("hit", "numeric", "typed", "multi", "history")),
            "Expected boolean flags")
    require(r["grade"] in GRADES and r["gate"] in GATES, "Unknown grade or gate")
    require(r["hit"] == (r["grade"] == "exact"), "Hit mismatch")
    require(not r["hit"] or (r["numeric"] and r["gate"] == "accept"), "Inconsistent exact hit")
    require(not r["numeric"] or r["grade"] in ("exact", "wrong_arguments"), "Invalid numeric hit")
    require(not r["typed"] or r["gate"] == "accept", "Typed pass on rejected call")
    require(type(r["inputs"]) is int and r["inputs"] > 0
            and type(r["tokens"]) is int and 0 <= r["tokens"] <= MAX_NEW
            and type(r["ms"]) in (int, float) and 0 < r["ms"] < math.inf,
            "Invalid telemetry")


def check_pairs(rows, n):
    a, b = (rows[k] for k in ARMS)
    require(len(a) == len(b) == n, "Incomplete pairs")
    for i, (x, y) in enumerate(zip(a, b)):
        check_record(x, i)
        check_record(y, i)
        require(all(x[k] == y[k] for k in ("component", "inputs", "multi", "history")),
                "Paired metadata mismatch")
    return {r["component"] for r in a}


def check_order(records, reverse, expected):
    subset = [x for x in records if x["multi"]][:64]
    require(len(reverse) == len(subset) == 64, "Incomplete order probe")
    pairs = []
    for x, y in zip(subset, reverse):
        require(type(y["ref"]) is int and y["ref"] == x["ref"]
                and type(y["hit"]) is bool, "Order subset mismatch")
        pairs.append((x["hit"], y["hit"]))
    actual = dict(n=len(pairs), original_exact=sum(a for a, b in pairs),
                  reversed_exact=sum(b for a, b in pairs),
                  wins=sum(b and not a for a, b in pairs),
                  losses=sum(a and not b for a, b in pairs))
    require(actual == expected, "Order drift")


def main():
    root = Path(__file__).resolve().parents[1] / "results"

    def load(name):
        return json.loads((root / name).read_text(encoding="utf8"), object_pairs_hook=unique)

    dev, test = load("paired.json"), load("heldout-pairs.json")
    results, report = load("development.json"), load("heldout.json")
    require(results["scope"] == "development" and report["scope"] == "heldout", "Scope drift")
    groups = check_pairs(dev, 402)
    require(groups.isdisjoint(check_pairs(test, 497)), "Dev/test component overlap")
    require(set(report["order"]) == set(ARMS), "Order arms mismatch")
    for arm in ARMS:
        check_order(test[arm], test[arm + "_reversed"], report["order"][arm])
    require(paired_report(dev["base"], dev["step375"]) == results["confirmation"],
            "Development score drift")
    actual = paired_report(test["base"], test["step375"])
    require(actual == {k: v for k, v in report.items() if k not in ("scope", "order")},
            "Test score drift")
    print("Verified 402 development pairs, 497 held-out pairs and 2 x 64 catalog reversals.")


if __name__ == "__main__":
    main()
