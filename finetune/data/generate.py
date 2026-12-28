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
from finetune.data.layouts import LAYOUTS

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


def make_invoice(
    rng: random.Random, index: int, buyer_gstin: str, vendors: tuple[str, ...] = tuple(VENDORS)
) -> dict:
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
        "vendor_name": rng.choice(vendors),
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


def indian_grouping(value: str) -> str:
    """123456.50 -> 1,23,456.50"""
    sign, value = ("-", value[1:]) if value.startswith("-") else ("", value)
    whole, _, paise = value.partition(".")
    head, tail = whole[:-3], whole[-3:]
    while len(head) > 2:
        head, tail = head[:-2], f"{head[-2:]},{tail}"
    grouped = f"{head},{tail}" if head else tail
    return f"{sign}{grouped}.{paise}" if paise else f"{sign}{grouped}"


_WIDTHS = {
    "description": 160, "hsn_sac": 60, "quantity": 55, "unit_price": 75,
    "taxable_value": 95, "tax_rate": 55,
}  # fmt: skip
_AMOUNTS = {"unit_price", "taxable_value"}


def render_pdf(label: dict, layout: int, note: str | None = None) -> bytes:
    """Draw the invoice in one of the layouts. `note` adds free text, used for tests."""
    style = LAYOUTS[layout]
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=A4, invariant=1)
    width, height = A4
    left, y = 40, height - 50

    def write(text: str, x: float = left, size: int = 10, face: str = style.font) -> None:
        canvas.setFont(face, size)
        canvas.drawString(x, y, text)

    def amount(value: str) -> str:
        return indian_grouping(value) if style.group_digits else value

    write(style.title, x=style.title_x, size=14, face=style.bold)
    y -= 26
    top = y
    write(label["vendor_name"], size=12, face=style.bold)
    y -= 15
    write(f"GSTIN: {label['supplier_gstin']}")
    y -= 24
    shown_date = date.fromisoformat(label["invoice_date"]).strftime(style.date_format)
    meta = (
        f"{style.number_label}: {label['invoice_number']}",
        f"{style.date_label}: {shown_date}",
        f"{style.buyer_label}: {label['buyer_gstin']}",
        f"{style.place_label}: {label['place_of_supply']}",
    )
    meta_x, below = left, None
    if style.meta_on_right:
        meta_x, below, y = 320, y, top
    for line in meta:
        write(line, x=meta_x)
        y -= 15
    y = min(y, below) if below is not None else y
    y -= 12
    positions, x = [], left
    for key in style.columns:
        positions.append(x)
        x += _WIDTHS[key]
    for x, heading in zip(positions, style.headings, strict=True):
        write(heading, x=x, face=style.bold)
    y -= 6
    canvas.line(left, y, width - 40, y)
    y -= 14
    for item in label["line_items"]:
        for x, key in zip(positions, style.columns, strict=True):
            text = amount(item[key]) if key in _AMOUNTS else item[key]
            if key == "tax_rate" and style.percent_sign:
                text = f"{text}%"
            write(text, x=x)
        y -= 16
    y -= 12
    for title, value in _totals(label):
        is_total = title == "Total amount"
        write(style.total_label if is_total else title, x=style.totals_x,
              face=style.bold if is_total else style.font)  # fmt: skip
        write(amount(value), x=style.totals_x + 140)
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
