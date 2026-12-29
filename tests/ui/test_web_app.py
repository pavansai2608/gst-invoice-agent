"""The web app in a real browser, against the real backend with a fake model.

Needs the built app (`npm run build` in frontend/). No model key and no Postgres.
"""

import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import expect
from sqlalchemy import create_engine

from backend.api import main
from backend.db.models import Base
from finetune.data.generate import render_pdf
from tests.conftest import TEST_ENV
from tests.test_invoices import FakeProvider, make_label

pytestmark = pytest.mark.ui

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
SERVER = FRONTEND / ".next" / "standalone" / "server.js"
PASSWORD = "a-long-test-password"


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def wait_for(check, what: str) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            if check():
                return
        except OSError:
            pass
        time.sleep(0.1)
    raise AssertionError(f"{what} did not start")


@pytest.fixture
def backend(tmp_path):
    app = main.create_app()
    server = uvicorn.Server(uvicorn.Config(app, port=free_port(), log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    wait_for(lambda: server.started, "The backend")
    engine = create_engine(f"sqlite:///{tmp_path}/ui.db", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    app.state.engine = engine
    app.state.url = f"http://127.0.0.1:{server.config.port}"
    yield app
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture
def start_web(backend):
    """Start the built app, with or without a password."""
    if not SERVER.exists():
        pytest.skip("SKIPPED: the web app is not built (npm run build in frontend/).")
    static = SERVER.parent / ".next" / "static"
    shutil.copytree(FRONTEND / ".next" / "static", static, dirs_exist_ok=True)
    shutil.copytree(FRONTEND / "public", SERVER.parent / "public", dirs_exist_ok=True)
    running = []

    def start(password: str = "", **settings: str) -> str:
        port = free_port()
        env = {
            "PATH": os.environ["PATH"],
            "BACKEND_URL": backend.state.url,
            "API_KEY": TEST_ENV["API_KEY"],
            "REVIEW_PASSWORD": password,
            "HOSTNAME": "127.0.0.1",
            "PORT": str(port),
            **settings,
        }
        process = subprocess.Popen(["node", str(SERVER)], env=env, cwd=SERVER.parent)  # noqa: S603, S607
        running.append(process)
        url = f"http://127.0.0.1:{port}"
        wait_for(lambda: urllib.request.urlopen(f"{url}/api/health").status == 200, "The web app")  # noqa: S310
        return url

    yield start
    for process in running:
        process.terminate()
        process.wait(timeout=10)


def reads(backend, label: dict | None, **changes) -> None:
    """What the fake model answers from now on. No label means it fails."""
    if label is None:
        provider = FakeProvider(error="timeout")
    else:
        provider = FakeProvider(answer=json.dumps(label | changes))
    backend.state.providers = [provider]


def add_invoice(page, name: str, data: bytes) -> None:
    file = {"name": name, "mimeType": "application/pdf", "buffer": data}
    page.get_by_label("Invoice file").set_input_files(files=[file])


def no_sideways_scroll(page) -> bool:
    return page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )


def test_nothing_is_shown_without_signing_in(backend, start_web, page):
    url = start_web(PASSWORD)
    page.goto(f"{url}/approved")
    expect(page.get_by_label("Password")).to_be_visible()
    expect(page.get_by_text("To review")).to_have_count(0)
    for path in ("/api/tally?part=vouchers", "/api/invoices/x/pages/1"):
        assert page.request.get(url + path).status == 401

    page.get_by_label("Password").fill("wrong password")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("alert").filter(has_text="Wrong password.")).to_be_visible()

    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", name="To review")).to_be_visible()

    page.get_by_role("button", name="Sign out").click()
    expect(page.get_by_label("Password")).to_be_visible()
    page.goto(url)
    expect(page.get_by_label("Password")).to_be_visible()


def test_correct_approve_and_download_for_tally(backend, start_web, page):
    url = start_web()
    label = make_label()
    reads(backend, label, total="1.00")
    page.goto(url)
    expect(page.get_by_text("Nothing to review.")).to_be_visible()

    add_invoice(page, "bill.pdf", render_pdf(label, 0))
    total = page.get_by_label("Total", exact=True)
    expect(total).to_have_value("1.00")
    expect(total).to_have_accessible_description(
        "Taxable value plus taxes does not equal the total."
    )
    expect(page.get_by_alt_text("Page 1 of the invoice")).to_have_js_property("complete", True)
    assert page.get_by_alt_text("Page 1 of the invoice").evaluate("image => image.naturalWidth") > 0

    # Still wrong: refused until a reason is given. Unreadable text never reaches the backend.
    total.fill("12o")
    page.get_by_role("button", name="Approve").click()
    expect(total).to_have_accessible_description("Enter a number.")
    total.fill("2.00")
    page.get_by_role("button", name="Approve").click()
    expect(page.get_by_role("alert").filter(has_text="Checks still fail")).to_be_visible()

    total.fill(label["total"])
    page.get_by_role("button", name="Approve").click()
    expect(page.get_by_text("Approved.")).to_be_visible()
    expect(page.get_by_text("Nothing to review.")).to_be_visible()

    page.get_by_role("link", name="Approved").click()
    expect(page.get_by_text("1 invoice will be in the files.")).to_be_visible()
    with page.expect_download() as download:
        page.get_by_role("link", name="Download purchase vouchers").click()
    text = Path(download.value.path()).read_text()
    assert f"<REFERENCE>{label['invoice_number']}</REFERENCE>" in text

    page.get_by_label("to", exact=True).fill("2000-01-01")
    page.get_by_role("button", name="Show").click()
    expect(page.get_by_text("0 invoices will be in the files.")).to_be_visible()
    expect(page.get_by_text("No approved invoice has a date in this range.")).to_be_visible()


def test_reject_needs_a_reason(backend, start_web, page):
    url = start_web()
    label = make_label(2)
    reads(backend, label, total="1.00")
    page.goto(url)
    add_invoice(page, "bill.pdf", render_pdf(label, 0))
    page.get_by_role("button", name="Reject", exact=True).click()
    page.get_by_role("button", name="Reject invoice").click()
    expect(page.get_by_text("Write at least 3 characters.")).to_be_visible()
    page.get_by_label("Reason", exact=True).fill("Not our bill")
    page.get_by_role("button", name="Reject invoice").click()
    expect(page.get_by_text("Rejected.")).to_be_visible()
    expect(page.get_by_text("Nothing to review.")).to_be_visible()


def test_a_file_nobody_could_read_can_be_read_again(backend, start_web, page):
    url = start_web()
    label = make_label(3)
    name = "<img src=x onerror=alert(1)>.pdf"
    reads(backend, None)
    page.goto(url)
    add_invoice(page, name, render_pdf(label, 0))
    expect(page.get_by_role("heading", name="Could not be read (1)")).to_be_visible()
    expect(page.get_by_role("link", name=name)).to_be_visible()  # shown as text, not as markup

    reads(backend, label, total="1.00")
    page.get_by_role("button", name="Read again").click()
    expect(page.get_by_role("heading", name="Could not be read (1)")).to_have_count(0)
    expect(page.get_by_role("table").get_by_role("row")).to_have_count(2)


def test_phone_layout_has_no_sideways_scroll(backend, start_web, page):
    url = start_web()
    label = make_label(4)
    reads(backend, label, total="1.00", vendor_name="Sri Venkateswara Traders and Sons " * 3)
    page.set_viewport_size({"width": 360, "height": 740})
    page.goto(url)
    add_invoice(page, "a-very-long-file-name-" * 6 + ".pdf", render_pdf(label, 0))
    expect(page.get_by_role("button", name="Approve")).to_be_in_viewport()
    assert no_sideways_scroll(page)
    page.get_by_role("button", name="Document").click()
    expect(page.get_by_alt_text("Page 1 of the invoice")).to_be_visible()
    for path in ("/", "/approved"):
        page.goto(url + path)
        expect(page.get_by_role("heading", level=1)).to_be_visible()
        assert no_sideways_scroll(page), path


def test_an_example_invoice_can_be_tried_on_the_demo(backend, start_web, page):
    url = start_web(PUBLIC_DEMO="true")
    label = make_label(5)
    reads(backend, label, total="1.00")
    page.goto(url)
    page.get_by_role("button", name="Try an example invoice").click()
    expect(page.get_by_alt_text("Page 1 of the invoice")).to_be_visible()
    filename = page.get_by_text(re.compile(r"^synthetic_example_[1-5]\.(pdf|jpg)$"))
    expect(filename).to_be_visible()


def test_examples_are_only_offered_on_the_demo(backend, start_web, page):
    url = start_web()
    page.goto(url)
    expect(page.get_by_role("button", name="Choose file")).to_be_visible()
    expect(page.get_by_role("button", name="Try an example invoice")).to_have_count(0)
