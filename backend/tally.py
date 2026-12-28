"""TallyPrime import XML for approved purchase invoices. Plain Python and Decimal, no model.

Ledgers and vouchers are two files, because TallyPrime imports them from two menu items
(Import > Masters and Import > Transactions). The envelope and tags follow
https://help.tallysolutions.com/sample-xml/ and https://help.tallysolutions.com/xml-integration/.
A debit is a negative amount marked "deemed positive"; a credit is a positive amount.
"""

import re
import uuid
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from pydantic import ValidationError

from backend.config import Settings
from backend.extraction.schema import InvoiceData

# Characters that XML 1.0 cannot hold at all.
_NOT_XML = re.compile("[^\t\n\r\u0020-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")
# Ledgers that Tally creates itself. A vendor of that name would post to the wrong place.
_TALLY_LEDGERS = {"cash", "profit & loss a/c"}
_TAXES = ("cgst", "sgst", "igst", "cess")
_CENT = Decimal("0.01")


@dataclass(frozen=True)
class Skipped:
    invoice_id: uuid.UUID
    filename: str
    reason: str


@dataclass(frozen=True)
class Entry:
    ledger: str
    group: str
    amount: Decimal  # positive is a debit, negative is a credit


@dataclass(frozen=True)
class Voucher:
    invoice_id: uuid.UUID
    day: date
    party: str
    number: str
    narration: str
    entries: list[Entry]


def clean(text: str) -> str:
    """One line of text that XML accepts."""
    return " ".join(_NOT_XML.sub(" ", text).split())


def ledger_names(settings: Settings) -> set[str]:
    names = [getattr(settings, f"tally_{tax}_ledger") for tax in _TAXES]
    names += [settings.tally_purchase_ledger, settings.tally_round_off_ledger]
    return {clean(name).casefold() for name in names}


def voucher_for(invoice_id: uuid.UUID, data: InvoiceData, settings: Settings) -> Voucher | str:
    """The balanced voucher for one invoice, or the reason it cannot be written."""
    party = clean(data.vendor_name or "")
    number = clean(data.invoice_number or "")
    if not (party and number and data.invoice_date):
        return "The vendor name, invoice number or date is missing."
    if data.total is None or data.taxable_value is None:
        return "The total or the taxable value is missing."
    if party.casefold() in _TALLY_LEDGERS | ledger_names(settings):
        return "The vendor's name is the same as another ledger's name."
    zero = Decimal(0)
    taxable = data.taxable_value.quantize(_CENT)
    total = data.total.quantize(_CENT)
    taxes = {tax: (getattr(data, tax) or zero).quantize(_CENT) for tax in _TAXES}
    if total <= 0 or taxable < 0 or any(value < 0 for value in taxes.values()):
        return "It has a negative or zero amount. Enter it in Tally by hand."
    round_off = (data.round_off or zero).quantize(_CENT)
    difference = total - taxable - sum(taxes.values(), zero) - round_off
    if abs(difference) > settings.rounding_tolerance:
        return f"The amounts differ from the total by {difference}."
    round_off += difference  # paise that were not printed on the invoice

    entries = [Entry(party, "Sundry Creditors", -total)]
    purchase = clean(settings.tally_purchase_ledger)
    entries.append(Entry(purchase, "Purchase Accounts", taxable))
    for tax, value in taxes.items():
        if value:
            name = clean(getattr(settings, f"tally_{tax}_ledger"))
            entries.append(Entry(name, "Duties & Taxes", value))
    if round_off:
        name = clean(settings.tally_round_off_ledger)
        entries.append(Entry(name, "Indirect Expenses", round_off))
    narration = f"Invoice {number} from {party}"
    if data.supplier_gstin:
        narration += f", GSTIN {clean(data.supplier_gstin)}"
    return Voucher(invoice_id, data.invoice_date, party, number, narration, entries)


