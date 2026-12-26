# Known limitations

- No validation yet: every extracted invoice is marked `needs_review`.
- Extraction has only been tried on synthetic invoices, which are cleaner than real ones.
- Groq receives OCR text only, so scans are only as good as the OCR.
- Files are processed while the request waits. There is no queue.
- The rate limit is per server process and resets on restart.
- One business only. There is no tenant separation and there are no user accounts.
