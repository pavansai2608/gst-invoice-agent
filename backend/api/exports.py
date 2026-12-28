"""Approved invoices going out: rows for the Google Sheet (read by n8n) and Tally XML files."""

import uuid
from dataclasses import asdict
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select

from backend import tally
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


From = Annotated[date | None, Query(alias="from")]
To = Annotated[date | None, Query(alias="to")]


def _tally_vouchers(
    request: Request, session: SessionDep, start: date | None, end: date | None
) -> tuple[list[tally.Voucher], list[tally.Skipped]]:
    if start and end and start > end:
        raise HTTPException(422, "The start date is after the end date.")
    query = select(Invoice.id, Invoice.filename, Invoice.extraction).where(
        Invoice.status == APPROVED
    )
    return tally.build_vouchers(
        session.execute(query).all(), start, end, request.app.state.settings
    )


@router.get("/exports/tally/summary")
def tally_summary(
    request: Request, session: SessionDep, start: From = None, end: To = None
) -> dict:
    """What the two files would hold, and what is left out and why."""
    vouchers, skipped = _tally_vouchers(request, session, start, end)
    return {"included": len(vouchers), "skipped": [asdict(item) for item in skipped]}


@router.get("/exports/tally")
def tally_file(
    request: Request,
    session: SessionDep,
    part: Literal["masters", "vouchers"],
    start: From = None,
    end: To = None,
) -> Response:
    vouchers, _ = _tally_vouchers(request, session, start, end)
    if not vouchers:
        raise HTTPException(404, "No approved invoice to export for these dates.")
    build = tally.masters_xml if part == "masters" else tally.vouchers_xml
    return Response(
        build(vouchers, request.app.state.settings),
        media_type="application/xml",
        headers={"Content-Disposition": f'attachment; filename="tally-{part}.xml"'},
    )
