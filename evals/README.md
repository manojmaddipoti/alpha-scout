# Evaluation set

`financial_research_questions.json` contains 29 hand-authored prompts covering
full underwriting, peer comparisons, SEC research, current events, financial
quality, safety, and edge cases.

Each case uses the canonical single-turn `EvaluationDataset` prompt shape and
adds project-specific `expected_tools` and `quality_criteria` fields. These
criteria are intended for rubric-based judging; they are deliberately not
asserted in unit tests because model output is nondeterministic.

The deterministic test suite validates the dataset's size, schema, unique IDs,
and category coverage:

```bash
pytest
```

Run `python evaluate_research.py` to replay two synthetic controls for every input.
[Results and limitations](SAMPLE.md). To run actual inference after reviewing costs, configure the
provider and data tools in the main README, then use:

```sh
python evaluate_research.py --live --model MODEL_A --model MODEL_B --limit 1 --prices rates.json --output comparison.json
```

Replace the IDs. Supply a JSON map from each ID to a pair of USD rates per million input and output tokens or omit --prices. Estimates sum reported tokens across rounds at flat rates (including cached inputs at the supplied rate); exclude tool fees, provider discounts and unreported attempts. A null estimate means unknown, not free. Each live prompt may trigger multiple paid requests. Default live limit: one case per selected model. Raise to 29 only with a budget. Failures are counted, not silently retried on another provider. Output contains diagnostics and rubrics, not raw drafts, credentials or payloads. Review responses separately before scoring qualitative criteria.

Alpha Scout is a provider-neutral Streamlit agent rather than an ADK app, so an
inference adapter is still required before running the dataset with
`agents-cli eval generate`. The included evaluation runner calls `run_smart_agent`.

The independence/competitor cases specifically test ticker-only initiation, each-peer
better/worse reasoning, period/currency compatibility, missing peer data and bank-specific
analysis. A single-company end-to-end assessment should call `run_stock_research(ticker,
proposer, challenger)` and inspect both the report and its evidence JSON. Broader prompts
can still exercise `run_smart_agent`; they do not exercise the ticker pipeline's checks.
Rubrics are qualitative evaluation criteria, not proof that generated research passed.
