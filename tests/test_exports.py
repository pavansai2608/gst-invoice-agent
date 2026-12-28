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


def test_intake_workflow_does_not_lose_files_silently():
    path = Path(__file__).resolve().parents[1] / "n8n/workflow-a-intake.json"
    workflow = json.loads(path.read_text())
    nodes = {node["name"]: node for node in workflow["nodes"]}
    send = nodes["Send to backend"]
    assert send["retryOnFail"]
    assert send["parameters"]["options"]["batching"]["batch"] == {
        "batchSize": 1,
        "batchInterval": 2000,
    }
    [[after]] = workflow["connections"]["Send to backend"]["main"]
    assert "throw new Error" in nodes[after["node"]]["parameters"]["jsCode"]
    assert "file.fileName" in nodes["One item per attachment"]["parameters"]["jsCode"]
    # n8n hangs if a form value is a boolean instead of text.
    fields = {field["name"]: field for field in send["parameters"]["bodyParameters"]["parameters"]}
    assert fields["verified"]["value"] == "={{ String($json.verified) }}"


def test_email_from_an_unverified_address_is_never_auto_approved(client):
    """Also not after a failed read: the warning is kept until a person decides."""
    client.app.state.settings.allowed_senders = "vendor@example.com"
    label = make_label()

    def send(layout, **extra):
        files = {"file": ("a.pdf", render_pdf(label, layout))}
        data = {"sender": "vendor@example.com"} | extra
        return client.post("/invoices/email", files=files, data=data, headers=HEADERS).json()

    use(client, FakeProvider(error="Model is down."))
    failed = send(0)
    assert failed["status"] == "failed"
    use(client, FakeProvider(answer=json.dumps(label)))
    read = client.post(f"/invoices/{failed['id']}/retry", headers=HEADERS).json()
    assert read["status"] == "needs_review"
    assert [issue["code"] for issue in read["issues"]] == ["unverified_sender"]
    url = f"/invoices/{read['id']}/reject"
    client.post(url, json={"reason": "forged"}, headers=HEADERS)
    assert send(1, verified="true")["status"] == "approved"
    get_settings.cache_clear()
