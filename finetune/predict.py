"""Run the local model on prompt files and save its answers. Needs a GPU (Colab).

Before fine-tuning:
    python -m finetune.predict --out predictions --prompts evals/prompts/test_v1.jsonl.gz
After, with the trained adapter:
    python -m finetune.predict --adapter output/adapter --out predictions --prompts ...
"""

import argparse
import json
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

from finetune.check_adapter import MAX_NEW_TOKENS, load_examples

BASE_MODEL = "unsloth/Qwen2.5-1.5B-Instruct-bnb-4bit"
MAX_LENGTH = 4096

# A prompt goes in; the answer and the input and output token counts come out.
Generate = Callable[[list[dict]], tuple[str, int, int]]


def predict(rows: list[dict], generate: Generate, model: str, gpu: str) -> list[dict]:
    results = []
    for row in rows:
        started = time.perf_counter()
        answer, input_tokens, output_tokens = generate(row["prompt"])
        results.append(
            {
                "file": row["file"],
                "answer": answer,
                "seconds": round(time.perf_counter() - started, 3),
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "model": model,
                "gpu": gpu,
                "date": str(date.today()),
            }
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompts", type=Path, nargs="+", required=True)
    parser.add_argument("--adapter", type=Path, help="leave out for the model before fine-tuning")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.adapter and not args.adapter.is_dir():
        parser.error(f"No adapter folder at {args.adapter}")

    import torch  # these are only installed where there is a GPU
    from unsloth import FastLanguageModel

    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=str(args.adapter or BASE_MODEL), max_seq_length=MAX_LENGTH, load_in_4bit=True
    )
    FastLanguageModel.for_inference(model)

    def generate(prompt: list[dict]) -> tuple[str, int, int]:
        inputs = tokenizer.apply_chat_template(
            prompt, add_generation_prompt=True, return_tensors="pt", return_dict=True
        ).to("cuda")
        length = inputs["input_ids"].shape[1]
        output = model.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=False)
        new = output[0][length:]
        return tokenizer.decode(new, skip_special_tokens=True), length, len(new)

    run = "qwen-lora" if args.adapter else "qwen-base"
    name = f"{BASE_MODEL} + LoRA" if args.adapter else BASE_MODEL
    gpu = torch.cuda.get_device_name(0)
    args.out.mkdir(parents=True, exist_ok=True)
    generate(load_examples(args.prompts[0])[0]["prompt"])  # warm up, so timing is fair
    for path in args.prompts:
        results = predict(load_examples(path), generate, name, gpu)
        out_file = args.out / f"{path.name.removesuffix('.jsonl.gz')}_{run}.jsonl"
        out_file.write_text("".join(json.dumps(result) + "\n" for result in results))
        print(f"{out_file}: {len(results)} answers")


if __name__ == "__main__":
    main()
