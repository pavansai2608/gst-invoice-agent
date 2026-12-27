import json

from backend.config import get_settings
from backend.extraction.providers import Completion
from evals.baseline import named_matches, normalise, score_file, summarise
from finetune.data.generate import render_pdf
from tests.test_invoices import make_label


class Echo:
    name, model, reads_file = "fake", "fake-model", True

    def __init__(self, answer):
        self.answer, self.seen = answer, []

    def extract(self, document):
        self.seen.append(document.mime_type)
        return Completion(self.answer, 10, 5)


def test_score_file_sends_text_only_in_text_mode(tmp_path):
    label = make_label()
    path = tmp_path / "a.pdf"
    path.write_bytes(render_pdf(label, 0))
    path.with_suffix(".json").write_text(json.dumps(label))
    meta = {"company_gstin": get_settings().company_gstin}
    provider = Echo(json.dumps(label))
    for mode in ("file", "text"):
        record = score_file(path, provider, mode, meta, get_settings())
        assert all(all(values) for values in record["fields"].values())
    assert provider.seen == ["application/pdf", "text/plain"]
    unusable = score_file(path, Echo("not json"), "file", meta, get_settings())
    assert not any(any(values) for values in unusable["fields"].values())


def test_summary_counts_wrong_auto_approvals():
    good = {"fields": {"total": [True]}, "issues": 0, "min_confidence": 1, "seconds": 2}
    bad = {"fields": {"total": [False]}, "issues": 0, "min_confidence": 0.9}
    summary = summarise([good, bad], threshold=0.8)
    assert (summary["approved"], summary["wrong_approvals"]) == (2, 1)
    assert summary["field_accuracy"] == 0.5
    assert summarise([good, bad], threshold=1.0)["wrong_approvals"] == 0


def test_extra_lines_count_against_the_model():
    expected = {"total": "1", "line_items": [{"hsn_sac": "1"}]}
    actual = {"total": "1", "line_items": [{"hsn_sac": "1"}, {"hsn_sac": "2"}]}
    assert named_matches(expected, actual)["line.extra"] == [False]


def test_third_party_labels_compare_by_value():
    expected = {"vendor_name": "Asha Mart", "cgst": "0.0", "total": "168850.0", "line_items": []}
    actual = {"vendor_name": "ASHA MART", "cgst": None, "total": "168850.00", "line_items": []}
    assert all(all(v) for v in named_matches(normalise(expected), normalise(actual)).values())
    wrong = actual | {"total": "168851.00"}
    assert named_matches(normalise(expected), normalise(wrong))["total"] == [False]
