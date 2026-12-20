"""CPU-only replay of the original development artifacts or a separate heldout report."""

import argparse
import hashlib
import json
import math
import random
import zipfile
from collections import Counter
from pathlib import Path

from .config import EXPECTED, MODEL, PIN, SPLIT_HASH, SYSTEM, WEIGHTS
from .contract import unique
from .data import rebuild, sha
from .metrics import compare, paired_report, replay, require, score, summary
from .validation import issues


def read(path, name):
    with zipfile.ZipFile(path) as z:
        require(
            z.namelist().count(name) == 1 and z.getinfo(name).file_size < 100_000_000,
            "Archive entry invalid",
        )
        return z.read(name)


def get(path, name):
    return json.loads(read(path, name + ".json"), object_pairs_hook=unique)


def verify(run):
    require(
        run["status"] == "complete"
        and run["model"] == MODEL
        and run["revision"] == PIN
        and run["source_sha"] == EXPECTED
        and run["adapter"] == WEIGHTS
        and run["max_new_tokens"] == 256
        and run["prompt"] == SYSTEM,
        "Wrong or incomplete configuration",
    )


def heldout(pools, path, measurements=None):
    run = get(path, "run")
    verify(run)
    rows = sorted(pools["test"], key=lambda r: sha("tf13:" + r["ref"]))
    stress = [r for r in rows if len(r["tools"]) > 1][:64]
    require(
        run["scope"] == "heldout"
        and run["split_hash"] == SPLIT_HASH
        and len(rows) == 497
        and len(stress) == 64,
        "Test protocol drift",
    )
    require(
        run["ids"] == [r["ref"] for r in rows]
        and run["order_ids"] == [r["ref"] for r in stress],
        "Manifest mismatch",
    )
    main = []
    tokens = None
    order = {}
    records = {}
    for k in ["base", "step375"]:
        x = get(path, k)
        y = get(path, k + "_reversed")
        if main:
            require(tokens == [p["input_tokens"] for p in x], "Prompt lengths differ")
        tokens = [p["input_tokens"] for p in x]
        main.append(score(x, rows))
        lookup = {p["ref"]: p for p in main[-1]}
        orig = [lookup[r["ref"]] for r in stress]
        rev = score(y, stress, False)
        if measurements:
            records[k] = [dict(x, ref=i) for i, x in enumerate(main[-1])]
            positions = {x["ref"]: i for i, x in enumerate(main[-1])}
            records[k + "_reversed"] = [
                {"ref": positions[x["ref"]], "hit": x["hit"]} for x in rev
            ]
        delta = compare(orig, rev, 0)
        order[k] = {
            "n": len(rev),
            "original_exact": summary(orig)["grades"].get("exact", 0),
            "reversed_exact": summary(rev)["grades"].get("exact", 0),
            "wins": delta["wins"],
            "losses": delta["losses"],
        }
        require(order[k] == run["order"][k], "Order metrics mismatch")
        sm = summary(main[-1])
        require(
            sm["v1_counts"] == run["gate"][k]["counts"]
            and sm["grades"] == run["paired"][k]["errors"],
            "Summary mismatch",
        )
    report = paired_report(*main)
    for key in ["wins", "losses", "delta_pp"]:
        require(report["paired"][key] == run["paired"][key], "Pair summary mismatch")
    if measurements:
        measurements.write_text(json.dumps(records, separators=(",", ":")), encoding="utf8")
    return dict(scope="heldout", order=order, **report)


