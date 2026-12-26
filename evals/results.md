# Eval results

Set v1 is 12 synthetic invoices. Real invoices are messier, so treat these as a regression check.
Cost is an estimate at paid prices.

| Date | Model | Fields right | Auto-approved | Wrong auto-approvals | Avg seconds | Cost USD | Gate | Command |
|---|---|---|---|---|---|---|---|---|
| 2026-12-26 | gemini-3.5-flash-lite | 100.0% | 9/12 | 0 | 3.6 | 0.0155 | pass | `uv run python evals/run.py` |
