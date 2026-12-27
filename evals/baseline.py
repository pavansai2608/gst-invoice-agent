"""Score one model on one labelled set. Safe to stop and run again: finished files are skipped.

Usage:
    uv run python evals/baseline.py --set evals/test_v1 --provider gemini --input file --rpm 12
    uv run python evals/baseline.py --report
"""

import argparse
import hashlib
import json
import statistics
import sys
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import Settings, get_settings  # noqa: E402
from backend.extraction import harness  # noqa: E402
from backend.extraction.documents import Document, load_document  # noqa: E402
from backend.extraction.providers import (  # noqa: E402
    GeminiProvider,
    GroqProvider,
    Provider,
    ProviderError,
)
from backend.extraction.schema import InvoiceData  # noqa: E402
from backend.validation.rules import validate  # noqa: E402

EVALS = ROOT / "evals"
RESULTS = EVALS / "results"
PROVIDERS = {"gemini": GeminiProvider, "groq": GroqProvider}
THRESHOLDS = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0)


_AMOUNTS = {
    "quantity", "unit_price", "taxable_value", "tax_rate", "cgst", "sgst", "igst", "cess",
    "round_off", "total",
}  # fmt: skip
_ZERO_IF_MISSING = {"cgst", "sgst", "igst", "cess", "round_off"}


def normalise(data: dict) -> dict:
    """For third-party labels only: compare amounts by value and vendor names without case."""

    def fix(key: str, value):
        if key == "line_items":
            return [{k: fix(k, v) for k, v in line.items()} for line in value]
        if key in _AMOUNTS:
            if value is None:
                return Decimal(0) if key in _ZERO_IF_MISSING else None
            return Decimal(value)
        return value.casefold() if key == "vendor_name" and value else value

    return {key: fix(key, value) for key, value in data.items()}


def named_matches(expected: dict, actual: dict | None) -> dict[str, list[bool]]:
    """Exact match per field name. Line fields are collected over all lines."""
    if actual is None:  # no usable answer: nothing counts, not even fields meant to be empty
        return {k: [False] * len(v) for k, v in named_matches(expected, expected).items()}
    matches = {k: [actual.get(k) == v] for k, v in expected.items() if k != "line_items"}
    lines = actual.get("line_items") or []
    for index, line in enumerate(expected["line_items"]):
        got = lines[index] if index < len(lines) else {}
        for key, value in line.items():
            matches.setdefault(f"line.{key}", []).append(got.get(key) == value)
    extra = len(lines) - len(expected["line_items"])
    if extra > 0:
        matches["line.extra"] = [False] * extra
    return matches


def score_file(path: Path, provider: Provider, mode: str, meta: dict, settings: Settings) -> dict:
    """One result record. Raises ProviderError when the model could not be reached."""
    label = json.loads(path.with_suffix(".json").read_text())
    expected = InvoiceData.model_validate(label).model_dump(mode="json")
    # Third-party invoices have many buyers, so each one's buyer is treated as "our company".
    company = meta["company_gstin"]
    company = expected["buyer_gstin"] if company == "per-invoice" else company
    compare = normalise if meta.get("lenient") else (lambda values: values)
    data = path.read_bytes()
    document = load_document(data, settings.max_pdf_pages, settings.ocr_timeout_seconds)
    sent = document
    if mode == "text":
        sent = Document(document.text.encode(), "text/plain", document.text)
    record = {"file": path.name, "date": str(date.today()), "model": provider.model}
    try:
        outcome = harness.run([provider], sent, hashlib.sha256(data).hexdigest(), settings)
    except ProviderError as error:
        if "does not fit" not in str(error):
            raise
        # The model answered, but not with usable data: every field counts as wrong.
        return record | {
            "fields": named_matches(compare(expected), None),
            "min_confidence": 0,
            "issues": 1,
        }
    result = validate(outcome.data, document.text, company, settings.rounding_tolerance)
    return record | {
        "fields": named_matches(compare(expected), compare(outcome.data.model_dump(mode="json"))),
        "min_confidence": min(result.confidence.values(), default=0),
        "issues": len(result.issues),
        "seconds": round(sum(call.seconds for call in outcome.calls if call.ok), 2),
        "cost_usd": float(sum(call.cost_usd for call in outcome.calls)),
    }


def summarise(records: list[dict], threshold: float) -> dict:
    fields = [ok for r in records for values in r["fields"].values() for ok in values]
    correct = [all(all(values) for values in r["fields"].values()) for r in records]
    approved = [r["issues"] == 0 and r["min_confidence"] >= threshold for r in records]
    timed = [r["seconds"] for r in records if "seconds" in r]
    return {
        "count": len(records),
        "field_accuracy": sum(fields) / len(fields),
        "fully_correct": sum(correct) / len(records),
        "sent_to_review": 1 - sum(approved) / len(records),
        "approved": sum(approved),
        "wrong_approvals": sum(a and not c for a, c in zip(approved, correct, strict=True)),
        "seconds": statistics.median(timed) if timed else 0,
        "cost_per_invoice": sum(r.get("cost_usd", 0) for r in records) / len(records),
    }


def field_accuracy(records: list[dict]) -> dict[str, float]:
    totals: dict[str, list[bool]] = {}
    for record in records:
        for name, values in record["fields"].items():
            totals.setdefault(name, []).extend(values)
    return {name: sum(values) / len(values) for name, values in totals.items()}


