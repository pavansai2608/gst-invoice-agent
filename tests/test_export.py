import hashlib
import json
from pathlib import Path

import pytest

from backend.extraction.schema import InvoiceData
from finetune.check_adapter import load_examples, parse_answer
from finetune.data.export import LOCAL_SYSTEM_PROMPT, example, export
from finetune.data.layouts import SPLIT_VENDORS
from tests.test_invoices import make_label

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "finetune" / "data"
NOTEBOOK = ROOT / "finetune" / "train_qwen_lora.ipynb"


def answer_of(row):
    return json.loads(row["completion"][0]["content"])


def test_example_holds_the_text_and_the_labelled_answer():
    label = make_label()
    row = example("some invoice text", label)
    assert [m["role"] for m in row["prompt"]] == ["system", "user"]
    assert "some invoice text" in row["prompt"][1]["content"]
    assert parse_answer(row["completion"][0]["content"]) == InvoiceData.model_validate(label)
    assert all(name in LOCAL_SYSTEM_PROMPT for name in InvoiceData.model_fields)


def test_export_writes_the_same_bytes_every_time(tmp_path):
    export("validation", 3, tmp_path / "a.gz")
    export("validation", 3, tmp_path / "b.gz")
    assert (tmp_path / "a.gz").read_bytes() == (tmp_path / "b.gz").read_bytes()
    assert len(load_examples(tmp_path / "a.gz")) == 3


def test_the_test_split_cannot_be_exported(tmp_path):
    with pytest.raises(ValueError, match="split must be"):
        export("test", 1, tmp_path / "x.gz")


@pytest.mark.parametrize(("split", "count"), [("train", 1500), ("validation", 150)])
def test_committed_data_has_nothing_from_the_test_set(split, count):
    rows = load_examples(DATA / f"synthetic_{split}.jsonl.gz")
    assert len(rows) == count
    assert {answer_of(row)["vendor_name"] for row in rows} <= set(SPLIT_VENDORS[split])
    text = "\n".join(row["prompt"][1]["content"] for row in rows)
    assert not [vendor for vendor in SPLIT_VENDORS["test"] if vendor in text]

    def identity(answer):
        return answer["supplier_gstin"], answer["invoice_number"], answer["total"]

    test_invoices = {
        identity(InvoiceData.model_validate_json(path.read_text()).model_dump(mode="json"))
        for path in (ROOT / "evals" / "test_v1").glob("synthetic_*.json")
    }
    assert len(test_invoices) == 120
    assert not test_invoices & {identity(answer_of(row)) for row in rows}


def test_the_recorded_run_used_the_committed_data():
    settings = json.loads((ROOT / "finetune" / "results" / "training_settings.json").read_text())
    for name, digest in settings["data_sha256"].items():
        assert hashlib.sha256((DATA / name).read_bytes()).hexdigest() == digest, name


@pytest.mark.parametrize("text", ["not json", '```json\n{"total": "1"}\n```', '{"total": "1"}'])
def test_unusable_answers_are_rejected(text):
    assert parse_answer(text) is None


def test_notebook_code_is_valid_and_never_reads_the_test_set():
    cells = json.loads(NOTEBOOK.read_text())["cells"]
    for cell in (c for c in cells if c["cell_type"] == "code"):
        source = "".join(cell["source"])
        lines = [
            line[: len(line) - len(line.lstrip())] + "pass"
            if line.lstrip().startswith(("!", "%"))
            else line
            for line in source.splitlines()
        ]
        compile("\n".join(lines), "cell", "exec")
        assert "test_v1" not in source and "public_v1" not in source
        assert cell["outputs"] == []
