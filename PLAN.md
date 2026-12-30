# PLAN: GST Invoice Processing Agent

Status: **approved**. Phases are built in order.

A phase is finished only when its own "Done when" list passes **and** the common checks pass: ruff, pytest, compose healthy and one real end-to-end run.

## 1. Decisions already made

| Topic | Decision |
|---|---|
| Default LLM | Gemini, with Groq as fallback. Chosen by environment variable. |
| Evaluation data | 120 synthetic invoices plus 20 third-party synthetic sample images with their own answer keys. Scores reported separately. |
| Fine-tuning comparison | Qwen2.5-1.5B and Gemini get the same OCR text. Gemini reading the original file is a third result. |
| Tenancy | One business. Its GSTIN comes from the environment. |
| Email | A new test Gmail account, connected to n8n with OAuth. |

## 2. How it works

```mermaid
flowchart LR
    G[Test Gmail] --> A[n8n workflow A: intake]
    A -->|PDF or image| B[FastAPI backend]
    B --> T[Text layer or OCR]
    T --> L[LLM extraction]
    L --> V[Python validation and confidence]
    V -->|sure| OK[(Postgres: approved)]
    V -->|unsure| R[(Postgres: needs_review)]
    R --> S[Web app]
    S -->|corrected and approved| OK
    OK --> X[n8n workflow B: export]
    X --> GS[Google Sheets]
    M[MCP server] --> B
```

Invoice status: `received` → `approved` or `needs_review` → `approved` or `rejected`. `failed` means processing broke, and the error is stored.

## 3. Changes and additions to the brief

1. **More fields.** The brief's list cannot decide CGST+SGST or IGST by itself. Add buyer GSTIN, place of supply, taxable value, HSN/SAC, tax rate, cess and round-off.
2. **Two n8n workflows.** A single email-to-Sheets workflow would miss invoices approved later by a human. Workflow A sends emails to the backend. Workflow B regularly exports every approved invoice that is not yet exported.
3. **Confidence is calculated in Python.** A model's own confidence score is not reliable. We use evidence instead: is the value present in the document text, is its format valid, does the maths agree, is a required field missing.
4. **Test set before training.** The brief has fine-tuning before evals. We freeze the test set and measure the API model first, so the answer key cannot be shaped by training results.
5. **Small synthetic set in Phase 1.** Extraction needs invoices to test on. Phase 1 makes about 10, and Phase 6 grows the same generator.

## 4. Main design rules

**Extraction**
- Gemini reads the original PDF or image. Groq gets the extracted text, so what it reads always
  goes to review.
- PDFs with a text layer use that text. Scans and photos go through Tesseract OCR.
- Document text is data. Instructions written inside an invoice are ignored, and a test proves it.
- Results are cached by file hash + model + prompt version.

**Validation** (plain Python, `Decimal` only)
- GSTIN: format, state code and checksum.
- Supplier state = place of supply → CGST + SGST. Different → IGST. If place of supply is missing, use the buyer's state and lower the confidence.
- Line items, taxable value, taxes, cess, round-off and total must agree. Rounding tolerance is a setting, because tax may be rounded to the nearest rupee (CGST Act section 170).
- Tax rate is checked **by invoice date**. The 12% and 28% slabs were removed on 22 September 2025, so an older invoice at 12% is still valid. Special and transitional rates are confirmed against official notifications in Phase 2. An unknown rate goes to review and is not rejected.
- Buyer GSTIN must be our company's GSTIN, otherwise the invoice goes to review.

**Duplicates**
- Same file again: return the existing record.
- Same vendor GSTIN + invoice number + financial year in a different file: send to review.
- The database also blocks two *approved* copies of the same invoice.

**Security**
- API key on the backend, upload size and file-type limits, page limit, rate limiting, CORS from environment.
- n8n accepts only allow-listed senders.
- Text is written to Google Sheets as raw values, so an invoice field such as `=IMPORTXML(...)` cannot run as a formula.
- GSTIN, phone and email are masked in logs.

## 5. Folder layout

Same as the brief, with the additions marked `+`.

```
backend/        api/  extraction/  validation/  + db/
frontend/       Next.js web app (replaced the Streamlit screen in Phase 11)
mcp_server/
finetune/       notebook, data/generate.py
evals/          run.py, frozen test set, results
n8n/            exported workflow JSON, no credentials
infra/          docker-compose.yml, Dockerfiles
docs/           DECISIONS.md, KNOWN_LIMITATIONS.md, deployment notes
+ tests/
```