def load_records(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def set_size(run: str) -> int:
    """Invoices in the set a result file belongs to, or 0 if the set is not on this machine."""
    name = run.rsplit("_", 2)[0]
    for folder in (EVALS / name, ROOT / "finetune" / "data" / "out" / name):
        if folder.is_dir():
            return sum(1 for label in folder.glob("*.json") if label.name != "meta.json")
    return 0


def report(threshold: float) -> str:
    targets = json.loads((EVALS / "targets.json").read_text())
    lines = [
        "# Baseline results",
        "",
        "Made with `uv run python evals/baseline.py --report` from the files in `evals/results/`.",
        "Every set is synthetic; public_v1 was made by a third party. Costs are estimates.",
        "A run shown as `n of m` is incomplete and its numbers cover only those n invoices.",
        "Time is the median, as a few calls hung for minutes before a hard deadline was added.",
        "",
        f"Targets for test_v1, set before the first run: at least "
        f"{targets['min_field_accuracy']:.0%} of fields right and no more than "
        f"{targets['max_wrong_auto_approvals']} wrong auto-approvals.",
        "",
        "| Run | Invoices | Fields right | Invoices fully right | Sent to review "
        "| Wrong auto-approvals | Median seconds | USD per invoice |",
        "|---|---|---|---|---|---|---|---|",
    ]
    if any(RESULTS.glob("*qwen*.jsonl")):
        lines[7:7] = [
            "Qwen rows: time is answer generation on the named GPU, without reading the file, and",
            "cost is that time at the on-demand price in `evals/score_predictions.py` (no idle",
            "time). Gemini times include the network; its cost is the list price per token.",
        ]
    details = []
    for path in sorted(RESULTS.glob("*.jsonl")):
        records = load_records(path)
        s = summarise(records, threshold)
        size = set_size(path.stem)
        count = f"{s['count']} of {size}" if s["count"] < size else str(s["count"])
        lines.append(
            f"| {path.stem} | {count} | {s['field_accuracy']:.1%} | {s['fully_correct']:.1%} "
            f"| {s['sent_to_review']:.1%} | {s['wrong_approvals']} of {s['approved']} "
            f"| {s['seconds']:.1f} | {s['cost_per_invoice']:.5f} |"
        )
        models = ", ".join(sorted({r["model"] for r in records}))
        gpus = ", ".join(sorted({r["gpu"] for r in records if "gpu" in r}))
        models += f" on {gpus}" if gpus else ""
        dates = sorted({r["date"] for r in records})
        weak = {k: v for k, v in field_accuracy(records).items() if v < 1}
        details.append(
            f"\n## {path.stem}\n\nModel {models}, run {dates[0]} to {dates[-1]}. "
            + (
                "Fields below 100%: "
                + ", ".join(f"{k} {v:.1%}" for k, v in sorted(weak.items(), key=lambda i: i[1]))
                if weak
                else "Every field was right on every invoice."
            )
        )
        if path.stem.startswith("validation"):
            sweep = [(t, summarise(records, t)) for t in THRESHOLDS]
            details.append(
                "\nConfidence threshold sweep (validation only):\n\n"
                "| Threshold | Sent to review | Wrong auto-approvals |\n|---|---|---|\n"
                + "\n".join(
                    f"| {t} | {s['sent_to_review']:.1%} | {s['wrong_approvals']} |"
                    for t, s in sweep
                )
            )
    return "\n".join(lines + details) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", type=Path, default=EVALS / "test_v1")
    parser.add_argument("--provider", choices=sorted(PROVIDERS), default="gemini")
    parser.add_argument("--input", choices=("file", "text"), default="file")
    parser.add_argument("--rpm", type=float, default=12, help="model calls per minute")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    settings = get_settings()
    if args.report:
        (EVALS / "baseline.md").write_text(report(settings.confidence_threshold))
        print((EVALS / "baseline.md").read_text())
        return 0
    if args.provider == "groq" and args.input == "file":
        parser.error("Groq reads text only; use --input text.")

    provider = PROVIDERS[args.provider](settings)
    meta = json.loads((args.set / "meta.json").read_text())
    RESULTS.mkdir(exist_ok=True)
    output = RESULTS / f"{args.set.name}_{args.provider}_{args.input}.jsonl"
    done = {record["file"] for record in load_records(output)}
    files = sorted(p for p in args.set.iterdir() if p.suffix in {".pdf", ".jpg", ".png"})
    failures = 0
    for path in files:
        if path.name in done:
            continue
        started = time.monotonic()
        try:
            record = score_file(path, provider, args.input, meta, settings)
        except ProviderError as error:
            failures += 1
            print(f"{path.name}: {error}", flush=True)
            if failures >= 3:
                print("Stopping: the model is unavailable or a daily limit is reached.")
                return 1
            time.sleep(60)
            continue
        failures = 0
        with output.open("a") as results:
            results.write(json.dumps(record) + "\n")
        print(f"{path.name} done", flush=True)
        time.sleep(max(0, 60 / args.rpm - (time.monotonic() - started)))
    missing = len(files) - len(load_records(output))
    print(f"Finished. {missing} file(s) still missing." if missing else "Finished.")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
