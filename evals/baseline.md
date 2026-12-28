# Baseline results

Made with `uv run python evals/baseline.py --report` from the files in `evals/results/`.
Every set is synthetic; public_v1 was made by a third party. Costs are estimates.
A run shown as `n of m` is incomplete and its numbers cover only those n invoices.
Time is the median, as a few calls hung for minutes before a hard deadline was added.

Qwen rows: time is answer generation on the named GPU, without reading the file, and
cost is that time at the on-demand price in `evals/score_predictions.py` (no idle
time). Gemini times include the network; its cost is the list price per token.
Targets for test_v1, set before the first run: at least 90% of fields right and no more than 0 wrong auto-approvals.

| Run | Invoices | Fields right | Invoices fully right | Sent to review | Wrong auto-approvals | Median seconds | USD per invoice |
|---|---|---|---|---|---|---|---|
| public_v1_gemini_file | 20 | 99.6% | 95.0% | 65.0% | 0 of 7 | 4.6 | 0.00182 |
| public_v1_gemini_text | 20 | 74.8% | 0.0% | 70.0% | 6 of 6 | 2.7 | 0.00145 |
| public_v1_qwen-base-nofence_text | 20 | 14.8% | 0.0% | 100.0% | 0 of 0 | 3.9 | 0.00061 |
| public_v1_qwen-base_text | 20 | 0.0% | 0.0% | 100.0% | 0 of 0 | 3.9 | 0.00061 |
| public_v1_qwen-lora_text | 20 | 51.4% | 0.0% | 100.0% | 0 of 0 | 5.1 | 0.00085 |
| test_v1_gemini_file | 120 | 100.0% | 100.0% | 22.5% | 0 of 93 | 3.0 | 0.00132 |
| test_v1_gemini_text | 120 | 98.0% | 74.2% | 24.2% | 2 of 91 | 1.8 | 0.00117 |
| test_v1_qwen-base-nofence-byvalue_text | 120 | 56.2% | 0.0% | 93.3% | 8 of 8 | 5.5 | 0.00076 |
| test_v1_qwen-base-nofence_text | 120 | 51.3% | 0.0% | 93.3% | 8 of 8 | 5.5 | 0.00076 |
| test_v1_qwen-base_text | 120 | 0.0% | 0.0% | 100.0% | 0 of 0 | 5.5 | 0.00076 |
| test_v1_qwen-lora-byvalue_text | 120 | 98.2% | 67.5% | 35.8% | 6 of 77 | 4.5 | 0.00062 |
| test_v1_qwen-lora_text | 120 | 98.2% | 67.5% | 35.8% | 6 of 77 | 4.5 | 0.00062 |
| validation_gemini_file | 150 | 100.0% | 100.0% | 23.3% | 0 of 115 | 2.9 | 0.00130 |

## public_v1_gemini_file

Model gemini-3.5-flash-lite, run 2026-12-27 to 2026-12-27. Fields below 100%: line.quantity 96.4%

## public_v1_gemini_text

Model gemini-3.5-flash-lite, run 2026-12-27 to 2026-12-27. Fields below 100%: buyer_gstin 45.0%, supplier_gstin 55.0%, place_of_supply 65.0%, line.description 65.1%, line.quantity 72.3%, line.hsn_sac 73.5%, line.taxable_value 74.7%, invoice_number 75.0%, round_off 75.0%, line.tax_rate 75.9%, line.unit_price 78.3%, invoice_date 80.0%, taxable_value 80.0%, cgst 85.0%, sgst 85.0%, total 85.0%, vendor_name 90.0%, igst 90.0%

## public_v1_qwen-base-nofence_text

Model unsloth/Qwen2.5-1.5B-Instruct-bnb-4bit on Tesla T4, run 2026-12-27 to 2026-12-27. Fields below 100%: place_of_supply 0.0%, cgst 5.0%, sgst 5.0%, buyer_gstin 10.0%, line.description 12.0%, line.quantity 12.0%, line.hsn_sac 13.3%, line.unit_price 14.5%, line.taxable_value 14.5%, supplier_gstin 15.0%, cess 15.0%, invoice_date 20.0%, taxable_value 20.0%, igst 20.0%, round_off 20.0%, total 20.0%, line.tax_rate 20.5%, vendor_name 25.0%, invoice_number 25.0%

## public_v1_qwen-base_text

Model unsloth/Qwen2.5-1.5B-Instruct-bnb-4bit on Tesla T4, run 2026-12-27 to 2026-12-27. Fields below 100%: supplier_gstin 0.0%, vendor_name 0.0%, buyer_gstin 0.0%, invoice_number 0.0%, invoice_date 0.0%, place_of_supply 0.0%, taxable_value 0.0%, cgst 0.0%, sgst 0.0%, igst 0.0%, cess 0.0%, round_off 0.0%, total 0.0%, line.description 0.0%, line.hsn_sac 0.0%, line.quantity 0.0%, line.unit_price 0.0%, line.taxable_value 0.0%, line.tax_rate 0.0%

