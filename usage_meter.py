"""Optional per-evaluation usage accounting, isolated across concurrent requests."""
from contextvars import ContextVar

USAGE = ContextVar("eval_usage", default=None)


def meter(response):
    totals = USAGE.get()
    if totals is None:
        return
    usage = getattr(response, "usage", None)
    if usage is None:
        meta = getattr(response, "usage_metadata", None)
        inputs = getattr(meta, "prompt_token_count", None)
        outputs = getattr(meta, "candidates_token_count", None)
        if isinstance(outputs, int):
            outputs += getattr(meta, "thoughts_token_count", 0) or 0
    else:
        inputs = getattr(usage, "input_tokens", None)
        outputs = getattr(usage, "output_tokens", None)
        if isinstance(inputs, int):
            inputs += (getattr(usage, "cache_creation_input_tokens", 0) or 0)
            inputs += (getattr(usage, "cache_read_input_tokens", 0) or 0)
    if not all(isinstance(x, int) and x >= 0 for x in (inputs, outputs)):
        totals["missing"] = True
        return
    totals["calls"] += 1
    totals["input"] += inputs
    totals["output"] += outputs
