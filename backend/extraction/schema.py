"""The fields we extract from an invoice.

The model is asked to copy values as text. Turning them into numbers and dates happens here,
in Python, so the model never calculates anything.
"""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, WithJsonSchema

_DATE_FORMATS = (
    "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y",
    "%d-%b-%Y", "%d %b %Y", "%d %B %Y", "%d-%m-%y", "%d/%m/%y",
)  # fmt: skip
# Larger numbers are misreads. They would also break sums and the numbers sent to the sheet.
_MAX_AMOUNT = Decimal(10) ** 12
_NULLABLE_STRING = WithJsonSchema({"type": ["string", "null"]})


def parse_amount(value: object) -> Decimal | None:
    if value is None:
        return None
    text = str(value).replace(",", "").replace("₹", "").replace("%", "").strip()
    for prefix in ("Rs.", "Rs", "INR"):
        text = text.removeprefix(prefix).strip()
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    return number if number.is_finite() and abs(number) < _MAX_AMOUNT else None


def parse_date(value: object) -> date | None:
    if value is None or isinstance(value, date):
        return value
    for date_format in _DATE_FORMATS:
        try:
            return datetime.strptime(str(value).strip(), date_format).date()
        except ValueError:
            continue
    return None


def clean_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).replace("\x00", "").strip()
    return text or None


def clean_code(value: object) -> str | None:
    """GSTINs: upper case without spaces."""
    text = clean_text(value)
    return text.replace(" ", "").upper() if text else None


Text = Annotated[str | None, BeforeValidator(clean_text), _NULLABLE_STRING]
Code = Annotated[str | None, BeforeValidator(clean_code), _NULLABLE_STRING]
Amount = Annotated[Decimal | None, BeforeValidator(parse_amount), _NULLABLE_STRING]
InvoiceDate = Annotated[date | None, BeforeValidator(parse_date), _NULLABLE_STRING]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LineItem(_Strict):
    description: Text
    hsn_sac: Text
    quantity: Amount
    unit_price: Amount
    taxable_value: Amount
    tax_rate: Amount


class InvoiceData(_Strict):
    supplier_gstin: Code
    vendor_name: Text
    buyer_gstin: Code
    invoice_number: Text
    invoice_date: InvoiceDate
    place_of_supply: Text
    line_items: list[LineItem]
    taxable_value: Amount
    cgst: Amount
    sgst: Amount
    igst: Amount
    cess: Amount
    round_off: Amount
    total: Amount
