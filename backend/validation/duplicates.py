"""Same vendor, same invoice number, same financial year."""

import hashlib

from backend.extraction.schema import InvoiceData

_MAX_LENGTH = 200  # the size of the database column


def dedupe_key(data: InvoiceData) -> str | None:
    if not (data.supplier_gstin and data.invoice_number and data.invoice_date):
        return None
    year = data.invoice_date.year - (1 if data.invoice_date.month < 4 else 0)
    number = "".join(data.invoice_number.split()).upper()
    key = f"{data.supplier_gstin}|{number}|{year}"
    return key if len(key) <= _MAX_LENGTH else hashlib.sha256(key.encode()).hexdigest()