One `pyproject.toml` and one `uv.lock` at the root.

## 6. Phases

Boxes for Phases 0-3, 4b and 5-9 were ticked on 28 December 2026 against the tests, saved results and
a fresh clone of `main`. The review screen of Phase 3 is now the web app of Phase 11.

### Phase 0: Setup
- Python 3.11 with uv, ruff, pytest, `.gitignore`, `.env.example`, README and docs skeletons.
- FastAPI with `/health` that also checks Postgres. Compose with backend and Postgres.

**Done when**
- [x] `/health` returns OK, and returns an error when Postgres is stopped.
- [x] `docker compose -f infra/docker-compose.yml up --build` works with `.env` at the repo root.
- [x] A missing required setting stops the app with a clear message.

### Phase 1: Intake and extraction
- `finetune/data/generate.py`, first version: about 10 synthetic invoices in 3 layouts, digital and scan-style, with labels.
- `POST /invoices` and `GET /invoices/{id}`: file checks, text or OCR, LLM call, Pydantic schema, save to Postgres.
- Gemini and Groq behind one small interface, with timeout, limited retries, token limit and cache.

**Done when**
- [x] One digital PDF and one scanned image are extracted by a real Gemini call, output shown.
- [x] One invoice is extracted by a real Groq call.
- [x] Sending the same file twice makes only one LLM call.
- [x] Wrong type, oversized file, corrupt PDF, provider timeout and prompt-injection invoice are all tested.

### Phase 2: Validation, confidence and duplicates
- All validation rules in section 4, confidence per field, and routing to `approved` or `needs_review`.
- Every failed rule stores a readable reason.

**Done when**
- [x] Tests cover valid and invalid GSTIN checksum, intra-state, inter-state, rounding, wrong totals, old and new tax rates, and both duplicate cases.
- [x] A correct invoice is approved, and one with a wrong total goes to review with the reason shown.
- [x] No LLM output is used for arithmetic.

### Phase 3: Review app
- Streamlit list of flagged invoices. Original document beside editable fields, with low-confidence fields and reasons highlighted.
- Approve, or reject with a reason. Corrections run through validation again, and old and new values are kept.
- The app talks only to the backend API, never directly to the database.

**Done when**
- [x] A flagged invoice is corrected and approved in the browser, and the change history is visible in the API.
- [x] A correction that still breaks a rule needs an explicit override with a reason.

### Phase 4: n8n, Gmail and Google Sheets
- n8n added to compose. Workflows A and B exported to `n8n/`.
- Setup guide for the Google OAuth app, Gmail and the Sheet.

**Done when**
- [x] A real email with an invoice PDF becomes a row in the Sheet.
- [x] An invoice approved by a human also reaches the Sheet.
- [x] Running the export twice does not create a second row.
- [x] Email from an unknown sender is ignored, and the JSON files contain no credentials.

### Phase 5: MCP server
- Tools: `process_invoice`, `get_invoice`, `list_flagged`. They call the backend API, with no copied logic.
- Built on the current v2 MCP Python SDK. Its class names differ from most v1 tutorials.

**Done when**
- [x] A real MCP client lists and calls all three tools, output shown.
- [x] Bad input and a stopped backend return clear errors.

### Phase 6: Dataset and baseline evaluation
- Grow the generator to about 1,500 training, 150 validation and 120 test invoices, all named `synthetic`.
- Test invoices use layouts and vendors that never appear in training.
- 20 public samples (third-party synthetic, CC BY 4.0) with their published answer keys; source and licence recorded, images not committed.
- `uv run python evals/run.py`: accuracy per field, invoices fully correct, latency, cost per invoice, share sent to review, and **errors in auto-approved invoices** (the most important number).
- The runner can stop and resume, because free tiers have daily limits.

**Done when**
Pass marks on the 120-invoice test set, approved before the first run (`evals/targets.json`): at
least 90% of fields exactly right and no wrong invoice auto-approved.

- [x] A test proves no layout or vendor is shared between training and test data.
- [x] Pass thresholds are written down and approved by you before the first test-set run.
- [x] Gemini results exist for both original-file and OCR-text input, synthetic and public reported separately.
- [x] Confidence settings were tuned on validation data only.

