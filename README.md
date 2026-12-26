# GST Invoice Processing Agent

Invoices arrive by email, are extracted and checked against GST rules, go to a human only when
unsure, and are saved to Google Sheets. Other agents can use the service through MCP.

**Status:** project setup. Only the health endpoint and database exist so far. See `PLAN.md`.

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

Needs [uv](https://docs.astral.sh/uv/) and Docker.

```bash
cp .env.example .env   # then fill in every value
uv sync
docker compose -f infra/docker-compose.yml up --build
```

Check it, using the `BACKEND_PORT` from your `.env`:

```bash
curl -i http://127.0.0.1:<BACKEND_PORT>/health
```

## Tests

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
```
