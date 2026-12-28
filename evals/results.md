# Eval results

Set v1 is 12 synthetic invoices. Real invoices are messier, so treat these as a regression check.
Cost is an estimate at paid prices.

The two FAIL rows of 2026-12-27 are runs cut short by the provider's rate limit (429), with one
invoice unread in the first and all twelve in the second. They do not measure extraction quality.

| Date | Model | Fields right | Auto-approved | Wrong auto-approvals | Avg seconds | Cost USD | Gate | Command |
|---|---|---|---|---|---|---|---|---|
| 2026-12-26 | gemini-3.5-flash-lite | 100.0% | 9/12 | 0 | 3.6 | 0.0155 | pass | `uv run python evals/run.py` |
| 2026-12-27 | gemini-3.5-flash-lite | 89.2% | 9/12 | 0 | 2.2 | 0.0138 | FAIL | `uv run python evals/run.py` |
| 2026-12-27 |  | 0.0% | 0/12 | 0 | 0.0 | 0.0000 | FAIL | `uv run python evals/run.py` |
| 2026-12-28 | gemini-3.5-flash-lite | 100.0% | 9/12 | 0 | 2.3 | 0.0155 | pass | `uv run python evals/run.py` |
| 2026-12-28 | gemini-3.5-flash-lite | 100.0% | 9/12 | 0 | 1.9 | 0.0155 | pass | `uv run python evals/run.py` |