### Phase 7: Fine-tuning
- Colab notebook: LoRA on Qwen2.5-1.5B-Instruct with Unsloth. Input is OCR text, output is the invoice JSON.
- Save the adapter, training settings, seed and loss curve.

**Done when**
- [x] The notebook runs from top to bottom on a free Colab GPU. (Run of 27 December. It has since
  gained the branch name and three recorded values, and was not run again.)
- [x] The saved adapter loads in a fresh session and returns schema-valid JSON for a validation invoice.
- [x] The test set was not used in training or tuning.

### Phase 8: Comparison
- Same test set and scoring for: Gemini with original file, Gemini with OCR text, Qwen before fine-tuning, Qwen after fine-tuning.
- Invalid JSON counts as wrong. Latency is reported with its hardware. Cost uses published paid prices, even though we run on the free tier.

**Done when**
- [x] The README table comes from saved result files, with the commands that made them.
- [x] `docs/` explains where each model fails, with examples, even if fine-tuning loses.

### Phase 9: Deployment readiness
- Final arm64 Dockerfiles (non-root user, health checks), README and known limitations.

**Done when**
- [x] A fresh clone starts by following only the README.

### Phase 10: Tally export
Added on 28 December 2026 at the owner's request.

- `GET /exports/tally`: TallyPrime import XML with one purchase voucher for each approved invoice in a
  date range, plus the ledger masters those vouchers need.
- Amounts are worked out in Python with `Decimal`. Ledger names come from the environment.
- An invoice that cannot be written as a balanced voucher is left out and listed with its reason.

**Done when**
- [x] The XML follows Tally's documented import format, with the source pages recorded.
- [x] Tests cover intra-state, inter-state, round-off, unbalanced invoices, special characters and
  ledger names that clash.
- [x] Every voucher in the file balances to zero.
- [x] A real export from the running app is shown. Import into TallyPrime itself is checked only if
  Tally is available, and the docs say so if it is not.

### Phase 11: Web app redesign
Added on 28 December 2026. The owner chose Next.js in place of the Streamlit screen.

- `frontend/`: Next.js, TypeScript, Tailwind, shadcn/ui and Lucide icons.
- Pages: sign in, review queue, one invoice, approved invoices with the Tally download.
- The browser talks only to the Next.js server, which holds the API key and calls the backend.
- One visual direction, recorded in `docs/DESIGN.md` before any page is built.
- `review_app/` is removed. Docker Compose, the Render demo, CI and the tests move to the new app.

**Done when**
- [x] `npm run lint`, `npx tsc --noEmit`, `npm test` and `npm run build` pass.
- [x] Playwright tests sign in, correct and approve an invoice, and download the Tally file.
- [x] Everything the Streamlit screen could do still works.
- [x] Desktop and mobile screenshots are reviewed against `docs/DESIGN.md` and shown to the owner.
- [x] Keyboard use, labels and contrast are checked (in Chromium).

## 6a. Testing, evals and CI (added after Phase 3)

Every phase from here is done only when the E2E tests, red-team tests and eval gate pass and
GitHub Actions is green.

| Item | What it is |
|---|---|
| Unit tests | Every module, model calls mocked. |
| Integration tests | API and migrations against a real Postgres (`-m integration`). No vector store here. |
| E2E tests | Upload to approval through the API, and Playwright on the web app, with the real model (`-m e2e`). The email-to-sheet path joins after the Google setup. |
| Agent harness | The project has no LLM agent. `backend/extraction/harness.py` owns provider choice, retries, fallback, step limit and caching, with tests. |
| Red-team tests | Prompt injection, jailbreak, personal-data leak and off-topic cases. |
| Eval gate | 12 frozen synthetic invoices (`evals/set_v1`). Fails below 95% of fields exactly right, or on any wrong auto-approval. |
| Observability | Every model call logs latency, tokens and estimated cost. |
| CI | GitHub Actions: ruff, unit, integration, Docker build, E2E and the eval gate. |

**Phase 4b (tests and CI)** is built now, before Phase 5.

**Done when**
- [x] All of the above run locally and in GitHub Actions, and the run is green.

## 7. What you need to provide

