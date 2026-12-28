"""A real MCP client starts the server over stdio and uses all three tools."""

import random
import sys

import anyio
import pytest
from mcp import Client, StdioServerParameters

from finetune.data.generate import make_invoice, render_pdf
from tests.e2e.conftest import ROOT

pytestmark = pytest.mark.e2e


def test_real_client_lists_and_calls_all_tools(stack, seed, tmp_path):
    label = make_invoice(random.Random(seed), seed % 10_000, stack["settings"].company_gstin)
    (tmp_path / "mcp.pdf").write_bytes(render_pdf(label | {"total": "1.00"}, 0))
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        cwd=str(ROOT),
        env={"MCP_INBOX_DIR": str(tmp_path)},
    )

    async def run():
        async with Client(server, read_timeout_seconds=200) as client:
            names = sorted(tool.name for tool in (await client.list_tools()).tools)
            processed = await client.call_tool("process_invoice", {"file_name": "mcp.pdf"})
            invoice_id = processed.structured_content["id"]
            fetched = await client.call_tool("get_invoice", {"invoice_id": invoice_id})
            flagged = await client.call_tool("list_flagged", {"limit": 200})
            return names, invoice_id, fetched, flagged

    names, invoice_id, fetched, flagged = anyio.run(run)
    print("tools:", names, "| status:", fetched.structured_content["status"])
    assert names == ["get_invoice", "list_flagged", "process_invoice"]
    assert fetched.structured_content["status"] == "needs_review"
    assert invoice_id in {row["id"] for row in flagged.structured_content["result"]}
