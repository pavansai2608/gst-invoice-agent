"""Cases found in the full review: each one was wrong before its fix."""

import json
from datetime import date, timedelta

import pytest
from sqlalchemy.orm import Session

from backend.api import invoices
from backend.db.models import Invoice
from backend.extraction import service
from backend.extraction.schema import InvoiceData, parse_amount
from backend.validation.duplicates import dedupe_key
from backend.validation.rules import validate
from finetune.data.generate import render_pdf
from tests.conftest import TEST_ENV
from tests.test_invoices import HEADERS, FakeProvider, make_label, upload, use
from tests.test_invoices import client as client  # noqa: F401 - shared fixture


def codes(text: str = "", **changes) -> set[str]:
    data = InvoiceData.model_validate(make_label() | changes)
    result = validate(data, text, TEST_ENV["COMPANY_GSTIN"], 1)
    return {issue.code for issue in result.issues}


def test_a_normal_invoice_passes_the_document_checks():
    assert codes("TAX INVOICE") == set()
    assert codes(invoice_date=(date.today() + timedelta(days=1)).isoformat()) == set()


@pytest.mark.parametrize("title", ["CREDIT NOTE", "Debit  Note", "Proforma Invoice", "PRO-FORMA"])
def test_other_documents_go_to_review(title):
    assert codes(title) == {"not_an_invoice"}


def test_future_date_and_impossible_invoice_number_go_to_review():
    assert codes(invoice_date=(date.today() + timedelta(days=2)).isoformat()) == {"future_date"}
    assert codes(invoice_number="A" * 17) == {"number_format"}
    assert codes(invoice_number="INV#7") == {"number_format"}
    assert codes(invoice_number="INV / 26-27 / 7") == set()


def test_negative_amounts_go_to_review():
    label = make_label()
    names = ("taxable_value", "cgst", "sgst", "igst", "total")
    changes = {name: f"-{label[name]}" for name in names if label[name]}
    changes["line_items"] = [
        line | {"quantity": f"-{line['quantity']}", "taxable_value": f"-{line['taxable_value']}"}
        for line in label["line_items"]
    ]
    assert codes(**changes) == {"negative"}


def test_absurd_amounts_are_unreadable():
    assert parse_amount("1E+400") is None
    assert parse_amount("1000000000000") is None
    assert parse_amount("99,99,99,999.99") is not None


def test_a_very_long_invoice_number_still_fits_the_database():
    long = InvoiceData.model_validate(make_label() | {"invoice_number": "9" * 5000})
    other = InvoiceData.model_validate(make_label() | {"invoice_number": "9" * 5001})
    assert len(dedupe_key(long)) <= 200
    assert dedupe_key(long) != dedupe_key(other)


def test_body_without_a_length_is_stopped_at_the_limit(client):
    sent = 0

    def endless():
        nonlocal sent
        yield b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.pdf"\r\n\r\n'
        for _ in range(40):
            sent += 1
            yield b"0" * 1024 * 1024
        yield b"\r\n--x--\r\n"

    headers = {"Content-Type": "multipart/form-data; boundary=x"}
    response = client.post("/invoices", content=endless(), headers=headers)
    assert response.status_code == 413
    huge = client.post("/invoices", content=b"0" * 11 * 1024 * 1024, headers=headers)
    assert huge.status_code == 413


def test_a_failed_invoice_can_be_read_again(client):
    label = make_label()
    use(client, FakeProvider(error="Model is down."))
    failed = upload(client, render_pdf(label, 0)).json()
    url = f"/invoices/{failed['id']}/retry"
    assert client.post(url).status_code == 401
    still_down = client.post(url, headers=HEADERS)
    assert (still_down.status_code, still_down.json()["status"]) == (502, "failed")
    use(client, FakeProvider(answer=json.dumps(label)))
    read = client.post(url, headers=HEADERS)
    assert (read.status_code, read.json()["status"]) == (200, "approved")
    assert client.post(url, headers=HEADERS).status_code == 409


def test_losing_an_approval_race_keeps_the_values_that_were_read(client, monkeypatch):
    """The other copy is approved after the duplicate check but before this one is saved."""
    label = make_label()
    use(client, FakeProvider("one", error="Model is down."))
    failed = upload(client, render_pdf(label, 1)).json()
    use(client, FakeProvider(answer=json.dumps(label)))
    upload(client, render_pdf(label, 0))
    real_check = service.check

    def check_before_the_other_copy(session, invoice, *arguments):
        result = real_check(session, invoice, *arguments)
        invoice.status, invoice.issues = "approved", []
        return result

    monkeypatch.setattr(service, "check", check_before_the_other_copy)
    url = f"/invoices/{failed['id']}/retry"
    body = client.post(url, headers=HEADERS).json()
    assert body["status"] == "needs_review"
    assert body["extraction"]["total"] == label["total"]
    assert [issue["code"] for issue in body["issues"]] == ["duplicate"]


def test_changes_lock_the_invoice_row(client, monkeypatch):
    """SQLite ignores row locks, so this checks the request; Postgres proves it (integration)."""
    asked = []
    real_get = Session.get

    def get(self, entity, key, **options):
        if entity is Invoice:
            asked.append(bool(options.get("with_for_update")))
        return real_get(self, entity, key, **options)

    label = make_label()
    use(client, FakeProvider(answer=json.dumps(label | {"total": "1.00"})))
    invoice = upload(client, render_pdf(label, 0)).json()
    monkeypatch.setattr(invoices.Session, "get", get)
    url = f"/invoices/{invoice['id']}"
    client.post(f"{url}/approve", json={"data": label}, headers=HEADERS)
    client.post(f"{url}/reject", json={"reason": "too late"}, headers=HEADERS)
    client.post(f"{url}/retry", headers=HEADERS)
    assert asked == [True, True, True]
