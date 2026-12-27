"""Where each text-only run goes wrong, and whether the text even held the right value.

A value counts as readable if it is printed anywhere in the text, so a short number read wrongly
on its own line can still count against the model.

Usage:
    uv run python evals/failures.py
"""

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.extraction.schema import InvoiceData  # noqa: E402
from backend.validation.evidence import DocumentText  # noqa: E402
from backend.validation.rules import printed  # noqa: E402
from evals.baseline import load_records  # noqa: E402
from evals.score_predictions import document_text, without_fence  # noqa: E402
from finetune.check_adapter import load_examples, parse_answer  # noqa: E402

EVALS = ROOT / "evals"
EXAMPLES = 4
LOST, MISTAKE = "not in the text", "in the text"


def values_of(data: InvoiceData, name: str) -> list:
    """The values behind one field name of a result record, one per line for line fields."""
    if name.startswith("line."):
        return [getattr(line, name.removeprefix("line.")) for line in data.line_items]
    return [getattr(data, name)]


def analyse(
    records: list[dict],
    labels: dict[str, InvoiceData],
    texts: dict[str, str],
    answers: dict[str, InvoiceData | None],
) -> dict:
    found = {"unusable": [], LOST: Counter(), MISTAKE: Counter(), "examples": []}
    for record in records:
        file = record["file"]
        # A local answer is unusable if it did not parse. An API record of one has no time.
        if answers[file] is None if file in answers else "seconds" not in record:
            found["unusable"].append(file)
            continue
        document = DocumentText(texts[file])
        for name, matches in record["fields"].items():
            for index, right in enumerate(matches):
                if right:
                    continue
                if name == "line.extra":
                    found[MISTAKE][name] += 1
                    continue
                expected = values_of(labels[file], name)[index]
                short = name.removeprefix("line.")
                readable = expected is None or printed(document, short, expected)
                kind = MISTAKE if readable else LOST
                found[kind][name] += 1
                answer = answers.get(file)
                got = values_of(answer, name) if answer else []
                got = str(got[index]) if index < len(got) else None
                found["examples"].append((kind, file, name, str(expected), got))
    return found


def section(run: str, count: int, found: dict) -> str:
    lost, mistaken = found[LOST], found[MISTAKE]
    lines = [
        f"## {run}",
        "",
        f"Unusable answers (not the invoice JSON): {len(found['unusable'])} of {count}. "
        f"In the other answers, {sum(lost.values()) + sum(mistaken.values())} values are wrong: "
        f"{sum(lost.values())} where the right value is not in the text, "
        f"{sum(mistaken.values())} where it is.",
    ]
    names = sorted(set(lost) | set(mistaken), key=lambda n: -(lost[n] + mistaken[n]))
    if names:
        lines += ["", "| Field | Not in the text | In the text, still wrong |", "|---|---|---|"]
        lines += [f"| {name} | {lost[name]} | {mistaken[name]} |" for name in names]
        lines.append("")
    for kind in (MISTAKE, LOST):
        for _, file, name, expected, got in [e for e in found["examples"] if e[0] == kind][
            :EXAMPLES
        ]:
            answer = "" if got is None else f", answer `{got}`"
            lines.append(f"- {file} `{name}`: expected `{expected}`{answer} (right value {kind})")
    return "\n".join(lines)


def answers_for(run: str) -> dict[str, InvoiceData | None]:
    """The saved answers of a local model. API runs keep only right and wrong."""
    name = run.removesuffix("_text").removesuffix("-byvalue")
    unfence = name.endswith("-nofence")
    path = EVALS / "predictions" / f"{name.removesuffix('-nofence')}.jsonl"
    return {
        row["file"]: parse_answer(without_fence(row["answer"]) if unfence else row["answer"])
        for row in load_records(path)
    }


def report() -> str:
    sections = [
        "# Where the text-only runs go wrong",
        "",
        "Made with `uv run python evals/failures.py`. All invoices are synthetic.",
        "",
    ]
    for path in sorted((EVALS / "results").glob("*_text.jsonl")):
        run = path.stem
        set_name = run.rsplit("_", 2)[0]
        prompts = load_examples(EVALS / "prompts" / f"{set_name}.jsonl.gz")
        texts = {row["file"]: document_text(row["prompt"]) for row in prompts}
        labels = {
            file: InvoiceData.model_validate_json(
                (EVALS / set_name / file).with_suffix(".json").read_text()
            )
            for file in texts
        }
        records = load_records(path)
        found = analyse(records, labels, texts, answers_for(run))
        sections += [section(run, len(records), found), ""]
    return "\n".join(sections)


def main() -> None:
    text = report()
    (EVALS / "failures.md").write_text(text)
    print(json.dumps({"written": "evals/failures.md", "lines": text.count("\n")}))


if __name__ == "__main__":
    main()
