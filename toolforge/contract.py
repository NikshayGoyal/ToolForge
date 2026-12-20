"""Frozen strict scorer and V1 gate. Nothing here invokes tools."""

import json

from .config import SYSTEM


def canonical(x):
    return json.dumps(
        x, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


def prompt(r, tok):
    catalog_data = [
        {k: t[k] for k in ("name", "description", "parameters")} for t in r["tools"]
    ]
    return tok.apply_chat_template(
        [
            {"role": "system", "content": SYSTEM + canonical(catalog_data)},
            {"role": "user", "content": r["q"]},
        ],
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate key")
    return dict(pairs)


def grade(text, r):
    gold = r["calls"][0]
    try:
        obj = json.loads(text, object_pairs_hook=unique)
        canonical(obj)
    except (ValueError, TypeError, RecursionError):
        return "invalid_json"
    if not (
        isinstance(obj, dict)
        and set(obj) == {"action", "tool", "arguments"}
        and obj["action"] == "call"
        and isinstance(obj["tool"], str)
        and isinstance(obj["arguments"], dict)
    ):
        return "invalid_structure"
    if obj["tool"] != gold["name"]:
        return "wrong_tool"
    if canonical(obj["arguments"]) != canonical(gold["arguments"]):
        return "wrong_arguments"
    return "exact"


def gold_text(r):
    g = r["calls"][0]
    return canonical({"action": "call", "tool": g["name"], "arguments": g["arguments"]})


def gate(text, r):
    try:
        obj = json.loads(text, object_pairs_hook=unique)
        canonical(obj)
    except (ValueError, TypeError, RecursionError):
        return "invalid_json"
    if (
        not isinstance(obj, dict)
        or set(obj) != {"tool", "action", "arguments"}
        or obj["action"] != "call"
        or not isinstance(obj["arguments"], dict)
    ):
        return "structure"
    tool = next((t for t in r["tools"] if t["name"] == obj["tool"]), None)
    if tool is None:
        return "unknown_tool"
    args = set(obj["arguments"])
    if args - set(tool["keys"]):
        return "unknown_key"
    if set(tool["required"]) - args:
        return "missing_required"
    return "accept"


def complete_object(text):
    if not text.strip().endswith("}"):
        return False
    try:
        return isinstance(json.loads(text, object_pairs_hook=unique), dict)
    except (ValueError, RecursionError):
        return False
