"""Make synthetic GST invoices with labels. Every company and number here is invented.

Usage: uv run python -m finetune.data.generate --count 10
"""

import argparse
import io
import json
import os
import random
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pypdfium2
from PIL import Image, ImageFilter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from backend.validation.gstin import check_digit

STATES = {"36": "Telangana", "29": "Karnataka", "27": "Maharashtra", "33": "Tamil Nadu"}
BUYER_STATE = "36"
VENDORS = [
    "Asha Stationery Mart", "Vindhya Hardware Traders", "Coromandel Packaging",
    "Nilgiri Office Systems", "Sahyadri Electricals", "Godavari Foods Supply",
]  # fmt: skip
ITEMS = [
    ("A4 copier paper", "4802"), ("Ball pens, box", "9608"), ("LED tube light", "9405"),
    ("Corrugated carton", "4819"), ("Extension board", "8536"), ("Steel fasteners", "7318"),
]  # fmt: skip
CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def make_gstin(rng: random.Random, state: str) -> str:
    letters = "".join(rng.choices("ABCDEFGHJKLMNPRSTUVWXYZ", k=5))
    body = f"{state}{letters}{rng.randint(0, 9999):04d}{rng.choice('ABCDEFGH')}1Z"
    return body + check_digit(body)


def make_invoice(rng: random.Random, index: int, buyer_gstin: str) -> dict:
    """Build the label. All amounts are calculated here, in Python."""
    state = rng.choice(list(STATES))
    lines, tax_total, taxable_total = [], Decimal(0), Decimal(0)
    for description, hsn in rng.sample(ITEMS, rng.randint(1, 4)):
        quantity = Decimal(rng.randint(1, 20))
        unit_price = money(Decimal(rng.randint(2000, 90000)) / 100)
        taxable = money(quantity * unit_price)
        rate = Decimal(rng.choice([5, 18]))
        lines.append(
            {
                "description": description,
                "hsn_sac": hsn,
                "quantity": str(quantity),
                "unit_price": str(unit_price),
                "taxable_value": str(taxable),
                "tax_rate": str(rate),
            }
        )
        taxable_total += taxable
        tax_total += taxable * rate / 100
    intra = state == BUYER_STATE
    cgst = money(tax_total / 2) if intra else Decimal("0.00")
    igst = Decimal("0.00") if intra else money(tax_total)
    exact = taxable_total + 2 * cgst + igst
    total = money(exact.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return {
        "supplier_gstin": make_gstin(rng, state),
        "vendor_name": rng.choice(VENDORS),
        "buyer_gstin": buyer_gstin,
        "invoice_number": f"SYN/{index:04d}/{rng.randint(100, 999)}",
        "invoice_date": str(date(2025, 10, 1) + timedelta(days=rng.randint(0, 420))),
        "place_of_supply": STATES[BUYER_STATE],
        "line_items": lines,
        "taxable_value": str(money(taxable_total)),
        "cgst": str(cgst) if intra else None,
        "sgst": str(cgst) if intra else None,
        "igst": None if intra else str(igst),
        "cess": None,
        "round_off": str(money(total - exact)),
        "total": str(total),
    }


def _totals(label: dict) -> list[tuple[str, str]]:
    names = [
        ("Taxable value", "taxable_value"), ("CGST", "cgst"), ("SGST", "sgst"),
        ("IGST", "igst"), ("Round off", "round_off"), ("Total amount", "total"),
    ]  # fmt: skip
    return [(title, label[key]) for title, key in names if label[key] is not None]


def render_pdf(label: dict, layout: int, note: str | None = None) -> bytes:
    """Draw the invoice in one of three layouts. `note` adds free text, used for tests."""
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=A4)
    width, height = A4
    font = ("Helvetica", "Times-Roman", "Courier")[layout]
    bold = ("Helvetica-Bold", "Times-Bold", "Courier-Bold")[layout]
    left, y = 40, height - 50

    def write(text: str, x: float = left, size: int = 10, face: str = font) -> None:
        canvas.setFont(face, size)
        canvas.drawString(x, y, text)

    write("TAX INVOICE", x=(left, width / 2 - 40, width - 170)[layout], size=14, face=bold)
    y -= 26
    write(label["vendor_name"], size=12, face=bold)
    y -= 15
    write(f"GSTIN: {label['supplier_gstin']}")
    y -= 24
    shown_date = date.fromisoformat(label["invoice_date"]).strftime(
        ("%d-%m-%Y", "%d/%m/%Y", "%d %b %Y")[layout]
    )
    for line in (
        f"Invoice No: {label['invoice_number']}",
        f"Invoice Date: {shown_date}",
        f"Buyer GSTIN: {label['buyer_gstin']}",
        f"Place of Supply: {label['place_of_supply']}",
    ):
        write(line)
        y -= 15
    y -= 12
    columns = (40, 200, 260, 320, 400, 500)
    headings = ("Description", "HSN", "Qty", "Rate", "Taxable", "GST %")
    for x, heading in zip(columns, headings, strict=True):
        write(heading, x=x, face=bold)
    y -= 6
    canvas.line(left, y, width - 40, y)
    y -= 14
    keys = ("description", "hsn_sac", "quantity", "unit_price", "taxable_value", "tax_rate")
    for item in label["line_items"]:
        for x, key in zip(columns, keys, strict=True):
            write(item[key], x=x)
        y -= 16
    y -= 12
    label_x = (340, 340, 40)[layout]
    for title, value in _totals(label):
        write(title, x=label_x, face=bold if title == "Total amount" else font)
        write(value, x=label_x + 130)
        y -= 16
    if note:
        y -= 20
        write(note, size=9)
    y -= 30
    write("Synthetic sample invoice. Not a real transaction.", size=8)
    canvas.save()
    return buffer.getvalue()


def as_scan(pdf: bytes, rng: random.Random) -> bytes:
    """Turn a PDF page into a slightly tilted, blurred greyscale photo."""
    page = pypdfium2.PdfDocument(pdf)[0]
    image = page.render(scale=2.2).to_pil().convert("L")
    image = image.rotate(rng.uniform(-1.2, 1.2), expand=True, fillcolor=255)
    image = image.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 0.8)))
    noise = Image.effect_noise(image.size, 18)
    image = Image.blend(image, noise, 0.08)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=70)
    return buffer.getvalue()


def generate(out_dir: Path, count: int, seed: int, buyer_gstin: str | None = None) -> list[Path]:
    """Write `count` invoices. Every third one is a scan instead of a digital PDF."""
    rng = random.Random(seed)  # noqa: S311 - reproducible sample data, not security
    buyer = buyer_gstin or make_gstin(rng, BUYER_STATE)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for index in range(count):
        label = make_invoice(rng, index, buyer)
        data, suffix = render_pdf(label, index % 3), "pdf"
        if index % 3 == 2:
            data, suffix = as_scan(data, rng), "jpg"
        path = out_dir / f"synthetic_{index:04d}.{suffix}"
        path.write_bytes(data)
        path.with_suffix(".json").write_text(json.dumps(label, indent=2))
        paths.append(path)
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--out", type=Path, default=Path("finetune/data/out"))
    parser.add_argument("--buyer-gstin", default=os.environ.get("COMPANY_GSTIN"))
    args = parser.parse_args()
    paths = generate(args.out, args.count, args.seed, args.buyer_gstin)
    print(f"Wrote {len(paths)} synthetic invoices to {args.out}")


if __name__ == "__main__":
    main()
