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
