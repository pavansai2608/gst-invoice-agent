# Known limitations

- Scans are often sent to review even when extraction is right, because OCR misreads GSTINs or
  amounts and the value then cannot be confirmed.
- A valid check digit does not prove that a GSTIN is registered.
- Rate checks use the general slabs, not the HSN code, so a wrong but existing slab passes.
- Compensation cess rates are not checked.
- SEZ supplies, reverse charge, credit notes and e-invoice QR codes are not handled.
- Extraction has only been tried on synthetic invoices, which are cleaner than real ones.
- Groq receives OCR text only, so scans are only as good as the OCR.
- Files are processed while the request waits. There is no queue.
- The rate limit is per server process and resets on restart.
- One business only. There is no tenant separation and there are no user accounts.
- The review screen has no sign-in. It is bound to this computer only and must not be exposed.
- History does not record who made a change, as there are no user accounts.
- A failed extraction cannot be typed in by hand; upload the file again to retry.
- The sender allow-list trusts the From address, which can be forged. It is a filter, not proof.
- Every PDF or image attachment from an allowed sender is processed, including logos.
- n8n checks mail and pending rows once a minute.
