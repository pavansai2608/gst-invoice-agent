import json
import uuid
import xml.etree.ElementTree as ET
from decimal import Decimal

import pytest

from backend import tally
from backend.config import Settings
from backend.extraction.schema import InvoiceData
from finetune.data.generate import render_pdf
from tests.test_invoices import HEADERS, FakeProvider, make_label, use
from tests.test_invoices import client as client  # noqa: F401 - shared fixture

VALUES = {
    "vendor_name": "Sharma Traders",
    "supplier_gstin": "36AABCU9603R1ZM",
    "invoice_number": "ST/26-27/14",
    "invoice_date": "2026-04-22",
    "taxable_value": "1000.00",
    "cgst": "90.00",
    "sgst": "90.00",
    "total": "1180.00",
}
# The stored extraction always has every field, filled or not.
VALUES = dict.fromkeys(InvoiceData.model_fields) | {"line_items": []} | VALUES


def voucher(**changes):
    data = InvoiceData.model_validate(VALUES | changes)
    return tally.voucher_for(uuid.uuid4(), data, Settings())


def lines(item) -> dict[str, Decimal]:
    return {entry.ledger: entry.amount for entry in item.entries}


def test_intra_state_invoice():
    assert lines(voucher()) == {
        "Sharma Traders": Decimal("-1180.00"),
        "Purchase": Decimal("1000.00"),
        "Input CGST": Decimal("90.00"),
        "Input SGST": Decimal("90.00"),
    }


def test_inter_state_invoice_with_cess():
    item = voucher(cgst=None, sgst=None, igst="180.00", cess="10.00", total="1190.00")
    assert set(lines(item)) == {"Sharma Traders", "Purchase", "Input IGST", "Input Cess"}


@pytest.mark.parametrize(
    ("changes", "round_off"),
    [
        ({"round_off": "0.40", "total": "1180.40"}, "0.40"),
        ({"total": "1180.60"}, "0.60"),  # not printed on the invoice
        ({"total": "1179.50"}, "-0.50"),
    ],
)
def test_round_off_gets_its_own_ledger(changes, round_off):
    item = voucher(**changes)
    assert lines(item)["Round Off"] == Decimal(round_off)
    assert sum(lines(item).values()) == 0


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"total": "1500.00"}, "differ from the total by 320.00"),
        ({"vendor_name": None}, "missing"),
        ({"total": None}, "missing"),
        ({"vendor_name": "Cash"}, "another ledger"),
        ({"vendor_name": "input  cgst"}, "another ledger"),
        ({"taxable_value": "-1000.00", "total": "-820.00"}, "negative"),
    ],
)
def test_invoices_that_cannot_be_written_are_explained(changes, reason):
    assert reason in voucher(**changes)


def rows(*changes):
    return [(uuid.uuid4(), "a.pdf", VALUES | change) for change in changes]


def test_vouchers_balance_and_special_characters_survive():
    settings = Settings()
    vouchers, skipped = tally.build_vouchers(
        rows({"vendor_name": 'A & B <Steel> "Works"\x00\x08'}, {"total": "1180.25"}),
        None,
        None,
        settings,
    )
    assert not skipped
    root = ET.fromstring(tally.vouchers_xml(vouchers, settings))  # noqa: S314 - our own file
    assert root.findtext("BODY/IMPORTDATA/REQUESTDESC/REPORTNAME") == "Vouchers"
    found = list(root.iter("VOUCHER"))
    assert len(found) == 2
    for item in found:
        amounts = item.findall("ALLLEDGERENTRIES.LIST/AMOUNT")
        assert sum(Decimal(amount.text) for amount in amounts) == 0
        for line in item.findall("ALLLEDGERENTRIES.LIST"):
            debit = Decimal(line.findtext("AMOUNT")) < 0
            assert line.findtext("ISDEEMEDPOSITIVE") == ("Yes" if debit else "No")
        assert item.findtext("DATE") == "20260422"
        assert item.get("REMOTEID") == item.findtext("GUID")
    assert 'A & B <Steel> "Works"' in {item.findtext("PARTYLEDGERNAME") for item in found}


def test_masters_list_every_ledger_once(monkeypatch):
    monkeypatch.setenv("TALLY_PURCHASE_LEDGER", "Local Purchases")
    monkeypatch.setenv("TALLY_COMPANY", "Demo Co")
    settings = Settings()
    vouchers, _ = tally.build_vouchers(rows({}, {}), None, None, settings)
    root = ET.fromstring(tally.masters_xml(vouchers, settings))  # noqa: S314 - our own file
    found = [(item.findtext("NAME"), item.findtext("PARENT")) for item in root.iter("LEDGER")]
    assert found == [
        ("Sharma Traders", "Sundry Creditors"),
        ("Local Purchases", "Purchase Accounts"),
        ("Input CGST", "Duties & Taxes"),
        ("Input SGST", "Duties & Taxes"),
    ]
    assert next(root.iter("SVCURRENTCOMPANY")).text == "Demo Co"


def test_download_only_approved_invoices_in_the_date_range(client):
    label = make_label()
    use(client, FakeProvider(answer=json.dumps(label)))
    files = {"file": ("a.pdf", render_pdf(label, 0))}
    assert client.post("/invoices", files=files, headers=HEADERS).json()["status"] == "approved"

    def get(path, **params):
        return client.get(path, params=params, headers=HEADERS)

    assert get("/exports/tally/summary").json() == {"included": 1, "skipped": []}
    response = get("/exports/tally", part="vouchers")
    assert response.headers["content-disposition"].endswith('"tally-vouchers.xml"')
    assert label["invoice_number"] in response.text
    assert get("/exports/tally", part="masters").status_code == 200
    assert get("/exports/tally", part="vouchers", to="2000-01-01").status_code == 404
    assert (
        get("/exports/tally/summary", **{"from": "2030-01-01", "to": "2020-01-01"}).status_code
        == 422
    )
    assert client.get("/exports/tally?part=vouchers").status_code == 401
