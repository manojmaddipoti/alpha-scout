import json
from types import SimpleNamespace

from evaluate_research import DATA, score, run_case, summarize
from research_evidence import ACTIVE_EVIDENCE
from usage_meter import meter, USAGE


def test_controls():
    cases = json.loads(DATA.read_text())["eval_cases"]
    aligned = [run_case(c, "aligned") for c in cases]
    wrong = [run_case(c, "wrong-year") for c in cases]
    assert len(aligned) == len(wrong) == 29
    assert summarize(aligned)["supported"] == "29/29"
    assert summarize(wrong)["resolved"] == "29/58"
    assert all(r["issues"] == ["period mismatch"] for r in wrong)
    assert not score("Nothing [E1]", [{"id":"E1","tool":"t","data":{"error":"oops"}}], ["t"])["resolved"]


def test_live_contract_without_network(monkeypatch):
    import search_agent

    def answer(messages, model):
        assert messages[-1]["content"] == case["prompt"]["parts"][0]["text"]
        meter(SimpleNamespace(usage=SimpleNamespace(input_tokens=100, output_tokens=50)))
        meter(SimpleNamespace(usage_metadata=SimpleNamespace(
            prompt_token_count=10, candidates_token_count=5, thoughts_token_count=5)))
        ACTIVE_EVIDENCE.get().record("web_search", {}, '{"results":["example"]}')
        return "Reported [E1].", []

    case = json.loads(DATA.read_text())["eval_cases"][0]
    monkeypatch.setattr(search_agent, "run_smart_agent", answer)
    row = run_case(case, "fixture", True, [1, 2])
    assert row["estimated_usd"] == 230 / 1e6
    assert row["resolved"] == 1 and row["total"] == 0
    assert USAGE.get() is None and ACTIVE_EVIDENCE.get() is None

    def fail(*args):
        raise RuntimeError("private message")

    monkeypatch.setattr(search_agent, "run_smart_agent", fail)
    row = run_case(case, "fixture", True, [1, 2])
    assert row["error"] == "RuntimeError" and row["estimated_usd"] is None
    assert "private message" not in str(row)
