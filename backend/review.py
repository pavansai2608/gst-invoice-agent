"""What happens when a person approves or rejects a flagged invoice."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db.models import Invoice, ReviewEvent
from backend.extraction.schema import InvoiceData
from backend.validation.apply import APPROVED, NEEDS_REVIEW, check

REJECTED = "rejected"


class ReviewError(Exception):
    """The action is not allowed. `issues` lists failed checks, when that is the cause."""

    def __init__(self, message: str, issues: list[dict] | None = None) -> None:
        super().__init__(message)
        self.issues = issues or []


def unreadable_values(raw: dict, data: InvoiceData) -> list[str]:
    """Typed values that could not be understood. They must not silently become empty."""
    parsed = data.model_dump(mode="json")
    pairs = [(name, raw.get(name), parsed[name]) for name in parsed if name != "line_items"]
    for number, (typed, line) in enumerate(
        zip(raw.get("line_items", []), parsed["line_items"], strict=True), start=1
    ):
        pairs += [(f"line {number} {name}", typed.get(name), line[name]) for name in line]
    return [name for name, typed, value in pairs if str(typed or "").strip() and value is None]


def _changes(old: dict, new: dict) -> dict:
    return {
        name: {"old": old.get(name), "new": value}
        for name, value in new.items()
        if old.get(name) != value
    }


def _require_open(invoice: Invoice) -> None:
    if invoice.status != NEEDS_REVIEW:
        raise ReviewError(f"Only invoices in needs_review can be changed, not {invoice.status}.")


def approve(
    session: Session,
    invoice: Invoice,
    data: InvoiceData,
    override_reason: str | None,
    settings: Settings,
) -> Invoice:
    """Re-run every check on the corrected values, then approve."""
    _require_open(invoice)
    changes = _changes(invoice.extraction or {}, data.model_dump(mode="json"))
    # A person typed these values, so there is no document text to compare against.
    result = check(session, invoice, data, None, settings)
    if result.issues and not override_reason:
        session.rollback()
        raise ReviewError(
            "Checks still fail. Correct the values or give an override reason.",
            result.issues_as_dicts(),
        )
    invoice.status = APPROVED
    invoice.extraction = data.model_dump(mode="json")
    session.add(
        ReviewEvent(invoice=invoice, action=APPROVED, changes=changes, reason=override_reason)
    )
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise ReviewError(
            "Another copy of this invoice is already approved. Reject this one instead."
        ) from None
    return invoice


def reject(session: Session, invoice: Invoice, reason: str) -> Invoice:
    _require_open(invoice)
    invoice.status = REJECTED
    session.add(ReviewEvent(invoice=invoice, action=REJECTED, changes={}, reason=reason))
    session.commit()
    return invoice
