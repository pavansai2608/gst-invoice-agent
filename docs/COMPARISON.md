# Model comparison (synthetic data)

Four set-ups on the same invoices, scored by the same code:

1. Gemini `gemini-3.5-flash-lite` reading the original file (what the app does).
2. Gemini reading only the text taken from the file (PDF text layer, or Tesseract OCR).
3. Qwen2.5-1.5B-Instruct (4-bit) reading the same text, before fine-tuning.
4. The same model with the LoRA adapter from `finetune/`.

`test_v1` is 120 invoices from this project's generator, with layouts and vendors not used in
training. `public_v1` is 20 invoice images made by a third party
([Divya52/indian-gst-invoices](https://huggingface.co/datasets/Divya52/indian-gst-invoices),
CC BY 4.0). Both are synthetic. No real business invoice was tested.

## Verdict

**Keep Gemini reading the original file.** Fine-tuning turned a model that could not do the task into
one that usually can, but it does not beat either Gemini set-up where it matters.

- On the same OCR text it matches Gemini on fields (98.2% against 98.0%) and is worse on the rest:
  fewer invoices fully right (67.5% against 74.2%), more sent to review (35.8% against 24.2%) and
  more wrong auto-approvals (6 against 2).
- It does not meet the target set before the first run (at least 90% of fields and no wrong
  auto-approval).
- On a third party's layouts it falls to 51.4% (Gemini: 74.8% from text, 99.6% from the file).
  `test_v1` comes from the same generator as the training data, which favours the fine-tuned model,
  so `public_v1` is the better guide to new suppliers. The GST rules sent all 20 to review.

## Results

### 120 test invoices

| Set-up | Fields right | Fully right | Sent to review | Wrong auto-approvals | Median seconds | USD per invoice |
|---|---|---|---|---|---|---|
| Gemini, original file | 100.0% | 100.0% | 22.5% | 0 of 93 | 3.0 | 0.00132 |
| Gemini, text | 98.0% | 74.2% | 24.2% | 2 of 91 | 1.8 | 0.00117 |
| Qwen before fine-tuning | 0.0% | 0.0% | 100.0% | 0 of 0 | 5.5 | 0.00076 |
| Qwen before, code block removed | 51.3% | 0.0% | 93.3% | 8 of 8 | 5.5 | 0.00076 |
| Qwen before, also compared by value | 56.2% | 0.0% | 93.3% | 8 of 8 | 5.5 | 0.00076 |
| Qwen fine-tuned | 98.2% | 67.5% | 35.8% | 6 of 77 | 4.5 | 0.00062 |

### 20 third-party images

| Set-up | Fields right | Fully right | Sent to review | Wrong auto-approvals | Median seconds | USD per invoice |
|---|---|---|---|---|---|---|
| Gemini, original file | 99.6% | 95.0% | 65.0% | 0 of 7 | 4.6 | 0.00182 |
| Gemini, text | 74.8% | 0.0% | 70.0% | 6 of 6 | 2.7 | 0.00145 |
| Qwen before fine-tuning | 0.0% | 0.0% | 100.0% | 0 of 0 | 3.9 | 0.00061 |
| Qwen before, code block removed | 14.8% | 0.0% | 100.0% | 0 of 0 | 3.9 | 0.00061 |
| Qwen fine-tuned | 51.4% | 0.0% | 100.0% | 0 of 0 | 5.1 | 0.00085 |

### How to read the tables

- **Fields right** is an exact match per field. An answer that is not exactly the invoice JSON counts
  as all wrong. The untrained model wrapped all 140 answers in a markdown code block, so it is also
  shown with that removed. It writes amounts as numbers (`180.0` for `180.00`), so it is also shown
  compared by value, the rule already used for third-party labels. By value, the fine-tuned model
  scores the same as above.
- **Sent to review** and **wrong auto-approvals** apply the GST rules and confidence only. The app
  also sends every text-only read to a person, whatever the model.
- **Seconds** for Gemini is the network round trip. For Qwen it is answer generation alone, on one
  Tesla T4 in Google Colab, without OCR. The two are not the same measurement.
- **Cost** for Gemini is its paid list price per token. For Qwen it is generation time at 0.526 USD
  an hour (an AWS g4dn.xlarge on demand, as shown by a
  [third-party listing](https://instances.vantage.sh/aws/ec2/g4dn.xlarge)), which assumes the GPU is
  never idle. Left running all month it costs about 384 USD whatever the volume, which is what
  Gemini charges to read about 290,000 invoice files.

## Where each one fails

Counts and examples for the text-only runs are in [`evals/failures.md`](../evals/failures.md).

### Gemini, original file

Nothing wrong on `test_v1`. On `public_v1`, all three line quantities on one image
(`syn_0_00040.png`) were wrong, and nothing else. API runs save right and wrong, not the answers.

### Gemini, text

Mostly the text's fault. The right value was not in the extracted text for 55 of 68 wrong values on
`test_v1` and 159 of 191 on `public_v1`. Typical: OCR adds or changes a character in a GSTIN
(`synthetic_test_0002.jpg`). Its two wrong auto-approvals were quantities that OCR had misread
upward (19 as 49, 11 as 14). A line value below quantity x price was treated as a discount then, so
no rule objected. The two must now match.

### Qwen before fine-tuning

- Never returns bare JSON. With the code block removed, 36 of 120 answers (12 of 20) still lack
  required keys or are not valid JSON.
- Puts numbers in the wrong fields. On `synthetic_test_0000.pdf` a line's unit price (711.22) became
  both CGST and SGST, and the round-off became cess.
- Makes things up. For `syn_0_00115.jpg` it returned a placeholder invoice from "XYZ Corporation"
  with GSTIN `1A2B3C4D5E6F7890`.
- All 8 invoices it got past the rules had something wrong. In `synthetic_test_0016.pdf` it gave our
  own GSTIN as the supplier's, and no rule objected to that then. One does now.

### Qwen fine-tuned

On `test_v1` most of its mistakes are its own: of 63 wrong values, the right one was in the text for
45 (Gemini on the same text: 13 of 68). "In the text" means printed anywhere, so this is an upper
bound on the model's share.

- **All 6 wrong auto-approvals are one thing:** place of supply written `36` or `36-Telangana` where
  the invoice prints `36 - Telangana`. The state is right; the text is not what is printed. All 11 of
  its place-of-supply misses on this set name the right state.
- GST rate of a line taken as 5% for 18%, or the reverse (18 lines).
- GSTIN characters changed or dropped even when the text is right: `...F1Z1` became `...F1ZI`.
- Wrong year in 5 invoice dates (2026 read as 2016, 2017 or 2019) and 1 date missing.

On `public_v1` it breaks down on unfamiliar layouts:

- IGST of 44707.2 answered as `15`, and the item "Split AC 1.5 Ton" as `3666264`
  (`syn_0_00008.jpg`).
- One answer repeated a line item until it hit the 1024-token limit (`syn_0_00250.jpg`); another
  invented different key names (`syn_0_00351.jpg`).
- 5 places of supply were not the printed state: abbreviations (`MH`, `DL`, `UP`), the OCR spelling
  `Kamataka`, and in one case Maharashtra for Delhi.

## Reproducing

```bash
uv run python evals/prompts.py --set evals/test_v1      # the text, without answers
uv run python evals/prompts.py --set evals/public_v1    # needs evals/fetch_public.py once
# on a GPU machine with the adapter (Colab T4 was used):
python -m finetune.predict --out predictions --prompts evals/prompts/test_v1.jsonl.gz evals/prompts/public_v1.jsonl.gz
python -m finetune.predict --adapter output/adapter --out predictions --prompts evals/prompts/test_v1.jsonl.gz evals/prompts/public_v1.jsonl.gz
# copy the four .jsonl files to evals/predictions/, then:
uv run python evals/score_predictions.py
uv run python evals/baseline.py --report
uv run python evals/failures.py
```

The Gemini runs are made with `evals/baseline.py` (commands in the README). Saved answers of the
local model are in `evals/predictions/`, scored records in `evals/results/`.

The tables were scored before the supplier-is-us check and the stricter line check were added.
Scoring again applies the current rules, so the review and auto-approval columns can differ.
