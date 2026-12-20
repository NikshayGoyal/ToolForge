"""Re-score from raw outputs. Uncertainty resamples connected components."""

import json
import math
import random
from collections import Counter, defaultdict

from .config import MAX_NEW
from .contract import gold_text, grade
from .validation import equal, inspect_call


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def score(predictions, rows, reference=True):
    require(len(rows) == len(predictions) > 0, "Missing or extra predictions")
    seen = set()
    result = []
    for p, r in zip(predictions, rows):
        require(
            p["ref"] == r["ref"] and p["ref"] not in seen, "Duplicate or misaligned IDs"
        )
        seen.add(p["ref"])
        category = grade(p["prediction"], r)
        require(category == p["grade"], "Grade mismatch")
        if reference:
            require(p["reference"] == gold_text(r), "Target drift")
            require(
                p["group"] == ("1", "2", "3+")[min(len(r["tools"]), 3) - 1],
                "Catalog drift",
            )
        require(
            type(p["output_tokens"]) is int
            and 0 <= p["output_tokens"] <= MAX_NEW
            and (not reference or (type(p.get("input_tokens")) is int and p["input_tokens"] > 0))
            and ("at_cap" not in p or p["at_cap"] is (p["output_tokens"] == MAX_NEW))
            and type(p["ms"]) in (int, float)
            and 0 < p["ms"] < math.inf,
            "Bad telemetry",
        )
        status, issues = inspect_call(p["prediction"], r)
        hits = category == "exact"
        require(not hits or status == "accept", "Exact match blocked by frozen gate")
        result.append(
            {
                "ref": p["ref"],
                "component": r["component"],
                "grade": category,
                "hit": hits,
                "numeric": hits
                or (
                    category == "wrong_arguments"
                    and equal(json.loads(p["prediction"]), json.loads(gold_text(r)))
                ),
                "gate": status,
                "typed": status == "accept" and not issues,
                "tokens": p["output_tokens"],
                "inputs": p.get("input_tokens", 0),
                "ms": p["ms"],
                "multi": len(r["tools"]) > 1,
                "history": "Role definition:" in r["q"],
            }
        )
    return result


def percentile(values, q):
    return sorted(values)[math.ceil(q * len(values)) - 1]


def summary(xs):
    grades = Counter(x["grade"] for x in xs)
    gates = {}
    for v in ("gate", "typed"):
        ok = [x for x in xs if (x["gate"] == "accept" if v == "gate" else x["typed"])]
        gates[v] = {
            "accepted": len(ok),
            "accepted_exact": sum(x["hit"] for x in ok),
            "blocked_exact": grades["exact"] - sum(x["hit"] for x in ok),
        }
    return dict(
        n=len(xs),
        grades=dict(grades),
        numeric_hits=sum(x["numeric"] for x in xs),
        input_tokens=sum(x["inputs"] for x in xs),
        tool_hits=grades["wrong_arguments"] + grades["exact"],
        output_tokens=sum(x["tokens"] for x in xs),
        ms=[percentile([x["ms"] for x in xs], q) for q in (0.5, 0.95)],
        v1_counts=dict(Counter(x["gate"] for x in xs)),
        **gates,
    )


def compare(a, b, reps=5000):
    require([x["ref"] for x in a] == [x["ref"] for x in b] and a, "Misaligned pairs")
    diffs = [y["hit"] - x["hit"] for x, y in zip(a, b)]
    w, losses = diffs.count(1), diffs.count(-1)
    p = min(
        1.0,
        2
        * sum(math.comb(w + losses, k) for k in range(min(w, losses) + 1))
        / 2 ** (w + losses),
    )
    out = {
        "wins": w,
        "losses": losses,
        "delta_pp": 100 * (w - losses) / len(a),
        "p_exact": p,
    }
    if not reps:
        return out
    groups = defaultdict(lambda: [0, 0, 0, 0])
    for x, y, d in zip(a, b, diffs):
        g = groups[x["component"]]
        g[0] += d
        g[1] += 1
        g[2] += x["tokens"]
        g[3] += y["tokens"]
    rng = random.Random(42)
    clusters = list(groups.values())
    deltas = []
    savings = []
    for _ in range(reps):
        d, n, u, v = map(sum, zip(*rng.choices(clusters, k=len(clusters))))
        deltas.append(100 * d / n)
        if u:
            savings.append(100 * (1 - v / u))
    out.update(
        components=len(groups),
        draws=reps,
        delta_ci_pp=[percentile(deltas, q) for q in (0.025, 0.975)],
        output_saving_ci_pct=[percentile(savings, q) for q in (0.025, 0.975)]
        if savings
        else None,
    )
    return out


def paired_report(a, b):
    out = {
        "secondary_fallback": replay(a, b),
        "base": summary(a),
        "step375": summary(b),
        "paired": compare(a, b),
    }
    for k in ["multi", "history"]:
        for val in [True, False]:
            x, y = [[r for r in data if r[k] == val] for data in (a, b)]
            if x:
                out[f"{k}_{val}"] = {
                    "base": summary(x),
                    "step375": summary(y),
                    "paired": compare(x, y, 0),
                }
    return out


def replay(a, b, typed=False):
    """Offline policy. Both candidates must already be scored and aligned."""
    require([x["ref"] for x in a] == [x["ref"] for x in b] and a, "Misaligned pairs")

    def accepts(x):
        return x["typed"] if typed else x["gate"] == "accept"

    routed = []
    for base, adapter in zip(a, b):
        fallback = not accepts(adapter)
        choice = base if fallback else adapter
        routed.append(
            {
                "ref": choice["ref"],
                "component": choice["component"],
                "fallback": fallback,
                "hit": accepts(choice) and choice["hit"],
                "accepted": accepts(choice),
                "tokens": adapter["tokens"] + int(fallback) * base["tokens"],
                "inputs": adapter["inputs"] + int(fallback) * base["inputs"],
                "ms": adapter["ms"] + int(fallback) * base["ms"],
            }
        )
    return {
        k: sum(x[k] for x in routed)
        for k in ("accepted", "hit", "fallback", "tokens", "inputs")
    } | {
        "versus_base": compare(a, routed),
        "modeled_ms": [percentile([x["ms"] for x in routed], q) for q in (0.5, 0.95)],
    }
