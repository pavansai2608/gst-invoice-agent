# Decisions

- **One business, not multi-tenant.** The goal is one company's invoice intake. Its GSTIN is a setting.
- **Database URL built from parts.** One set of variables serves both Postgres and the backend, and
  passwords with special characters need no manual escaping.
- **Health checks the database.** The service cannot do useful work without it, so it returns 503.
- **Gemini first, Groq as fallback.** Gemini reads PDFs and images directly. The choice is a setting.
- **The model copies text, Python converts it.** Amounts and dates arrive as strings and are parsed in
  code, so the model never calculates.
- **Strict output schema.** Extra fields are rejected, so text in a document cannot add values such as
  an approval status.
- **Answers cached by file hash, model and prompt version.** Retries and re-evaluations cost nothing.
- **Original files stored in Postgres.** One place to back up, and the review app needs them. Object
  storage would suit larger volumes.
- **Confidence comes from evidence, not from the model.** A value is trusted when it is printed in the
  document text and passes the checks.
- **Rates are checked by invoice date.** 12% ended on 22 September 2025, and 28% remained for tobacco
  until 1 February 2026. An unknown rate goes to review and is never rejected.
- **Rounding tolerance is a setting** (default one rupee), since tax may be rounded to the rupee
  (CGST Act section 170).
- **The database blocks two approved copies** of one invoice, even if two uploads arrive together.
- **The review screen only calls the API.** It gets no database password or model keys, and every rule
  lives in the backend.
- **Approved and rejected invoices are final**, because an approved one may already be exported.
- **Two n8n workflows.** Invoices approved later by a person still reach the sheet.
- **The sheet is updated by invoice id**, so running the export again cannot add a second row. Values
  are written raw, so invoice text cannot run as a formula.
- **The sender allow-list is enforced by the backend**, which keeps addresses out of the workflow
  files and lets it be tested. An empty list accepts no email.
- **No free-running agent.** The task has fixed steps, so a model choosing tools would only add
  unpredictability. `extraction/harness.py` holds provider order, retries, a total step limit, the
  cache and per-call logging.
- **The eval set and gate are committed and frozen.** A test checks the files are unchanged.
