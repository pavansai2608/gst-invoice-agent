import json
from pathlib import Path

from backend.config import get_settings
from finetune.data.generate import render_pdf
from tests.test_invoices import HEADERS, FakeProvider, make_label, use
from tests.test_invoices import client as client  # noqa: F401 - shared fixture


def approved_invoice(client):
    label = make_label()
    use(client, FakeProvider(answer=json.dumps(label)))
    files = {"file": ("a.pdf", render_pdf(label, 0))}
    body = client.post("/invoices", files=files, headers=HEADERS).json()
    assert body["status"] == "approved"
    return body, label


def pending(client):
    return client.get("/exports/pending", headers=HEADERS).json()


def test_export_once(client):
    invoice, label = approved_invoice(client)
    client.app.state.settings.google_sheet_id = "sheet-123"
    [row] = pending(client)
    assert row["invoice_id"] == invoice["id"]
    assert row["spreadsheet_id"] == "sheet-123"
    assert row["total"] == float(label["total"])
    url = f"/invoices/{invoice['id']}/exported"
    first = client.post(url, headers=HEADERS).json()
    assert client.post(url, headers=HEADERS).json() == first
    assert pending(client) == []


def test_nothing_is_pending_without_a_sheet(client):
    approved_invoice(client)
    assert pending(client) == []
    assert client.get("/exports/pending").status_code == 401


def send_from(client, sender):
    label = make_label()
    use(client, FakeProvider(answer=json.dumps(label)))
    return client.post(
        "/invoices/email",
        files={"file": ("a.pdf", render_pdf(label, 0))},
        data={"sender": sender},
        headers=HEADERS,
    )


def test_only_allow_listed_senders(client):
    assert send_from(client, "stranger@example.com").status_code == 403
    assert send_from(client, "").status_code == 403
    client.app.state.settings.allowed_senders = "Vendor@Example.com, other@example.com"
    assert send_from(client, "stranger@example.com").status_code == 403
    assert send_from(client, "").status_code == 403
    no_field = client.post("/invoices/email", files={"file": ("a.pdf", b"%PDF-")}, headers=HEADERS)
    assert no_field.status_code == 403
    assert send_from(client, "vendor@example.com").status_code == 201
    get_settings.cache_clear()


def test_workflow_files_hold_no_secrets_or_addresses():
    for path in Path(__file__).resolve().parents[1].glob("n8n/*.json"):
        text = path.read_text()
        for node in json.loads(text)["nodes"]:
            for credential in node.get("credentials", {}).values():
                assert set(credential) == {"id", "name"}
        assert "@gmail" not in text and "X-API-Key" not in text
