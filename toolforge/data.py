"""Frozen ToolACE intake. Only parse the SHA-256 pinned source, never API inputs."""

import ast
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from .config import EXPECTED, SEED, SPLIT_HASH
from .contract import canonical


def stats(xs):
    a = sorted(xs)
    return (
        {str(k): a[math.ceil(len(a) * k / 100) - 1] for k in (50, 90, 95, 99, 100)}
        if a
        else {}
    )


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def unpack(v):
    return json.loads(v) if isinstance(v, str) else v


def check(cond, why):
    if not cond:
        raise ValueError(why)


def catalog(s):
    dec = json.JSONDecoder()
    for m in re.finditer(r"\[\s*\{", s):
        try:
            arr, _ = dec.raw_decode(s, m.start())
        except ValueError:
            continue
        if (
            isinstance(arr, list)
            and arr
            and all(
                isinstance(t, dict) and ("name" in t or "function" in t) for t in arr
            )
        ):
            return arr
    raise ValueError("catalog_unparsed")


def schema(t, *, legacy=False):
    """Modern ingestion fixes ToolACE dict without required. Legacy is for frozen data only."""
    t = t.get("function", t)
    n = t["name"]
    check(isinstance(n, str) and n.strip(), "bad_name")
    p = unpack(t.get("parameters", {}))
    check(isinstance(p, dict), "bad_schema")
    if (
        "properties" in p
        and isinstance(p["properties"], dict)
        and (
            (not legacy and p.get("type") == "dict")
            or p.get("type") == "object"
            or "required" in p
            or set(p) == {"properties"}
        )
    ):
        props = p["properties"]
        req = p.get("required", [])
    else:
        props = p
        req = [
            k
            for k, v in props.items()
            if isinstance(v, dict) and v.get("required") is True
        ]
    check(isinstance(req, list) and set(req) <= set(props), "bad_required")
    return {
        "name": n,
        "description": t.get("description", ""),
        "parameters": p,
        "keys": sorted(props),
        "required": sorted(req),
    }


def parse_calls(s, names):
    s = s.strip()
    if not s.startswith("["):
        return None
    check(len(s) < 20000 and s.endswith("]"), "bad_call_list")
    try:
        x = json.loads(s)
        if isinstance(x, list) and all(isinstance(z, dict) and "name" in z for z in x):
            return x
    except ValueError:
        pass
    # Replace only catalogued call heads at the start of a list or after a comma.
    # Scan outside string literals so names inside arguments stay unchanged.
    lookup = {f"f{i}": n for i, n in enumerate(names)}
    heads = sorted(lookup, key=lambda k: -len(lookup[k]))
    result = []
    i = 1
    while i < len(s) - 1:
        while i < len(s) - 1 and s[i].isspace():
            i += 1
        if i >= len(s) - 1:
            break
        key = next(
            (
                k
                for k in heads
                if s.startswith(lookup[k], i)
                and s[i + len(lookup[k]) :].lstrip().startswith("(")
            ),
            None,
        )
        check(key is not None, "unknown_or_unparsed_call")
        i += len(lookup[key])
        start = i
        depth = 0
        quote = None
        escaped = False
        while i < len(s) - 1:
            c = s[i]
            i += 1
            if quote:
                if escaped:
                    escaped = False
                elif c == "\\":
                    escaped = True
                elif c == quote:
                    quote = None
            elif c in ('"', "'"):
                quote = c
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
        check(depth == 0 and not quote, "bad_parentheses")
        node = ast.parse(key + s[start:i].lstrip(), mode="eval").body
        check(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == key
            and not node.args,
            "bad_arguments",
        )
        args = {}
        for kw in node.keywords:
            check(kw.arg and kw.arg not in args, "bad_keyword")
            for x in ast.walk(kw.value):
                if isinstance(x, ast.Name) and x.id in ("true", "false", "null"):
                    continue
                check(
                    not isinstance(
                        x,
                        (
                            ast.Call,
                            ast.Set,
                            ast.Tuple,
                            ast.BinOp,
                            ast.DictComp,
                            ast.ListComp,
                        ),
                    ),
                    "non_literal",
                )

            class Literals(ast.NodeTransformer):
                def visit_Name(self, node):
                    check(node.id in ("true", "false", "null"), "non_literal")
                    return ast.Constant(json.loads(node.id))

            args[kw.arg] = ast.literal_eval(Literals().visit(kw.value))
        canonical(args)
        result.append({"name": lookup[key], "arguments": args})
        while i < len(s) - 1 and s[i].isspace():
            i += 1
        if i < len(s) - 1:
            check(s[i] == ",", "bad_separator")
            i += 1
    return result


