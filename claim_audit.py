"""Check explicit annual-metric statements against the current evidence packet."""
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
import re

UNITS = {"revenue": "amount", "operating_margin_pct": "pct", "gross_margin_pct": "pct"}
INSTRUCTION = (
    "In Sources, for each issuer's annual revenue, operating_margin_pct or gross_margin_pct "
    "used in the memo, repeat its exact raw value on its own line in this format: "
    "CLAIM [E1] SYMBOL revenue FY:YYYY-MM-DD USD amount 123456 "
    "(replace placeholders with actual ID, ticker, field, annual period end, financial currency, "
    "unit and unscaled number). For margins use pct and percentage points, still giving the "
    "underlying financial currency. Use only get_financial_metrics or get_competitor_metrics "
    "evidence from this run. Omit a row if metadata is unavailable. Do not invent figures. "
)
ROW = re.compile(
    r"CLAIM\s+\[(E\d+)\]\s+([A-Z0-9.\-]+)\s+(\w+)\s+FY:(\d{4}-\d\d-\d\d)"
    r"\s+([A-Z]{3})\s+(\w+)\s+(-?\d+(?:\.\d+)?)"
)


def _grade(line, evidence):
    match = ROW.fullmatch(line)
    if not match:
        return "unverified", "malformed claim"
    ref, ticker, field, period, currency, unit, value = match.groups()
    if field not in UNITS:
        return "unverified", "field outside audit"
    record = evidence.get(ref)
    if not record:
        return "unsupported", "unknown evidence ID"
    data = record.get("data")
    if not isinstance(data, dict) or data.get("error"):
        return "unverified", "source unavailable"
    if record["tool"] == "get_competitor_metrics":
        rows = data.get("rows")
        if not isinstance(rows, list):
            return "unverified", "peer data missing"
        matches = [r for r in rows if isinstance(r, dict) and r.get("ticker") == ticker]
        if len(matches) != 1:
            return "unverified", "peer missing or ambiguous"
        data = matches[0]
    elif record["tool"] != "get_financial_metrics":
        return "unverified", "not a financial metrics source"
    if data.get("ticker") != ticker:
        return "unsupported", "issuer mismatch"
    raw = data.get(field)
    if not data.get("financial_currency") or raw is None or isinstance(raw, bool):
        return "unverified", "metadata or value missing"
    try:
        end = date.fromisoformat(str(data.get("financial_period"))[:10])
        amount = Decimal(str(raw))
    except (ValueError, InvalidOperation):
        return "unverified", "invalid source period or value"
    if not amount.is_finite():
        return "unverified", "non-finite source value"
    for key, actual, expected in [
        ("period", period, end.isoformat()),
        ("currency", currency, data["financial_currency"]),
        ("unit", unit, UNITS[field]),
        ("value", Decimal(value), amount),
    ]:
        if actual != expected:
            return "unsupported", key + " mismatch"
    return "supported", "matches retrieved fields"


def audit_claims(draft, records):
    """Count only marked statements, preserving line references for human review."""
    evidence = {r["id"]: r for r in records}
    checks = []
    for number, line in enumerate(draft.splitlines(), 1):
        if re.match(r"^CLAIM\b", line.strip()):
            status, reason = _grade(line.strip(), evidence)
            checks.append({"line": number, "claim": line.strip(), "status": status, "reason": reason})
    counts = Counter(row["status"] for row in checks)
    return {"total": len(checks), "supported": counts["supported"],
            "unsupported": counts["unsupported"], "unverified": counts["unverified"],
            "checks": checks}
