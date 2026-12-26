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