def audit_one(row, src):
    if src == "toolace":
        turns = row["conversations"]
        check(
            len(turns) >= 2
            and turns[0]["from"] == "user"
            and turns[1]["from"] == "assistant",
            "turn_order",
        )
        q = turns[0]["value"]
        tools = catalog(row["system"])
        reply = turns[1]["value"]
    else:
        q = row["query"]
        tools = unpack(row["tools"])
        reply = row["answers"]
    check(isinstance(q, str) and q.strip(), "empty_query")
    check(isinstance(tools, list) and tools, "no_catalog")
    ts = [schema(t, legacy=True) for t in tools]
    by = {t["name"]: t for t in ts}
    check(len(by) == len(ts), "duplicate_tool")
    calls = parse_calls(reply, list(by)) if src == "toolace" else unpack(reply)
    if calls is None or calls == []:
        hint = (
            "clarify_candidate"
            if re.search(
                r"\?|clarif|provide|specify|missing", str(reply), re.IGNORECASE
            )
            else "other_noncall"
        )
        return q, ts, [], hint
    check(isinstance(calls, list), "bad_calls")
    clean = []
    for c in calls:
        n = c["name"]
        args = unpack(c["arguments"])
        check(n in by, "unknown_tool")
        check(isinstance(args, dict), "bad_arguments")
        check(set(args) <= set(by[n]["keys"]), "unknown_parameter")
        check(set(by[n]["required"]) <= set(args), "missing_required_in_label")
        clean.append({"name": n, "arguments": args})
    canonical(clean)
    return q, ts, clean, "single_call" if len(clean) == 1 else "multiple_calls"


def norm(x):
    return " ".join(x.casefold().split())


def collect(path):
    SOURCES = ["toolace"]
    seen = set()
    allrows = []
    summary = {}
    review = []
    freq = Counter()
    for src in SOURCES:
        raw_file = Path(path).read_bytes()
        if hashlib.sha256(raw_file).hexdigest() != EXPECTED:
            raise ValueError("Dataset SHA mismatch")
        raw = json.loads(raw_file)
        meta = EXPECTED
        counts = Counter()
        sizes = []
        argcounts = []
        questions = Counter()
        schemas = Counter()
        for i, row in enumerate(raw):
            ref = f"{src}:{i}"
            try:
                q, ts, calls, kind = audit_one(row, src)
                names = sorted(norm(t["name"]) for t in ts)
                qid = sha(norm(q))
                sig = sha(canonical([qid, sorted(ts, key=lambda t: t["name"]), calls]))
                for t in ts:
                    schemas[sha(canonical(t))] += 1
            except (
                KeyError,
                IndexError,
                TypeError,
                AttributeError,
                SyntaxError,
                ValueError,
                RecursionError,
                OverflowError,
            ) as e:
                reason = (
                    str(e)
                    if type(e) is ValueError and re.fullmatch("[a-z_]{2,45}", str(e))
                    else type(e).__name__
                )
                counts["reject:" + reason] += 1
                review.append([ref, reason])
                continue
            counts[kind] += 1
            sizes.append(len(ts))
            questions[qid] += 1
            if kind != "single_call":
                review.append([ref, kind])
                continue
            argcounts.append(len(calls[0]["arguments"]))
            freq[(src, calls[0]["name"])] += 1
            if sig in seen:
                counts["duplicate_single"] += 1
                continue
            seen.add(sig)
            allrows.append(
                {
                    "ref": ref,
                    "qid": qid,
                    "names": names,
                    "target": norm(calls[0]["name"]),
                    "q": q,
                    "tools": ts,
                    "calls": calls,
                }
            )
        summary[src] = {
            "source": meta,
            "total": len(raw),
            "counts": dict(counts),
            "tools_per_record": stats(sizes),
            "arguments_per_single_call": stats(argcounts),
            "unique_schemas": len(schemas),
            "repeated_catalog_entries": sum(schemas.values()) - len(schemas),
            "repeated_queries": sum(questions.values()) - len(questions),
        }
        del raw
    return allrows, summary, review, freq


def family(name):
    return re.split(r"[./]", name, maxsplit=1)[0] or name


def partition(rs):
    # Union all rows sharing any normalized tool family or question.
    parent = list(range(len(rs)))
    owner = {}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, r in enumerate(rs):
        for key in ["q:" + r["qid"]] + ["f:" + family(n) for n in r["names"]]:
            j = owner.setdefault(key, i)
            parent[find(i)] = find(j)
    groups = defaultdict(list)
    for i, r in enumerate(rs):
        groups[find(i)].append(r)
    pools = {p: [] for p in ["train", "dev", "test"]}
    ratios = {"train": 0.8, "dev": 0.1, "test": 0.1}
    for group in sorted(
        groups.values(), key=lambda g: (-len(g), sha(str(SEED) + g[0]["ref"]))
    ):
        dest = max(
            pools,
            key=lambda p: (
                (ratios[p] * len(rs) - len(pools[p])) >= len(group),
                1 - len(pools[p]) / (ratios[p] * len(rs)),
                ratios[p] * len(rs) - len(pools[p]),
            ),
        )
        pools[dest].extend(group)
    for key, members in groups.items():
        for row in members:
            row["component"] = key
    skip = {}
    for a, b in combinations(pools, 2):
        check({r["qid"] for r in pools[a]}.isdisjoint(r["qid"] for r in pools[b]),
              "Question overlap")
        check({family(n) for r in pools[a] for n in r["names"]}.isdisjoint(
            family(n) for r in pools[b] for n in r["names"]
        ), "Tool family overlap")
    check(sum(map(len, pools.values())) + len(skip) == len(rs), "Partition size drift")
    return pools


def rebuild(path):
    rows, summary, _, _ = collect(path)
    pools = partition(rows)
    if (
        sha(canonical({k: sorted(r["ref"] for r in v) for k, v in pools.items()}))
        != SPLIT_HASH
    ):
        raise ValueError("Split drift")
    return pools, summary
