# Known limitations

- Scans are often sent to review even when extraction is right, because OCR misreads GSTINs or
  amounts and the value then cannot be confirmed.
- A valid check digit does not prove that a GSTIN is registered.
- Rate checks use the general slabs, not the HSN code, so a wrong but existing slab passes.
- Compensation cess rates are not checked.
- SEZ supplies, reverse charge and e-invoice QR codes are not handled.
- Credit notes, debit notes and proforma invoices are only sent to review, not processed. They are
  recognised by those words in the document text, so one that OCR misreads can be missed, and an
  invoice that merely mentions a credit note is also sent to review.
- Extraction has only been tried on synthetic invoices, which are cleaner than real ones.
- Both Gemini models can be busy at once. Then Groq reads the text and the invoice goes to review.
- Google may shut down the backup model, `gemini-3.1-flash-lite`, from 7 May 2027. CI only measures the
  main model.
- Groq receives OCR text only, so scans are only as good as the OCR.
- Text-only extraction can auto-approve a wrong invoice. On the 120-invoice synthetic test set, a
  model given only the text (Gemini) got 2 of 91 auto-approved invoices wrong; given the original
  file it got none wrong. So the app sends every text-only read (the Groq fallback, or Groq as
  the main provider) to review. Groq itself has not been measured.
- On 20 third-party synthetic invoice images read through OCR, all 6 auto-approved invoices had a
  mistake in line details or place of supply. The rules do not check descriptions or HSN codes, so a
  misread there passes.
- No real business invoice has been evaluated.
- Every discounted line goes to review, because a line value must equal quantity x unit price (within
  one paisa) and no discount field is read. A person approves it with an override reason. How often
  real invoices have discounts has not been measured, and the synthetic data has none.
- A line with no quantity or unit price is not checked this way, and neither is a misread quantity
  that still multiplies out to the line value.
- The fine-tuned local model is not used by the app. It is weak on layouts unlike the generator's
  (51.4% of fields on third-party images).
- The fine-tuning notebook's package versions are only partly pinned (as in Unsloth's notebook),
  so a later run may differ. The versions used are saved with the results.
- The trained adapter is not stored in the repository.
- Files are processed while the request waits. There is no queue.
- The rate limit is per server process and resets on restart. Behind a proxy all callers share it
  unless `FORWARDED_ALLOW_IPS` names the proxy (see [Uvicorn's settings](https://uvicorn.dev/settings/)).
- One business only. There is no tenant separation and there are no user accounts.
- The web app has one optional shared password (`REVIEW_PASSWORD`) and no user accounts. Without it,
  it answers only to localhost, and anyone on this computer can approve invoices.
- The Render demo is open to anyone (`PUBLIC_DEMO`). A visitor can change or approve its invoices,
  use up the model keys' daily free limit, or upload a real invoice that others then see.
- After ten wrong passwords in a minute, sign-in pauses for everyone, so someone guessing can keep the
  owner out while they do it. A sign-in lasts 12 hours, and signing out does not cancel a cookie that
  was copied; changing the password does.
- The web app was checked only in Chromium, and not with a real screen reader or a real phone. Its
  lists show the latest 200 invoices.
- The Tally export has not been imported into TallyPrime. Tally's help pages show no purchase voucher
  sample, so the supplier-invoice fields, the Purchase voucher and re-import behaviour are unverified.
  Try it on a backup company first.
- Tally export: one purchase ledger for all rates, no GST details on ledgers or vouchers (so Tally's
  GST returns will not pick them up as they are), and vendors with the same name share one ledger.
  A vendor named like one of your own ledgers (a bank, say) would post to that ledger, so read the
  list of ledgers in the masters file before importing it.
  Importing the same file twice may add the vouchers twice unless Tally is set to overwrite them.
- History does not record who made a change, as there are no user accounts.
- A failed extraction cannot be typed in by hand. It is listed in the web app, where it can be
  read again; nothing retries it automatically.
- An email whose file the backend refuses (damaged, too long or too large) shows only as a failed run
  in n8n. Nobody is notified.
- The MCP server is local only, and files must be copied into the inbox folder first.
- A model call that passes its deadline is abandoned, not cancelled: it can still finish on the
  provider's side and count against the quota.
- The sender allow-list trusts the From address, which can be forged. Unless Gmail's own check (DMARC)
  confirms the address, the invoice always goes to review. The workflow sees only the last copy of a
  repeated header, so this relies on Gmail removing forged copies of its results header, which has
  not been tested. Vendors whose domain has no DMARC record always go to review.
- Every PDF or image attachment from an allowed sender is processed, including logos.
- n8n checks mail and pending rows once a minute. Mail that arrived before the intake workflow's
  first check after publishing is skipped.
- Publishing the export workflow writes every approved invoice not yet exported, including old ones.
