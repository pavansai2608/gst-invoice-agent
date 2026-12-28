import json
import random
from datetime import date
from decimal import Decimal

import pytest

from backend.extraction.schema import InvoiceData
from backend.validation.duplicates import dedupe_key
from backend.validation.gstin import check_digit, is_valid_gstin
from backend.validation.rules import allowed_rates, validate
from backend.validation.states import state_code
from finetune.data.generate import make_gstin, make_invoice
from tests.conftest import TEST_ENV

OUR_GSTIN = TEST_ENV["COMPANY_GSTIN"]
TOLERANCE = Decimal("1.00")


def gstin(state: str) -> str:
    return make_gstin(random.Random(int(state)), state)


def label(supplier_state="36", rate="18", invoice_date="2026-03-10", **changes) -> dict:
    """One line of 1000 rupees, taxed correctly for the supplier's state."""
    intra = supplier_state == "36"
    tax = Decimal(1000) * Decimal(rate) / 100
    base = make_invoice(random.Random(1), 1, OUR_GSTIN) | {
        "supplier_gstin": gstin(supplier_state),
        "invoice_date": invoice_date,
        "line_items": [
            {
                "description": "Paper",
                "hsn_sac": "4802",
                "quantity": "10",
                "unit_price": "100.00",
                "taxable_value": "1000.00",
                "tax_rate": rate,
            }
        ],
        "taxable_value": "1000.00",
        "cgst": str(tax / 2) if intra else None,
        "sgst": str(tax / 2) if intra else None,
        "igst": None if intra else str(tax),
        "round_off": None,
        "total": str(Decimal(1000) + tax),
    }
    return base | changes


def run(values: dict, text: str | None = None):
    return validate(InvoiceData.model_validate(values), text, OUR_GSTIN, TOLERANCE)


def codes(values: dict) -> set[str]:
    return {issue.code for issue in run(values).issues}


def test_gstin_check_digit():
    valid = "27AAPFU0939F1ZV"  # widely published sample GSTIN
    assert is_valid_gstin(valid)
    assert check_digit(valid[:14]) == "V"
    assert not is_valid_gstin(valid[:-1] + "A")
    assert not is_valid_gstin("27AAPFU0939F1Z")


@pytest.mark.parametrize("supplier_state", ["36", "29"])
def test_correct_intra_and_inter_state_invoices_pass(supplier_state):
    result = run(label(supplier_state))
    assert result.issues == []
    assert result.passed(0.8)


def test_wrong_tax_type_for_the_state():
    inter_charged_cgst = label("29", cgst="90.00", sgst="90.00", igst=None)
    intra_charged_igst = label("36", cgst=None, sgst=None, igst="180.00")
    assert "wrong_tax_type" in codes(inter_charged_cgst)
    assert "wrong_tax_type" in codes(intra_charged_igst)


def test_cgst_must_equal_sgst():
    assert "cgst_sgst_differ" in codes(label(cgst="100.00", sgst="80.00"))


def test_rounding_within_tolerance_passes_and_beyond_fails():
    assert run(label(total="1180.90")).issues == []
    assert "total_math" in codes(label(total="1185.00"))
    assert "round_off_large" in codes(label(round_off="5.00", total="1185.00"))


@pytest.mark.parametrize(
    ("quantity", "unit_price", "flagged"),
    [
        ("10", "100.001", False),  # a paisa of rounding, either way
        ("10", "99.999", False),
        ("49", "100.00", True),  # quantity read too high
        ("10", "120.00", True),  # a discount: a person approves it
        ("9", "100.00", True),  # quantity read too low
    ],
)
def test_line_value_must_equal_quantity_times_rate(quantity, unit_price, flagged):
    values = label()
    values["line_items"][0] |= {"quantity": quantity, "unit_price": unit_price}
    assert ("line_math" in codes(values)) is flagged


def test_wrong_line_and_tax_totals():
    assert "lines_total" in codes(label(taxable_value="900.00", total="1080.00"))
    assert "tax_math" in codes(label(cgst="50.00", sgst="50.00", total="1100.00"))


@pytest.mark.parametrize(
    ("invoice_date", "rate", "known"),
    [
        ("2025-09-21", "12", True),
        ("2025-09-22", "12", False),
        ("2025-09-21", "40", False),
        ("2026-01-31", "28", True),
        ("2026-02-01", "28", False),
        ("2026-02-01", "40", True),
    ],
)
def test_rates_depend_on_the_invoice_date(invoice_date, rate, known):
    assert (Decimal(rate) in allowed_rates(date.fromisoformat(invoice_date))) is known


def test_old_rate_on_an_old_invoice_is_accepted():
    assert run(label(rate="12", invoice_date="2025-08-01")).issues == []
    assert "unknown_rate" in codes(label(rate="12", invoice_date="2026-03-10"))


def test_missing_and_foreign_buyer():
    assert "missing" in codes(label(total=None))
    assert "not_our_gstin" in codes(label(buyer_gstin=gstin("29")))


def test_supplier_gstin_must_not_be_ours():
    result = run(label(supplier_gstin=OUR_GSTIN))
    assert [(issue.field, issue.code) for issue in result.issues] == [
        ("supplier_gstin", "supplier_is_us")
    ]
    assert result.confidence["supplier_gstin"] == 0.3
    assert not result.passed(0.8)


def test_missing_place_of_supply_uses_buyer_state_and_lowers_confidence():
    result = run(label(place_of_supply=None))
    assert [issue.field for issue in result.issues] == ["place_of_supply"]
    assert result.confidence["place_of_supply"] == 0.0


def test_value_not_printed_in_the_document_is_low_confidence():
    values = label()
    printed = json.dumps(values).replace('"total": "1180"', '"total": "9999"')
    result = run(values, printed)
    assert result.confidence["total"] == 0.5
    assert result.confidence["vendor_name"] == 1.0
    assert not result.passed(0.8)


@pytest.mark.parametrize("text", ["36", "36-Telangana", "Telangana (36)", "telangana"])
def test_state_code_forms(text):
    assert state_code(text) == "36"


def test_dedupe_key_uses_financial_year():
    march = InvoiceData.model_validate(label(invoice_date="2026-03-31"))
    april = InvoiceData.model_validate(label(invoice_date="2026-04-01"))
    assert dedupe_key(march).endswith("|2025")
    assert dedupe_key(april).endswith("|2026")
