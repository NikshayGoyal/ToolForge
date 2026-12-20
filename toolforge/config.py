"""Only the benchmark configuration locked before holdout evaluation."""

SEED = 42
REVISION = (
    "6bda777c88d21e5a204703c1ee45597a8fa4f734"  # pin a commit for subsequent runs
)
MODEL = "Qwen/Qwen3-1.7B"
PIN = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
EXPECTED = "ba12c083fca7e8da48c67ad5b895e495447da7c66e39a2e19742c082e6cb537e"
MAX_NEW = 256
SYSTEM = 'Choose exactly one tool for the user request. Return only a JSON object with keys "action", "tool", "arguments". Set action to "call", tool to the exact name, arguments to an object. Use only given values and documented defaults. Output one compact JSON object on a single line. End the response immediately after its final closing brace. No Markdown fences, reasoning tags, explanations or additional objects. Tools: '
SPLIT_HASH = "27fac163684984dbf33d45dd4222e5079b636b5107a55614dda927bfa6bcb906"
WEIGHTS = {
    "adapter_config.json": "c7fe9b4cebff0dd8d8c0cd4ae6bdacfeede4c7ea410cea8f81a91619a6369d87",
    "adapter_model.safetensors": "36809138b3acded1facc5b934094b4a7f801fcd481faf3b4bd6c8db93619e943",
}
