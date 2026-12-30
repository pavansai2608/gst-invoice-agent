# Decisions

- **One business, not multi-tenant.** The goal is one company's invoice intake. Its GSTIN is a setting.
- **Database URL built from parts.** One set of variables serves both Postgres and the backend, and
  passwords with special characters need no manual escaping.
- **Health checks the database.** The service cannot do useful work without it, so it returns 503.
- **Gemini first, Groq as fallback.** Gemini reads PDFs and images directly. The choice is a setting.
- **A second Gemini model before Groq** (30 December 2026). Google often answers 503, "high demand", for
  the main model: 10 of the 45 CI run attempts since 26 December failed on Gemini errors. The backup
  reads the original file too, so its answers can be approved; Groq's cannot. Measured before it was
  allowed to: 100% of fields on the 120-invoice synthetic test set, 93 auto-approved, 0 wrong
  (`GEMINI_MODEL=gemini-3.1-flash-lite uv run python evals/run.py --set evals/test_v1 --no-record`,
  with longer retries because it was often busy too). Groq's own image model
  (`qwen/qwen3.8-27b`) was tried on the 12 synthetic invoices and got 71.3% of fields, so it is not used.
- **CI waits longer for a busy model, the gate stays the same.** The eval step retries five times over
  150 seconds. The eval set, the 95% threshold and "main model only" are unchanged.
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
- **The web app only calls the API.** It gets no database password or model keys, and every rule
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
- **MCP over stdio, not a network port.** Only the program that starts the server can use it, so it
  needs no extra authentication.
- **MCP reads files only from one inbox folder.** An agent could be talked into asking for any path.
- **Confidence threshold stays at 0.8.** On the 150 validation invoices every field was right and
  no threshold from 0.5 to 1.0 approved a wrong one, so the data gives no reason to move it. The test
  and public sets were not used to choose it.
- **Third-party answer keys are compared by value.** They format amounts and names differently from
  ours, so the public set ignores number formatting and capital letters in vendor names. The frozen
  test set is compared exactly. The local model writes amounts as numbers, so its runs are also
  saved compared by value; the exact reading stays the headline.
- **Training text is built here and committed.** It is made by the app's own text reading and the
  same Tesseract version as the baseline runs, so the models in the comparison see the same kind of
  text. Colab then only trains. The two files are small (about 300 KB compressed).
- **The local model is told the field names in its prompt.** Gemini and Groq get the schema through
  their APIs. Qwen will use the same prompt before and after fine-tuning.
- **4-bit base model (QLoRA).** It is the path Unsloth's own notebook uses and fits a free T4.
- **A text-only read is never auto-approved.** With only the text, 2 of 91 auto-approved test
  invoices were wrong; with the original file, none. The cost is manual checking while the backup
  model is in use.
- **Unsloth's default packing was left on.** It was found during the first run and changes how
  examples are batched; the run's records say what was actually used.
- **The local model runs on the GPU, scoring runs here.** The GPU gets prompts without answers and
  sends back raw answers, which are committed. Scoring is then the same code as for Gemini and can be
  rerun without a GPU.
- **Gemini stays the extractor.** The fine-tuned model does not beat it (docs/COMPARISON.md), so it
  is not wired into the app.
- **A line value must equal quantity x unit price.** Taking a lower value as a discount let a
  quantity read too high pass (19 read as 49), so a person now decides. Accepting it only when the
  invoice says "discount" was the other choice; this one is simpler and does not depend on the OCR.
  On the 150 validation invoices it adds no review, but none of them has a discounted line.
- **PDF reading takes turns.** The PDF library (PDFium) is not thread-safe, and parallel uploads crashed
  the process in testing. A lock covers PDFium only; OCR still runs in parallel.
- **Upload size is counted while the bytes arrive.** A request can leave out its length, and the body is
  read before the API key is checked.
- **Unreadable invoices are shown, not hidden.** If every model is down, an emailed invoice is stored as
  failed and listed in the web app with a button to read it again.
- **Deciding on an invoice locks its row**, so two people cannot approve and reject it at once.
- **An unverified sender means review, not refusal.** Small vendors often have no DMARC record, so
  refusing their mail would lose real invoices, and approving it automatically would trust a forgery.
- **Tally export is two XML files, built in Python.** TallyPrime imports ledgers and vouchers from
  separate menu items. A voucher that does not balance within the rounding tolerance is left out and
  listed, never forced to balance.
- **The Render demo runs both programs in one container.** Free services there cannot receive private
  traffic, so a separate backend would have to be public. In one container only the screen is, and it
  refuses to start without a long password.
- **Next.js with shadcn/ui and Tailwind replaced the Streamlit screen** (the owner's choice, instead
  of the plain React and Vite first planned). Streamlit could not be laid out as a working register or
  used comfortably on a phone.
- **The browser talks only to the Next.js server**, which holds the API key and passes on a fixed list
  of calls. The backend stays unreachable from the internet, and no CORS rule is needed.
- **Sign-in is one password and a signed, expiring cookie.** There are no user accounts, so there is
  nothing to store. Without a password the app answers only to localhost, which stops another website
  from reaching it through the browser.
- **Document pages are sent as pictures made by the backend.** Phones do not show PDFs inside a page,
  and the browser then needs no PDF library.
- **One image holds Python and the Node server.** Compose and Render run the same build.
- **The Tally files follow Tally's help pages**, not guesswork:
  <https://help.tallysolutions.com/sample-xml/>, <https://help.tallysolutions.com/xml-integration/> and
  <https://help.tallysolutions.com/import-data-from-xml-or-json/>. They could not be tried in TallyPrime.
- **The Render demo has no password** (28 December 2026). It holds only made-up invoices and runs on
  free limits, so a visitor should be able to try it from the link alone. It is an explicit
  `PUBLIC_DEMO=true` switch: everywhere else, no password still means localhost only.
- **Example invoices are offered on the demo only.** A visitor has no bill at hand, so the public
  demo has five made-up ones. A real installation does not show the button, so none of them can get
  into its books.
- **The demo's database is at Neon** (29 December 2026). Render deletes a free database after about
  six weeks; Neon's free plan does not expire. The address is entered in Render by hand and never
  committed. SSL rules written in the address are passed on to the database driver, because this
  connection crosses the internet.
