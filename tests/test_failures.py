from backend.extraction.schema import InvoiceData
from evals.failures import LOST, MISTAKE, analyse, section
from tests.test_invoices import make_label


def test_wrong_values_are_split_by_whether_the_text_held_them():
    label = InvoiceData.model_validate(make_label())
    fields = {"invoice_number": [False], "vendor_name": [False], "total": [True]}
    records = [
        {"file": "a.pdf", "fields": fields},
        {"file": "b.pdf", "fields": {"total": [False]}},
        {"file": "c.pdf", "fields": {"invoice_number": [False]}},
    ]
    text = f"Invoice {label.invoice_number} of a seller whose name did not scan"
    wrong = label.model_copy(update={"invoice_number": "X-1"})
    answers = {"a.pdf": wrong, "c.pdf": wrong}  # c.pdf parsed, though all of it is wrong
    labels = {"a.pdf": label, "c.pdf": label}
    found = analyse(records, labels, {"a.pdf": text, "c.pdf": text}, answers)
    assert found["unusable"] == ["b.pdf"]
    assert found[MISTAKE] == {"invoice_number": 2}
    assert found[LOST] == {"vendor_name": 1}
    written = section("tiny_text", len(records), found)
    assert "1 of 3" in written
    assert f"expected `{label.invoice_number}`, answer `X-1`" in written