def development(pools, source, root, measurements=None):
    def art(i):
        files = list(root.glob(f"ToolForge-{i}-*.zip"))
        require(len(files) == 1, "Expected one archive for " + i)
        return files[0]

    report = {"scope": "development", "source": source}
    report["artifacts"] = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.glob("ToolForge-*.zip"))
        if p.name.split("-")[1]
        in [
            "01",
            "02",
            "03",
            "04",
            "05",
            "05b",
            "06",
            "07",
            "08",
            "09",
            "10",
            "11",
            "12",
        ]
    }
    splits = get(art("04"), "split_ids")
    require(
        all(splits[k] == [r["ref"] for r in v] for k, v in pools.items()),
        "Split mismatch",
    )
    report["splits"] = {}
    for name, rs in pools.items():
        groups = Counter(r["component"] for r in rs)
        report["splits"][name] = {
            "rows": len(rs),
            "components": len(groups),
            "largest": max(groups.values()),
            "one_tool": sum(len(r["tools"]) == 1 for r in rs),
        }
    require(get(art("01"), "split_ids") == splits, "01 vs 04 split drift")
    manifest = get(art("06"), "train_manifest")
    require([x["ref"] for x in manifest] == splits["train"], "Manifest mismatch")
    train = get(art("07"), "run")
    require(
        train["status"] == "complete"
        and train["revision"] == PIN
        and train["data_sha256"] == EXPECTED
        and train["system"] == SYSTEM,
        "Training config drift",
    )
    ids = [
        r["ref"] for r in manifest if r["tokens"] <= 1024 and r["ref"] != "toolace:1576"
    ]
    random.Random(42).shuffle(ids)
    require(ids == get(art("07"), "train_ids") and len(ids) == 3917, "Train ID drift")
    for key, fp in WEIGHTS.items():
        require(
            hashlib.sha256(read(art("07"), "snapshot-375/" + key)).hexdigest() == fp,
            "Adapter mismatch",
        )
    steps = list(map(json.loads, read(art("07"), "steps.jsonl").splitlines()))
    require(
        len(steps) == 490
        and sum(r["n"] for r in steps) == len(ids)
        and all(
            r["step"] == i
            and math.isfinite(r["loss"] + r["grad_norm"])
            and r["grad_norm"] > 0
            for i, r in enumerate(steps, 1)
        ),
        "Bad steps",
    )
    probe = get(art("05b"), "probe")
    require(
        probe["status"] == "complete"
        and len(probe["steps"]) == 8
        and get(art("05"), "probe")["status"] == "failed",
        "Unexpected probe",
    )
    report["training"] = dict(
        trainable=probe["trainable"],
        total=probe["total"],
        zero_lr_steps=sum(r["lr"] == 0 for r in steps),
        seen_by_375=sum(r["n"] for r in steps[:375]),
        **{
            k: train[k]
            for k in [
                "seconds",
                "updates",
                "train_rows",
                "peak_allocated_GiB",
                "peak_reserved_GiB",
            ]
        },
    )
    dev = {x["ref"]: x for x in pools["dev"]}
    rng = random.Random(42)
    pilot = []
    for n in (1, 2, 3):
        pilot.extend(
            rng.sample(
                sorted(
                    [x for x in dev.values() if min(len(x["tools"]), 3) == n],
                    key=lambda x: x["ref"],
                ),
                32,
            )
        )
    rng.shuffle(pilot)
    rest = sorted(
        [r for r in dev.values() if r["ref"] not in {x["ref"] for x in pilot}],
        key=lambda x: x["ref"],
    )
    random.Random(42).shuffle(rest)
    require(len(rest) == 402, "Bad partition")
    variants = {
        k: score(get(art(k), "predictions"), pilot) for k in ["02", "03", "04", "08"]
    }
    for k in ("125", "250", "375"):
        variants[k] = score(get(art("09"), k)["predictions"], pilot)
    report["pilot"] = {
        k: dict(**summary(v), vs04=compare(variants["04"], v, 0))
        for k, v in variants.items()
    }
    report["pilot"]["03"]["vs02"] = compare(variants["02"], variants["03"])
    report["pilot"]["04"]["vs03"] = compare(variants["03"], variants["04"])
    dev_run = get(art("10"), "run")
    verify(dev_run)
    require(dev_run["ids"] == [r["ref"] for r in rest], "Development manifest mismatch")
    a, b = [score(get(art("10"), k), rest) for k in ("base", "step375")]
    require(all(x["inputs"] == y["inputs"] for x, y in zip(a, b)), "Prompt lengths differ")
    report["confirmation"] = paired_report(a, b)
    if measurements:
        records = {
            k: [{**x, "ref": i} for i, x in enumerate(rows)]
            for k, rows in [("base", a), ("step375", b)]
        }
        measurements.write_text(
            json.dumps(records, separators=(",", ":")), encoding="utf8"
        )
    report["pilot_route"] = replay(variants["04"], variants["375"])
    report["typed_route"] = replay(a, b, True)
    q = get(art("11"), "review")
    require(
        {x["ref"] for x in q}
        == {x["ref"] for x, y in zip(a, b) if not (x["hit"] and y["hit"])},
        "Review set mismatch",
    )
    g = score(get(art("12"), "grounded"), rest)
    report["prompt_trial"] = {"summary": summary(g), "paired": compare(b, g, 0)}
    for k, v in [("original", b), ("candidate", g)]:
        require(
            summary(v)["v1_counts"] == get(art("12"), "run")["gate"][k]["counts"],
            "Gate drift",
        )
    for name, rows in [("train", pools["train"]), ("dev", pools["dev"])]:
        flags = Counter()
        flags["catalog_all_misread"] = sum(
            "properties" in t["parameters"]
            and set(t["keys"]) != set(t["parameters"]["properties"])
            for r in rows
            for t in r["tools"]
        )
        for r in rows:
            call = r["calls"][0]
            t = next(t for t in r["tools"] if t["name"] == call["name"])
            tags = issues(call["arguments"], t["parameters"])
            if tags:
                flags["any"] += 1
            flags.update({x.split()[-1] for x in tags})
            if "properties" in t["parameters"] and set(t["keys"]) != set(
                t["parameters"]["properties"]
            ):
                flags["catalog_misread"] += 1
        report["splits"][name]["reference_warnings"] = dict(flags)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument(
        "artifacts",
        type=Path,
        help="Private ZIP directory, or Notebook 13 ZIP with --heldout",
    )
    p.add_argument("--heldout", action="store_true")
    p.add_argument(
        "--measurements",
        type=Path,
        help="Export non-text measurements for the selected run",
    )
    args = p.parse_args()
    pools, meta = rebuild(args.data)
    result = (
        heldout(pools, args.artifacts, args.measurements)
        if args.heldout
        else development(pools, meta, args.artifacts, args.measurements)
    )
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
