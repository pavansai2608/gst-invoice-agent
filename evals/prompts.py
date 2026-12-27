"""Write a set's prompts, without answers, for a model that runs somewhere else.

The text comes from the same code and the same machine as the other models' runs.

Usage:
    uv run python evals/prompts.py --set evals/test_v1
"""

import argparse
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import get_settings  # noqa: E402
from backend.extraction.documents import load_document  # noqa: E402
from backend.extraction.prompt import text_prompt  # noqa: E402
from finetune.data.export import LOCAL_SYSTEM_PROMPT  # noqa: E402

PROMPTS = ROOT / "evals" / "prompts"


def write_prompts(folder: Path, out_file: Path, max_pages: int, ocr_timeout: int) -> int:
    rows = []
    for path in sorted(p for p in folder.iterdir() if p.suffix in {".pdf", ".jpg", ".png"}):
        document = load_document(path.read_bytes(), max_pages, ocr_timeout)
        prompt = [
            {"role": "system", "content": LOCAL_SYSTEM_PROMPT},
            {"role": "user", "content": text_prompt(document.text)},
        ]
        rows.append(json.dumps({"file": path.name, "prompt": prompt}, ensure_ascii=False))
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_bytes(gzip.compress(("\n".join(rows) + "\n").encode(), mtime=0))
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", type=Path, required=True)
    args = parser.parse_args()
    settings = get_settings()
    out_file = PROMPTS / f"{args.set.name}.jsonl.gz"
    count = write_prompts(args.set, out_file, settings.max_pdf_pages, settings.ocr_timeout_seconds)
    print(f"Wrote {count} prompts to {out_file}")


if __name__ == "__main__":
    main()
