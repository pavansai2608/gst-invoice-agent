# Known limitations

- Scans are often sent to review even when extraction is right, because OCR misreads GSTINs or
  amounts and the value then cannot be confirmed.
- A valid check digit does not prove that a GSTIN is registered.
- Rate checks use the general slabs, not the HSN code, so a wrong but existing slab passes.
- Compensation cess rates are not checked.
- SEZ supplies, reverse charge, credit notes and e-invoice QR codes are not handled.
- Extraction has only been tried on synthetic invoices, which are cleaner than real ones.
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
  unless `FORWARDED_ALLOW_IPS` names the proxy (docs/DEPLOYMENT.md).
- The AWS notes have not been tried on AWS, and their cost figures are rough.
- One business only. There is no tenant separation and there are no user accounts.
- The review screen has no sign-in. It is bound to this computer only and must not be exposed.
- History does not record who made a change, as there are no user accounts.
- A failed extraction cannot be typed in by hand; upload the file again to retry.
- The MCP server is local only, and files must be copied into the inbox folder first.
- A model call that passes its deadline is abandoned, not cancelled: it can still finish on the
  provider's side and count against the quota.