## public_v1_qwen-lora_text

Model unsloth/Qwen2.5-1.5B-Instruct-bnb-4bit + LoRA on Tesla T4, run 2026-12-27 to 2026-12-27. Fields below 100%: line.extra 0.0%, place_of_supply 10.0%, buyer_gstin 30.0%, line.description 34.9%, supplier_gstin 40.0%, line.hsn_sac 44.6%, line.quantity 44.6%, line.unit_price 49.4%, line.taxable_value 50.6%, invoice_number 60.0%, igst 60.0%, round_off 60.0%, line.tax_rate 63.9%, vendor_name 65.0%, invoice_date 65.0%, taxable_value 65.0%, cgst 70.0%, sgst 70.0%, total 75.0%, cess 90.0%

## test_v1_gemini_file

Model gemini-3.5-flash-lite, run 2026-12-26 to 2026-12-27. Every field was right on every invoice.

## test_v1_gemini_text

Model gemini-3.5-flash-lite, run 2026-12-26 to 2026-12-26. Fields below 100%: buyer_gstin 81.7%, supplier_gstin 89.2%, line.quantity 95.8%, line.tax_rate 97.4%, invoice_number 97.5%, line.unit_price 98.7%, sgst 99.2%, igst 99.2%, round_off 99.2%, line.taxable_value 99.4%

## test_v1_qwen-base-nofence-byvalue_text

Model unsloth/Qwen2.5-1.5B-Instruct-bnb-4bit on Tesla T4, run 2026-12-27 to 2026-12-27. Fields below 100%: sgst 13.3%, cgst 14.2%, cess 30.8%, place_of_supply 48.3%, line.unit_price 49.2%, line.taxable_value 53.7%, line.tax_rate 55.0%, buyer_gstin 57.5%, line.quantity 59.2%, supplier_gstin 60.8%, igst 62.5%, line.description 65.6%, line.hsn_sac 66.6%, invoice_date 66.7%, taxable_value 68.3%, invoice_number 69.2%, round_off 69.2%, vendor_name 70.0%, total 70.0%

## test_v1_qwen-base-nofence_text

Model unsloth/Qwen2.5-1.5B-Instruct-bnb-4bit on Tesla T4, run 2026-12-27 to 2026-12-27. Fields below 100%: sgst 9.2%, cgst 10.0%, cess 13.3%, total 20.0%, line.taxable_value 41.5%, line.unit_price 46.3%, place_of_supply 48.3%, igst 50.8%, line.tax_rate 53.4%, buyer_gstin 57.5%, line.quantity 59.2%, supplier_gstin 60.8%, taxable_value 61.7%, line.description 65.6%, round_off 65.8%, line.hsn_sac 66.6%, invoice_date 66.7%, invoice_number 69.2%, vendor_name 70.0%

## test_v1_qwen-base_text

Model unsloth/Qwen2.5-1.5B-Instruct-bnb-4bit on Tesla T4, run 2026-12-27 to 2026-12-27. Fields below 100%: supplier_gstin 0.0%, vendor_name 0.0%, buyer_gstin 0.0%, invoice_number 0.0%, invoice_date 0.0%, place_of_supply 0.0%, taxable_value 0.0%, cgst 0.0%, sgst 0.0%, igst 0.0%, cess 0.0%, round_off 0.0%, total 0.0%, line.description 0.0%, line.hsn_sac 0.0%, line.quantity 0.0%, line.unit_price 0.0%, line.taxable_value 0.0%, line.tax_rate 0.0%

## test_v1_qwen-lora-byvalue_text

Model unsloth/Qwen2.5-1.5B-Instruct-bnb-4bit + LoRA on Tesla T4, run 2026-12-27 to 2026-12-27. Fields below 100%: place_of_supply 90.8%, supplier_gstin 91.7%, line.tax_rate 94.2%, invoice_date 95.0%, line.quantity 97.1%, line.taxable_value 99.0%, invoice_number 99.2%, igst 99.2%, cess 99.2%, round_off 99.2%, line.unit_price 99.4%

## test_v1_qwen-lora_text

Model unsloth/Qwen2.5-1.5B-Instruct-bnb-4bit + LoRA on Tesla T4, run 2026-12-27 to 2026-12-27. Fields below 100%: place_of_supply 90.8%, supplier_gstin 91.7%, line.tax_rate 94.2%, invoice_date 95.0%, line.quantity 97.1%, line.taxable_value 99.0%, invoice_number 99.2%, igst 99.2%, cess 99.2%, round_off 99.2%, line.unit_price 99.4%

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
