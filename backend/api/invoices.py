"""Invoice endpoints."""

import secrets
import uuid
from collections.abc import Iterator
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Depends,
    Form,
    HTTPException,
    Path,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.security import APIKeyHeader
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend import review
from backend.api.schemas import ApproveIn, InvoiceData, InvoiceDetail, InvoiceOut, RejectIn
from backend.config import Settings
from backend.db.models import Invoice
from backend.extraction.documents import (
    Document,
    DocumentError,
    load_document,
    page_count,
    page_image,
)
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


def _load(data: bytes, settings: Settings) -> Document:
    try:
        return load_document(data, settings.max_pdf_pages, settings.ocr_timeout_seconds)
    except DocumentError as error:
        raise HTTPException(422, str(error)) from error


def upload_invoice(
    request: Request,
    response: Response,
    file: UploadFile,
    session: SessionDep,
) -> Invoice:
    return _store(request, response, file, session)


def _store(
    request: Request,
    response: Response,
    file: UploadFile,
    session: Session,
    unverified_sender: bool = False,
) -> Invoice:
    settings = request.app.state.settings
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB.")
    document = _load(data, settings)
    invoice, is_new = process_invoice(
        session,
        request.app.state.providers,
        document,
        file.filename or "invoice",
        settings,
        unverified_sender,
    )
    if invoice.status == FAILED:
        response.status_code = 502
    else:
        response.status_code = 201 if is_new else 200
    return invoice


def upload_email_invoice(
    request: Request,
    response: Response,
    file: UploadFile,
    session: SessionDep,
    sender: Annotated[str, Form(max_length=320)] = "",
    verified: Annotated[bool, Form()] = False,
) -> Invoice:
    """Email intake. A missing, empty or unknown sender is refused before the file is read.

    `verified` says that the mail service confirmed the address. Without it a person must check the
    invoice, because a From address is easy to forge.
    """
    if sender.strip().lower() not in request.app.state.settings.allowed_sender_set:
        raise HTTPException(403, "This sender is not on the allow-list.")
    return _store(request, response, file, session, unverified_sender=not verified)


def retry_invoice(
    request: Request, response: Response, invoice_id: uuid.UUID, session: SessionDep
) -> Invoice:
    """Read a stored file again after extraction failed, for example when the models were down."""
    settings = request.app.state.settings
    invoice = _find(session, invoice_id, lock=True)
    if invoice.status != FAILED:
        raise HTTPException(409, f"Only failed invoices can be read again, not {invoice.status}.")
    document = _load(invoice.content, settings)
    invoice, _ = process_invoice(
        session, request.app.state.providers, document, invoice.filename, settings
    )
    response.status_code = 502 if invoice.status == FAILED else 200
    return invoice


def _find(session: Session, invoice_id: uuid.UUID, lock: bool = False) -> Invoice:
    """`lock` makes a second change to the same invoice wait until the first one is saved."""
    invoice = session.get(Invoice, invoice_id, with_for_update=lock or None)
    if invoice is None:
        raise HTTPException(404, "Invoice not found.")
    return invoice


@router.get("/invoices", response_model=list[InvoiceOut])
def list_invoices(
    session: SessionDep,
    status: Literal["approved", "needs_review", "rejected", "failed"] | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[Invoice]:
    query = select(Invoice).order_by(Invoice.created_at.desc()).limit(limit)
    if status:
        query = query.where(Invoice.status == status)
    return list(session.scalars(query))


@router.get("/invoices/{invoice_id}", response_model=InvoiceDetail)
def get_invoice(invoice_id: uuid.UUID, session: SessionDep) -> Invoice:
    return _find(session, invoice_id)


@router.get("/invoices/{invoice_id}/file")
def get_file(invoice_id: uuid.UUID, session: SessionDep) -> Response:
    invoice = _find(session, invoice_id)
    return Response(
        invoice.content,
        media_type=invoice.mime_type,
        headers={"Content-Disposition": "attachment", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/invoices/{invoice_id}/pages")
def count_pages(invoice_id: uuid.UUID, session: SessionDep) -> dict:
    try:
        return {"pages": page_count(_find(session, invoice_id).content)}
    except DocumentError as error:
        raise HTTPException(422, str(error)) from error


@router.get("/invoices/{invoice_id}/pages/{number}")
def get_page(
    invoice_id: uuid.UUID, number: Annotated[int, Path(ge=1, le=100)], session: SessionDep
) -> Response:
    try:
        page = page_image(_find(session, invoice_id).content, number)
    except DocumentError as error:
        raise HTTPException(422, str(error)) from error
    if page is None:
        raise HTTPException(404, "There is no such page.")
    content, mime_type = page
    return Response(content, media_type=mime_type, headers={"X-Content-Type-Options": "nosniff"})


@router.post("/invoices/{invoice_id}/approve", response_model=InvoiceDetail)
def approve_invoice(
    invoice_id: uuid.UUID, body: ApproveIn, request: Request, session: SessionDep
) -> Invoice:
    invoice = _find(session, invoice_id, lock=True)
    try:
        data = InvoiceData.model_validate(body.data)
    except ValidationError as error:
        fields = sorted({".".join(map(str, item["loc"])) for item in error.errors()})
        raise HTTPException(422, f"Invalid fields: {', '.join(fields)}") from None
    unreadable = review.unreadable_values(body.data, data)
    if unreadable:
        raise HTTPException(422, f"Could not read: {', '.join(unreadable)}")
    try:
        return review.approve(
            session, invoice, data, body.override_reason, request.app.state.settings
        )
    except review.ReviewError as error:
        raise HTTPException(409, {"message": str(error), "issues": error.issues}) from None


@router.post("/invoices/{invoice_id}/reject", response_model=InvoiceDetail)
def reject_invoice(invoice_id: uuid.UUID, body: RejectIn, session: SessionDep) -> Invoice:
    try:
        return review.reject(session, _find(session, invoice_id, lock=True), body.reason)
    except review.ReviewError as error:
        raise HTTPException(409, {"message": str(error), "issues": []}) from None
