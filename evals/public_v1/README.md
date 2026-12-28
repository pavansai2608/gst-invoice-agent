# Public set v1 (third-party, synthetic)

20 invoices from [Divya52/indian-gst-invoices](https://huggingface.co/datasets/Divya52/indian-gst-invoices)
by Divya52, licensed CC BY 4.0. They are synthetic, not real business documents, but their layouts,
fonts and photo effects were made by someone else.

Images are not committed. Fetch them with `uv run python evals/fetch_public.py`. Answer keys here are
converted from the source labels. Amounts are compared by value, an unprinted tax of zero matches an
empty field, and vendor names ignore capital letters.
