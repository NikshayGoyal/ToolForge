"""Diagnostics for ToolACE's schema dialect. No implicit coercion or execution."""

import json

from .contract import gate, unique
from .data import schema


def equal(x, y):
    """Numeric sensitivity check only. Never collapse booleans into numbers."""
    if type(x) in (float, int) and type(y) in (float, int):
        return x == y
    if type(x) is not type(y):
        return False
    if isinstance(x, list):
        return len(x) == len(y) and all(equal(i, j) for i, j in zip(x, y))
    if isinstance(x, dict):
        return x.keys() == y.keys() and all(equal(x[k], y[k]) for k in x)
    return x == y


def matches(x, t):
    if t in ("integer", "int"):
        return type(x) is int or (type(x) is float and x.is_integer())
    if t in ("number", "float"):
        return type(x) in (int, float)
    classes = {
        "string": str,
        "boolean": bool,
        "array": list,
        "object": dict,
        "dict": dict,
        "null": type(None),
    }
    return t in classes and type(x) is classes[t]


def issues(x, s, path="$", depth=0):
    if depth > 24 or not isinstance(s, dict):
        return [path + " unsupported"]
    types = s.get("type")
    if types and not any(
        matches(x, t) for t in (types if isinstance(types, list) else [types])
    ):
        return [path + " type"]
    errors = []
    if isinstance(s.get("enum"), list) and not any(equal(x, t) for t in s["enum"]):
        errors.append(path + " enum")
    if isinstance(x, dict):
        props = s.get("properties", {})
        required = s.get("required", [])
        if not isinstance(props, dict) or not isinstance(required, list):
            return [path + " unsupported"]
        for k in required:
            if k not in x:
                errors.append(f"{path}.{k} required")
        for k, v in x.items():
            if k in props:
                errors.extend(issues(v, props[k], f"{path}.{k}", depth + 1))
            elif s.get("additionalProperties") is False:
                errors.append(f"{path}.{k} extra")
    if isinstance(x, list) and "items" in s:
        for i, v in enumerate(x):
            errors.extend(issues(v, s["items"], f"{path}[{i}]", depth + 1))
    if type(x) in (float, int):
        for k, fn in [("minimum", lambda a, b: a < b), ("maximum", lambda a, b: a > b)]:
            if type(s.get(k)) in (float, int) and fn(x, s[k]):
                errors.append(path + " " + k)
    return errors


def inspect_call(text, r):
    reason = gate(text, r)
    if reason != "accept":
        return reason, []
    obj = json.loads(text, object_pairs_hook=unique)
    spec = next(t for t in r["tools"] if t["name"] == obj["tool"])
    if set(obj["arguments"]) - set(schema(spec)["keys"]):
        return reason, ["$ unknown key after normalization"]
    return reason, issues(obj["arguments"], spec["parameters"])