def build_vouchers(
    rows: Iterable[tuple[uuid.UUID, str, dict | None]],
    start: date | None,
    end: date | None,
    settings: Settings,
) -> tuple[list[Voucher], list[Skipped]]:
    """`rows` are (id, file name, extraction) of approved invoices."""
    vouchers, skipped = [], []
    for invoice_id, filename, extraction in rows:
        try:
            data = InvoiceData.model_validate(extraction or {})
        except ValidationError:
            skipped.append(Skipped(invoice_id, filename, "The stored values cannot be read."))
            continue
        day = data.invoice_date
        if day and ((start and day < start) or (end and day > end)):
            continue
        result = voucher_for(invoice_id, data, settings)
        if isinstance(result, str):
            skipped.append(Skipped(invoice_id, filename, result))
        else:
            vouchers.append(result)
    vouchers.sort(key=lambda item: (item.day, item.number))
    return vouchers, skipped


def _add(parent: ET.Element, tag: str, text: str | None = None, **attributes) -> ET.Element:
    element = ET.SubElement(parent, tag, attributes)
    element.text = text
    return element


def _envelope(report: str, company: str) -> tuple[ET.Element, ET.Element]:
    root = ET.Element("ENVELOPE")
    _add(_add(root, "HEADER"), "TALLYREQUEST", "Import Data")
    import_data = _add(_add(root, "BODY"), "IMPORTDATA")
    description = _add(import_data, "REQUESTDESC")
    _add(description, "REPORTNAME", report)
    if company:
        _add(_add(description, "STATICVARIABLES"), "SVCURRENTCOMPANY", company)
    return root, _add(import_data, "REQUESTDATA")


def _serialise(root: ET.Element) -> bytes:
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def masters_xml(vouchers: list[Voucher], settings: Settings) -> bytes:
    """The ledgers the vouchers use. Tally needs them before it accepts the vouchers."""
    root, data = _envelope("All Masters", clean(settings.tally_company))
    ledgers: dict[str, tuple[str, str]] = {}
    for voucher in vouchers:
        for entry in voucher.entries:
            ledgers.setdefault(entry.ledger.casefold(), (entry.ledger, entry.group))
    for name, group in ledgers.values():
        ledger = _add(_add(data, "TALLYMESSAGE"), "LEDGER", Action="Create")
        _add(ledger, "NAME", name)
        _add(ledger, "PARENT", group)
    return _serialise(root)


def vouchers_xml(vouchers: list[Voucher], settings: Settings) -> bytes:
    root, data = _envelope("Vouchers", clean(settings.tally_company))
    for item in vouchers:
        # The same id every time, so Tally can overwrite instead of adding a copy.
        guid = f"gst-invoice-{item.invoice_id}"
        voucher = _add(
            _add(data, "TALLYMESSAGE"),
            "VOUCHER",
            REMOTEID=guid,
            VCHTYPE="Purchase",
            ACTION="Create",
            OBJVIEW="Accounting Voucher View",
        )
        day = item.day.strftime("%Y%m%d")
        _add(voucher, "DATE", day)
        _add(voucher, "GUID", guid)
        _add(voucher, "VOUCHERTYPENAME", "Purchase")
        _add(voucher, "REFERENCE", item.number)
        _add(voucher, "REFERENCEDATE", day)
        _add(voucher, "PARTYLEDGERNAME", item.party)
        _add(voucher, "NARRATION", item.narration)
        _add(voucher, "PERSISTEDVIEW", "Accounting Voucher View")
        _add(voucher, "ISINVOICE", "No")
        for entry in item.entries:
            line = _add(voucher, "ALLLEDGERENTRIES.LIST")
            is_party = entry.group == "Sundry Creditors"
            amount = f"{-entry.amount:.2f}"
            _add(line, "LEDGERNAME", entry.ledger)
            _add(line, "ISDEEMEDPOSITIVE", "Yes" if entry.amount > 0 else "No")
            _add(line, "ISPARTYLEDGER", "Yes" if is_party else "No")
            _add(line, "AMOUNT", amount)
            if is_party:
                bill = _add(line, "BILLALLOCATIONS.LIST")
                _add(bill, "NAME", item.number)
                _add(bill, "BILLTYPE", "New Ref")
                _add(bill, "AMOUNT", amount)
    return _serialise(root)
