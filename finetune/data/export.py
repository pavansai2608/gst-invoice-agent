"""Turn synthetic invoices into chat examples: extracted text in, invoice JSON out.

The text comes from the same code the app uses (PDF text layer or OCR), so training sees the
mistakes OCR really makes. There is no "test" choice: the test set is never used for training.

Usage:
    uv run python -m finetune.data.export --split train --count 1500
    uv run python -m finetune.data.export --split validation --count 150
"""

import argparse
import gzip
import json
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from backend.extraction.documents import load_document
from backend.extraction.prompt import SYSTEM_PROMPT, text_prompt
from backend.extraction.schema import InvoiceData, LineItem
from finetune.data.dataset import build

DATA = Path(__file__).parent
SPLITS = ("train", "validation")
WORKERS = 4  # OCR is the slow part
_HEADER_KEYS = ", ".join(name for name in InvoiceData.model_fields if name != "line_items")
_LINE_KEYS = ", ".join(LineItem.model_fields)
# The app sends the schema through the model's API. A local model has to be told in words.
LOCAL_SYSTEM_PROMPT = f"""{SYSTEM_PROMPT}

Answer with one JSON object and nothing else. Its keys are: {_HEADER_KEYS}, line_items.
line_items is a list of objects with the keys: {_LINE_KEYS}."""


def example(document_text: str, label: dict) -> dict:
    """One training example in the prompt and completion form that TRL reads."""
    answer = InvoiceData.model_validate(label).model_dump(mode="json")
    return {
        "prompt": [
            {"role": "system", "content": LOCAL_SYSTEM_PROMPT},
            {"role": "user", "content": text_prompt(document_text)},
        ],
        "completion": [
            {
                "role": "assistant",
                "content": json.dumps(answer, ensure_ascii=False, separators=(",", ":")),
            }
        ],
    }


def _row(path: Path) -> str:
    document = load_document(path.read_bytes(), max_pages=5, ocr_timeout=60)
    label = json.loads(path.with_suffix(".json").read_text())
    return json.dumps(example(document.text, label), ensure_ascii=False)


def export(split: str, count: int, out_file: Path) -> None:
    if split not in SPLITS:
        raise ValueError(f"split must be one of {SPLITS}, not {split!r}")
    with tempfile.TemporaryDirectory() as folder:
        paths = build(split, count, Path(folder))
        with ProcessPoolExecutor(max_workers=WORKERS) as pool:
            rows = list(pool.map(_row, paths, chunksize=10))  # map keeps the order
    # mtime=0 keeps the file identical when the content is identical.
    out_file.write_bytes(gzip.compress(("\n".join(rows) + "\n").encode(), mtime=0))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLITS, required=True)
    parser.add_argument("--count", type=int, required=True)
    args = parser.parse_args()
    out_file = DATA / f"synthetic_{args.split}.jsonl.gz"
    export(args.split, args.count, out_file)
    print(f"Wrote {args.count} synthetic {args.split} examples to {out_file}")


if __name__ == "__main__":
    main()
