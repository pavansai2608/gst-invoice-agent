"""Turn an uploaded file into a stored invoice record."""

import hashlib
import logging

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db.models import Invoice, LlmCache
from backend.extraction.documents import Document
from backend.extraction.prompt import PROMPT_VERSION
from backend.extraction.providers import Provider, ProviderError
from backend.extraction.schema import InvoiceData
from backend.validation.apply import NEEDS_REVIEW, check

logger = logging.getLogger(__name__)

FAILED = "failed"


def extract_with_cache(
    session: Session, provider: Provider, document: Document, file_hash: str
) -> InvoiceData:
    key = (file_hash, provider.model, PROMPT_VERSION)
    cached = session.get(LlmCache, key)
    if cached:
        return InvoiceData.model_validate_json(cached.response)
    response = provider.extract(document)
    try:
        data = InvoiceData.model_validate_json(response)
    except ValidationError as error:
        raise ProviderError(f"{provider.name} returned data that does not fit.") from error
    session.merge(
        LlmCache(
            file_hash=file_hash,
            model=provider.model,
            prompt_version=PROMPT_VERSION,
            response=response,
        )
    )
    return data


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

    errors = []
    for provider in providers:
        try:
            data = extract_with_cache(session, provider, document, file_hash)
        except ProviderError as error:
            logger.warning("Extraction with %s failed: %s", provider.name, error)
            errors.append(str(error))
            continue
        check(session, invoice, data, document.text, settings)
        invoice.extraction = data.model_dump(mode="json")
        invoice.provider, invoice.model, invoice.error = provider.name, provider.model, None
        break
    else:
        invoice.status, invoice.error = FAILED, " ".join(errors)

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
