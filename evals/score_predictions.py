"""Score saved answers of a local model exactly as the API models are scored.

Usage:
    uv run python evals/score_predictions.py
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import Settings, get_settings  # noqa: E402
from backend.extraction.schema import InvoiceData  # noqa: E402
from backend.validation.rules import validate  # noqa: E402
from evals.baseline import named_matches, normalise  # noqa: E402
from finetune.check_adapter import load_examples, parse_answer  # noqa: E402

EVALS = ROOT / "evals"
# On-demand price of an AWS g4dn.xlarge (one T4 GPU), seen 27 Dec 2026 on a third-party listing
# (AWS's own pricing page does not show it as text): https://instances.vantage.sh/aws/ec2/g4dn.xlarge
GPU_USD_PER_HOUR = 0.526


def without_fence(answer: str) -> str:
    """The JSON inside a markdown code block, if that is all the answer is."""
    match = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", answer, re.DOTALL)
    return match.group(1) if match else answer


def document_text(prompt: list[dict]) -> str:
    return prompt[1]["content"].removeprefix("Invoice text:\n<<<\n").removesuffix("\n>>>")


def score(
    answer: dict, label: dict, text: str, meta: dict, settings: Settings, usd_per_hour: float
) -> dict:
    """The same record the baseline writes. An unusable answer gets every field wrong."""
    expected = InvoiceData.model_validate(label).model_dump(mode="json")
    company = meta["company_gstin"]
    company = expected["buyer_gstin"] if company == "per-invoice" else company
    compare = normalise if meta.get("lenient") else (lambda values: values)
    record = {key: answer[key] for key in ("file", "date", "model", "seconds", "gpu")}
    record["cost_usd"] = answer["seconds"] * usd_per_hour / 3600
    data = parse_answer(answer["answer"])
    if data is None:
        fields = named_matches(compare(expected), None)
        return record | {"fields": fields, "min_confidence": 0, "issues": 1}
    result = validate(data, text, company, settings.rounding_tolerance)
    return record | {
        "fields": named_matches(compare(expected), compare(data.model_dump(mode="json"))),
        "min_confidence": min(result.confidence.values(), default=0),
        "issues": len(result.issues),
    }


def score_file(path: Path, settings: Settings, usd_per_hour: float) -> dict[str, list[dict]]:
    """Records per run name. A model that wraps answers in code blocks also gets a second run
    with the wrapping removed, and a set scored exactly also gets a run compared by value (the
    rule used for third-party labels), so that all readings are visible."""
    set_name, run = path.stem.rsplit("_", 1)
    folder = EVALS / set_name
    meta = json.loads((folder / "meta.json").read_text())
    prompts = load_examples(EVALS / "prompts" / f"{set_name}.jsonl.gz")
    texts = {row["file"]: document_text(row["prompt"]) for row in prompts}
    answers = [json.loads(line) for line in path.read_text().splitlines() if line]
    names = [answer["file"] for answer in answers]
    if sorted(names) != sorted(texts):  # one answer per invoice, and no other names
        raise SystemExit(f"{path.name}: needs exactly one answer for each of {len(texts)} invoices")
    runs = {f"{set_name}_{run}": answers}
    if any(without_fence(a["answer"]) != a["answer"] for a in answers):
        unfenced = [a | {"answer": without_fence(a["answer"])} for a in answers]
        runs[f"{set_name}_{run}-nofence"] = unfenced
    readings = {name: (rows, meta) for name, rows in runs.items()}
    if not meta.get("lenient"):
        name, rows = list(runs.items())[-1]
        readings[f"{name}-byvalue"] = (rows, meta | {"lenient": True})
    return {
        name: [
            score(
                row,
                json.loads((folder / row["file"]).with_suffix(".json").read_text()),
                texts[row["file"]],
                scoring,
                settings,
                usd_per_hour,
            )
            for row in rows
        ]
        for name, (rows, scoring) in readings.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, default=EVALS / "predictions")
    parser.add_argument("--gpu-usd-per-hour", type=float, default=GPU_USD_PER_HOUR)
    args = parser.parse_args()
    settings = get_settings()
    for path in sorted(args.predictions.glob("*.jsonl")):
        for name, records in score_file(path, settings, args.gpu_usd_per_hour).items():
            out_file = EVALS / "results" / f"{name}_text.jsonl"
            out_file.write_text("".join(json.dumps(record) + "\n" for record in records))
            print(f"Wrote {len(records)} records to {out_file.name}")


if __name__ == "__main__":
    main()
