import random

import pytest

from backend.extraction.documents import DocumentError, load_document
from backend.validation.gstin import is_valid_gstin
from finetune.data.generate import as_scan, make_gstin, make_invoice, render_pdf


@pytest.fixture
def label():
    rng = random.Random(1)
    return make_invoice(rng, 1, make_gstin(rng, "36"))


def test_digital_pdf_uses_text_layer(label):
    document = load_document(render_pdf(label, 0), max_pages=5, ocr_timeout=60)
    assert document.mime_type == "application/pdf"
    assert label["invoice_number"] in document.text


def test_scan_is_read_with_ocr(label):
    scan = as_scan(render_pdf(label, 0), random.Random(2))
    document = load_document(scan, max_pages=5, ocr_timeout=60)
    assert document.mime_type == "image/jpeg"
    assert "INVOICE" in document.text.upper()


@pytest.mark.parametrize("data", [b"hello", b"MZ\x90\x00", b""])
def test_wrong_type_is_rejected(data):
    with pytest.raises(DocumentError, match="Only PDF"):
        load_document(data, max_pages=5, ocr_timeout=60)


@pytest.mark.parametrize("data", [b"%PDF-1.7 broken", b"\x89PNG\r\n\x1a\nbroken"])
def test_corrupt_file_is_rejected(data):
    with pytest.raises(DocumentError):
        load_document(data, max_pages=5, ocr_timeout=60)


def test_page_limit(label):
    with pytest.raises(DocumentError, match="limit is 0"):
        load_document(render_pdf(label, 0), max_pages=0, ocr_timeout=60)


def test_generated_gstins_have_valid_check_digit(label):
    assert is_valid_gstin(label["supplier_gstin"])
    assert is_valid_gstin(label["buyer_gstin"])
    assert not is_valid_gstin(label["supplier_gstin"][:-1] + "!")
