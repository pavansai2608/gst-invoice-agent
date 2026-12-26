import anyio
import httpx
import pytest
from mcp import Client

from mcp_server.server import McpSettings, build_server

ID = "11111111-2222-3333-4444-555555555555"
RECORD = {"id": ID, "filename": "a.pdf", "status": "needs_review", "extraction": {"total": "1"}}


def backend(request: httpx.Request) -> httpx.Response:
    assert request.headers["X-API-Key"] == "k" * 20
    if request.method == "POST":
        return httpx.Response(201, json=RECORD)
    if request.url.path == "/invoices":
        return httpx.Response(200, json=[RECORD])
    if request.url.path.endswith(ID):
        return httpx.Response(200, json=RECORD)
    return httpx.Response(404, json={"detail": "Invoice not found."})


def unreachable(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("refused")


def call(tmp_path, name, arguments, handler=backend):
    settings = McpSettings(
        _env_file=None,
        api_key="k" * 20,
        backend_url="http://backend.test",
        mcp_inbox_dir=str(tmp_path / "inbox"),
    )

    async def run():
        server = build_server(settings, httpx.MockTransport(handler))
        async with Client(server) as client:
            return await client.call_tool(name, arguments)

    return anyio.run(run)


@pytest.fixture(autouse=True)
def inbox(tmp_path):
    (tmp_path / "inbox").mkdir()
    (tmp_path / "inbox" / "a.pdf").write_bytes(b"%PDF-1.4")
    (tmp_path / "secret.pdf").write_bytes(b"%PDF-secret")


def test_three_tools_work(tmp_path):
    assert not call(tmp_path, "process_invoice", {"file_name": "a.pdf"}).is_error
    got = call(tmp_path, "get_invoice", {"invoice_id": ID})
    assert got.structured_content["status"] == "needs_review"
    listed = call(tmp_path, "list_flagged", {})
    assert listed.structured_content["result"][0]["id"] == ID


@pytest.mark.parametrize(
    "file_name", ["../secret.pdf", "/etc/hosts", "missing.pdf", "notes.txt", "."]
)
def test_files_outside_the_inbox_are_refused(tmp_path, file_name):
    assert call(tmp_path, "process_invoice", {"file_name": file_name}).is_error


def test_symlink_out_of_the_inbox_is_refused(tmp_path):
    (tmp_path / "inbox" / "link.pdf").symlink_to(tmp_path / "secret.pdf")
    assert call(tmp_path, "process_invoice", {"file_name": "link.pdf"}).is_error


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("get_invoice", {"invoice_id": "../../health"}),
        ("get_invoice", {"invoice_id": "00000000-0000-0000-0000-000000000000"}),
        ("list_flagged", {"limit": 5000}),
    ],
)
def test_bad_input_gives_a_clear_error(tmp_path, name, arguments):
    assert call(tmp_path, name, arguments).is_error


def test_stopped_backend_gives_a_clear_error(tmp_path):
    result = call(tmp_path, "list_flagged", {}, unreachable)
    assert result.is_error
    assert "Cannot reach the backend" in result.content[0].text
