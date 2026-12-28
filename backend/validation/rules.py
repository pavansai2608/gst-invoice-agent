"""GST checks and per-field confidence. Plain Python and Decimal only; no model involved."""

import re
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import Decimal

from backend.extraction.schema import InvoiceData
from backend.validation.evidence import DocumentText
from backend.validation.gstin import is_valid_gstin
from backend.validation.states import state_code

# Total GST rates by invoice date. 22 Sep 2025: the 12% slab ended and 40% began.
# Tobacco products stayed at 28% until they moved to 40% on 1 Feb 2026.
# A rate outside these lists is sent to a person, never rejected.
_OLD_RATES = "0 0.1 0.25 1.5 3 5 12 18 28"
_TRANSITION_RATES = "0 0.1 0.25 1.5 3 5 18 28 40"
_NEW_RATES = "0 0.1 0.25 1.5 3 5 18 40"
RATE_PERIODS = (
    (date(2026, 2, 1), _NEW_RATES),
    (date(2025, 9, 22), _TRANSITION_RATES),
    (date.min, _OLD_RATES),
)

REQUIRED_FIELDS = (
    "supplier_gstin", "vendor_name", "buyer_gstin", "invoice_number",
    "invoice_date", "taxable_value", "total",
)  # fmt: skip
# These look like invoices and their sums are right, but booking one as a purchase is wrong.
_OTHER_DOCUMENT = re.compile(r"\b(credit\s+note|debit\s+note|pro[\s-]*forma)\b", re.IGNORECASE)
# CGST Rule 46(b): at most 16 letters, digits, hyphens and slashes.
_INVOICE_NUMBER = re.compile(r"[A-Za-z0-9/-]{1,16}")
_NOT_NEGATIVE = ("taxable_value", "cgst", "sgst", "igst", "cess", "total")
MISSING, FAILED_RULE, NOT_IN_DOCUMENT, CONFIRMED = 0.0, 0.3, 0.5, 1.0


@dataclass(frozen=True)
class Issue:
    field: str
    code: str
    message: str


@dataclass(frozen=True)
class Result:
    issues: list[Issue]
    confidence: dict[str, float]

    def passed(self, threshold: float) -> bool:
        return not self.issues and all(score >= threshold for score in self.confidence.values())

    def issues_as_dicts(self) -> list[dict]:
        return [asdict(issue) for issue in self.issues]


def allowed_rates(invoice_date: date) -> set[Decimal]:
    for start, rates in RATE_PERIODS:
        if invoice_date >= start:
            return {Decimal(rate) for rate in rates.split()}
    raise AssertionError("unreachable: the last period starts at date.min")


def validate(
    data: InvoiceData, document_text: str | None, company_gstin: str, tolerance: Decimal
) -> Result:
    """`document_text` is None when a person typed the values, so there is nothing to look up."""
    issues: list[Issue] = []

    def fail(field: str, code: str, message: str) -> None:
        issues.append(Issue(field, code, message))

    def differs(left: Decimal, right: Decimal) -> bool:
        return abs(left - right) > tolerance

    for field in REQUIRED_FIELDS:
        if getattr(data, field) is None:
            fail(field, "missing", f"{field} is missing or could not be read.")
    if not data.line_items:
        fail("line_items", "missing", "No line items were found.")

    for field in ("supplier_gstin", "buyer_gstin"):
        value = getattr(data, field)
        if value and not is_valid_gstin(value):
            fail(field, "gstin_invalid", f"{field} fails the format or check digit test.")
    if data.buyer_gstin and data.buyer_gstin != company_gstin:
        fail("buyer_gstin", "not_our_gstin", "The invoice is not addressed to our GSTIN.")
    if data.supplier_gstin == company_gstin:
        fail("supplier_gstin", "supplier_is_us", "The supplier's GSTIN is our own GSTIN.")

    _check_tax_type(data, fail, differs)
    _check_amounts(data, fail, differs)
    _check_document(data, document_text, fail)
    return Result(issues, _confidence(data, document_text, issues))


def _check_tax_type(data: InvoiceData, fail, differs) -> None:
    cgst, sgst, igst = (value or Decimal(0) for value in (data.cgst, data.sgst, data.igst))
    if data.cgst is None and data.sgst is None and data.igst is None:
        fail("igst", "missing", "No CGST, SGST or IGST amount was found.")
        return
    supplier_state = data.supplier_gstin[:2] if data.supplier_gstin else None
    place = state_code(data.place_of_supply)
    if place is None:
        place = data.buyer_gstin[:2] if data.buyer_gstin else None
        fail("place_of_supply", "missing", "Place of supply is missing; used the buyer's state.")
    if not supplier_state or not place:
        return
    if supplier_state == place:
        if igst:
            fail("igst", "wrong_tax_type", "Same state supply must charge CGST and SGST, not IGST.")
        if differs(cgst, sgst):
            fail("sgst", "cgst_sgst_differ", "CGST and SGST must be equal.")
    elif cgst or sgst:
        fail("cgst", "wrong_tax_type", "Inter-state supply must charge IGST, not CGST and SGST.")


