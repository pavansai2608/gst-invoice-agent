"""Run the frozen eval set with the real model and apply the gate.

Usage: uv run python evals/run.py
"""

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import Settings, get_settings  # noqa: E402
from backend.extraction import harness  # noqa: E402
from backend.extraction.documents import load_document  # noqa: E402
from backend.extraction.providers import Provider, ProviderError, build_providers  # noqa: E402
from backend.extraction.schema import InvoiceData  # noqa: E402
from backend.validation.rules import validate  # noqa: E402

EVALS = ROOT / "evals"


def field_matches(expected: dict, actual: dict | None) -> list[bool]:
    """One True or False per header field and per line-item field, exact match only."""
    if actual is None:  # no usable answer: nothing counts, not even fields meant to be empty
        return [False] * len(field_matches(expected, expected))
    matches = [actual.get(k) == v for k, v in expected.items() if k != "line_items"]
    lines = actual.get("line_items") or []
    for index, line in enumerate(expected["line_items"]):
        got = lines[index] if index < len(lines) else {}
        matches += [got.get(k) == v for k, v in line.items()]
    # Invented extra lines count against the result.
    matches += [False] * max(0, len(lines) - len(expected["line_items"]))
    return matches


def passes_gate(accuracy: float, wrong_approvals: int, gate: dict) -> bool:
    return (
        accuracy >= gate["min_field_accuracy"]
        and wrong_approvals <= gate["max_wrong_auto_approvals"]
    )


def evaluate(folder: Path, providers: list[Provider], settings: Settings) -> dict:
    company = json.loads((folder / "meta.json").read_text())["company_gstin"]
    right = total = approved = wrong_approvals = 0
    seconds, cost, models, misses = 0.0, 0, set(), []
    files = sorted(p for p in folder.iterdir() if p.suffix in {".pdf", ".jpg", ".png"})
    for path in files:
        label = json.loads(path.with_suffix(".json").read_text())
        expected = InvoiceData.model_validate(label).model_dump(mode="json")
        data = path.read_bytes()
        document = load_document(data, settings.max_pdf_pages, settings.ocr_timeout_seconds)
        actual, passed = None, False
        try:
            outcome = harness.run(providers, document, hashlib.sha256(data).hexdigest(), settings)
        except ProviderError as error:
            misses.append(f"{path.name}: {error}")
        else:
            actual = outcome.data.model_dump(mode="json")
            result = validate(outcome.data, document.text, company, settings.rounding_tolerance)
            passed = result.passed(settings.confidence_threshold)
            models.add(outcome.model)
            seconds += sum(call.seconds for call in outcome.calls)
            cost += sum(call.cost_usd for call in outcome.calls)
        matches = field_matches(expected, actual)
        right, total = right + sum(matches), total + len(matches)
        approved += passed
        wrong_approvals += passed and not all(matches)
        if actual and not all(matches):
            misses.append(f"{path.name}: {matches.count(False)} field(s) wrong")
    return {
        "count": len(files),
        "accuracy": right / total,
        "approved": approved,
        "wrong_approvals": wrong_approvals,
        "seconds": seconds / len(files),
        "cost": cost,
        "models": ", ".join(sorted(models)),
        "misses": misses,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", type=Path, default=EVALS / "set_v1")
    parser.add_argument("--no-record", action="store_true", help="do not append to results.md")
    parser.add_argument("--skip-without-key", action="store_true")
    args = parser.parse_args()
    settings = get_settings()
    if not settings.gemini_api_key.get_secret_value():
        print("!!! EVAL GATE SKIPPED: GEMINI_API_KEY is not set. Quality was NOT checked. !!!")
        return 0 if args.skip_without_key else 1

    # Only the primary model, so a silent fallback cannot hide its quality.
    report = evaluate(args.set, build_providers(settings)[:1], settings)
    gate = json.loads((EVALS / "gate.json").read_text())
    passed = passes_gate(report["accuracy"], report["wrong_approvals"], gate)
    for miss in report["misses"]:
        print(miss)
    row = (
        f"| {date.today()} | {report['models']} | {report['accuracy']:.1%} "
        f"| {report['approved']}/{report['count']} | {report['wrong_approvals']} "
        f"| {report['seconds']:.1f} | {report['cost']:.4f} | {'pass' if passed else 'FAIL'} "
        "| `uv run python evals/run.py` |"
    )
    print(row)
    if not args.no_record:
        with (EVALS / "results.md").open("a") as results:
            results.write(row + "\n")
    print("Eval gate PASSED" if passed else f"Eval gate FAILED (needs {gate})")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
