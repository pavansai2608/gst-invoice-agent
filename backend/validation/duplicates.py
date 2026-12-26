"""Same vendor, same invoice number, same financial year."""

from backend.extraction.schema import InvoiceData


def dedupe_key(data: InvoiceData) -> str | None:
    if not (data.supplier_gstin and data.invoice_number and data.invoice_date):
        return None
    year = data.invoice_date.year - (1 if data.invoice_date.month < 4 else 0)
    number = "".join(data.invoice_number.split()).upper()
    return f"{data.supplier_gstin}|{number}|{year}"
