"""Diagnostic only. Never accept trailing content in the runtime validator."""

import json
import sys
from collections import Counter
from pathlib import Path

from .audit import get
from .contract import grade, unique


def probe(rows):
    result = Counter()
    for row in rows:
        text = row["prediction"].strip()
        expected = json.loads(row["reference"])
        example = {
            "calls": [{"name": expected["tool"], "arguments": expected["arguments"]}]
        }
        try:
            obj, end = json.JSONDecoder(object_pairs_hook=unique).raw_decode(text)
        except (ValueError, RecursionError):
            continue
        if not isinstance(obj, dict):
            continue
        result["object_prefix"] += 1
        if text[end:].strip():
            result["trailing_content"] += 1
        if grade(text[:end], example) == "exact":
            result["prefix_exact"] += 1
    return result


if __name__ == "__main__":
    print(
        json.dumps(
            {
                name: probe(
                    get(
                        Path(sys.argv[1]) / ("ToolForge-" + name + ".zip"),
                        "predictions",
                    )
                )
                for name in ["02-Dev", "03-Prompt", "04-Stop"]
            },
            indent=2,
        )
    )
