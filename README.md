# GST Invoice Processing Agent

[![CI](https://github.com/pavansai2608/gst-invoice-agent/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/pavansai2608/gst-invoice-agent/actions/workflows/ci.yml)

Invoices arrive by email, are extracted and checked against GST rules, go to a human only when
unsure, and are saved to Google Sheets. Other agents can use the service through MCP.

**Status:** upload, extraction, GST validation, the web app, the Tally export and the MCP server work. Email
intake and Sheet export are in `n8n/` ([setup](docs/SETUP_N8N.md)), checked once with a test Google
account: an emailed synthetic invoice became a sheet row. All evaluation data is synthetic. See `PLAN.md`,
[known limitations](docs/KNOWN_LIMITATIONS.md), [design decisions](docs/DECISIONS.md) and the
[free Render demo](docs/RENDER.md) (the [live demo](https://gst-invoice-demo-wgfu.onrender.com) holds made-up
invoices only).

## Architecture

```mermaid
flowchart LR
    G[Gmail] --> A[n8n intake]
    A --> B[FastAPI backend]
    B --> L[Text or OCR, then LLM extraction]
    L --> V[Python validation]
    V -->|sure| P[(Postgres)]
    V -->|unsure| R[Web app, Next.js] --> P
    P --> T[Tally XML]
    P --> S[Google Sheets]
    M[MCP server] --> B
```

## Setup

Needs [uv](https://docs.astral.sh/uv/) and Docker. Running the tests also needs Tesseract
(`brew install tesseract`). Reading invoices needs a Gemini API key from
[Google AI Studio](https://aistudio.google.com/apikey); a Groq key is an optional last fallback.

```bash
cp .env.example .env
```

Fill in these in `.env`. Everything else already has a working default or may stay empty.

| Variable | What to put |
|---|---|
| `POSTGRES_HOST`, `POSTGRES_PORT` | `localhost` and `5432` (Compose sets the host inside the containers) |
| `POSTGRES_USER`, `POSTGRES_DB` | any names, for example `gst` |
| `POSTGRES_PASSWORD` | a long random string: `openssl rand -hex 24` |
| `BACKEND_PORT`, `REVIEW_PORT` | two free ports, for example `8000` and `8501` (`REVIEW_PORT` is the web app) |
| `REVIEW_PASSWORD` | optional; the web app asks for it. Needed to open the app from another address |
| `PUBLIC_DEMO` | optional; `true` opens the app to anyone with no password and adds "Try an example invoice". Demo data only |
| `API_KEY` | at least 16 characters: `openssl rand -hex 32` |
| `COMPANY_GSTIN` | your GSTIN; for the synthetic samples use `36AAACS1234K1ZI` |
| `GEMINI_API_KEY` | your key, used for both Gemini models; without any model key uploads are stored but not read |
| `GROQ_API_KEY` | optional; used when both Gemini models are busy |
| `N8N_PORT` | a free port for n8n, for example `5678`; not `5679`, which n8n uses itself |
| `N8N_ENCRYPTION_KEY` | `openssl rand -hex 24`; keep it, it protects saved Google credentials |

Then:

```bash
uv sync
docker compose -f infra/docker-compose.yml up --build -d --wait
set -a; source .env; set +a      # makes the values above available to the commands below
curl -i http://127.0.0.1:$BACKEND_PORT/health
```

Stop with `docker compose -f infra/docker-compose.yml down` (the database is kept).

## Use

```bash
# Synthetic sample invoices. The buyer must be your COMPANY_GSTIN, or they all go to review.
uv run python -m finetune.data.generate --count 10 --buyer-gstin 36AAACS1234K1ZI
curl -H "X-API-Key: $API_KEY" -F file=@finetune/data/out/synthetic_0000.pdf \
    http://127.0.0.1:$BACKEND_PORT/invoices
curl -H "X-API-Key: $API_KEY" http://127.0.0.1:$BACKEND_PORT/invoices/<id>
```

PDF, PNG and JPEG are accepted. Sending the same file again returns the existing record.

## Validation

Checks run in plain Python: GSTIN format and check digit, CGST+SGST versus IGST by place of supply,
line, tax and total arithmetic, GST rate by invoice date, buyer is our `COMPANY_GSTIN` and the
supplier is not, invoice number format, no future date or negative amount, no credit note, debit note
or proforma, and duplicates by vendor, invoice number and financial year. Each line value must equal
quantity x unit price, so discounted lines go to review. An invoice is `approved` only with no
failed check and enough confidence in every field; otherwise it is `needs_review` with reasons.
A read by a model that sees only the text (the Groq backup) always goes to review.

Models are tried in this order: `GEMINI_MODEL`, then `GEMINI_BACKUP_MODEL` when the first is busy (both
read the original file), then Groq from the text.

## Web app

Open `http://127.0.0.1:<REVIEW_PORT>`. It is written in Next.js (TypeScript) with shadcn/ui, in
`frontend/`; the design choices are in [docs/DESIGN.md](docs/DESIGN.md).

- **To review** lists the flagged invoices and what to check. Files that no model could read are
  listed first, with a "Read again" button. Drop a file on the yellow band to add an invoice. On the
  public demo, "Try an example invoice" uploads one of five made-up ones.
- **An invoice** shows the original beside its values, with doubtful ones marked. Approving re-runs
  every check; if one still fails, an override reason is required. Rejecting needs a reason. Old and
  new values are kept and returned by `GET /invoices/{id}`.
- **Approved** lists approved invoices. Its **Tally export** panel downloads the two Tally files for a
  date range.

The browser talks only to the web app's own server, which holds the API key.

![The first page on a desktop screen, with synthetic data](docs/screenshots/first_page_synthetic.png)

![The invoice page on a desktop screen, with synthetic data](docs/screenshots/invoice_synthetic.png)

## Tally export

Approved purchase invoices can be downloaded as two TallyPrime XML files, from the Approved page or
from the API:

```bash
curl -H "X-API-Key: $API_KEY" -o tally-masters.xml \
    "http://127.0.0.1:$BACKEND_PORT/exports/tally?part=masters&from=2026-04-01&to=2026-04-30"
curl -H "X-API-Key: $API_KEY" -o tally-vouchers.xml \
    "http://127.0.0.1:$BACKEND_PORT/exports/tally?part=vouchers&from=2026-04-01&to=2026-04-30"
```

Back up the Tally company first. In TallyPrime press Alt+O, import `tally-masters.xml` under
**Masters** with existing masters set to be ignored, then `tally-vouchers.xml` under
**Transactions**. Set the ledger names with the `TALLY_*` variables to match your company.
`GET /exports/tally/summary` lists approved invoices that are left out and why.
**The files have not been imported into TallyPrime**; they follow Tally's published XML format.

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

These runs were scored before the supplier-is-us check and the stricter line check were added, so
the review and auto-approval columns are not those of the current rules.

The pass marks (at least 90% of fields, no wrong auto-approval on the 120 invoices) are met with the
original file, which is what the app sends to Gemini, and **not met** with text only. Synthetic invoices are far cleaner
than real ones, so do not read 100% as real-world accuracy. All runs in these two tables:
`evals/baseline.md`.

The backup model, `gemini-3.1-flash-lite`, was run on the same 120 **synthetic** invoices with the
original file on 30 December 2026, under the current rules: 100.0% of fields right, 93 approved
automatically, none of them wrong. It was often busy, so that run used longer retries
(`LLM_MAX_RETRIES`).

```bash
GEMINI_MODEL=gemini-3.1-flash-lite uv run python evals/run.py --set evals/test_v1 --no-record
```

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
(cd frontend && npm ci && npm run lint && npm run typecheck && npm test && npm run build)
uv run pytest -m ui                # web app in a browser, real backend, fake model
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
