"""Fetch 20 third-party synthetic invoices and convert their answer keys to our schema.

Source: https://huggingface.co/datasets/Divya52/indian-gst-invoices (CC BY 4.0).
Usage: uv run python evals/fetch_public.py
"""

import json
from collections import OrderedDict
from pathlib import Path

import httpx

BASE = "https://huggingface.co/datasets/Divya52/indian-gst-invoices/resolve/main/synthetic/"
FOLDER = Path(__file__).resolve().parent / "public_v1"
COUNT = 20


def pick(rows: list[dict]) -> list[dict]:
    """Test-split rows, taken in turn from every layout and image quality."""
    groups: OrderedDict[tuple, list[dict]] = OrderedDict()
    for row in sorted(rows, key=lambda r: (r["layout"], r["level"], r["file_name"])):
        if row["split"] == "test":
            groups.setdefault((row["layout"], row["level"]), []).append(row)
    ordered = [group[i] for i in range(COUNT) for group in groups.values() if i < len(group)]
    return ordered[:COUNT]


def convert(label: dict) -> dict:
    """Their label format to ours. Numbers stay numbers; scoring compares them by value."""

    def text(value):
        return None if value is None else str(value)

    totals = label["totals"]
    return {
        "supplier_gstin": label["supplier"]["gstin"],
        "vendor_name": label["supplier"]["name"],
        "buyer_gstin": label["buyer"]["gstin"],
        "invoice_number": label["invoice_number"],
        "invoice_date": label["invoice_date"],
        "place_of_supply": label["place_of_supply"],
        "line_items": [
            {
                "description": item["description"],
                "hsn_sac": item["hsn_sac"],
                "quantity": text(item["quantity"]),
                "unit_price": text(item["rate"]),
                "taxable_value": text(item["taxable_value"]),
                "tax_rate": text(item["gst_rate"]),
            }
            for item in label["line_items"]
        ],
        "taxable_value": text(totals["taxable_value"]),
        "cgst": text(totals["cgst"]),
        "sgst": text(totals["sgst"]),
        "igst": text(totals["igst"]),
        "cess": text(totals.get("cess")),
        "round_off": text(totals["round_off"]),
        "total": text(totals["grand_total"]),
    }


def main() -> None:
    FOLDER.mkdir(exist_ok=True)
    with httpx.Client(follow_redirects=True, timeout=90) as client:
        metadata = client.get(BASE + "metadata.jsonl").raise_for_status().text
        for row in pick([json.loads(line) for line in metadata.splitlines()]):
            path = FOLDER / Path(row["file_name"]).name
            if not path.exists():
                path.write_bytes(client.get(BASE + row["file_name"]).raise_for_status().content)
            label = row["label"]
            label = json.loads(label) if isinstance(label, str) else label
            path.with_suffix(".json").write_text(json.dumps(convert(label), indent=2) + "\n")
    print(f"{COUNT} invoices are in {FOLDER}")


if __name__ == "__main__":
    main()
