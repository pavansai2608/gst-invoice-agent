"""Build the training, validation and test splits. All data is synthetic.

Usage:
    uv run python -m finetune.data.dataset --split train --count 1500 --out finetune/data/out/train
"""

import argparse
import hashlib
import json
import random
from pathlib import Path

from backend.validation.states import STATE_CODES
from finetune.data.generate import BUYER_STATE, as_scan, make_invoice, render_pdf
from finetune.data.layouts import LAYOUTS, SPLIT_LAYOUTS, SPLIT_VENDORS

SEEDS = {"train": 11, "validation": 22, "test": 33}
DATASET_GSTIN = "36AAACS1234K1ZI"  # the invented buyer used in every split


def build(split: str, count: int, out_dir: Path) -> list[Path]:
    """Write `count` labelled invoices for one split. Every third one is a scan."""
    rng = random.Random(SEEDS[split])  # noqa: S311 - reproducible sample data
    layouts = list(SPLIT_LAYOUTS[split])
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for index in range(count):
        label = make_invoice(rng, index, DATASET_GSTIN, SPLIT_VENDORS[split])
        layout = layouts[index % len(layouts)]
        label["place_of_supply"] = LAYOUTS[layout].place_format.format(
            code=BUYER_STATE, name=STATE_CODES[BUYER_STATE]
        )
        data, suffix = render_pdf(label, layout), "pdf"
        # Counts round and position, so every layout gets both digital and scanned copies.
        cycle, position = divmod(index, len(layouts))
        if (cycle + position) % 3 == 2:
            data, suffix = as_scan(data, rng), "jpg"
        path = out_dir / f"synthetic_{split}_{index:04d}.{suffix}"
        path.write_bytes(data)
        path.with_suffix(".json").write_text(json.dumps(label, indent=2))
        paths.append(path)
    return paths


def write_manifest(folder: Path) -> None:
    lines = [
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}"
        for path in sorted(folder.iterdir())
        if path.name != "MANIFEST.sha256"
    ]
    (folder / "MANIFEST.sha256").write_text("\n".join(lines) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=sorted(SEEDS), required=True)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    build(args.split, args.count, args.out)
    print(f"Wrote {args.count} synthetic {args.split} invoices to {args.out}")


if __name__ == "__main__":
    main()
