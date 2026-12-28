"""Run all checks on a record and decide whether a person needs to look at it."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db.models import Invoice
from backend.extraction.schema import InvoiceData
from backend.validation.duplicates import dedupe_key
from backend.validation.rules import Issue, Result, validate

APPROVED, NEEDS_REVIEW = "approved", "needs_review"
UNVERIFIED_SENDER = Issue(
    "document",
    "unverified_sender",
    "The sender's address could not be verified and may be forged. Check with the vendor.",
)


def check(
    session: Session,
    invoice: Invoice,
    data: InvoiceData,
    document_text: str | None,
    settings: Settings,
    text_only: bool = False,
    unverified_sender: bool = False,
) -> Result:
    """Validate, look for duplicates and store the outcome on the record."""
    result = validate(data, document_text, settings.company_gstin, settings.rounding_tolerance)
    if text_only:
        message = "Read from the text only, not the original file. Check it against the document."
        result.issues.append(Issue("document", "text_only", message))
    if unverified_sender:
        result.issues.append(UNVERIFIED_SENDER)
    invoice.dedupe_key = dedupe_key(data)
    if invoice.dedupe_key:
        with session.no_autoflush:
            other = session.scalar(
                select(Invoice.id).where(
                    Invoice.dedupe_key == invoice.dedupe_key,
                    Invoice.file_hash != invoice.file_hash,
                    Invoice.status.in_((APPROVED, NEEDS_REVIEW)),
                )
            )
        if other:
            message = f"Possible duplicate of invoice {other}."
            result.issues.append(Issue("invoice_number", "duplicate", message))
    invoice.issues = result.issues_as_dicts()
    invoice.confidence = result.confidence
    passed = result.passed(settings.confidence_threshold)
    invoice.status = APPROVED if passed else NEEDS_REVIEW
    return result
