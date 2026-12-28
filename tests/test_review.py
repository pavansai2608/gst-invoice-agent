import json

from finetune.data.generate import render_pdf
from tests.test_invoices import HEADERS, FakeProvider, make_label, upload, use
from tests.test_invoices import client as client  # noqa: F401 - shared fixture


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


def test_pages_are_served_as_pictures(client):
    invoice, _ = flagged_invoice(client)
    url = f"/invoices/{invoice['id']}/pages"
    assert client.get(url, headers=HEADERS).json() == {"pages": 1}
    page = client.get(f"{url}/1", headers=HEADERS)
    assert page.headers["content-type"] == "image/png"
    assert page.content.startswith(b"\x89PNG")
    assert client.get(f"{url}/2", headers=HEADERS).status_code == 404
    assert client.get(f"{url}/0", headers=HEADERS).status_code == 422
    assert client.get(f"{url}/1").status_code == 401


def test_list_filter_and_file_download(client):
    invoice, _ = flagged_invoice(client)
    listed = client.get("/invoices?status=needs_review", headers=HEADERS).json()
    assert [item["id"] for item in listed] == [invoice["id"]]
    assert client.get("/invoices?status=approved", headers=HEADERS).json() == []
    file = client.get(f"/invoices/{invoice['id']}/file", headers=HEADERS)
    assert file.content.startswith(b"%PDF-")
    assert file.headers["content-disposition"] == "attachment"
    assert client.get(f"/invoices/{invoice['id']}/file").status_code == 401
