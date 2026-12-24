"""Run all research prompts against fixtures, or explicitly selected paid models."""
import argparse
import json
import math
import re
import statistics
import time
from pathlib import Path

from claim_audit import INSTRUCTION, audit_claims
from research_evidence import ACTIVE_EVIDENCE, EvidenceLog
from usage_meter import USAGE

DATA = Path(__file__).parent / "evals" / "financial_research_questions.json"


def score(draft, records, expected):
    usable = {r["id"]: r["tool"] for r in records if r.get("data") and
              not (isinstance(r["data"], dict) and
                   (r["data"].get("error") or r["data"].get("text", "").startswith("Unknown tool")))}
    cites = re.findall(r"\[(E\d+)\]", draft)
    audit = audit_claims(draft, records)
    return dict(citations=len(cites), resolved=sum(c in usable for c in cites),
                missing_tools=sorted(set(expected)-set(usable.values())),
                **{k: audit[k] for k in ("total", "supported", "unsupported", "unverified")},
                issues=[c["reason"] for c in audit["checks"] if c["status"] != "supported"])


def fixture(prompt, model, log):
    # Deliberately identical packet across prompts: a scoring control, not research.
    log.record("get_financial_metrics", {}, json.dumps(dict(
        ticker="DEMO", financial_currency="USD", financial_period="2025-12-31", revenue=120)))
    year = 2025 if model == "aligned" else 2024
    cite = "E1" if model == "aligned" else "E9"
    return f"Synthetic note [{cite}].\nCLAIM [E1] DEMO revenue FY:{year}-12-31 USD amount 120"


def run_case(case, model, live=False, rates=None):
    log = EvidenceLog()
    usage = dict(calls=0, input=0, output=0, missing=False)
    prompt = case["prompt"]["parts"][0]["text"]
    token = ACTIVE_EVIDENCE.set(log)
    handle = USAGE.set(usage)
    started = time.perf_counter()
    error = None
    try:
        if live:
            from search_agent import run_smart_agent, SYSTEM_PROMPT
            draft, _ = run_smart_agent([
                {"role": "system", "content": SYSTEM_PROMPT + "\n" + INSTRUCTION +
                 " Cite retrieved sources as [E1], [E2], etc."},
                {"role": "user", "content": prompt}], model)
        else:
            draft = fixture(prompt, model, log)
    except Exception as exc:
        if not live:
            raise
        draft, error = "", type(exc).__name__
    finally:
        ACTIVE_EVIDENCE.reset(token)
        USAGE.reset(handle)
    elapsed = round(1000 * (time.perf_counter() - started), 3)
    cost = None if live else 0
    if live and rates and usage["calls"] and not usage["missing"] and not error:
        cost = (usage["input"] * rates[0] + usage["output"] * rates[1]) / 1e6
    return dict(case=case["eval_case_id"], model=model, error=error, ms=elapsed,
                estimated_usd=cost, usage=usage, rubric=case["quality_criteria"],
                **score(draft, log.records, case["expected_tools"]))


def summarize(rows):
    def ratio(key, total):
        return f"{sum(r[key] for r in rows)}/{sum(r[total] for r in rows)}"
    return dict(model=rows[0]["model"], cases=len(rows), errors=sum(bool(r["error"]) for r in rows),
                resolved=ratio("resolved", "citations"), supported=ratio("supported", "total"),
                no_claims=sum(not r["total"] for r in rows),
                median_ms=statistics.median(r["ms"] for r in rows),
                estimated_usd=None if any(r["estimated_usd"] is None for r in rows)
                else sum(r["estimated_usd"] for r in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--model", action="append", help="Explicit model ID, repeat for comparison")
    parser.add_argument("--prices", type=Path, help="JSON mapping model ID to [input, output] USD/M")
    parser.add_argument("--limit", type=int, default=1, help="Cases per live model")
    parser.add_argument("--output", type=Path, help="New JSON file; excludes raw drafts and evidence")
    args = parser.parse_args()
    if args.live != bool(args.model):
        parser.error("--model and --live must be supplied together")
    cases = json.loads(DATA.read_text())["eval_cases"]
    prices = json.loads(args.prices.read_text()) if args.prices else {}
    if args.live:
        if not 1 <= args.limit <= len(cases):
            parser.error("invalid case limit")
        cases = cases[:args.limit]
        for model in args.model:
            if model in prices and (len(prices[model]) != 2 or not all(
                    isinstance(x, (float, int)) and math.isfinite(x) and x >= 0 for x in prices[model])):
                parser.error("invalid rates")
    results = []
    for model in args.model or ["aligned", "wrong-year"]:
        rows = [run_case(case, model, args.live, prices.get(model)) for case in cases]
        results.extend(rows)
        print("LIVE" if args.live else "SCORER CONTROL", json.dumps(summarize(rows)))
    if args.output:
        with args.output.open("x") as out:
            json.dump(dict(live=args.live, results=results), out, indent=2)
    if any(row["error"] for row in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
