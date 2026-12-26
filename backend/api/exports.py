"""Rows for the Google Sheet. n8n reads the pending ones and marks them once written."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select

from backend.api.invoices import SessionDep, require_api_key
from backend.db.models import Invoice
from backend.validation.apply import APPROVED

router = APIRouter(dependencies=[Depends(require_api_key)])

_TEXT = ("invoice_date", "vendor_name", "supplier_gstin", "invoice_number", "place_of_supply")
_AMOUNTS = ("taxable_value", "cgst", "sgst", "igst", "cess", "total")


def sheet_row(invoice: Invoice) -> dict:
    data = invoice.extraction or {}
    row = {"invoice_id": str(invoice.id)}
    row |= {name: data.get(name) or "" for name in _TEXT}
    # Sent as numbers so the sheet can add them up. Display only, no arithmetic is done on these.
    row |= {name: float(data[name]) if data.get(name) else "" for name in _AMOUNTS}
    return row


@router.get("/exports/pending")
def pending(request: Request, session: SessionDep) -> list[dict]:
    sheet_id = request.app.state.settings.google_sheet_id
    query = (
        select(Invoice)
        .where(Invoice.status == APPROVED, Invoice.exported_at.is_(None))
        .order_by(Invoice.created_at)
        .limit(50)
    )
    if not sheet_id:
        return []
    return [sheet_row(item) | {"spreadsheet_id": sheet_id} for item in session.scalars(query)]


@router.post("/invoices/{invoice_id}/exported")
def mark_exported(invoice_id: uuid.UUID, session: SessionDep) -> dict:
    invoice = session.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(404, "Invoice not found.")
    if invoice.status != APPROVED:
        raise HTTPException(409, "Only approved invoices are exported.")
    invoice.exported_at = invoice.exported_at or datetime.now(UTC)
    session.commit()
    session.refresh(invoice)  # return what was stored
    return {"invoice_id": str(invoice.id), "exported_at": invoice.exported_at}
