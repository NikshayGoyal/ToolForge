"""Download only the public ToolACE snapshot. Fail closed on dataset drift."""

import hashlib
import urllib.request
from pathlib import Path

from .config import EXPECTED, REVISION


def main():
    p = Path("private/data.json")
    p.parent.mkdir(exist_ok=True)
    if p.exists():
        content = p.read_bytes()
    else:
        with urllib.request.urlopen(
            "https://huggingface.co/datasets/Team-ACE/ToolACE/resolve/"
            + REVISION
            + "/data.json",
            timeout=120,
        ) as response:
            content = response.read(50_000_000)
    if hashlib.sha256(content).hexdigest() != EXPECTED:
        raise ValueError("ToolACE snapshot does not match. Existing files left intact.")
    if not p.exists():
        p.write_bytes(content)
    print("Verified", p)


if __name__ == "__main__":
    main()
