"""Turn an uploaded file into a stored invoice record."""

import hashlib

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db.models import Invoice
from backend.extraction import harness
from backend.extraction.documents import Document
from backend.extraction.providers import Provider, ProviderError
from backend.validation.apply import NEEDS_REVIEW, check

FAILED = "failed"


def find_by_hash(session: Session, file_hash: str) -> Invoice | None:
    return session.scalar(select(Invoice).where(Invoice.file_hash == file_hash))


def process_invoice(
    session: Session,
    providers: list[Provider],
    document: Document,
    filename: str,
    settings: Settings,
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

    try:
        outcome = harness.run(providers, document, file_hash, settings, session)
    except ProviderError as error:
        invoice.status, invoice.error = FAILED, str(error)
    else:
        text_only = not outcome.reads_file
        check(session, invoice, outcome.data, document.text, settings, text_only)
        invoice.extraction = outcome.data.model_dump(mode="json")
        invoice.provider, invoice.model, invoice.error = outcome.provider, outcome.model, None

    return _save(session, invoice, file_hash, is_new)


def _save(session: Session, invoice: Invoice, file_hash: str, is_new: bool) -> tuple[Invoice, bool]:
    session.add(invoice)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        # Either the same file was saved meanwhile, or another copy was approved meanwhile.
        existing = find_by_hash(session, file_hash)
        if existing is not None and existing is not invoice:
            return existing, False
        if invoice.status == NEEDS_REVIEW:
            raise
        invoice.status = NEEDS_REVIEW
        session.add(invoice)
        session.commit()
    return invoice, is_new