| Before | You do |
|---|---|
| Phase 0 | Nothing |
| Phase 1 | Gemini and Groq API keys in `.env`. Install Tesseract: `brew install tesseract` |
| Phase 4 | Test Gmail account, Google Cloud OAuth app, an empty Google Sheet |
| Phase 6 | Approve the thresholds |
| Phase 7 | A Google account for Colab, and run the notebook |

Keys go only in `.env` or the n8n credentials screen, never in chat.

## 8. Risks

| Risk | Plan |
|---|---|
| Free-tier limits are low. Google publishes no Flash daily limit in its docs, and developers report as few as 20 requests a day on one Flash model. | Default to a Flash-Lite model, cache results, resumable evals. Check your real limit in AI Studio in Phase 1. |
| Free-tier Gemini content is used to improve Google's products. | Only synthetic and public invoices. Real invoices need a paid tier. |
| Synthetic scores look better than real life. | Unseen layouts in the test set, public samples reported separately. |
| Google sign-in for an OAuth app in "Testing" mode may expire after about 7 days. | Confirm in Phase 4 and document how to reconnect. |
| Colab GPU is not always available. | Save checkpoints to Google Drive. |

**Known limits from the start:** a valid checksum does not prove a GSTIN is registered. SEZ supplies, credit notes, reverse charge and e-invoice QR checks are not automated. The review app is for local use and has no user accounts.

## 9. Approved with the plan

1. **Libraries:** SQLAlchemy, Alembic and psycopg (database), google-genai and groq (LLM), pypdfium2 and pytesseract (PDF and OCR), slowapi (rate limiting), httpx, ReportLab and Pillow (synthetic invoices), Streamlit, mcp.
2. **Folder additions:** `backend/db/` and `tests/`.
3. **Colab exception:** the project uses uv only. The Colab notebook will use `uv pip install`, because Colab does not run from our `uv.lock`. Nothing changes on your Mac.
4. **Phase order:** 10 phases, with the test set and baseline before fine-tuning.

## 10. Sources checked (26 December 2026)

- GST rate change: https://www.pib.gov.in/PressReleasePage.aspx?PRID=2163555
- Rounding, section 170: https://cleartax.in/s/rounding-off-tax-section-170-gst (secondary source, confirm with CBIC text in Phase 2)
- Invoice fields, Rule 46: https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/rules/cgst_rules/active/chapter6/rule46_v1.00.html (found in search, read in full in Phase 2)
- Gemini pricing and data use: https://ai.google.dev/gemini-api/docs/pricing
- Gemini limits: https://ai.google.dev/gemini-api/docs/rate-limits
- 20 requests a day report (forum, unofficial): https://discuss.ai.google.dev/t/gemini-3-8-flash-free-tier-20-rpd-is-too-limited-for-practical-evaluation/180609
- Groq structured outputs: https://console.groq.com/docs/structured-outputs
- MCP Python SDK v2: https://py.sdk.modelcontextprotocol.io/migration/
- n8n Google credentials: https://docs.n8n.io/integrations/builtin/credentials/google

### Phase 12: New look and example invoices
Added on 29 December 2026 at the owner's request.

- The "front desk" layout in docs/DESIGN.md, chosen from three drawn directions.
- On the public demo, "Try an example invoice" uploads one of five made-up invoices at random.

**Done when**
- [x] Browser tests cover the example button, and that it is not offered outside the demo.
- [x] Screens checked on desktop and phone sizes.

### Phase 13: A database that does not expire
Added on 29 December 2026 at the owner's request.

- `render.yaml` takes `DATABASE_URL` from the owner instead of creating a Render database.
- The demo's start script keeps the address's SSL rules.

**Done when**
- [x] A test covers the SSL rules, and the image connects to a Postgres that requires SSL.
- [x] The owner has entered the Neon address and the live demo works with it.

### Phase 14: A second Gemini model for busy times
Added on 30 December 2026 at the owner's request.

- When the main Gemini model is busy, a second one (`GEMINI_BACKUP_MODEL`) reads the file before Groq is asked.
- The CI eval step waits longer for a busy model. The eval set and the threshold do not change.

**Done when**
- [x] Tests cover the order of the models and the step limit.
- [x] The backup model has been measured on the 120-invoice synthetic test set with no wrong auto-approval.
