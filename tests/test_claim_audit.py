import pytest

from claim_audit import audit_claims

LINE = "CLAIM [E1] DEMO operating_margin_pct FY:2025-12-31 USD pct 12"
DATA = {"ticker": "DEMO", "financial_currency": "USD", "financial_period": "2025-12-31 00:00:00",
        "operating_margin_pct": 12.0, "revenue": 0}
RECORD = {"id": "E1", "tool": "get_financial_metrics", "data": DATA}


@pytest.mark.parametrize("old,new,why", [
    ("E1", "E9", "unknown evidence ID"), ("2025", "2024", "period mismatch"),
    ("USD", "EUR", "currency mismatch"), ("DEMO", "OTHER", "issuer mismatch"),
    (" pct ", " amount ", "unit mismatch"), (" 12", " 120", "value mismatch"),
])
def test_unsupported_claims(old, new, why):
    audit = audit_claims(LINE.replace(old, new), [RECORD])
    assert audit["unsupported"] == 1
    assert audit["checks"][0]["reason"] == why


def test_mixed_grades_and_explicit_denominator():
    draft = "\n".join(["Not checked [E1]", LINE, LINE.replace("USD", "CAD"),
                       "CLAIM bad format", LINE.replace("operating", "gross")])
    result = audit_claims(draft, [RECORD])
    assert result["total"] == 4
    assert result["supported"] == 1 and result["unsupported"] == 1
    assert result["unverified"] == 2 and result["checks"][0]["line"] == 2


def test_empty_and_non_finite_are_not_passes():
    assert audit_claims("ordinary prose", [RECORD])["total"] == 0
    for value in [None, False, "NaN", "Infinity"]:
        bad = {**RECORD, "data": {**DATA, "operating_margin_pct": value}}
        assert audit_claims(LINE, [bad])["unverified"] == 1


def test_peer_resolution_and_zero():
    line = "CLAIM [E1] DEMO revenue FY:2025-12-31 USD amount 0"
    peers = {"id": "E1", "tool": "get_competitor_metrics", "data": {"rows": [DATA]}}
    assert audit_claims(line, [peers])["supported"] == 1
    peers["data"]["rows"].append(DATA)
    assert audit_claims(line, [peers])["unverified"] == 1
