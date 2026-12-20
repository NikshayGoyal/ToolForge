"""Private CPU replay against the public, frozen release. Never exports prompts."""

import argparse
import hashlib
import json
import tempfile
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from .audit import development, get, heldout
from .contract import canonical, unique
from .data import norm, rebuild
from .metrics import require
from .prefix import probe
from .validation import equal

HELDOUT_SHA = "38f86e549b35f503c802bba837e38c935adcc0eb87a2618866c174e9f09b85d5"
RESULTS = Path(__file__).resolve().parents[1] / "results"


def read_json(path):
    return json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)


def verify_digest(path, expected):
    with path.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == expected,
                f"Archive drift: {path.name}")


def argument_errors(rows):
    counts = Counter()
    for row in rows:
        if row["grade"] != "wrong_arguments":
            continue
        x, y = [json.loads(row[k])["arguments"] for k in ("prediction", "reference")]
        if equal(x, y):
            counts["numeric_only"] += 1
        elif x.keys() == y.keys():
            counts["values"] += 1
        elif x.keys() > y.keys():
            counts["extra_keys"] += 1
        elif x.keys() < y.keys():
            counts["missing_keys"] += 1
        else:
            counts["both"] += 1
    return dict(counts)


def nearest_questions(train, test):
    """Maximum character 5-gram Jaccard against training for each test query."""
    def grams(row):
        question = norm(row["q"])
        return {question[i:i + 5] for i in range(len(question) - 4)}

    index = defaultdict(list)
    sizes = []
    for i, row in enumerate(train):
        words = grams(row)
        sizes.append(len(words))
        for word in words:
            index[word].append(i)
    for row in test:
        words = grams(row)
        common = Counter(i for word in words for i in index[word])
        yield max((n / (sizes[i] + len(words) - n) for i, n in common.items()), default=0.0)


def overlap(pools):
    """Exact fingerprints only. A zero count cannot establish semantic independence."""
    fingerprints = {}
    for name, rows in pools.items():
        questions = {"".join(c for c in r["q"].casefold() if c.isalnum()) for r in rows}
        schemas = {canonical([t["description"], t["parameters"]])
                   for r in rows for t in r["tools"] if t["name"] == r["calls"][0]["name"]}
        fingerprints[name] = questions, schemas
    for left, right in combinations(fingerprints, 2):
        matches = [len(x & y) for x, y in zip(fingerprints[left], fingerprints[right])]
        print(left, right, "shared compact questions and target descriptions+parameters", matches)


def verify(data, archives, test_zip):
    dev = read_json(RESULTS / "development.json")
    for name, digest in dev["artifacts"].items():
        require(Path(name).name == name, "Unexpected archive path")
        verify_digest(archives / name, digest)
    verify_digest(test_zip, HELDOUT_SHA)
    pools, source = rebuild(data)
    with tempfile.TemporaryDirectory() as temp:
        pairs = Path(temp) / "dev.json"
        test_pairs = Path(temp) / "test.json"
        require(development(pools, source, archives, pairs) == dev, "Development report drift")
        require(read_json(pairs) == read_json(RESULTS / "paired.json"), "Development row drift")
        require(heldout(pools, test_zip, test_pairs) == read_json(RESULTS / "heldout.json"),
                "Held-out report drift")
        require(read_json(test_pairs) == read_json(RESULTS / "heldout-pairs.json"),
                "Held-out row drift")
    for label, expected in read_json(RESULTS / "prefix.json").items():
        rows = get(archives / f"ToolForge-{label}.zip", "predictions")
        require(dict(probe(rows)) == expected, "Prefix diagnostic drift")
    overlap(pools)
    nearest = list(nearest_questions(pools["train"], pools["test"]))
    print("Maximum test/train query Jaccard", round(max(nearest), 4),
          "test rows >= 0.60", sum(v >= 0.60 for v in nearest))
    for arm in ("base", "step375"):
        print(arm, argument_errors(get(test_zip, arm)))
    print("Verified private archive digests, both reports and all redacted prediction rows.")
    print("Regraded 1,878 development and 1,122 held-out generations, including reversals.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("archives", type=Path)
    parser.add_argument("test_zip", type=Path)
    args = parser.parse_args()
    verify(args.data, args.archives, args.test_zip)
