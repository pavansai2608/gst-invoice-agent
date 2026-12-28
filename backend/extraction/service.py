"""Turn an uploaded file into a stored invoice record."""

import hashlib
from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db.models import Invoice
from backend.extraction import harness
from backend.extraction.documents import Document
from backend.extraction.providers import Provider, ProviderError
from backend.validation.apply import APPROVED, NEEDS_REVIEW, UNVERIFIED_SENDER, check

FAILED = "failed"
_RESULT = (
    "status",
    "extraction",
    "issues",
    "confidence",
    "dedupe_key",
    "provider",
    "model",
    "error",
)


def find_by_hash(session: Session, file_hash: str) -> Invoice | None:
    return session.scalar(select(Invoice).where(Invoice.file_hash == file_hash))


def process_invoice(
    session: Session,
    providers: list[Provider],
    document: Document,
    filename: str,
    settings: Settings,
    unverified_sender: bool = False,
) -> tuple[Invoice, bool]:
    """Return the record and whether it is new. A file already processed is not sent again."""
    file_hash = hashlib.sha256(document.data).hexdigest()
    invoice = find_by_hash(session, file_hash)
    if invoice and invoice.status != FAILED:
        return invoice, False

    is_new = invoice is None
    if invoice is None:
        invoice = Invoice(
            file_hash=file_hash,
            filename=filename[:255],
            mime_type=document.mime_type,
            content=document.data,
        )

    # Kept with a failed record, so reading the file again later cannot lose the warning.
    warning = asdict(UNVERIFIED_SENDER)
    unverified_sender = unverified_sender or warning in (invoice.issues or [])
    try:
        outcome = harness.run(providers, document, file_hash, settings, session)
    except ProviderError as error:
        invoice.status, invoice.error = FAILED, str(error)
        invoice.issues = [warning] if unverified_sender else None
    else:
        text_only = not outcome.reads_file
        check(session, invoice, outcome.data, document.text, settings, text_only, unverified_sender)
        invoice.extraction = outcome.data.model_dump(mode="json")
        invoice.provider, invoice.model, invoice.error = outcome.provider, outcome.model, None

    return _save(session, invoice, file_hash, is_new)


def _save(session: Session, invoice: Invoice, file_hash: str, is_new: bool) -> tuple[Invoice, bool]:
    session.add(invoice)
    result = {name: getattr(invoice, name) for name in _RESULT}  # a rollback would lose these
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        # Either the same file was saved meanwhile, or another copy was approved meanwhile.
        existing = find_by_hash(session, file_hash)
        if existing is not None and existing is not invoice:
            return existing, False
        if result["status"] != APPROVED:
            raise
        message = "Another copy of this invoice was approved at the same moment."
        issue = {"field": "invoice_number", "code": "duplicate", "message": message}
        for name, value in result.items():
            setattr(invoice, name, value)
        invoice.status, invoice.issues = NEEDS_REVIEW, [issue]
        session.add(invoice)
        session.commit()
    return invoice, is_new
