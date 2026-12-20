"""One pinned Qwen + one adapter. Use exclusive access for adapter toggling."""

import hashlib
import os
import tempfile
import zipfile
from contextlib import nullcontext
from pathlib import Path

from .config import MAX_NEW, MODEL, PIN, WEIGHTS
from .contract import complete_object, prompt


def prepare(archive, dest):
    """Use two exact names; no general archive extraction or custom code."""
    with zipfile.ZipFile(archive) as z:
        for k, h in WEIGHTS.items():
            path = "snapshot-375/" + k
            if z.namelist().count(path) != 1 or z.getinfo(path).file_size > 20_000_000:
                raise ValueError("Invalid archive")
            content = z.read(path)
            if hashlib.sha256(content).hexdigest() != h:
                raise ValueError("Unverified adapter")
            (Path(dest) / k).write_bytes(content)


class Local:
    def __init__(self, archive):
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.device = "cuda:0" if torch.cuda.is_available() else "cpu"
        path = os.environ.get("TOOLFORGE_MODEL_DIR")
        opts = (
            {"trust_remote_code": False, "token": False, "local_files_only": True}
            if path
            else {"revision": PIN, "trust_remote_code": False, "token": False}
        )
        self.tok = AutoTokenizer.from_pretrained(path or MODEL, **opts)
        base = (
            AutoModelForCausalLM.from_pretrained(
                path or MODEL,
                **opts,
                dtype=torch.float16 if self.device != "cpu" else torch.bfloat16,
                attn_implementation="eager",
            )
            .to(self.device)
            .eval()
        )
        with tempfile.TemporaryDirectory() as tmp:
            prepare(archive, tmp)
            self.net = PeftModel.from_pretrained(
                base, tmp, is_trainable=False, local_files_only=True
            ).eval()
        if not any(
            "lora_B" in n and p.abs().max().item() > 0
            for n, p in self.net.named_parameters()
        ):
            raise ValueError("Missing adapter")

    def generate(self, row, adapter=True):
        import torch
        from transformers import StoppingCriteria, StoppingCriteriaList

        inputs = self.tok(
            prompt(row, self.tok), return_tensors="pt", add_special_tokens=False
        ).to(self.device)
        start = inputs.input_ids.shape[-1]
        if start + MAX_NEW > self.net.config.max_position_embeddings:
            raise ValueError("Prompt too long")
        tok = self.tok

        class Stop(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                text = tok.decode(
                    input_ids[0, start:].tolist(), skip_special_tokens=False
                )
                return torch.tensor([complete_object(text)], device=input_ids.device)

        with (
            nullcontext() if adapter else self.net.disable_adapter(),
            torch.inference_mode(),
        ):
            ids = self.net.generate(
                **inputs,
                do_sample=False,
                num_beams=1,
                use_cache=True,
                pad_token_id=tok.eos_token_id,
                max_new_tokens=MAX_NEW,
                stopping_criteria=StoppingCriteriaList([Stop()]),
            )[0, start:].tolist()
        if ids and ids[-1] == tok.eos_token_id:
            ids.pop()
        return tok.decode(ids, skip_special_tokens=False).strip()
