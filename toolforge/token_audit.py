"""Optional independent training-mask and token-length reconstruction, no model weights."""

import hashlib
import json
import sys
import zipfile
from pathlib import Path

from jinja2.sandbox import ImmutableSandboxedEnvironment
from tokenizers import Tokenizer

from .config import PIN
from .contract import gold_text, prompt
from .data import rebuild


class TokenView:
    def __init__(self, root):
        self.enc = Tokenizer.from_file(str(root / "tokenizer.json"))
        if hasattr(self.enc, "compile"):
            self.enc = self.enc.compile()
        config = json.loads((root / "tokenizer_config.json").read_text(encoding="utf8"))
        self.template = ImmutableSandboxedEnvironment(
            trim_blocks=True, lstrip_blocks=True
        ).from_string(config["chat_template"])
        self.eos = self.enc.token_to_id(config["eos_token"])

    def apply_chat_template(self, messages, **kw):
        return self.template.render(messages=messages, **kw)

    def ids(self, text):
        return self.enc.encode(text, add_special_tokens=False).ids


def main(data, token_dir, artifacts):
    pools, _ = rebuild(data)
    tokenizer = TokenView(Path(token_dir))
    with zipfile.ZipFile(Path(artifacts) / "ToolForge-06-Audit.zip") as z:
        manifest = {x["ref"]: x for x in json.loads(z.read("train_manifest.json"))}
    sizes = []
    for r in pools["train"]:
        pre = tokenizer.ids(prompt(r, tokenizer))
        ans = tokenizer.ids(gold_text(r))
        record = (r["ref"], len(pre) + len(ans) + 1, len(ans) + 1)
        m = manifest[r["ref"]]
        if record[1:] != (m["tokens"], m["target_tokens"]) or tokenizer.enc.decode(
            ans, skip_special_tokens=False
        ) != gold_text(r):
            raise ValueError(r["ref"])
        sizes.append(record)
    fp = hashlib.sha256(json.dumps(sorted(sizes)).encode()).hexdigest()
    with zipfile.ZipFile(Path(artifacts) / "ToolForge-07-LoRA.zip") as z:
        if json.loads(z.read("run.json"))["audit_hash"] != fp:
            raise ValueError("Manifest drift")
    with zipfile.ZipFile(Path(artifacts) / "ToolForge-10-Confirmation.zip") as z:
        dev = {x["ref"]: x for x in json.loads(z.read("step375.json"))}
    for r in pools["dev"]:
        if (
            r["ref"] in dev
            and len(tokenizer.ids(prompt(r, tokenizer)))
            != dev[r["ref"]]["input_tokens"]
        ):
            raise ValueError(r["ref"])
    print(
        json.dumps(
            {
                "revision": PIN,
                "train_rows": len(sizes),
                "dev_lengths": len(dev),
                "audit_hash": fp,
                "eos": tokenizer.eos,
            }
        )
    )


if __name__ == "__main__":
    main(*sys.argv[1:])
