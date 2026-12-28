import random
import subprocess
import sys
from pathlib import Path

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


def test_pdfs_read_at_the_same_time_do_not_crash_the_process():
    """PDFium is not thread-safe. Without the lock this ends in a segmentation fault, so it runs
    in a process of its own."""
    code = """
import random
from concurrent.futures import ThreadPoolExecutor
from backend.extraction.documents import load_document
from finetune.data.generate import make_gstin, make_invoice, render_pdf
from review_app.rendering import pdf_pages
rng = random.Random(1)
files = [render_pdf(make_invoice(rng, n, make_gstin(rng, "36")), n % 2) for n in range(4)]
def read(n):
    return load_document(files[n % 4], 5, 60).text
expected = [read(n) for n in range(4)]
with ThreadPoolExecutor(16) as pool:
    assert list(pool.map(read, range(800))) == expected * 200
    assert all(len(pages) == 1 for pages in pool.map(lambda n: pdf_pages(files[n % 4]), range(32)))
"""
    root = Path(__file__).resolve().parents[1]
    command = [sys.executable, "-c", code]
    done = subprocess.run(command, cwd=root, capture_output=True, text=True)  # noqa: S603 - fixed code
    assert done.returncode == 0, done.stderr[-500:]
