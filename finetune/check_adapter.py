"""Load a saved adapter in a new Python process and check that it answers with usable JSON.

Run by the notebook after training, on a GPU:
    python -m finetune.check_adapter --adapter output/adapter
"""

import argparse
import gzip
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from backend.extraction.schema import InvoiceData

VALIDATION = Path(__file__).parent / "data" / "synthetic_validation.jsonl.gz"
MAX_NEW_TOKENS = 1024


def load_examples(path: Path) -> list[dict]:
    return [json.loads(line) for line in gzip.decompress(path.read_bytes()).decode().splitlines()]


def parse_answer(text: str) -> InvoiceData | None:
    """Strict: anything that is not exactly the invoice JSON counts as unusable."""
    try:
        return InvoiceData.model_validate_json(text.strip())
    except ValidationError:
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--max-length", type=int, default=4096)
    parser.add_argument("--report", type=Path, help="also save the result as JSON here")
    args = parser.parse_args()
    if not args.adapter.is_dir():
        parser.error(f"No adapter folder at {args.adapter}")

    from unsloth import FastLanguageModel  # only installed where there is a GPU

    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=str(args.adapter), max_seq_length=args.max_length, load_in_4bit=True
    )
    FastLanguageModel.for_inference(model)

    examples = load_examples(VALIDATION)[: args.count]
    valid, answers = 0, []
    for number, example in enumerate(examples):
        inputs = tokenizer.apply_chat_template(
            example["prompt"], add_generation_prompt=True, return_tensors="pt", return_dict=True
        ).to("cuda")
        output = model.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=False)
        prompt_length = inputs["input_ids"].shape[1]
        answer = tokenizer.decode(output[0][prompt_length:], skip_special_tokens=True)
        usable = parse_answer(answer) is not None
        valid += usable
        answers.append(answer)
        print(f"validation invoice {number}: {'valid' if usable else 'NOT VALID'}\n{answer}\n")
    print(f"{valid} of {len(examples)} answers are schema-valid JSON.")
    if args.report:
        result = {"valid": valid, "checked": len(examples), "answers": answers}
        args.report.write_text(json.dumps(result, indent=2))
    return 0 if valid == len(examples) else 1


if __name__ == "__main__":
    sys.exit(main())
