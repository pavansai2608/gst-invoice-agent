"""Turn an uploaded file into a stored invoice record."""

import hashlib
import logging

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.db.models import Invoice, LlmCache
from backend.extraction.documents import Document
from backend.extraction.prompt import PROMPT_VERSION
from backend.extraction.providers import Provider, ProviderError
from backend.extraction.schema import InvoiceData

logger = logging.getLogger(__name__)

FAILED = "failed"
# Until validation exists, every extracted invoice needs a human.
NEEDS_REVIEW = "needs_review"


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
    session: Session, providers: list[Provider], document: Document, filename: str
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
        invoice.status = NEEDS_REVIEW
        invoice.extraction = data.model_dump(mode="json")
        invoice.provider, invoice.model, invoice.error = provider.name, provider.model, None
        break
    else:
        invoice.status, invoice.error = FAILED, " ".join(errors)

    session.add(invoice)
    try:
        session.commit()
    except IntegrityError:
        # The same file was saved by another request while we were calling the model.
        session.rollback()
        existing = find_by_hash(session, file_hash)
        if existing is None:
            raise
        return existing, False
    return invoice, is_new
