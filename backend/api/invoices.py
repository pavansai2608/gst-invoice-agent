"""Invoice endpoints."""

import secrets
import uuid
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from backend.api.schemas import InvoiceOut
from backend.db.models import Invoice
from backend.extraction.documents import DocumentError, load_document
from backend.extraction.service import FAILED, process_invoice

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(request: Request, key: Annotated[str | None, Depends(_api_key_header)]) -> None:
    expected = request.app.state.settings.api_key.get_secret_value()
    if not key or not secrets.compare_digest(key.encode(), expected.encode()):
        raise HTTPException(401, "Missing or wrong API key.")


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine, expire_on_commit=False) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
router = APIRouter(dependencies=[Depends(require_api_key)])


def upload_invoice(
    request: Request, response: Response, file: UploadFile, session: SessionDep
) -> Invoice:
    settings = request.app.state.settings
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB.")
    try:
        document = load_document(data, settings.max_pdf_pages, settings.ocr_timeout_seconds)
    except DocumentError as error:
        raise HTTPException(422, str(error)) from error

    invoice, is_new = process_invoice(
        session, request.app.state.providers, document, file.filename or "invoice", settings
    )
    if invoice.status == FAILED:
        response.status_code = 502
    else:
        response.status_code = 201 if is_new else 200
    return invoice


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: uuid.UUID, session: SessionDep) -> Invoice:
    invoice = session.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(404, "Invoice not found.")
    return invoice
