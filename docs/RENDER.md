# Free demo on Render

A small public demo for showing the project. **Use synthetic invoices only:** the database is
temporary, and uploaded files are sent to the model providers.

## What runs

One free web service and one free Postgres, described in `render.yaml`. The backend and the review
screen share one container (`infra/render_start.py`). Only the screen is public, and it asks for a
password. The backend listens inside the container, so its API cannot be reached from outside.

Not included: email intake and the Google Sheet. n8n used about 600 MB of memory here and a free
service has 512 MB. Free services also sleep, so they could not check mail.

## Set it up

1. Sign in at <https://dashboard.render.com> and choose **New** → **Blueprint**.
2. Pick this GitHub repository. Render reads `render.yaml` and lists one web service and one database,
   both on the free plan. Check that before going on.
3. Enter `GEMINI_API_KEY` and `GROQ_API_KEY` when asked, then apply.
4. When the deploy is live, open the web service → **Environment** and copy `REVIEW_PASSWORD`, which
   Render generated.
5. Open the service's address, sign in, and use "Add an invoice" with a synthetic file:

```bash
uv run python -m finetune.data.generate --count 10 --buyer-gstin 36AAACS1234K1ZI
```

The buyer must match `COMPANY_GSTIN` in `render.yaml`. Otherwise every invoice goes to review.

## Limits of the free plan

From [Render's documentation](https://render.com/docs/free), read on 27 December 2026:

- The service sleeps after 15 minutes without visitors, and the next visitor waits for it to start.
- The database expires 30 days after it is created. There are then 14 days to upgrade it before it is
  deleted. It has no backups.
- 750 instance hours a month, 1 GB of database storage.

Measured on 28 December 2026 in a container limited to the free plan's 0.1 processor and 512 MB. This
ran on a Mac, not on Render, whose processors may be slower:

| Step | Result |
|---|---|
| Start until the screen answers | 149 s (Render allows 15 minutes) |
| Read a digital synthetic PDF | 16 s |
| Read a synthetic scan | 60 s |
| Highest memory use | 322 MB |
| Health checks failed while reading | 0 of 31 |

Both files were read by the Groq fallback, because the daily Gemini limit was used up. Groq reads
always go to review. In a second run with Gemini, without the processor limit, the digital PDF was
approved automatically and the scan went to review because its supplier GSTIN was misread.

## Stop it

Delete the web service and the database in the Render dashboard. Then remove the Gemini and Groq keys
if they were made only for the demo.
