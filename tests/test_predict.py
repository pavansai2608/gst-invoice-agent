import json

import pytest

from backend.config import get_settings
from evals import score_predictions
from evals.prompts import write_prompts
from evals.score_predictions import document_text, score, without_fence
from finetune.check_adapter import load_examples
from finetune.data.generate import render_pdf
from finetune.predict import predict
from tests.test_invoices import make_label


def answer(text: str) -> dict:
    record = {"file": "a.pdf", "date": "2026-12-27", "model": "m", "gpu": "T4"}
    return record | {"seconds": 36, "answer": text}


def test_prompts_hold_the_text_but_never_the_answer(tmp_path):
    label = make_label()
    (tmp_path / "a.pdf").write_bytes(render_pdf(label, 0))
    (tmp_path / "a.json").write_text(json.dumps(label))
    assert write_prompts(tmp_path, tmp_path / "out.gz", max_pages=5, ocr_timeout=60) == 1
    [row] = load_examples(tmp_path / "out.gz")
    assert set(row) == {"file", "prompt"}
    assert [message["role"] for message in row["prompt"]] == ["system", "user"]
    assert label["invoice_number"] in document_text(row["prompt"])


def test_predict_keeps_one_answer_per_prompt():
    rows = [{"file": "a.pdf", "prompt": []}, {"file": "b.pdf", "prompt": []}]
    results = predict(rows, lambda prompt: ("{}", 10, 2), "model-x", "T4")
    assert [(r["file"], r["answer"], r["output_tokens"]) for r in results] == [
        ("a.pdf", "{}", 2),
        ("b.pdf", "{}", 2),
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [('```json\n{"a": 1}\n```', '{"a": 1}'), ('{"a": 1}', '{"a": 1}'), ("Sure! {}", "Sure! {}")],
)
def test_only_a_whole_code_block_is_unwrapped(text, expected):
    assert without_fence(text) == expected


def test_score_counts_unusable_answers_as_wrong_and_prices_the_time():
    label = make_label()
    meta = {"company_gstin": get_settings().company_gstin}
    good = score(answer(json.dumps(label)), label, "", meta, get_settings(), usd_per_hour=100)
    assert all(all(values) for values in good["fields"].values())
    assert good["cost_usd"] == 1.0
    fenced = f"```json\n{json.dumps(label)}\n```"
    bad = score(answer(fenced), label, "", meta, get_settings(), usd_per_hour=100)
    assert not any(any(values) for values in bad["fields"].values())
    assert bad["issues"] == 1


def test_every_invoice_needs_an_answer(tmp_path, monkeypatch):
    folder = tmp_path / "tiny"
    folder.mkdir()
    (folder / "a.pdf").write_bytes(render_pdf(make_label(), 0))
    (folder / "meta.json").write_text(json.dumps({"company_gstin": "x"}))
    write_prompts(folder, tmp_path / "prompts" / "tiny.jsonl.gz", max_pages=5, ocr_timeout=60)
    monkeypatch.setattr(score_predictions, "EVALS", tmp_path)
    predictions = tmp_path / "tiny_qwen-base.jsonl"
    stray = json.dumps(answer("{}") | {"file": "../other.pdf"})
    for content in ("", stray):
        predictions.write_text(content)
        with pytest.raises(SystemExit, match="exactly one answer for each of 1"):
            score_predictions.score_file(predictions, get_settings(), 1)
