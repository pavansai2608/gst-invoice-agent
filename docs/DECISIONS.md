# Decisions

- **One business, not multi-tenant.** The goal is one company's invoice intake. Its GSTIN is a setting.
- **Database URL built from parts.** One set of variables serves both Postgres and the backend, and
  passwords with special characters need no manual escaping.
- **Health checks the database.** The service cannot do useful work without it, so it returns 503.
- **Gemini first, Groq as fallback.** Gemini reads PDFs and images directly. The choice is a setting.
