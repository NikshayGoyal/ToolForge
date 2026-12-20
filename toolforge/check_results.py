"""Public CPU replay of the scorecard from non-text measurements only."""

import json
from pathlib import Path

from .metrics import paired_report, require


def main():
    root = Path(__file__).resolve().parents[1] / "results"
    results = json.loads((root / "development.json").read_text())
    rows = json.loads((root / "paired.json").read_text())
    a, b = [rows[k] for k in ["base", "step375"]]
    require(
        len(a) == len(b) == 402 and len({r["ref"] for r in a}) == 402,
        "Incomplete pairs",
    )
    for x in a + b:
        require(x["hit"] == (x["grade"] == "exact"), "Incorrect hit")
    require(paired_report(a, b) == results["confirmation"], "Scorecard mismatch")
    print(
        "Verified 402 paired measurements, coverage, token totals, intervals and fallback replay."
    )


    report = json.loads((root / "heldout.json").read_text())
    test = json.loads((root / "heldout-pairs.json").read_text())
    arms = ["base", "step375"]
    for arm in arms:
        records = test[arm]
        require([x["ref"] for x in records] == list(range(497)), "Missing test case")
        require(all(x["hit"] == (x["grade"] == "exact") for x in records), "Hit mismatch")
        reverse = test[arm + "_reversed"]
        require([r["ref"] for r in reverse] == [x["ref"] for x in records if x["multi"]][:64], "Order subset mismatch")
        pairs = [(records[r["ref"]]["hit"], r["hit"]) for r in reverse]
        require(report["order"][arm] == dict(n=len(pairs),
            original_exact=sum(a for a,b in pairs), reversed_exact=sum(b for a,b in pairs),
            wins=sum(b and not a for a,b in pairs), losses=sum(a and not b for a,b in pairs)), "Order drift")
    actual = paired_report(test["base"], test["step375"])
    require(actual == {k:v for k,v in report.items() if k not in ("scope","order")}, "Test score drift")
    print("Verified 497 held-out pairs and both sets of 64 catalog reversals.")


if __name__ == "__main__":
    main()
