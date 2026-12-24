# Sample evidence review | synthetic, offline

**Question:** Does the retrieved record support the year in the memo?

**Packet:** E1, DEMO, fiscal year ending 2025-12-31, USD revenue 120. No E9 exists.

**Memo A:** Synthetic note [E1].

    CLAIM [E1] DEMO revenue FY:2025-12-31 USD amount 120

**Review:** supported by E1. No inference about the rest of the company.

**Memo B:** Synthetic note [E9].

    CLAIM [E1] DEMO revenue FY:2024-12-31 USD amount 120

**Review:** E9 is unresolved. E1 exists but the marked statement has a period mismatch. Request the prior annual filing. Do not silently replace a year.

## Offline scoring controls

Control | Inputs | Resolved references | Supported marked claims | Median fixture time | API cost
---|---:|---:|---:|---:|---:
Aligned | 29 | 58/58 | 29/29 | 0.005 ms | $0
Wrong year | 29 | 29/58 | 0/29 | 0.005 ms | $0

Same two packets repeated for instrumentation checks, not 29 independent research answers. Latency measures fixture construction only and will vary. No model calls. Resolution means a nonempty, non-error record ID exists in this run; it does not establish source accuracy or entailment. Only explicitly marked annual metrics receive field-level checks. Tool coverage is diagnostic, not a requirement to use unsafe tools or to answer an ambiguous prompt. Review omissions, prose claims, source relevance and scenarios manually.
