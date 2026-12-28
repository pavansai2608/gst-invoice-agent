import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from finetune.data.generate import render_pdf
from review_app import client as backend
from tests.test_invoices import HEADERS, FakeProvider, make_label, upload, use
from tests.test_invoices import client as client  # noqa: F401 - shared fixture

APP = str(Path(__file__).resolve().parents[1] / "review_app" / "app.py")


def flagged_invoice(client, seed=1):
    """An invoice whose total was read wrongly."""
    label = make_label(seed)
    use(client, FakeProvider(answer=json.dumps(label | {"total": "1.00"})))
    body = upload(client, render_pdf(label, 0)).json()
    assert body["status"] == "needs_review"
    return body, label


def approve(client, invoice_id, data, reason=None):
    body = {"data": data, "override_reason": reason}
    return client.post(f"/invoices/{invoice_id}/approve", json=body, headers=HEADERS)


def test_correct_and_approve_records_history(client):
    invoice, label = flagged_invoice(client)
    response = approve(client, invoice["id"], label)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "approved"
    assert body["issues"] == []
    assert body["history"][0]["changes"]["total"] == {"old": "1.00", "new": label["total"]}


def test_still_wrong_needs_an_override_reason(client):
    invoice, label = flagged_invoice(client)
    wrong = label | {"total": "2.00"}
    refused = approve(client, invoice["id"], wrong)
    assert refused.status_code == 409
    assert refused.json()["detail"]["issues"][0]["code"] == "total_math"
    stored = client.get(f"/invoices/{invoice['id']}", headers=HEADERS).json()
    assert (stored["status"], stored["extraction"]["total"]) == ("needs_review", "1.00")
    accepted = approve(client, invoice["id"], wrong, "Vendor confirmed by phone")
    assert accepted.json()["status"] == "approved"
    assert accepted.json()["history"][0]["reason"] == "Vendor confirmed by phone"


def test_unreadable_typed_value_is_not_silently_dropped(client):
    invoice, label = flagged_invoice(client)
    response = approve(client, invoice["id"], label | {"total": "12o"}, "because")
    assert response.status_code == 422
    assert "total" in response.json()["detail"]


def test_reject_then_no_further_changes(client):
    invoice, label = flagged_invoice(client)
    url = f"/invoices/{invoice['id']}/reject"
    assert client.post(url, json={"reason": ""}, headers=HEADERS).status_code == 422
    rejected = client.post(url, json={"reason": "Not ours"}, headers=HEADERS)
    assert rejected.json()["status"] == "rejected"
    assert approve(client, invoice["id"], label).status_code == 409


def test_override_cannot_approve_a_second_copy(client):
    label = make_label()
    use(client, FakeProvider(answer=json.dumps(label)))
    upload(client, render_pdf(label, 0))
    use(client, FakeProvider("other", json.dumps(label)))
    copy = upload(client, render_pdf(label, 1)).json()
    response = approve(client, copy["id"], label, "force it")
    assert response.status_code == 409
    assert "already approved" in response.json()["detail"]["message"]


def test_list_filter_and_file_download(client):
    invoice, _ = flagged_invoice(client)
    listed = client.get("/invoices?status=needs_review", headers=HEADERS).json()
    assert [item["id"] for item in listed] == [invoice["id"]]
    assert client.get("/invoices?status=approved", headers=HEADERS).json() == []
    file = client.get(f"/invoices/{invoice['id']}/file", headers=HEADERS)
    assert file.content.startswith(b"%PDF-")
    assert file.headers["content-disposition"] == "attachment"
    assert client.get(f"/invoices/{invoice['id']}/file").status_code == 401


@pytest.fixture
def screen(monkeypatch):
    """The review screen with the backend calls replaced."""
    label = make_label()
    invoice = {
        "id": "11111111-2222-3333-4444-555555555555",
        "filename": "a.pdf",
        "extraction": label,
        "confidence": {"total": 0.3},
        "issues": [{"message": "Totals do not add up."}],
    }
    calls = []
    monkeypatch.setattr(backend, "flagged", lambda: [invoice])
    monkeypatch.setattr(backend, "failed", lambda: [])
    monkeypatch.setattr(backend, "original_file", lambda _: render_pdf(label, 0))
    monkeypatch.setattr(backend, "approve", lambda *args: calls.append(args))
    return AppTest.from_file(APP, default_timeout=30), calls, label


def test_screen_marks_doubtful_fields_and_sends_corrections(screen):
    app, calls, label = screen
    app.run()
    total = next(
        box for box in app.text_input if "total" in box.label and "taxable" not in box.label
    )
    assert "check this" in total.label
    assert app.warning[0].value == "Totals do not add up."
    total.set_value("42.00")
    next(button for button in app.button if button.label == "Approve").click().run()
    invoice_id, data, reason = calls[0]
    assert data["total"] == "42.00"
    assert data["line_items"] == label["line_items"]
    assert reason is None


def test_screen_lists_unreadable_files_and_reads_them_again(screen, monkeypatch):
    app, _, _ = screen
    name = "![x](https://example.com/x.png).pdf"
    unread = {"id": "99999999-aaaa", "filename": name, "error": "Gemini call failed"}
    retried = []
    monkeypatch.setattr(backend, "flagged", lambda: [])
    monkeypatch.setattr(backend, "failed", lambda: [] if retried else [unread])
    monkeypatch.setattr(backend, "retry", retried.append)
    app.run()
    unread_list = next(box for box in app.expander if "could not be read" in box.label)
    assert name in unread_list.text[0].value
    assert not unread_list.markdown
    unread_list.button[0].click().run()
    assert retried == ["99999999-aaaa"]
    assert not any("could not be read" in box.label for box in app.expander)


def test_screen_shows_nothing_until_the_password_is_right(screen, monkeypatch):
    app, _, _ = screen
    asked = []
    monkeypatch.setenv("REVIEW_PASSWORD", "a-long-demo-password")
    monkeypatch.setattr(backend, "flagged", lambda: asked.append(1) or [])
    app.run()
    assert [box.label for box in app.text_input] == ["Password"]
    assert not app.selectbox and not app.expander and not app.warning
    app.text_input[0].set_value("wrong")
    app.button[0].click().run()
    assert app.error[0].value == "Wrong password."
    assert not asked and not app.expander
    app.text_input[0].set_value("a-long-demo-password")
    app.button[0].click().run()
    assert asked
    assert "Password" not in [box.label for box in app.text_input]


def test_screen_uploads_a_file(screen, monkeypatch):
    app, _, label = screen
    sent = []

    def upload_file(name, data):
        sent.append((name, data))
        return {"status": "approved", "extraction": label}

    monkeypatch.setattr(backend, "upload", upload_file)
    app.run()
    app.file_uploader[0].set_value(("bill.pdf", b"%PDF-", "application/pdf"))
    next(button for button in app.button if button.label == "Read it").click().run()
    assert sent == [("bill.pdf", b"%PDF-")]
    assert "every check passed" in app.info[0].value
