"""API, migrations and constraints against a real Postgres. The model is faked.

Set TEST_POSTGRES_PORT (and optionally HOST, USER, PASSWORD, DB) to run:
    uv run pytest -m integration
"""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.api import main
from backend.config import get_settings
from finetune.data.generate import render_pdf
from tests.test_invoices import HEADERS, FakeProvider, make_label, upload, use

pytestmark = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def client(monkeypatch):
    port = os.environ.get("TEST_POSTGRES_PORT")
    if not port:
        pytest.skip("SKIPPED: set TEST_POSTGRES_PORT to run against a real Postgres.")
    monkeypatch.setenv("POSTGRES_PORT", port)
    for name in ("USER", "PASSWORD", "DB"):
        monkeypatch.setenv(f"POSTGRES_{name}", os.environ.get(f"TEST_POSTGRES_{name}", "test"))
    get_settings.cache_clear()
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "backend/db/migrations"))
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    with TestClient(main.create_app()) as test_client:
        yield test_client


def test_upload_review_and_duplicate_protection(client):
    assert client.get("/health").json() == {"status": "ok", "database": "up"}
    label = make_label()
    use(client, FakeProvider(answer=json.dumps(label | {"total": "1.00"})))
    flagged = upload(client, render_pdf(label, 0)).json()
    assert flagged["status"] == "needs_review"

    url = f"/invoices/{flagged['id']}/approve"
    approved = client.post(url, json={"data": label}, headers=HEADERS)
    assert approved.json()["status"] == "approved"
    assert approved.json()["history"][0]["changes"]["total"]["old"] == "1.00"

    use(client, FakeProvider("other", json.dumps(label)))
    copy = upload(client, render_pdf(label, 1)).json()
    body = {"data": label, "override_reason": "force it"}
    refused = client.post(f"/invoices/{copy['id']}/approve", json=body, headers=HEADERS)
    assert refused.status_code == 409


def test_two_people_cannot_decide_the_same_invoice(client):
    """Without a row lock both would be told their decision was saved."""
    label = make_label()
    use(client, FakeProvider(answer=json.dumps(label | {"total": "1.00"})))
    for layout in range(2):
        for seed in range(2, 10):
            other = make_label(seed)
            use(client, FakeProvider(answer=json.dumps(other | {"total": "1.00"})))
            invoice = upload(client, render_pdf(other, layout)).json()
            url = f"/invoices/{invoice['id']}"
            forced = {"data": other, "override_reason": "checked by hand"}
            with ThreadPoolExecutor(2) as pool:
                approve = pool.submit(client.post, f"{url}/approve", json=forced, headers=HEADERS)
                reject = pool.submit(
                    client.post, f"{url}/reject", json={"reason": "not ours"}, headers=HEADERS
                )
            assert 409 in (approve.result().status_code, reject.result().status_code)
            assert len(client.get(url, headers=HEADERS).json()["history"]) <= 1


def test_a_very_long_invoice_number_is_stored(client):
    label = make_label() | {"invoice_number": "9" * 5000}
    use(client, FakeProvider(answer=json.dumps(label)))
    stored = upload(client, render_pdf(make_label(), 0))
    assert stored.status_code == 201
    assert "number_format" in [issue["code"] for issue in stored.json()["issues"]]