def _check_amounts(data: InvoiceData, fail, differs) -> None:
    zero = Decimal(0)
    taxes = sum((value or zero for value in (data.cgst, data.sgst, data.igst)), zero)

    rated = []
    for number, line in enumerate(data.line_items, start=1):
        if line.quantity is not None and line.unit_price is not None:
            gross = line.quantity * line.unit_price
            # A lower value may be a discount or a quantity read too high, so a person decides.
            if line.taxable_value is not None and abs(line.taxable_value - gross) > Decimal("0.01"):
                message = f"Line {number}: value is not quantity x rate (discount or misread)."
                fail("line_items", "line_math", message)
        if line.tax_rate is not None and data.invoice_date is not None:
            if line.tax_rate not in allowed_rates(data.invoice_date):
                fail(
                    "line_items",
                    "unknown_rate",
                    f"Line {number}: {line.tax_rate}% is not a usual GST rate on that date.",
                )
        if line.taxable_value is not None and line.tax_rate is not None:
            rated.append(line.taxable_value * line.tax_rate / 100)

    line_values = [line.taxable_value for line in data.line_items]
    if data.line_items and data.taxable_value is not None:
        if any(value is None for value in line_values):
            fail("line_items", "missing", "A line has no taxable value.")
        elif differs(sum(line_values, zero), data.taxable_value):
            fail("taxable_value", "lines_total", "Line values do not add up to the taxable value.")
    if data.line_items:
        if len(rated) != len(data.line_items):
            fail("line_items", "no_rate", "A line has no tax rate, so the tax cannot be checked.")
        elif differs(sum(rated, zero), taxes):
            fail("cgst" if data.cgst else "igst", "tax_math", "Tax does not match the line rates.")

    round_off = data.round_off or zero
    if abs(round_off) > 1:
        fail("round_off", "round_off_large", "Round off is more than one rupee.")
    if data.taxable_value is not None and data.total is not None:
        expected = data.taxable_value + taxes + (data.cess or zero) + round_off
        if differs(expected, data.total):
            fail("total", "total_math", "Taxable value plus taxes does not equal the total.")


def _check_document(data: InvoiceData, document_text: str | None, fail) -> None:
    """Is this a normal invoice at all?"""
    if other := _OTHER_DOCUMENT.search(document_text or ""):
        name = " ".join(other.group().lower().split())
        fail("document", "not_an_invoice", f"The document mentions '{name}'. Is it an invoice?")
    number = "".join((data.invoice_number or "").split())
    if number and not _INVOICE_NUMBER.fullmatch(number):
        message = "Invoice numbers have at most 16 letters, digits, hyphens and slashes."
        fail("invoice_number", "number_format", message)
    # One day of slack, because the server's clock may be in another time zone.
    if data.invoice_date and data.invoice_date > date.today() + timedelta(days=1):
        fail("invoice_date", "future_date", "The invoice date is in the future.")
    for field in _NOT_NEGATIVE:
        if (getattr(data, field) or 0) < 0:
            fail(field, "negative", f"{field} is negative, as on a credit note.")


def _confidence(data: InvoiceData, text: str | None, issues: list[Issue]) -> dict[str, float]:
    """Evidence-based score per field. A model's own opinion of itself is not used."""
    document = DocumentText(text) if text is not None else None
    failed = {issue.field for issue in issues}
    scores = {}
    for field in [*InvoiceData.model_fields]:
        value = getattr(data, field)
        if value is None or value == []:
            absent_matters = field in REQUIRED_FIELDS or field in failed or field == "line_items"
            scores[field] = MISSING if absent_matters else CONFIRMED
        elif field in failed:
            scores[field] = FAILED_RULE
        elif document is None or field == "line_items" or printed(document, field, value):
            scores[field] = CONFIRMED
        else:
            scores[field] = NOT_IN_DOCUMENT
    return scores


def printed(document: DocumentText, field: str, value: object) -> bool:
    """Can the value be found in the document text?"""
    if isinstance(value, date):
        return document.has_date(value)
    if isinstance(value, Decimal):
        # Zero and round-off are often not printed in a readable way.
        return value == 0 or field == "round_off" or document.has_amount(value)
    if field == "place_of_supply":
        code = state_code(str(value))
        return document.has_state(code) if code else document.has_text(str(value))
    return document.has_text(str(value))
