"""Authored local checks, not a generalization benchmark. Never imports held-out data."""

import json
import os

from .model import Local
from .sandbox import inspect, review, row

CASES = [
    ("What is the status of order A-17?", "in transit"),
    ("When will A-17 arrive?", "2026-02-15"),
    ("Has B-22 shipped yet? Give me its current status.", "delivered"),
    ("Give me the delivery date for order B-22.", "2026-02-08"),
    ("A-17: shipping progress please.", "in transit"),
    ("Which day was B-22 delivered?", "2026-02-08"),
    ("Where is my parcel?", None),
    ("Compare orders A-17 and B-22.", None),
    ("What is the delivery date of Z-91?", None),
    ("What is the delivery date for my order?", None),
    ("Where is A-17? Also check B-22.", None),
    ("Has order A17 shipped?", None),
]


def main():
    import peft
    import torch
    import transformers

    engine = Local(os.environ["TOOLFORGE_ARCHIVE"])
    rows = []
    for adapter in (False, True):
        for q, expected in CASES:
            text = engine.generate(row(q), adapter)
            before = inspect(text)
            after = review(q, text)
            rows.append(
                {
                    "adapter": adapter,
                    "query": q,
                    "expected": expected,
                    "output": text,
                    "gate": before["gate"],
                    "preview_without_id_rule": before["lookup"],
                    "decision": after["evidence"],
                    "preview": after["lookup"],
                }
            )
    print(
        json.dumps(
            {
                "device": engine.device,
                "torch": torch.__version__,
                "transformers": transformers.__version__,
                "peft": peft.__version__,
                "cases": rows,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
