# Baseline results

Made with `uv run python evals/baseline.py --report` from the files in `evals/results/`.
Every set is synthetic; public_v1 was made by a third party. Costs are estimates.
A run shown as `n of m` is incomplete and its numbers cover only those n invoices.
Time is the median, as a few calls hung for minutes before a hard deadline was added.

Targets for test_v1, set before the first run: at least 90% of fields right and no more than 0 wrong auto-approvals.

| Run | Invoices | Fields right | Invoices fully right | Sent to review | Wrong auto-approvals | Median seconds | USD per invoice |
|---|---|---|---|---|---|---|---|
| public_v1_gemini_file | 20 | 99.6% | 95.0% | 65.0% | 0 of 7 | 4.6 | 0.00182 |
| public_v1_gemini_text | 20 | 74.8% | 0.0% | 70.0% | 6 of 6 | 2.7 | 0.00145 |
| test_v1_gemini_file | 120 | 100.0% | 100.0% | 22.5% | 0 of 93 | 3.0 | 0.00132 |
| test_v1_gemini_text | 120 | 98.0% | 74.2% | 24.2% | 2 of 91 | 1.8 | 0.00117 |
| validation_gemini_file | 150 | 100.0% | 100.0% | 23.3% | 0 of 115 | 2.9 | 0.00130 |

## public_v1_gemini_file

Model gemini-3.5-flash-lite, run 2026-12-27 to 2026-12-27. Fields below 100%: line.quantity 96.4%

## public_v1_gemini_text

Model gemini-3.5-flash-lite, run 2026-12-27 to 2026-12-27. Fields below 100%: buyer_gstin 45.0%, supplier_gstin 55.0%, place_of_supply 65.0%, line.description 65.1%, line.quantity 72.3%, line.hsn_sac 73.5%, line.taxable_value 74.7%, invoice_number 75.0%, round_off 75.0%, line.tax_rate 75.9%, line.unit_price 78.3%, invoice_date 80.0%, taxable_value 80.0%, cgst 85.0%, sgst 85.0%, total 85.0%, vendor_name 90.0%, igst 90.0%

## test_v1_gemini_file

Model gemini-3.5-flash-lite, run 2026-12-26 to 2026-12-27. Every field was right on every invoice.

## test_v1_gemini_text

Model gemini-3.5-flash-lite, run 2026-12-26 to 2026-12-26. Fields below 100%: buyer_gstin 81.7%, supplier_gstin 89.2%, line.quantity 95.8%, line.tax_rate 97.4%, invoice_number 97.5%, line.unit_price 98.7%, sgst 99.2%, igst 99.2%, round_off 99.2%, line.taxable_value 99.4%

## validation_gemini_file

Model gemini-3.5-flash-lite, run 2026-12-26 to 2026-12-27. Every field was right on every invoice.

Confidence threshold sweep (validation only):

| Threshold | Sent to review | Wrong auto-approvals |
|---|---|---|
| 0.5 | 0.0% | 0 |
| 0.6 | 23.3% | 0 |
| 0.7 | 23.3% | 0 |
| 0.8 | 23.3% | 0 |
| 0.9 | 23.3% | 0 |
| 1.0 | 23.3% | 0 |
