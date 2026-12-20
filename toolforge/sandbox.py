"""Two read-only pure lookups over synthetic in-memory data. No dynamic dispatch."""

import json
import re

from .data import schema
from .routing import propose
from .validation import inspect_call

ORDERS = {"A-17": ("in transit", "2026-02-15"), "B-22": ("delivered", "2026-02-08")}


def tool(name, description):
    return schema(
        {
            "name": name,
            "description": description,
            "parameters": {
                "type": "dict",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "Exact order ID including the hyphen",
                    }
                },
                "required": ["order_id"],
            },
        }
    )


TOOLS = [
    tool("order_status", "Return the current shipping status of an order"),
    tool("delivery_date", "Return the expected or actual delivery date of an order"),
]


def call(name, oid):
    return json.dumps({"action": "call", "tool": name, "arguments": {"order_id": oid}})


CASES = [
    ("Valid lookup", "Where is order A-17?", call("order_status", "A-17")),
    (
        "Unknown field",
        "When will A-17 arrive?",
        '{"action":"call","tool":"delivery_date","arguments":{"id":"A-17"}}',
    ),
    ("Wrong value", "Where is order A-17?", call("order_status", "B-22")),
    ("Wrong intent", "When will A-17 arrive?", call("order_status", "A-17")),
    ("Missing ID", "When does my order arrive?", call("delivery_date", "B-22")),
    (
        "Invalid type",
        "What is the status of B-22?",
        '{"action":"call","tool":"order_status","arguments":{"order_id":22}}',
    ),
    (
        "Duplicate key",
        "Where is order A-17?",
        '{"action":"call","tool":"order_status","arguments":{"order_id":"A-17","order_id":"B-22"}}',
    ),
]


def row(query):
    return {"q": query, "tools": TOOLS}


def inspect(text, query=None):
    reason, warnings = inspect_call(text, row(""))
    result = {"gate": reason, "issues": warnings, "lookup": None}
    if query is not None:
        result["evidence"] = evidence(query, text, result)
        if result["evidence"] != "id_matches":
            return result
    if reason != "accept" or warnings:
        return result
    obj = json.loads(text)
    oid = obj["arguments"]["order_id"]
    if oid in ORDERS:
        result["lookup"] = ORDERS[oid][0 if obj["tool"] == "order_status" else 1]
    return result


def predict(query, backend, retry=False):
    r = row(query)
    history = []

    def one(adapter):
        text = backend.generate(r, adapter)
        history.append(text)
        return text

    selected, checks = propose(
        r, lambda: one(True), (lambda: one(False)) if retry else None
    )
    text = selected or history[-1]
    return dict(text=text, attempts=checks, **review(query, text))


def review(query, text):
    return inspect(text, query)


def evidence(query, text, result):
    """A deliberately narrow domain rule. Refuse ambiguous IDs even on valid JSON."""
    # Treat a second ID-like token conservatively, even if malformed.
    # Never repair a candidate into an authorized identifier.
    ids = set(re.findall(r"(?<![\w-])[A-Za-z](?:\s*[-–—]\s*)?[0-9]{2}(?![\w-])", query))
    if result["gate"] != "accept" or result["issues"]:
        return "invalid_call"
    if len(ids) != 1 or not re.fullmatch(r"[A-Z]-[0-9]{2}", next(iter(ids))):
        return "need_one_explicit_id"
    oid = json.loads(text)["arguments"]["order_id"]
    if oid not in ids:
        return "different_id"
    if oid not in ORDERS:
        return "unknown_record"
    return "id_matches"
