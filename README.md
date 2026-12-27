# GST Invoice Processing Agent

[![CI](https://github.com/pavansai2608/gst-invoice-agent/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/pavansai2608/gst-invoice-agent/actions/workflows/ci.yml)

Invoices arrive by email, are extracted and checked against GST rules, go to a human only when
unsure, and are saved to Google Sheets. Other agents can use the service through MCP.

**Status:** upload, extraction, GST validation and the review screen work. Email and Sheets are in progress. See `PLAN.md`.

## Planned architecture

```mermaid
flowchart LR
    G[Gmail] --> A[n8n intake]
    A --> B[FastAPI backend]
    B --> L[Text or OCR, then LLM extraction]
    L --> V[Python validation]
    V -->|sure| P[(Postgres)]
    V -->|unsure| R[Review app] --> P
    P --> S[Google Sheets]
    M[MCP server] --> B
```

## Setup

Needs [uv](https://docs.astral.sh/uv/), Docker, and Tesseract for local tests (`brew install tesseract`).
You also need a Gemini API key, and optionally a Groq key for fallback.

```bash
cp .env.example .env   # then fill in every value
uv sync
docker compose -f infra/docker-compose.yml up --build
```

Check it, using the `BACKEND_PORT` from your `.env`:

```bash
curl -i http://127.0.0.1:<BACKEND_PORT>/health
```

## Use

Send `API_KEY` from your `.env` in the `X-API-Key` header.

```bash
uv run python -m finetune.data.generate --count 10   # synthetic sample invoices
curl -H "X-API-Key: $API_KEY" -F file=@finetune/data/out/synthetic_0000.pdf \
    http://127.0.0.1:8000/invoices
curl -H "X-API-Key: $API_KEY" http://127.0.0.1:8000/invoices/<id>
```

PDF, PNG and JPEG are accepted. Sending the same file again returns the existing record.

## Validation

Checks run in plain Python: GSTIN format and check digit, CGST+SGST versus IGST by place of supply,
line, tax and total arithmetic, GST rate by invoice date, buyer is our `COMPANY_GSTIN`, and
duplicates by vendor, invoice number and financial year. An invoice is `approved` only with no
failed check and enough confidence in every field; otherwise it is `needs_review` with reasons.
A read by a model that sees only the text (the Groq backup) always goes to review.

## Review screen

Open `http://127.0.0.1:<REVIEW_PORT>`. It lists flagged invoices with the original beside editable
fields. Approving re-runs every check; if one still fails, an override reason is required. Rejecting
needs a reason. Old and new values are kept and returned by `GET /invoices/{id}`.

## MCP server

Other agents can use the service through three tools: `process_invoice`, `get_invoice` and
`list_flagged`. It runs over stdio and calls the backend API. Set `MCP_INBOX_DIR` in `.env`;
`process_invoice` reads only files in that folder. Example client configuration:

```json
{
  "mcpServers": {
    "gst-invoices": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/gst-invoice-agent", "python", "-m", "mcp_server.server"]
    }
  }
}
```

## Results

Gemini `gemini-3.5-flash-lite` on 120 **synthetic** invoices whose layouts and vendors are not used
for training data, run 26-27 December 2026:

| Input | Fields right | Invoices fully right | Sent to review | Wrong auto-approvals |
|---|---|---|---|---|
| Original file | 100.0% | 100.0% | 22.5% | 0 of 93 |
| Extracted text only | 98.0% | 74.2% | 24.2% | 2 of 91 |

On 20 **synthetic** invoice images made by a third party
([Divya52/indian-gst-invoices](https://huggingface.co/datasets/Divya52/indian-gst-invoices),
CC BY 4.0), run 27 December 2026:

| Input | Fields right | Invoices fully right | Sent to review | Wrong auto-approvals |
|---|---|---|---|---|
| Original file | 99.6% | 95.0% | 65.0% | 0 of 7 |
| OCR text only | 74.8% | 0.0% | 70.0% | 6 of 6 |

With OCR text only, every auto-approved invoice had a mistake: in line details (description, HSN,
quantity, unit price) or place of supply. Totals, taxes and GSTINs were right on those six.

The pass marks (at least 90% of fields, no wrong auto-approval on the 120 invoices) are met with the
original file, which is what the app sends to Gemini, and **not met** with text only. Synthetic invoices are far cleaner
than real ones, so do not read 100% as real-world accuracy. All runs: `evals/baseline.md`.

```bash
uv run python evals/baseline.py --set evals/test_v1 --provider gemini --input file --rpm 12
uv run python evals/baseline.py --set evals/test_v1 --provider gemini --input text --rpm 12
uv run python evals/fetch_public.py   # once, for the third-party images
uv run python evals/baseline.py --set evals/public_v1 --provider gemini --input file --rpm 12
uv run python evals/baseline.py --set evals/public_v1 --provider gemini --input text --rpm 12
uv run python evals/baseline.py --report
```

## Fine-tuning

`finetune/train_qwen_lora.ipynb` trains a LoRA adapter on Qwen2.5-1.5B-Instruct: extracted text in,
invoice JSON out. It was run on 27 December 2026 (30 minutes of training on a free Colab T4). The
saved adapter returned schema-valid JSON for 5 of 5 validation invoices; records are in
`finetune/results/`.

- Data: 1,500 training and 150 validation examples, all **synthetic**, in
  `finetune/data/synthetic_train.jsonl.gz` and `synthetic_validation.jsonl.gz`. Their layouts and
  vendors differ from the test set's.
- Run: open the notebook in Google Colab, choose a T4 GPU and "Run all". It saves the adapter, the
  settings, the seed and the loss curve, then loads the adapter in a new process.
- Rebuild the data (needs Tesseract):

```bash
uv run python -m finetune.data.export --split train --count 1500
uv run python -m finetune.data.export --split validation --count 150
```

## Model comparison

The same 120 **synthetic** test invoices, scored the same way, 26-27 December 2026. Invalid JSON
counts as wrong.

| Set-up | Fields right | Fully right | Wrong auto-approvals | Median seconds | USD per invoice |
|---|---|---|---|---|---|
| Gemini, original file | 100.0% | 100.0% | 0 of 93 | 3.0 | 0.00132 |
| Gemini, text only | 98.0% | 74.2% | 2 of 91 | 1.8 | 0.00117 |
| Qwen2.5-1.5B before fine-tuning, text only | 0.0% | 0.0% | 0 of 0 | 5.5 | 0.00076 |
| the same, code block around the JSON removed | 51.3% | 0.0% | 8 of 8 | 5.5 | 0.00076 |
| Qwen2.5-1.5B fine-tuned, text only | 98.2% | 67.5% | 6 of 77 | 4.5 | 0.00062 |

Qwen times are generation on a Tesla T4; Gemini times include the network. Fine-tuning helps a great
deal but **does not beat Gemini**: on a third party's layouts the fine-tuned model gets 51.4% of
fields, against 74.8% for Gemini from text and 99.6% from the file. All tables, costs and where each
one fails: [docs/COMPARISON.md](docs/COMPARISON.md).

```bash
uv run python evals/score_predictions.py   # scores the saved Qwen answers in evals/predictions/
uv run python evals/baseline.py --report   # all runs, into evals/baseline.md
uv run python evals/failures.py            # wrong values, into evals/failures.md
```

## Tests and evals

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest                      # unit and red-team tests, model mocked
uv run playwright install chromium # once
uv run pytest -m e2e               # running stack and a real Gemini key
uv run python evals/run.py         # eval gate; results in evals/results.md
```

Integration tests need a throwaway Postgres, because they reset its schema:

```bash
docker run -d --rm --name gst-test-db -p 127.0.0.1:55432:5432 \
    -e POSTGRES_USER=test -e POSTGRES_PASSWORD=test -e POSTGRES_DB=test postgres:17-alpine
TEST_POSTGRES_PORT=55432 uv run pytest -m integration
docker stop gst-test-db
```
