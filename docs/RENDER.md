# Free demo on Render

A small public demo for showing the project. **Use synthetic invoices only:** anyone can open it,
and uploaded files are sent to the model providers.

## What runs

One free web service, described in `render.yaml`, and a free Postgres at [Neon](https://neon.com).
Render's own free database is deleted after about six weeks, so it is not used. The backend and the web
app share one container (`infra/render_start.py`). Only the web app is public. The backend listens
inside the container, so its API cannot be reached from outside.

Not included: email intake and the Google Sheet. n8n used about 600 MB of memory here and a free
service has 512 MB. Free services also sleep, so they could not check mail.

## No password

On the first page, "Try an example invoice" uploads one of five made-up invoices at random, so a
visitor needs no file.

`render.yaml` sets `PUBLIC_DEMO=true`, so **anyone with the link** can see the invoices, add files,
change and approve them, and download the Tally file. Each upload uses the model keys' free limit;
uploads are capped at 30 a minute. Never add a real invoice.

To lock it, set `PUBLIC_DEMO` to `false` and `REVIEW_PASSWORD` to at least 16 characters, both in
`render.yaml` or on the Environment page. A Blueprint sync puts back what `render.yaml` says.

## Set it up

1. Create a free account at <https://neon.com> and a project in the region nearest the web service
   (`render.yaml` uses Singapore).
2. In the Neon project choose **Connect**, turn **Connection pooling** off, and copy the address. It
   starts with `postgresql://`. It holds the database password, so put it nowhere but Render.
3. Sign in at <https://dashboard.render.com> and choose **New** → **Blueprint**.
4. Pick this GitHub repository. Render reads `render.yaml` and lists one free web service.
5. Enter the Neon address as `DATABASE_URL`, then `GEMINI_API_KEY` and `GROQ_API_KEY`, and apply.
6. When the deploy is live, open the service's address and use "Add invoice" with a synthetic file:

```bash
uv run python -m finetune.data.generate --count 10 --buyer-gstin 36AAACS1234K1ZI
```

The buyer must match `COMPANY_GSTIN` in `render.yaml`. Otherwise every invoice goes to review.

The tables are created on the first start. For a service that already exists, Render does not ask
again: set `DATABASE_URL` on the service's **Environment** page and save with a redeploy. The new
database starts empty.

## Limits of the free plan

From [Render's documentation](https://render.com/docs/free), read on 27 December 2026:

- The service sleeps after 15 minutes without visitors, and the next visitor waits for it to start.
  Until it has started, Render can answer with a 502 page. On 29 December 2026 one start took about
  2 minutes.
- 750 instance hours a month, shared by all free services in the account.

From [Neon's pricing page](https://neon.com/pricing), read on 29 December 2026:

- The free plan is permanent, needs no card and is not paused for inactivity.
- 1 GB of storage for a project, and 100 compute hours (CU-hours) a month.
- The database sleeps after 5 minutes without queries, and the next query wakes it. Render's health
  check does not query it. At the smallest size, 100 CU-hours is about 400 hours awake.

Measured on 28 December 2026 with the Next.js web app, in a container limited to the free plan's 0.1
processor and 512 MB. This ran on a Mac, not on Render, whose processors may be slower. One run:

| Step | Result |
|---|---|
| Start until the web app answers | 78 s (Render allows 15 minutes) |
| Read a digital synthetic PDF | 6 s, approved automatically |
| Read a synthetic scan | 39 s, sent to review |
| Open the list of invoices | 5 s |
| Highest memory use seen | 218 MiB |
| Health checks failed while reading | 0 of 10 |

Both files were read by the main Gemini model. If it is busy or its limit is used up, the second Gemini
model reads the file. If that fails too, Groq reads the text, and Groq reads always go to review.

## Stop it

Delete the web service in the Render dashboard and the project in Neon. Then remove the Gemini and Groq keys
if they were made only for the demo.
